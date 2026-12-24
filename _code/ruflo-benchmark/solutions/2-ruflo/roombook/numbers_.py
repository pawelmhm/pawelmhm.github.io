from .errors import BookingError


def positive(value):
    """Turn text into a whole number of at least 1."""
    try:
        number = int(value)
    except ValueError:
        raise BookingError("bad_value")
    if number < 1:
        raise BookingError("bad_value")
    return number
