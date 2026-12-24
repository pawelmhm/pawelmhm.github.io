"""CSV export."""
import csv

from .bookings import list_bookings

HEADER = ["room", "start", "end", "by", "people"]


def export_csv(data, path):
    found = list_bookings(data)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, HEADER, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(found)
    return {"exported": len(found)}
