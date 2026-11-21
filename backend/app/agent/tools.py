from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from ..domain import insights, pending as pending_domain
from ..domain import transactions as txn_domain
from ..domain.categories import resolve_account, resolve_category
from ..domain.goals import (
    add_contribution,
    create_goal,
    find_goal,
    get_goal,
    list_goal_names,
)
from ..domain.models import Profile
from ..domain.money import format_inr, rupees_to_paise
from ..domain.periods import Period, period_bounds
from . import cards

PeriodKey = Literal[
    "today",
    "this_week",
    "last_week",
    "this_month",
    "last_month",
    "this_quarter",
    "this_year",
    "last_year",
    "custom",
]


class ToolError(Exception):
    pass


@dataclass
class ToolResult:
    cards: list[dict] = field(default_factory=list)
    summary: str = ""
    tool: str | None = None


@dataclass
class Ctx:
    conn: Any
    profile: Profile
    user_id: uuid.UUID


class GetDashboardArgs(BaseModel):
    period: PeriodKey = "this_month"
    from_date: date | None = None
    to_date: date | None = None


class GetSpendingArgs(BaseModel):
    period: PeriodKey = "this_month"
    from_date: date | None = None
    to_date: date | None = None
    type: Literal["expense", "income"] = "expense"
    top_n: int = Field(default=6, ge=1, le=10)


class GetSavingsArgs(BaseModel):
    period: Literal["this_week", "last_week", "this_month", "last_month"] = "this_month"


class GetBudgetArgs(BaseModel):
    month: str | None = None
    category: str | None = None


class ListTxArgs(BaseModel):
    period: PeriodKey = "this_month"
    from_date: date | None = None
    to_date: date | None = None
    category: str | None = None
    payee: str | None = None
    query: str | None = None
    min_amount: float | None = None
    max_amount: float | None = None
    limit: int = Field(default=10, ge=1, le=20)


class GetGoalsArgs(BaseModel):
    goal: str | None = None


class GetRewardsArgs(BaseModel):
    pass


class GetBalancesArgs(BaseModel):
    pass


class ProposeTxArgs(BaseModel):
    type: Literal["expense", "income", "transfer"]
    amount: float = Field(gt=0)
    category: str | None = None
    account: str | None = None
    to_account: str | None = None
    payee: str | None = None
    note: str | None = None
    date: str | None = None


class ProposeEditArgs(BaseModel):
    transaction_id: int
    amount: float | None = Field(default=None, gt=0)
    category: str | None = None
    account: str | None = None
    payee: str | None = None
    note: str | None = None
    date: str | None = None


class ProposeDeleteArgs(BaseModel):
    transaction_id: int


class ProposeBudgetArgs(BaseModel):
    category: str
    amount: float = Field(ge=0)
    from_month: str | None = None


class ProposeGoalArgs(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    target_amount: float = Field(gt=0)
    target_date: str | None = None
    weekly_amount: float | None = Field(default=None, gt=0)


class ProposeContributionArgs(BaseModel):
    goal: str
    amount: float
    date: str | None = None


MODELS: dict[str, type[BaseModel]] = {
    "get_dashboard": GetDashboardArgs,
    "get_spending_by_category": GetSpendingArgs,
    "get_savings_summary": GetSavingsArgs,
    "get_budget_status": GetBudgetArgs,
    "list_transactions": ListTxArgs,
    "get_goals": GetGoalsArgs,
    "get_rewards": GetRewardsArgs,
    "get_account_balances": GetBalancesArgs,
    "propose_transaction": ProposeTxArgs,
    "propose_transaction_edit": ProposeEditArgs,
    "propose_transaction_delete": ProposeDeleteArgs,
    "propose_budget": ProposeBudgetArgs,
    "propose_goal": ProposeGoalArgs,
    "propose_goal_contribution": ProposeContributionArgs,
}

WRITE_TOOLS = {name for name in MODELS if name.startswith("propose_")}

TOOL_SPECS: list[dict] = [
    {
        "name": "get_dashboard",
        "kind": "read",
        "description": "Income, spending, savings, budgets, category breakdown and goals for a period.",
        "model": GetDashboardArgs,
    },
    {
        "name": "get_spending_by_category",
        "kind": "read",
        "description": "Spending or income grouped by category, with share and change.",
        "model": GetSpendingArgs,
    },
    {
        "name": "get_savings_summary",
        "kind": "read",
        "description": "Saved this week or month, and the basis used.",
        "model": GetSavingsArgs,
    },
    {
        "name": "get_budget_status",
        "kind": "read",
        "description": "Budget, spent, remaining and percent used for the current month.",
        "model": GetBudgetArgs,
    },
    {
        "name": "list_transactions",
        "kind": "read",
        "description": "Find transactions by period, category, payee or text; also how to find a transaction id.",
        "model": ListTxArgs,
    },
    {
        "name": "get_goals",
        "kind": "read",
        "description": "Progress of all savings goals, or one goal by name.",
        "model": GetGoalsArgs,
    },
    {
        "name": "get_rewards",
        "kind": "read",
        "description": "Points, badges and the weekly-saving streak.",
        "model": GetRewardsArgs,
    },
    {
        "name": "get_account_balances",
        "kind": "read",
        "description": "Balance of each account.",
        "model": GetBalancesArgs,
    },
    {
        "name": "propose_transaction",
        "kind": "write",
        "description": "Draft an expense, income or transfer. Nothing is saved until the user confirms.",
        "model": ProposeTxArgs,
    },
    {
        "name": "propose_transaction_edit",
        "kind": "write",
        "description": "Draft a change to an existing transaction. Nothing is saved until the user confirms.",
        "model": ProposeEditArgs,
    },
    {
        "name": "propose_transaction_delete",
        "kind": "write",
        "description": "Draft deleting a transaction. Nothing is deleted until the user confirms.",
        "model": ProposeDeleteArgs,
    },
    {
        "name": "propose_budget",
        "kind": "write",
        "description": "Draft a monthly budget for a category. The user confirms.",
        "model": ProposeBudgetArgs,
    },
    {
        "name": "propose_goal",
        "kind": "write",
        "description": "Draft a savings goal with an optional target date and weekly plan. The user confirms.",
        "model": ProposeGoalArgs,
    },
    {
        "name": "propose_goal_contribution",
        "kind": "write",
        "description": "Draft adding money to a goal, or withdrawing with a negative amount. The user confirms.",
        "model": ProposeContributionArgs,
    },
]


def catalog() -> list[dict]:
    out = []
    for spec in TOOL_SPECS:
        schema = spec["model"].model_json_schema()
        properties = schema.get("properties", {})
        out.append(
            {
                "name": spec["name"],
                "description": spec["description"],
                "parameters": {
                    key: value.get("description") or value.get("type") or "string"
                    for key, value in properties.items()
                },
            }
        )
    return out


def validate_args(name: str, args: dict) -> BaseModel:
    model = MODELS.get(name)
    if model is None:
        raise ToolError(f"unknown tool: {name}")
    try:
        return model.model_validate(args or {})
    except ValidationError as exc:
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first.get("loc", ()))
        raise ToolError(f"{location}: {first['msg']}") from exc


def _period(ctx: Ctx, key: str, from_date: date | None = None, to_date: date | None = None) -> Period:
    return period_bounds(
        key,
        week_starts_on=ctx.profile.week_starts_on,
        month_start_day=ctx.profile.month_start_day,
        today=ctx.profile.today(),
        from_date=from_date,
        to_date=to_date,
    )


def _period_dict(period: Period) -> dict:
    return {
        "key": period.key,
        "from": period.start.isoformat(),
        "to": period.end.isoformat(),
        "label": period.label,
    }


def _parse_date(value: str | None, today: date) -> date:
    if not value or value == "today":
        return today
    if value == "yesterday":
        return today - timedelta(days=1)
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ToolError(f"I couldn't read the date {value!r}.") from exc


async def run_read(ctx: Ctx, name: str, args: BaseModel) -> ToolResult:
    if name == "get_dashboard":
        assert isinstance(args, GetDashboardArgs)
        data = await insights.dashboard(
            ctx.conn, ctx.profile, args.period, args.from_date, args.to_date
        )
        return ToolResult(
            [cards.dashboard(data)], insights.summary_line_for_dashboard(data), name
        )

    if name == "get_spending_by_category":
        assert isinstance(args, GetSpendingArgs)
        period = _period(ctx, args.period, args.from_date, args.to_date)
        data = await insights.by_category(
            ctx.conn, ctx.user_id, period, args.type, args.top_n
        )
        if not data["items"]:
            return ToolResult(
                [cards.spending_by_category(data)],
                f"No {args.type} in {period.label}.",
                name,
            )
        top = data["items"][0]
        summary = (
            f"You spent {format_inr(data['total_minor'])} across "
            f"{len(data['items'])} categories; {top['category']} was the largest "
            f"at {format_inr(top['spent_minor'])}."
        )
        return ToolResult([cards.spending_by_category(data)], summary, name)

    if name == "get_savings_summary":
        assert isinstance(args, GetSavingsArgs)
        data = await insights.savings_summary(ctx.conn, ctx.profile, args.period)
        if data["basis"] == "no_income":
            summary = "No income is logged for that period. Add your monthly income to see savings."
        elif data["basis"] == "prorated_declared_income":
            summary = (
                f"You saved {format_inr(data['saved_minor'])} in {data['period']['label']}, "
                "based on your declared monthly income."
            )
        else:
            summary = f"You saved {format_inr(data['saved_minor'])} in {data['period']['label']}."
        return ToolResult([cards.savings_summary(data)], summary, name)

    if name == "get_budget_status":
        assert isinstance(args, GetBudgetArgs)
        period = _period(ctx, "this_month")
        data = await insights.budget_status(ctx.conn, ctx.user_id, period)
        if not data["items"]:
            return ToolResult(
                [
                    cards.budget_status(data),
                    cards.quick_replies(["Set a budget", "Show spending"]),
                ],
                "You haven't set any budgets yet.",
                name,
            )
        summary = (
            f"{format_inr(data['left_minor'])} left of "
            f"{format_inr(data['budget_total_minor'])} across {len(data['items'])} budgets."
        )
        return ToolResult([cards.budget_status(data)], summary, name)

    if name == "list_transactions":
        assert isinstance(args, ListTxArgs)
        period = _period(ctx, args.period, args.from_date, args.to_date)
        items = await txn_domain.list_transactions(
            ctx.conn,
            ctx.user_id,
            period.start,
            period.end,
            kind=None,
            category=args.category,
            payee=args.payee,
            query=args.query,
            min_minor=rupees_to_paise(args.min_amount) if args.min_amount else None,
            max_minor=rupees_to_paise(args.max_amount) if args.max_amount else None,
            limit=args.limit,
        )
        summary = (
            f"Found {len(items)} transactions in {period.label}."
            if items
            else f"No transactions match in {period.label}."
        )
        return ToolResult([cards.transaction_list(_period_dict(period), items)], summary, name)

    if name == "get_goals":
        assert isinstance(args, GetGoalsArgs)
        rows = await insights.goal_rows(ctx.conn, ctx.user_id, ctx.profile.today())
        if args.goal:
            match = await find_goal(ctx.conn, ctx.user_id, args.goal)
            if match is None:
                names = await list_goal_names(ctx.conn, ctx.user_id)
                if names:
                    return ToolResult(
                        [cards.quick_replies(names)],
                        f"I couldn't find a goal called {args.goal!r}. Which one?",
                        name,
                    )
                return ToolResult([], "You don't have any goals yet.", name)
            rows = [row for row in rows if row["id"] == match["id"]]
        if not rows:
            return ToolResult(
                [cards.quick_replies(["Create a goal", "Show dashboard"])],
                "You don't have any goals yet. Try “save 30000 for a Goa trip by March”.",
                name,
            )
        return ToolResult(
            [cards.goal_progress(row) for row in rows],
            f"You have {len(rows)} goal{'s' if len(rows) != 1 else ''}.",
            name,
        )

    if name == "get_rewards":
        data = await insights.rewards_summary(
            ctx.conn, ctx.user_id, ctx.profile.points_total
        )
        summary = (
            f"You have {data['points_total']} points and a "
            f"{data['streak_weeks']}-week saving streak."
        )
        return ToolResult([cards.rewards_summary(data)], summary, name)

    if name == "get_account_balances":
        cur = await ctx.conn.execute(
            """select account_id, name, type, balance_minor
                 from account_balances where user_id = %s order by account_id""",
            (str(ctx.user_id),),
        )
        rows = [
            {
                "account_id": row["account_id"],
                "name": row["name"],
                "type": row["type"],
                "balance_minor": int(row["balance_minor"]),
            }
            for row in await cur.fetchall()
        ]
        total = sum(row["balance_minor"] for row in rows)
        return ToolResult(
            [cards.account_balances(rows, total)],
            f"Your accounts hold {format_inr(total)} in total.",
            name,
        )

    raise ToolError(f"unknown read tool: {name}")


async def propose(ctx: Ctx, name: str, args: BaseModel) -> ToolResult:
    today = ctx.profile.today()

    if name == "propose_transaction":
        assert isinstance(args, ProposeTxArgs)
        amount = rupees_to_paise(args.amount)
        when = _parse_date(args.date, today)
        if args.type == "transfer":
            if not args.to_account:
                raise ToolError("A transfer needs a destination account.")
            source = await resolve_account(ctx.conn, ctx.user_id, args.account)
            destination = await resolve_account(ctx.conn, ctx.user_id, args.to_account)
            preview = {
                "type": "transfer",
                "amount_minor": amount,
                "account": source[1],
                "to_account": destination[1],
                "payee": args.payee,
                "note": args.note,
                "txn_date": when.isoformat(),
            }
        else:
            category = await resolve_category(ctx.conn, ctx.user_id, args.type, args.category)
            account = await resolve_account(ctx.conn, ctx.user_id, args.account)
            preview = {
                "type": args.type,
                "amount_minor": amount,
                "category": category[1],
                "account": account[1],
                "payee": args.payee,
                "note": args.note,
                "txn_date": when.isoformat(),
            }

        pending_id = await pending_domain.create(
            ctx.conn, ctx.user_id, "create_transaction", preview
        )
        label = "income" if args.type == "income" else args.type
        summary = (
            f"Drafted {format_inr(amount)} as {label}"
            + (f" under {preview.get('category')}" if preview.get("category") else "")
            + ". Confirm to save it."
        )
        return ToolResult([cards.confirmation(pending_id, "create_transaction", preview)], summary, name)

    if name == "propose_transaction_delete":
        assert isinstance(args, ProposeDeleteArgs)
        txn = await txn_domain.get_transaction(ctx.conn, ctx.user_id, args.transaction_id)
        if txn is None:
            return ToolResult([], "I couldn't find that transaction.", name)
        pending_id = await pending_domain.create(
            ctx.conn, ctx.user_id, "delete_transaction", {"transaction_id": txn["id"]}
        )
        summary = (
            f"Drafted deleting {format_inr(txn['amount_minor'])} "
            f"from {txn['txn_date']}. Confirm to delete it."
        )
        return ToolResult(
            [cards.confirmation(pending_id, "delete_transaction", txn)], summary, name
        )

    if name == "propose_transaction_edit":
        assert isinstance(args, ProposeEditArgs)
        txn = await txn_domain.get_transaction(ctx.conn, ctx.user_id, args.transaction_id)
        if txn is None:
            return ToolResult([], "I couldn't find that transaction.", name)
        changes: dict = {}
        if args.amount is not None:
            changes["amount_minor"] = rupees_to_paise(args.amount)
        if args.category:
            changes["category_id"] = (
                await resolve_category(ctx.conn, ctx.user_id, txn["type"], args.category)
            )[0]
        if args.account:
            changes["account_id"] = (
                await resolve_account(ctx.conn, ctx.user_id, args.account)
            )[0]
        if args.payee is not None:
            changes["payee"] = args.payee
        if args.note is not None:
            changes["note"] = args.note
        if args.date:
            changes["txn_date"] = _parse_date(args.date, today).isoformat()
        if not changes:
            return ToolResult([], "Nothing to change yet.", name)
        pending_id = await pending_domain.create(
            ctx.conn,
            ctx.user_id,
            "edit_transaction",
            {"transaction_id": txn["id"], "changes": changes},
        )
        return ToolResult(
            [
                cards.confirmation(
                    pending_id,
                    "edit_transaction",
                    {"before": txn, "changes": changes},
                )
            ],
            "Drafted the change. Confirm to apply it.",
            name,
        )

    if name == "propose_budget":
        assert isinstance(args, ProposeBudgetArgs)
        category = await resolve_category(ctx.conn, ctx.user_id, "expense", args.category)
        month = (
            date.fromisoformat(args.from_month).replace(day=1)
            if args.from_month
            else today.replace(day=1)
        )
        payload = {
            "category_id": category[0],
            "category": category[1],
            "amount_minor": rupees_to_paise(args.amount),
            "effective_month": month.isoformat(),
        }
        pending_id = await pending_domain.create(
            ctx.conn, ctx.user_id, "create_budget", payload
        )
        return ToolResult(
            [
                cards.confirmation(
                    pending_id,
                    "create_budget",
                    {
                        "category": category[1],
                        "amount_minor": payload["amount_minor"],
                        "month": month.strftime("%b %Y"),
                    },
                )
            ],
            f"Drafted a {format_inr(payload['amount_minor'])} budget for {category[1]}.",
            name,
        )

    if name == "propose_goal":
        assert isinstance(args, ProposeGoalArgs)
        target = rupees_to_paise(args.target_amount)
        target_date = _parse_date(args.target_date, today) if args.target_date else None
        weekly = rupees_to_paise(args.weekly_amount) if args.weekly_amount else None
        payload = {
            "name": args.name.strip(),
            "target_minor": target,
            "target_date": target_date.isoformat() if target_date else None,
            "weekly_minor": weekly,
        }
        pending_id = await pending_domain.create(
            ctx.conn, ctx.user_id, "create_goal", payload
        )
        summary = f"Drafted a goal: {payload['name']} for {format_inr(target)}."
        return ToolResult(
            [cards.confirmation(pending_id, "create_goal", payload)], summary, name
        )

    if name == "propose_goal_contribution":
        assert isinstance(args, ProposeContributionArgs)
        goal = await find_goal(ctx.conn, ctx.user_id, args.goal)
        if goal is None:
            names = await list_goal_names(ctx.conn, ctx.user_id)
            if names:
                return ToolResult(
                    [cards.quick_replies(names)],
                    f"I couldn't find a goal called {args.goal!r}. Which one?",
                    name,
                )
            return ToolResult([], "You don't have any goals yet.", name)
        amount = rupees_to_paise(args.amount)
        if amount == 0:
            raise ToolError("The amount can't be zero.")
        when = _parse_date(args.date, today)
        payload = {
            "goal_id": goal["id"],
            "goal_name": goal["name"],
            "amount_minor": amount,
            "on": when.isoformat(),
        }
        warning = None
        if amount > 0:
            earmarked = await insights.earmarked_minor(ctx.conn, ctx.user_id)
            liquid = await insights.liquid_minor(ctx.conn, ctx.user_id)
            if earmarked + amount > liquid:
                warning = (
                    f"This earmarks {format_inr(earmarked + amount)} across goals, "
                    f"more than your {format_inr(liquid)} in cash, bank and wallet accounts."
                )
        pending_id = await pending_domain.create(
            ctx.conn, ctx.user_id, "goal_contribution", payload
        )
        verb = "adding" if amount > 0 else "withdrawing"
        summary = f"Drafted {verb} {format_inr(abs(amount))} {'to' if amount > 0 else 'from'} {goal['name']}."
        return ToolResult(
            [
                cards.confirmation(
                    pending_id,
                    "goal_contribution",
                    {
                        "goal": goal["name"],
                        "amount_minor": amount,
                        "on": when.isoformat(),
                    },
                    warning=warning,
                )
            ],
            summary,
            name,
        )

    raise ToolError(f"unknown write tool: {name}")


async def apply_pending(ctx: Ctx, action: str, args: dict) -> ToolResult:
    if action == "create_transaction":
        kind = args["type"]
        account_id, account_name = await resolve_account(
            ctx.conn, ctx.user_id, args.get("account")
        )
        if kind == "transfer":
            destination_id, destination_name = await resolve_account(
                ctx.conn, ctx.user_id, args.get("to_account")
            )
            txn = await txn_domain.insert_transaction(
                ctx.conn,
                ctx.user_id,
                kind="transfer",
                amount_minor=int(args["amount_minor"]),
                txn_date=date.fromisoformat(args["txn_date"]),
                account_id=account_id,
                category_id=None,
                transfer_account_id=destination_id,
                payee=args.get("payee"),
                note=args.get("note"),
            )
            summary = (
                f"Moved {format_inr(txn['amount_minor'])} from {account_name} "
                f"to {destination_name}."
            )
        else:
            category_id, category_name = await resolve_category(
                ctx.conn, ctx.user_id, kind, args.get("category")
            )
            txn = await txn_domain.insert_transaction(
                ctx.conn,
                ctx.user_id,
                kind=kind,
                amount_minor=int(args["amount_minor"]),
                txn_date=date.fromisoformat(args["txn_date"]),
                account_id=account_id,
                category_id=category_id,
                payee=args.get("payee"),
                note=args.get("note"),
            )
            verb = "Saved" if kind == "expense" else "Logged"
            summary = f"{verb} {format_inr(txn['amount_minor'])} under {category_name}."

        month = _period(ctx, "this_month")
        budgets = await insights.budget_status(ctx.conn, ctx.user_id, month)
        result_cards = [cards.budget_status(budgets)] if budgets["items"] else []
        return ToolResult(result_cards, summary, "create_transaction")

    if action == "create_goal":
        goal = await create_goal(
            ctx.conn,
            ctx.user_id,
            name=args["name"],
            target_minor=int(args["target_minor"]),
            target_date=date.fromisoformat(args["target_date"]) if args.get("target_date") else None,
            weekly_minor=int(args["weekly_minor"]) if args.get("weekly_minor") else None,
        )
        summary = f"Created {goal['name']}, target {format_inr(goal['target_minor'])}."
        return ToolResult([cards.goal_progress(goal)], summary, "create_goal")

    if action == "goal_contribution":
        contribution = await add_contribution(
            ctx.conn,
            ctx.user_id,
            goal_id=int(args["goal_id"]),
            amount_minor=int(args["amount_minor"]),
            on=date.fromisoformat(args["on"]),
        )
        goal = await get_goal(ctx.conn, ctx.user_id, int(args["goal_id"]))
        result_cards = [cards.goal_progress(goal)] if goal else []
        result_cards.extend(cards.reward(event) for event in contribution["events"])
        amount = int(args["amount_minor"])
        if goal:
            verb = "Added" if amount > 0 else "Withdrew"
            summary = (
                f"{verb} {format_inr(abs(amount))} {'to' if amount > 0 else 'from'} "
                f"{goal['name']}. Saved {format_inr(goal['saved_minor'])} of "
                f"{format_inr(goal['target_minor'])}."
            )
        else:
            summary = "Contribution saved."
        return ToolResult(result_cards, summary, "goal_contribution")

    if action == "create_budget":
        await ctx.conn.execute(
            """insert into budgets (user_id, category_id, amount_minor, effective_month)
               values (%s, %s, %s, %s)
               on conflict (user_id, category_id, effective_month)
               do update set amount_minor = excluded.amount_minor""",
            (
                str(ctx.user_id),
                int(args["category_id"]),
                int(args["amount_minor"]),
                date.fromisoformat(args["effective_month"]),
            ),
        )
        month = _period(ctx, "this_month")
        data = await insights.budget_status(ctx.conn, ctx.user_id, month)
        summary = f"Set a {format_inr(int(args['amount_minor']))} budget for {args['category']}."
        return ToolResult([cards.budget_status(data)], summary, "create_budget")

    if action == "delete_transaction":
        txn = await txn_domain.soft_delete(
            ctx.conn, ctx.user_id, int(args["transaction_id"])
        )
        if txn is None:
            return ToolResult([], "That transaction was already gone.", "delete_transaction")
        summary = f"Deleted {format_inr(txn['amount_minor'])} from {txn['txn_date']}."
        return ToolResult([], summary, "delete_transaction")

    if action == "edit_transaction":
        txn = await txn_domain.update_transaction(
            ctx.conn, ctx.user_id, int(args["transaction_id"]), args["changes"]
        )
        if txn is None:
            return ToolResult([], "That transaction was already gone.", "edit_transaction")
        summary = f"Updated the {format_inr(txn['amount_minor'])} transaction on {txn['txn_date']}."
        return ToolResult([], summary, "edit_transaction")

    raise ToolError(f"unknown pending action: {action}")
