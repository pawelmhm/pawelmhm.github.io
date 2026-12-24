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


def _lock(fd):
    if fcntl:
        fcntl.flock(fd, fcntl.LOCK_EX)
        return
    while True:
        try:
            return msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
        except OSError:  # gives up after ten seconds; keep waiting
            pass


@contextmanager
def locked(path):
    """Let one process at a time load, change and save the data file.

    The lock is on a separate file next to it, because save() replaces the data file itself. That file stays: deleting
    it would let two processes lock different files. The system drops the lock when the process ends, even in a crash.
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
    """Write a new file and swap it in, so that the data file is always complete. Call it with the lock held."""
    path = os.path.realpath(path)  # keep a symbolic link a link
    temporary = path + ".tmp"
    if os.path.exists(temporary):  # left by a crash
        os.remove(temporary)
    try:
        with open(temporary, "w") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise
