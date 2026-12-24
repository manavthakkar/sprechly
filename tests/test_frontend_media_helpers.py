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

    def test_session_recording_file_name_spells_out_umlauts_and_uses_local_time(self):
        result = self.run_node_script(
            """
            process.env.TZ = "Europe/Berlin";
            const { sessionRecordingFileName } = await import("./static/js/audio/media.js");
            const date = new Date("2026-12-24T23:30:05Z");
            console.log(JSON.stringify([
              sessionRecordingFileName("Frühstück in Köln: Größe & Café", date),
              sessionRecordingFileName("Fru\u0308hstu\u0308ck", date),
              sessionRecordingFileName("", date),
            ]));
            """
        )
        self.assertEqual(result, [
            "fruehstueck-in-koeln-groesse-cafe-session-2026-12-25-00-30-05",
            "fruehstueck-session-2026-12-25-00-30-05",
            "sprechly-session-2026-12-25-00-30-05",
        ])


if __name__ == "__main__":
    unittest.main()
