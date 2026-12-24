"""Loads and saves all data as one JSON file."""
import contextlib
import json
import os
import shutil
import time

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt


def _lock(fd):
    if fcntl:
        fcntl.flock(fd, fcntl.LOCK_EX)
        return
    while True:
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            time.sleep(0.05)


@contextlib.contextmanager
def locked(path):
    """Keep other processes out from load to save.

    The lock is a separate file, because save replaces the data file. It is never deleted: another process may
    already be waiting on it. Closing it (also by a crash) releases the lock.
    """
    fd = os.open(os.path.realpath(path) + ".lock", os.O_RDONLY | os.O_CREAT, 0o666)
    try:
        _lock(fd)
        yield
    finally:
        os.close(fd)


def load(path):
    if not os.path.exists(path):
        return {"rooms": {}, "bookings": []}
    with open(path) as f:
        return json.load(f)


def save(path, data):
    """Write a new file next to the old one, then swap it in. Call it while holding the lock."""
    path = os.path.realpath(path)
    temporary = path + ".tmp"
    with contextlib.suppress(FileNotFoundError):
        os.remove(temporary)  # left behind by a crash
    with open(temporary, "w") as f:
        if os.path.exists(path):
            shutil.copymode(path, temporary)  # first, so that a private file stays private
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)
