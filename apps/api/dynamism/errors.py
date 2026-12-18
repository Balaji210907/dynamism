"""RFC 9457 problem details with a closed error-code enumeration."""

from __future__ import annotations

from enum import Enum
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


class ErrorCode(str, Enum):
    VALIDATION_FAILED = "VALIDATION_FAILED"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    PROJECT_SCOPE_DENIED = "PROJECT_SCOPE_DENIED"
    PATH_TRAVERSAL_BLOCKED = "PATH_TRAVERSAL_BLOCKED"
    FILE_TYPE_REJECTED = "FILE_TYPE_REJECTED"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    STORAGE_LIMIT_REACHED = "STORAGE_LIMIT_REACHED"
    STORAGE_UNAVAILABLE = "STORAGE_UNAVAILABLE"
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    INVALID_FILE_SIGNATURE = "INVALID_FILE_SIGNATURE"
    ARCHIVE_SECURITY_REJECTION = "ARCHIVE_SECURITY_REJECTION"
    FILE_PARSE_FAILED = "FILE_PARSE_FAILED"
    PASSWORD_PROTECTED = "PASSWORD_PROTECTED"
    URL_INVALID = "URL_INVALID"
    URL_BLOCKED_BY_SECURITY_POLICY = "URL_BLOCKED_BY_SECURITY_POLICY"
    URL_FETCH_TIMEOUT = "URL_FETCH_TIMEOUT"
    URL_RESPONSE_TOO_LARGE = "URL_RESPONSE_TOO_LARGE"
    UNSUPPORTED_URL_CONTENT = "UNSUPPORTED_URL_CONTENT"
    EXTRACTION_TIMEOUT = "EXTRACTION_TIMEOUT"
    INGESTION_CANCELLED = "INGESTION_CANCELLED"
    DUPLICATE_SOURCE = "DUPLICATE_SOURCE"
    CAPABILITY_UNAVAILABLE = "CAPABILITY_UNAVAILABLE"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    MOCK_PROVIDER = "MOCK_PROVIDER"
    INFERENCE_TIMEOUT = "INFERENCE_TIMEOUT"
    INFERENCE_CANCELLED = "INFERENCE_CANCELLED"
    SCHEMA_VALIDATION_FAILED = "SCHEMA_VALIDATION_FAILED"
    AGENT_NOT_READY = "AGENT_NOT_READY"
    AGENT_LIMIT_EXCEEDED = "AGENT_LIMIT_EXCEEDED"
    SKILL_NOT_FOUND = "SKILL_NOT_FOUND"
    SKILL_DISABLED = "SKILL_DISABLED"
    SKILL_INCOMPATIBLE = "SKILL_INCOMPATIBLE"
    SKILL_CONFLICT = "SKILL_CONFLICT"
    SKILL_LIMIT_EXCEEDED = "SKILL_LIMIT_EXCEEDED"
    TOOL_DENIED = "TOOL_DENIED"
    AGENT_CANCELLED = "AGENT_CANCELLED"
    AGENT_EXECUTION_FAILED = "AGENT_EXECUTION_FAILED"
    WORKFLOW_NOT_READY = "WORKFLOW_NOT_READY"
    WORKFLOW_CONFLICT = "WORKFLOW_CONFLICT"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    APPROVAL_NOT_PENDING = "APPROVAL_NOT_PENDING"
    PLAN_VALIDATION_FAILED = "PLAN_VALIDATION_FAILED"
    MISSING_CAPABILITY = "MISSING_CAPABILITY"
    OUTPUT_CONTRACT_FAILED = "OUTPUT_CONTRACT_FAILED"
    AGENT_VERSION_CHANGED = "AGENT_VERSION_CHANGED"
    TASK_TIMEOUT = "TASK_TIMEOUT"
    DEPENDENCY_FAILED = "DEPENDENCY_FAILED"
    CES_RULE_VIOLATION = "CES_RULE_VIOLATION"
    SECURITY_GATE_BLOCKED = "SECURITY_GATE_BLOCKED"
    SECURITY_GATE_INCOMPLETE = "SECURITY_GATE_INCOMPLETE"
    SECURITY_POLICY_DENIED = "SECURITY_POLICY_DENIED"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class DynamismError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        status: int,
        title: str,
        detail: str,
        *,
        fields: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.status = status
        self.title = title
        self.detail = detail
        self.fields = fields or []


def problem_response(
    request: Request,
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    fields: list[dict[str, str]] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": f"https://dynamism.local/errors/{code.lower().replace('_', '-')}",
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        "instance": request.url.path,
        "request_id": getattr(request.state, "request_id", None),
    }
    if fields:
        body["errors"] = fields
    return JSONResponse(status_code=status, content=body, media_type="application/problem+json")


def install_error_handlers(app) -> None:  # type: ignore[no-untyped-def]
    from fastapi.exceptions import RequestValidationError
    from starlette.exceptions import HTTPException as StarletteHTTPException

    from .services.ces.types import CesRuleError

    @app.exception_handler(DynamismError)
    async def _dynamism_error(request: Request, exc: DynamismError) -> JSONResponse:
        return problem_response(
            request,
            status=exc.status,
            code=exc.code.value,
            title=exc.title,
            detail=exc.detail,
            fields=exc.fields,
        )

    @app.exception_handler(CesRuleError)
    async def _ces_rule_error(request: Request, exc: CesRuleError) -> JSONResponse:
        # A CES rule refused the change. The rule name stays in `detail`; no content.
        return problem_response(
            request,
            status=409,
            code=exc.code,
            title="Evidence rule refused the change",
            detail=exc.detail,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {"field": ".".join(str(part) for part in err.get("loc", ())), "reason": err.get("msg", "")}
            for err in exc.errors()
        ]
        return problem_response(
            request,
            status=422,
            code=ErrorCode.VALIDATION_FAILED.value,
            title="Request validation failed",
            detail="One or more fields are invalid.",
            fields=fields,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = ErrorCode.NOT_FOUND if exc.status_code == 404 else ErrorCode.INTERNAL_ERROR
        if exc.status_code == 401:
            code = ErrorCode.UNAUTHORIZED
        if exc.status_code == 403:
            code = ErrorCode.FORBIDDEN
        return problem_response(
            request,
            status=exc.status_code,
            code=code.value,
            title=str(exc.detail),
            detail=str(exc.detail),
        )
