"""Booking, cancelling, waiting and listing."""
import calendar
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}
FIELDS = ("id", "room", "start", "end", "by", "people")


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] < end and start < b["end"] for b in bookings)


def next_id(data):
    """The next unused id. Data files from older versions have no stored counter."""
    return max([data.get("next_id", 1)] + [b["id"] + 1 for b in data["bookings"]])


def add_months(moment, months):
    """The same day `months` later, or the last day of that month if it is too short."""
    year, month = divmod(moment.year * 12 + moment.month - 1 + months, 12)
    if year > 9999:
        raise BookingError("bad_time")
    day = min(moment.day, calendar.monthrange(year, month + 1)[1])
    return moment.replace(year=year, month=month + 1, day=day)


def occurrence(first, last, repeat, i):
    """Start and end of the i-th booking of a series, as text."""
    try:
        if repeat == "monthly":
            start = add_months(first, i)
        else:
            start = first + timedelta(days=i * STEP_DAYS.get(repeat, 0))
        return show(start), show(start + (last - first))
    except OverflowError:
        raise BookingError("bad_time")


def book(data, room, start, end, by, people="1", repeat=None, count="1", wait=False):
    check_room(data, room)
    first, last = parse_stamp(start), parse_stamp(end)
    if last <= first:
        raise BookingError("bad_time")
    people, count = positive(people), positive(count)
    if wait and (repeat or count > 1):
        raise BookingError("bad_value")
    if people > data["rooms"][room]:
        raise BookingError("too_many_people")
    new, first_id = [], next_id(data)
    for i in range(count):
        a, b = occurrence(first, last, repeat, i)
        if has_conflict(data["bookings"] + new, room, a, b):
            if wait:
                return add_waiting(data, {"room": room, "start": a, "end": b, "by": by, "people": people})
            raise BookingError("conflict")
        new.append({"id": first_id + i, "room": room, "start": a, "end": b, "by": by, "people": people})
        if count > 1:
            new[-1]["series"] = first_id
    data["bookings"] += new
    data["next_id"] = first_id + count
    return {"ids": [b["id"] for b in new]}


def add_waiting(data, request):
    wait_id = data.get("next_wait_id", 1)
    data.setdefault("waiting", []).append({"wait_id": wait_id, **request})
    data["next_wait_id"] = wait_id + 1
    return {"ids": [], "waiting": wait_id}


def waitlist(data):
    return data.get("waiting", [])


def promote(data):
    """Book every waiting request that fits now, oldest first. Returns the new booking ids."""
    promoted, still_waiting = [], []
    for w in waitlist(data):
        if has_conflict(data["bookings"], w["room"], w["start"], w["end"]):
            still_waiting.append(w)
            continue
        booking = {"id": next_id(data), **{k: w[k] for k in FIELDS if k != "id"}}
        data["bookings"].append(booking)
        data["next_id"] = booking["id"] + 1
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
    data["next_id"] = next_id(data)  # remember it before the newest id disappears
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in gone]
    return {"cancelled": gone if series else target["id"], "promoted": promote(data)}


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and b["end"] > low and b["start"] < high]
    if by is not None:
        # An imported row that is too short has no person at all.
        found = [b for b in found if (b["by"] or "").casefold() == by.casefold()]
    found.sort(key=lambda b: (b["start"], b["room"], b["id"]))
    return [{k: b[k] for k in FIELDS} for b in found]
