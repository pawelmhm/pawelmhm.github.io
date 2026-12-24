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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def at(hour, day="2027-03-01"):
    return f"{day}T{hour:02}:00"


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.data = {"rooms": {}, "bookings": []}
        rooms.add_room(self.data, "Oak", "4")

    def book(self, start, end, by="Ann", **options):
        return bookings.book(self.data, "Oak", at(start), at(end), by, **options)

    def assertCode(self, code, function, *args, **options):
        before = json.dumps(self.data)
        with self.assertRaises(BookingError) as caught:
            function(*args, **options)
        self.assertEqual(str(caught.exception), code)
        self.assertEqual(json.dumps(self.data), before)

    def test_book_and_cancel(self):
        self.assertEqual(self.book(9, 10), {"ids": [1]})
        self.assertEqual(bookings.cancel(self.data, "1"), {"cancelled": 1, "promoted": []})
        self.assertEqual(self.data["bookings"], [])

    def test_conflict(self):
        self.book(9, 11)
        self.assertCode("conflict", self.book, 10, 12)

    def test_back_to_back(self):
        self.book(10, 11)
        self.assertEqual(self.book(11, 12), {"ids": [2]})
        self.assertEqual(self.book(9, 10), {"ids": [3]})

    def test_usage(self):
        self.book(9, 12)
        self.assertEqual(reports.usage(self.data, "2027-03-01", "2027-03-01")[0]["minutes"], 180)

    def test_free_opens_at_half_past_seven(self):
        self.assertEqual(reports.free_gaps(self.data, "Oak", "2027-03-01"), [["07:30", "18:00"]])

    def test_ids_are_not_reused(self):
        self.book(9, 10)
        self.book(10, 11)
        bookings.cancel(self.data, "2")
        self.assertEqual(self.book(10, 11), {"ids": [3]})

    def test_ids_with_old_data(self):
        old = {"id": 7, "room": "Oak", "start": at(9), "end": at(10), "by": "Ann", "people": 1}
        self.data["bookings"].append(old)
        self.assertEqual(bookings.cancel(self.data, "7", series=True), {"cancelled": [7], "promoted": []})
        self.assertEqual(self.book(9, 10), {"ids": [8]})

    def test_remove_room(self):
        self.assertCode("unknown_room", rooms.remove_room, self.data, "Elm")
        self.book(9, 10)
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")
        bookings.cancel(self.data, "1")
        self.assertEqual(rooms.remove_room(self.data, "Oak"), {"removed": "Oak"})
        self.assertEqual(rooms.list_rooms(self.data), [])

    def test_remove_room_with_waiting_request(self):
        self.data["waiting"] = [{"wait_id": 1, "room": "Oak", "start": at(9), "end": at(10), "by": "Al", "people": 1}]
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")

    def test_list_by_person(self):
        rooms.add_room(self.data, "Elm", "4")
        self.book(9, 10, "Ann")
        self.book(10, 11, "Bob")
        bookings.book(self.data, "Elm", at(9), at(10), "ANN")
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, by="ann")], [3, 1])
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, room="Oak", by="aNN")], [1])
        self.assertEqual(bookings.list_bookings(self.data, by="An"), [])

    def test_wait_and_promote(self):
        self.assertEqual(self.book(9, 12, wait=True), {"ids": [1]})
        self.assertEqual(self.book(9, 11, "Bob", wait=True), {"ids": [], "waiting": 1})
        self.assertEqual(self.book(10, 12, "Cat", wait=True), {"ids": [], "waiting": 2})
        self.assertEqual(self.book(11, 12, "Dan", people="2", wait=True), {"ids": [], "waiting": 3})
        self.assertEqual(bookings.cancel(self.data, "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([(b["by"], b["people"]) for b in bookings.list_bookings(self.data)], [("Bob", 1), ("Dan", 2)])
        self.assertEqual(bookings.waitlist(self.data),
                         [{"wait_id": 2, "room": "Oak", "start": at(10), "end": at(12), "by": "Cat", "people": 1}])
        bookings.cancel(self.data, "2")
        self.assertEqual(bookings.cancel(self.data, "3")["promoted"], [4])
        self.assertEqual(self.book(10, 12, wait=True), {"ids": [], "waiting": 4})

    def test_wait_errors(self):
        self.book(9, 10)
        self.assertCode("bad_value", self.book, 9, 10, repeat="daily", wait=True)
        self.assertCode("too_many_people", self.book, 9, 10, people="5", wait=True)
        self.assertCode("conflict", self.book, 11, 12, count="2", wait=True)

    def test_monthly(self):
        bookings.book(self.data, "Oak", "2027-01-31T22:00", "2027-02-01T01:00", "Ann", repeat="monthly", count="13")
        found = [(b["start"], b["end"]) for b in bookings.list_bookings(self.data)]
        self.assertEqual(found[:4], [("2027-01-31T22:00", "2027-02-01T01:00"), ("2027-02-28T22:00", "2027-03-01T01:00"),
                                     ("2027-03-31T22:00", "2027-04-01T01:00"), ("2027-04-30T22:00", "2027-05-01T01:00")])
        self.assertEqual(found[11][0], "2027-12-31T22:00")
        self.assertEqual(found[12][0], "2028-01-31T22:00")

    def test_repeat_past_the_last_year(self):
        for repeat in ("monthly", "weekly"):
            self.assertCode("bad_time", bookings.book, self.data, "Oak", "9999-12-28T09:00", "9999-12-28T10:00", "Ann",
                            repeat=repeat, count="2")

    def test_cancel_series(self):
        self.book(9, 10, repeat="daily", count="4")
        self.book(10, 11, repeat="daily", count="2")
        bookings.book(self.data, "Oak", at(9, "2027-03-03"), at(10, "2027-03-03"), "Bob", wait=True)
        self.assertEqual(bookings.cancel(self.data, "2", series=True), {"cancelled": [2, 3, 4], "promoted": [7]})
        self.assertEqual(sorted(b["id"] for b in self.data["bookings"]), [1, 5, 6, 7])

    def test_list_does_not_show_the_series(self):
        self.book(9, 10, repeat="daily", count="2")
        self.assertEqual(list(bookings.list_bookings(self.data)[0]), ["id", "room", "start", "end", "by", "people"])


class CommandTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = self.path("data.json")

    def path(self, name):
        return os.path.join(self.folder, name)

    def start(self, *args, db=None):
        return subprocess.Popen([sys.executable, "-m", "roombook", "--db", db or self.db, *args], cwd=ROOT, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def ok(self, *args, db=None):
        process = self.start(*args, db=db)
        out, err = process.communicate()
        self.assertEqual((process.returncode, err), (0, ""))
        return json.loads(out)

    def fails(self, code, *args):
        process = self.start(*args)
        out, err = process.communicate()
        self.assertEqual((process.returncode, out, json.loads(err)), (1, "", {"error": code}))

    def test_commands(self):
        self.ok("room", "add", "Oak", "--capacity", "4")
        self.fails("unknown_room", "room", "remove", "Elm")
        self.assertEqual(self.ok("book", "Oak", at(9), at(10), "--by", "Ann", "--repeat", "monthly", "--count", "2"),
                         {"ids": [1, 2]})
        self.assertEqual(self.ok("book", "Oak", at(9), at(10), "--by", "Bob", "--wait"), {"ids": [], "waiting": 1})
        self.fails("bad_value", "book", "Oak", at(9), at(10), "--by", "Bob", "--wait", "--repeat", "daily")
        self.assertEqual(self.ok("waitlist")[0]["by"], "Bob")
        self.assertEqual(len(self.ok("list", "--by", "ANN", "--to", "2027-03-31")), 1)
        self.assertEqual(self.ok("free", "Oak", "2027-03-01")[0], ["07:30", "09:00"])
        self.assertEqual(self.ok("cancel", "1", "--series"), {"cancelled": [1, 2], "promoted": [3]})
        self.assertEqual(self.ok("cancel", "3"), {"cancelled": 3, "promoted": []})
        self.assertEqual(self.ok("room", "remove", "Oak"), {"removed": "Oak"})

    def test_export_and_import(self):
        other = self.path("other.json")
        for db in (self.db, other):
            self.ok("room", "add", "Oak, big", "--capacity", "4", db=db)
        names = ['Zoë "Z", Ltd', "two\nlines", "cr\r\nlf", " spaces ", ""]
        for i, name in reversed(list(enumerate(names))):
            self.ok("book", "Oak, big", at(9 + i), at(10 + i), "--by", name, "--people", "3")
        file = self.path("out.csv")
        self.assertEqual(self.ok("export", file), {"exported": 5})
        with open(file, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["room", "start", "end", "by", "people"])
        self.assertEqual([row[3] for row in rows[1:]], names)
        self.assertEqual(self.ok("import", file, db=other), {"imported": 5, "errors": []})
        before, after = self.ok("list"), self.ok("list", db=other)
        for b in before + after:
            del b["id"]
        self.assertEqual(before, after)

    def test_import_line_numbers(self):
        self.ok("room", "add", "Oak", "--capacity", "4")
        file = self.path("in.csv")
        with open(file, "w") as f:
            f.write("room,start,end,by,people\n"
                    "\n"
                    "Elm,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n"
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"Ann\nLee",1\n'
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"Bob\nLee",1\n'
                    "Oak,x,2027-03-01T10:00,Ann,1\n")
        self.assertEqual(self.ok("import", file), {"imported": 1, "errors": [
            {"line": 3, "error": "unknown_room"}, {"line": 7, "error": "conflict"}, {"line": 8, "error": "bad_time"}]})

    def test_many_at_once(self):
        self.ok("room", "add", "Oak", "--capacity", "4")
        # Every slot is requested twice: exactly one of the two may win.
        processes = [self.start("book", "Oak", at(i // 2), at(i // 2 + 1), "--by", str(i)) for i in range(24)]
        results = [(p.communicate(), p.returncode)[1] for p in processes]
        self.assertEqual(sorted(results), [0] * 12 + [1] * 12)
        found = self.ok("list")
        self.assertEqual([b["start"] for b in found], [at(i) for i in range(12)])
        self.assertEqual(sorted(b["id"] for b in found), list(range(1, 13)))

    def test_commands_wait_for_the_lock(self):
        with store.locked(self.db):
            process = self.start("room", "add", "Oak", "--capacity", "4")
            with self.assertRaises(subprocess.TimeoutExpired):
                process.wait(timeout=1)
            self.assertFalse(os.path.exists(self.db))
        process.communicate()
        self.assertEqual(process.returncode, 0)

    def test_failed_save_keeps_the_old_file(self):
        store.save(self.db, {"rooms": {"Oak": 4}, "bookings": []})
        with self.assertRaises(TypeError):
            store.save(self.db, {"rooms": {}, "bookings": [object()]})
        with mock.patch("os.replace", side_effect=OSError), self.assertRaises(OSError):
            store.save(self.db, {"rooms": {}, "bookings": []})
        self.assertEqual(store.load(self.db)["rooms"], {"Oak": 4})
        self.assertEqual(os.listdir(self.folder), ["data.json"])

    def test_save_keeps_mode_and_symlink_and_ignores_leftovers(self):
        store.save(self.db, {"rooms": {}, "bookings": []})
        os.chmod(self.db, 0o640)
        link = self.path("link.json")
        os.symlink(self.db, link)
        with open(self.db + ".tmp", "w") as f:
            f.write('{"half')
        store.save(link, {"rooms": {"Oak": 4}, "bookings": []})
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.stat(self.db).st_mode & 0o777, 0o640)
        self.assertEqual(store.load(self.db)["rooms"], {"Oak": 4})


if __name__ == "__main__":
    unittest.main()
