"""
Utility functions for date handling, IST timezone, and Indian number formatting.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, Union

import pandas as pd
import pytz

from config import IST_TIMEZONE, SCHEDULE_HOUR, SCHEDULE_MINUTE

logger = logging.getLogger(__name__)


def get_ist_now() -> datetime:
    """
    Return the current datetime in IST timezone.

    Returns:
        Timezone-aware datetime in Asia/Kolkata.
    """
    tz = pytz.timezone(IST_TIMEZONE)
    return datetime.now(tz)


def format_ist_timestamp(dt: Optional[datetime] = None) -> str:
    """
    Format a datetime as a human-readable IST string.

    Args:
        dt: Datetime to format. Uses current IST time if None.

    Returns:
        Formatted string like '30 May 2026, 03:30:45 PM IST'.
    """
    if dt is None:
        dt = get_ist_now()
    elif dt.tzinfo is None:
        tz = pytz.timezone(IST_TIMEZONE)
        dt = tz.localize(dt)
    else:
        dt = dt.astimezone(pytz.timezone(IST_TIMEZONE))

    return dt.strftime("%d %b %Y, %I:%M:%S %p IST")


def format_indian_currency(amount: Union[int, float], include_symbol: bool = True) -> str:
    """
    Format a number in Indian numbering system (lakhs/crores grouping).

    Examples:
        600000 -> ₹6,00,000
        360000 -> ₹3,60,000
        28470000000 -> ₹2,847 Cr (when is_crores=True via format_indian_crores)

    Args:
        amount: Numeric value to format.
        include_symbol: Whether to prefix with ₹ symbol.

    Returns:
        Formatted Indian currency string.
    """
    if amount is None:
        return "N/A"

    is_negative = amount < 0
    amount = abs(float(amount))

    integer_part = int(amount)
    decimal_part = round(amount - integer_part, 2)

    s = str(integer_part)
    if len(s) <= 3:
        formatted = s
    else:
        last_three = s[-3:]
        remaining = s[:-3]
        groups = []
        while remaining:
            groups.insert(0, remaining[-2:])
            remaining = remaining[:-2]
        formatted = ",".join(groups) + "," + last_three

    if decimal_part > 0:
        formatted = f"{formatted}.{str(decimal_part).split('.')[1][:2]}"

    prefix = "₹" if include_symbol else ""
    sign = "-" if is_negative else ""
    return f"{sign}{prefix}{formatted}"


def format_indian_crores(amount_crores: Union[int, float], include_symbol: bool = True) -> str:
    """
    Format a value already expressed in crores using Indian grouping.

    Example:
        2847 -> ₹2,847 Cr

    Args:
        amount_crores: Value in crores.
        include_symbol: Whether to prefix with ₹ symbol.

    Returns:
        Formatted crores string.
    """
    if amount_crores is None:
        return "N/A"

    is_negative = amount_crores < 0
    amount_crores = abs(float(amount_crores))

    integer_part = int(amount_crores)
    decimal_part = round(amount_crores - integer_part, 2)

    s = str(integer_part)
    if len(s) <= 3:
        formatted = s
    else:
        last_three = s[-3:]
        remaining = s[:-3]
        groups = []
        while remaining:
            groups.insert(0, remaining[-2:])
            remaining = remaining[:-2]
        formatted = ",".join(groups) + "," + last_three

    if decimal_part > 0:
        formatted = f"{formatted}.{str(decimal_part).split('.')[1][:2]}"

    prefix = "₹" if include_symbol else ""
    sign = "-" if is_negative else ""
    return f"{sign}{prefix}{formatted} Cr"


def format_pct(value: float, decimals: int = 2) -> str:
    """
    Format a percentage value with sign.

    Args:
        value: Percentage value (e.g. 2.5 for +2.5%).
        decimals: Decimal places.

    Returns:
        Formatted percentage string.
    """
    if value is None:
        return "N/A"
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.{decimals}f}%"


def get_last_working_day_of_month(reference: Optional[datetime] = None) -> datetime:
    """
    Compute the last working day of the current or reference month.

    Uses pandas BMonthEnd for business month end, then adjusts if the
    result falls on a weekend (Saturday/Sunday -> previous Friday).

    Args:
        reference: Reference datetime in IST. Defaults to now.

    Returns:
        Date of last working day of the month (timezone-aware IST, at midnight).
    """
    tz = pytz.timezone(IST_TIMEZONE)
    if reference is None:
        reference = get_ist_now()
    elif reference.tzinfo is None:
        reference = tz.localize(reference)
    else:
        reference = reference.astimezone(tz)

    month_start = pd.Timestamp(reference.year, reference.month, 1)
    last_bday = month_start + pd.offsets.BMonthEnd(0)

    # BMonthEnd gives last business day; ensure weekend handling
    last_date = last_bday.date()
    weekday = last_date.weekday()

    if weekday == 5:  # Saturday
        last_date = last_date - timedelta(days=1)
    elif weekday == 6:  # Sunday
        last_date = last_date - timedelta(days=2)

    result = tz.localize(datetime.combine(last_date, datetime.min.time()))
    return result


def get_next_scheduled_run(reference: Optional[datetime] = None) -> datetime:
    """
    Calculate the next scheduled dashboard run (last working day at 15:30 IST).

    If the current month's run hasn't happened yet, returns that datetime.
    Otherwise returns next month's last working day at 15:30 IST.

    Args:
        reference: Reference datetime. Defaults to now in IST.

    Returns:
        Next scheduled run as timezone-aware IST datetime.
    """
    tz = pytz.timezone(IST_TIMEZONE)
    if reference is None:
        reference = get_ist_now()
    elif reference.tzinfo is None:
        reference = tz.localize(reference)
    else:
        reference = reference.astimezone(tz)

    last_wd = get_last_working_day_of_month(reference)
    scheduled = last_wd.replace(hour=SCHEDULE_HOUR, minute=SCHEDULE_MINUTE, second=0, microsecond=0)

    if reference >= scheduled:
        next_month = reference + pd.offsets.MonthBegin(1)
        next_month = tz.localize(datetime.combine(next_month.date(), datetime.min.time()))
        last_wd = get_last_working_day_of_month(next_month)
        scheduled = last_wd.replace(hour=SCHEDULE_HOUR, minute=SCHEDULE_MINUTE, second=0, microsecond=0)

    return scheduled


def format_countdown(target: datetime, reference: Optional[datetime] = None) -> str:
    """
    Format a human-readable countdown to a target datetime.

    Args:
        target: Target datetime (timezone-aware).
        reference: Reference datetime. Defaults to now in IST.

    Returns:
        Countdown string like '2d 5h 30m 15s'.
    """
    if reference is None:
        reference = get_ist_now()
    elif reference.tzinfo is None:
        reference = pytz.timezone(IST_TIMEZONE).localize(reference)
    else:
        reference = reference.astimezone(pytz.timezone(IST_TIMEZONE))

    if target.tzinfo is None:
        target = pytz.timezone(IST_TIMEZONE).localize(target)
    else:
        target = target.astimezone(pytz.timezone(IST_TIMEZONE))

    delta = target - reference
    if delta.total_seconds() <= 0:
        return "Due now"

    days = delta.days
    hours, remainder = divmod(delta.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    parts = []
    if days:
        parts.append(f"{days}d")
    parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    parts.append(f"{seconds}s")
    return " ".join(parts)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("IST now:", format_ist_timestamp())
    print("₹6,00,000:", format_indian_currency(600_000))
    print("₹3,60,000:", format_indian_currency(360_000))
    print("₹2,847 Cr:", format_indian_crores(2847))
    print("Last working day:", get_last_working_day_of_month())
    print("Next scheduled run:", get_next_scheduled_run())
    print("Countdown:", format_countdown(get_next_scheduled_run()))
