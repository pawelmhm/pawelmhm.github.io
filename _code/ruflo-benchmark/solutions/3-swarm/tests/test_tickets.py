"""Tests for the backlog tickets, mostly through the command line."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def slot(day, start, end):
    return f"2027-03-{day:02}T{start}", f"2027-03-{day:02}T{end}"


class CliCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = os.path.join(folder.name, "data.json")
        self.ok("room", "add", "Oak", "--capacity", "4")

    def command(self, *args):
        return [sys.executable, "-m", "roombook", "--db", self.db, *args]

    def ok(self, *args):
        done = subprocess.run(self.command(*args), cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)

    def fails(self, code, *args):
        with open(self.db) as f:
            before = f.read()
        done = subprocess.run(self.command(*args), cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (1, ""))
        self.assertEqual(json.loads(done.stderr), {"error": code})
        with open(self.db) as f:
            self.assertEqual(f.read(), before)

    def book(self, day, start, end, *more, by="Ann", room="Oak"):
        return self.ok("book", room, *slot(day, start, end), "--by", by, *more)

    def starts(self):
        return [b["start"] for b in self.ok("list")]


class RoomAndListTests(CliCase):
    def test_free_opens_at_half_past_seven(self):
        self.assertEqual(self.ok("free", "Oak", "2027-03-01"), [["07:30", "18:00"]])
        self.assertEqual(self.ok("free", "Oak", "2027-03-01", "--open", "08:00"), [["08:00", "18:00"]])

    def test_back_to_back(self):
        self.book(1, "10:00", "11:00")
        self.book(1, "11:00", "12:00")
        self.book(1, "09:00", "10:00")
        self.fails("conflict", "book", "Oak", *slot(1, "11:59", "12:30"), "--by", "Bob")

    def test_remove_room(self):
        self.fails("unknown_room", "room", "remove", "Elm")
        self.book(1, "09:00", "10:00")
        self.fails("room_in_use", "room", "remove", "Oak")
        self.ok("cancel", "1")
        self.assertEqual(self.ok("room", "remove", "Oak"), {"removed": "Oak"})
        self.assertEqual(self.ok("room", "list"), [])

    def test_list_by_combines_with_other_filters(self):
        self.ok("room", "add", "Elm", "--capacity", "2")
        self.book(1, "09:00", "10:00", by="Ann")
        self.book(1, "09:00", "10:00", by="ANN", room="Elm")
        self.book(2, "09:00", "10:00", by="ann")
        self.book(2, "10:00", "11:00", by="Anna")
        self.assertEqual([b["id"] for b in self.ok("list", "--by", "aNN")], [2, 1, 3])
        self.assertEqual([b["id"] for b in self.ok("list", "--by", "ann", "--room", "Oak", "--to", "2027-03-01")], [1])

    def test_list_shows_only_the_known_fields(self):
        self.book(1, "09:00", "10:00")
        self.assertEqual(list(self.ok("list")[0]), ["id", "room", "start", "end", "by", "people"])


class IdTests(CliCase):
    def test_ids_are_not_reused(self):
        self.book(1, "09:00", "10:00")
        self.ok("cancel", "1")
        self.assertEqual(self.book(1, "09:00", "10:00"), {"ids": [2]})

    def test_old_data_file(self):
        start, end = slot(1, "09:00", "10:00")
        old = {"id": 7, "room": "Oak", "start": start, "end": end, "by": "Ann", "people": 1}
        with open(self.db, "w") as f:
            json.dump({"rooms": {"Oak": 4}, "bookings": [old]}, f)
        self.assertEqual(self.ok("list"), [old])
        self.assertEqual(self.ok("waitlist"), [])
        self.assertEqual(self.ok("cancel", "7", "--series"), {"cancelled": [7], "promoted": []})
        self.assertEqual(self.book(1, "09:00", "10:00"), {"ids": [8]})


class WaitingTests(CliCase):
    def test_books_as_usual_without_conflict(self):
        self.assertEqual(self.book(1, "09:00", "10:00", "--wait"), {"ids": [1]})

    def test_broken_rules(self):
        self.book(1, "09:00", "10:00")
        self.fails("bad_value", "book", "Oak", *slot(1, "09:00", "10:00"), "--by", "B", "--wait", "--repeat", "daily")
        self.fails("too_many_people", "book", "Oak", *slot(1, "09:00", "10:00"), "--by", "B", "--wait", "--people", "5")

    def test_promotes_oldest_first(self):
        self.book(1, "09:00", "12:00")
        self.assertEqual(self.book(1, "09:00", "11:00", "--wait", by="Bob"), {"ids": [], "waiting": 1})
        self.assertEqual(self.book(1, "10:00", "12:00", "--wait", by="Cid"), {"ids": [], "waiting": 2})
        self.assertEqual(self.book(1, "11:00", "12:00", "--wait", "--people", "2", by="Dee"), {"ids": [], "waiting": 3})
        self.assertEqual([w["wait_id"] for w in self.ok("waitlist")], [1, 2, 3])
        self.assertEqual(self.ok("cancel", "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([(b["id"], b["by"], b["people"]) for b in self.ok("list")], [(2, "Bob", 1), (3, "Dee", 2)])
        start, end = slot(1, "10:00", "12:00")
        self.assertEqual(self.ok("waitlist"), [
            {"wait_id": 2, "room": "Oak", "start": start, "end": end, "by": "Cid", "people": 1}])

    def test_wait_ids_are_not_reused(self):
        self.book(1, "09:00", "10:00")
        self.book(1, "09:00", "10:00", "--wait")
        self.ok("cancel", "1")
        self.assertEqual(self.book(1, "09:00", "10:00", "--wait"), {"ids": [], "waiting": 2})


class SeriesTests(CliCase):
    def test_monthly_uses_last_day_without_drifting(self):
        self.ok("book", "Oak", "2027-01-31T22:00", "2027-02-01T01:00", "--by", "Ann", "--repeat", "monthly", "--count", "4")
        self.assertEqual([(b["start"], b["end"]) for b in self.ok("list")], [
            ("2027-01-31T22:00", "2027-02-01T01:00"), ("2027-02-28T22:00", "2027-03-01T01:00"),
            ("2027-03-31T22:00", "2027-04-01T01:00"), ("2027-04-30T22:00", "2027-05-01T01:00")])

    def test_monthly_over_new_year_and_leap_day(self):
        self.ok("book", "Oak", "2027-12-30T09:00", "2027-12-30T10:00", "--by", "Ann", "--repeat", "monthly", "--count", "3")
        self.assertEqual(self.starts(), ["2027-12-30T09:00", "2028-01-30T09:00", "2028-02-29T09:00"])

    def test_past_the_last_year(self):
        for repeat in ("daily", "monthly"):
            self.fails("bad_time", "book", "Oak", "9999-12-31T09:00", "9999-12-31T10:00", "--by", "A",
                       "--repeat", repeat, "--count", "2")

    def test_cancel_series_keeps_earlier_and_other_bookings(self):
        self.book(1, "09:00", "10:00", "--repeat", "daily", "--count", "4")
        self.book(3, "10:00", "11:00", by="Bob")
        self.book(3, "09:00", "10:00", "--wait", by="Cid")
        self.assertEqual(self.ok("cancel", "2", "--series"), {"cancelled": [2, 3, 4], "promoted": [6]})
        self.assertEqual([b["id"] for b in self.ok("list")], [1, 6, 5])
        self.assertEqual(self.ok("cancel", "6", "--series"), {"cancelled": [6], "promoted": []})


class ExportAndSharingTests(CliCase):
    def test_export_then_import(self):
        self.book(2, "09:00", "10:00", "--people", "3", by='Ann "A", jr\nx')
        self.book(1, "09:00", "10:00", "--repeat", "weekly", "--count", "2", by="Zoë")
        path = os.path.join(self.folder, "out.csv")
        self.assertEqual(self.ok("export", path), {"exported": 3})
        before = self.ok("list")
        self.db = os.path.join(self.folder, "other.json")
        self.ok("room", "add", "Oak", "--capacity", "4")
        self.assertEqual(self.ok("import", path), {"imported": 3, "errors": []})
        self.assertEqual([{**b, "id": 0} for b in self.ok("list")], [{**b, "id": 0} for b in before])

    def test_odd_values_survive_export_and_import(self):
        self.ok("book", "Oak", "0999-03-01T09:00", "0999-03-01T10:00", "--by", os.fsdecode(b"\xff"))
        path = os.path.join(self.folder, "out.csv")
        self.ok("export", path)
        before = self.ok("list")
        self.db = os.path.join(self.folder, "other.json")
        self.ok("room", "add", "Oak", "--capacity", "4")
        self.ok("import", path)
        self.assertEqual(self.ok("list"), before)

    def test_list_by_with_a_nameless_imported_booking(self):
        path = os.path.join(self.folder, "short.csv")
        with open(path, "w") as f:
            f.write("room,start,end,by,people\nOak,2027-03-01T09:00,2027-03-01T10:00\n")
        self.ok("import", path)
        self.assertEqual(self.ok("list", "--by", "ann"), [])

    def test_leftover_temp_file_is_replaced(self):
        with open(self.db + ".roombook.tmp", "w") as f:
            f.write("half")
        self.book(1, "09:00", "10:00")
        self.assertEqual(sorted(os.listdir(self.folder)), ["data.json", "data.json.lock"])

    def test_many_at_once(self):
        def start(*args):
            return subprocess.Popen(self.command("book", "Oak", *args, "--by", "Ann"), cwd=ROOT,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        different = [start(*slot(day, "09:00", "10:00")) for day in range(1, 13)]
        same = [start(*slot(20, "09:00", "10:00")) for _ in range(8)]
        for p in different + same:
            p.communicate()
        self.assertEqual([p.returncode for p in different], [0] * 12)
        self.assertEqual(sorted(p.returncode for p in same), [0] + [1] * 7)
        self.assertEqual(sorted(b["id"] for b in self.ok("list")), list(range(1, 14)))


if __name__ == "__main__":
    unittest.main()
