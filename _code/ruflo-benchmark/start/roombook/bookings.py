"""Booking, cancelling and listing."""
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] <= end and start <= b["end"] for b in bookings)


def next_id(data):
    return max((b["id"] for b in data["bookings"]), default=0) + 1


def book(data, room, start, end, by, people="1", repeat=None, count="1"):
    check_room(data, room)
    first, last = parse_stamp(start), parse_stamp(end)
    if last <= first:
        raise BookingError("bad_time")
    people, count = positive(people), positive(count)
    if people > data["rooms"][room]:
        raise BookingError("too_many_people")
    new = []
    for i in range(count):
        shift = timedelta(days=i * STEP_DAYS.get(repeat, 0))
        a, b = show(first + shift), show(last + shift)
        if has_conflict(data["bookings"] + new, room, a, b):
            raise BookingError("conflict")
        new.append({"id": next_id(data) + i, "room": room, "start": a, "end": b, "by": by, "people": people})
    data["bookings"] += new
    return {"ids": [b["id"] for b in new]}


def cancel(data, booking_id):
    for b in data["bookings"]:
        if str(b["id"]) == booking_id:
            data["bookings"].remove(b)
            return {"cancelled": b["id"]}
    raise BookingError("unknown_booking")


def list_bookings(data, room=None, first=None, last=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and b["end"] > low and b["start"] < high]
    return sorted(found, key=lambda b: (b["start"], b["room"], b["id"]))
