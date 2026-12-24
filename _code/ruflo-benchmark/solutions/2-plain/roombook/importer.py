"""CSV import and export."""
import csv

from .bookings import book, list_bookings
from .errors import BookingError

COLUMNS = ["room", "start", "end", "by", "people"]


def import_csv(data, path):
    done, errors = 0, []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                book(data, row["room"], row["start"], row["end"], row["by"], row["people"] or "1")
                done += 1
            except BookingError as error:
                errors.append({"line": reader.line_num, "error": str(error)})
    return {"imported": done, "errors": errors}


def export_csv(data, path):
    found = list_bookings(data)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(found)
    return {"exported": len(found)}
