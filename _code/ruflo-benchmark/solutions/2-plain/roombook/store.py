"""Loads and saves all data as one JSON file."""
import contextlib
import fcntl
import json
import os


@contextlib.contextmanager
def locked(path):
    """Let only one process at a time work on the data file.

    The lock is on a separate file, because save() replaces the data file. The lock file is never deleted:
    a process could still be waiting for it.
    """
    fd = os.open(os.path.realpath(path) + ".lock", os.O_RDONLY | os.O_CREAT, 0o666)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)  # also releases the lock


def load(path):
    if not os.path.exists(path):
        return {"rooms": {}, "bookings": []}
    with open(path) as f:
        return json.load(f)


def save(path, data):
    """Write a new file and move it into place, so a crash leaves either the old or the new data. Needs the lock."""
    path = os.path.realpath(path)  # keep a symlink a symlink
    temporary = path + ".tmp"
    with contextlib.suppress(FileNotFoundError):
        os.unlink(temporary)  # left behind by a crash
    try:
        with open(temporary, "x") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            old = os.stat(path)
            with contextlib.suppress(PermissionError):
                os.chown(temporary, -1, old.st_gid)
            os.chmod(temporary, old.st_mode & 0o777)
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)
        raise
    folder = os.open(os.path.dirname(path), os.O_RDONLY)
    try:
        os.fsync(folder)  # make the move itself survive a power cut
    finally:
        os.close(folder)
