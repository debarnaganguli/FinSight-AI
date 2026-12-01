"""Formatting, date handling, and export helpers for FinSight AI."""

from __future__ import annotations

import calendar
from datetime import date, datetime
from typing import Iterable

import pandas as pd

CURRENCY_MAP: dict[str, dict[str, str | int]] = {
    "USD": {"symbol": "$", "name": "US Dollar (USD)", "decimals": 2},
    "EUR": {"symbol": "€", "name": "Euro (EUR)", "decimals": 2},
    "GBP": {"symbol": "£", "name": "British Pound (GBP)", "decimals": 2},
    "INR": {"symbol": "₹", "name": "Indian Rupee (INR)", "decimals": 2},
    "CAD": {"symbol": "CA$", "name": "Canadian Dollar (CAD)", "decimals": 2},
    "AUD": {"symbol": "A$", "name": "Australian Dollar (AUD)", "decimals": 2},
    "SGD": {"symbol": "S$", "name": "Singapore Dollar (SGD)", "decimals": 2},
    "JPY": {"symbol": "¥", "name": "Japanese Yen (JPY)", "decimals": 0},
}

DATE_FORMAT_OPTIONS: dict[str, str] = {
    "%Y-%m-%d": "YYYY-MM-DD (2026-12-02)",
    "%d/%m/%Y": "DD/MM/YYYY (02/12/2026)",
    "%m/%d/%Y": "MM/DD/YYYY (12/02/2026)",
    "%d %b %Y": "DD Mon YYYY (02 Dec 2026)",
}


def get_currency_symbol(currency: str = "USD") -> str:
    """Return the display symbol for a currency code."""
    meta = CURRENCY_MAP.get(currency.upper(), CURRENCY_MAP["USD"])
    return str(meta["symbol"])


def format_currency(
    amount: float | int | None,
    currency: str = "USD",
    compact: bool = False,
    show_sign: bool = False,
) -> str:
    """Format a numeric monetary value with the selected currency symbol."""
    if amount is None or pd.isna(amount):
        amount = 0.0
    value = float(amount)
    meta = CURRENCY_MAP.get(currency.upper(), CURRENCY_MAP["USD"])
    symbol = str(meta["symbol"])
    decimals = int(meta["decimals"])

    sign = ""
    if value < 0:
        sign = "-"
        value = abs(value)
    elif show_sign and value > 0:
        sign = "+"

    if compact:
        if value >= 1_000_000:
            return f"{sign}{symbol}{value / 1_000_000:.2f}M"
        if value >= 10_000:
            return f"{sign}{symbol}{value / 1_000:.1f}K"

    if decimals == 0:
        return f"{sign}{symbol}{value:,.0f}"
    return f"{sign}{symbol}{value:,.2f}"


def format_percentage(value: float | int | None, decimals: int = 1) -> str:
    """Format a percentage value safely."""
    if value is None or pd.isna(value):
        return f"0.{'0' * decimals}%"
    return f"{float(value):.{decimals}f}%"


def format_date_str(iso_date: str | date | None, date_format: str = "%Y-%m-%d") -> str:
    """Convert an ISO date or date object into the user's preferred format."""
    if iso_date is None or iso_date == "":
        return "-"
    if isinstance(iso_date, datetime):
        return iso_date.strftime(date_format)
    if isinstance(iso_date, date):
        return iso_date.strftime(date_format)
    try:
        parsed = date.fromisoformat(str(iso_date)[:10])
        return parsed.strftime(date_format)
    except ValueError:
        return str(iso_date)


def format_date_series(series: pd.Series, date_format: str = "%Y-%m-%d") -> pd.Series:
    """Format a pandas Series of ISO date strings."""
    if series.empty:
        return series
    return series.apply(lambda v: format_date_str(v, date_format))


def get_month_bounds(year: int, month: int) -> tuple[date, date]:
    """Return the first and last calendar date for a given year and month."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def get_recent_month_keys(n: int = 6, anchor: date | None = None) -> list[str]:
    """Return the last `n` YYYY-MM month strings in chronological order."""
    ref = anchor or date.today()
    keys: list[str] = []
    year, month = ref.year, ref.month
    for _ in range(n):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    keys.reverse()
    return keys


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 with BOM bytes for reliable CSV download."""
    return df.to_csv(index=False).encode("utf-8-sig")


def safe_unique_sorted(values: Iterable[str]) -> list[str]:
    """Return sorted unique non-empty strings."""
    return sorted({str(v).strip() for v in values if str(v).strip()})
