"""Audience-aware disclosure policy.

A selected audience never grants access. The effective decision combines the audience,
the user's permission (checked by the caller through the policy enforcer), the source
classification and the detection results. This module returns a deterministic action;
it does not mutate the source record.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .classification import Classification, rank
from .detection import Detection, scan_text

POLICY_VERSION = "10.0.0"


class Audience(str, Enum):
    PUBLIC = "PUBLIC"
    GENERAL_INTERNAL = "GENERAL_INTERNAL"
    MANAGEMENT = "MANAGEMENT"
    TECHNICAL_TEAM = "TECHNICAL_TEAM"
    SECURITY_TEAM = "SECURITY_TEAM"
    RESTRICTED_AUTHORISED = "RESTRICTED_AUTHORISED"


# Highest classification rank each audience may receive.
AUDIENCE_CEILING: dict[str, int] = {
    Audience.PUBLIC.value: 0,
    Audience.GENERAL_INTERNAL.value: 1,
    Audience.MANAGEMENT.value: 2,
    Audience.TECHNICAL_TEAM.value: 2,
    Audience.SECURITY_TEAM.value: 3,
    Audience.RESTRICTED_AUTHORISED.value: 5,
}

# Deliverable configuration audiences map to a disclosure audience. The mapping can
# only reduce exposure compared with the configuration label.
DELIVERABLE_AUDIENCE_MAP: dict[str, str] = {
    "GENERAL_PUBLIC": Audience.PUBLIC.value,
    "STUDENTS": Audience.PUBLIC.value,
    "TECHNICAL": Audience.TECHNICAL_TEAM.value,
    "RESEARCHERS": Audience.TECHNICAL_TEAM.value,
    "DOMAIN_EXPERTS": Audience.TECHNICAL_TEAM.value,
    "MANAGEMENT": Audience.MANAGEMENT.value,
    "EXECUTIVES": Audience.MANAGEMENT.value,
}

# Default source/disclosure classification of a project when nothing is declared.
DEFAULT_PROJECT_CLASSIFICATION = Classification.INTERNAL.value


class Action(str, Enum):
    ALLOW = "ALLOW"
    MASK = "MASK"
    GENERALISE = "GENERALISE"
    PSEUDONYMIZE = "PSEUDONYMIZE"
    REDACT = "REDACT"
    EXCLUDE = "EXCLUDE"
    ESCALATE = "ESCALATE"
    BLOCK = "BLOCK"


ACTION_SEVERITY: dict[str, int] = {
    Action.ALLOW.value: 0,
    Action.MASK.value: 1,
    Action.GENERALISE.value: 2,
    Action.PSEUDONYMIZE.value: 3,
    Action.REDACT.value: 4,
    Action.EXCLUDE.value: 5,
    Action.ESCALATE.value: 6,
    Action.BLOCK.value: 7,
}

# Detector actions mapped into disclosure actions.
_DETECTION_ACTION = {
    "BLOCK": Action.BLOCK.value,
    "REDACT": Action.REDACT.value,
    "GENERALISE": Action.GENERALISE.value,
    "MASK": Action.MASK.value,
}


def audience_for_deliverable(value: str | None) -> str:
    key = (value or "").strip().upper()
    return DELIVERABLE_AUDIENCE_MAP.get(key, Audience.PUBLIC.value)


def ceiling(audience: str) -> int:
    return AUDIENCE_CEILING.get((audience or "").strip().upper(), AUDIENCE_CEILING[Audience.PUBLIC.value])


@dataclass(frozen=True)
class DisclosureDecision:
    resource_type: str
    resource_id: str
    audience: str
    classification: str
    action: str
    reason: str
    categories: tuple[str, ...] = ()
    policy_version: str = POLICY_VERSION

    @property
    def permits_release(self) -> bool:
        return self.action in {Action.ALLOW.value, Action.MASK.value, Action.GENERALISE.value, Action.PSEUDONYMIZE.value}

    @property
    def blocks_release(self) -> bool:
        return self.action in {Action.EXCLUDE.value, Action.ESCALATE.value, Action.BLOCK.value}

    def as_dict(self) -> dict[str, object]:
        return {
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "audience": self.audience,
            "classification": self.classification,
            "action": self.action,
            "reason": self.reason,
            "categories": list(self.categories),
            "policy_version": self.policy_version,
            "permits_release": self.permits_release,
        }


def _worse(left: str, right: str) -> str:
    return left if ACTION_SEVERITY[left] >= ACTION_SEVERITY[right] else right


def evaluate(
    text: str,
    *,
    audience: str,
    classification: str,
    resource_type: str = "output",
    resource_id: str = "",
    detections: list[Detection] | None = None,
) -> DisclosureDecision:
    """Evaluate one text span for one audience from deterministic rules."""
    found = detections if detections is not None else scan_text(text)
    audience = (audience or Audience.PUBLIC.value).strip().upper()
    if audience not in AUDIENCE_CEILING:
        audience = Audience.PUBLIC.value
    limit = ceiling(audience)
    action = Action.ALLOW.value
    reasons: list[str] = []
    categories: list[str] = []

    if rank(classification) > limit:
        if classification == Classification.CREDENTIALS_SECRETS.value:
            action = _worse(action, Action.BLOCK.value)
            reasons.append("Credentials and secrets are never released to any audience through a generated output.")
        elif classification == Classification.HIGHLY_RESTRICTED.value:
            action = _worse(action, Action.BLOCK.value)
            reasons.append("Highly restricted content cannot be released to this audience.")
        elif classification == Classification.RESTRICTED.value:
            action = _worse(action, Action.EXCLUDE.value)
            reasons.append("Restricted content must be excluded for this audience.")
        elif classification in {Classification.PERSONAL_DATA.value}:
            action = _worse(action, Action.REDACT.value)
            reasons.append("Personal data must be redacted for this audience.")
        elif classification in {Classification.SENSITIVE_INFRASTRUCTURE.value}:
            action = _worse(action, Action.GENERALISE.value)
            reasons.append("Sensitive infrastructure details must be generalised for this audience.")
        else:
            action = _worse(action, Action.ESCALATE.value)
            reasons.append("The source classification is above the audience ceiling and needs review.")

    for item in found:
        categories.append(item.category)
        if rank(item.classification) > limit:
            action = _worse(action, _DETECTION_ACTION.get(item.action, Action.REDACT.value))
            reasons.append(f"{item.category} was detected above the audience ceiling.")
        elif item.action == "BLOCK":
            action = _worse(action, Action.BLOCK.value)
            reasons.append(f"{item.category} always blocks release.")

    if not reasons:
        reasons.append("No disclosure restriction applied.")
    return DisclosureDecision(
        resource_type=resource_type,
        resource_id=resource_id,
        audience=audience,
        classification=classification,
        action=action,
        reason=" ".join(dict.fromkeys(reasons)),
        categories=tuple(sorted(set(categories))),
    )


def sanitise_for_audience(text: str, decision: DisclosureDecision) -> str:
    """Return a sanitised view for text actions that permit a form of release.

    The function only removes or replaces spans. It never invents replacement facts.
    """
    from .detection import redact_text

    if decision.action in {Action.ALLOW.value}:
        return text
    if decision.action in {Action.BLOCK.value, Action.EXCLUDE.value, Action.ESCALATE.value}:
        return ""
    sanitised, _report = redact_text(text)
    return sanitised
