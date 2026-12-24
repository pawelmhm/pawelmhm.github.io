"""Command line: python3 -m roombook --db FILE COMMAND ..."""
import argparse
import json
import sys

from . import bookings, importer, reports, rooms, store
from .errors import BookingError


def build_parser():
    p = argparse.ArgumentParser(prog="roombook", description="Shows availble rooms and books them.")
    p.add_argument("--db", required=True, help="the data file; created if missing")
    commands = p.add_subparsers(dest="command", required=True)

    room = commands.add_parser("room", help="add or list rooms").add_subparsers(dest="action", required=True)
    add = room.add_parser("add")
    add.add_argument("name")
    add.add_argument("--capacity", required=True)
    room.add_parser("list")

    c = commands.add_parser("book", help="book a room")
    for name in ("room", "start", "end"):
        c.add_argument(name)
    c.add_argument("--by", required=True)
    c.add_argument("--people", default="1")
    c.add_argument("--repeat", choices=["daily", "weekly"])
    c.add_argument("--count", default="1")

    c = commands.add_parser("cancel", help="cancel a booking")
    c.add_argument("id")

    c = commands.add_parser("list", help="list bookings")
    c.add_argument("--room")
    c.add_argument("--from", dest="first")
    c.add_argument("--to", dest="last")

    c = commands.add_parser("free", help="show availble gaps on a day")
    c.add_argument("room")
    c.add_argument("date")
    c.add_argument("--minutes", default="30")
    c.add_argument("--open", default="08:00")
    c.add_argument("--close", default="18:00")

    c = commands.add_parser("import", help="import bookings from a CSV file")
    c.add_argument("file")

    c = commands.add_parser("report", help="usage per room")
    c.add_argument("--from", dest="first", required=True)
    c.add_argument("--to", dest="last", required=True)
    return p


def run(args, data):
    if args.command == "room":
        return rooms.add_room(data, args.name, args.capacity) if args.action == "add" else rooms.list_rooms(data)
    if args.command == "book":
        return bookings.book(data, args.room, args.start, args.end, args.by, args.people, args.repeat, args.count)
    if args.command == "cancel":
        return bookings.cancel(data, args.id)
    if args.command == "list":
        return bookings.list_bookings(data, args.room, args.first, args.last)
    if args.command == "free":
        return reports.free_gaps(data, args.room, args.date, args.minutes, args.open, args.close)
    if args.command == "import":
        return importer.import_csv(data, args.file)
    return reports.usage(data, args.first, args.last)


def main():
    args = build_parser().parse_args()
    data = store.load(args.db)
    try:
        result = run(args, data)
    except BookingError as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    store.save(args.db, data)
    print(json.dumps(result))
    return 0
