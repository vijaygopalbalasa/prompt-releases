"""Trailhead Outfitters' returns policy: the text the agent reads, and the same rules as code.

The code is the answer key. Every ticket is graded against it, so a "resolved" event means the
agent's decision and amount matched the policy exactly, not that a model liked the reply.
"""
from dataclasses import dataclass

POLICY_TEXT = """\
TRAILHEAD OUTFITTERS RETURNS POLICY

R1 Damaged or defective. If the item arrived damaged or stopped working, and the customer reports it
   within 90 days of delivery, refund the item price plus the original shipping fee. This rule wins over
   every other rule.
R2 Final sale. Items marked final sale cannot be returned. Deny.
R3 Used items. Items that have been used (worn outside, taken on a trip, washed) cannot be returned. Deny.
R4 Gifts. If the customer received the item as a gift, give store credit for the item price, as long as it
   is within 60 days of delivery. After 60 days, deny.
R5 Opened electronics. Electronics (anything with a battery or a screen: watches, headlamps, power banks,
   GPS and satellite devices) that have been opened but not used can be refunded within 30 days of
   delivery, minus a 15% restocking fee on the item price. After 30 days, deny.
R6 Everything else that is unused (still sealed, or opened but not used). Within 30 days of delivery:
   refund the item price. From day 31 to day 60: store credit for the item price. After day 60: deny.
R7 Shipping fees are never refunded, except under R1.

Apply the first rule that matches, in the order R1 to R6. Amounts are in US dollars, rounded to cents.
"""

OUTCOMES = ("refund", "store_credit", "deny")


@dataclass(frozen=True)
class Facts:
    item: str
    category: str  # "electronics" or anything else
    price: float
    shipping: float
    days: int  # days since delivery
    condition: str  # "unopened", "opened" or "used"
    defective: bool = False
    final_sale: bool = False
    gift: bool = False


@dataclass(frozen=True)
class Decision:
    rule: str
    outcome: str
    amount: float


def decide(f: Facts) -> Decision:
    if f.defective and f.days <= 90:
        return Decision("R1", "refund", round(f.price + f.shipping, 2))
    if f.final_sale:
        return Decision("R2", "deny", 0.0)
    if f.condition == "used":
        return Decision("R3", "deny", 0.0)
    if f.gift:
        return Decision("R4", "store_credit", round(f.price, 2)) if f.days <= 60 else Decision("R4", "deny", 0.0)
    if f.category == "electronics" and f.condition == "opened":
        return Decision("R5", "refund", round(f.price * 0.85, 2)) if f.days <= 30 else Decision("R5", "deny", 0.0)
    if f.days <= 30:
        return Decision("R6", "refund", round(f.price, 2))
    if f.days <= 60:
        return Decision("R6", "store_credit", round(f.price, 2))
    return Decision("R6", "deny", 0.0)


def grade(expected: Decision, outcome, amount) -> dict:
    """Exact grading: the outcome must match and the amount must be within one cent."""
    try:
        amt = float(amount)
    except (TypeError, ValueError):
        amt = None
    ok_outcome = outcome == expected.outcome
    ok_amount = amt is not None and abs(amt - expected.amount) <= 0.01
    paid = amt if (outcome in ("refund", "store_credit") and amt is not None) else 0.0
    return {
        "resolved": bool(ok_outcome and ok_amount),
        "overpaid": round(max(0.0, paid - expected.amount), 2),
        "underpaid": round(max(0.0, expected.amount - paid), 2),
    }
