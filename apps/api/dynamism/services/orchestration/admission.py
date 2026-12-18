"""Process-wide bounded admission for orchestrated task workers.

The scheduler limits one workflow to ``orchestrator_max_parallel_tasks`` workers. This
small gate adds the same bound across concurrent workflows in one process, so several
workflows cannot multiply the active task count without limit.
"""

from __future__ import annotations

import threading

_lock = threading.Lock()
_condition = threading.Condition(_lock)
_limit = 2
_active = 0
_waiting = 0


def configure(limit: int) -> None:
    global _limit
    with _condition:
        _limit = max(1, int(limit))


def _has_capacity() -> bool:
    return _active < _limit


def acquire() -> None:
    global _active, _waiting
    with _condition:
        _waiting += 1
        try:
            while not _has_capacity():
                _condition.wait(timeout=0.2)
            _active += 1
        finally:
            _waiting -= 1


def release() -> None:
    global _active
    with _condition:
        _active = max(0, _active - 1)
        _condition.notify_all()


def snapshot() -> dict[str, int]:
    with _condition:
        return {"limit": _limit, "active": _active, "waiting": _waiting}


def reset_for_tests() -> None:
    global _active, _waiting
    with _condition:
        _active = 0
        _waiting = 0
        _condition.notify_all()
