"""Transaction business service."""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from app.domain import transactions as txn_domain
from app.domain.categories import ensure_default_categories, guess_category
from app.domain.models import Profile
from app.safety.validation import rupees_to_paise, paise_to_rupees


class TransactionService:
    """Encapsulates all transaction-related business logic, categorization, and threshold checks."""

    @staticmethod
    async def create_transaction(
        conn,
        profile: Profile,
        txn_type: str,
        amount_rupees: float,
        category: str | None = None,
        account: str | None = None,
        to_account: str | None = None,
        payee: str | None = None,
        note: str | None = None,
        txn_date: date | None = None,
    ) -> dict[str, Any]:
        """Creates an expense, income, or transfer transaction and evaluates budget threshold warnings."""
        amount_minor = rupees_to_paise(amount_rupees)
        when = txn_date or profile.today()

        resolved_cat = category or guess_category(f"{payee or ''} {note or ''}", txn_type) or "General"
        
        # Ensure categories exist
        await ensure_default_categories(conn, profile.id)

        tx_row = await txn_domain.create_transaction(
            conn,
            user_id=profile.id,
            kind=txn_type,
            amount_minor=amount_minor,
            category_name=resolved_cat,
            account_name=account or "Default",
            to_account_name=to_account,
            payee=payee,
            note=note,
            txn_date=when,
        )

        # Evaluate spending budget threshold warning
        overspend_warning = None
        spending_limit_minor = getattr(profile, "spending_budget_minor", None)
        if txn_type == "expense" and spending_limit_minor:
            # Calculate total month spent
            cur = await conn.execute(
                """select coalesce(sum(amount_minor), 0) as total
                     from transactions
                    where user_id = %s and type = 'expense' and deleted_at is null
                      and txn_date >= date_trunc('month', %s::date)
                      and txn_date < (date_trunc('month', %s::date) + interval '1 month')""",
                (str(profile.id), when, when),
            )
            row = await cur.fetchone()
            month_spent = int(row["total"]) if row else amount_minor
            if month_spent > spending_limit_minor:
                over = month_spent - spending_limit_minor
                overspend_warning = {
                    "month_spent_minor": month_spent,
                    "spending_limit_minor": spending_limit_minor,
                    "exceeded_by_minor": over,
                }

        return {
            "transaction": tx_row,
            "overspend_warning": overspend_warning,
        }

    @staticmethod
    async def list_user_transactions(
        conn,
        user_id: uuid.UUID,
        from_date: date,
        to_date: date,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Lists transactions within a date range."""
        return await txn_domain.list_transactions(
            conn,
            user_id=user_id,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
        )

