"""Validation utilities and financial math bounds."""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo
from typing import Any


def rupees_to_paise(rupees: float | int) -> int:
    """Converts rupees to integer paise (minor units), avoiding float rounding errors."""
    return int(round(float(rupees) * 100))


def paise_to_rupees(paise: int) -> float:
    """Converts integer paise to rupees."""
    return round(float(paise) / 100, 2)


def validate_amount(amount: float | int, min_val: float = 0.0, max_val: float = 1_000_000_000.0) -> float:
    """Validates that a financial amount is within safe positive bounds."""
    try:
        val = float(amount)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid amount: {amount!r}") from exc
    if val < min_val:
        raise ValueError(f"Amount cannot be less than {min_val}")
    if val > max_val:
        raise ValueError(f"Amount exceeds maximum allowed limit of {max_val}")
    return val


def validate_date(date_str: str | None, today: date | None = None) -> date:
    """Parses and validates an ISO or natural date relative to user's today."""
    ref_today = today or date.today()
    if not date_str or date_str in ("today", "aaj"):
        return ref_today
    if date_str in ("yesterday", "kal"):
        from datetime import timedelta
        return ref_today - timedelta(days=1)
    try:
        return date.fromisoformat(date_str)
    except ValueError:
        return ref_today

