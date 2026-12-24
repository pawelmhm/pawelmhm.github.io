import json
import os
import tempfile
import unittest
from unittest import mock

from roombook import bookings, reports, rooms, store, times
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

    def test_early_years_keep_four_digits(self):
        self.assertEqual(times.show(times.parse_stamp("0999-01-01T09:00")), "0999-01-01T09:00")

    def test_crash_while_saving(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "data.json")
            store.save(path, self.data)
            os.chmod(path, 0o600)
            with mock.patch("os.fsync", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                store.save(path, {"rooms": {}, "bookings": []})
            self.assertEqual(store.load(path), self.data)
            for name in os.listdir(folder):
                self.assertEqual(os.stat(os.path.join(folder, name)).st_mode & 0o077, 0, name)
            store.save(path, {"rooms": {}, "bookings": []})
            self.assertEqual(os.listdir(folder), ["data.json"])


if __name__ == "__main__":
    unittest.main()
