"""Rental price calculations shared by rental views and reports."""

from datetime import date

CURRENCY_LABEL = "₱"


def rental_days(start_date: str, end_date: str) -> int:
    """Return billable rental days, with same-day rentals charged as one day."""
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    return max(1, (end - start).days)


def calculate_rental_total(
    daily_rate: float,
    quantity: int,
    start_date: str,
    end_date: str,
) -> float:
    """Calculate the estimated charge using the saved per-unit daily rate."""
    return round(daily_rate * quantity * rental_days(start_date, end_date), 2)


def format_price(amount: float) -> str:
    """Format an amount using the currency label configured for this application."""
    return f"{CURRENCY_LABEL} {amount:,.2f}"
