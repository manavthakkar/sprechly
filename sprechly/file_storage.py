import os
import tempfile
import time
from pathlib import Path


def file_signature(path):
    # Inode catches atomic replacements, ctime covers edits with a restored mtime.
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def retry_while_in_use(action):
    # Windows refuses to replace or delete a file that is being read, or to open one
    # that is being replaced. All last only a moment.
    for delay in (0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8) if os.name == "nt" else ():
        try:
            return action()
        except PermissionError:
            time.sleep(delay)
    return action()


def open_deletable(path):
    """Opens a file to read that may be deleted meanwhile, as Linux always allows.
    A paused player keeps its audio or video open for as long as the page stays open."""
    if os.name != "nt":
        return open(path, "rb")
    import _winapi
    import msvcrt

    share_read_write_delete = 0x1 | 0x2 | 0x4
    return open(path, "rb", opener=lambda name, _flags: msvcrt.open_osfhandle(
        _winapi.CreateFile(name, _winapi.GENERIC_READ, share_read_write_delete, 0, _winapi.OPEN_EXISTING, 0, 0),
        os.O_RDONLY,
    ))


def read_stored_text(path):
    """Reads a UTF-8 file that write_file_atomic may be replacing right now."""
    return retry_while_in_use(lambda: Path(path).read_text(encoding="utf-8"))


def write_file_atomic(path, data):
    """Writes text (UTF-8) or bytes to `path` so readers never see a partial file.

    The data goes to a synced temporary file in the same directory, which then
    replaces `path`. The directory must exist. A failed write leaves the old
    file untouched and no temporary file behind.
    """
    path = Path(path)
    binary = isinstance(data, (bytes, bytearray))
    descriptor, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.stem}.", suffix=".tmp")
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8"})) as handle:
            handle.write(bytes(data) if binary else data)
            handle.flush()
            os.fsync(handle.fileno())
        retry_while_in_use(lambda: os.replace(temp_path, path))
    finally:
        if temp_path.exists():
            temp_path.unlink()
