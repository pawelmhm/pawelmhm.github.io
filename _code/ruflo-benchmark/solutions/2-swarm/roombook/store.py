"""Loads and saves all data as one JSON file."""
import json
import os
import shutil
from contextlib import contextmanager

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt


@contextmanager
def locked(path):
    """Let only one process at a time use the data file.

    The lock is on FILE.lock, because save() replaces the data file itself. The lock file must stay: deleting it
    would let two processes hold "the" lock at once. The system drops the lock if the process dies.
    """
    # Read-only is enough for locking, and works when another user created the lock file.
    with open(os.open(os.path.realpath(path) + ".lock", os.O_RDONLY | os.O_CREAT, 0o666)) as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
        else:
            _lock_windows(f)
        yield


def _lock_windows(f):
    while True:
        try:
            f.seek(0)
            return msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        except OSError:  # gives up after 10 seconds; keep waiting
            pass


def load(path):
    if not os.path.exists(path):
        return {"rooms": {}, "bookings": []}
    with open(path) as f:
        return json.load(f)


def save(path, data):
    """Write a new file next to the old one, then swap them, so a crash leaves either the old or the new data."""
    path = os.path.realpath(path)
    new = path + ".tmp"
    if os.path.exists(new):  # left by a crash, maybe another user's
        os.remove(new)
    with open(new, "w") as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(path):
        shutil.copymode(path, new)
    os.replace(new, path)
