"""Bounded, priority-aware admission control for local inference.

One small machine runs one GPU. The scheduler therefore enforces a hard concurrency
limit and a queue limit: an overloaded queue returns ``QUEUE_FULL`` immediately instead
of piling up work. Interactive work is served before batch work, and a request that waits
past its deadline leaves the queue rather than running late.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

PRIORITIES = {"interactive": 0, "normal": 1, "batch": 2}


class QueueFull(Exception):
    pass


class DeadlineExceeded(Exception):
    pass


class Cancelled(Exception):
    pass


class Scheduler:
    def __init__(self, *, max_concurrent: int = 1, queue_depth: int = 16) -> None:
        self.max_concurrent = max(1, int(max_concurrent))
        self.queue_depth = max(1, int(queue_depth))
        self._condition = threading.Condition()
        self._active = 0
        self._waiting: list[tuple[int, int]] = []
        self._seq = 0
        self._completed = 0
        self._peak_queue = 0

    def acquire(
        self,
        *,
        priority: str = "normal",
        deadline_at: float | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> float:
        """Block until a slot is free. Returns the time waited in seconds."""
        rank = PRIORITIES.get(priority, PRIORITIES["normal"])
        started = time.monotonic()
        with self._condition:
            if self._active < self.max_concurrent and not self._waiting:
                self._active += 1
                return 0.0
            if len(self._waiting) >= self.queue_depth:
                raise QueueFull(f"The queue already holds {self.queue_depth} requests.")
            entry = (rank, self._seq)
            self._seq += 1
            self._waiting.append(entry)
            self._peak_queue = max(self._peak_queue, len(self._waiting))
            try:
                while True:
                    if cancel is not None and cancel():
                        raise Cancelled("The request was cancelled before it started.")
                    if deadline_at is not None and time.monotonic() >= deadline_at:
                        raise DeadlineExceeded("The request left the queue at its deadline.")
                    if self._active < self.max_concurrent and min(self._waiting) == entry:
                        self._waiting.remove(entry)
                        self._active += 1
                        return time.monotonic() - started
                    self._condition.wait(timeout=0.05)
                    self._condition.notify_all()
            finally:
                if entry in self._waiting:
                    self._waiting.remove(entry)

    def release(self) -> None:
        with self._condition:
            self._active = max(0, self._active - 1)
            self._completed += 1
            self._condition.notify_all()

    def snapshot(self) -> dict[str, object]:
        with self._condition:
            return {
                "max_concurrent": self.max_concurrent,
                "active": self._active,
                "waiting": len(self._waiting),
                "queue_depth": self.queue_depth,
                "peak_queue": self._peak_queue,
                "completed": self._completed,
            }

    def reset(self) -> None:
        with self._condition:
            self._active = 0
            self._waiting.clear()
            self._completed = 0
            self._peak_queue = 0
