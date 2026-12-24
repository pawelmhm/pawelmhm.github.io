import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from roombook import bookings, importer, reports, rooms, store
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

    def book(self, start, end, room="Oak", by="Ann", **options):
        return bookings.book(self.data, room, f"2027-{start}", f"2027-{end}", by, **options)

    def assertCode(self, code, function, *args, **options):
        before = json.dumps(self.data)
        with self.assertRaises(BookingError) as caught:
            function(*args, **options)
        self.assertEqual(str(caught.exception), code)
        self.assertEqual(json.dumps(self.data), before)

    def test_free_opens_at_half_past_seven(self):
        self.assertEqual(reports.free_gaps(self.data, "Oak", "2027-03-01"), [["07:30", "18:00"]])

    def test_back_to_back(self):
        self.book("03-01T10:00", "03-01T11:00")
        self.book("03-01T09:00", "03-01T10:00")
        self.book("03-01T11:00", "03-01T12:00")
        self.assertCode("conflict", self.book, "03-01T10:59", "03-01T11:01")

    def test_ids_are_not_reused(self):
        self.book("03-01T09:00", "03-01T10:00")
        bookings.cancel(self.data, "1")
        self.assertEqual(self.book("03-01T09:00", "03-01T10:00")["ids"], [2])

    def test_ids_are_not_reused_in_an_old_file(self):
        self.data["bookings"] = [{"id": 7, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00",
                                  "by": "Ann", "people": 1}]
        self.assertEqual(bookings.cancel(self.data, "7", series=True), {"cancelled": [7], "promoted": []})
        self.assertEqual(self.book("03-01T09:00", "03-01T10:00")["ids"], [8])

    def test_remove_room(self):
        self.assertCode("unknown_room", rooms.remove_room, self.data, "Elm")
        self.book("03-01T09:00", "03-01T10:00")
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")
        bookings.cancel(self.data, "1")
        self.data["waiting"] = [{"wait_id": 1, "room": "Oak"}]
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")
        self.data["waiting"] = []
        self.assertEqual(rooms.remove_room(self.data, "Oak"), {"removed": "Oak"})
        self.assertEqual(rooms.list_rooms(self.data), [])

    def test_list_by(self):
        rooms.add_room(self.data, "Elm", "4")
        self.book("03-01T09:00", "03-01T10:00", by="ANN")
        self.book("03-01T10:00", "03-01T11:00", by="Anna")
        self.book("03-01T09:00", "03-01T10:00", by="ann", room="Elm")
        self.book("03-01T11:00", "03-01T12:00", by=None)
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, by="Ann")], [3, 1])
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, room="Oak", by="Ann")], [1])
        self.assertEqual(bookings.list_bookings(self.data, first="2027-03-02", by="Ann"), [])

    def test_wait_and_promote(self):
        self.assertEqual(self.book("03-01T09:00", "03-01T12:00", wait=True), {"ids": [1]})
        for wait_id, (start, end) in enumerate([("09:00", "10:00"), ("09:30", "10:30"), ("10:00", "11:00")], 1):
            self.assertEqual(self.book(f"03-01T{start}", f"03-01T{end}", by="Bob", people="2", wait=True),
                             {"ids": [], "waiting": wait_id})
        self.assertEqual(bookings.waitlist(self.data)[0],
                         {"wait_id": 1, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00",
                          "by": "Bob", "people": 2})
        self.assertEqual(bookings.cancel(self.data, "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([w["wait_id"] for w in bookings.waitlist(self.data)], [2])
        self.assertEqual(bookings.list_bookings(self.data)[0],
                         {"id": 2, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00",
                          "by": "Bob", "people": 2})
        bookings.cancel(self.data, "2")
        self.assertEqual(bookings.cancel(self.data, "3")["promoted"], [4])
        self.assertEqual(self.book("03-01T09:00", "03-01T12:00", wait=True)["waiting"], 4)

    def test_wait_errors(self):
        self.assertCode("bad_value", self.book, "03-01T09:00", "03-01T10:00", wait=True, repeat="daily")
        self.assertCode("conflict", self.book, "03-01T09:00", "03-01T10:00", wait=True, count="2")
        self.assertCode("too_many_people", self.book, "03-01T09:00", "03-01T10:00", wait=True, people="5")

    def test_monthly(self):
        self.book("10-31T23:00", "11-01T01:00", repeat="monthly", count="5")
        self.assertEqual([(b["start"], b["end"]) for b in bookings.list_bookings(self.data)], [
            ("2027-10-31T23:00", "2027-11-01T01:00"), ("2027-11-30T23:00", "2027-12-01T01:00"),
            ("2027-12-31T23:00", "2028-01-01T01:00"), ("2028-01-31T23:00", "2028-02-01T01:00"),
            ("2028-02-29T23:00", "2028-03-01T01:00")])

    def test_monthly_past_the_last_year(self):
        self.assertCode("bad_time", bookings.book, self.data, "Oak", "9999-12-01T09:00", "9999-12-01T10:00", "Ann",
                        repeat="monthly", count="2")

    def test_cancel_series(self):
        self.book("03-01T09:00", "03-01T10:00", repeat="daily", count="4")
        self.book("03-05T09:00", "03-05T10:00")
        self.book("03-03T09:00", "03-04T10:00", wait=True)
        self.assertEqual(bookings.cancel(self.data, "2", series=True), {"cancelled": [2, 3, 4], "promoted": [6]})
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data)], [1, 6, 5])
        self.assertNotIn("series", bookings.list_bookings(self.data)[0])
        self.assertEqual(bookings.cancel(self.data, "5", series=True), {"cancelled": [5], "promoted": []})


class FileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = self.path("data.json")

    def path(self, name):
        return os.path.join(self.folder, name)

    def start(self, *args):
        return subprocess.Popen([sys.executable, "-m", "roombook", "--db", self.db, *args], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    def run_cli(self, *args):
        process = self.start(*args)
        out, err = process.communicate()
        self.assertEqual(process.returncode, 0, err)
        return json.loads(out)

    def test_import_line_numbers(self):
        with open(self.path("in.csv"), "w", newline="") as f:
            f.write('room,start,end,by,people\n'
                    '\n'
                    'Elm,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n'
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"Ann\nLee",1\n'
                    '\n\n'
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"Bob\nLee",1\n')
        data = {"rooms": {"Oak": 4}, "bookings": []}
        self.assertEqual(importer.import_csv(data, self.path("in.csv")), {
            "imported": 1, "errors": [{"line": 3, "error": "unknown_room"}, {"line": 9, "error": "conflict"}]})

    def test_export_and_import_again(self):
        data = {"rooms": {"Oak": 4, 'Big, "B"': 9}, "bookings": []}
        bookings.book(data, "Oak", "2027-03-02T09:00", "2027-03-02T10:00", "Zo\u00eb\r\nLee", "3")
        bookings.book(data, 'Big, "B"', "2027-03-01T09:00", "2027-03-01T10:00", " a\rb ", repeat="daily", count="2")
        self.assertEqual(importer.export_csv(data, self.path("out.csv")), {"exported": 3})
        with open(self.path("out.csv"), encoding="utf-8") as f:
            self.assertEqual(f.readline(), "room,start,end,by,people\n")
        copy = {"rooms": data["rooms"], "bookings": []}
        self.assertEqual(importer.import_csv(copy, self.path("out.csv")), {"imported": 3, "errors": []})
        self.assertEqual(*[[{**b, "id": 0} for b in bookings.list_bookings(d)] for d in (data, copy)])

    def test_command_line(self):
        self.run_cli("room", "add", "Oak", "--capacity", "4")
        slot = ["Oak", "2027-03-01T09:00", "2027-03-01T10:00", "--by", "Ann"]
        self.assertEqual(self.run_cli("book", *slot, "--repeat", "monthly", "--count", "2"), {"ids": [1, 2]})
        self.assertEqual(self.run_cli("book", *slot, "--wait"), {"ids": [], "waiting": 1})
        self.assertEqual(self.run_cli("waitlist")[0]["wait_id"], 1)
        self.assertEqual(len(self.run_cli("list", "--by", "ANN")), 2)
        self.assertEqual(self.run_cli("export", self.path("out.csv")), {"exported": 2})
        self.assertEqual(self.run_cli("free", "Oak", "2027-03-02"), [["07:30", "18:00"]])
        process = self.start("room", "remove", "Oak")
        self.assertEqual(process.communicate(), ("", '{"error": "room_in_use"}\n'))
        self.assertEqual(process.returncode, 1)
        self.assertEqual(self.run_cli("cancel", "1", "--series"), {"cancelled": [1, 2], "promoted": [3]})
        self.assertEqual(self.run_cli("cancel", "3"), {"cancelled": 3, "promoted": []})
        self.assertEqual(self.run_cli("room", "remove", "Oak"), {"removed": "Oak"})

    def test_many_at_once(self):
        self.run_cli("room", "add", "Oak", "--capacity", "4")
        # Two processes want each of the 10 slots.
        running = [self.start("book", "Oak", f"2027-03-{i // 2 + 1:02}T09:00", f"2027-03-{i // 2 + 1:02}T10:00",
                              "--by", "Ann") for i in range(20)]
        for process in running:
            process.communicate()
        self.assertEqual(sorted(p.returncode for p in running), [0] * 10 + [1] * 10)
        found = self.run_cli("list")
        self.assertEqual(len({b["start"] for b in found}), 10)
        self.assertEqual(sorted(b["id"] for b in found), list(range(1, 11)))

    def test_crash_while_saving_keeps_the_old_file(self):
        store.save(self.db, {"rooms": {"Oak": 4}, "bookings": []})
        with mock.patch("os.fsync", side_effect=OSError), self.assertRaises(OSError):
            store.save(self.db, {"rooms": {}, "bookings": []})
        self.assertEqual(store.load(self.db)["rooms"], {"Oak": 4})
        self.assertEqual(os.listdir(self.folder), ["data.json"])

    @unittest.skipIf(os.name == "nt", "POSIX permissions and links")
    def test_save_keeps_permissions_and_links(self):
        store.save(self.db, {"rooms": {}, "bookings": []})
        os.chmod(self.db, 0o660)
        os.symlink(self.db, self.path("link.json"))
        store.save(self.path("link.json"), {"rooms": {"Oak": 4}, "bookings": []})
        self.assertTrue(os.path.islink(self.path("link.json")))
        self.assertEqual(store.load(self.db)["rooms"], {"Oak": 4})
        self.assertEqual(stat.S_IMODE(os.stat(self.db).st_mode), 0o660)


if __name__ == "__main__":
    unittest.main()
