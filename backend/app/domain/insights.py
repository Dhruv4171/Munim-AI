from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .models import Profile
from .money import format_inr
from .periods import Period, days_in_month, period_bounds


async def summary(conn, user_id: uuid.UUID, start: date, end: date) -> dict:
    cur = await conn.execute(
        """select coalesce(sum(amount_minor) filter (where type = 'income'), 0)::bigint  as income_minor,
                  coalesce(sum(amount_minor) filter (where type = 'expense'), 0)::bigint as expense_minor
             from transactions
            where user_id = %s and deleted_at is null
              and txn_date >= %s and txn_date < %s""",
        (str(user_id), start, end),
    )
    row = await cur.fetchone()
    income = int(row["income_minor"])
    expense = int(row["expense_minor"])
    return {
        "income_minor": income,
        "expense_minor": expense,
        "saved_minor": income - expense,
    }


async def _category_totals(
    conn, user_id: uuid.UUID, start: date, end: date, kind: str
) -> dict[str, int]:
    cur = await conn.execute(
        """select c.name, sum(t.amount_minor)::bigint as total_minor
             from transactions t
             join categories c on c.id = t.category_id and c.user_id = t.user_id
            where t.user_id = %s and t.type = %s and t.deleted_at is null
              and t.txn_date >= %s and t.txn_date < %s
            group by c.name""",
        (str(user_id), kind, start, end),
    )
    return {row["name"]: int(row["total_minor"]) for row in await cur.fetchall()}


async def by_category(
    conn, user_id: uuid.UUID, period: Period, kind: str = "expense", top_n: int = 6
) -> dict:
    current = await _category_totals(conn, user_id, period.start, period.end, kind)
    previous = await _category_totals(
        conn, user_id, period.previous().start, period.previous().end, kind
    )
    total = sum(current.values())
    prev_total = sum(previous.values())

    ranked = sorted(current.items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:top_n]
    rest = sum(v for _, v in ranked[top_n:])
    prev_rest = prev_total - sum(previous.get(name, 0) for name, _ in top)

    def change(now: int, before: int) -> float | None:
        if before == 0:
            return None
        return round((now - before) / before * 100, 1)

    items = [
        {
            "category": name,
            "spent_minor": value,
            "share_pct": round(value / total * 100, 1) if total else 0.0,
            "change_pct": change(value, previous.get(name, 0)),
        }
        for name, value in top
    ]
    if rest > 0:
        items.append(
            {
                "category": "Other",
                "spent_minor": rest,
                "share_pct": round(rest / total * 100, 1) if total else 0.0,
                "change_pct": change(rest, prev_rest),
            }
        )

    return {
        "period": {"key": period.key, "from": period.start.isoformat(), "to": period.end.isoformat()},
        "type": kind,
        "total_minor": total,
        "items": items,
        "previous_total_minor": prev_total,
    }


async def budget_rows(
    conn, user_id: uuid.UUID, month_label: date
) -> list[dict]:
    cur = await conn.execute(
        """select distinct on (category_id) category_id, amount_minor
             from budgets
            where user_id = %s and effective_month <= %s
            order by category_id, effective_month desc""",
        (str(user_id), month_label),
    )
    budgets = [(row["category_id"], int(row["amount_minor"])) for row in await cur.fetchall()]
    if not budgets:
        return []

    ids = [b[0] for b in budgets]
    cur = await conn.execute(
        """select id, name from categories where user_id = %s and id = any(%s)""",
        (str(user_id), ids),
    )
    names = {row["id"]: row["name"] for row in await cur.fetchall()}
    return [
        {"category_id": cid, "category": names.get(cid, "Unknown"), "budget_minor": amount}
        for cid, amount in budgets
    ]


async def budget_status(
    conn, user_id: uuid.UUID, period: Period
) -> dict:
    month_label = period.start.replace(day=1)
    rows = await budget_rows(conn, user_id, month_label)
    if not rows:
        return {
            "period": {"key": period.key, "from": period.start.isoformat(), "to": period.end.isoformat()},
            "items": [],
            "budget_total_minor": 0,
            "spent_minor": 0,
            "left_minor": 0,
        }

    ids = [r["category_id"] for r in rows]
    cur = await conn.execute(
        """select category_id, sum(amount_minor)::bigint as spent_minor
             from transactions
            where user_id = %s and type = 'expense' and deleted_at is null
              and category_id = any(%s)
              and txn_date >= %s and txn_date < %s
            group by category_id""",
        (str(user_id), ids, period.start, period.end),
    )
    spent = {row["category_id"]: int(row["spent_minor"]) for row in await cur.fetchall()}

    items = []
    for row in rows:
        used = spent.get(row["category_id"], 0)
        budget = row["budget_minor"]
        percent = round(used / budget * 100, 1) if budget else 0.0
        items.append(
            {
                **row,
                "spent_minor": used,
                "left_minor": budget - used,
                "percent_used": percent,
                "state": "over" if used > budget else "warning" if percent >= 80 else "ok",
            }
        )

    total = sum(r["budget_minor"] for r in rows)
    used_total = sum(spent.values())
    return {
        "period": {"key": period.key, "from": period.start.isoformat(), "to": period.end.isoformat()},
        "items": items,
        "budget_total_minor": total,
        "spent_minor": used_total,
        "left_minor": total - used_total,
    }


async def goal_rows(conn, user_id: uuid.UUID, today: date) -> list[dict]:
    cur = await conn.execute(
        """select g.id, g.name, g.target_minor, g.target_date, g.planned_weekly_minor, g.status,
                  coalesce(sum(gc.amount_minor), 0)::bigint as saved_minor
             from goals g
             left join goal_contributions gc
               on gc.goal_id = g.id and gc.user_id = g.user_id
            where g.user_id = %s and g.status <> 'archived'
            group by g.id
            order by g.created_at""",
        (str(user_id),),
    )
    goals = [dict(row) for row in await cur.fetchall()]
    if not goals:
        return []

    cur = await conn.execute(
        """select goal_id, coalesce(sum(amount_minor), 0)::bigint as recent_minor
             from goal_contributions
            where user_id = %s and contributed_on >= %s and contributed_on <= %s
            group by goal_id""",
        (str(user_id), today - timedelta(days=27), today),
    )
    recent = {row["goal_id"]: int(row["recent_minor"]) for row in await cur.fetchall()}

    for goal in goals:
        saved = int(goal["saved_minor"])
        target = int(goal["target_minor"])
        pace = recent.get(goal["id"], 0) / 4
        required = None
        if goal["target_date"]:
            weeks_left = max(1.0, (goal["target_date"] - today).days / 7)
            required = max(0, int((target - saved) / weeks_left))
            on_track = pace >= required
        elif goal["planned_weekly_minor"]:
            required = int(goal["planned_weekly_minor"])
            on_track = pace >= required
        else:
            on_track = None
        goal.update(
            {
                "saved_minor": saved,
                "target_minor": target,
                "target_date": goal["target_date"].isoformat() if goal["target_date"] else None,
                "progress_pct": round(min(100.0, saved / target * 100), 1) if target else 0.0,
                "pace_weekly_minor": int(pace),
                "required_weekly_minor": required,
                "on_track": on_track,
            }
        )
    return goals


async def earmarked_minor(conn, user_id: uuid.UUID) -> int:
    cur = await conn.execute(
        """select coalesce(sum(gc.amount_minor), 0)::bigint as total
             from goal_contributions gc
             join goals g on g.id = gc.goal_id and g.user_id = gc.user_id
            where gc.user_id = %s and g.status = 'active'""",
        (str(user_id),),
    )
    row = await cur.fetchone()
    return int(row["total"])


async def liquid_minor(conn, user_id: uuid.UUID) -> int:
    cur = await conn.execute(
        """select coalesce(sum(balance_minor), 0)::bigint as total
             from account_balances
            where user_id = %s and type in ('cash', 'bank', 'wallet')""",
        (str(user_id),),
    )
    row = await cur.fetchone()
    return int(row["total"])


def earmark_warning(earmarked: int, liquid: int) -> bool:
    """True only when goals actually hold more than the liquid accounts.

    With nothing earmarked the comparison is meaningless: a brand new user
    whose only account is negative (expense logged, no income yet) has
    0 > -45000, which is true but says nothing about goals. Requiring a
    non-zero earmark keeps the warning tied to a real over-commitment.
    """
    return earmarked > 0 and earmarked > liquid


async def dashboard(
    conn,
    profile: Profile,
    period_key: str = "this_month",
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    today = profile.today()
    period = period_bounds(
        period_key,
        week_starts_on=profile.week_starts_on,
        month_start_day=profile.month_start_day,
        today=today,
        from_date=from_date,
        to_date=to_date,
    )
    totals = await summary(conn, profile.id, period.start, period.end)

    week = period_bounds(
        "this_week",
        week_starts_on=profile.week_starts_on,
        month_start_day=profile.month_start_day,
        today=today,
    )
    week_totals = await summary(conn, profile.id, week.start, week.end)
    if week_totals["income_minor"] > 0:
        saved_week = week_totals["saved_minor"]
        week_basis = "logged_income"
    elif profile.monthly_income_minor:
        prorated = int(profile.monthly_income_minor * 7 / days_in_month(today))
        saved_week = prorated - week_totals["expense_minor"]
        week_basis = "prorated_declared_income"
    else:
        saved_week = None
        week_basis = "no_income"

    month = period_bounds(
        "this_month",
        week_starts_on=profile.week_starts_on,
        month_start_day=profile.month_start_day,
        today=today,
    )
    budgets = await budget_status(conn, profile.id, month)
    goals = await goal_rows(conn, profile.id, today)
    categories = await by_category(conn, profile.id, period, "expense", 5)
    income_categories = await by_category(conn, profile.id, period, "income", 5)
    earmarked = sum(int(g["saved_minor"]) for g in goals if g["status"] == "active")
    liquid = await liquid_minor(conn, profile.id)

    effective_income = totals["income_minor"] if totals["income_minor"] > 0 else (profile.monthly_income_minor or 0)
    if totals["income_minor"] > 0:
        saved_month = totals["saved_minor"]
        month_basis = "logged_income"
    elif profile.monthly_income_minor:
        saved_month = max(0, profile.monthly_income_minor - totals["expense_minor"])
        month_basis = "declared_salary"
    else:
        saved_month = totals["saved_minor"]
        month_basis = "no_income"

    return {
        "period": {
            "key": period.key,
            "from": period.start.isoformat(),
            "to": period.end.isoformat(),
            "label": period.label,
        },
        "kpis": {
            "income_minor": totals["income_minor"],
            "salary_minor": profile.monthly_income_minor,
            "effective_income_minor": effective_income,
            "expense_minor": totals["expense_minor"],
            "spending_budget_minor": getattr(profile, "spending_budget_minor", None),
            "saved_minor": saved_month,
            "saved_month_minor": saved_month,
            "saved_month_basis": month_basis,
            "saved_week_minor": saved_week,
            "saved_week_basis": week_basis,
            "budget_total_minor": profile.spending_budget_minor if getattr(profile, "spending_budget_minor", None) is not None else budgets["budget_total_minor"],
            "budget_left_minor": (
                max(0, profile.spending_budget_minor - totals["expense_minor"])
                if getattr(profile, "spending_budget_minor", None) is not None
                else budgets["left_minor"]
            ),
            "earmarked_minor": earmarked,
            "earmarked_warning": earmark_warning(earmarked, liquid),
        },
        "by_category": categories["items"],
        "income_by_category": income_categories["items"],
        "goals": goals,
        "generated_at": datetime.now(ZoneInfo(profile.timezone)).isoformat(timespec="seconds"),
    }


async def savings_summary(conn, profile: Profile, period_key: str) -> dict:
    today = profile.today()
    period = period_bounds(
        period_key,
        week_starts_on=profile.week_starts_on,
        month_start_day=profile.month_start_day,
        today=today,
    )
    totals = await summary(conn, profile.id, period.start, period.end)
    prev = await summary(
        conn, profile.id, period.previous().start, period.previous().end
    )

    basis = "logged_income"
    saved = totals["saved_minor"]
    if totals["income_minor"] == 0 and period.days <= 7 and profile.monthly_income_minor:
        prorated = int(profile.monthly_income_minor * period.days / days_in_month(today))
        saved = prorated - totals["expense_minor"]
        basis = "prorated_declared_income"
    elif totals["income_minor"] == 0:
        basis = "no_income"

    return {
        "period": {
            "key": period.key,
            "from": period.start.isoformat(),
            "to": period.end.isoformat(),
            "label": period.label,
        },
        "saved_minor": saved,
        "income_minor": totals["income_minor"],
        "expense_minor": totals["expense_minor"],
        "basis": basis,
        "previous_saved_minor": prev["saved_minor"],
    }


async def rewards_summary(conn, user_id: uuid.UUID, points_total: int) -> dict:
    cur = await conn.execute(
        """select kind, ref_key, points, badge, goal_id, seen_at, created_at
             from reward_events
            where user_id = %s
            order by created_at desc
            limit 30""",
        (str(user_id),),
    )
    events = [dict(row) for row in await cur.fetchall()]
    badges = sorted({e["badge"] for e in events if e["badge"]})

    weeks = []
    for event in events:
        if event["kind"] in ("weekly_saver", "streak_bonus"):
            key = event["ref_key"]
            if key.startswith("week:"):
                weeks.append(key.removeprefix("week:"))
    streak = 0
    if weeks:
        cursor = max(weeks)
        while cursor in weeks:
            streak += 1
            year, week = cursor.split("-W")
            monday = date.fromisocalendar(int(year), int(week), 1)
            cursor = monday - timedelta(days=7)
            cursor = f"{cursor.isocalendar().year}-W{cursor.isocalendar().week:02d}"

    return {
        "points_total": points_total,
        "badges": badges,
        "streak_weeks": streak,
        "events": [
            {
                "kind": e["kind"],
                "points": e["points"],
                "badge": e["badge"],
                "ref_key": e["ref_key"],
                "seen": e["seen_at"] is not None,
                "created_at": e["created_at"].isoformat(),
            }
            for e in events
        ],
    }


def summary_line_for_dashboard(data: dict) -> str:
    kpis = data["kpis"]
    label = data["period"].get("label") or "this period"
    spent = kpis["expense_minor"]
    income = kpis.get("income_minor", 0)
    salary = kpis.get("salary_minor")

    if income > 0:
        saved = income - spent
        text = f"You earned {format_inr(income)}, spent {format_inr(spent)}, and saved {format_inr(max(0, saved))} in {label}."
    elif salary:
        left = salary - spent
        text = f"Your monthly salary is {format_inr(salary)}. You spent {format_inr(spent)} in {label} ({format_inr(max(0, left))} remaining)."
    else:
        text = f"You spent {format_inr(spent)} in {label}."

    if kpis.get("earmarked_warning"):
        text += " Heads up: your goals earmark more than your liquid balances."
    return text


async def calendar_month(
    conn,
    profile: Profile,
    year: int,
    month: int,
) -> dict:
    start_date = date(year, month, 1)
    if month == 12:
        end_date = date(year + 1, 1, 1)
    else:
        end_date = date(year, month + 1, 1)

    today = profile.today()

    cur_tx = await conn.execute(
        """select t.id, t.type, t.amount_minor, t.txn_date, t.category_id,
                  c.name as category_name, t.payee, t.note, t.created_at
             from transactions t
             left join categories c on c.id = t.category_id and c.user_id = t.user_id
            where t.user_id = %s and t.deleted_at is null
              and t.txn_date >= %s and t.txn_date < %s
            order by t.created_at asc""",
        (str(profile.id), start_date, end_date),
    )
    tx_rows = await cur_tx.fetchall()

    cur_gc = await conn.execute(
        """select gc.id, gc.goal_id, g.name as goal_name, gc.amount_minor,
                  gc.contributed_on, gc.note, gc.created_at
             from goal_contributions gc
             join goals g on g.id = gc.goal_id and g.user_id = gc.user_id
            where gc.user_id = %s
              and gc.contributed_on >= %s and gc.contributed_on < %s
            order by gc.created_at asc""",
        (str(profile.id), start_date, end_date),
    )
    gc_rows = await cur_gc.fetchall()

    days_data: dict[str, dict] = {}
    total_spent_minor = 0
    total_income_minor = 0
    total_goals_minor = 0

    cur_d = start_date
    while cur_d < end_date:
        d_str = cur_d.isoformat()
        days_data[d_str] = {
            "date": d_str,
            "day": cur_d.day,
            "day_of_week": cur_d.weekday(),  # 0=Monday, 6=Sunday
            "spent_minor": 0,
            "income_minor": 0,
            "saved_minor": 0,
            "goals_minor": 0,
            "items": [],
        }
        cur_d += timedelta(days=1)

    for row in tx_rows:
        d_str = row["txn_date"].isoformat()
        amt = int(row["amount_minor"])
        ttype = row["type"]
        if d_str in days_data:
            day_entry = days_data[d_str]
            if ttype == "expense":
                day_entry["spent_minor"] += amt
                total_spent_minor += amt
            elif ttype == "income":
                day_entry["income_minor"] += amt
                total_income_minor += amt

            day_entry["items"].append(
                {
                    "kind": "transaction",
                    "id": str(row["id"]),
                    "type": ttype,
                    "amount_minor": amt,
                    "category": row["category_name"] or "General",
                    "payee": row["payee"],
                    "note": row["note"],
                    "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                }
            )

    for row in gc_rows:
        d_str = row["contributed_on"].isoformat()
        amt = int(row["amount_minor"])
        total_goals_minor += amt
        if d_str in days_data:
            day_entry = days_data[d_str]
            day_entry["goals_minor"] += amt
            day_entry["items"].append(
                {
                    "kind": "goal_contribution",
                    "id": str(row["id"]),
                    "goal_id": str(row["goal_id"]),
                    "goal_name": row["goal_name"],
                    "amount_minor": amt,
                    "note": row["note"],
                    "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                }
            )

    for d_str, d_val in days_data.items():
        d_val["saved_minor"] = d_val["income_minor"] - d_val["spent_minor"]

    total_saved_minor = total_income_minor - total_spent_minor
    salary_minor = profile.monthly_income_minor or 0
    spending_budget_minor = getattr(profile, "spending_budget_minor", None)
    budget_left_minor = None
    if spending_budget_minor is not None:
        budget_left_minor = max(0, spending_budget_minor - total_spent_minor)

    effective_income_minor = total_income_minor if total_income_minor > 0 else salary_minor
    effective_saved_minor = (
        max(0, effective_income_minor - total_spent_minor)
        if effective_income_minor > 0
        else total_saved_minor
    )

    return {
        "year": year,
        "month": month,
        "month_name": start_date.strftime("%B %Y"),
        "today": today.isoformat(),
        "summary": {
            "spent_minor": total_spent_minor,
            "income_minor": total_income_minor,
            "salary_minor": salary_minor,
            "effective_income_minor": effective_income_minor,
            "saved_minor": effective_saved_minor,
            "goals_saved_minor": total_goals_minor,
            "spending_budget_minor": spending_budget_minor,
            "budget_left_minor": budget_left_minor,
        },
        "days": days_data,
    }
