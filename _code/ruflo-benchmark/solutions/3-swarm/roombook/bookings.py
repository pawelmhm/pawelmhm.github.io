"""Booking, waiting, cancelling and listing."""
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import add_months, parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}
FIELDS = ("room", "start", "end", "by", "people")


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] < end and start < b["end"] for b in bookings)


def next_id(data):
    """The counter is missing from data files made by older versions."""
    return max([data.get("next_id", 1)] + [b["id"] + 1 for b in data["bookings"]])


def add_bookings(data, new):
    """Store the bookings made by one command. They share a series: the id of the first one."""
    series = next_id(data)
    ids = list(range(series, series + len(new)))
    data["bookings"] += [{"id": i, **b, "series": series} for i, b in zip(ids, new)]
    data["next_id"] = series + len(new)
    return ids


def nth_start(first, repeat, n):
    try:
        if repeat == "monthly":
            return add_months(first, n)
        return first + timedelta(days=n * STEP_DAYS.get(repeat, 0))
    except (OverflowError, ValueError):  # past the year 9999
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
        begin = nth_start(first, repeat, i)
        try:
            a, b = show(begin), show(begin + (last - first))
        except OverflowError:
            raise BookingError("bad_time")
        request = {"room": room, "start": a, "end": b, "by": by, "people": people}
        if has_conflict(data["bookings"] + new, room, a, b):
            # Without --repeat, a count above 1 conflicts with itself, so waiting can't help.
            if wait and count == 1:
                return add_waiting(data, request)
            raise BookingError("conflict")
        new.append(request)
    return {"ids": add_bookings(data, new)}


def add_waiting(data, request):
    number = data.get("next_wait_id", 1)
    data.setdefault("waiting", []).append({"wait_id": number, **request})
    data["next_wait_id"] = number + 1
    return {"ids": [], "waiting": number}


def list_waiting(data):
    return data.get("waiting", [])


def promote(data):
    """Book every waiting request that fits now, oldest first."""
    ids, still_waiting = [], []
    for w in list_waiting(data):
        if has_conflict(data["bookings"], w["room"], w["start"], w["end"]):
            still_waiting.append(w)
        else:
            ids += add_bookings(data, [{k: w[k] for k in FIELDS}])
    data["waiting"] = still_waiting
    return ids


def cancel(data, booking_id, series=False):
    target = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if target is None:
        raise BookingError("unknown_booking")
    gone = [target["id"]]
    if series and "series" in target:  # bookings made by older versions have no series
        gone = [b["id"] for b in data["bookings"] if b.get("series") == target["series"] and b["id"] >= target["id"]]
    data["next_id"] = next_id(data)  # before removing, so that the ids are never reused
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in gone]
    return {"cancelled": gone if series else target["id"], "promoted": promote(data)}


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and b["end"] > low and b["start"] < high]
    if by is not None:
        found = [b for b in found if (b["by"] or "").casefold() == by.casefold()]
    found.sort(key=lambda b: (b["start"], b["room"], b["id"]))
    return [{k: b[k] for k in ("id", *FIELDS)} for b in found]
