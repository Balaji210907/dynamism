"""Stage-level performance metrics.

Metrics are content-free and bounded. Writes use their own session and never join a
task transaction (SYSTEM_ARCHITECTURE.md §14 invariant 4). Percentiles are computed
over a window with linear interpolation; the sample count is always reported.
"""

from __future__ import annotations

import contextvars
import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.models import RequestMetric, StageMetric
from ...db.session import transaction

# Metrics must never join a task transaction (SYSTEM_ARCHITECTURE.md §14). While a
# handler transaction is open, stage metrics are buffered and written after the commit;
# writing from a second connection inside an open write transaction would deadlock SQLite.
_in_transaction: contextvars.ContextVar[bool] = contextvars.ContextVar("metrics_in_tx", default=False)
_pending: list[dict[str, object]] = []


@contextmanager
def collect_metrics() -> Iterator[None]:
    """Buffer stage metrics for the duration of a handler, then flush them."""
    token = _in_transaction.set(True)
    try:
        yield
    finally:
        _in_transaction.reset(token)
        flush_pending()


def flush_pending() -> int:
    written = 0
    while _pending:
        item = _pending.pop(0)
        _write_stage(**item)  # type: ignore[arg-type]
        written += 1
    return written


def record_stage(
    stage: str,
    duration_ms: float,
    *,
    task_id: str | None = None,
    job_id: str | None = None,
    success: bool = True,
    meta: dict[str, object] | None = None,
) -> None:
    payload: dict[str, object] = {
        "stage": stage,
        "duration_ms": duration_ms,
        "task_id": task_id,
        "job_id": job_id,
        "success": success,
        "meta": meta,
    }
    if _in_transaction.get():
        _pending.append(payload)
        return
    _write_stage(**payload)  # type: ignore[arg-type]


def _write_stage(
    stage: str,
    duration_ms: float,
    *,
    task_id: str | None = None,
    job_id: str | None = None,
    success: bool = True,
    meta: dict[str, object] | None = None,
) -> None:
    with transaction() as session:
        session.add(
            StageMetric(
                stage=stage,
                task_id=task_id,
                job_id=job_id,
                duration_ms=round(duration_ms, 3),
                success=success,
                meta_json=json.dumps(meta or {}),
            )
        )


@contextmanager
def timed(
    stage: str,
    *,
    task_id: str | None = None,
    job_id: str | None = None,
    meta: dict[str, object] | None = None,
) -> Iterator[dict[str, object]]:
    holder: dict[str, object] = {}
    started = time.perf_counter()
    success = True
    try:
        yield holder
    except Exception:
        success = False
        raise
    finally:
        record_stage(
            stage,
            (time.perf_counter() - started) * 1000,
            task_id=task_id,
            job_id=job_id,
            success=success,
            meta={**(meta or {}), **holder},
        )


def record_request(method: str, path: str, status_code: int, duration_ms: float, request_id: str) -> None:
    try:
        with transaction() as session:
            session.add(
                RequestMetric(
                    method=method,
                    path=path,
                    status_code=status_code,
                    duration_ms=round(duration_ms, 3),
                    request_id=request_id,
                )
            )
    except Exception:  # metrics must never break a request
        return


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    position = (len(ordered) - 1) * p
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return round(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction, 2)


def _window_start(hours: int) -> datetime:
    return datetime.now(UTC) - timedelta(hours=hours)


def stage_summary(session: Session, *, hours: int = 24) -> dict[str, object]:
    # Select only the columns the summary needs. Loading full ORM rows for thousands of
    # metric rows was measured at 179 ms p50 in Phase 12; this keeps the same result with
    # much less Python object overhead.
    rows = session.execute(
        select(StageMetric.stage, StageMetric.duration_ms, StageMetric.success).where(
            StageMetric.created_at >= _window_start(hours)
        )
    ).all()
    grouped: dict[str, list[tuple[float, bool]]] = {}
    for stage, duration_ms, success in rows:
        grouped.setdefault(stage, []).append((float(duration_ms), bool(success)))
    stages = {}
    for stage, items in sorted(grouped.items()):
        durations = [duration for duration, _success in items]
        failures = sum(1 for _duration, success in items if not success)
        stages[stage] = {
            "count": len(items),
            "p50_ms": percentile(durations, 0.50),
            "p95_ms": percentile(durations, 0.95),
            "max_ms": round(max(durations), 2),
            "error_rate": round(failures / len(items), 4),
        }
    return {"window_hours": hours, "stages": stages}


def request_summary(session: Session, *, hours: int = 24) -> dict[str, object]:
    rows = session.execute(
        select(RequestMetric.duration_ms, RequestMetric.status_code).where(
            RequestMetric.created_at >= _window_start(hours)
        )
    ).all()
    durations = [float(duration_ms) for duration_ms, _status in rows]
    errors = sum(1 for _duration, status_code in rows if status_code >= 500)
    client_errors = sum(1 for _duration, status_code in rows if 400 <= status_code < 500)
    return {
        "window_hours": hours,
        "request_count": len(rows),
        "p50_ms": percentile(durations, 0.50),
        "p95_ms": percentile(durations, 0.95),
        "max_ms": round(max(durations), 2) if durations else None,
        "server_error_rate": round(errors / len(rows), 4) if rows else 0.0,
        "client_error_rate": round(client_errors / len(rows), 4) if rows else 0.0,
    }
