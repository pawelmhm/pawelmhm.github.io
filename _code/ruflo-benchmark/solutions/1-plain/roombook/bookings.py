"""Booking, waiting, cancelling and listing."""
import calendar
from datetime import timedelta

from .errors import BookingError
from .numbers_ import positive
from .rooms import check_room
from .times import parse_day, parse_stamp, show

STEP_DAYS = {"daily": 1, "weekly": 7}


def has_conflict(bookings, room, start, end):
    return any(b["room"] == room and b["start"] < end and start < b["end"] for b in bookings)


def next_id(data):
    """The next unused id. Files made by older versions have no "next_id" yet."""
    return max([data.get("next_id", 1)] + [b["id"] + 1 for b in data["bookings"]])


def _add(data, new):
    """Give the new bookings their ids and store them. Returns the ids."""
    first = next_id(data)
    for i, b in enumerate(new):
        data["bookings"].append({"id": first + i, **b})
    data["next_id"] = first + len(new)
    return list(range(first, first + len(new)))


def _add_months(moment, months):
    years, month = divmod(moment.month - 1 + months, 12)
    year, month = moment.year + years, month + 1
    if year > 9999:
        raise BookingError("bad_time")
    return moment.replace(year=year, month=month, day=min(moment.day, calendar.monthrange(year, month)[1]))


def _occurrence(first, last, repeat, i):
    if repeat != "monthly":
        shift = timedelta(days=i * STEP_DAYS.get(repeat, 0))
        return first + shift, last + shift
    start = _add_months(first, i)
    try:
        return start, start + (last - first)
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
        a, b = map(show, _occurrence(first, last, repeat, i))
        request = {"room": room, "start": a, "end": b, "by": by, "people": people}
        if has_conflict(data["bookings"] + new, room, a, b):
            # Without --repeat, a count above 1 conflicts with itself, so waiting would not help.
            if wait and count == 1:
                return {"ids": [], "waiting": _add_waiting(data, request)}
            raise BookingError("conflict")
        new.append(request)
    if count > 1:
        series = next_id(data)
        new = [{**b, "series": series} for b in new]
    return {"ids": _add(data, new)}


def _add_waiting(data, request):
    wait_id = data.get("next_wait_id", 1)
    data["next_wait_id"] = wait_id + 1
    data.setdefault("waiting", []).append({"wait_id": wait_id, **request})
    return wait_id


def waitlist(data):
    return data.get("waiting", [])


def _promote(data):
    """Book every waiting request that now fits, oldest first. Returns the new booking ids."""
    promoted, still_waiting = [], []
    for w in waitlist(data):
        if has_conflict(data["bookings"], w["room"], w["start"], w["end"]):
            still_waiting.append(w)
        else:
            promoted += _add(data, [{k: v for k, v in w.items() if k != "wait_id"}])
    data["waiting"] = still_waiting
    return promoted


def cancel(data, booking_id, series=False):
    chosen = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if chosen is None:
        raise BookingError("unknown_booking")
    gone = [chosen]
    if series and "series" in chosen:
        gone = [b for b in data["bookings"] if b.get("series") == chosen["series"] and b["start"] >= chosen["start"]]
        gone.sort(key=lambda b: b["start"])
    ids = [b["id"] for b in gone]
    data["next_id"] = next_id(data)  # before removing: an older file only knows its ids from its bookings
    data["bookings"] = [b for b in data["bookings"] if b["id"] not in ids]
    return {"cancelled": ids if series else ids[0], "promoted": _promote(data)}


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
    return [{k: v for k, v in b.items() if k != "series"} for b in found]
