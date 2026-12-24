"""Booking, cancelling, waiting and listing."""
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
    # Data files from older versions have no "next_id".
    return max([data.get("next_id", 1)] + [b["id"] + 1 for b in data["bookings"]])


def add_bookings(data, new):
    """Give the new bookings ids and store them. Bookings made together remember their series."""
    first = next_id(data)
    for number, booking in enumerate(new, start=first):
        booking["id"] = number
        if len(new) > 1:
            booking["series"] = first
    data["bookings"] += new
    data["next_id"] = first + len(new)
    return [b["id"] for b in new]


def add_waiting(data, request):
    number = data.get("next_wait_id", 1)
    data.setdefault("waiting", []).append({"wait_id": number, **request})
    data["next_wait_id"] = number + 1
    return number


def repeated(first, repeat, i):
    """The start of booking number i (from 0) of a series."""
    if repeat == "monthly":
        return add_months(first, i)
    try:
        return first + timedelta(days=i * STEP_DAYS.get(repeat, 0))
    except OverflowError:
        raise BookingError("bad_time")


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
    new = []
    for i in range(count):
        begin = repeated(first, repeat, i)
        try:
            a, b = show(begin), show(begin + (last - first))
        except OverflowError:
            raise BookingError("bad_time")
        request = {"room": room, "start": a, "end": b, "by": by, "people": people}
        if has_conflict(data["bookings"] + new, room, a, b):
            # Several bookings of one slot can never fit, so those don't wait.
            if wait and count == 1:
                return {"ids": [], "waiting": add_waiting(data, request)}
            raise BookingError("conflict")
        new.append(request)
    return {"ids": add_bookings(data, new)}


def promote(data):
    """Book every waiting request that fits now, oldest first."""
    promoted, waiting = [], []
    for request in data.get("waiting", []):
        if has_conflict(data["bookings"], request["room"], request["start"], request["end"]):
            waiting.append(request)
        else:
            promoted += add_bookings(data, [{k: v for k, v in request.items() if k != "wait_id"}])
    if promoted:
        data["waiting"] = waiting
    return promoted


def cancel(data, booking_id, series=False):
    found = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if not found:
        raise BookingError("unknown_booking")
    gone = [found["id"]]
    if series and "series" in found:
        gone = [b["id"] for b in data["bookings"] if b.get("series") == found["series"] and b["id"] >= found["id"]]
    data["next_id"] = next_id(data)  # before removing, so that the ids are not used again
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in gone]
    return {"cancelled": gone if series else found["id"], "promoted": promote(data)}


def list_waiting(data):
    return data.get("waiting", [])


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and b["end"] > low and b["start"] < high]
    if by is not None:
        # An imported row that is too short has no person.
        found = [b for b in found if (b["by"] or "").casefold() == by.casefold()]
    found.sort(key=lambda b: (b["start"], b["room"], b["id"]))
    return [{field: b[field] for field in FIELDS} for b in found]
