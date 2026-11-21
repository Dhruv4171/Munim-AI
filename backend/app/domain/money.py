from __future__ import annotations


def rupees_to_paise(value: float | int | str) -> int:
    return int(round(float(value) * 100))


def _indian_group(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    parts: list[str] = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join([*parts, tail])


def format_inr(minor: int | None) -> str:
    if minor is None:
        return "—"
    sign = "-" if minor < 0 else ""
    minor = abs(minor)
    rupees, paise = divmod(minor, 100)
    whole = _indian_group(str(rupees))
    if paise:
        return f"{sign}₹{whole}.{paise:02d}"
    return f"{sign}₹{whole}"
