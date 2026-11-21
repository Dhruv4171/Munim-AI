from __future__ import annotations

import re
import uuid

EXPENSE_SEED: list[tuple[str, list[str]]] = [
    ("Groceries", ["groceries", "grocery", "sabzi", "vegetables", "kirana", "dmart", "bigbasket", "zepto", "blinkit"]),
    ("Dining", ["dining", "restaurant", "food", "khana", "swiggy", "zomato", "cafe", "chai", "tea", "coffee", "dinner", "lunch", "breakfast", "snacks", "nashta"]),
    ("Transport", ["transport", "petrol", "fuel", "diesel", "auto", "cab", "uber", "ola", "metro", "bus", "parking"]),
    ("Rent", ["rent", "kiraya", "landlord"]),
    ("Utilities", ["utilities", "electricity", "bijli", "water", "gas", "internet", "wifi", "broadband", "recharge", "mobile bill"]),
    ("Health", ["health", "medical", "doctor", "medicine", "pharmacy", "hospital", "gym"]),
    ("Education", ["education", "school", "college", "course", "books", "tuition"]),
    ("Shopping", ["shopping", "clothes", "amazon", "flipkart", "myntra", "shoes"]),
    ("Entertainment", ["entertainment", "movie", "netflix", "spotify", "game", "concert", "party", "partying", "club", "drinks", "pub", "outing"]),
    ("Travel", ["travel", "flight", "hotel", "irctc", "train ticket"]),
    ("Personal Care", ["personal care", "salon", "haircut", "spa", "grooming"]),
    ("Gifts & Donations", ["gift", "donation", "charity", "wedding gift"]),
    ("Other", ["other", "misc", "miscellaneous"]),
    ("Uncategorized", ["uncategorized", "unknown"]),
]

INCOME_SEED: list[tuple[str, list[str]]] = [
    ("Salary", ["salary", "payroll", "tankhwah", "salary credited"]),
    ("Business", ["business", "freelance", "client payment", "invoice"]),
    ("Interest", ["interest", "fd interest", "dividend"]),
    ("Other Income", ["other income", "refund", "cashback"]),
]

ALIAS_TO_CANONICAL: dict[str, str] = {}
for _name, _aliases in EXPENSE_SEED + INCOME_SEED:
    ALIAS_TO_CANONICAL[_name.lower()] = _name
    for _alias in _aliases:
        ALIAS_TO_CANONICAL.setdefault(_alias.lower(), _name)

_ALIASES_BY_LENGTH = sorted(ALIAS_TO_CANONICAL, key=len, reverse=True)


def guess_category(text: str, kind: str = "expense") -> str | None:
    """Find the longest known category phrase in free text."""
    lowered = text.lower()
    pool = EXPENSE_SEED if kind == "expense" else INCOME_SEED
    allowed = {name for name, _ in pool}
    for alias in _ALIASES_BY_LENGTH:
        canonical = ALIAS_TO_CANONICAL[alias]
        if canonical not in allowed:
            continue
        if re.search(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", lowered):
            return canonical
    return None


async def ensure_seed(conn, user_id: uuid.UUID) -> None:
    cur = await conn.execute(
        "select 1 from accounts where user_id = %s limit 1", (str(user_id),)
    )
    if await cur.fetchone():
        return

    for name, kind in (("Cash", "cash"), ("Bank", "bank"), ("UPI", "wallet")):
        await conn.execute(
            """insert into accounts (user_id, name, type)
               values (%s, %s, %s) on conflict do nothing""",
            (str(user_id), name, kind),
        )

    for name, _aliases in EXPENSE_SEED:
        await conn.execute(
            """insert into categories (user_id, name, kind)
               values (%s, %s, 'expense') on conflict do nothing""",
            (str(user_id), name),
        )
    for name, _aliases in INCOME_SEED:
        await conn.execute(
            """insert into categories (user_id, name, kind)
               values (%s, %s, 'income') on conflict do nothing""",
            (str(user_id), name),
        )


async def _categories(conn, user_id: uuid.UUID, kind: str) -> dict[str, tuple[int, str]]:
    cur = await conn.execute(
        """select id, name from categories
            where user_id = %s and kind = %s and is_archived = false""",
        (str(user_id), kind),
    )
    return {row["name"].lower(): (row["id"], row["name"]) for row in await cur.fetchall()}


async def resolve_category(
    conn, user_id: uuid.UUID, kind: str, name: str | None
) -> tuple[int, str]:
    categories = await _categories(conn, user_id, kind)
    fallback = "uncategorized" if kind == "expense" else "other income"

    if name:
        key = name.strip().lower()
        if key in categories:
            return categories[key]
        canonical = ALIAS_TO_CANONICAL.get(key)
        if canonical and canonical.lower() in categories:
            return categories[canonical.lower()]
        for lowered, value in categories.items():
            if key in lowered or lowered in key:
                return value

    if fallback in categories:
        return categories[fallback]
    # last resort: create the fallback row
    row = await (
        await conn.execute(
            """insert into categories (user_id, name, kind)
               values (%s, %s, %s) returning id, name""",
            (str(user_id), name or "Uncategorized", kind),
        )
    ).fetchone()
    return row["id"], row["name"]


async def resolve_account(
    conn, user_id: uuid.UUID, name: str | None
) -> tuple[int, str]:
    cur = await conn.execute(
        """select id, name from accounts
            where user_id = %s and is_archived = false order by id""",
        (str(user_id),),
    )
    rows = await cur.fetchall()
    by_name = {row["name"].lower(): (row["id"], row["name"]) for row in rows}

    if name:
        key = name.strip().lower()
        if key in by_name:
            return by_name[key]
        for lowered, value in by_name.items():
            if key in lowered or lowered in key:
                return value
    if "cash" in by_name:
        return by_name["cash"]
    if rows:
        return rows[0]["id"], rows[0]["name"]
    raise LookupError("no accounts for user")
