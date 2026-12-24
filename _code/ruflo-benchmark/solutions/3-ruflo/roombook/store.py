"""Loads and saves all data as one JSON file."""
import json
import os
import tempfile
from contextlib import contextmanager

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt
    import time


def _wait_for_lock(fd):
    if fcntl:
        fcntl.flock(fd, fcntl.LOCK_EX)
        return
    while True:
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            time.sleep(0.05)


@contextmanager
def locked(path):
    """Let one process at a time load, change and save the data.

    The lock is on a file next to the data file, because save() replaces the data file itself. That file is
    never deleted: another process may already be waiting on it. The system drops the lock if we crash.
    """
    fd = os.open(os.path.realpath(path) + ".lock", os.O_RDWR | os.O_CREAT, 0o666)
    try:
        _wait_for_lock(fd)
        yield
    finally:
        os.close(fd)


def load(path):
    if not os.path.exists(path):
        return {"rooms": {}, "bookings": []}
    with open(path) as f:
        return json.load(f)


def _file_mode(path):
    """The permissions of the file, or those a new file would get."""
    if os.path.exists(path):
        return os.stat(path).st_mode & 0o777
    umask = os.umask(0)
    os.umask(umask)
    return 0o666 & ~umask


def save(path, data):
    """Write a new file and swap it in, so that a crash leaves either the old or the new data."""
    path = os.path.realpath(path)
    fd, temporary = tempfile.mkstemp(dir=os.path.dirname(path), prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with open(fd, "w") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temporary, _file_mode(path))
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise
