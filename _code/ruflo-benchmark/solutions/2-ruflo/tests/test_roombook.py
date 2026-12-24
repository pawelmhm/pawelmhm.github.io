import json
import os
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

    def book(self, start, end, by="Ann", **options):
        return bookings.book(self.data, "Oak", f"2027-{start}", f"2027-{end}", by, **options)

    def assertCode(self, code, function, *args, **options):
        with self.assertRaises(BookingError) as caught:
            function(*args, **options)
        self.assertEqual(str(caught.exception), code)

    def test_free_opens_at_half_past_seven(self):
        self.assertEqual(reports.free_gaps(self.data, "Oak", "2027-03-01"), [["07:30", "18:00"]])

    def test_back_to_back(self):
        self.book("03-01T09:00", "03-01T10:00")
        self.book("03-01T10:00", "03-01T11:00")
        self.book("03-01T08:00", "03-01T09:00")
        self.assertCode("conflict", self.book, "03-01T09:59", "03-01T10:01")

    def test_ids_are_not_reused(self):
        self.book("03-01T09:00", "03-01T10:00")
        bookings.cancel(self.data, "1")
        self.assertEqual(self.book("03-01T09:00", "03-01T10:00"), {"ids": [2]})

    def test_ids_are_not_reused_in_an_old_data_file(self):
        self.data["bookings"] = [{"id": 7, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00",
                                  "by": "Ann", "people": 1}]
        self.assertEqual(bookings.cancel(self.data, "7", series=True), {"cancelled": [7], "promoted": []})
        self.assertEqual(self.book("03-01T09:00", "03-01T10:00"), {"ids": [8]})

    def test_remove_room(self):
        self.assertCode("unknown_room", rooms.remove_room, self.data, "Elm")
        self.book("03-01T09:00", "03-01T10:00")
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")
        bookings.cancel(self.data, "1")
        self.assertEqual(rooms.remove_room(self.data, "Oak"), {"removed": "Oak"})
        self.assertEqual(self.data["rooms"], {})

    def test_remove_room_with_only_a_waiting_request(self):
        self.data["waiting"] = [{"wait_id": 1, "room": "Oak"}]
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")

    def test_list_by(self):
        self.book("03-01T09:00", "03-01T10:00", "Ann")
        self.book("03-02T09:00", "03-02T10:00", "ANN")
        self.book("03-02T10:00", "03-02T11:00", "Anna")
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, by="ann")], [1, 2])
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, first="2027-03-02", by="ann")], [2])

    def test_wait(self):
        self.assertEqual(self.book("03-01T09:00", "03-01T12:00", wait=True), {"ids": [1]})
        self.assertEqual(self.book("03-01T09:00", "03-01T10:00", "Bob", wait=True), {"ids": [], "waiting": 1})
        self.assertEqual(self.book("03-01T09:30", "03-01T10:30", "Cy", wait=True), {"ids": [], "waiting": 2})
        self.assertEqual(self.book("03-01T10:00", "03-01T11:00", "Di", wait=True), {"ids": [], "waiting": 3})
        self.assertEqual(bookings.waitlist(self.data)[0], {
            "wait_id": 1, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00", "by": "Bob",
            "people": 1})
        self.assertEqual(bookings.cancel(self.data, "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([b["by"] for b in bookings.list_bookings(self.data)], ["Bob", "Di"])
        self.assertEqual([w["by"] for w in bookings.waitlist(self.data)], ["Cy"])
        bookings.cancel(self.data, "2")
        self.assertEqual(bookings.cancel(self.data, "3"), {"cancelled": 3, "promoted": [4]})
        self.book("03-01T09:00", "03-01T09:30")
        self.assertEqual(self.book("03-01T09:00", "03-01T10:00", wait=True), {"ids": [], "waiting": 4})

    def test_wait_still_checks_the_request(self):
        self.book("03-01T09:00", "03-01T10:00")
        self.assertCode("bad_value", self.book, "03-01T09:00", "03-01T10:00", wait=True, repeat="daily")
        self.assertCode("bad_value", self.book, "03-01T09:00", "03-01T10:00", wait=True, count="2")
        self.assertCode("too_many_people", self.book, "03-01T09:00", "03-01T10:00", wait=True, people="5")
        self.assertEqual(bookings.waitlist(self.data), [])

    def test_monthly(self):
        self.book("01-31T23:00", "02-01T01:00", repeat="monthly", count="12")
        found = bookings.list_bookings(self.data)
        self.assertEqual([b["start"][5:10] for b in found][:4], ["01-31", "02-28", "03-31", "04-30"])
        self.assertEqual(found[1]["end"], "2027-03-01T01:00")
        self.assertEqual(found[11]["start"], "2027-12-31T23:00")
        self.assertEqual(found[11]["end"], "2028-01-01T01:00")

    def test_repeat_past_the_last_year(self):
        for repeat in ("daily", "weekly", "monthly"):
            self.assertCode("bad_time", bookings.book, self.data, "Oak", "9999-12-30T09:00", "9999-12-30T10:00", "Ann",
                            repeat=repeat, count="3")
        self.assertEqual(self.data["bookings"], [])

    def test_cancel_series(self):
        self.book("03-01T09:00", "03-01T10:00", repeat="daily", count="4")
        self.book("03-05T09:00", "03-05T10:00", repeat="daily", count="2")
        self.book("03-03T09:00", "03-03T10:00", "Bob", wait=True)
        self.assertNotIn("series", bookings.list_bookings(self.data)[0])
        self.assertEqual(bookings.cancel(self.data, "2", series=True), {"cancelled": [2, 3, 4], "promoted": [7]})
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data)], [1, 7, 5, 6])
        self.assertEqual(bookings.cancel(self.data, "5"), {"cancelled": 5, "promoted": []})


class FileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = os.path.join(self.folder, "data.json")
        self.csv = os.path.join(self.folder, "bookings.csv")

    def start(self, *args):
        return subprocess.Popen([sys.executable, "-m", "roombook", "--db", self.db, *args], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def run_ok(self, *args):
        process = self.start(*args)
        out, err = process.communicate()
        self.assertEqual((process.returncode, err), (0, ""))
        return json.loads(out)

    def test_export_and_import(self):
        data = {"rooms": {"Oak": 4, "Elm, big": 9}, "bookings": []}
        bookings.book(data, "Oak", "2027-03-02T09:00", "2027-03-02T10:00", "Zoë \"Z\"\nLee", "3")
        bookings.book(data, "Elm, big", "2027-03-01T09:00", "2027-03-01T10:00", "Ann", repeat="weekly", count="2")
        self.assertEqual(importer.export_csv(data, self.csv), {"exported": 3})
        with open(self.csv, encoding="utf-8") as f:
            self.assertEqual(f.readline(), "room,start,end,by,people\n")
        copy = {"rooms": data["rooms"], "bookings": []}
        self.assertEqual(importer.import_csv(copy, self.csv), {"imported": 3, "errors": []})

        def without_ids(d):
            return [{k: v for k, v in b.items() if k != "id"} for b in bookings.list_bookings(d)]
        self.assertEqual(without_ids(copy), without_ids(data))

    def test_import_line_numbers(self):
        with open(self.csv, "w") as f:
            f.write('room,start,end,by,people\n'                          # 1
                    '\n\n'                                                # 2, 3
                    'Elm,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n'       # 4
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"A\nB",1\n'    # 5, 6
                    'Elm,2027-03-01T09:00,2027-03-01T10:00,"A\nB",1\n'    # 7, 8
                    'Oak,bad,2027-03-01T10:00,Ann,1\n')                   # 9
        result = importer.import_csv({"rooms": {"Oak": 4}, "bookings": []}, self.csv)
        self.assertEqual(result, {"imported": 1, "errors": [
            {"line": 4, "error": "unknown_room"}, {"line": 8, "error": "unknown_room"},
            {"line": 9, "error": "bad_time"}]})

    def test_command_line(self):
        slot = ("Oak", "2027-01-31T09:00", "2027-01-31T10:00")
        self.run_ok("room", "add", "Oak", "--capacity", "4")
        self.assertEqual(self.run_ok("free", "Oak", "2027-01-31"), [["07:30", "18:00"]])
        self.assertEqual(self.run_ok("book", *slot, "--by", "Ann", "--repeat", "monthly", "--count", "2"),
                         {"ids": [1, 2]})
        self.assertEqual(self.run_ok("book", *slot, "--by", "Bob", "--wait"), {"ids": [], "waiting": 1})
        self.assertEqual(self.run_ok("waitlist")[0]["by"], "Bob")
        self.assertEqual(len(self.run_ok("list", "--by", "aNN")), 2)
        self.assertEqual(self.run_ok("export", self.csv), {"exported": 2})
        self.assertEqual(self.run_ok("cancel", "1", "--series"), {"cancelled": [1, 2], "promoted": [3]})
        with open(self.db) as f:
            before = f.read()
        process = self.start("room", "remove", "Oak")
        self.assertEqual(process.communicate(), ("", '{"error": "room_in_use"}\n'))
        self.assertEqual(process.returncode, 1)
        with open(self.db) as f:
            self.assertEqual(f.read(), before)
        self.run_ok("cancel", "3")
        self.assertEqual(self.run_ok("room", "remove", "Oak"), {"removed": "Oak"})

    def test_many_processes_at_once(self):
        self.run_ok("room", "add", "Oak", "--capacity", "4")
        different = [self.start("book", "Oak", f"2027-03-{d:02}T09:00", f"2027-03-{d:02}T10:00", "--by", "Ann")
                     for d in range(1, 13)]
        same = [self.start("book", "Oak", "2027-04-01T09:00", "2027-04-01T10:00", "--by", "Bob") for _ in range(8)]
        for process in different + same:
            process.communicate()
        self.assertEqual([p.returncode for p in different], [0] * 12)
        self.assertEqual(sorted(p.returncode for p in same), [0] + [1] * 7)
        found = self.run_ok("list")
        self.assertEqual(sorted(b["id"] for b in found), list(range(1, 14)))

    def test_failed_save_keeps_the_old_file(self):
        store.save(self.db, {"rooms": {"Oak": 4}, "bookings": []})
        with mock.patch("json.dump", side_effect=lambda data, f: f.write('{"roo') and 1 / 0):
            with self.assertRaises(ZeroDivisionError):
                store.save(self.db, {"rooms": {}, "bookings": []})
        self.assertEqual(store.load(self.db)["rooms"], {"Oak": 4})
        self.assertEqual(os.listdir(self.folder), ["data.json"])

    @unittest.skipIf(os.name == "nt", "POSIX permissions")
    def test_save_keeps_permissions_and_symlinks(self):
        store.save(self.db, {"rooms": {}, "bookings": []})
        os.chmod(self.db, 0o664)
        link = os.path.join(self.folder, "link.json")
        os.symlink(self.db, link)
        store.save(link, {"rooms": {"Oak": 4}, "bookings": []})
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.stat(self.db).st_mode & 0o777, 0o664)
        self.assertEqual(store.load(self.db)["rooms"], {"Oak": 4})


if __name__ == "__main__":
    unittest.main()
