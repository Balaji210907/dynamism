"""Measure CES build and read latency on small, medium and large synthetic tasks.

The fixture creates sources and Phase 04-shaped observations directly, so the numbers
describe the CES layer rather than the OCR or ASR adapters. Run from the repository
root: ``python benchmarks/run_ces.py``.
"""

from __future__ import annotations

import json
import statistics
import tempfile
import time
from pathlib import Path

from sqlalchemy import select

from dynamism.db.base import Base
from dynamism.db.models import (
    Claim,
    IngestionSource,
    MultimodalObservation,
    Project,
    Task,
)
from dynamism.db.session import init_engine, transaction
from dynamism.ids import new_id
from dynamism.services.ces import service as ces

SIZES = {
    "small": 3,
    "medium": 20,
    "large": 100,
}
OBSERVATIONS_PER_SOURCE = 10
READ_ITERATIONS = 60


def _seed(session, name: str, sources: int) -> Task:
    project = Project(id=new_id("prj"), name=f"CES bench {name}", description="")
    session.add(project)
    session.flush()
    task = Task(id=new_id("tsk"), project_id=project.id, title=f"CES bench {name}", objective="")
    session.add(task)
    session.flush()
    for source_index in range(sources):
        source = IngestionSource(
            id=new_id("src"),
            project_id=project.id,
            task_id=task.id,
            source_type="file",
            source_name=f"source-{source_index}.txt",
            detected_format="txt",
            ingestion_status="COMPLETED",
            extraction_status="COMPLETE",
            content_hash=f"{source_index:064d}",
        )
        session.add(source)
        session.flush()
        for item in range(OBSERVATIONS_PER_SOURCE):
            value = 100 + source_index
            session.add(
                MultimodalObservation(
                    id=new_id("obs"),
                    project_id=project.id,
                    task_id=task.id,
                    source_id=source.id,
                    modality="document",
                    observation_type="numeric_fact",
                    label=f"revenue: {value}",
                    text=str(value),
                    structured_json=json.dumps(
                        {
                            "raw": str(value),
                            "term": "revenue",
                            "context": f"Revenue was {value} units in region {source_index}.",
                        }
                    ),
                    locator_json=json.dumps({"location_type": "block", "page_number": item + 1}),
                    adapter_id="document.structure",
                    adapter_version="1.0",
                    evidence_class="extracted",
                    extraction_method="benchmark fixture",
                    confidence_basis="not_applicable",
                )
            )
    session.flush()
    return task


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1)))))
    return ordered[index]


def run() -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    tmp = tempfile.mkdtemp(prefix="dynamism-ces-bench-")
    if True:
        database_url = f"sqlite:///{(Path(tmp) / 'ces-bench.db').as_posix()}"
        engine = init_engine(database_url)
        Base.metadata.create_all(engine)
        for name, source_count in SIZES.items():
            with transaction() as session:
                task = _seed(session, name, source_count)
                session.commit()
                task_id = task.id

            build_started = time.perf_counter()
            with transaction() as session:
                built = ces.build_task_ces(session, ces.get_task_checked(session, task_id))
                session.commit()
            build_ms = (time.perf_counter() - build_started) * 1000

            list_ms: list[float] = []
            summary_ms: list[float] = []
            detail_ms: list[float] = []
            with transaction() as session:
                claim_id = session.execute(
                    select(Claim.id).where(ces.Claim.task_id == task_id).limit(1)
                ).scalar_one()
            for _ in range(READ_ITERATIONS):
                with transaction() as session:
                    started = time.perf_counter()
                    ces.evidence_for_task(session, task_id, limit=50)
                    ces.claims_for_task(session, task_id, limit=50)
                    list_ms.append((time.perf_counter() - started) * 1000)
                with transaction() as session:
                    started = time.perf_counter()
                    ces.task_summary(session, ces.get_task_checked(session, task_id))
                    summary_ms.append((time.perf_counter() - started) * 1000)
                with transaction() as session:
                    started = time.perf_counter()
                    ces.claim_detail(session, ces.get_claim(session, claim_id))
                    detail_ms.append((time.perf_counter() - started) * 1000)

            results.append(
                {
                    "size": name,
                    "sources": source_count,
                    "observations": source_count * OBSERVATIONS_PER_SOURCE,
                    "evidence_created": built["evidence_created"],
                    "claims_created": built["claims_created"],
                    "contradictions": built["contradictions_detected"],
                    "build_ms": round(build_ms, 1),
                    "paged_list_p50_ms": round(statistics.median(list_ms), 2),
                    "paged_list_p95_ms": round(_p95(list_ms), 2),
                    "summary_p50_ms": round(statistics.median(summary_ms), 2),
                    "summary_p95_ms": round(_p95(summary_ms), 2),
                    "claim_detail_p50_ms": round(statistics.median(detail_ms), 2),
                    "claim_detail_p95_ms": round(_p95(detail_ms), 2),
                }
            )
    return results


if __name__ == "__main__":
    rows = run()
    print(json.dumps(rows, indent=2))
    print("\n| Size | Sources | Observations | Evidence | Claims | Conflicts | Build ms | List p50/p95 ms | Summary p50/p95 ms | Claim p50/p95 ms |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for row in rows:
        print(
            f"| {row['size']} | {row['sources']} | {row['observations']} | {row['evidence_created']} | "
            f"{row['claims_created']} | {row['contradictions']} | {row['build_ms']} | "
            f"{row['paged_list_p50_ms']}/{row['paged_list_p95_ms']} | "
            f"{row['summary_p50_ms']}/{row['summary_p95_ms']} | "
            f"{row['claim_detail_p50_ms']}/{row['claim_detail_p95_ms']} |"
        )
