"""Adding, removing and listing rooms."""
from .errors import BookingError
from .numbers_ import positive


def add_room(data, name, capacity):
    if name in data["rooms"]:
        raise BookingError("room_exists")
    data["rooms"][name] = positive(capacity)
    return {"name": name, "capacity": data["rooms"][name]}


def remove_room(data, name):
    check_room(data, name)
    if any(entry["room"] == name for entry in data["bookings"] + data.get("waiting", [])):
        raise BookingError("room_in_use")
    del data["rooms"][name]
    return {"removed": name}


def list_rooms(data):
    return [{"name": n, "capacity": c} for n, c in sorted(data["rooms"].items())]


def check_room(data, name):
    if name not in data["rooms"]:
        raise BookingError("unknown_room")
