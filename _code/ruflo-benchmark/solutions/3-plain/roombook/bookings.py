"""Booking, waiting, cancelling and listing."""
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import add_months, parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}
FIELDS = ("id", "room", "start", "end", "by", "people")


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] < end and start < b["end"] for b in bookings)


def last_id(data):
    """The highest booking id ever used. Older data files have no "last_id", only the bookings themselves."""
    return max([data.get("last_id", 0)] + [b["id"] for b in data["bookings"]])


def add_bookings(data, new):
    """Give the new bookings their ids and store them. Returns the ids."""
    first = last_id(data) + 1
    for number, booking in enumerate(new, start=first):
        entry = {"id": number, **booking}
        if len(new) > 1:
            entry["series"] = first
        data["bookings"].append(entry)
    data["last_id"] = last_id(data)
    return list(range(first, first + len(new)))


def nth_start(first, repeat, i):
    try:
        if repeat == "monthly":
            return add_months(first, i)
        return first + timedelta(days=i * STEP_DAYS.get(repeat, 0))
    except (OverflowError, ValueError):  # after the year 9999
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
    new = []
    for i in range(count):
        moment = nth_start(first, repeat, i)
        try:
            a, b = show(moment), show(moment + (last - first))
        except OverflowError:
            raise BookingError("bad_time")
        request = {"room": room, "start": a, "end": b, "by": by, "people": people}
        if has_conflict(data["bookings"] + new, room, a, b):
            if wait:
                return {"ids": [], "waiting": add_waiting(data, request)}
            raise BookingError("conflict")
        new.append(request)
    return {"ids": add_bookings(data, new)}


def add_waiting(data, request):
    wait_id = data["last_wait_id"] = data.get("last_wait_id", 0) + 1
    data.setdefault("waiting", []).append({"wait_id": wait_id, **request})
    return wait_id


def waitlist(data):
    return data.get("waiting", [])


def promote(data):
    """Book every waiting request that now fits, oldest first. Returns the new booking ids."""
    ids, still_waiting = [], []
    for entry in waitlist(data):
        if has_conflict(data["bookings"], entry["room"], entry["start"], entry["end"]):
            still_waiting.append(entry)
        else:
            ids += add_bookings(data, [{k: v for k, v in entry.items() if k != "wait_id"}])
    data["waiting"] = still_waiting
    return ids


def cancel(data, booking_id, series=False):
    target = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if target is None:
        raise BookingError("unknown_booking")
    gone = [target["id"]]
    if series and "series" in target:
        # Ids within a series follow the order of the dates.
        gone = [b["id"] for b in data["bookings"] if b.get("series") == target["series"] and b["id"] >= target["id"]]
    data["last_id"] = last_id(data)  # remember it before the newest booking disappears
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in gone]
    return {"cancelled": gone if series else target["id"], "promoted": promote(data)}


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and b["end"] > low and b["start"] < high]
    if by is not None:
        found = [b for b in found if (b["by"] or "").casefold() == by.casefold()]  # import can store no name at all
    found.sort(key=lambda b: (b["start"], b["room"], b["id"]))
    return [{field: b[field] for field in FIELDS} for b in found]
