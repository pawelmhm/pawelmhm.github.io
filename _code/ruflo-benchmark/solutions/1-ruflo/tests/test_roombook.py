import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from roombook import bookings, reports, rooms, store
from roombook.errors import BookingError


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.data = {"rooms": {}, "bookings": []}
        rooms.add_room(self.data, "Oak", "4")

    def test_book_and_cancel(self):
        self.assertEqual(bookings.book(self.data, "Oak", "2027-03-01T09:00", "2027-03-01T10:00", "Ann"), {"ids": [1]})
        self.assertEqual(bookings.cancel(self.data, "1")["cancelled"], 1)
        self.assertEqual(self.data["bookings"], [])

    def test_conflict(self):
        bookings.book(self.data, "Oak", "2027-03-01T09:00", "2027-03-01T11:00", "Ann")
        with self.assertRaises(BookingError):
            bookings.book(self.data, "Oak", "2027-03-01T10:00", "2027-03-01T12:00", "Bob")

    def test_usage(self):
        bookings.book(self.data, "Oak", "2027-03-01T09:00", "2027-03-01T12:00", "Ann")
        self.assertEqual(reports.usage(self.data, "2027-03-01", "2027-03-01")[0]["minutes"], 180)

    def test_free_opens_at_half_past_seven(self):
        self.assertEqual(reports.free_gaps(self.data, "Oak", "2027-03-01"), [["07:30", "18:00"]])


def day(number, start="09:00", end="10:00"):
    return f"2027-03-{number:02}T{start}", f"2027-03-{number:02}T{end}"


class CliTests(unittest.TestCase):
    """Runs the real command line on a real file."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = self.path("data.json")
        self.ok("room", "add", "Oak", "--capacity", "4")

    def path(self, name):
        return os.path.join(self.folder, name)

    def start(self, *args, db=None):
        return subprocess.Popen([sys.executable, "-m", "roombook", "--db", db or self.db, *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def ok(self, *args, db=None):
        process = self.start(*args, db=db)
        out, err = process.communicate()
        self.assertEqual((process.returncode, err), (0, ""))
        return json.loads(out)

    def fails(self, code, *args):
        with open(self.db) as f:
            before = f.read()
        process = self.start(*args)
        out, err = process.communicate()
        self.assertEqual((process.returncode, out, json.loads(err)), (1, "", {"error": code}))
        with open(self.db) as f:
            self.assertEqual(f.read(), before)

    def book(self, slot, *extra, by="Ann", room="Oak"):
        return self.ok("book", room, *slot, "--by", by, *extra)

    def starts(self):
        return [b["start"][:10] for b in self.ok("list")]

    def test_help_and_default_opening_time(self):
        out, _ = self.start("--help").communicate()
        self.assertIn("available", out)
        self.assertEqual(self.ok("free", "Oak", "2027-03-01"), [["07:30", "18:00"]])
        self.assertEqual(self.ok("free", "Oak", "2027-03-01", "--open", "08:00"), [["08:00", "18:00"]])

    def test_back_to_back(self):
        self.book(day(1, "10:00", "11:00"))
        self.book(day(1, "09:00", "10:00"))
        self.book(day(1, "11:00", "12:00"))
        self.fails("conflict", "book", "Oak", *day(1, "09:59", "10:01"), "--by", "Bob")

    def test_ids_are_not_reused(self):
        self.book(day(1))
        self.book(day(2))
        self.ok("cancel", "2")
        self.ok("cancel", "1")
        self.assertEqual(self.book(day(3)), {"ids": [3]})

    def test_old_data_file(self):
        old = {"rooms": {"Oak": 4}, "bookings": [
            {"id": i, "room": "Oak", "start": day(i)[0], "end": day(i)[1], "by": "Ann", "people": 1} for i in (1, 2, 5)]}
        with open(self.db, "w") as f:
            json.dump(old, f)
        self.assertEqual(self.ok("list"), old["bookings"])
        self.assertEqual(self.ok("waitlist"), [])
        self.assertEqual(self.ok("cancel", "5", "--series"), {"cancelled": [5], "promoted": []})
        self.assertEqual(self.book(day(6)), {"ids": [6]})

    def test_remove_room(self):
        self.fails("unknown_room", "room", "remove", "Elm")
        self.book(day(1))
        self.fails("room_in_use", "room", "remove", "Oak")
        self.ok("cancel", "1")
        self.assertEqual(self.ok("room", "remove", "Oak"), {"removed": "Oak"})
        self.assertEqual(self.ok("room", "list"), [])

    def test_remove_room_with_only_waiting_requests(self):
        data = {"rooms": {"Oak": 4}, "bookings": [], "waiting": [{"wait_id": 1, "room": "Oak"}]}
        with self.assertRaisesRegex(BookingError, "room_in_use"):
            rooms.remove_room(data, "Oak")

    def test_list_by(self):
        self.ok("room", "add", "Elm", "--capacity", "4")
        self.book(day(1))
        self.book(day(2), by="ANN")
        self.book(day(2), by="ann", room="Elm")
        self.book(day(3), by="Anna")
        self.assertEqual([b["id"] for b in self.ok("list", "--by", "aNN")], [1, 3, 2])
        self.assertEqual([b["id"] for b in self.ok("list", "--by", "ann", "--room", "Oak", "--from", "2027-03-02")], [2])
        self.assertEqual(self.ok("list", "--by", ""), [])

    def test_export_and_import(self):
        self.book(day(2), "--people", "3", by='Łucja "Lu", O\'Neil\nSales')
        self.book(day(1), "--repeat", "weekly", "--count", "2")
        file = self.path("out.csv")
        self.assertEqual(self.ok("export", file), {"exported": 3})
        with open(file, newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[:2], [["room", "start", "end", "by", "people"], ["Oak", *day(1), "Ann", "1"]])
        other = self.path("other.json")
        self.ok("room", "add", "Oak", "--capacity", "4", db=other)
        self.assertEqual(self.ok("import", file, db=other), {"imported": 3, "errors": []})
        without_ids = [[{**b, "id": None} for b in self.ok("list", db=db)] for db in (self.db, other)]
        self.assertEqual(*without_ids)

    def test_import_line_numbers(self):
        file = self.path("in.csv")
        with open(file, "w", newline="") as f:
            f.write("room,start,end,by,people\r\n"                            # line 1
                    "\r\n\r\n"                                               # lines 2 and 3
                    "Elm,2027-03-01T09:00,2027-03-01T10:00,Ann,1\r\n"         # line 4
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"Ann\r\nLee",1\r\n'  # lines 5 and 6
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"Bob\r\nLee",1\r\n'  # lines 7 and 8
                    "Oak,nonsense,2027-03-01T10:00,Ann,1\r\n")                # line 9
        self.assertEqual(self.ok("import", file), {"imported": 1, "errors": [
            {"line": 4, "error": "unknown_room"}, {"line": 8, "error": "conflict"}, {"line": 9, "error": "bad_time"}]})

    def test_waiting_list(self):
        self.assertEqual(self.book(day(1, "09:00", "12:00"), "--wait"), {"ids": [1]})
        self.assertEqual(self.book(day(1, "09:00", "10:00"), "--wait", by="Bob"), {"ids": [], "waiting": 1})
        self.assertEqual(self.book(day(1, "09:30", "11:00"), "--wait", by="Cid"), {"ids": [], "waiting": 2})
        self.assertEqual(self.book(day(1, "10:00", "11:00"), "--wait", "--people", "2", by="Dee"),
                         {"ids": [], "waiting": 3})
        start, end = day(1, "09:30", "11:00")
        cid = {"wait_id": 2, "room": "Oak", "start": start, "end": end, "by": "Cid", "people": 1}
        self.assertEqual([w["wait_id"] for w in self.ok("waitlist")], [1, 2, 3])
        self.assertEqual(self.ok("cancel", "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([(b["id"], b["by"], b["people"]) for b in self.ok("list")], [(2, "Bob", 1), (3, "Dee", 2)])
        self.assertEqual(self.ok("waitlist"), [cid])
        self.ok("cancel", "2")
        self.assertEqual(self.ok("cancel", "3"), {"cancelled": 3, "promoted": [4]})
        self.assertEqual(self.book(day(1), "--wait"), {"ids": [], "waiting": 4})

    def test_wait_still_checks_the_request(self):
        self.book(day(1))
        self.fails("bad_value", "book", "Oak", *day(1), "--by", "Bob", "--wait", "--repeat", "daily")
        self.fails("too_many_people", "book", "Oak", *day(1), "--by", "Bob", "--wait", "--people", "5")
        self.fails("conflict", "book", "Oak", *day(1), "--by", "Bob")

    def test_monthly(self):
        self.book(("2027-01-31T23:00", "2027-02-01T01:00"), "--repeat", "monthly", "--count", "4")
        self.assertEqual([(b["start"], b["end"]) for b in self.ok("list")], [
            ("2027-01-31T23:00", "2027-02-01T01:00"), ("2027-02-28T23:00", "2027-03-01T01:00"),
            ("2027-03-31T23:00", "2027-04-01T01:00"), ("2027-04-30T23:00", "2027-05-01T01:00")])

    def test_monthly_leap_year_and_year_change(self):
        self.book(("2027-12-30T09:00", "2027-12-30T10:00"), "--repeat", "monthly", "--count", "3")
        self.assertEqual(self.starts(), ["2027-12-30", "2028-01-30", "2028-02-29"])

    def test_repeat_past_the_last_year(self):
        for repeat in ("daily", "monthly"):
            self.fails("bad_time", "book", "Oak", "9999-12-31T09:00", "9999-12-31T10:00", "--by", "Ann",
                       "--repeat", repeat, "--count", "2")

    def test_cancel_series(self):
        self.book(day(1), "--repeat", "daily", "--count", "4")
        self.book(day(9))
        self.assertEqual(self.book(day(3), "--wait", by="Bob"), {"ids": [], "waiting": 1})
        self.assertEqual(self.ok("cancel", "2", "--series"), {"cancelled": [2, 3, 4], "promoted": [6]})
        self.assertEqual(self.starts(), ["2027-03-01", "2027-03-03", "2027-03-09"])
        self.assertEqual(self.ok("cancel", "1"), {"cancelled": 1, "promoted": []})
        self.fails("unknown_booking", "cancel", "2", "--series")

    def test_many_at_the_same_time(self):
        runs = [self.start("book", "Oak", *day(i), "--by", "Ann") for i in range(1, 11)]
        runs += [self.start("book", "Oak", *day(20), "--by", "Bob") for _ in range(10)]
        for process in runs:
            process.communicate()
        self.assertEqual(sorted(p.returncode for p in runs), [0] * 11 + [1] * 9)
        found = self.ok("list")
        self.assertEqual(len(found), 11)
        self.assertEqual(sorted(b["id"] for b in found), list(range(1, 12)))

    def test_crash_while_saving(self):
        with open(self.db) as f:
            before = f.read()

        def half(data, f):
            f.write('{"rooms": ')
            raise KeyboardInterrupt

        with mock.patch("roombook.store.json.dump", half), self.assertRaises(KeyboardInterrupt):
            store.save(self.db, {"rooms": {}, "bookings": []})
        with open(self.db) as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(sorted(os.listdir(self.folder)), ["data.json", "data.json.lock"])

    @unittest.skipIf(os.name == "nt", "POSIX file modes and links")
    def test_saving_keeps_mode_and_link(self):
        os.chmod(self.db, 0o664)
        link = self.path("link.json")
        os.symlink(self.db, link)
        self.ok("book", "Oak", *day(1), "--by", "Ann", db=link)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.stat(self.db).st_mode & 0o777, 0o664)
        self.assertEqual(self.starts(), ["2027-03-01"])


if __name__ == "__main__":
    unittest.main()
