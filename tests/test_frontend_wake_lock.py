import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FrontendWakeLockTests(unittest.TestCase):
    def test_screen_stays_on_only_while_practice_runs_on_a_visible_page(self):
        if shutil.which("node") is None:
            self.skipTest("node is required for frontend helper tests")
        script = (ROOT / "static/js/wake-lock.js").read_text(encoding="utf-8") + """
            const root = new EventTarget();
            root.visibilityState = "visible";
            const seen = [];
            let held = 0, refuse = false;
            const wakeLock = { async request() {
              if (refuse) throw new Error("low battery");
              const lock = new EventTarget();
              held += 1;
              lock.release = async () => {
                if (!lock.released) { lock.released = true; held -= 1; lock.dispatchEvent(new Event("release")); }
              };
              return lock;
            } };
            const settle = async () => { await new Promise(setImmediate); seen.push(held); };
            const show = (value) => { root.visibilityState = value; root.dispatchEvent(new Event("visibilitychange")); };
            const lock = createScreenWakeLock({ root, wakeLock });
            await settle();
            lock.setRunning(true); lock.setRunning(true); await settle();
            show("hidden"); await settle();
            show("visible"); await settle();
            lock.setRunning(false); await settle();
            lock.setRunning(true); lock.setRunning(false); await settle();
            refuse = true; lock.setRunning(true); await settle();
            refuse = false; lock.setRunning(true); await settle();
            createScreenWakeLock({ root, wakeLock: null }).setRunning(true);
            console.log(JSON.stringify(seen));
        """
        completed = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout), [0, 1, 0, 1, 0, 0, 0, 1])


if __name__ == "__main__":
    unittest.main()
