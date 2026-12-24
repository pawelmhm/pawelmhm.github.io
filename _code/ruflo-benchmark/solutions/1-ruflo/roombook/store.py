"""Loads and saves all data as one JSON file."""
import contextlib
import json
import os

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


@contextlib.contextmanager
def locked(path):
    """Hold this from load to save, so that only one process at a time works on the data file.

    The lock is on a separate file because save() replaces the data file itself.
    """
    lock_path = os.path.realpath(path) + ".lock"
    try:
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o666)
    except PermissionError:  # made by another user; reading is enough to lock it
        fd = os.open(lock_path, os.O_RDONLY)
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
    """Write a new file next to the old one, then swap them, so a crash never leaves half a file."""
    path = os.path.realpath(path)
    temporary = f"{path}.{os.getpid()}.tmp"
    try:
        with open(temporary, "w") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            _copy_access(path, temporary)
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(temporary)
        raise


def _copy_access(source, target):
    """Keep the group and mode, so that a file shared by several users stays shared."""
    info = os.stat(source)
    if hasattr(os, "chown"):
        with contextlib.suppress(PermissionError):
            os.chown(target, -1, info.st_gid)
    os.chmod(target, info.st_mode & 0o777)
