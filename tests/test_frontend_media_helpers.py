import json
import shutil
import subprocess
import textwrap
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendMediaHelperTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("node is required for frontend helper tests")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")

            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script],
                cwd=temp_root,
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_versioned_media_url_appends_cache_key(self):
        result = self.run_node_script(
            textwrap.dedent(
                """
                import { versionedMediaUrl } from "./static/js/audio/media.js";

                console.log(JSON.stringify({
                  local: versionedMediaUrl("/library/demo/audio/001.mp3", "2026-05-19T10:00:00+00:00"),
                  existing: versionedMediaUrl("/library/demo/audio/001.mp3?line=1#frag", "abc def"),
                  blob: versionedMediaUrl("blob:http://localhost/audio", "abc"),
                  emptyVersion: versionedMediaUrl("/library/demo/audio/001.mp3", ""),
                }));
                """
            )
        )

        self.assertEqual(
            result["local"],
            "/library/demo/audio/001.mp3?v=2026-05-19T10%3A00%3A00%2B00%3A00",
        )
        self.assertEqual(
            result["existing"],
            "/library/demo/audio/001.mp3?line=1&v=abc%20def#frag",
        )
        self.assertEqual(result["blob"], "blob:http://localhost/audio")
        self.assertEqual(result["emptyVersion"], "/library/demo/audio/001.mp3")


if __name__ == "__main__":
    unittest.main()
