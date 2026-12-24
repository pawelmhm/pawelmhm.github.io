import unittest

from roombook import bookings, reports, rooms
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


if __name__ == "__main__":
    unittest.main()
