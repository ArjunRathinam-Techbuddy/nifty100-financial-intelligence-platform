"""Compound Annual Growth Rate (CAGR) calculator with edge-case flags."""

from __future__ import annotations

from typing import Optional, Tuple


def compute_cagr(
    base_val: Optional[float],
    end_val: Optional[float],
    years: int,
) -> Tuple[Optional[float], Optional[str]]:
    """Compute annualised CAGR (%) and return (value, flag) per Section 23.1 rules."""
    if years < 3:
        return None, "INSUFFICIENT"
    if base_val is None or end_val is None:
        return None, "INSUFFICIENT"
    try:
        b = float(base_val)
        e = float(end_val)
    except (TypeError, ValueError):
        return None, "INSUFFICIENT"

    if b != b or e != e:  # NaN check
        return None, "INSUFFICIENT"
    if b == 0.0:
        return None, "ZERO_BASE"
    if b < 0.0 and e > 0.0:
        return None, "TURNAROUND"
    if b > 0.0 and e < 0.0:
        return None, "DECLINE_TO_LOSS"
    if b < 0.0 and e < 0.0:
        return None, "BOTH_NEGATIVE"

    cagr = ((e / b) ** (1.0 / years) - 1.0) * 100.0
    return round(cagr, 2), None
