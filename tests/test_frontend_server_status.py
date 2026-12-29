import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendServerStatusTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend server status controller")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")

            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script],
                cwd=temp_root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_unreadable_success_never_acknowledges_a_write(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            import { saveTagebuchEntry, fetchFormJson } from "./static/js/api.js";
            for (const body of ["", "{", "null", "[]", "true"]) {
              globalThis.fetch = async () => ({ ok: true, text: async () => body });
              await assert.rejects(saveTagebuchEntry({}), /unreadable reply/);
              await assert.rejects(fetchFormJson("/upload", {}), /unreadable reply/);
            }
            globalThis.fetch = async () => ({ ok: false, status: 503, text: async () => "<html>" });
            await assert.rejects(saveTagebuchEntry({}), { status: 503 });
            console.log(true);
        """)

    def test_offline_pill_shows_without_an_answer_retries_and_hides_on_any_answer(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                const indicator = new HTMLElement();
                indicator.hidden = true;

                const timers = new Map();
                let nextTimer = 0;
                const listeners = {};
                const windowRef = {
                  addEventListener(type, listener) { listeners[type] = listener; },
                  setInterval(callback, ms) { timers.set(++nextTimer, { callback, ms }); return nextTimer; },
                  clearInterval(id) { timers.delete(id); },
                };

                let serverUp = false;
                const requests = [];
                globalThis.fetch = async (path) => {
                  requests.push(path);
                  if (!serverUp) throw new TypeError("Failed to fetch");
                  return { ok: true, status: 200, text: async () => "{}" };
                };

                const { fetchJson } = await import("./static/js/api.js");
                const { createServerStatusController, SERVER_RETRY_MS } = await import("./static/js/server-status.js");
                createServerStatusController({ indicator, windowRef });

                // Coming back to the window asks the server once.
                listeners.focus();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const focusRequest = requests.at(-1);
                await fetchJson("/api/vocab/deck").catch(() => {});
                const offline = { hidden: indicator.hidden, timers: timers.size, ms: [...timers.values()][0]?.ms };

                const [retry] = timers.values();
                retry.callback();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const stillDown = { hidden: indicator.hidden, lastRequest: requests.at(-1) };

                serverUp = true;
                retry.callback();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const back = { hidden: indicator.hidden, timers: timers.size };

                console.log(JSON.stringify({ focusRequest, offline, stillDown, back, retryMs: SERVER_RETRY_MS }));
            """
        )

        self.assertEqual(result["focusRequest"], "/api/status")
        # Two failed requests start one retry timer, not two.
        self.assertEqual(result["offline"], {"hidden": False, "timers": 1, "ms": result["retryMs"]})
        self.assertEqual(result["stillDown"], {"hidden": False, "lastRequest": "/api/status"})
        self.assertEqual(result["back"], {"hidden": True, "timers": 0})


if __name__ == "__main__":
    unittest.main()
