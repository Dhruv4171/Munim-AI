"""Budget business service."""
from __future__ import annotations

import uuid
from typing import Any

from app.domain.models import Profile
from app.domain.periods import Period
from app.domain import insights
from app.safety.validation import rupees_to_paise


class BudgetService:
    """Manages monthly spending limits and category-level budgets."""

    @staticmethod
    async def configure_salary_and_spending_limit(
        conn,
        user_id: uuid.UUID,
        salary_rupees: float | None = None,
        spending_budget_rupees: float | None = None,
        spending_percent: float | None = None,
    ) -> dict[str, Any]:
        """Sets user's monthly salary and/or spending limit."""
        sets = []
        vals = []
        sal_minor = None
        budget_minor = None

        if salary_rupees is not None:
            sal_minor = rupees_to_paise(salary_rupees)
            sets.append("monthly_income_minor = %s")
            vals.append(sal_minor)

        if spending_budget_rupees is not None:
            budget_minor = rupees_to_paise(spending_budget_rupees)
            sets.append("spending_budget_minor = %s")
            vals.append(budget_minor)
        elif spending_percent is not None and sal_minor is not None:
            budget_minor = int(sal_minor * (spending_percent / 100))
            sets.append("spending_budget_minor = %s")
            vals.append(budget_minor)

        if sets:
            vals.append(str(user_id))
            await conn.execute(
                f"update profiles set {', '.join(sets)} where id = %s",
                vals,
            )

        return {
            "salary_minor": sal_minor,
            "spending_budget_minor": budget_minor,
        }

    @staticmethod
    async def get_budget_status(
        conn,
        user_id: uuid.UUID,
        period: Period,
    ) -> dict[str, Any]:
        """Retrieves budget status for a given period."""
        return await insights.budget_status(conn, user_id, period)

