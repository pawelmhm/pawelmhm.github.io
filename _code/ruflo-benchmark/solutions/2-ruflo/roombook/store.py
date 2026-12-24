"""Loads and saves all data as one JSON file."""
import json
import os
import shutil
from contextlib import contextmanager, suppress

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt


def _wait_for_lock(fd):
    if fcntl:
        fcntl.flock(fd, fcntl.LOCK_EX)
        return
    while True:
        try:
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            return
        except OSError:  # gives up after 10 seconds; keep waiting
            pass


@contextmanager
def locked(path):
    """Hold this from load to save, so that only one process at a time changes the data.

    The lock is on a file of its own because save() replaces the data file. That file is never deleted:
    a process could still be waiting on the old one while another locks a new one.
    """
    # Read-only is enough to lock, and works when another user created the file.
    fd = os.open(os.path.realpath(path) + ".lock", os.O_RDONLY | os.O_CREAT, 0o666)
    try:
        _wait_for_lock(fd)
        yield
    finally:
        os.close(fd)  # also releases the lock


def load(path):
    if not os.path.exists(path):
        return {"rooms": {}, "bookings": []}
    with open(path) as f:
        return json.load(f)


def save(path, data):
    """Write a complete new file, then swap it in. Call it inside locked()."""
    path = os.path.realpath(path)  # keep a symlink a symlink
    temp = path + ".tmp"
    with suppress(FileNotFoundError):
        os.remove(temp)  # left by a crash
    try:
        with open(temp, "w") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):  # other people must keep their access
            if hasattr(os, "chown"):
                with suppress(PermissionError):
                    os.chown(temp, -1, os.stat(path).st_gid)
            shutil.copymode(path, temp)
        os.replace(temp, path)
    except BaseException:
        with suppress(FileNotFoundError):
            os.remove(temp)
        raise
