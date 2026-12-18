"""Deterministic information classification.

Classification has one ordered scale and one rule: a decision can raise a
classification, never lower it without an authorised human decision. AI suggestions are
proposals; this module decides what is accepted, recorded and escalated.

The CES base scale is PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED. Phase 10 adds
protection classes (personal data, credentials, sensitive infrastructure). They map
back to a CES base class when an evidence record or claim needs one.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

POLICY_VERSION = "10.0.0"


class Classification(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    PERSONAL_DATA = "PERSONAL_DATA"
    SENSITIVE_INFRASTRUCTURE = "SENSITIVE_INFRASTRUCTURE"
    RESTRICTED = "RESTRICTED"
    HIGHLY_RESTRICTED = "HIGHLY_RESTRICTED"
    CREDENTIALS_SECRETS = "CREDENTIALS_SECRETS"


RANK: dict[str, int] = {
    Classification.PUBLIC.value: 0,
    Classification.INTERNAL.value: 1,
    Classification.CONFIDENTIAL.value: 2,
    Classification.PERSONAL_DATA.value: 3,
    Classification.SENSITIVE_INFRASTRUCTURE.value: 3,
    Classification.RESTRICTED.value: 4,
    Classification.HIGHLY_RESTRICTED.value: 5,
    Classification.CREDENTIALS_SECRETS.value: 6,
}

# CES accepts only its base scale. Extended classes never enter the CES vocabulary.
BASE_SCALE = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")
_BASE_OF = {
    Classification.PUBLIC.value: "PUBLIC",
    Classification.INTERNAL.value: "INTERNAL",
    Classification.CONFIDENTIAL.value: "CONFIDENTIAL",
    Classification.PERSONAL_DATA.value: "CONFIDENTIAL",
    Classification.SENSITIVE_INFRASTRUCTURE.value: "CONFIDENTIAL",
    Classification.RESTRICTED.value: "RESTRICTED",
    Classification.HIGHLY_RESTRICTED.value: "RESTRICTED",
    Classification.CREDENTIALS_SECRETS.value: "RESTRICTED",
}

SOURCE_KINDS = {"default", "source", "detection", "ai_suggested", "human", "policy"}


class ClassificationError(ValueError):
    pass


def normalise(value: str | None, default: str = Classification.INTERNAL.value) -> str:
    candidate = (value or "").strip().upper()
    if candidate in RANK:
        return candidate
    return default


def rank(value: str | None) -> int:
    return RANK.get(normalise(value), RANK[Classification.INTERNAL.value])


def max_classification(*values: str | None) -> str:
    best = Classification.PUBLIC.value
    for value in values:
        if value and rank(value) > rank(best):
            best = normalise(value)
    return best


def to_base(value: str | None) -> str:
    return _BASE_OF.get(normalise(value), "INTERNAL")


def from_base(value: str | None) -> str:
    return normalise(value)


@dataclass(frozen=True)
class ClassificationDecision:
    classification: str
    previous: str
    source: str
    accepted: bool
    requires_review: bool
    reason: str
    policy_version: str = POLICY_VERSION

    def as_dict(self) -> dict[str, object]:
        return {
            "classification": self.classification,
            "previous_classification": self.previous,
            "source": self.source,
            "accepted": self.accepted,
            "requires_review": self.requires_review,
            "reason": self.reason,
            "policy_version": self.policy_version,
        }


def decide(
    current: str | None,
    proposed: str | None,
    *,
    source: str = "policy",
    allow_ai_escalation: bool = True,
    allow_ai_lowering: bool = False,
) -> ClassificationDecision:
    """Return the enforced classification for a proposal.

    - Detection or policy may raise a class.
    - An AI proposal may raise a class only when policy allows it, and is marked
      ``ai_suggested``/review-required; it may never lower one.
    - A human with the right action may lower a class; this function only records it.
    """
    previous = normalise(current)
    candidate = normalise(proposed, default=previous)
    if source not in SOURCE_KINDS:
        raise ClassificationError(f"Unknown classification source {source!r}.")

    if rank(candidate) > rank(previous):
        if source == "ai_suggested" and not allow_ai_escalation:
            return ClassificationDecision(
                previous, previous, source, False, True,
                "AI escalation is disabled by policy; the current class is kept.",
            )
        return ClassificationDecision(
            candidate,
            previous,
            source,
            True,
            source == "ai_suggested",
            f"Classification raised from {previous} to {candidate} by {source}.",
        )
    if rank(candidate) < rank(previous):
        if source == "human" or allow_ai_lowering:
            return ClassificationDecision(
                candidate,
                previous,
                source,
                True,
                source != "human",
                f"Classification lowered from {previous} to {candidate} by {source}.",
            )
        return ClassificationDecision(
            previous,
            previous,
            source,
            False,
            True,
            "A lower classification was refused; only an authorised human decision can lower a class.",
        )
    return ClassificationDecision(previous, previous, source, True, False, "Classification unchanged.")


def classification_for_detection(category: str) -> str:
    from .detection import CLASSIFICATION_BY_CATEGORY

    return CLASSIFICATION_BY_CATEGORY.get(category.upper(), Classification.CONFIDENTIAL.value)


def classify_text(
    text: str,
    *,
    current: str = Classification.INTERNAL.value,
    source: str = "detection",
) -> ClassificationDecision:
    """Raise a classification from deterministic detections in the text."""
    from .detection import scan_text

    proposed = max_classification(current, *[item.classification for item in scan_text(text)])
    return decide(current, proposed, source=source)
