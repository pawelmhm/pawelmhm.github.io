"""Free gaps and usage."""
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import minutes_between, parse_day, parse_stamp


def free_gaps(data, room, date, minutes="30", opens="07:30", closes="18:00"):
    check_room(data, room)
    parse_day(date)
    cursor, close = parse_stamp(f"{date}T{opens}"), parse_stamp(f"{date}T{closes}")
    if close <= cursor:
        raise BookingError("bad_time")
    minutes = positive(minutes)
    taken = sorted((parse_stamp(b["start"]), parse_stamp(b["end"])) for b in data["bookings"] if b["room"] == room)
    gaps = []
    for start, end in taken + [(close, close)]:
        start = min(start, close)
        if minutes_between(cursor, start) >= minutes:
            gaps.append([cursor.strftime("%H:%M"), start.strftime("%H:%M")])
        cursor = max(cursor, end)
    return gaps


def usage(data, first, last):
    low, high = parse_day(first), parse_day(last) + timedelta(days=1)
    if high <= low:
        raise BookingError("bad_time")
    rows = []
    for room in sorted(data["rooms"]):
        spans = [(parse_stamp(b["start"]), parse_stamp(b["end"])) for b in data["bookings"] if b["room"] == room]
        spans = [(max(s, low), min(e, high)) for s, e in spans if e > low and s < high]
        minutes = sum(minutes_between(s, e) for s, e in spans)
        rows.append({"room": room, "bookings": len(spans), "minutes": minutes,
                     "utilization": round(100 * minutes / (600 * (high - low).days), 1)})
    return rows
