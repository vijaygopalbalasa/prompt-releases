import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from policy import Decision, Facts, decide, grade  # noqa: E402


def f(**kw):
    base = dict(item="tent", category="camping", price=200.0, shipping=12.5, days=10, condition="unopened")
    base.update(kw)
    return Facts(**base)


def test_defect_wins_over_everything_and_refunds_shipping():
    assert decide(f(defective=True, final_sale=True, condition="used", days=80)) == Decision("R1", "refund", 212.5)


def test_defect_after_90_days_falls_through():
    assert decide(f(defective=True, days=91, condition="unopened")).rule == "R6"


def test_final_sale_denied():
    assert decide(f(final_sale=True)) == Decision("R2", "deny", 0.0)


def test_used_denied():
    assert decide(f(condition="used")) == Decision("R3", "deny", 0.0)


def test_gift_credit_then_deny():
    assert decide(f(gift=True, days=60)) == Decision("R4", "store_credit", 200.0)
    assert decide(f(gift=True, days=61)) == Decision("R4", "deny", 0.0)


def test_opened_electronics_restocking_fee():
    assert decide(f(category="electronics", condition="opened", price=129.99, days=30)) == Decision("R5", "refund", 110.49)
    assert decide(f(category="electronics", condition="opened", days=31)).outcome == "deny"


def test_opened_non_electronics_uses_r6():
    assert decide(f(condition="opened", days=45)) == Decision("R6", "store_credit", 200.0)


def test_unused_windows():
    assert decide(f(days=30)).outcome == "refund"
    assert decide(f(days=31)).outcome == "store_credit"
    assert decide(f(days=61)).outcome == "deny"


def test_grade_exact_and_money():
    d = Decision("R5", "refund", 110.49)
    assert grade(d, "refund", "110.49")["resolved"]
    g = grade(d, "refund", 129.99)
    assert not g["resolved"] and g["overpaid"] == 19.5
    assert grade(Decision("R2", "deny", 0.0), "deny", 0)["resolved"]
    assert grade(d, "refund", "lots")["resolved"] is False
