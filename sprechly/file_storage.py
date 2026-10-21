import os
import tempfile
from pathlib import Path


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
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()
