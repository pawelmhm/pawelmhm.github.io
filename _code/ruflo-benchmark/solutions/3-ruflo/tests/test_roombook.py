import copy
import os
import tempfile
import unittest
from unittest import mock

from roombook import bookings, exporter, importer, reports, rooms, store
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

    def book(self, start, end, by="Ann", day="2027-03-01", **more):
        return bookings.book(self.data, "Oak", f"{day}T{start}", f"{day}T{end}", by, **more)

    def assertCode(self, code, call, *args, **more):
        before = copy.deepcopy(self.data)
        with self.assertRaises(BookingError) as caught:
            call(*args, **more)
        self.assertEqual(str(caught.exception), code)
        self.assertEqual(self.data, before)

    def test_back_to_back(self):
        self.book("09:00", "10:00")
        self.book("10:00", "11:00")
        self.book("08:00", "09:00")
        self.assertCode("conflict", self.book, "10:59", "12:00")

    def test_ids_are_not_reused(self):
        self.book("09:00", "10:00")
        self.book("10:00", "11:00")
        bookings.cancel(self.data, "2")
        bookings.cancel(self.data, "1")
        self.assertEqual(self.book("10:00", "11:00"), {"ids": [3]})

    def test_ids_in_old_file(self):
        old = {"id": 7, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00", "by": "Ann", "people": 1}
        self.data["bookings"].append(old)
        self.assertEqual(bookings.cancel(self.data, "7", series=True), {"cancelled": [7], "promoted": []})
        self.assertEqual(self.book("09:00", "10:00"), {"ids": [8]})

    def test_free_opens_at_half_past_seven(self):
        self.assertEqual(reports.free_gaps(self.data, "Oak", "2027-03-01"), [["07:30", "18:00"]])

    def test_remove_room(self):
        self.assertCode("unknown_room", rooms.remove_room, self.data, "Elm")
        self.book("09:00", "10:00")
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")
        bookings.cancel(self.data, "1")
        self.assertEqual(rooms.remove_room(self.data, "Oak"), {"removed": "Oak"})
        self.assertEqual(self.data["rooms"], {})

    def test_remove_room_with_waiting_request(self):
        bookings.add_waiting(self.data, "Oak", "2027-03-01T09:00", "2027-03-01T10:00", "Ann", 1)
        self.assertCode("room_in_use", rooms.remove_room, self.data, "Oak")

    def test_list_by(self):
        self.book("09:00", "10:00", "Ann")
        self.book("10:00", "11:00", "Bob")
        self.book("09:00", "10:00", "ANN", day="2027-03-02")
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, by="ann")], [1, 3])
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data, first="2027-03-02", by="ann")], [3])
        self.assertEqual(bookings.list_bookings(self.data, by="An"), [])

    def test_waiting_list(self):
        self.assertEqual(self.book("09:00", "11:00", wait=True), {"ids": [1]})
        self.assertEqual(self.book("09:00", "10:00", "Bob", people="2", wait=True), {"ids": [], "waiting": 1})
        self.assertEqual(self.book("09:30", "10:30", "Cat", wait=True), {"ids": [], "waiting": 2})
        self.assertEqual(self.book("10:00", "11:00", "Dan", wait=True), {"ids": [], "waiting": 3})
        self.assertEqual(bookings.waitlist(self.data)[0], {
            "wait_id": 1, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00", "by": "Bob", "people": 2})
        self.assertEqual(bookings.cancel(self.data, "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([w["wait_id"] for w in bookings.waitlist(self.data)], [2])
        self.assertEqual([(b["by"], b["people"]) for b in bookings.list_bookings(self.data)], [("Bob", 2), ("Dan", 1)])
        self.assertEqual(bookings.cancel(self.data, "2"), {"cancelled": 2, "promoted": []})
        self.assertEqual(bookings.cancel(self.data, "3"), {"cancelled": 3, "promoted": [4]})
        self.assertEqual(self.book("09:00", "10:00", wait=True), {"ids": [], "waiting": 4})

    def test_wait_errors(self):
        self.book("09:00", "10:00")
        self.assertCode("bad_value", self.book, "09:00", "10:00", wait=True, repeat="daily")
        self.assertCode("too_many_people", self.book, "09:00", "10:00", wait=True, people="5")
        self.assertCode("conflict", self.book, "12:00", "13:00", wait=True, count="2")

    def test_monthly(self):
        bookings.book(self.data, "Oak", "2027-01-31T22:00", "2027-02-01T01:00", "Ann", repeat="monthly", count="14")
        found = bookings.list_bookings(self.data)
        self.assertEqual([b["start"][:10] for b in found][:4], ["2027-01-31", "2027-02-28", "2027-03-31", "2027-04-30"])
        self.assertEqual(found[1]["end"], "2027-03-01T01:00")
        self.assertEqual([b["start"][:10] for b in found][11:], ["2027-12-31", "2028-01-31", "2028-02-29"])

    def test_repeat_past_the_last_year(self):
        for repeat in ("monthly", "weekly"):
            self.assertCode("bad_time", self.book, "09:00", "10:00", day="9999-12-31", repeat=repeat, count="2")

    def test_repeat_is_all_or_nothing(self):
        self.book("09:00", "10:00", day="2027-03-03")
        self.assertCode("conflict", self.book, "09:00", "10:00", repeat="daily", count="3")

    def test_cancel_series(self):
        self.book("09:00", "10:00", repeat="daily", count="4")
        self.book("10:00", "11:00", repeat="daily", count="2")
        self.book("09:00", "10:00", "Bob", day="2027-03-03", wait=True)
        self.assertEqual(bookings.cancel(self.data, "2", series=True), {"cancelled": [2, 3, 4], "promoted": [7]})
        self.assertEqual([b["id"] for b in bookings.list_bookings(self.data)], [1, 5, 6, 7])
        self.assertEqual(bookings.cancel(self.data, "7", series=True), {"cancelled": [7], "promoted": []})
        self.assertCode("unknown_booking", bookings.cancel, self.data, "2", series=True)

    def test_list_does_not_show_the_series(self):
        self.book("09:00", "10:00", repeat="daily", count="2")
        self.assertEqual(list(bookings.list_bookings(self.data)[0]), ["id", "room", "start", "end", "by", "people"])


class FileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.csv = os.path.join(self.folder, "b.csv")
        self.db = os.path.join(self.folder, "data.json")
        self.data = {"rooms": {"Oak": 4, "Elm, big": 9}, "bookings": []}

    def test_export_and_import(self):
        for room, hour, by in (("Oak", "10", 'Ann "A", Lee'), ("Oak", "09", "two\r\nlines\n"), ("Elm, big", "09", "")):
            bookings.book(self.data, room, f"2027-03-01T{hour}:00", f"2027-03-01T{hour}:59", by, "3")
        self.assertEqual(exporter.export_csv(self.data, self.csv), {"exported": 3})
        with open(self.csv, newline="") as f:
            self.assertEqual(f.readline().strip(), "room,start,end,by,people")
        other = {"rooms": self.data["rooms"], "bookings": []}
        self.assertEqual(importer.import_csv(other, self.csv), {"imported": 3, "errors": []})

        def without_ids(data):
            return [{**b, "id": 0} for b in bookings.list_bookings(data)]
        self.assertEqual(without_ids(other), without_ids(self.data))

    def test_import_line_numbers(self):
        with open(self.csv, "w") as f:
            f.write("room,start,end,by,people\n"                          # 1
                    "\n\n"                                                # 2, 3
                    "Ash,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n"       # 4
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"A\nB",1\n'    # 5, 6
                    'Oak,2027-03-01T09:00,2027-03-01T10:00,"A\nB",1\n'    # 7, 8
                    "\n"                                                  # 9
                    "Oak,nine,ten,Ann,1\n")                               # 10
        self.assertEqual(importer.import_csv(self.data, self.csv), {"imported": 1, "errors": [
            {"line": 4, "error": "unknown_room"}, {"line": 8, "error": "conflict"}, {"line": 10, "error": "bad_time"}]})

    def test_crash_while_saving(self):
        store.save(self.db, self.data)
        for step in ("os.fsync", "os.replace"):
            with mock.patch(step, side_effect=OSError), self.assertRaises(OSError):
                store.save(self.db, {"rooms": {}, "bookings": []})
            self.assertEqual(store.load(self.db), self.data)
            self.assertEqual(os.listdir(self.folder), ["data.json"])

    def test_save_keeps_permissions_and_links(self):
        store.save(self.db, self.data)
        os.chmod(self.db, 0o664)
        link = os.path.join(self.folder, "link.json")
        os.symlink(self.db, link)
        store.save(link, {"rooms": {}, "bookings": []})
        self.assertTrue(os.path.islink(link))
        self.assertEqual(store.load(self.db)["rooms"], {})
        self.assertEqual(os.stat(self.db).st_mode & 0o777, 0o664)


if __name__ == "__main__":
    unittest.main()
