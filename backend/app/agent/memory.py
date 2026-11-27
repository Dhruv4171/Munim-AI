from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any


@dataclass
class TurnRecord:
    user_message: str
    tool: str | None
    arguments: dict[str, Any]
    summary: str
    pending_id: int | None
    timestamp: float


# In-memory turn buffer: stores up to 5 turns per user, kept strictly in-memory (0 DB writes)
_USER_TURNS: dict[str, deque[TurnRecord]] = defaultdict(lambda: deque(maxlen=5))


def record_turn(
    user_id: uuid.UUID,
    user_message: str,
    tool: str | None,
    arguments: dict[str, Any],
    summary: str,
    pending_id: int | None = None,
) -> None:
    _USER_TURNS[str(user_id)].append(
        TurnRecord(
            user_message=user_message,
            tool=tool,
            arguments=arguments,
            summary=summary,
            pending_id=pending_id,
            timestamp=time.time(),
        )
    )


def get_last_turn(user_id: uuid.UUID) -> TurnRecord | None:
    turns = _USER_TURNS.get(str(user_id))
    return turns[-1] if turns else None


def get_user_turns(user_id: uuid.UUID) -> list[TurnRecord]:
    turns = _USER_TURNS.get(str(user_id))
    return list(turns) if turns else []


def clear_user_turns(user_id: uuid.UUID) -> None:
    _USER_TURNS.pop(str(user_id), None)

