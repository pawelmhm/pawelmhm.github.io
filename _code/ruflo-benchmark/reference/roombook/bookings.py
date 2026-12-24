"""Booking, cancelling and listing."""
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
    return max(data.get("last_id", 0), max((b["id"] for b in data["bookings"]), default=0)) + 1


def shifted(moment, repeat, i):
    if repeat != "monthly":
        return moment + timedelta(days=i * STEP_DAYS.get(repeat, 0))
    months = moment.month - 1 + i
    year, month = moment.year + months // 12, months % 12 + 1
    return moment.replace(year=year, month=month, day=min(moment.day, calendar.monthrange(year, month)[1]))


def book(data, room, start, end, by, people="1", repeat=None, count="1", wait=False):
    check_room(data, room)
    first, last = parse_stamp(start), parse_stamp(end)
    if last <= first:
        raise BookingError("bad_time")
    people, count = positive(people), positive(count)
    if people > data["rooms"][room]:
        raise BookingError("too_many_people")
    if wait and repeat:
        raise BookingError("bad_value")
    new, first_id = [], next_id(data)
    for i in range(count):
        moved = shifted(first, repeat, i)
        a, b = show(moved), show(moved + (last - first))
        if has_conflict(data["bookings"] + new, room, a, b):
            if not wait:
                raise BookingError("conflict")
            data["last_wait"] = data.get("last_wait", 0) + 1
            data.setdefault("waiting", []).append({"wait_id": data["last_wait"], "room": room, "start": a, "end": b, "by": by, "people": people})
            return {"ids": [], "waiting": data["last_wait"]}
        new.append({"id": first_id + i, "series": first_id, "room": room, "start": a, "end": b, "by": by, "people": people})
    data["bookings"] += new
    data["last_id"] = new[-1]["id"]
    return {"ids": [b["id"] for b in new]}


def cancel(data, booking_id, series=False):
    hit = next((b for b in data["bookings"] if str(b["id"]) == booking_id), None)
    if not hit:
        raise BookingError("unknown_booking")
    gone = [b for b in data["bookings"] if b is hit or (series and "series" in hit and b.get("series") == hit["series"] and b["id"] > hit["id"])]
    data["last_id"] = next_id(data) - 1
    data["bookings"] = [b for b in data["bookings"] if b not in gone]
    promoted = []
    for w in list(data.get("waiting", [])):
        if not has_conflict(data["bookings"], w["room"], w["start"], w["end"]):
            promoted += book(data, w["room"], w["start"], w["end"], w["by"], w["people"])["ids"]
            data["waiting"].remove(w)
    return {"cancelled": [b["id"] for b in gone] if series else hit["id"], "promoted": promoted}


def list_bookings(data, room=None, first=None, last=None, by=None):
    if room:
        check_room(data, room)
    low = show(parse_day(first)) if first else ""
    high = show(parse_day(last) + timedelta(days=1)) if last else "~"
    found = [b for b in data["bookings"] if (not room or b["room"] == room) and (by is None or b["by"].casefold() == by.casefold()) and b["end"] > low and b["start"] < high]
    found = [{k: v for k, v in b.items() if k != "series"} for b in found]
    return sorted(found, key=lambda b: (b["start"], b["room"], b["id"]))
