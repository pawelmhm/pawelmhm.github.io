"""Command line: python3 -m roombook --db FILE COMMAND ..."""
import argparse
import json
import sys

from . import bookings, exporter, importer, reports, rooms, store
from .errors import BookingError


def build_parser():
    p = argparse.ArgumentParser(prog="roombook", description="Shows available rooms and books them.")
    p.add_argument("--db", required=True, help="the data file; created if missing")
    commands = p.add_subparsers(dest="command", required=True)

    room = commands.add_parser("room", help="add, remove or list rooms").add_subparsers(dest="action", required=True)
    add = room.add_parser("add")
    add.add_argument("name")
    add.add_argument("--capacity", required=True)
    room.add_parser("remove").add_argument("name")
    room.add_parser("list")

    c = commands.add_parser("book", help="book a room")
    for name in ("room", "start", "end"):
        c.add_argument(name)
    c.add_argument("--by", required=True)
    c.add_argument("--people", default="1")
    c.add_argument("--repeat", choices=["daily", "weekly", "monthly"])
    c.add_argument("--count", default="1")
    c.add_argument("--wait", action="store_true", help="join the waiting list if the slot is taken")

    c = commands.add_parser("cancel", help="cancel a booking")
    c.add_argument("id")
    c.add_argument("--series", action="store_true", help="also cancel the later bookings of the same book command")

    commands.add_parser("waitlist", help="list waiting requests, oldest first")

    c = commands.add_parser("list", help="list bookings")
    c.add_argument("--room")
    c.add_argument("--from", dest="first")
    c.add_argument("--to", dest="last")
    c.add_argument("--by", help="only bookings by this person, ignoring case")

    c = commands.add_parser("free", help="show available gaps on a day")
    c.add_argument("room")
    c.add_argument("date")
    c.add_argument("--minutes", default="30")
    c.add_argument("--open", default="07:30")
    c.add_argument("--close", default="18:00")

    c = commands.add_parser("import", help="import bookings from a CSV file")
    c.add_argument("file")

    c = commands.add_parser("export", help="export all bookings to a CSV file")
    c.add_argument("file")

    c = commands.add_parser("report", help="usage per room")
    c.add_argument("--from", dest="first", required=True)
    c.add_argument("--to", dest="last", required=True)
    return p


def run(args, data):
    if args.command == "room":
        if args.action == "add":
            return rooms.add_room(data, args.name, args.capacity)
        if args.action == "remove":
            return rooms.remove_room(data, args.name)
        return rooms.list_rooms(data)
    if args.command == "book":
        return bookings.book(data, args.room, args.start, args.end, args.by, args.people, args.repeat, args.count,
                             args.wait)
    if args.command == "cancel":
        return bookings.cancel(data, args.id, args.series)
    if args.command == "waitlist":
        return bookings.list_waiting(data)
    if args.command == "list":
        return bookings.list_bookings(data, args.room, args.first, args.last, args.by)
    if args.command == "free":
        return reports.free_gaps(data, args.room, args.date, args.minutes, args.open, args.close)
    if args.command == "import":
        return importer.import_csv(data, args.file)
    if args.command == "export":
        return exporter.export_csv(data, args.file)
    return reports.usage(data, args.first, args.last)


def main():
    args = build_parser().parse_args()
    with store.locked(args.db):
        data = store.load(args.db)
        try:
            result = run(args, data)
        except BookingError as error:
            print(json.dumps({"error": str(error)}), file=sys.stderr)
            return 1
        store.save(args.db, data)
    print(json.dumps(result))
    return 0
