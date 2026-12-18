"""Request dependencies: database session and policy enforcer."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..context import get_settings
from ..db.models import Project
from ..db.session import session_scope
from ..errors import DynamismError, ErrorCode
from ..services.security.policy import (
    PolicyEnforcer,
    Principal,
    PrincipalConfigError,
    bearer_token,
    local_principal,
    principal_from_token,
)


def db_session() -> Iterator[Session]:
    session = session_scope()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def policy(request: Request, session: Session = Depends(db_session)) -> PolicyEnforcer:
    """Resolve the request principal and build the enforcer.

    With no configured principal registry the local principal is used, as before. With
    a registry, every request must present a valid bearer token; an unknown or missing
    token is refused with 401 and never falls back to the local principal.
    """
    return _policy_for(request, session)


def _policy_for(request: Request, session: Session) -> PolicyEnforcer:
    raw_registry = getattr(get_settings(), "security_principals_json", None)
    if not raw_registry:
        return PolicyEnforcer(local_principal(), session=session)
    try:
        principal = principal_from_token(bearer_token(request.headers.get("Authorization")), raw_registry)
    except PrincipalConfigError as exc:
        raise DynamismError(
            ErrorCode.UNAUTHORIZED,
            401,
            "Authentication unavailable",
            "The principal registry is not valid; access is refused.",
        ) from exc
    if principal is None:
        raise DynamismError(
            ErrorCode.UNAUTHORIZED,
            401,
            "Authentication required",
            "Send a valid bearer token for a configured principal.",
        )
    return PolicyEnforcer(_with_tenant_scope(session, principal), session=session)


def _with_tenant_scope(session: Session, principal: Principal) -> Principal:
    """Limit a tenant principal to that tenant's projects.

    The tenant is the outer boundary; an explicit project list only narrows it further.
    A tenant with no projects gets an empty scope, which denies every project resource.
    """
    if not principal.tenant_id:
        return principal
    tenant_projects = frozenset(
        session.execute(select(Project.id).where(Project.tenant_id == principal.tenant_id)).scalars()
    )
    if principal.project_scope is not None:
        tenant_projects = tenant_projects & principal.project_scope
    return replace(principal, project_scope=tenant_projects)


def principal() -> Principal:
    return local_principal()
