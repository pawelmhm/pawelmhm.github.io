"""CSV import."""
import csv

from .bookings import book
from .errors import BookingError


def import_csv(data, path):
    done, errors = 0, []
    with open(path, newline="") as f:
        for number, row in enumerate(csv.DictReader(f), start=2):
            try:
                book(data, row["room"], row["start"], row["end"], row["by"], row["people"] or "1")
                done += 1
            except BookingError as error:
                errors.append({"line": number, "error": str(error)})
    return {"imported": done, "errors": errors}
