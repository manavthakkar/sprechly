import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FrontendMediaKeyTests(unittest.TestCase):
    def test_media_keys_press_the_apps_own_play_button(self):
        if shutil.which("node") is None:
            self.skipTest("node is required for frontend helper tests")
        script = (ROOT / "static/js/media-keys.js").read_text(encoding="utf-8") + """
            const keys = {}, log = [];
            let playing = false, allowed = true;
            const options = {
              isPlaying: () => playing, canPlay: () => allowed,
              toggle: () => { playing = !playing; log.push(playing ? "play" : "pause"); },
              stopOtherAudio: () => log.push("stop other"),
            };
            bindMediaKeys({ ...options, mediaSession: null });
            bindMediaKeys({ ...options, mediaSession: { setActionHandler(name, fn) { keys[name] = fn; } } });
            keys.play(); keys.play();
            keys.pause(); keys.pause();
            keys.play(); keys.stop();
            allowed = false; keys.play();
            console.log(JSON.stringify(log));
        """
        completed = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout), ["play", "pause", "stop other", "play", "pause"])


if __name__ == "__main__":
    unittest.main()
