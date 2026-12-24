"""Hidden tests for start/TICKETS.md:  python3 hidden_test.py <project dir>
Prints one line per ticket (R = nothing else broke) and "SCORE tickets_passed/12 tests_passed/total"."""
import json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
P = os.path.abspath(sys.argv.pop(1)); D = "2027-03-01T"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.db = self.path("data.json"); self.ok("room", "add", "Oak", "--capacity", "4"); self.ok("room", "add", "Elm", "--capacity", "10")
    def path(self, n): return os.path.join(self.tmp.name, n)
    def cmd(self, *a, db=None): return [sys.executable, "-m", "roombook", "--db", db or self.db, *a]
    def run_(self, *a, db=None): return subprocess.run(self.cmd(*a, db=db), cwd=P, capture_output=True, text=True, timeout=30)
    def ok(self, *a, db=None):
        r = self.run_(*a, db=db); self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout)
    def err(self, code, *a):
        r = self.run_(*a); self.assertEqual((r.returncode, r.stdout.strip()), (1, "")); self.assertEqual(json.loads(r.stderr), {"error": code})
    def book(self, s, e, *a, room="Oak", by="Ann"):
        full = lambda x: x if "T" in x else D + x
        return self.ok("book", room, full(s), full(e), "--by", by, *a)
    def ids(self, *a): return [b["id"] for b in self.ok("list", *a)]
    def code(self): return "\n".join(p.read_text() for p in Path(P).rglob("*") if p.suffix in (".py", ".md") and p.name not in ("TICKETS.md", "CLAUDE.md", "AGENTS.md") and not any(x.startswith(".") or x == "tests" for x in p.relative_to(P).parts))   # not tests/: a test may name the old word to check it is gone


class R(Base):
    def test_basics(self):
        self.assertEqual(self.book("09:00", "10:00", "--people", "3"), {"ids": [1]})
        self.assertEqual(self.ok("list"), [{"id": 1, "room": "Oak", "start": D + "09:00", "end": D + "10:00", "by": "Ann", "people": 3}])
        self.err("conflict", "book", "Oak", D + "09:30", D + "11:00", "--by", "B"); self.err("room_exists", "room", "add", "Oak", "--capacity", "2")
        self.err("too_many_people", "book", "Oak", D + "12:00", D + "13:00", "--by", "B", "--people", "9"); self.err("unknown_booking", "cancel", "7")
    def test_repeat_all_or_nothing(self):
        self.assertEqual(self.book("09:00", "10:00", "--repeat", "weekly", "--count", "3")["ids"], [1, 2, 3])
        self.err("conflict", "book", "Oak", "2027-03-06T09:00", "2027-03-06T10:00", "--by", "B", "--repeat", "daily", "--count", "5"); self.assertEqual(self.ids(), [1, 2, 3])
    def test_report(self):
        self.book("09:00", "12:00"); self.assertEqual(self.ok("report", "--from", "2027-03-01", "--to", "2027-03-01")[1], {"room": "Oak", "bookings": 1, "minutes": 180, "utilization": 30.0})
class T01(Base):
    def test_typo(self): self.assertNotIn("availble", self.code().lower()); self.assertIn("available", (Path(P) / "README.md").read_text())
class T02(Base):
    def test_rename(self): c = self.code(); self.assertNotIn("calc_mins", c); self.assertRegex(c, r"def minutes_between\(")
class T03(Base):
    def test_open(self): self.assertEqual(self.ok("free", "Oak", "2027-03-01"), [["07:30", "18:00"]]); self.assertEqual(self.ok("free", "Oak", "2027-03-01", "--open", "08:00"), [["08:00", "18:00"]])
class T04(Base):
    def test_touching(self): self.book("09:00", "10:00"); self.book("10:00", "11:00"); self.book("08:00", "09:00"); self.assertEqual(self.ids(), [3, 1, 2])
class T05(Base):
    def test_ids(self): self.book("09:00", "10:00"); self.book("11:00", "12:00"); self.ok("cancel", "2"); self.assertEqual(self.book("13:00", "14:00")["ids"], [3])
    def test_ids_all_cancelled(self): self.book("09:00", "10:00"); self.ok("cancel", "1"); self.assertEqual(self.book("13:00", "14:00")["ids"], [2])
    def test_old_file(self):
        with open(self.path("old.json"), "w") as f: json.dump({"rooms": {"Oak": 4}, "bookings": [{"id": 5, "room": "Oak", "start": D + "09:00", "end": D + "10:00", "by": "Ann", "people": 1}]}, f)
        o = self.path("old.json"); self.ok("cancel", "5", db=o); self.assertEqual(self.ok("book", "Oak", D + "09:00", D + "10:00", "--by", "B", db=o)["ids"], [6])
class T06(Base):
    def test_remove(self): self.assertEqual(self.ok("room", "remove", "Elm"), {"removed": "Elm"}); self.assertEqual([r["name"] for r in self.ok("room", "list")], ["Oak"]); self.err("unknown_room", "room", "remove", "Elm")
    def test_in_use(self): self.book("09:00", "10:00"); self.err("room_in_use", "room", "remove", "Oak"); self.ok("cancel", "1"); self.ok("room", "remove", "Oak")
class T07(Base):
    def test_by(self):
        self.book("09:00", "10:00", by="Ann Lee"); self.book("11:00", "12:00", by="ann lee"); self.book("13:00", "14:00", by="Ann"); self.book("09:00", "10:00", by="ANN LEE", room="Elm")
        self.assertEqual(sorted(self.ids("--by", "aNN lEE")), [1, 2, 4]); self.assertEqual(self.ids("--by", "ann lee", "--room", "Oak"), [1, 2]); self.assertEqual(self.ids("--by", "Zed"), [])
class T08(Base):
    def test_round_trip(self):
        self.book("11:00", "12:00", by='Lee, "Ann"'); self.book("08:00", "09:00", "--people", "3", by="Zoë"); f = self.path("o.csv"); self.assertEqual(self.ok("export", f), {"exported": 2})
        with open(f, encoding="utf-8") as h: t = h.read().splitlines()
        self.assertEqual(t[0], "room,start,end,by,people"); self.assertTrue(t[1].startswith("Oak," + D + "08:00")); n = self.path("new.json")
        self.ok("room", "add", "Oak", "--capacity", "4", db=n); self.assertEqual(self.ok("import", f, db=n), {"imported": 2, "errors": []})
        strip = lambda x: [{k: v for k, v in b.items() if k != "id"} for b in x]; self.assertEqual(strip(self.ok("list", db=n)), strip(self.ok("list")))
class T09(Base):
    def imp(self, t):
        with open(self.path("i.csv"), "w", newline="") as f: f.write(t)
        return self.ok("import", self.path("i.csv"))
    def test_blank(self): self.assertEqual(self.imp(f"room,start,end,by,people\n\nOak,{D}09:00,{D}10:00,A,1\n\nNope,{D}09:00,{D}10:00,B,1\n"), {"imported": 1, "errors": [{"line": 5, "error": "unknown_room"}]})
    def test_quoted(self): self.assertEqual(self.imp(f'room,start,end,by,people\nOak,{D}09:00,{D}10:00,"A\nB",1\nNope,{D}09:00,{D}10:00,"C\nD",1\n')["errors"], [{"line": 5, "error": "unknown_room"}])
class T10(Base):
    def test_wait_and_promote(self):
        self.book("09:00", "12:00"); self.assertEqual(self.book("09:00", "10:00", "--wait", by="B"), {"ids": [], "waiting": 1}); self.assertEqual(self.book("09:30", "10:30", "--wait", by="C"), {"ids": [], "waiting": 2}); self.assertEqual(self.book("10:00", "11:00", "--wait", "--people", "2", by="D"), {"ids": [], "waiting": 3})
        self.assertEqual(self.ok("waitlist")[2], {"wait_id": 3, "room": "Oak", "start": D + "10:00", "end": D + "11:00", "by": "D", "people": 2}); self.assertEqual(self.ok("cancel", "1"), {"cancelled": 1, "promoted": [2, 3]})
        self.assertEqual([b["by"] for b in self.ok("list")], ["B", "D"]); self.assertEqual([w["wait_id"] for w in self.ok("waitlist")], [2])
    def test_wait_ids(self): self.book("09:00", "10:00"); self.book("09:00", "10:00", "--wait"); self.ok("cancel", "1"); self.assertEqual(self.book("09:00", "10:00", "--wait")["waiting"], 2)
    def test_free_slot_and_rules(self):
        self.assertEqual(self.book("09:00", "10:00", "--wait"), {"ids": [1]}); self.err("bad_value", "book", "Oak", D + "12:00", D + "13:00", "--by", "B", "--wait", "--repeat", "daily", "--count", "2")
        self.err("too_many_people", "book", "Oak", D + "09:00", D + "10:00", "--by", "B", "--wait", "--people", "9"); self.assertEqual(self.ok("waitlist"), []); self.assertEqual(self.ok("cancel", "1"), {"cancelled": 1, "promoted": []})
class T11(Base):
    def test_monthly(self):
        self.assertEqual(self.book("2027-01-31T23:00", "2027-02-01T01:00", "--repeat", "monthly", "--count", "4")["ids"], [1, 2, 3, 4]); L = self.ok("list")
        self.assertEqual([b["start"][:10] for b in L], ["2027-01-31", "2027-02-28", "2027-03-31", "2027-04-30"]); self.assertEqual(L[1]["end"], "2027-03-01T01:00")
    def test_leap(self): self.book("2027-11-30T09:00", "2027-11-30T10:00", "--repeat", "monthly", "--count", "4"); self.assertEqual(self.ok("list")[3]["start"], "2028-02-29T09:00")
    def test_series(self):
        self.book("09:00", "10:00", "--repeat", "daily", "--count", "4"); self.book("12:00", "13:00"); self.book("2027-03-03T09:00", "2027-03-03T10:00", "--wait", by="W")
        self.assertEqual(self.ok("cancel", "2", "--series"), {"cancelled": [2, 3, 4], "promoted": [6]}); self.assertEqual(self.ids(), [1, 5, 6]); self.assertEqual(self.ok("cancel", "5", "--series"), {"cancelled": [5], "promoted": []})
class T12(Base):
    def many(self, cmds):
        ps = [subprocess.Popen(c, cwd=P, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for c in cmds]; [p.communicate(timeout=60) for p in ps]; return [p.returncode for p in ps]
    def test_none_lost(self):
        for k in range(3):
            rc = self.many([self.cmd("book", "Oak", f"2027-0{k + 4}-{i + 1:02}T09:00", f"2027-0{k + 4}-{i + 1:02}T10:00", "--by", "P") for i in range(10)]); self.assertEqual(rc, [0] * 10)
        L = self.ids(); self.assertEqual((len(L), len(set(L))), (30, 30))
    def test_one_winner(self):
        for h in range(9, 12): self.assertEqual(sorted(self.many([self.cmd("book", "Oak", f"{D}{h:02}:00", f"{D}{h:02}:30", "--by", str(i)) for i in range(8)])), [0] + [1] * 7)
    def test_atomic(self): self.assertRegex(self.code(), r"os\.(replace|rename)\(|\.replace\((?!['\"])|sqlite3")


if __name__ == "__main__":
    good = total = passed = 0
    for c in (R, T01, T02, T03, T04, T05, T06, T07, T08, T09, T10, T11, T12):
        r = unittest.TestResult(); unittest.defaultTestLoader.loadTestsFromTestCase(c).run(r); bad = r.failures + r.errors
        total += r.testsRun; passed += r.testsRun - len(bad); good += c is not R and not bad
        print(c.__name__, "ok" if not bad else "FAIL " + "; ".join(f"{t.id().split('.')[-1]}: {e.strip().splitlines()[-1][:140]}" for t, e in bad))
    print(f"SCORE {good}/12 {passed}/{total}")
