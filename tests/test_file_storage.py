import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sprechly.file_storage import write_file_atomic


class WriteFileAtomicTests(unittest.TestCase):
    def test_writes_text_and_bytes_and_replaces_the_old_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "card.json"
            write_file_atomic(path, "erste Fassung ü")
            write_file_atomic(path, "zweite Fassung ß")
            self.assertEqual(path.read_text(encoding="utf-8"), "zweite Fassung ß")
            audio = Path(tmpdir) / "clip.wav"
            write_file_atomic(audio, bytearray(b"RIFF"))
            self.assertEqual(audio.read_bytes(), b"RIFF")
            self.assertEqual(sorted(p.name for p in Path(tmpdir).iterdir()), ["card.json", "clip.wav"])

    def test_a_failed_write_keeps_the_old_file_and_leaves_no_temp_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "basket.json"
            write_file_atomic(path, "alt")
            with mock.patch("sprechly.file_storage.os.fsync", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "disk full"):
                    write_file_atomic(path, "neu")
            self.assertEqual(path.read_text(encoding="utf-8"), "alt")
            self.assertEqual([p.name for p in Path(tmpdir).iterdir()], ["basket.json"])


if __name__ == "__main__":
    unittest.main()
