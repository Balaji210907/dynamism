"""Deterministic release gate.

The gate reads the results of the other engines and returns one outcome. Mandatory
failures block release. A human approval can satisfy a review requirement, but it cannot
turn a mandatory failure into a pass. No agent, chatbot or frontend control can call
this module with a pass outcome.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .classification import Classification, rank
from .disclosure import Action as DisclosureAction
from .disclosure import ceiling
from .inspection import InspectionResult
from .verification import VerificationResult

POLICY_VERSION = "10.0.0"

PASS = "PASS"
FAIL = "FAIL"
NEEDS_REVIEW = "NEEDS_REVIEW"
INCOMPLETE = "INCOMPLETE"
BLOCKED = "BLOCKED"

OUTCOME_SEVERITY = {PASS: 0, NEEDS_REVIEW: 1, INCOMPLETE: 2, FAIL: 3, BLOCKED: 4}


@dataclass
class GateCheck:
    name: str
    status: str  # passed | failed | review | incomplete | blocked | not_applicable
    mandatory: bool
    detail: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "status": self.status,
            "mandatory": self.mandatory,
            "detail": self.detail,
        }


@dataclass
class GateDecision:
    outcome: str
    release_blocked: bool
    checks: list[GateCheck]
    blocking_reasons: list[str] = field(default_factory=list)
    review_reasons: list[str] = field(default_factory=list)
    policy_version: str = POLICY_VERSION

    def as_dict(self) -> dict[str, object]:
        return {
            "outcome": self.outcome,
            "release_blocked": self.release_blocked,
            "checks": [item.as_dict() for item in self.checks],
            "blocking_reasons": self.blocking_reasons,
            "review_reasons": self.review_reasons,
            "policy_version": self.policy_version,
        }


def _worse(left: str, right: str) -> str:
    return left if OUTCOME_SEVERITY[left] >= OUTCOME_SEVERITY[right] else right


def evaluate_gate(
    *,
    authorized: bool,
    project_access: bool,
    audience: str,
    classification: str,
    disclosure_action: str,
    inspection: InspectionResult | None,
    verification: VerificationResult | None,
    integrity_ok: bool,
    blocking_findings: int = 0,
    review_findings: int = 0,
    approval_status: str = "NOT_REQUIRED",
    block_on_incomplete: bool = False,
    injection_detected: bool = False,
) -> GateDecision:
    checks: list[GateCheck] = []
    blocking: list[str] = []
    review: list[str] = []
    outcome = PASS

    if not authorized:
        checks.append(GateCheck("authorization", "failed", True, "the principal may not release this resource"))
        blocking.append("The principal is not authorised to release this output.")
        outcome = _worse(outcome, BLOCKED)
    else:
        checks.append(GateCheck("authorization", "passed", True, "the principal may release this resource"))

    if not project_access:
        checks.append(GateCheck("project_isolation", "failed", True, "the resource is outside the principal's project scope"))
        blocking.append("The resource is outside the principal's project scope.")
        outcome = _worse(outcome, BLOCKED)
    else:
        checks.append(GateCheck("project_isolation", "passed", True, "the resource is inside the principal's project scope"))

    allowed = ceiling(audience)
    if rank(classification) > allowed:
        checks.append(
            GateCheck("classification_ceiling", "failed", True, f"{classification} exceeds the {audience} ceiling")
        )
        blocking.append(f"Classification {classification} is above the {audience} audience ceiling.")
        outcome = _worse(outcome, FAIL)
    else:
        checks.append(GateCheck("classification_ceiling", "passed", True, f"{classification} is within the {audience} ceiling"))

    if disclosure_action == DisclosureAction.BLOCK.value:
        checks.append(GateCheck("disclosure_policy", "blocked", True, "the disclosure policy blocks release"))
        blocking.append("The disclosure policy blocks release for this audience.")
        outcome = _worse(outcome, BLOCKED)
    elif disclosure_action in {DisclosureAction.EXCLUDE.value, DisclosureAction.ESCALATE.value}:
        checks.append(GateCheck("disclosure_policy", "review", True, "the disclosure policy requires exclusion or review"))
        review.append("The disclosure policy requires exclusion or human review.")
        outcome = _worse(outcome, NEEDS_REVIEW)
    elif disclosure_action in {DisclosureAction.REDACT.value, DisclosureAction.MASK.value, DisclosureAction.GENERALISE.value, DisclosureAction.PSEUDONYMIZE.value}:
        checks.append(GateCheck("disclosure_policy", "review", True, "the disclosure policy requires sanitisation"))
        review.append("The output needs sanitisation for the selected audience before release.")
        outcome = _worse(outcome, NEEDS_REVIEW)
    else:
        checks.append(GateCheck("disclosure_policy", "passed", True, "no disclosure restriction"))

    if blocking_findings:
        checks.append(GateCheck("sensitive_detection", "blocked", True, f"{blocking_findings} blocking finding(s)"))
        blocking.append("Credentials or secrets were detected in the output.")
        outcome = _worse(outcome, BLOCKED)
    else:
        checks.append(GateCheck("sensitive_detection", "passed", True, "no blocking sensitive value"))

    if review_findings:
        checks.append(GateCheck("sensitive_review", "review", False, f"{review_findings} finding(s) need review"))
        review.append("Sensitive findings need human review.")
        outcome = _worse(outcome, NEEDS_REVIEW)
    else:
        checks.append(GateCheck("sensitive_review", "passed", False, "no review-only findings"))

    if inspection is None:
        checks.append(GateCheck("output_inspection", "blocked", True, "no inspection result"))
        blocking.append("No output inspection result exists.")
        outcome = _worse(outcome, BLOCKED)
    elif inspection.status == "UNSUPPORTED":
        checks.append(GateCheck("output_inspection", "blocked", True, "the format cannot be inspected"))
        blocking.append("The output format cannot be inspected, so release is blocked.")
        outcome = _worse(outcome, BLOCKED)
    elif inspection.status == "INCOMPLETE":
        checks.append(GateCheck("output_inspection", "incomplete", True, "inspection did not cover all content"))
        if block_on_incomplete:
            blocking.append("Output inspection is incomplete and policy blocks release.")
            outcome = _worse(outcome, BLOCKED)
        else:
            review.append("Output inspection is incomplete; a reviewer must confirm the unsupported content.")
            outcome = _worse(outcome, INCOMPLETE)
    else:
        checks.append(GateCheck("output_inspection", "passed", True, "the full supported content was inspected"))

    if verification is None:
        checks.append(GateCheck("evidence_verification", "incomplete", True, "CES verification did not run"))
        review.append("Evidence verification did not run.")
        outcome = _worse(outcome, INCOMPLETE)
    elif verification.contradicted:
        checks.append(GateCheck("evidence_verification", "failed", True, "contradicted claims"))
        blocking.append("At least one factual claim is contradicted by the evidence.")
        outcome = _worse(outcome, FAIL)
    elif verification.status == "NOT_CHECKABLE":
        checks.append(GateCheck("evidence_verification", "incomplete", True, "no evidence exists"))
        review.append("The task has no evidence; factual verification was not possible.")
        outcome = _worse(outcome, INCOMPLETE)
    elif verification.needs_review:
        checks.append(GateCheck("evidence_verification", "review", False, "unsupported claims"))
        review.append("At least one factual claim is unsupported or needs human review.")
        outcome = _worse(outcome, NEEDS_REVIEW)
    else:
        checks.append(GateCheck("evidence_verification", "passed", True, "cited evidence supports the claims"))

    if injection_detected:
        checks.append(GateCheck("source_trust", "review", False, "instruction-like text was detected in source content"))
        review.append("Instruction-like text exists in the source. It was treated as data, not instructions.")
        outcome = _worse(outcome, NEEDS_REVIEW)
    else:
        checks.append(GateCheck("source_trust", "passed", False, "no instruction-like source signal"))

    if not integrity_ok:
        checks.append(GateCheck("output_integrity", "failed", True, "the stored hash does not match the file"))
        blocking.append("The output file does not match its stored hash.")
        outcome = _worse(outcome, FAIL)
    else:
        checks.append(GateCheck("output_integrity", "passed", True, "the file matches its stored hash"))

    if approval_status == "REJECTED":
        checks.append(GateCheck("approval", "failed", True, "the output was rejected in review"))
        blocking.append("The output was rejected in human review.")
        outcome = _worse(outcome, FAIL)
    else:
        checks.append(GateCheck("approval", "passed", False, f"approval status: {approval_status.lower()}"))

    release_blocked = outcome in {FAIL, BLOCKED}
    return GateDecision(
        outcome=outcome,
        release_blocked=release_blocked,
        checks=checks,
        blocking_reasons=blocking,
        review_reasons=review,
    )


def mandatory_failure(classification: str) -> bool:
    return rank(classification) >= rank(Classification.CREDENTIALS_SECRETS.value)
