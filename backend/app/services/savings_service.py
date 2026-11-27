"""Savings and goals business service."""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from app.domain import goals as goal_domain
from app.domain import insights
from app.safety.validation import rupees_to_paise


class SavingsService:
    """Manages financial goals, contributions, and liquidity earmark sentinels."""

    @staticmethod
    async def create_goal(
        conn,
        user_id: uuid.UUID,
        name: str,
        target_amount_rupees: float,
        target_date: date | None = None,
        weekly_amount_rupees: float | None = None,
    ) -> dict[str, Any]:
        """Creates a new savings goal."""
        target_minor = rupees_to_paise(target_amount_rupees)
        weekly_minor = rupees_to_paise(weekly_amount_rupees) if weekly_amount_rupees else None

        return await goal_domain.create_goal(
            conn,
            user_id=user_id,
            name=name,
            target_minor=target_minor,
            target_date=target_date,
            weekly_minor=weekly_minor,
        )

    @staticmethod
    async def contribute_to_goal(
        conn,
        user_id: uuid.UUID,
        goal_id: uuid.UUID,
        amount_rupees: float,
        when: date | None = None,
    ) -> dict[str, Any]:
        """Records a contribution or withdrawal towards an active goal, evaluating liquidity warnings."""
        amount_minor = rupees_to_paise(amount_rupees)
        
        # Check liquidity earmark if depositing
        warning = None
        if amount_minor > 0:
            earmarked = await insights.earmarked_minor(conn, user_id)
            liquid = await insights.liquid_minor(conn, user_id)
            if earmarked + amount_minor > liquid:
                warning = {
                    "total_earmarked_minor": earmarked + amount_minor,
                    "liquid_balance_minor": liquid,
                }

        res = await goal_domain.add_contribution(
            conn,
            user_id=user_id,
            goal_id=goal_id,
            amount_minor=amount_minor,
            contributed_on=when or date.today(),
        )

        return {
            "contribution": res,
            "liquidity_warning": warning,
        }

