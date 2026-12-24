"""Loads and saves all data as one JSON file."""
import contextlib
import json
import os
import time

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt


@contextlib.contextmanager
def locked(path):
    """Keep other processes out from before the load until after the save.

    The lock is on a file of its own, because save() replaces the data file. That file is never deleted: another
    process may already be waiting on it.
    """
    fd = os.open(os.path.realpath(path) + ".lock", os.O_RDONLY | os.O_CREAT, 0o666)
    try:
        if fcntl:
            fcntl.flock(fd, fcntl.LOCK_EX)
        else:
            while True:
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.05)
        yield
    finally:
        os.close(fd)  # also releases the lock


def load(path):
    if not os.path.exists(path):
        return {"rooms": {}, "bookings": []}
    with open(path) as f:
        return json.load(f)


def save(path, data):
    """Write a complete new file, then swap it in, so that a crash leaves either the old or the new data."""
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
    """Keep the group and permissions, so that people sharing the file don't lose access to it."""
    info = os.stat(source)
    if hasattr(os, "chown"):
        with contextlib.suppress(OSError):
            os.chown(target, -1, info.st_gid)
    os.chmod(target, info.st_mode & 0o777)
