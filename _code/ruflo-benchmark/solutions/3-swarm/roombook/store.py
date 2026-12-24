"""Loads and saves all data as one JSON file."""
import json
import os
import stat
import time
from contextlib import contextmanager

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt


@contextmanager
def locked(path):
    """Hold an exclusive lock between processes; wrap the whole load, change and save in it.

    The lock file is never deleted: a process could otherwise lock a file that others no longer see.
    """
    name = os.path.realpath(path) + ".lock"
    try:
        fd = os.open(name, os.O_RDWR | os.O_CREAT, 0o666)
    except PermissionError:  # another user made it; reading is enough for flock
        fd = os.open(name, os.O_RDONLY)
    try:
        _acquire(fd)
        try:
            yield
        finally:
            _release(fd)
    finally:
        os.close(fd)


def _acquire(fd):
    if fcntl:
        fcntl.flock(fd, fcntl.LOCK_EX)
        return
    while True:
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return
        except PermissionError:  # held by another process
            time.sleep(0.05)


def _release(fd):
    if fcntl:
        fcntl.flock(fd, fcntl.LOCK_UN)
    else:
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)


def load(path):
    if not os.path.exists(path):
        return {"rooms": {}, "bookings": []}
    with open(path) as f:
        return json.load(f)


def save(path, data):
    """Replace the file in one step, so a crash leaves either the old or the new version.

    Call this inside locked(): the temp file always has the same name, so a killed process leaves at most one behind.
    """
    target = os.path.realpath(path)
    temp = f"{target}.roombook.tmp"
    try:
        _remove(temp)
        # A plain open, unlike tempfile, gives a new file the normal umask permissions.
        with open(temp, "x") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(target):
            _copy_access(target, temp)
        os.replace(temp, target)
    except BaseException:
        _remove(temp)
        raise


def _remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def _copy_access(source, dest):
    """Keep group and permission bits, so people sharing the file don't lose access."""
    info = os.stat(source)
    if hasattr(os, "chown") and os.stat(dest).st_gid != info.st_gid:
        try:
            os.chown(dest, -1, info.st_gid)
        except PermissionError:  # not a member of that group
            pass
    os.chmod(dest, stat.S_IMODE(info.st_mode))
