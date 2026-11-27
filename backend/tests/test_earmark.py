from __future__ import annotations

from app.domain.insights import earmark_warning


def test_no_goals_never_warns_even_with_negative_liquid():
    """Regression: a new user with one expense and no income has a negative
    balance, so 0 > -45000 was true and the dashboard claimed goals were
    over-committed when there were no goals at all."""
    assert earmark_warning(earmarked=0, liquid=-45000) is False
    assert earmark_warning(earmarked=0, liquid=0) is False
    assert earmark_warning(earmarked=0, liquid=100000) is False


def test_warns_only_when_goals_hold_more_than_liquid():
    assert earmark_warning(earmarked=200000, liquid=100000) is True
    assert earmark_warning(earmarked=200000, liquid=200000) is False
    assert earmark_warning(earmarked=100000, liquid=200000) is False


def test_earmarking_more_than_a_negative_balance_still_warns():
    """Earmarking anything while overdrawn is a real over-commitment."""
    assert earmark_warning(earmarked=50000, liquid=-45000) is True
