"""CSV export."""
import csv

from .bookings import list_bookings

FIELDS = ["room", "start", "end", "by", "people"]


def export_csv(data, path):
    found = list_bookings(data)
    with open(path, "w", newline="", encoding="utf-8", errors="surrogateescape") as f:
        writer = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(found)
    return {"exported": len(found)}
