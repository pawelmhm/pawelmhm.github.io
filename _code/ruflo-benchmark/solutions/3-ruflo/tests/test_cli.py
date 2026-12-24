"""Runs the real command line, also several at the same time."""
import json
import os
import subprocess
import sys
import tempfile
import unittest


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.db = os.path.join(self.folder, "data.json")
        self.ok("room", "add", "Oak", "--capacity", "4")

    def start(self, *args):
        return subprocess.Popen([sys.executable, "-m", "roombook", "--db", self.db, *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def finish(self, process):
        out, err = process.communicate(timeout=60)
        return process.returncode, out, err

    def ok(self, *args):
        code, out, err = self.finish(self.start(*args))
        self.assertEqual((code, err), (0, ""))
        return json.loads(out)

    def fails(self, error, *args):
        with open(self.db) as f:
            before = f.read()
        code, out, err = self.finish(self.start(*args))
        self.assertEqual((code, out, json.loads(err)), (1, "", {"error": error}))
        with open(self.db) as f:
            self.assertEqual(f.read(), before)

    def test_all_commands(self):
        slot = ("Oak", "2027-01-31T09:00", "2027-01-31T10:00")
        self.assertEqual(self.ok("book", *slot, "--by", "Ann", "--repeat", "monthly", "--count", "2"), {"ids": [1, 2]})
        self.fails("conflict", "book", *slot, "--by", "Bob")
        self.fails("bad_value", "book", *slot, "--by", "Bob", "--wait", "--repeat", "daily")
        self.assertEqual(self.ok("book", *slot, "--by", "Bob", "--wait"), {"ids": [], "waiting": 1})
        self.assertEqual([w["by"] for w in self.ok("waitlist")], ["Bob"])
        self.fails("room_in_use", "room", "remove", "Oak")
        self.assertEqual(self.ok("cancel", "1", "--series"), {"cancelled": [1, 2], "promoted": [3]})
        self.assertEqual(self.ok("waitlist"), [])
        self.assertEqual([b["id"] for b in self.ok("list", "--by", "BOB", "--room", "Oak")], [3])
        self.assertEqual(self.ok("free", "Oak", "2027-01-31"), [["07:30", "09:00"], ["10:00", "18:00"]])
        path = os.path.join(self.folder, "b.csv")
        self.assertEqual(self.ok("export", path), {"exported": 1})
        self.assertEqual(self.ok("cancel", "3"), {"cancelled": 3, "promoted": []})
        self.assertEqual(self.ok("import", path), {"imported": 1, "errors": []})
        self.assertEqual(self.ok("cancel", "4"), {"cancelled": 4, "promoted": []})
        self.assertEqual(self.ok("room", "remove", "Oak"), {"removed": "Oak"})
        self.fails("unknown_room", "room", "remove", "Oak")

    def test_at_the_same_time(self):
        different = [self.start("book", "Oak", f"2027-03-{d:02}T09:00", f"2027-03-{d:02}T10:00", "--by", "Ann")
                     for d in range(1, 13)]
        same = [self.start("book", "Oak", "2027-04-01T09:00", "2027-04-01T10:00", "--by", "Bob") for _ in range(6)]
        self.assertEqual([self.finish(p)[0] for p in different], [0] * 12)
        self.assertEqual(sorted(self.finish(p)[0] for p in same), [0] + [1] * 5)
        found = self.ok("list")
        self.assertEqual(len(found), 13)
        self.assertEqual({b["id"] for b in found}, set(range(1, 14)))


if __name__ == "__main__":
    unittest.main()
