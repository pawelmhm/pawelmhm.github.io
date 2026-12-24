"""Parsing and formatting of dates and times."""
import calendar
import re
from datetime import datetime

from .errors import BookingError

STAMP = "%Y-%m-%dT%H:%M"


def _parse(text, fmt, pattern):
    if not re.fullmatch(pattern, text or ""):
        raise BookingError("bad_time")
    try:
        return datetime.strptime(text, fmt)
    except ValueError:
        raise BookingError("bad_time")


def parse_stamp(text):
    return _parse(text, STAMP, r"\d{4}-\d\d-\d\dT\d\d:\d\d")


def parse_day(text):
    return _parse(text, "%Y-%m-%d", r"\d{4}-\d\d-\d\d")


def add_months(moment, months):
    """The same day some months later, or the last day of that month if it is too short."""
    years, month = divmod(moment.month - 1 + months, 12)
    year, month = moment.year + years, month + 1
    if year > 9999:
        raise BookingError("bad_time")
    return moment.replace(year=year, month=month, day=min(moment.day, calendar.monthrange(year, month)[1]))


def show(moment):
    return moment.isoformat(timespec="minutes")  # strftime drops the zeros of years before 1000


def minutes_between(start, end):
    return int((end - start).total_seconds() // 60)
