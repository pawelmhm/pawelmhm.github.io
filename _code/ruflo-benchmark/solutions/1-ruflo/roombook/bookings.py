"""Booking, cancelling, listing and the waiting list."""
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
    # Files made before "next_id" was stored only have the bookings to go by.
    return max([data.get("next_id", 1)] + [b["id"] + 1 for b in data["bookings"]])


def occurrence(first, repeat, i):
    """The start of booking number i (from 0) of a series that begins at first."""
    try:
        if repeat == "monthly":
            return add_months(first, i)
        return first + timedelta(days=i * STEP_DAYS.get(repeat, 0))
    except (ValueError, OverflowError):  # past the year 9999
        raise BookingError("bad_time")


def add_bookings(data, slots, room, by, people):
    """Store one booking per (start, end) slot, as one series, and return their ids."""
    first_id = next_id(data)
    ids = list(range(first_id, first_id + len(slots)))
    for new_id, (start, end) in zip(ids, slots):
        data["bookings"].append({"id": new_id, "room": room, "start": start, "end": end, "by": by, "people": people,
                                 "series": first_id})
    data["next_id"] = first_id + len(slots)
    return ids


def book(data, room, start, end, by, people="1", repeat=None, count="1", wait=False):
    check_room(data, room)
    first, last = parse_stamp(start), parse_stamp(end)
    if last <= first:
        raise BookingError("bad_time")
    people, count = positive(people), positive(count)
    if wait and repeat:
        raise BookingError("bad_value")
    if people > data["rooms"][room]:
        raise BookingError("too_many_people")
    slots, taken = [], list(data["bookings"])
    for i in range(count):
        begin = occurrence(first, repeat, i)
        try:
            a, b = show(begin), show(begin + (last - first))
        except OverflowError:
            raise BookingError("bad_time")
        if has_conflict(taken, room, a, b):
            if wait and count == 1:
                return {"ids": [], "waiting": add_waiting(data, room, a, b, by, people)}
            raise BookingError("conflict")
        slots.append((a, b))
        taken.append({"room": room, "start": a, "end": b})
    return {"ids": add_bookings(data, slots, room, by, people)}


def add_waiting(data, room, start, end, by, people):
    wait_id = data.get("next_wait_id", 1)
    data.setdefault("waiting", []).append(
        {"wait_id": wait_id, "room": room, "start": start, "end": end, "by": by, "people": people})
    data["next_wait_id"] = wait_id + 1
    return wait_id


def waitlist(data):
    return data.get("waiting", [])


def promote(data):
    """Book every waiting request that fits, oldest first, and return the new booking ids."""
    promoted, still_waiting = [], []
    for w in waitlist(data):
        if has_conflict(data["bookings"], w["room"], w["start"], w["end"]):
            still_waiting.append(w)
        else:
            promoted += add_bookings(data, [(w["start"], w["end"])], w["room"], w["by"], w["people"])
    data["waiting"] = still_waiting
    return promoted


def cancel(data, booking_id, series=False):
    target = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if target is None:
        raise BookingError("unknown_booking")
    gone = [target]
    if series and "series" in target:  # bookings from older files don't know their series
        gone = [b for b in data["bookings"] if b.get("series") == target["series"] and b["start"] >= target["start"]]
    data["next_id"] = next_id(data)  # remember the highest id before it disappears
    ids = [b["id"] for b in gone]
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in ids]
    return {"cancelled": ids if series else target["id"], "promoted": promote(data)}


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and b["end"] > low and b["start"] < high]
    if by is not None:
        found = [b for b in found if (b["by"] or "").casefold() == by.casefold()]
    found.sort(key=lambda b: (b["start"], b["room"], b["id"]))
    return [{field: b[field] for field in FIELDS} for b in found]
