import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from roombook import bookings, importer, store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER = "room,start,end,by,people\n"

# Each worker books its own slots, and also tries slots that every worker wants.
WORKER = """
import sys
from roombook import bookings, store
from roombook.errors import BookingError
path, worker = sys.argv[1], int(sys.argv[2])
sys.stdin.readline()
for i in range(10):
    for month, day in ((worker + 1, i + 1), (12, i + 1)):
        with store.locked(path):
            data = store.load(path)
            try:
                bookings.book(data, "Oak", f"2027-{month:02}-{day:02}T09:00", f"2027-{month:02}-{day:02}T10:00", str(worker))
            except BookingError:
                continue
            store.save(path, data)
"""


class TempDirTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.db = self.path("db.json")

    def path(self, name):
        return os.path.join(self.dir, name)


class CsvTests(TempDirTest):
    def import_text(self, text):
        with open(self.path("in.csv"), "w", newline="") as f:
            f.write(text)
        return importer.import_csv({"rooms": {"Oak": 4}, "bookings": []}, self.path("in.csv"))

    def test_line_after_blank_lines(self):
        result = self.import_text(HEADER + "\n\nElm,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n"
                                  "Oak,2027-03-01T09:00,2027-03-01T10:00,Ann,1\n"
                                  "\nOak,bad,2027-03-01T10:00,Ann,1\n")
        self.assertEqual(result, {"imported": 1, "errors": [{"line": 4, "error": "unknown_room"},
                                                            {"line": 7, "error": "bad_time"}]})

    def test_line_after_and_inside_quoted_line_break(self):
        result = self.import_text(HEADER + 'Oak,2027-03-01T09:00,2027-03-01T10:00,"Ann\nLee",1\n'
                                  "Elm,2027-03-01T09:00,2027-03-01T10:00,Bob,1\n"
                                  'Elm,2027-03-01T09:00,2027-03-01T10:00,"Bob\nRay",1\n')
        self.assertEqual([e["line"] for e in result["errors"]], [4, 6])

    def test_round_trip(self):
        room = 'Big, "blue"\nroom'
        names = ["Zoë Łuć 山", 'Ann "A", Lee', "two\nlines", "dos\r\nlines", "old\rmac", " spaces ", "", "'=1+1"]
        data = {"rooms": {"Oak": 4, room: 9}, "bookings": []}
        for i, name in reversed(list(enumerate(names, start=1))):
            for r in ("Oak", room):
                bookings.book(data, r, f"2027-03-{i:02}T09:00", f"2027-03-{i:02}T10:00", name, "3")
        data["bookings"][0]["series"] = 7
        out = self.path("out.csv")
        self.assertEqual(importer.export_csv(data, out), {"exported": 16})
        with open(out, newline="") as f:
            self.assertEqual(f.readline().strip(), HEADER.strip())
        copy = {"rooms": data["rooms"], "bookings": []}
        self.assertEqual(importer.import_csv(copy, out), {"imported": 16, "errors": []})

        def rows(d):
            return [[b[c] for c in importer.COLUMNS] for b in bookings.list_bookings(d)]
        self.assertEqual(rows(copy), rows(data))
        self.assertEqual([b["id"] for b in bookings.list_bookings(copy)], list(range(1, 17)))  # file was in list order

    def test_export_nothing(self):
        self.assertEqual(importer.export_csv({"rooms": {}, "bookings": []}, self.path("out.csv")), {"exported": 0})
        with open(self.path("out.csv")) as f:
            self.assertEqual(f.read(), HEADER)


class SaveTests(TempDirTest):
    def test_failure_keeps_old_file(self):
        store.save(self.db, {"old": 1})
        failures = [mock.patch("roombook.store.os.fsync", side_effect=OSError("disk full")),
                    mock.patch("roombook.store.os.replace", side_effect=OSError("no"))]
        for failure in failures:
            with failure, self.assertRaises(OSError):
                store.save(self.db, {"new": 2})
            self.assertEqual(store.load(self.db), {"old": 1})
            self.assertEqual(os.listdir(self.dir), ["db.json"])
        with self.assertRaises(TypeError):  # fails halfway through writing
            store.save(self.db, {"new": [1, object()]})
        self.assertEqual(store.load(self.db), {"old": 1})
        self.assertEqual(os.listdir(self.dir), ["db.json"])

    @unittest.skipUnless(os.name == "posix", "needs POSIX symlinks")
    def test_symlink_stays(self):
        os.mkdir(self.path("real"))
        target, link = self.path("real/data.json"), self.path("link.json")
        os.symlink(target, link)
        for value in (1, 2):  # first creates the target, then replaces it
            with store.locked(link):
                store.save(link, {"v": value})
            self.assertTrue(os.path.islink(link))
            with open(target) as f:
                self.assertEqual(json.load(f), {"v": value})
        self.assertEqual(sorted(os.listdir(self.path("real"))), ["data.json", "data.json.lock"])

    @unittest.skipUnless(os.name == "posix", "needs POSIX permissions")
    def test_permissions(self):
        self.addCleanup(os.umask, os.umask(0o027))
        store.save(self.db, {})
        self.assertEqual(stat.S_IMODE(os.stat(self.db).st_mode), 0o640)
        for mode in (0o600, 0o664):
            os.chmod(self.db, mode)
            store.save(self.db, {})
            self.assertEqual(stat.S_IMODE(os.stat(self.db).st_mode), mode)


class LockTests(TempDirTest):
    def test_released_after_error_and_kept_on_disk(self):
        with self.assertRaises(ValueError):
            with store.locked(self.db):
                raise ValueError
        with store.locked(self.db):
            pass
        self.assertEqual(os.listdir(self.dir), ["db.json.lock"])

    def test_many_processes(self):
        store.save(self.db, {"rooms": {"Oak": 4}, "bookings": []})
        workers = [subprocess.Popen([sys.executable, "-c", WORKER, self.db, str(n)], cwd=ROOT, text=True,
                                    stdin=subprocess.PIPE, stderr=subprocess.PIPE) for n in range(6)]
        for w in workers:  # start them together
            w.stdin.write("go\n")
            w.stdin.flush()
        for w in workers:
            _, err = w.communicate(timeout=60)
            self.assertEqual((w.returncode, err), (0, ""))
        found = store.load(self.db)["bookings"]
        self.assertEqual(len(found), 70)  # 6 * 10 own slots and 10 shared ones
        self.assertEqual(len({b["start"] for b in found}), 70)
        self.assertEqual(len({b["id"] for b in found}), 70)


if __name__ == "__main__":
    unittest.main()
