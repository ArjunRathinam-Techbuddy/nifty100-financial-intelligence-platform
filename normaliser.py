"""Normalisation utilities for tickers, financial years, and raw Excel frames."""

from __future__ import annotations

import re
from typing import Optional

import pandas as pd

MONTH_MAP = {
    "jan": "01", "january": "01",
    "feb": "02", "february": "02",
    "mar": "03", "march": "03",
    "apr": "04", "april": "04",
    "may": "05",
    "jun": "06", "june": "06",
    "jul": "07", "july": "07",
    "aug": "08", "august": "08",
    "sep": "09", "sept": "09", "september": "09",
    "oct": "10", "october": "10",
    "nov": "11", "november": "11",
    "dec": "12", "december": "12",
}


def normalize_ticker(raw_ticker: object) -> Optional[str]:
    """Normalise company ticker to uppercase stripped NSE symbol."""
    if raw_ticker is None or (isinstance(raw_ticker, float) and pd.isna(raw_ticker)):
        return None
    cleaned = str(raw_ticker).strip().upper()
    if not cleaned or cleaned in {"NAN", "NONE", "NULL"}:
        return None
    return cleaned


def normalize_year(raw_year: object) -> str:
    """Standardise raw financial year labels into 'YYYY-MM' format or 'PARSE_ERROR'."""
    if raw_year is None or (isinstance(raw_year, float) and pd.isna(raw_year)):
        return "PARSE_ERROR"
    text = str(raw_year).strip()
    if not text:
        return "PARSE_ERROR"

    if re.fullmatch(r"(19|20)\d{2}-(0[1-9]|1[0-2])", text):
        return text

    if re.fullmatch(r"(19|20)\d{2}", text):
        return f"{text}-03"

    m_fy = re.fullmatch(r"fy\s*[-/]?\s*(\d{2}|\d{4})", text, flags=re.IGNORECASE)
    if m_fy:
        yr = m_fy.group(1)
        full_yr = f"20{yr}" if len(yr) == 2 else yr
        return f"{full_yr}-03"

    m_my = re.fullmatch(r"([a-zA-Z]+)[\s\-/]+(\d{2}|\d{4})", text)
    if m_my:
        mon_str = m_my.group(1).lower()
        yr_str = m_my.group(2)
        if mon_str in MONTH_MAP:
            full_yr = f"20{yr_str}" if len(yr_str) == 2 else yr_str
            return f"{full_yr}-{MONTH_MAP[mon_str]}"

    return "PARSE_ERROR"


def clean_string_series(series: pd.Series) -> pd.Series:
    """Strip whitespace and embedded newlines from text columns."""
    return (
        series.astype(str)
        .str.replace(r"[\r\n]+", " ", regex=True)
        .str.strip()
        .replace({"nan": None, "None": None, "": None})
    )
