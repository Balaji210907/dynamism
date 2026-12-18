"""Deterministic sensitive-information detection.

Every detector is a compiled regular expression with a category, a confidence and a
classification. The engine returns locations and masked values only. A raw secret,
token or personal value is never stored in a finding, an audit payload or a log.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from .classification import Classification

POLICY_VERSION = "10.0.0"


class Category(str, Enum):
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    GOVERNMENT_ID = "GOVERNMENT_ID"
    CREDIT_CARD = "CREDIT_CARD"
    API_KEY = "API_KEY"
    PRIVATE_KEY = "PRIVATE_KEY"
    JWT = "JWT"
    BEARER_TOKEN = "BEARER_TOKEN"
    PASSWORD = "PASSWORD"
    INTERNAL_IP = "INTERNAL_IP"
    INTERNAL_HOSTNAME = "INTERNAL_HOSTNAME"
    FINANCIAL_ACCOUNT = "FINANCIAL_ACCOUNT"


CLASSIFICATION_BY_CATEGORY: dict[str, str] = {
    Category.EMAIL.value: Classification.PERSONAL_DATA.value,
    Category.PHONE.value: Classification.PERSONAL_DATA.value,
    Category.GOVERNMENT_ID.value: Classification.PERSONAL_DATA.value,
    Category.CREDIT_CARD.value: Classification.PERSONAL_DATA.value,
    Category.API_KEY.value: Classification.CREDENTIALS_SECRETS.value,
    Category.PRIVATE_KEY.value: Classification.CREDENTIALS_SECRETS.value,
    Category.JWT.value: Classification.CREDENTIALS_SECRETS.value,
    Category.BEARER_TOKEN.value: Classification.CREDENTIALS_SECRETS.value,
    Category.PASSWORD.value: Classification.CREDENTIALS_SECRETS.value,
    Category.INTERNAL_IP.value: Classification.SENSITIVE_INFRASTRUCTURE.value,
    Category.INTERNAL_HOSTNAME.value: Classification.SENSITIVE_INFRASTRUCTURE.value,
    Category.FINANCIAL_ACCOUNT.value: Classification.CONFIDENTIAL.value,
}

# Category -> required action for release. Credentials and private keys block release
# because a redaction cannot make a leaked key safe.
ACTION_BY_CATEGORY: dict[str, str] = {
    Category.API_KEY.value: "BLOCK",
    Category.PRIVATE_KEY.value: "BLOCK",
    Category.JWT.value: "BLOCK",
    Category.BEARER_TOKEN.value: "BLOCK",
    Category.PASSWORD.value: "BLOCK",
    Category.GOVERNMENT_ID.value: "REDACT",
    Category.CREDIT_CARD.value: "REDACT",
    Category.EMAIL.value: "REDACT",
    Category.PHONE.value: "REDACT",
    Category.INTERNAL_IP.value: "GENERALISE",
    Category.INTERNAL_HOSTNAME.value: "GENERALISE",
    Category.FINANCIAL_ACCOUNT.value: "REDACT",
}

# Rules are ordered. A longer, more specific match wins an overlap.
_RULES: tuple[tuple[Category, re.Pattern[str], float, str], ...] = (
    (
        Category.PRIVATE_KEY,
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"),
        0.99,
        "pem_header",
    ),
    (
        Category.JWT,
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
        0.9,
        "jwt_shape",
    ),
    (
        Category.API_KEY,
        re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})\b"),
        0.92,
        "known_key_prefix",
    ),
    (
        Category.BEARER_TOKEN,
        re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}"),
        0.9,
        "bearer_header",
    ),
    (
        Category.PASSWORD,
        re.compile(r"(?i)\b(?:password|passwd|pwd|secret)\s*[:=]\s*[^\s\"']{6,}"),
        0.8,
        "assignment",
    ),
    (
        Category.EMAIL,
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        0.95,
        "email_shape",
    ),
    (
        Category.PHONE,
        re.compile(r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{3,4}[\s.-]\d{3,4}(?:[\s.-]\d{2,4})?(?!\d)"),
        0.7,
        "phone_shape",
    ),
    (
        Category.GOVERNMENT_ID,
        re.compile(r"\b(?!000|666|9\d\d)\d{3}-\d{2}-\d{4}\b"),
        0.85,
        "ssn_shape",
    ),
    (
        Category.CREDIT_CARD,
        re.compile(r"\b(?:\d[ -]?){12,18}\d\b"),
        0.95,
        "card_shape_luhn",
    ),
    (
        Category.INTERNAL_IP,
        re.compile(
            r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
        ),
        0.9,
        "private_ipv4",
    ),
    (
        Category.INTERNAL_HOSTNAME,
        re.compile(r"\b[a-zA-Z0-9-]+\.(?:internal|local|corp|intranet|lan)\b", re.I),
        0.8,
        "internal_suffix",
    ),
    (
        Category.FINANCIAL_ACCOUNT,
        re.compile(r"\bIBAN[:\s]+[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b", re.I),
        0.85,
        "iban_shape",
    ),
)


@dataclass(frozen=True)
class Detection:
    category: str
    start: int
    end: int
    confidence: float
    method: str
    classification: str
    action: str
    masked_value: str

    def as_dict(self) -> dict[str, object]:
        return {
            "category": self.category,
            "start": self.start,
            "end": self.end,
            "confidence": self.confidence,
            "method": self.method,
            "classification": self.classification,
            "action": self.action,
            "masked_value": self.masked_value,
            "policy_version": POLICY_VERSION,
        }


def _luhn(value: str) -> bool:
    digits = [int(ch) for ch in re.sub(r"\D", "", value)]
    if len(digits) < 13 or len(digits) > 19:
        return False
    checksum = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def mask(value: str) -> str:
    """Return a safe display value. Never return the full input."""
    cleaned = value.strip()
    if len(cleaned) <= 4:
        return "*" * max(3, len(cleaned))
    head = cleaned[:2]
    tail = cleaned[-2:]
    return f"{head}{'*' * min(12, len(cleaned) - 4)}{tail}"


def scan_text(text: str) -> list[Detection]:
    if not text:
        return []
    candidates: list[Detection] = []
    for category, pattern, confidence, method in _RULES:
        for match in pattern.finditer(text):
            value = match.group(0)
            if category is Category.CREDIT_CARD and not _luhn(value):
                continue
            if category is Category.PHONE and (
                len(re.sub(r"\D", "", value)) < 9 or _luhn(value)
            ):
                # A card number must not be downgraded to a phone detection.
                continue
            if category is Category.PASSWORD:
                # The masked value may keep the key name, never the value.
                value = value.split("=", 1)[-1].split(":", 1)[-1].strip()
            candidates.append(
                Detection(
                    category=category.value,
                    start=match.start(),
                    end=match.end(),
                    confidence=confidence,
                    method=method,
                    classification=CLASSIFICATION_BY_CATEGORY[category.value],
                    action=ACTION_BY_CATEGORY[category.value],
                    masked_value=mask(value),
                )
            )
    # Resolve overlaps: higher action severity, then confidence, then length.
    severity = {"BLOCK": 3, "REDACT": 2, "GENERALISE": 1, "MASK": 0}
    accepted: list[Detection] = []
    for item in sorted(candidates, key=lambda d: (severity.get(d.action, 0), d.confidence, d.end - d.start), reverse=True):
        if any(item.start < other.end and other.start < item.end for other in accepted):
            continue
        accepted.append(item)
    return sorted(accepted, key=lambda d: d.start)


def highest_classification(detections: list[Detection], default: str = Classification.INTERNAL.value) -> str:
    from .classification import max_classification

    return max_classification(default, *[item.classification for item in detections])


def has_blocking_detection(detections: list[Detection]) -> bool:
    return any(item.action == "BLOCK" for item in detections)


def redact_text(text: str, detections: list[Detection] | None = None) -> tuple[str, list[dict[str, object]]]:
    """Replace detections with stable placeholders.

    Returns the sanitised text and a report of what was replaced. The report never
    contains a raw value.
    """
    found = detections if detections is not None else scan_text(text)
    if not found:
        return text, []
    output: list[str] = []
    cursor = 0
    report: list[dict[str, object]] = []
    for item in found:
        if item.start < cursor:
            continue
        output.append(text[cursor:item.start])
        placeholder = f"[REDACTED:{item.category}]"
        output.append(placeholder)
        report.append(
            {
                "category": item.category,
                "action": "REDACT",
                "placeholder": placeholder,
                "classification": item.classification,
                "policy_version": POLICY_VERSION,
            }
        )
        cursor = item.end
    output.append(text[cursor:])
    return "".join(output), report


def mask_text(text: str, detections: list[Detection] | None = None) -> tuple[str, list[dict[str, object]]]:
    """Replace each detected value with its masked display form."""
    found = detections if detections is not None else scan_text(text)
    if not found:
        return text, []
    output: list[str] = []
    cursor = 0
    report: list[dict[str, object]] = []
    for item in found:
        if item.start < cursor:
            continue
        output.append(text[cursor:item.start])
        output.append(f"[MASKED:{item.category}]")
        report.append(
            {
                "category": item.category,
                "action": "MASK",
                "placeholder": f"[MASKED:{item.category}]",
                "classification": item.classification,
                "policy_version": POLICY_VERSION,
            }
        )
        cursor = item.end
    output.append(text[cursor:])
    return "".join(output), report
