"""Idempotency layer to prevent accidental duplicate transaction submissions."""
from __future__ import annotations

import hashlib
import time
from typing import ClassVar

# Ephemeral in-memory sliding window cache for idempotency keys
# key: sha256(user_id:text), value: timestamp
_CACHE: dict[str, float] = {}
_TTL_SECONDS = 3.0


def check_and_set_idempotency(user_id: str, message: str) -> bool:
    """Checks if a user message is an accidental double-tap within TTL.
    
    Returns True if this is the first submission (proceed).
    Returns False if this is an immediate duplicate within TTL (suppress duplicate).
    """
    now = time.time()
    # Periodic sweep of expired keys
    if len(_CACHE) > 500:
        expired = [k for k, ts in _CACHE.items() if now - ts > _TTL_SECONDS]
        for k in expired:
            _CACHE.pop(k, None)

    clean_text = message.strip().lower()
    raw_key = f"{user_id}:{clean_text}"
    key = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    last_ts = _CACHE.get(key)
    if last_ts is not None and (now - last_ts) < _TTL_SECONDS:
        return False  # Duplicate detected within window

    _CACHE[key] = now
    return True

