"""Cash flow quality metrics and 8-pattern capital allocation classifier."""

from __future__ import annotations

from typing import Optional


def classify_capital_allocation(
    cfo: Optional[float],
    cfi: Optional[float],
    cff: Optional[float],
    dividend_payout: Optional[float] = None,
) -> str:
    """Classify CFO/CFI/CFF sign pattern into 8 canonical capital allocation regimes."""
    if cfo is None or cfi is None or cff is None:
        return "Insufficient Data"

    p_cfo = cfo >= 0
    p_cfi = cfi >= 0
    p_cff = cff >= 0

    if p_cfo and not p_cfi and not p_cff:
        if dividend_payout is not None and dividend_payout >= 40.0:
            return "Shareholder Returns (+,-,-)"
        return "Reinvestor & Deleverager (+,-,-)"
    if p_cfo and not p_cfi and p_cff:
        return "Growth Expansion (+,-,+)"
    if p_cfo and p_cfi and not p_cff:
        return "Asset Monetiser & Debt Paydown (+,+,-)"
    if p_cfo and p_cfi and p_cff:
        return "Cash Hoarder (+,+,+)"
    if not p_cfo and not p_cfi and p_cff:
        return "Distress / External Funding (-,-,+)"
    if not p_cfo and p_cfi and p_cff:
        return "Distress / Asset Sale & Raise (-,+,+)"
    if not p_cfo and p_cfi and not p_cff:
        return "Restructuring / Liquidation (-,+,-)"
    return "Cash Burn (-,-,-)"
