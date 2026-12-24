"""Black-box tests: run the command line in real processes and look at what it prints and saves."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import resource
except ImportError:  # not on Windows
    resource = None

ROOT = Path(__file__).resolve().parent.parent
KEYS = {"id", "room", "start", "end", "by", "people"}


def old_booking(number, start, end, by="Ann", room="Oak", people=1):
    return {"id": number, "room": room, "start": start, "end": end, "by": by, "people": people}


class CliCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.db = self.dir / "data.json"
        self.write_old([])

    def write_old(self, bookings, rooms=None):
        """Write a data file exactly as the version before these tickets did."""
        self.db.write_text(json.dumps({"rooms": rooms or {"Oak": 4, "Elm": 8}, "bookings": bookings}))

    def start(self, *args, db=None, **options):
        command = [sys.executable, "-m", "roombook", "--db", str(db or self.db), *map(str, args)]
        return subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                encoding="utf-8", **options)

    def finish(self, process):
        out, err = process.communicate(timeout=120)
        return process.returncode, out, err

    def ok(self, *args, db=None):
        code, out, err = self.finish(self.start(*args, db=db))
        self.assertEqual((code, err), (0, ""), args)
        return json.loads(out)

    def fails(self, error, *args):
        before = self.db.read_bytes()
        code, out, err = self.finish(self.start(*args))
        self.assertEqual((code, out), (1, ""), f"{args}: {err}")
        self.assertEqual(json.loads(err), {"error": error})
        self.assertEqual(self.db.read_bytes(), before, "a failed command changed the data file")

    def book(self, start, end, *extra, room="Oak", by="Ann"):
        return self.ok("book", room, start, end, "--by", by, *extra)

    def hours(self, first, last, *extra, day="2027-03-01", **names):
        return self.book(f"{day}T{first:02}:00", f"{day}T{last:02}:00", *extra, **names)

    def spans(self, *filters):
        return [(b["start"], b["end"]) for b in self.ok("list", *filters)]

    def ids(self):
        return [b["id"] for b in self.ok("list")]

    def names(self, *filters):
        return [b["by"] for b in self.ok("list", *filters)]


class SmallTickets(CliCase):
    def test_free_opens_at_half_past_seven(self):
        self.assertEqual(self.ok("free", "Oak", "2027-03-01"), [["07:30", "18:00"]])
        self.assertEqual(self.ok("free", "Oak", "2027-03-01", "--open", "08:00"), [["08:00", "18:00"]])

    def test_back_to_back(self):
        self.hours(9, 10)
        self.hours(10, 11)
        self.hours(8, 9)
        self.assertEqual(len(self.ids()), 3)

    def test_real_overlaps_still_conflict(self):
        self.hours(9, 12)
        for start, end in (("08:00", "09:01"), ("11:59", "13:00"), ("10:00", "11:00"), ("08:00", "13:00")):
            self.fails("conflict", "book", "Oak", f"2027-03-01T{start}", f"2027-03-01T{end}", "--by", "Bob")
        self.hours(9, 12, room="Elm")

    def test_back_to_back_inside_a_repeat(self):
        self.book("2027-03-01T00:00", "2027-03-02T00:00", "--repeat", "daily", "--count", "3")
        self.assertEqual(len(self.ids()), 3)

    def test_ids_are_not_reused(self):
        seen = self.hours(9, 10)["ids"]
        for _ in range(3):
            self.ok("cancel", seen[-1])
            new = self.hours(9, 10)["ids"][0]
            self.assertNotIn(new, seen)
            seen.append(new)

    def test_ids_are_not_reused_with_an_old_file(self):
        self.write_old([old_booking(2, "2027-03-01T09:00", "2027-03-01T10:00"),
                        old_booking(7, "2027-03-02T09:00", "2027-03-02T10:00")])
        self.assertEqual(self.ids(), [2, 7])
        self.ok("cancel", 7)
        self.ok("cancel", 2)
        self.assertGreater(self.hours(9, 10)["ids"][0], 7)

    def test_remove_room(self):
        self.assertEqual(self.ok("room", "remove", "Oak"), {"removed": "Oak"})
        self.assertEqual(self.ok("room", "list"), [{"name": "Elm", "capacity": 8}])
        self.fails("unknown_room", "room", "remove", "Oak")
        self.fails("unknown_room", "book", "Oak", "2027-03-01T09:00", "2027-03-01T10:00", "--by", "Ann")

    def test_remove_room_in_use(self):
        self.write_old([old_booking(1, "2020-03-01T09:00", "2020-03-01T10:00")])
        self.fails("room_in_use", "room", "remove", "Oak")
        self.ok("room", "remove", "Elm")
        self.ok("cancel", 1)
        self.assertEqual(self.ok("room", "remove", "Oak"), {"removed": "Oak"})

    def test_list_by(self):
        self.hours(9, 10, by="Zoë Ann")
        self.hours(9, 10, by="ZOË ANN", room="Elm")
        self.hours(11, 12, by="Ann")
        self.hours(9, 10, by="zoë ann", day="2027-03-05")
        self.assertEqual(self.names("--by", "zoË aNN"), ["ZOË ANN", "Zoë Ann", "zoë ann"])
        self.assertEqual(self.names("--by", "ann"), ["Ann"])
        self.assertEqual(self.names("--by", "Zoë Ann", "--room", "Oak"), ["Zoë Ann", "zoë ann"])
        self.assertEqual(self.names("--by", "Zoë Ann", "--from", "2027-03-02"), ["zoë ann"])
        self.assertEqual(self.names("--by", "zoë ann", "--room", "Oak", "--to", "2027-03-02"), ["Zoë Ann"])
        self.assertEqual(self.ok("list", "--by", "Nobody"), [])
        self.fails("unknown_room", "list", "--by", "Ann", "--room", "Nope")

    def test_list_keys(self):
        self.hours(9, 10)
        self.hours(9, 10, "--repeat", "weekly", "--count", "2", day="2027-04-01")
        self.hours(9, 10, "--repeat", "monthly", "--count", "2", day="2027-06-01")
        for booking in self.ok("list"):
            self.assertEqual(set(booking), KEYS)


class CsvTickets(CliCase):
    header = ["room", "start", "end", "by", "people"]

    def import_text(self, text):
        path = self.dir / "in.csv"
        path.write_bytes(text.encode("utf-8"))
        return self.ok("import", path)

    def test_export_contents(self):
        path = self.dir / "out.csv"
        self.hours(9, 10, "--people", "3", day="2027-03-02")
        self.hours(9, 10, by="Bob")
        self.hours(9, 10, by="Cy", room="Elm")
        self.assertEqual(self.ok("export", path), {"exported": 3})
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows, [self.header,
                                ["Elm", "2027-03-01T09:00", "2027-03-01T10:00", "Cy", "1"],
                                ["Oak", "2027-03-01T09:00", "2027-03-01T10:00", "Bob", "1"],
                                ["Oak", "2027-03-02T09:00", "2027-03-02T10:00", "Ann", "3"]])

    def test_round_trip(self):
        people = ["Lee, Ann", 'Bob "B" Ray', "two\nlines", "win\r\nline", "Zoë 山田 😀", " spaces ",
                  '"', "", "O'Neil;x\ty"]
        rooms = {"Oak": 4, 'Big, "blue"\nröom': 9}
        self.write_old([], rooms)
        for i, by in enumerate(people):
            self.hours(8 + i, 9 + i, "--people", i % 4 + 1, by=by, room=list(rooms)[i % 2])
        path, copy = self.dir / "out.csv", self.dir / "copy.json"
        self.assertEqual(self.ok("export", path), {"exported": len(people)})
        copy.write_text(json.dumps({"rooms": rooms, "bookings": []}))
        self.assertEqual(self.ok("import", path, db=copy), {"imported": len(people), "errors": []})
        original, imported = self.ok("list"), self.ok("list", db=copy)
        for booking in original + imported:
            del booking["id"]
        self.assertEqual(original, imported)
        self.assertEqual([b["by"] for b in imported], people)

    def test_import_line_numbers(self):
        result = self.import_text(
            "room,start,end,by,people\n"
            "\n"
            "Nope,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n"           # line 3
            'Oak,2027-03-01T09:00,2027-03-01T10:00,"Ann\nLee",1\n'     # lines 4 and 5
            'Oak,2027-03-01T09:30,2027-03-01T10:30,"Bob\n\nRay",1\n'   # lines 6 to 8
            "\n\n"
            "Oak,2027-03-02T09:00,2027-03-02T10:00,Cy,5\n"             # line 11
            "Oak,2027-03-03T09:00,2027-03-03T10:00,Di,1\n"
            "Oak,2027-03-04T09:00,2027-03-04T08:00,Ed,1")              # line 13, no line break after it
        self.assertEqual(result, {"imported": 2, "errors": [
            {"line": 3, "error": "unknown_room"}, {"line": 8, "error": "conflict"},
            {"line": 11, "error": "too_many_people"}, {"line": 13, "error": "bad_time"}]})
        self.assertEqual(self.names(), ["Ann\nLee", "Di"])


class WaitingList(CliCase):
    def wait(self, first, last, by="Bob", **names):
        result = self.hours(first, last, "--wait", by=by, **names)
        self.assertEqual(result["ids"], [])
        return result["waiting"]

    def waiting(self):
        return [w["wait_id"] for w in self.ok("waitlist")]

    def test_wait_without_conflict_books(self):
        self.assertEqual(self.ok("waitlist"), [])
        self.assertEqual(self.hours(9, 10, "--wait"), {"ids": [1]})
        self.assertEqual(self.hours(10, 11, "--wait"), {"ids": [2]})
        self.assertEqual(self.ok("waitlist"), [])

    def test_wait_on_conflict(self):
        self.hours(9, 12)
        result = self.hours(10, 11, "--wait", "--people", "3", by="Bob")
        self.assertEqual(result, {"ids": [], "waiting": 1})
        self.assertEqual(self.wait(9, 10, by="Cy"), 2)
        self.assertEqual(self.ok("waitlist"), [
            {"wait_id": 1, "room": "Oak", "start": "2027-03-01T10:00", "end": "2027-03-01T11:00",
             "by": "Bob", "people": 3},
            {"wait_id": 2, "room": "Oak", "start": "2027-03-01T09:00", "end": "2027-03-01T10:00",
             "by": "Cy", "people": 1}])
        self.assertEqual(self.names(), ["Ann"])
        self.fails("room_in_use", "room", "remove", "Oak")

    def test_broken_rules_do_not_wait(self):
        self.hours(9, 12)
        slot = ("2027-03-01T09:00", "2027-03-01T10:00", "--by", "Bob", "--wait")
        for repeat in ("daily", "weekly", "monthly"):
            self.fails("bad_value", "book", "Oak", *slot, "--repeat", repeat)
        self.fails("bad_value", "book", "Elm", *slot, "--repeat", "daily")
        self.fails("too_many_people", "book", "Oak", *slot, "--people", "5")
        self.fails("bad_value", "book", "Oak", *slot, "--people", "0")
        self.fails("unknown_room", "book", "Nope", *slot)
        self.fails("bad_time", "book", "Oak", "2027-03-01T10:00", "2027-03-01T09:00", "--by", "Bob", "--wait")
        self.fails("conflict", "book", "Oak", *slot[:-1])
        self.assertEqual(self.ok("waitlist"), [])

    def test_cancel_output_without_waiting(self):
        self.hours(9, 10)
        self.assertEqual(self.ok("cancel", 1), {"cancelled": 1, "promoted": []})
        self.fails("unknown_booking", "cancel", 1)

    def test_oldest_first_and_everything_that_fits(self):
        self.hours(9, 12)
        self.hours(12, 13)
        self.wait(11, 13, by="Too long")   # still blocked by the second booking
        self.wait(10, 11, by="First")
        self.wait(9, 11, by="Clash")       # loses to First
        self.wait(9, 10, by="Last")
        result = self.ok("cancel", 1)
        self.assertEqual(result["cancelled"], 1)
        self.assertEqual(len(set(result["promoted"]) - {1, 2}), 2)
        booked = {b["id"]: b["by"] for b in self.ok("list")}
        self.assertEqual([booked[i] for i in result["promoted"]], ["First", "Last"])
        self.assertEqual([w["by"] for w in self.ok("waitlist")], ["Too long", "Clash"])
        self.assertEqual(self.waiting(), [1, 3])

    def test_wait_ids_are_not_reused(self):
        booking = self.hours(9, 10)["ids"][0]
        seen = {booking}
        for expected in (1, 2, 3):
            self.assertEqual(self.wait(9, 10), expected)
            promoted = self.ok("cancel", booking)["promoted"]
            self.assertEqual(len(promoted), 1)
            self.assertEqual(self.waiting(), [])
            booking = promoted[0]
            self.assertNotIn(booking, seen)
            seen.add(booking)

    def test_cancel_in_an_old_file_promotes(self):
        self.write_old([old_booking(6, "2027-03-01T09:00", "2027-03-01T10:00")])
        self.assertEqual(self.wait(9, 10), 1)
        result = self.ok("cancel", 6)
        self.assertGreater(result["promoted"][0], 6)
        self.assertEqual(self.names(), ["Bob"])


class MonthlyAndSeries(CliCase):
    def monthly(self, start, end, count):
        self.book(start, end, "--repeat", "monthly", "--count", count)
        return self.spans()

    def days(self, day, count):
        return [start[:10] for start, _ in self.monthly(f"{day}T09:00", f"{day}T10:00", count)]

    def test_month_ends(self):
        self.assertEqual(self.days("2027-01-31", 5),
                         ["2027-01-31", "2027-02-28", "2027-03-31", "2027-04-30", "2027-05-31"])

    def test_leap_year_and_year_rollover(self):
        self.assertEqual(self.days("2027-11-30", 5),
                         ["2027-11-30", "2027-12-30", "2028-01-30", "2028-02-29", "2028-03-30"])

    def test_crossing_midnight_keeps_the_duration(self):
        self.assertEqual(self.monthly("2027-01-31T22:00", "2027-02-01T02:30", 3), [
            ("2027-01-31T22:00", "2027-02-01T02:30"), ("2027-02-28T22:00", "2027-03-01T02:30"),
            ("2027-03-31T22:00", "2027-04-01T02:30")])

    def test_monthly_conflict_books_nothing(self):
        self.hours(9, 10, day="2027-02-28")
        self.fails("conflict", "book", "Oak", "2027-01-31T09:00", "2027-01-31T10:00", "--by", "Bob",
                   "--repeat", "monthly", "--count", "3")

    def test_series_from_the_middle(self):
        for repeat, day in (("daily", "2027-03-01"), ("weekly", "2027-05-01"), ("monthly", "2027-08-31")):
            with self.subTest(repeat):
                other = self.hours(12, 13, "--repeat", repeat, "--count", "4", day=day)["ids"]
                ids = self.hours(9, 10, "--repeat", repeat, "--count", "4", day=day)["ids"]
                self.assertEqual(self.ok("cancel", ids[1], "--series"), {"cancelled": ids[1:], "promoted": []})
                left = self.ids()
                self.assertEqual([i for i in ids + other if i in left], ids[:1] + other)
                self.assertNotIn(self.hours(20, 21, day=day)["ids"][0], ids + other)

    def test_series_with_one_already_cancelled(self):
        ids = self.hours(9, 10, "--repeat", "daily", "--count", "4")["ids"]
        self.assertEqual(self.ok("cancel", ids[2]), {"cancelled": ids[2], "promoted": []})
        self.fails("unknown_booking", "cancel", ids[2], "--series")
        self.assertEqual(self.ok("cancel", ids[0], "--series")["cancelled"], [ids[0], ids[1], ids[3]])

    def test_series_on_a_single_booking(self):
        self.hours(9, 10)
        self.hours(9, 10, day="2027-03-02")
        self.assertEqual(self.ok("cancel", 1, "--series"), {"cancelled": [1], "promoted": []})
        self.assertEqual(self.ids(), [2])
        self.fails("unknown_booking", "cancel", 99, "--series")

    def test_series_promotes_after_all_are_cancelled(self):
        ids = self.hours(9, 10, "--repeat", "daily", "--count", "3")["ids"]
        self.book("2027-03-02T09:00", "2027-03-03T10:00", "--wait", by="Needs both")
        self.hours(9, 10, "--wait", day="2027-03-02", by="Later")
        self.hours(9, 10, "--wait", by="First day")
        result = self.ok("cancel", ids[1], "--series")
        self.assertEqual(result["cancelled"], ids[1:])
        self.assertEqual(self.names(), ["Ann", "Needs both"])
        self.assertEqual(result["promoted"], self.ids()[1:])
        self.assertEqual([w["by"] for w in self.ok("waitlist")], ["Later", "First day"])


class SameTime(CliCase):
    def together(self, commands):
        return [self.finish(p) for p in [self.start(*c) for c in commands]]

    def slot(self, first, by, *extra):
        return ("book", "Oak", f"2027-03-01T{first:02}:00", f"2027-03-01T{first + 1:02}:00", "--by", by, *extra)

    def test_different_slots_are_all_kept(self):
        results = self.together([self.slot(hour, f"P{hour}") for hour in range(20)])
        self.assertEqual([(code, err) for code, _, err in results], [(0, "")] * 20)
        printed = {json.loads(out)["ids"][0]: f"P{hour}" for hour, (_, out, _) in enumerate(results)}
        self.assertEqual(len(printed), 20, "an id was given out twice")
        self.assertEqual({b["id"]: b["by"] for b in self.ok("list")}, printed)

    def test_same_slot_is_booked_once(self):
        results = self.together([self.slot(9, f"P{n}") for n in range(16)])
        self.assertEqual(sorted(code for code, _, _ in results), [0] + [1] * 15)
        for code, out, err in results:
            if code:
                self.assertEqual((out, json.loads(err)), ("", {"error": "conflict"}))
        self.assertEqual(self.names(), [f"P{[code for code, _, _ in results].index(0)}"])

    def test_same_slot_with_waiting(self):
        results = self.together([self.slot(9, f"P{n}", "--wait") for n in range(12)])
        self.assertEqual([(code, err) for code, _, err in results], [(0, "")] * 12)
        waits = sorted(json.loads(out).get("waiting", 0) for _, out, _ in results)
        self.assertEqual(waits, list(range(12)))
        self.assertEqual([w["wait_id"] for w in self.ok("waitlist")], list(range(1, 12)))

    def test_readers_and_writers(self):
        commands = [c for hour in range(10) for c in (self.slot(hour, "Ann"), ("list",), ("free", "Oak", "2027-03-01"))]
        for code, out, err in self.together(commands):
            self.assertEqual((code, err), (0, ""))
            json.loads(out)
        self.assertEqual(len(self.ids()), 10)

    @unittest.skipUnless(resource, "needs resource limits")
    def test_failure_while_saving_keeps_the_old_file(self):
        self.write_old([old_booking(n, f"{n + 1000}-01-01T09:00", f"{n + 1000}-01-01T10:00") for n in range(1, 1500)])
        before = self.db.read_bytes()
        limit = len(before) // 2  # writing stops with an error half way
        process = self.start(*self.slot(9, "Bob"), env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                             preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit)))
        self.assertNotEqual(self.finish(process)[0], 0)
        self.assertEqual(self.db.read_bytes(), before)

    @unittest.skipUnless(os.name == "posix", "needs POSIX files")
    def test_saving_keeps_permissions_and_links(self):
        self.db.chmod(0o664)
        link = self.dir / "link.json"
        link.symlink_to(self.db)
        self.ok(*self.slot(9, "Ann"), db=link)
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.names(), ["Ann"])
        self.assertEqual(self.db.stat().st_mode & 0o777, 0o664)


if __name__ == "__main__":
    unittest.main()
