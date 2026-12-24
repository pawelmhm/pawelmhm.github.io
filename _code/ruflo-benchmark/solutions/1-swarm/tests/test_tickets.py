"""Black-box tests derived from TICKETS.md, driving `python3 -m roombook`."""
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = {"id", "room", "start", "end", "by", "people"}


def at(day, start, end):
    """Start and end stamps on a day of March 2027."""
    return f"2027-03-{day:02d}T{start}", f"2027-03-{day:02d}T{end}"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.db = self.path("data.json")

    def path(self, name):
        return os.path.join(self.dir, name)

    def spawn(self, *args, db=None):
        return subprocess.Popen([sys.executable, "-m", "roombook", "--db", db or self.db, *args], cwd=ROOT,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")

    def cli(self, *args, db=None):
        p = self.spawn(*args, db=db)
        out, err = p.communicate(timeout=120)
        return p.returncode, out, err

    def ok(self, *args, db=None):
        code, out, err = self.cli(*args, db=db)
        self.assertEqual(code, 0, f"{args}: {err}")
        return json.loads(out)

    def read(self, path):
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return f.read()

    def fails(self, error, *args):
        before = self.read(self.db)
        code, out, err = self.cli(*args)
        self.assertEqual((code, out), (1, ""), f"{args}: {out}{err}")
        self.assertEqual(json.loads(err), {"error": error})
        self.assertEqual(self.read(self.db), before, "data file changed")

    def room(self, name="Oak", db=None):
        self.ok("room", "add", name, "--capacity", "4", db=db)

    def book(self, day, start, end, *extra, room="Oak", by="Ann"):
        return self.ok("book", room, *at(day, start, end), "--by", by, *extra)

    def wait(self, day, start, end, by="Bob"):
        return self.book(day, start, end, "--wait", by=by)

    def starts(self):
        return [b["start"] for b in self.ok("list")]

    def write(self, name, text):
        with open(self.path(name), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return self.path(name)


class TextTickets(Base):
    """Tickets 1 and 2."""

    def test_no_typo_or_old_name(self):
        files = [os.path.join(ROOT, "README.md")]
        for folder, _, names in os.walk(os.path.join(ROOT, "roombook")):
            files += [os.path.join(folder, n) for n in names if n.endswith(".py")]
        for path in files:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            self.assertNotIn("availble", text.lower(), path)
            self.assertNotIn("calc_mins", text, path)

    def test_help_and_new_name(self):
        for args in (["--help"], ["free", "--help"]):
            self.assertNotIn("availble", self.cli(*args)[1])
        code = "from roombook import times; times.minutes_between; assert not hasattr(times, 'calc_mins')"
        subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True, capture_output=True)


class OpeningAndBackToBack(Base):
    """Tickets 3 and 4."""

    def test_default_open(self):
        self.room()
        self.assertEqual(self.ok("free", "Oak", "2027-03-01"), [["07:30", "18:00"]])
        self.assertEqual(self.ok("free", "Oak", "2027-03-01", "--open", "08:00"), [["08:00", "18:00"]])

    def test_back_to_back(self):
        self.room()
        self.book(1, "09:00", "10:00")
        self.book(1, "10:00", "11:00")
        self.book(1, "08:00", "09:00")
        self.fails("conflict", "book", "Oak", *at(1, "09:59", "10:30"), "--by", "Bob")

    def test_back_to_back_within_import(self):
        self.room()
        csv = self.write("in.csv", "room,start,end,by,people\n" + "".join(
            f"Oak,{a},{b},Ann,1\n" for a, b in (at(1, "09:00", "10:00"), at(1, "10:00", "11:00"))))
        self.assertEqual(self.ok("import", csv), {"imported": 2, "errors": []})


class Ids(Base):
    """Ticket 5."""

    def test_not_reused(self):
        self.room()
        self.assertEqual(self.book(1, "09:00", "10:00"), {"ids": [1]})
        self.assertEqual(self.book(2, "09:00", "10:00"), {"ids": [2]})
        self.ok("cancel", "2")
        self.assertEqual(self.book(3, "09:00", "10:00"), {"ids": [3]})
        self.ok("cancel", "1")
        self.ok("cancel", "3")
        self.assertEqual(self.book(4, "09:00", "10:00"), {"ids": [4]})

    def test_old_data_file(self):
        old = [{"id": i, "room": "Oak", "start": at(i, "09:00", "10:00")[0], "end": at(i, "09:00", "10:00")[1],
                "by": "Ann", "people": 1} for i in (1, 5)]
        self.write("data.json", json.dumps({"rooms": {"Oak": 4}, "bookings": old}))
        self.assertEqual([b["id"] for b in self.ok("list")], [1, 5])
        self.ok("cancel", "5")
        self.assertEqual(self.book(6, "09:00", "10:00"), {"ids": [6]})
        self.ok("cancel", "6")
        self.assertEqual(self.book(6, "09:00", "10:00"), {"ids": [7]})


class RemoveRoom(Base):
    """Ticket 6."""

    def test_remove(self):
        self.room()
        self.room("Elm")
        self.assertEqual(self.ok("room", "remove", "Elm"), {"removed": "Elm"})
        self.assertEqual([r["name"] for r in self.ok("room", "list")], ["Oak"])
        self.fails("unknown_room", "room", "remove", "Elm")

    def test_in_use(self):
        self.room()
        self.book(1, "09:00", "10:00")
        self.fails("room_in_use", "room", "remove", "Oak")
        self.wait(1, "09:00", "10:00")
        self.fails("room_in_use", "room", "remove", "Oak")
        self.ok("cancel", "1")  # promotes the waiting request
        self.fails("room_in_use", "room", "remove", "Oak")
        self.ok("cancel", "2")
        self.assertEqual(self.ok("room", "remove", "Oak"), {"removed": "Oak"})


class ListBy(Base):
    """Ticket 7."""

    def test_filter(self):
        self.room()
        self.room("Elm")
        self.book(1, "09:00", "10:00", by="Ann")
        self.book(2, "09:00", "10:00", by="ANN", room="Elm")
        self.book(3, "09:00", "10:00", by="Annie")

        def ids(*args):
            return [b["id"] for b in self.ok("list", *args)]

        self.assertEqual(ids("--by", "ann"), [1, 2])
        self.assertEqual(ids("--by", "aNN", "--room", "Elm"), [2])
        self.assertEqual(ids("--by", "ann", "--from", "2027-03-02"), [2])
        self.assertEqual(ids("--by", "ann", "--to", "2027-03-01"), [1])
        self.assertEqual(ids("--by", "nobody"), [])

    def test_list_keys(self):
        self.room()
        self.book(1, "09:00", "10:00", "--repeat", "monthly", "--count", "2")
        self.wait(1, "09:00", "10:00")
        self.ok("cancel", "1")
        for args in ([], ["--by", "ann"]):
            for booking in self.ok("list", *args):
                self.assertEqual(set(booking), KEYS)


class Export(Base):
    """Ticket 8."""

    def test_round_trip(self):
        names = ["Smith, Ann", 'Bob "B" Jones', "two\nlines", "Łukasz Żółć 会議", " padded "]
        for db in (self.db, self.path("copy.json")):
            self.room(db=db)
            self.room("Elm, big", db=db)
        for day, name in enumerate(names, 1):
            self.book(day, "09:00", "10:00", "--people", "3", by=name)
        self.book(1, "09:00", "10:00", room="Elm, big")
        out = self.path("out.csv")
        self.assertEqual(self.ok("export", out), {"exported": 6})
        with open(out, encoding="utf-8", newline="") as f:
            self.assertEqual(f.readline().rstrip("\r\n"), "room,start,end,by,people")
        copy = self.path("copy.json")
        self.assertEqual(self.ok("import", out, db=copy), {"imported": 6, "errors": []})

        def bare(db):
            return [{k: v for k, v in b.items() if k != "id"} for b in self.ok("list", db=db)]

        self.assertEqual(bare(copy), bare(self.db))

    def test_empty(self):
        self.room()
        self.assertEqual(self.ok("export", self.path("out.csv")), {"exported": 0})
        self.assertEqual(self.read(self.path("out.csv")).strip(), b"room,start,end,by,people")


class ImportLines(Base):
    """Ticket 9."""

    def check(self, body, *lines):
        self.room()
        result = self.ok("import", self.write("in.csv", "room,start,end,by,people\n" + body))
        self.assertEqual(result["errors"], [{"line": n, "error": "unknown_room"} for n in lines])

    def test_blank_lines(self):
        bad = "No,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n"
        self.check("\n" + bad + "\n\n" + bad, 3, 6)

    def test_multiline_fields(self):
        good = 'Oak,2027-03-01T09:00,2027-03-01T10:00,"a\nb\nc",1\n'  # lines 2-4
        bad = 'No,2027-03-01T09:00,2027-03-01T10:00,"a\nb",1\n'  # lines 5-6
        self.check(good + bad + "\n" + bad.replace("a\nb", "z"), 6, 8)


class Waiting(Base):
    """Ticket 10."""

    def test_wait_and_list(self):
        self.room()
        self.assertEqual(self.wait(1, "09:00", "12:00", by="Ann"), {"ids": [1]})
        self.assertEqual(self.ok("waitlist"), [])
        self.assertEqual(self.wait(1, "11:00", "13:00"), {"ids": [], "waiting": 1})
        self.assertEqual(self.wait(1, "10:00", "11:00", by="Cy"), {"ids": [], "waiting": 2})
        a, b = at(1, "11:00", "13:00")
        waiting = self.ok("waitlist")
        self.assertEqual(waiting[0], {"wait_id": 1, "room": "Oak", "start": a, "end": b, "by": "Bob", "people": 1})
        self.assertEqual([w["wait_id"] for w in waiting], [1, 2])
        self.assertEqual(len(self.ok("list")), 1)

    def test_wait_with_repeat(self):
        self.room()
        args = ["book", "Oak", *at(1, "09:00", "10:00"), "--by", "Ann", "--wait", "--repeat"]
        for repeat in ("daily", "weekly", "monthly"):
            self.fails("bad_value", *args, repeat)

    def test_promotion_oldest_first_and_ids(self):
        self.room()
        self.book(1, "09:00", "12:00")
        self.wait(1, "11:00", "13:00")  # oldest; blocks the next one
        self.wait(1, "10:00", "12:00")
        self.wait(1, "09:00", "10:00")  # fits alongside the oldest
        result = self.ok("cancel", "1")
        self.assertEqual(result, {"cancelled": 1, "promoted": [2, 3]})
        booked = {b["id"]: b["start"][-5:] for b in self.ok("list")}
        self.assertEqual(booked, {2: "11:00", 3: "09:00"})
        self.assertEqual([w["wait_id"] for w in self.ok("waitlist")], [2])
        self.assertEqual(self.ok("cancel", "2"), {"cancelled": 2, "promoted": [4]})
        self.assertEqual(self.ok("waitlist"), [])
        self.assertEqual(self.wait(1, "09:00", "10:00"), {"ids": [], "waiting": 4})

    def test_cancel_without_waiting(self):
        self.room()
        self.book(1, "09:00", "10:00")
        self.assertEqual(self.ok("cancel", "1"), {"cancelled": 1, "promoted": []})
        self.fails("unknown_booking", "cancel", "1")


class Monthly(Base):
    """Ticket 11."""

    def monthly(self, start, end, count):
        self.room()
        args = ["book", "Oak", start, end, "--by", "Ann", "--repeat", "monthly", "--count", str(count)]
        self.assertEqual(len(self.ok(*args)["ids"]), count)
        return [(b["start"], b["end"]) for b in self.ok("list")]

    def test_month_ends(self):
        for year, feb in ((2027, 28), (2028, 29)):
            with self.subTest(year=year):
                self.db = self.path(f"{year}.json")
                days = [f"{year}-01-31", f"{year}-02-{feb}", f"{year}-03-31", f"{year}-04-30"]
                self.assertEqual(self.monthly(f"{year}-01-31T09:00", f"{year}-01-31T10:00", 4),
                                 [(f"{d}T09:00", f"{d}T10:00") for d in days])

    def test_over_midnight_and_year(self):
        self.assertEqual(self.monthly("2027-12-31T23:00", "2028-01-01T01:00", 4), [
            ("2027-12-31T23:00", "2028-01-01T01:00"), ("2028-01-31T23:00", "2028-02-01T01:00"),
            ("2028-02-29T23:00", "2028-03-01T01:00"), ("2028-03-31T23:00", "2028-04-01T01:00")])

    def test_conflict_books_nothing(self):
        self.room()
        self.book(1, "09:00", "10:00")
        self.fails("conflict", "book", "Oak", "2027-01-01T09:00", "2027-01-01T10:00", "--by", "Bob",
                   "--repeat", "monthly", "--count", "3")

    def test_cancel_series_from_middle(self):
        self.room()
        self.book(1, "09:00", "10:00", "--repeat", "daily", "--count", "4")
        self.book(10, "09:00", "10:00", "--repeat", "daily", "--count", "2")
        self.wait(3, "09:00", "10:00")
        result = self.ok("cancel", "2", "--series")
        self.assertEqual(sorted(result["cancelled"]), [2, 3, 4])
        self.assertEqual(result["promoted"], [7])
        self.assertEqual(sorted(b["id"] for b in self.ok("list")), [1, 5, 6, 7])
        self.fails("unknown_booking", "cancel", "2", "--series")

    def test_plain_cancel_in_series(self):
        self.room()
        self.book(1, "09:00", "10:00", "--repeat", "weekly", "--count", "3")
        self.assertEqual(self.ok("cancel", "2"), {"cancelled": 2, "promoted": []})
        self.assertEqual(sorted(b["id"] for b in self.ok("list")), [1, 3])


class Concurrency(Base):
    """Ticket 12."""

    def together(self, slots):
        procs = [self.spawn("book", "Oak", *slot, "--by", "Ann") for slot in slots]
        return [(*p.communicate(timeout=300), p.returncode) for p in procs]

    def test_none_lost(self):
        self.room()
        results = self.together([at(day, "09:00", "10:00") for day in range(1, 29)])
        self.assertEqual([r[2] for r in results], [0] * 28, [r[1] for r in results])
        ids = [json.loads(r[0])["ids"][0] for r in results]
        self.assertEqual(sorted(ids), list(range(1, 29)))
        self.assertEqual(len(self.ok("list")), 28)

    def test_same_slot_once(self):
        self.room()
        for day in (1, 2, 3):
            results = self.together([at(day, "09:00", "10:00")] * 16)
            self.assertEqual(sorted(r[2] for r in results), [0] + [1] * 15)
            for out, err, code in results:
                if code:
                    self.assertEqual((out, json.loads(err)), ("", {"error": "conflict"}))
        self.assertEqual(len(self.ok("list")), 3)

    def test_killed_while_saving(self):
        rows = [{"id": i, "room": "Oak", "start": f"{1000 + i}-01-01T09:00", "end": f"{1000 + i}-01-01T10:00",
                 "by": "x" * 200, "people": 1} for i in range(1, 8001)]
        original = json.dumps({"rooms": {"Oak": 4}, "bookings": rows})

        def stamp():
            s = os.stat(self.db)
            return s.st_ino, s.st_size, s.st_mtime_ns

        for attempt in range(12):
            db_dir = tempfile.mkdtemp(dir=self.dir)  # fresh, so a killed run leaves no lock behind
            self.db = os.path.join(db_dir, "data.json")
            with open(self.db, "w") as f:
                f.write(original)
            before = stamp()
            p = self.spawn("book", "Oak", *at(1, "09:00", "10:00"), "--by", "Ann")
            deadline = time.time() + 60
            while p.poll() is None and stamp() == before and time.time() < deadline:
                pass
            time.sleep(random.random() * 0.005 if attempt % 2 else 0)
            p.kill()
            p.communicate()
            found = json.loads(self.read(self.db))
            self.assertGreaterEqual(len(found["bookings"]), 8000)


if __name__ == "__main__":
    unittest.main()
