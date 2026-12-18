"""Local RAG service.

* Structure-aware chunking from Phase 03 extracted segments preserves page, slide,
  sheet, row and section-path locators.
* Embeddings come only from the local Model Router (``nomic-embed-text`` through the
  gateway). When the gateway is unavailable, retrieval falls back to lexical BM25 and
  says so in the response; it never invents a semantic score.
* Hybrid scoring fuses normalised BM25 and cosine similarity, then applies a
  deterministic phrase overlap re-rank. No external service is contacted.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections import Counter
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ...context import get_settings
from ...db.conversion_models import RagChunk
from ...db.models import ExtractedContent, ExtractedSegment, IngestionSource, Task
from ...errors import DynamismError, ErrorCode
from ...ids import new_id
from ...paths import repo_root
from ..models.router import InferenceRouter
from ..security import audit
from ..security.policy import Action, PolicyEnforcer

MAX_CHUNK_CHARS = 900
MAX_INDEX_CHUNKS = 2000
TOKEN_RE = re.compile(r"[A-Za-z0-9\u00c0-\u024f]{2,}")
SCOPES = ("source", "project", "product")


def _tokens(text: str) -> list[str]:
    return [token.casefold() for token in TOKEN_RE.findall(text or "")]


def _split_text(text: str, limit: int = MAX_CHUNK_CHARS) -> list[str]:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    if len(cleaned) <= limit:
        return [cleaned]
    sentences = re.split(r"(?<=[.!?;:])\s+", cleaned)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= limit:
            current = (current + " " + sentence).strip()
            continue
        if current:
            chunks.append(current)
        if len(sentence) <= limit:
            current = sentence
        else:
            for start in range(0, len(sentence), limit):
                chunks.append(sentence[start : start + limit])
            current = ""
    if current:
        chunks.append(current)
    return chunks


def _cosine(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=False))
    norm_left = math.sqrt(sum(a * a for a in left))
    norm_right = math.sqrt(sum(b * b for b in right))
    if norm_left == 0 or norm_right == 0:
        return 0.0
    return dot / (norm_left * norm_right)


def _embed(texts: list[str]) -> tuple[list[list[float]] | None, str | None, str | None]:
    """Embed through the local Model Router. Returns (vectors, model, error)."""
    if not texts:
        return [], None, None
    try:
        router = InferenceRouter(get_settings())
        vectors: list[list[float]] = []
        model_name: str | None = None
        batch_size = 16
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = router.embed(batch)
            items = response.get("embeddings") or []
            if len(items) != len(batch):
                raise ValueError("Embedding count does not match the input count.")
            vectors.extend([[float(value) for value in vector] for vector in items])
            model_block = response.get("model") or {}
            model_name = str(model_block.get("id") or model_block.get("name") or "local-embedding")
        return vectors, model_name, None
    except Exception as exc:  # noqa: BLE001 - honest fallback to lexical retrieval
        return None, None, f"{type(exc).__name__}: {exc}"[:300]


def index_sources(
    session: Session,
    *,
    project_id: str,
    task_id: str | None = None,
    enforcer: PolicyEnforcer,
    embed: bool = True,
) -> dict[str, Any]:
    enforcer.enforce(Action.TASK_READ, project_id=project_id)
    enforcer.enforce(Action.DELIVERABLE_WRITE, project_id=project_id)
    statement = (
        select(IngestionSource)
        .where(
            IngestionSource.project_id == project_id,
            IngestionSource.deleted_at.is_(None),
            IngestionSource.ingestion_status.in_(["COMPLETED", "COMPLETED_WITH_WARNINGS"]),
        )
        .order_by(IngestionSource.created_at)
    )
    if task_id:
        task = session.get(Task, task_id)
        if task is None:
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task.")
        if task.project_id != project_id:
            raise DynamismError(ErrorCode.PROJECT_SCOPE_DENIED, 403, "Project scope denied", "The task belongs to another project.")
        statement = statement.where(IngestionSource.task_id == task_id)
    sources = list(session.execute(statement).scalars())
    replaced = 0
    chunks_created = 0
    import hashlib

    # Read everything first, then release the read transaction before the embedding
    # call. Holding a SQLite write lock during a local model HTTP call would block
    # the worker heartbeat and other writers.
    source_ids: list[str] = []
    planned: list[dict[str, Any]] = []
    for source in sources:
        source_ids.append(source.id)
        replaced += 1
        content = session.execute(
            select(ExtractedContent).where(ExtractedContent.source_id == source.id)
        ).scalar_one_or_none()
        if content is None:
            continue
        segments = list(
            session.execute(
                select(ExtractedSegment)
                .where(ExtractedSegment.content_id == content.id)
                .order_by(ExtractedSegment.ordinal)
            ).scalars()
        )
        source_name = source.original_filename or source.source_name
        source_task_id = source.task_id
        chunk_index = 0
        for segment in segments:
            for piece in _split_text(segment.text):
                if len(planned) >= MAX_INDEX_CHUNKS:
                    break
                locator = {
                    "source_name": source_name,
                    "location_type": segment.location_type,
                    "page_number": segment.page_number,
                    "slide_number": segment.slide_number,
                    "sheet_name": segment.sheet_name,
                    "row_number": segment.row_number,
                    "section_path": segment.section_path,
                }
                locator = {key: value for key, value in locator.items() if value is not None}
                planned.append(
                    {
                        "source_id": source.id,
                        "source_task_id": source_task_id,
                        "chunk_index": chunk_index,
                        "text": piece,
                        "locator_json": json.dumps(locator, ensure_ascii=False),
                    }
                )
                chunk_index += 1
                chunks_created += 1
    session.rollback()
    embedding_used = False
    embedding_error: str | None = None
    embedding_model: str | None = None
    vectors: list[list[float]] | None = None
    if embed and planned:
        vectors, embedding_model, embedding_error = _embed([item["text"] for item in planned])
        if vectors is not None:
            embedding_used = True
    for source_id in source_ids:
        session.execute(delete(RagChunk).where(RagChunk.source_id == source_id))
    for index, item in enumerate(planned):
        vector = vectors[index] if vectors is not None else None
        session.add(
            RagChunk(
                id=new_id("rgc"),
                project_id=project_id,
                task_id=item["source_task_id"],
                source_id=item["source_id"],
                scope="source",
                chunk_index=item["chunk_index"],
                text=item["text"],
                locator_json=item["locator_json"],
                content_hash=hashlib.sha256(item["text"].encode("utf-8")).hexdigest(),
                embedding_json=json.dumps(vector) if vector is not None else None,
                embedding_model=embedding_model if vector is not None else None,
            )
        )
    session.flush()
    audit.record(
        session,
        action="rag.indexed",
        resource_type="project",
        resource_id=project_id,
        payload={
            "project_id": project_id,
            "task_id": task_id,
            "sources": replaced,
            "chunks": chunks_created,
            "embedded": embedding_used,
        },
    )
    return {
        "project_id": project_id,
        "task_id": task_id,
        "sources_indexed": replaced,
        "chunks_indexed": chunks_created,
        "embedding_used": embedding_used,
        "embedding_model": embedding_model,
        "embedding_error": embedding_error,
        "note": (
            "Chunks are stored locally with their page/slide/sheet/section locators. "
            "Semantic vectors come from the local embedding model; lexical retrieval remains available without it."
        ),
    }


def _bm25_scores(query_tokens: list[str], docs: list[list[str]]) -> list[float]:
    if not docs or not query_tokens:
        return [0.0] * len(docs)
    n_docs = len(docs)
    avg_len = sum(len(doc) for doc in docs) / n_docs or 1.0
    document_frequency: Counter[str] = Counter()
    term_counts = [Counter(doc) for doc in docs]
    for counts in term_counts:
        for term in counts:
            document_frequency[term] += 1
    k1, b = 1.4, 0.75
    scores: list[float] = []
    for doc_index, counts in enumerate(term_counts):
        length = len(docs[doc_index]) or 1
        score = 0.0
        for term in query_tokens:
            tf = counts.get(term, 0)
            if not tf:
                continue
            df = document_frequency.get(term, 0)
            idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
            score += idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * length / avg_len))
        scores.append(score)
    return scores


def _normalise(values: list[float]) -> list[float]:
    if not values:
        return []
    top = max(values)
    if top <= 0:
        return [0.0 for _ in values]
    return [max(0.0, value) / top for value in values]


def _product_chunks() -> list[dict[str, Any]]:
    docs_dir = repo_root() / "docs"
    chunks: list[dict[str, Any]] = []
    if not docs_dir.is_dir():
        return chunks
    for path in sorted(docs_dir.glob("*.md"))[:60]:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        heading = path.stem.replace("_", " ").title()
        current_heading = heading
        for line in text.splitlines():
            if line.startswith("#"):
                current_heading = line.lstrip("#").strip() or heading
            elif line.strip():
                chunks.append(
                    {
                        "id": None,
                        "text": line.strip()[:MAX_CHUNK_CHARS],
                        "scope": "product",
                        "locator": {"document": f"docs/{path.name}", "heading": current_heading},
                        "source_name": f"docs/{path.name}",
                    }
                )
    return chunks


def search(
    session: Session,
    *,
    query: str,
    enforcer: PolicyEnforcer,
    project_id: str | None = None,
    task_id: str | None = None,
    scopes: list[str] | tuple[str, ...] = ("source", "project"),
    top_k: int = 8,
    rerank: bool = True,
) -> dict[str, Any]:
    text = (query or "").strip()
    if not text:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Empty query", "Enter a search query.")
    wanted = [scope for scope in scopes if scope in SCOPES]
    if not wanted:
        wanted = ["source", "project"]
    top_k = max(1, min(int(top_k), 50))
    query_tokens = _tokens(text)

    candidates: list[dict[str, Any]] = []
    if project_id:
        enforcer.enforce(Action.PROJECT_READ, project_id=project_id)
    scope_set = enforcer.principal.project_scope
    if ("source" in wanted or "project" in wanted):
        statement = select(RagChunk)
        if project_id:
            statement = statement.where(RagChunk.project_id == project_id)
        if scope_set is not None:
            statement = statement.where(RagChunk.project_id.in_(sorted(scope_set)))
        rows = list(session.execute(statement.limit(5000)).scalars())
        if task_id:
            task = session.get(Task, task_id)
            if task is None:
                raise DynamismError(ErrorCode.NOT_FOUND, 404, "Task not found", "No such task.")
            enforcer.enforce(Action.TASK_READ, project_id=task.project_id)
        source_names = {
            source.id: source.original_filename or source.source_name
            for source in session.execute(
                select(IngestionSource).where(
                    IngestionSource.id.in_({row.source_id for row in rows if row.source_id})
                )
            ).scalars()
        } if rows else {}
        for row in rows:
            # Project scope includes every task; source scope is bounded to the task.
            if "source" in wanted and task_id and row.task_id != task_id:
                continue
            if "project" not in wanted and "source" in wanted and not task_id and row.scope != "source":
                continue
            try:
                locator = json.loads(row.locator_json or "{}")
            except ValueError:
                locator = {}
            embedding = None
            if row.embedding_json:
                try:
                    embedding = [float(value) for value in json.loads(row.embedding_json)]
                except (ValueError, TypeError):
                    embedding = None
            candidates.append(
                {
                    "id": row.id,
                    "text": row.text,
                    "scope": "project" if "project" in wanted and task_id is None else "source",
                    "task_id": row.task_id,
                    "source_id": row.source_id,
                    "source_name": source_names.get(row.source_id) or locator.get("source_name") or "source",
                    "locator": locator,
                    "embedding": embedding,
                }
            )
    if "product" in wanted:
        for chunk in _product_chunks():
            candidates.append({**chunk, "embedding": None})

    if not candidates:
        return {
            "query": text,
            "items": [],
            "count": 0,
            "scopes": wanted,
            "retrieval_mode": "none",
            "embedding_used": False,
            "note": "No indexed chunks match this scope. Index the task sources first.",
        }

    embeddings_available = any(item.get("embedding") for item in candidates)
    query_vector: list[float] | None = None
    embedding_error: str | None = None
    if embeddings_available:
        vectors, _model, embedding_error = _embed([text])
        if vectors:
            query_vector = vectors[0]

    docs_tokens = [_tokens(item["text"]) for item in candidates]
    lexical = _bm25_scores(query_tokens, docs_tokens)
    semantic = [
        _cosine(query_vector, item["embedding"]) if query_vector and item.get("embedding") else 0.0
        for item in candidates
    ]
    lexical_norm = _normalise(lexical)
    semantic_norm = _normalise(semantic)
    phrase = text.casefold()
    scored: list[dict[str, Any]] = []
    for index, item in enumerate(candidates):
        phrase_bonus = 0.08 if phrase in item["text"].casefold() else 0.0
        if query_vector:
            score = 0.55 * semantic_norm[index] + 0.45 * lexical_norm[index] + phrase_bonus
        else:
            score = lexical_norm[index] + phrase_bonus
        if score <= 0:
            continue
        scored.append(
            {
                "chunk_id": item.get("id"),
                "text": item["text"],
                "score": round(score, 4),
                "scores": {
                    "lexical": round(lexical_norm[index], 4),
                    "semantic": round(semantic_norm[index], 4),
                    "phrase_bonus": phrase_bonus,
                },
                "scope": item["scope"],
                "source_id": item.get("source_id"),
                "source_name": item.get("source_name"),
                "task_id": item.get("task_id"),
                "locator": item.get("locator") or {},
                "citation": {
                    "source_id": item.get("source_id"),
                    "source_name": item.get("source_name"),
                    "location": item.get("locator") or {},
                },
            }
        )
    scored.sort(key=lambda entry: (-entry["score"], entry["source_name"] or "", entry["locator"].get("row_number") or 0))

    rerank_applied = False
    rerank_model: str | None = None
    rerank_error: str | None = None
    rerank_reranked = False
    if rerank and scored:
        # The cross-encoder reranks a wider candidate pool, then the top_k slice is taken.
        pool = scored[: min(len(scored), max(top_k * 3, 20))]
        try:
            router = InferenceRouter(get_settings())
            response = router.rerank(text, [str(entry["text"]) for entry in pool], top_n=len(pool))
            model_block = response.get("model") or {}
            rerank_model = str(model_block.get("id") or model_block.get("name") or "local-reranker")
            results = response.get("results") or []
            if len(results) == len(pool):
                for item in results:
                    entry = pool[int(item["index"])]
                    entry["rerank_score"] = float(item.get("score") or 0.0)
                    entry["scores"] = {**(entry.get("scores") or {}), "rerank": round(float(item.get("score") or 0.0), 4)}
                pool.sort(key=lambda entry: (-float(entry.get("rerank_score") or 0.0), -float(entry["score"])))
                scored = pool + scored[len(pool):]
                rerank_applied = True
                rerank_reranked = True
            else:
                rerank_error = "Reranker returned a different number of scores than candidates."
        except Exception as exc:  # noqa: BLE001 - honest fallback to fused score order
            rerank_error = f"{type(exc).__name__}: {exc}"[:300]
    items = scored[:top_k]
    return {
        "query": text,
        "items": items,
        "count": len(items),
        "scopes": wanted,
        "retrieval_mode": "hybrid" if query_vector else "keyword",
        "embedding_used": bool(query_vector),
        "embedding_error": embedding_error,
        "rerank": (
            f"cross-encoder {rerank_model} over fused candidates"
            if rerank_applied
            else "deterministic hybrid score fusion with phrase bonus"
        ),
        "rerank_applied": rerank_applied,
        "rerank_model": rerank_model,
        "rerank_error": rerank_error,
        "note": (
            "Scores are fused lexical and semantic relevance on local chunks only. "
            "Citations identify the source and its stored locator; they are not CES verified claims."
        ),
    }


def _dcg(relevances: list[float]) -> float:
    return sum(rel / math.log2(index + 2) for index, rel in enumerate(relevances))


def evaluate(
    session: Session,
    *,
    project_id: str,
    cases: list[dict[str, Any]],
    enforcer: PolicyEnforcer,
    task_id: str | None = None,
    scopes: list[str] | tuple[str, ...] = ("source", "project"),
    top_k: int = 5,
    rerank: bool = True,
) -> dict[str, Any]:
    """Measure retrieval on labelled queries with deterministic arithmetic.

    Ground truth is a list of expected keywords per query. A returned chunk is relevant
    when it contains at least one expected keyword. Metrics are computed from the real
    search results of the selected project; nothing is estimated or fabricated.
    """
    enforcer.enforce(Action.PROJECT_READ, project_id=project_id)
    enforcer.enforce(Action.TASK_READ, project_id=project_id)
    if not cases:
        raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "No evaluation cases", "Provide at least one query with expected keywords.")
    results: list[dict[str, Any]] = []
    latencies: list[float] = []
    recalls: list[float] = []
    precisions: list[float] = []
    reciprocal_ranks: list[float] = []
    ndcgs: list[float] = []
    citation_scores: list[float] = []
    modes: set[str] = set()
    rerank_used = False
    for case in cases:
        query = str(case.get("query") or "").strip()
        expected = [str(item).casefold().strip() for item in (case.get("expected_keywords") or []) if str(item).strip()]
        if not query or not expected:
            raise DynamismError(ErrorCode.VALIDATION_FAILED, 422, "Invalid evaluation case", "Each case needs a query and at least one expected keyword.")
        started = time.perf_counter()
        response = search(
            session,
            query=query,
            enforcer=enforcer,
            project_id=project_id,
            task_id=task_id,
            scopes=list(scopes),
            top_k=max(1, min(int(top_k), 20)),
            rerank=rerank,
        )
        latency = (time.perf_counter() - started) * 1000
        latencies.append(latency)
        modes.add(str(response.get("retrieval_mode") or "none"))
        rerank_used = rerank_used or bool(response.get("rerank_applied"))
        items = list(response.get("items") or [])
        relevances: list[float] = []
        matched_any = False
        first_rank: int | None = None
        citations_ok = 0
        for rank, item in enumerate(items, start=1):
            text = str(item.get("text") or "").casefold()
            hits = [word for word in expected if word in text]
            relevance = len(hits) / len(expected)
            relevances.append(relevance)
            if relevance > 0:
                matched_any = True
                if first_rank is None:
                    first_rank = rank
            citation = item.get("citation") or {}
            if citation.get("source_name") and citation.get("location"):
                citations_ok += 1
        recall = (1.0 if matched_any else 0.0) if items else 0.0
        precision = (sum(1 for rel in relevances if rel > 0) / len(items)) if items else 0.0
        reciprocal_rank = (1.0 / first_rank) if first_rank else 0.0
        dcg = _dcg(relevances)
        ideal = sorted(relevances, reverse=True)
        ndcg = (dcg / _dcg(ideal)) if _dcg(ideal) > 0 else 0.0
        citation_accuracy = (citations_ok / len(items)) if items else 0.0
        recalls.append(recall)
        precisions.append(precision)
        reciprocal_ranks.append(reciprocal_rank)
        ndcgs.append(ndcg)
        citation_scores.append(citation_accuracy)
        results.append(
            {
                "query": query,
                "expected_keywords": expected,
                "top_k": max(1, min(int(top_k), 20)),
                "retrieved": len(items),
                "hit": matched_any,
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "reciprocal_rank": round(reciprocal_rank, 4),
                "ndcg": round(ndcg, 4),
                "citation_accuracy": round(citation_accuracy, 4),
                "latency_ms": round(latency, 2),
                "top_item": {
                    "source_name": (items[0].get("source_name") if items else None),
                    "locator": (items[0].get("locator") if items else None),
                    "score": (items[0].get("score") if items else None),
                },
            }
        )
    count = len(results)
    latencies_sorted = sorted(latencies)
    summary = {
        "cases": count,
        "precision_at_k": round(sum(precisions) / count, 4),
        "recall_at_k": round(sum(recalls) / count, 4),
        "mrr": round(sum(reciprocal_ranks) / count, 4),
        "ndcg_at_k": round(sum(ndcgs) / count, 4),
        "citation_accuracy": round(sum(citation_scores) / count, 4),
        "latency_ms_mean": round(sum(latencies) / count, 2),
        "latency_ms_p95": round(latencies_sorted[min(count - 1, int(math.ceil(0.95 * count)) - 1)], 2),
    }
    audit.record(
        session,
        action="rag.evaluated",
        resource_type="project",
        resource_id=project_id,
        payload={"project_id": project_id, "cases": count, "recall": summary["recall_at_k"], "rerank": rerank_used},
    )
    return {
        "project_id": project_id,
        "task_id": task_id,
        "scopes": [scope for scope in scopes if scope in SCOPES],
        "rerank_requested": bool(rerank),
        "rerank_applied": rerank_used,
        "retrieval_modes": sorted(modes),
        "summary": summary,
        "results": results,
        "ground_truth_basis": "keyword containment in indexed chunks; relevance is the share of expected keywords present in a chunk",
        "note": "Measured from live searches against this project's index. A score describes this dataset only; it is not a general accuracy claim.",
    }


def status(session: Session, *, project_id: str, enforcer: PolicyEnforcer) -> dict[str, Any]:
    enforcer.enforce(Action.PROJECT_READ, project_id=project_id)
    total = session.execute(
        select(func.count()).select_from(RagChunk).where(RagChunk.project_id == project_id)
    ).scalar_one()
    embedded = session.execute(
        select(func.count())
        .select_from(RagChunk)
        .where(RagChunk.project_id == project_id, RagChunk.embedding_json.is_not(None))
    ).scalar_one()
    sources = session.execute(
        select(func.count(func.distinct(RagChunk.source_id))).where(RagChunk.project_id == project_id)
    ).scalar_one()
    return {
        "project_id": project_id,
        "chunks": int(total),
        "embedded_chunks": int(embedded),
        "sources": int(sources),
        "product_documents": len({chunk["source_name"] for chunk in _product_chunks()}),
        "scopes": ["source", "project", "product"],
    }
