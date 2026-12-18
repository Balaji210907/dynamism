"""ULID generation with type prefixes (see docs/README.md conventions).

ULIDs are 26-character Crockford base32: 48-bit millisecond timestamp followed by
80 bits of randomness. They sort by creation time and contain no personal data.

Generation is monotonic within a process: two IDs created in the same millisecond (or
after a backwards clock step) still sort in creation order. Without this, ids created in a
tight loop would not be ordered, which breaks cursor pagination and event replay.
"""

from __future__ import annotations

import os
import threading
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_MAX_RANDOM = (1 << 80) - 1

_lock = threading.Lock()
_last_ms = 0
_last_random = 0


def _next_value() -> int:
    global _last_ms, _last_random
    with _lock:
        now_ms = int(time.time() * 1000)
        if now_ms > _last_ms:
            _last_ms = now_ms
            _last_random = int.from_bytes(os.urandom(10), "big")
        else:
            # Same millisecond, or the clock moved backwards: stay monotonic.
            _last_random += 1
            if _last_random > _MAX_RANDOM:
                _last_ms += 1
                _last_random = 0
        return (_last_ms << 80) | _last_random


def new_ulid() -> str:
    value = _next_value()
    chars = []
    for _ in range(26):
        chars.append(_ALPHABET[value & 0x1F])
        value >>= 5
    return "".join(reversed(chars))


def new_id(prefix: str) -> str:
    """Return a prefixed identifier such as ``prj_01J...``."""
    if not prefix or not prefix.replace("_", "").isalpha() or len(prefix) > 4:
        raise ValueError(f"invalid id prefix: {prefix!r}")
    return f"{prefix}_{new_ulid()}"


def new_request_id() -> str:
    return f"req_{new_ulid()}"
