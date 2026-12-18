"""Evidence and factual verification against the Canonical Evidence State.

CES owns claims, evidence and contradictions. This module does not create a second
evidence store. It reads the existing CES records, checks each factual block in a
generated deliverable against the evidence it cites, and reports deterministic statuses.
No model confidence is accepted as proof.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.ces_models import CesContradiction, Claim, ClaimEvidence, EvidenceRecord

POLICY_VERSION = "10.0.0"
FACTUAL_KINDS = {"direct_observation", "source_derived_claim"}
NUMERIC_TOKEN = re.compile(r"\d+(?:[.,]\d+)*%?")
WORD = re.compile(r"[A-Za-z0-9]{2,}")

SUPPORTED = "supported"
PARTIALLY_SUPPORTED = "partially_supported"
UNSUPPORTED = "unsupported"
CONTRADICTED = "contradicted"
INFERRED = "inferred"
UNVERIFIABLE = "unverifiable"
REQUIRES_REVIEW = "requires_human_review"


@dataclass
class ClaimCheck:
    section_id: str
    block_index: int
    status: str
    reason: str
    evidence_ids: list[str] = field(default_factory=list)
    method: str = "ces_lookup"

    def as_dict(self) -> dict[str, object]:
        return {
            "section_id": self.section_id,
            "block_index": self.block_index,
            "status": self.status,
            "reason": self.reason,
            "evidence_ids": self.evidence_ids,
            "method": self.method,
            "policy_version": POLICY_VERSION,
        }


@dataclass
class VerificationResult:
    status: str
    counts: dict[str, int]
    claims: list[ClaimCheck]
    checks: dict[str, str]
    evidence_available: bool
    notes: list[str] = field(default_factory=list)

    @property
    def contradicted(self) -> bool:
        return self.counts.get(CONTRADICTED, 0) > 0

    @property
    def needs_review(self) -> bool:
        return self.counts.get(UNSUPPORTED, 0) > 0 or self.counts.get(REQUIRES_REVIEW, 0) > 0

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "counts": self.counts,
            "claims": [item.as_dict() for item in self.claims[:200]],
            "checks": self.checks,
            "evidence_available": self.evidence_available,
            "notes": self.notes,
            "policy_version": POLICY_VERSION,
        }


def _block_texts(block: dict[str, Any]) -> list[str]:
    kind = block.get("type")
    texts: list[str] = []
    if kind in {"paragraph", "quote", "code"}:
        texts.append(str(block.get("text") or ""))
    elif kind in {"list", "checklist", "steps"}:
        for item in block.get("items") or []:
            if isinstance(item, dict):
                texts.append(str(item.get("text") or item.get("value") or ""))
            else:
                texts.append(str(item))
    elif kind == "table":
        for row in block.get("rows") or []:
            if isinstance(row, list):
                texts.extend(str(cell) for cell in row)
    elif kind in {"key_values", "metrics"}:
        for item in block.get("items") or []:
            if isinstance(item, dict):
                texts.extend(str(value) for value in item.values())
    elif kind == "timeline":
        for event in block.get("events") or []:
            if isinstance(event, dict):
                texts.extend(str(event.get("label") or ""))
    elif kind == "chart":
        texts.extend(str(label) for label in (block.get("labels") or []))
    return [text for text in texts if text.strip()]


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "than", "that", "this", "these", "those",
    "of", "in", "on", "at", "to", "for", "from", "by", "with", "as", "is", "are", "was", "were",
    "be", "been", "being", "it", "its", "their", "our", "your", "his", "her", "they", "we", "you",
    "i", "he", "she", "them", "us", "not", "no", "can", "could", "should", "would", "may", "might",
    "will", "just", "also", "into", "over", "under", "about", "more", "most", "other", "some", "such",
    "only", "own", "same", "so", "too", "very", "all", "above", "any", "each", "has", "have", "had",
    "do", "does", "did", "there", "here", "when", "where", "which", "who", "whom", "what", "how",
}


def _content_tokens(text: str) -> set[str]:
    return {
        token
        for token in WORD.findall(_normalise(text))
        if token not in STOPWORDS and not token.isdigit()
    }


def _token_overlap(claim: str, evidence: str) -> float:
    """Share of meaningful claim words that also occur in the evidence."""
    claim_tokens = _content_tokens(claim)
    if not claim_tokens:
        return 0.0
    evidence_tokens = _content_tokens(evidence)
    return len(claim_tokens & evidence_tokens) / len(claim_tokens)


def _numbers_supported(text: str, evidence_text: str) -> bool:
    for token in NUMERIC_TOKEN.findall(text):
        variants = {token, token.replace(",", ""), token.replace("%", "")}
        if not any(variant and variant.casefold() in evidence_text.casefold() for variant in variants):
            return False
    return True


def _iter_blocks(content: dict[str, Any]):
    sections = content.get("sections")
    if not isinstance(sections, list):
        return
    for section in sections:
        if not isinstance(section, dict):
            continue
        section_id = str(section.get("id") or "")
        blocks = section.get("blocks")
        if not isinstance(blocks, list):
            continue
        for index, block in enumerate(blocks):
            if isinstance(block, dict):
                yield section_id, index, block


def verify_content(
    session: Session,
    *,
    project_id: str,
    task_id: str,
    content: dict[str, Any],
) -> VerificationResult:
    evidence_rows = {
        row.id: row
        for row in session.execute(
            select(EvidenceRecord).where(
                EvidenceRecord.project_id == project_id,
                EvidenceRecord.task_id == task_id,
                EvidenceRecord.lifecycle_status == "active",
            )
        ).scalars()
    }
    contradicting_claims = {
        row.evidence_id
        for row in session.execute(
            select(ClaimEvidence).where(
                ClaimEvidence.project_id == project_id,
                ClaimEvidence.status == "active",
                ClaimEvidence.role == "CONTRADICTING",
            )
        ).scalars()
    }
    # `select(ClaimEvidence, Claim)` returns (claim_evidence, claim) row tuples. Unpack
    # them explicitly; accessing row.evidence_id on the tuple raised AttributeError for
    # every task that had real CES claim links (found by the Phase 12 evaluation).
    claimed_status = {
        claim_evidence.evidence_id: claim.verification_status
        for claim_evidence, claim in session.execute(
            select(ClaimEvidence, Claim)
            .join(Claim, Claim.id == ClaimEvidence.claim_id)
            .where(
                ClaimEvidence.project_id == project_id,
                ClaimEvidence.status == "active",
            )
        ).all()
    }
    unresolved_conflicts = {
        row.left_evidence_id
        for row in session.execute(
            select(CesContradiction).where(
                CesContradiction.project_id == project_id,
                CesContradiction.task_id == task_id,
                CesContradiction.status.in_(["potential", "unresolved", "confirmed"]),
            )
        ).scalars()
        if row.left_evidence_id
    }
    unresolved_conflicts |= {
        row.right_evidence_id
        for row in session.execute(
            select(CesContradiction).where(
                CesContradiction.project_id == project_id,
                CesContradiction.task_id == task_id,
                CesContradiction.status.in_(["potential", "unresolved", "confirmed"]),
            )
        ).scalars()
        if row.right_evidence_id
    }

    counts: dict[str, int] = {}
    checks: list[ClaimCheck] = []
    for section_id, index, block in _iter_blocks(content):
        kind = str(block.get("kind") or "")
        raw_ids = block.get("evidence_ids")
        evidence_ids = [str(item) for item in raw_ids] if isinstance(raw_ids, list) else []
        text = " ".join(_block_texts(block))
        factual = kind in FACTUAL_KINDS
        if not factual and not NUMERIC_TOKEN.search(text):
            continue
        if not evidence_ids:
            status = UNSUPPORTED if factual else UNVERIFIABLE
            checks.append(ClaimCheck(section_id, index, status, "the block cites no evidence", []))
            counts[status] = counts.get(status, 0) + 1
            continue
        resolved = [evidence_rows.get(identifier) for identifier in evidence_ids]
        if any(row is None for row in resolved):
            checks.append(
                ClaimCheck(section_id, index, UNSUPPORTED, "an evidence reference does not resolve", evidence_ids)
            )
            counts[UNSUPPORTED] = counts.get(UNSUPPORTED, 0) + 1
            continue
        evidence_text = " ".join((row.text or "") for row in resolved if row is not None)
        if any(identifier in contradicting_claims or identifier in unresolved_conflicts for identifier in evidence_ids):
            checks.append(
                ClaimCheck(section_id, index, CONTRADICTED, "the cited evidence is marked as contradicting", evidence_ids)
            )
            counts[CONTRADICTED] = counts.get(CONTRADICTED, 0) + 1
            continue
        if any(claimed_status.get(identifier) == "contradicted" for identifier in evidence_ids):
            checks.append(
                ClaimCheck(section_id, index, CONTRADICTED, "a CES claim linked to this evidence is contradicted", evidence_ids)
            )
            counts[CONTRADICTED] = counts.get(CONTRADICTED, 0) + 1
            continue
        if not _numbers_supported(text, evidence_text):
            checks.append(
                ClaimCheck(section_id, index, UNSUPPORTED, "a number in the block does not appear in the cited evidence", evidence_ids)
            )
            counts[UNSUPPORTED] = counts.get(UNSUPPORTED, 0) + 1
            continue
        overlap = _token_overlap(text, evidence_text)
        if _normalise(text) and _normalise(text) in _normalise(evidence_text):
            status = SUPPORTED
            reason = "the block text appears in the cited evidence"
        elif overlap >= 0.35:
            status = PARTIALLY_SUPPORTED
            reason = "the cited evidence supports the main terms of the block"
        else:
            status = REQUIRES_REVIEW
            reason = "the cited evidence does not contain the block text; a reviewer must decide"
        checks.append(ClaimCheck(section_id, index, status, reason, evidence_ids))
        counts[status] = counts.get(status, 0) + 1

    if not checks and not evidence_rows:
        status = "NOT_CHECKABLE"
        notes = ["No CES evidence exists for this task; factual verification was not performed."]
    elif not checks:
        status = "NO_CLAIMS"
        notes = ["The deliverable contains no checkable factual block."]
    elif counts.get(CONTRADICTED):
        status = "CONTRADICTED"
        notes = ["At least one factual block is contradicted or points at conflicting evidence."]
    elif counts.get(UNSUPPORTED) or counts.get(REQUIRES_REVIEW):
        status = "UNSUPPORTED"
        notes = ["At least one factual block is unsupported or needs human review."]
    elif counts.get(PARTIALLY_SUPPORTED):
        status = "PARTIAL"
        notes = ["Every factual block has some support; some are only partially matched."]
    else:
        status = "VERIFIED"
        notes = ["Every checkable factual block matched its cited evidence."]

    return VerificationResult(
        status=status,
        counts=counts,
        claims=checks,
        checks={
            "evidence_references": "passed" if not counts.get(UNSUPPORTED) else "review",
            "contradictions": "failed" if counts.get(CONTRADICTED) else "passed",
            "numbers": "review" if counts.get(UNSUPPORTED) else "passed",
        },
        evidence_available=bool(evidence_rows),
        notes=notes,
    )
