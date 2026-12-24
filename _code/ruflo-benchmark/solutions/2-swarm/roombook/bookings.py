"""Booking, cancelling and listing."""
from calendar import monthrange
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] < end and start < b["end"] for b in bookings)


def next_id(data):
    """The next unused id. Older data files have no stored counter, so look at the bookings too."""
    return max([data.get("next_id", 1)] + [b["id"] + 1 for b in data["bookings"]])


def shifted(moment, repeat, i):
    """The start of the i-th booking of a series whose first one starts at moment."""
    try:
        if repeat != "monthly":
            return moment + timedelta(days=i * STEP_DAYS.get(repeat, 0))
        years, month = divmod(moment.month - 1 + i, 12)
        year, month = moment.year + years, month + 1
        return moment.replace(year=year, month=month, day=min(moment.day, monthrange(year, month)[1]))
    except (OverflowError, ValueError):
        raise BookingError("bad_time")


def add_bookings(data, new):
    """Give the new bookings their ids and store them. Bookings made together share a series."""
    first = next_id(data)
    for i, b in enumerate(new):
        series = {"series": first} if len(new) > 1 else {}
        data["bookings"].append({"id": first + i, **b, **series})
    data["next_id"] = first + len(new)
    return list(range(first, first + len(new)))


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
        begin = shifted(first, repeat, i)
        try:
            a, b = show(begin), show(begin + (last - first))
        except OverflowError:
            raise BookingError("bad_time")
        if has_conflict(data["bookings"] + new, room, a, b):
            if wait and count == 1:
                return {"ids": [], "waiting": add_waiting(data, room, a, b, by, people)}
            raise BookingError("conflict")
        new.append({"room": room, "start": a, "end": b, "by": by, "people": people})
    return {"ids": add_bookings(data, new)}


def add_waiting(data, room, start, end, by, people):
    wait_id = data.get("next_wait_id", 1)
    data["next_wait_id"] = wait_id + 1
    data.setdefault("waiting", []).append(
        {"wait_id": wait_id, "room": room, "start": start, "end": end, "by": by, "people": people})
    return wait_id


def waitlist(data):
    return data.get("waiting", [])


def promote(data):
    """Book every waiting request that fits now, oldest first. Returns the new booking ids."""
    promoted, still_waiting = [], []
    for request in waitlist(data):
        if has_conflict(data["bookings"], request["room"], request["start"], request["end"]):
            still_waiting.append(request)
        else:
            promoted += add_bookings(data, [{k: v for k, v in request.items() if k != "wait_id"}])
    data["waiting"] = still_waiting
    return promoted


def cancel(data, booking_id, series=False):
    found = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if not found:
        raise BookingError("unknown_booking")
    gone = [found["id"]]
    if series and "series" in found:
        gone = [b["id"] for b in data["bookings"] if b.get("series") == found["series"] and b["id"] >= found["id"]]
    data["next_id"] = next_id(data)
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in gone]
    return {"cancelled": gone if series else found["id"], "promoted": promote(data)}


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and b["end"] > low and b["start"] < high]
    if by is not None:
        found = [b for b in found if (b["by"] or "").casefold() == by.casefold()]
    found = [{k: v for k, v in b.items() if k != "series"} for b in found]
    return sorted(found, key=lambda b: (b["start"], b["room"], b["id"]))
