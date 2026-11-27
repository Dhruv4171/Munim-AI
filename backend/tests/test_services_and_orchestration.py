"""Tests for the new modular services, safety, and orchestration layers."""
import pytest
from app.safety.validation import rupees_to_paise, paise_to_rupees, validate_amount, validate_date
from app.safety.grounding import verify_grounding
from app.safety.idempotency import check_and_set_idempotency


def test_safety_validation():
    assert rupees_to_paise(100) == 10000
    assert rupees_to_paise(19.99) == 1999
    assert paise_to_rupees(10000) == 100.0
    assert paise_to_rupees(1999) == 19.99

    assert validate_amount(500) == 500.0
    with pytest.raises(ValueError):
        validate_amount(-10)


def test_safety_grounding():
    # Write tool with amount mentioned in message -> Grounded
    assert verify_grounding("propose_transaction", {"amount": 250}, "spent 250 on chai") is True
    
    # Write tool with colloquial number -> Grounded
    assert verify_grounding("propose_transaction", {"amount": 150000}, "dedh lakh invest kiya") is True

    # Hallucinated write when user just said 'hello' -> Rejected
    assert verify_grounding("propose_transaction", {"amount": 500}, "hello") is False

    # Read-only tools are always safe
    assert verify_grounding("get_dashboard", {}, "hello") is True


def test_idempotency_sliding_window():
    user = "user-123"
    msg = "spent 200 on chai"
    
    # First submission succeeds
    assert check_and_set_idempotency(user, msg) is True
    
    # Immediate duplicate within window is caught and suppressed
    assert check_and_set_idempotency(user, msg) is False

