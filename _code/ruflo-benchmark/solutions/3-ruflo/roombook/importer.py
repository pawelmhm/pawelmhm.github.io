"""CSV import."""
import csv

from .bookings import book
from .errors import BookingError


def import_csv(data, path):
    done, errors = 0, []
    with open(path, newline="") as f:
        rows = csv.DictReader(f)
        for row in rows:
            try:
                book(data, row["room"], row["start"], row["end"], row["by"], row["people"] or "1")
                done += 1
            except BookingError as error:
                # rows.line_num is wrong after blank lines; the inner reader counts every line.
                errors.append({"line": rows.reader.line_num, "error": str(error)})
    return {"imported": done, "errors": errors}
