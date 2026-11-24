import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendGoalCarryOverTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise frontend carry-over helpers")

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
                env={**os.environ, "TZ": "Europe/Berlin"},
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_header_keeps_yesterdays_unmet_goal_after_practice_is_logged(self):
        result = self.run_node_script(
            """
                const { dailyGoalHeaderProgress } = await import("./static/js/stats/goal-header.js");
                const show = (values) => dailyGoalHeaderProgress({
                  todaySeconds: 0, yesterdaySeconds: 480, thresholdSeconds: 600, carryOverActive: true, ...values,
                });
                console.log(JSON.stringify({
                  practicing: show({ newSeconds: 5 }),
                  logged: show({ yesterdaySeconds: 485 }),
                  passed: show({ newSeconds: 150 }),
                  met: show({ yesterdaySeconds: 600, todaySeconds: 30 }),
                  closed: show({ carryOverActive: false, newSeconds: 5 }),
                }));
            """
        )

        self.assertEqual(result["practicing"], {"seconds": 485, "finishingYesterday": True})
        self.assertEqual(result["logged"], {"seconds": 485, "finishingYesterday": True})
        self.assertEqual(result["passed"], {"seconds": 30, "finishingYesterday": False})
        self.assertEqual(result["met"], {"seconds": 30, "finishingYesterday": False})
        self.assertEqual(result["closed"], {"seconds": 5, "finishingYesterday": False})

    def test_window_boundaries_keys_and_split(self):
        result = self.run_node_script(
            """
                const {
                  carryOverWindowActiveAt,
                  nextStatsCreditBoundaryMs,
                  parseStatsCreditKey,
                  splitCarryOverSeconds,
                  statsCreditKey,
                } = await import("./static/js/stats/carry-over.js");

                const at = (h, m) => new Date(2026, 10, 19, h, m).getTime();
                const iso = (ms) => { const d = new Date(ms); return `${d.getDate()} ${d.getHours()}:${d.getMinutes()}`; };

                console.log(JSON.stringify({
                  beforeMidnight: carryOverWindowActiveAt(at(23, 49), true),
                  justAfter: carryOverWindowActiveAt(at(0, 5), true),
                  disabled: carryOverWindowActiveAt(at(0, 5), false),
                  atGraceEnd: carryOverWindowActiveAt(at(1, 0), true),
                  boundaryLate: iso(nextStatsCreditBoundaryMs(at(23, 49), true)),
                  boundaryInWindow: iso(nextStatsCreditBoundaryMs(at(0, 5), true)),
                  boundaryInWindowOff: iso(nextStatsCreditBoundaryMs(at(0, 5), false)),
                  key: statsCreditKey("2026-11-19", true),
                  plainKey: statsCreditKey("2026-11-19", false),
                  parsed: parseStatsCreditKey("2026-11-19#carry"),
                  parsedPlain: parseStatsCreditKey("2026-11-19"),
                  split: splitCarryOverSeconds(660, 1200, 900),
                  splitMet: splitCarryOverSeconds(1200, 1200, 60),
                }));
            """
        )

        self.assertFalse(result["beforeMidnight"])
        self.assertTrue(result["justAfter"])
        self.assertFalse(result["disabled"])
        self.assertFalse(result["atGraceEnd"])
        self.assertEqual(result["boundaryLate"], "20 0:0")
        self.assertEqual(result["boundaryInWindow"], "19 1:0")
        self.assertEqual(result["boundaryInWindowOff"], "20 0:0")
        self.assertEqual(result["key"], "2026-11-19#carry")
        self.assertEqual(result["plainKey"], "2026-11-19")
        self.assertEqual(result["parsed"], {"date": "2026-11-19", "carryOver": True})
        self.assertEqual(result["parsedPlain"], {"date": "2026-11-19", "carryOver": False})
        self.assertEqual(result["split"], {"carried": 540, "remaining": 360})
        self.assertEqual(result["splitMet"], {"carried": 0, "remaining": 60})


if __name__ == "__main__":
    unittest.main()
