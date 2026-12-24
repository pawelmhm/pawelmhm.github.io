import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from roombook import bookings, importer, reports, rooms, store
from roombook.errors import BookingError

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def at(hour, day="2027-03-01"):
    return f"{day}T{hour:02}:00"


class Base(unittest.TestCase):
    def setUp(self):
        self.data = {"rooms": {"Elm": 4, "Oak": 4}, "bookings": []}
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = os.path.join(self.folder, "data.json")

    def book(self, start, end, by="Ann", room="Oak", **options):
        return bookings.book(self.data, room, at(start), at(end), by, **options)

    def assertCode(self, code, function, *args, **options):
        with self.assertRaises(BookingError) as caught:
            function(*args, **options)
        self.assertEqual(str(caught.exception), code)

    def command(self, *args):
        return [sys.executable, "-m", "roombook", "--db", self.db, *args]

    def cli(self, *args):
        done = subprocess.run(self.command(*args), cwd=ROOT, capture_output=True, text=True)
        if done.returncode:
            self.assertEqual((done.returncode, done.stdout), (1, ""))
            return json.loads(done.stderr)
        return json.loads(done.stdout)


class BookingTests(Base):
    def test_opening_time(self):
        self.assertEqual(reports.free_gaps(self.data, "Oak", "2027-03-01"), [["07:30", "18:00"]])

    def test_back_to_back(self):
        self.book(10, 11)
        self.book(9, 10)
        self.book(11, 12)
        self.assertCode("conflict", self.book, 10, 11)

    def test_ids_are_not_reused(self):
        self.book(9, 10)
        self.book(10, 11)
        bookings.cancel(self.data, "2")
        self.assertEqual(self.book(10, 11), {"ids": [3]})

    def test_ids_with_old_data_file(self):
        self.data["bookings"] = [{"id": 7, "room": "Oak", "start": at(9), "end": at(10), "by": "Ann", "people": 1}]
        self.assertEqual(bookings.cancel(self.data, "7", series=True), {"cancelled": [7], "promoted": []})
        self.assertEqual(self.book(9, 10), {"ids": [8]})

    def test_remove_room(self):
        self.assertCode("unknown_room", rooms.remove_room, self.data, "Ash")
        self.book(9, 10)
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")
        bookings.cancel(self.data, "1")
        self.assertEqual(rooms.remove_room(self.data, "Oak"), {"removed": "Oak"})
        self.assertNotIn("Oak", self.data["rooms"])
        self.data["waiting"] = [{"wait_id": 1, "room": "Elm"}]
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Elm")

    def test_list_by(self):
        self.book(9, 10, "Ann")
        self.book(10, 11, "ANN", room="Elm")
        self.book(11, 12, "Anna")
        self.book(12, 13, None)
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, by="ann")], [1, 2])
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, room="Elm", by="ann")], [2])


class CsvTests(Base):
    def test_round_trip(self):
        self.book(10, 11, 'Zoë "Z", Ltd\nsecond\rthird\r\nline')
        self.book(9, 10, " Bob ", people="3")
        self.book(9, 10, "", room="Elm")
        path = os.path.join(self.folder, "out.csv")
        self.assertEqual(importer.export_csv(self.data, path), {"exported": 3})
        with open(path) as f:
            self.assertEqual(f.readline(), "room,start,end,by,people\n")
        other = {"rooms": dict(self.data["rooms"]), "bookings": []}
        self.assertEqual(importer.import_csv(other, path), {"imported": 3, "errors": []})

        def rows(data):
            return [{**b, "id": None} for b in bookings.list_bookings(data)]
        self.assertEqual(rows(other), rows(self.data))

    def test_import_line_numbers(self):
        path = os.path.join(self.folder, "in.csv")
        with open(path, "w") as f:
            f.write("room,start,end,by,people\n"
                    "\n\n"
                    f"Ash,{at(9)},{at(10)},Ann,1\n"                 # line 4
                    f'Oak,{at(9)},{at(10)},"Ann\nBob",1\n'          # lines 5 and 6
                    f'Oak,{at(9)},{at(10)},"Ann\nBob",1\n'          # lines 7 and 8
                    f"Oak,{at(9)},{at(10)},Ann,x\n")                # line 9
        self.assertEqual(importer.import_csv(self.data, path), {"imported": 1, "errors": [
            {"line": 4, "error": "unknown_room"}, {"line": 8, "error": "conflict"}, {"line": 9, "error": "bad_value"}]})


class WaitingTests(Base):
    def test_promoted_oldest_first(self):
        self.assertEqual(self.book(9, 12, wait=True), {"ids": [1]})
        self.assertEqual(self.book(9, 11, "Bob", wait=True), {"ids": [], "waiting": 1})
        self.assertEqual(self.book(10, 12, "Cat", wait=True), {"ids": [], "waiting": 2})
        self.assertEqual(self.book(11, 12, "Dan", people="2", wait=True), {"ids": [], "waiting": 3})
        self.assertEqual(bookings.waitlist(self.data)[2], {
            "wait_id": 3, "room": "Oak", "start": at(11), "end": at(12), "by": "Dan", "people": 2})
        self.assertEqual(bookings.cancel(self.data, "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([b["by"] for b in bookings.list_bookings(self.data)], ["Bob", "Dan"])
        self.assertEqual([w["wait_id"] for w in bookings.waitlist(self.data)], [2])
        bookings.cancel(self.data, "2")
        self.assertEqual(bookings.cancel(self.data, "3"), {"cancelled": 3, "promoted": [4]})
        self.assertEqual(bookings.waitlist(self.data), [])
        self.assertEqual(self.book(10, 12, wait=True), {"ids": [], "waiting": 4})

    def test_broken_rules(self):
        self.assertCode("bad_value", self.book, 9, 10, wait=True, repeat="daily")
        self.assertCode("bad_value", self.book, 9, 10, wait=True, count="2")
        self.book(9, 10)
        self.assertCode("too_many_people", self.book, 9, 10, wait=True, people="5")
        self.assertEqual(bookings.waitlist(self.data), [])


class SeriesTests(Base):
    def test_monthly(self):
        bookings.book(self.data, "Oak", "2027-12-31T23:00", "2028-01-01T01:00", "Ann", repeat="monthly", count="4")
        self.assertEqual([(b["start"], b["end"]) for b in bookings.list_bookings(self.data)], [
            ("2027-12-31T23:00", "2028-01-01T01:00"), ("2028-01-31T23:00", "2028-02-01T01:00"),
            ("2028-02-29T23:00", "2028-03-01T01:00"), ("2028-03-31T23:00", "2028-04-01T01:00")])

    def test_after_the_last_year(self):
        for repeat in ("weekly", "monthly"):
            self.assertCode("bad_time", bookings.book, self.data, "Oak", "9999-12-30T09:00", "9999-12-30T10:00", "Ann",
                            repeat=repeat, count="2")
        self.assertEqual(self.data["bookings"], [])

    def test_cancel_series(self):
        self.book(9, 10, repeat="daily", count="4")
        self.book(10, 11, repeat="daily", count="2")
        bookings.book(self.data, "Oak", at(9, "2027-03-03"), at(10, "2027-03-03"), "Bob", wait=True)
        self.assertEqual(bookings.cancel(self.data, "2", series=True), {"cancelled": [2, 3, 4], "promoted": [7]})
        self.assertEqual(sorted(b["id"] for b in self.data["bookings"]), [1, 5, 6, 7])
        self.assertEqual(bookings.cancel(self.data, "5"), {"cancelled": 5, "promoted": []})
        self.assertEqual(bookings.cancel(self.data, "7", series=True), {"cancelled": [7], "promoted": []})

    def test_list_shows_no_new_fields(self):
        self.book(9, 10, repeat="daily", count="2")
        self.assertEqual(list(bookings.list_bookings(self.data)[0]), ["id", "room", "start", "end", "by", "people"])


class StoreTests(Base):
    def test_failed_save_keeps_the_old_file(self):
        store.save(self.db, self.data)
        for target in ("roombook.store.json.dump", "roombook.store.os.replace"):
            with mock.patch(target, side_effect=OSError), self.assertRaises(OSError):
                store.save(self.db, {})
            self.assertEqual(store.load(self.db), self.data)
            self.assertEqual(os.listdir(self.folder), ["data.json"])

    def test_leftover_of_a_crash(self):
        with open(self.db + ".tmp", "w") as f:
            f.write('{"roo')
        store.save(self.db, self.data)
        self.assertEqual(store.load(self.db), self.data)

    @unittest.skipIf(os.name == "nt", "POSIX only")
    def test_keeps_mode_and_link(self):
        store.save(self.db, self.data)
        os.chmod(self.db, 0o660)
        link = os.path.join(self.folder, "link.json")
        os.symlink(self.db, link)
        store.save(link, {"rooms": {}, "bookings": []})
        self.assertTrue(os.path.islink(link))
        self.assertEqual(store.load(self.db)["rooms"], {})
        self.assertEqual(os.stat(self.db).st_mode & 0o777, 0o660)

    def test_many_at_once(self):
        store.save(self.db, self.data)
        # Every slot is requested twice: one request must win, the other must be refused.
        slots = [at(hour) for hour in range(8, 18)] * 2
        running = [subprocess.Popen(self.command("book", "Oak", s, s[:-2] + "59", "--by", "Ann"), cwd=ROOT,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE) for s in slots]
        for process in running:
            process.communicate()
        self.assertEqual(sorted(p.returncode for p in running), [0] * 10 + [1] * 10)
        found = bookings.list_bookings(store.load(self.db))
        self.assertEqual([b["start"] for b in found], slots[:10])
        self.assertEqual(sorted(b["id"] for b in found), list(range(1, 11)))


class CommandLineTests(Base):
    def test_commands(self):
        self.cli("room", "add", "Oak", "--capacity", "4")
        self.cli("room", "add", "Elm", "--capacity", "4")
        self.assertEqual(self.cli("room", "remove", "Elm"), {"removed": "Elm"})
        self.assertEqual(self.cli("free", "Oak", "2027-01-31"), [["07:30", "18:00"]])
        slot = ("Oak", "2027-01-31T09:00", "2027-01-31T10:00")
        self.assertEqual(self.cli("book", *slot, "--by", "Ann", "--repeat", "monthly", "--count", "3"), {"ids": [1, 2, 3]})
        self.assertEqual(self.cli("book", *slot, "--by", "Bob", "--wait"), {"ids": [], "waiting": 1})
        self.assertEqual([w["by"] for w in self.cli("waitlist")], ["Bob"])
        with open(self.db) as f:
            before = f.read()
        self.assertEqual(self.cli("book", *slot, "--by", "Bob", "--wait", "--repeat", "daily"), {"error": "bad_value"})
        with open(self.db) as f:
            self.assertEqual(f.read(), before)
        self.assertEqual([b["id"] for b in self.cli("list", "--by", "ANN", "--from", "2027-02-28")], [2, 3])
        self.assertEqual(self.cli("cancel", "1", "--series"), {"cancelled": [1, 2, 3], "promoted": [4]})
        self.assertEqual(self.cli("export", os.path.join(self.folder, "out.csv")), {"exported": 1})
        self.assertEqual(self.cli("cancel", "4"), {"cancelled": 4, "promoted": []})
        self.assertEqual(self.cli("waitlist"), [])


if __name__ == "__main__":
    unittest.main()
