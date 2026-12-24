"""Parsing and formatting of dates and times."""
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


def show(moment):
    return moment.strftime(STAMP)


def minutes_between(start, end):
    return int((end - start).total_seconds() // 60)
