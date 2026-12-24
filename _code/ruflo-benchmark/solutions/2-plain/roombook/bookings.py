"""Booking, cancelling and listing."""
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import add_months, parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}
FIELDS = ("id", "room", "start", "end", "by", "people")


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] < end and start < b["end"] for b in bookings)


def next_id(data):
    """The lowest id never used. Files from older versions have no stored "next_id"."""
    return max([data.get("next_id", 1)] + [b["id"] + 1 for b in data["bookings"]])


def nth_start(first, repeat, i):
    if repeat == "monthly":
        return add_months(first, i)
    return first + timedelta(days=i * STEP_DAYS.get(repeat, 0))


def book(data, room, start, end, by, people="1", repeat=None, count="1", wait=False):
    if wait and repeat:
        raise BookingError("bad_value")
    check_room(data, room)
    first, last = parse_stamp(start), parse_stamp(end)
    if last <= first:
        raise BookingError("bad_time")
    people, count = positive(people), positive(count)
    if people > data["rooms"][room]:
        raise BookingError("too_many_people")
    new, series = [], next_id(data)
    for i in range(count):
        try:
            begin = nth_start(first, repeat, i)
            a, b = show(begin), show(begin + (last - first))
        except OverflowError:
            raise BookingError("bad_time")
        if has_conflict(data["bookings"] + new, room, a, b):
            # Several bookings of one and the same slot can never fit, so they don't wait either.
            if wait and count == 1:
                return add_waiting(data, {"room": room, "start": a, "end": b, "by": by, "people": people})
            raise BookingError("conflict")
        new.append({"id": series + i, "room": room, "start": a, "end": b, "by": by, "people": people})
        if repeat:
            new[-1]["series"] = series
    add_bookings(data, new)
    return {"ids": [b["id"] for b in new]}


def add_bookings(data, new):
    data["bookings"] += new
    data["next_id"] = next_id(data)


def add_waiting(data, request):
    wait_id = data.get("next_wait_id", 1)
    data["next_wait_id"] = wait_id + 1
    data.setdefault("waiting", []).append({"wait_id": wait_id, **request})
    return {"ids": [], "waiting": wait_id}


def waitlist(data):
    return data.get("waiting", [])


def promote(data):
    """Book every waiting request that now fits, oldest first. Returns the new booking ids."""
    promoted, still_waiting = [], []
    for request in waitlist(data):
        if has_conflict(data["bookings"], request["room"], request["start"], request["end"]):
            still_waiting.append(request)
            continue
        booking = {"id": next_id(data), **request}
        del booking["wait_id"]
        add_bookings(data, [booking])
        promoted.append(booking["id"])
    data["waiting"] = still_waiting
    return promoted


def cancel(data, booking_id, series=False):
    target = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if target is None:
        raise BookingError("unknown_booking")
    gone = [target["id"]]
    if series and "series" in target:
        gone = sorted(b["id"] for b in data["bookings"]
                      if b.get("series") == target["series"] and b["id"] >= target["id"])
    data["next_id"] = next_id(data)  # before removing, so that the ids stay used
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in gone]
    return {"cancelled": gone if series else target["id"], "promoted": promote(data)}


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [{k: b[k] for k in FIELDS} for b in data["bookings"]
             if (not room or b["room"] == room) and b["end"] > low and b["start"] < high
             and (by is None or (b["by"] or "").casefold() == by.casefold())]
    return sorted(found, key=lambda b: (b["start"], b["room"], b["id"]))
