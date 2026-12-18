"""Append-only audit log with a SHA-256 hash chain.

Every mutation writes one row in the same transaction as the change. Each row hashes
its canonical payload together with the previous row's hash, so a deleted or edited row
breaks verification.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.models import AuditEvent
from ...db.session import acquire_write_lock
from ...ids import new_id

# Workflow workers run in parallel threads. The hash chain is one global sequence, so
# the previous-hash read and the insert must not interleave between sessions.
_AUDIT_LOCK = threading.RLock()


def _canonical(payload: dict[str, object]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def record(
    session: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str = "",
    payload: dict[str, object] | None = None,
    actor: str = "prf_local",
) -> AuditEvent:
    # Flush pending work and take the SQLite write lock BEFORE the audit lock, so the
    # lock order is always SQLite write lock -> audit lock (no inversion between threads).
    session.flush()
    acquire_write_lock(session)
    with _AUDIT_LOCK:
        last = session.execute(select(AuditEvent).order_by(AuditEvent.seq.desc()).limit(1)).scalar_one_or_none()
        prev_hash = last.hash if last else "GENESIS"
        body = {
            "actor": actor,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "payload": payload or {},
            "prev_hash": prev_hash,
        }
        digest = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
        event = AuditEvent(
            id=new_id("aud"),
            actor=actor,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            payload_json=_canonical(payload or {}),
            prev_hash=prev_hash,
            hash=digest,
            created_at=datetime.now(UTC),
        )
        session.add(event)
        session.flush()
        return event


def verify_chain(session: Session) -> tuple[bool, int | None]:
    """Return (valid, first_bad_seq)."""
    prev = "GENESIS"
    rows = session.execute(select(AuditEvent).order_by(AuditEvent.seq.asc())).scalars().all()
    for row in rows:
        body = {
            "actor": row.actor,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "payload": json.loads(row.payload_json or "{}"),
            "prev_hash": prev,
        }
        expected = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
        if row.prev_hash != prev or row.hash != expected:
            return False, row.seq
        prev = row.hash
    return True, None
