"""Booking, cancelling, waiting and listing."""
from calendar import monthrange
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}
FIELDS = ("id", "room", "start", "end", "by", "people")


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] < end and start < b["end"] for b in bookings)


def last_id(data):
    """The highest booking id ever used. Files from older versions have no "last_id" yet."""
    return max([data.get("last_id", 0)] + [b["id"] for b in data["bookings"]])


def nth_start(first, repeat, i):
    """The start of repeat number i, always counted from the first start."""
    if repeat != "monthly":
        return first + timedelta(days=i * STEP_DAYS.get(repeat, 0))
    months = first.month - 1 + i
    year, month = first.year + months // 12, months % 12 + 1
    if year > 9999:
        raise BookingError("bad_time")
    return first.replace(year=year, month=month, day=min(first.day, monthrange(year, month)[1]))


def add_bookings(data, room, slots, by, people):
    """Book every (start, end) slot, or none of them. Returns the new ids."""
    first_id = last_id(data) + 1
    new = []
    for number, (start, end) in enumerate(slots, start=first_id):
        if has_conflict(data["bookings"] + new, room, start, end):
            raise BookingError("conflict")
        new.append({"id": number, "room": room, "start": start, "end": end, "by": by, "people": people})
        if len(slots) > 1:
            new[-1]["series"] = first_id
    data["bookings"] += new
    data["last_id"] = last_id(data)
    return [b["id"] for b in new]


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
    try:
        starts = [nth_start(first, repeat, i) for i in range(count)]
        slots = [(show(s), show(s + (last - first))) for s in starts]
    except OverflowError:
        raise BookingError("bad_time")
    # Several copies of one slot (--count without --repeat) can never fit, so waiting would not help them.
    if wait and count == 1 and has_conflict(data["bookings"], room, *slots[0]):
        return {"ids": [], "waiting": add_waiting(data, room, *slots[0], by, people)}
    return {"ids": add_bookings(data, room, slots, by, people)}


def add_waiting(data, room, start, end, by, people):
    wait_id = data["last_wait_id"] = data.get("last_wait_id", 0) + 1
    data.setdefault("waiting", []).append(
        {"wait_id": wait_id, "room": room, "start": start, "end": end, "by": by, "people": people})
    return wait_id


def waitlist(data):
    return data.get("waiting", [])


def promote(data):
    """Book every waiting request that now fits, oldest first. Returns the new booking ids."""
    ids, still_waiting = [], []
    for w in waitlist(data):
        if has_conflict(data["bookings"], w["room"], w["start"], w["end"]):
            still_waiting.append(w)
        else:
            ids += add_bookings(data, w["room"], [(w["start"], w["end"])], w["by"], w["people"])
    data["waiting"] = still_waiting
    return ids


def cancel(data, booking_id, series=False):
    chosen = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if chosen is None:
        raise BookingError("unknown_booking")
    gone = [chosen["id"]]
    if series and "series" in chosen:
        gone += sorted(b["id"] for b in data["bookings"]
                       if b.get("series") == chosen["series"] and b["id"] > chosen["id"])
    data["last_id"] = last_id(data)  # remember it before the newest booking disappears
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in gone]
    return {"cancelled": gone if series else chosen["id"], "promoted": promote(data)}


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
