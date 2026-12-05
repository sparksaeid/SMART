"""UUID v7 generation (RFC 9562) for time-ordered primary keys."""

from __future__ import annotations

import os
import time
import uuid

_RAND_A_MASK = 0x0FFF
_RAND_B_MASK = (1 << 62) - 1
_TIMESTAMP_MASK = (1 << 48) - 1


def uuid7() -> uuid.UUID:
    """Return a UUID v7: 48-bit Unix ms timestamp + 74 bits of randomness."""
    timestamp_ms = int(time.time() * 1000) & _TIMESTAMP_MASK
    rand_a = int.from_bytes(os.urandom(2), "big") & _RAND_A_MASK
    rand_b = int.from_bytes(os.urandom(8), "big") & _RAND_B_MASK

    value = (timestamp_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0b10 << 62) | rand_b
    return uuid.UUID(int=value)
