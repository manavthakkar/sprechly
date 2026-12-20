"""One Sprechly server per data folder: two would overwrite each other's saves.

The lock file also records the port, so the next start can open the running
copy or reuse its port, which keeps the browser's drafts and settings visible.
"""
import errno
import os

# What locking a file that another process holds raises.
BUSY = {errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, getattr(errno, "EDEADLOCK", errno.EDEADLK)}

# The port is written at the start. On Windows the locked byte lies far past it,
# because Windows refuses any read that reaches into a locked range.
LOCK_OFFSET = 1 << 30


def hold(path):
    """Return the open lock file, or None while another server uses this data.
    The system releases it when the process ends, however it ends."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+b")
    try:
        handle.seek(LOCK_OFFSET)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            # flock, not lockf: closing any other handle to the file, even a
            # reader's, drops a lockf lock.
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        handle.close()
        if exc.errno in BUSY:
            return None
        raise
    return handle


def hold_all(paths):
    """Hold every lock, or none: a data folder and a library can each be shared
    with another layout (a checkout and SPRECHLY_DATA_DIR pointing into it).
    Returns (locks, None), or (None, the path another server holds)."""
    held = []
    for path in paths:
        lock = hold(path)
        if lock is None:
            for other in held:
                other.close()
            return None, path
        held.append(lock)
    return held, None


def write_port(handle, port):
    handle.seek(0)
    handle.truncate()
    handle.write(str(port).encode("ascii"))
    handle.flush()


def read_port(path):
    """The port written to this file, or None if there is none."""
    try:
        with open(path, "rb", buffering=0) as handle:
            port = int(handle.read(16).strip(b"\0 ") or b"0")
    except (OSError, ValueError):
        return None
    return port if 0 < port < 65536 else None


