"""Integer paise money primitives and deterministic rounding helpers.

All monetary amounts in Flex Line are stored and computed in integer paise
(1 INR = 100 paise). Floating-point arithmetic is forbidden for money.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import NewType

Paise = NewType("Paise", int)

PAISE_PER_RUPEE = 100


def to_paise(amount: int) -> Paise:
    """Validate and wrap an integer paise amount."""
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise TypeError("Money amount must be an integer number of paise")
    return Paise(amount)


def rupees_to_paise(rupees: int | Decimal) -> Paise:
    """Convert whole rupees or a Decimal rupee value to integer paise."""
    if isinstance(rupees, bool):
        raise TypeError("Rupee amount cannot be a boolean")
    if isinstance(rupees, int):
        return Paise(rupees * PAISE_PER_RUPEE)
    quantized = (rupees * PAISE_PER_RUPEE).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return Paise(int(quantized))


def bps_of(amount: Paise, bps: int) -> Paise:
    """Compute basis points (1/100th of a percent) of a paise amount with half-up rounding."""
    if isinstance(bps, bool) or not isinstance(bps, int) or bps < 0:
        raise ValueError("Basis points must be a non-negative integer")
    raw = Decimal(amount) * Decimal(bps) / Decimal(10_000)
    return Paise(int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def pct_of(amount: Paise, pct_bps: int) -> Paise:
    """Alias for basis-points share calculation (e.g. 1000 bps = 10%)."""
    return bps_of(amount, pct_bps)


def format_inr(amount: Paise) -> str:
    """Format paise as whole-rupee INR with Indian digit grouping (e.g. ₹1,00,000)."""
    negative = amount < 0
    rupees = abs(amount) // PAISE_PER_RUPEE
    s = str(rupees)
    if len(s) <= 3:
        grouped = s
    else:
        last_three = s[-3:]
        rest = s[:-3]
        parts: list[str] = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last_three
    prefix = "-₹" if negative else "₹"
    return f"{prefix}{grouped}"
