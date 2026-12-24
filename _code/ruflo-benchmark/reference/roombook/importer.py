"""CSV import."""
import csv

from .bookings import book, list_bookings
from .errors import BookingError


def import_csv(data, path):
    done, errors = 0, []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                book(data, row["room"], row["start"], row["end"], row["by"], row["people"] or "1")
                done += 1
            except BookingError as error:
                errors.append({"line": reader.line_num, "error": str(error)})
    return {"imported": done, "errors": errors}


def export_csv(data, path):
    rows = list_bookings(data)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, ["room", "start", "end", "by", "people"], extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return {"exported": len(rows)}
