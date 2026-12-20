import errno
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import instance_lock

HOLD = (
    "import sys; from pathlib import Path; from sprechly import instance_lock\n"
    "lock = instance_lock.hold(Path(sys.argv[1])); instance_lock.write_port(lock, 8003)\n"
    # Reading the port opens and closes another handle, as serving the file would.
    "assert instance_lock.read_port(Path(sys.argv[1])) == 8003\n"
    "print('held', flush=True); sys.stdin.read()\n"
)


class InstanceLockTests(unittest.TestCase):
    def test_one_server_per_data_folder(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "data" / "running-app.lock"
            with subprocess.Popen([sys.executable, "-c", HOLD, str(path)], cwd=Path(server.__file__).parent,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as first:
                self.assertEqual(first.stdout.readline().strip(), "held")
                self.assertIsNone(instance_lock.hold(path))
                self.assertEqual(instance_lock.read_port(path), 8003)
                with mock.patch.object(server, "INSTANCE_LOCK_PATH", path), \
                        self.assertRaisesRegex(SystemExit, "already running .* at http://127.0.0.1:8003"):
                    server.main(["--port", "0"])
                first.stdin.close()
            # The lock goes with the process that held it; the port stays for the next start.
            lock = instance_lock.hold(path)
            self.assertIsNotNone(lock)
            lock.close()
            self.assertEqual(instance_lock.read_port(path), 8003)

    def test_shared_library_alone_is_enough_to_refuse(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            library = root / "library" / ".running-app.lock"
            with subprocess.Popen([sys.executable, "-c", HOLD, str(library)], cwd=Path(server.__file__).parent,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as first:
                self.assertEqual(first.stdout.readline().strip(), "held")
                self.assertEqual(instance_lock.hold_all([root / ".data" / "running-app.lock", library]), (None, library))
                # The server names the one that blocked it, with the port written there.
                with mock.patch.object(server, "INSTANCE_LOCK_PATH", root / ".data" / "running-app.lock"), \
                        mock.patch.object(server, "LIBRARY_LOCK_PATH", library), \
                        self.assertRaisesRegex(SystemExit, "running with .*library at http://127.0.0.1:8003"):
                    server.hold_instance_lock()
                # The lock it took on the other folder was let go again.
                again = instance_lock.hold(root / ".data" / "running-app.lock")
                self.assertIsNotNone(again)
                again.close()
                first.stdin.close()

    def test_a_lock_that_cannot_be_taken_for_another_reason_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            lock_call = "msvcrt.locking" if instance_lock.os.name == "nt" else "fcntl.flock"
            with mock.patch(lock_call, side_effect=OSError(errno.ENOLCK, "No locks available")), \
                    self.assertRaisesRegex(OSError, "No locks available"):
                instance_lock.hold(Path(tmpdir) / "running-app.lock")

    def test_unreadable_port_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "running-app.lock"
            self.assertIsNone(instance_lock.read_port(path))
            for contents in (b"", b"abc", b"99999", b"0"):
                path.write_bytes(contents)
                self.assertIsNone(instance_lock.read_port(path))


if __name__ == "__main__":
    unittest.main()
