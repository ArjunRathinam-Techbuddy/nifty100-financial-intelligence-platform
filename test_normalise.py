"""Unit tests for ticker and year normalisation (25+ test cases)."""

import pytest
from src.etl.normaliser import normalize_ticker, normalize_year


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Mar-23", "2023-03"),
        ("Mar 23", "2023-03"),
        ("March-2023", "2023-03"),
        ("March 2023", "2023-03"),
        ("2023", "2023-03"),
        (2023, "2023-03"),
        ("FY23", "2023-03"),
        ("FY2024", "2024-03"),
        ("FY-22", "2022-03"),
        ("Dec-22", "2022-12"),
        ("Dec 2012", "2012-12"),
        ("Jun-23", "2023-06"),
        ("Sep-21", "2021-09"),
        ("2023-03", "2023-03"),
        ("2020-12", "2020-12"),
        ("Jan-20", "2020-01"),
        ("Apr-24", "2024-04"),
        ("garbage", "PARSE_ERROR"),
        ("xyz", "PARSE_ERROR"),
        ("", "PARSE_ERROR"),
        (None, "PARSE_ERROR"),
    ],
)
def test_normalize_year_cases(raw, expected):
    assert normalize_year(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("TCS", "TCS"),
        ("  tcs  ", "TCS"),
        ("hdfcbank", "HDFCBANK"),
        ("BAJAJ-AUTO", "BAJAJ-AUTO"),
        ("M&M", "M&M"),
        ("  infy\n", "INFY"),
        ("", None),
        (None, None),
        ("nan", None),
    ],
)
def test_normalize_ticker_cases(raw, expected):
    assert normalize_ticker(raw) == expected
