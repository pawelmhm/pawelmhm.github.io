"""CSV import and export."""
import csv

from .bookings import book, list_bookings
from .errors import BookingError

COLUMNS = ["room", "start", "end", "by", "people"]


def import_csv(data, path):
    done, errors = 0, []
    with open(path, newline="") as f:
        rows = csv.DictReader(f)
        for row in rows:
            try:
                book(data, row["room"], row["start"], row["end"], row["by"], row["people"] or "1")
                done += 1
            except BookingError as error:
                # Not rows.line_num: that one is behind after a blank line.
                errors.append({"line": rows.reader.line_num, "error": str(error)})
    return {"imported": done, "errors": errors}


def export_csv(data, path):
    found = list_bookings(data)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(found)
    return {"exported": len(found)}
