from __future__ import annotations


def card(kind: str, data: dict) -> dict:
    return {"type": kind, "version": 1, "data": data}


def confirmation(
    pending_id: int,
    action: str,
    preview: dict,
    warning: str | None = None,
) -> dict:
    data = {
        "pending_action_id": pending_id,
        "action": action,
        "preview": preview,
        "buttons": ["confirm", "edit", "cancel"],
    }
    if warning:
        data["warning"] = warning
    return card("confirmation", data)


def dashboard(data: dict) -> dict:
    return card("dashboard", data)


def spending_by_category(data: dict) -> dict:
    return card("spending_by_category", data)


def savings_summary(data: dict) -> dict:
    return card("savings_summary", data)


def budget_status(data: dict) -> dict:
    return card("budget_status", data)


def transaction_list(period: dict, items: list[dict]) -> dict:
    return card("transaction_list", {"period": period, "items": items})


def goal_progress(goal: dict) -> dict:
    return card("goal_progress", goal)


def account_balances(rows: list[dict], total_minor: int) -> dict:
    return card("account_balances", {"items": rows, "total_minor": total_minor})


def rewards_summary(data: dict) -> dict:
    return card("rewards_summary", data)


def reward(event: dict) -> dict:
    return card(
        "reward",
        {
            "kind": event["kind"],
            "points": event["points"],
            "badge": event.get("badge"),
        },
    )


def quick_replies(chips: list[str]) -> dict:
    return card(
        "quick_replies",
        {"chips": [{"label": chip, "text": chip} for chip in chips]},
    )
