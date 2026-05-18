import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendScrollSensitivityTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise frontend scroll sensitivity helpers")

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

    def test_sensitivity_values_are_clamped_and_stepped(self):
        result = self.run_node_script(
            """
                const {
                  formatSpeechScrollSensitivity,
                  normalizeSpeechScrollSensitivity,
                } = await import("./static/js/scroll-sensitivity.js");

                console.log(JSON.stringify({
                  tooLow: normalizeSpeechScrollSensitivity(3),
                  rounded: normalizeSpeechScrollSensitivity(72),
                  tooHigh: normalizeSpeechScrollSensitivity(250),
                  fallback: normalizeSpeechScrollSensitivity("not a number"),
                  formatted: formatSpeechScrollSensitivity(72),
                }));
            """
        )

        self.assertEqual(
            result,
            {
                "tooLow": 5,
                "rounded": 70,
                "tooHigh": 125,
                "fallback": 100,
                "formatted": "70%",
            },
        )

    def test_scaled_wheel_scrolls_nearest_scrollable_container(self):
        result = self.run_node_script(
            """
                const {
                  applyScaledWheelScroll,
                } = await import("./static/js/scroll-sensitivity.js");

                globalThis.getComputedStyle = (element) => element.style;

                function makeElement({
                  parentElement = null,
                  scrollHeight = 1000,
                  clientHeight = 200,
                  scrollTop = 0,
                  overflowY = "auto",
                } = {}) {
                  return {
                    nodeType: 1,
                    parentElement,
                    scrollHeight,
                    clientHeight,
                    scrollTop,
                    scrollWidth: 0,
                    clientWidth: 0,
                    scrollLeft: 0,
                    style: { overflowX: "hidden", overflowY },
                    contains(element) {
                      let current = element;
                      while (current) {
                        if (current === this) {
                          return true;
                        }
                        current = current.parentElement;
                      }
                      return false;
                    },
                  };
                }

                const root = makeElement({ scrollHeight: 600, clientHeight: 200 });
                const child = makeElement({ parentElement: root, scrollHeight: 1000, clientHeight: 200 });

                let prevented = false;
                const applied = applyScaledWheelScroll({
                  target: child,
                  deltaX: 0,
                  deltaY: 100,
                  deltaMode: 0,
                  preventDefault() {
                    prevented = true;
                  },
                }, root, 50);
                const childScrollTopAfterScaledWheel = child.scrollTop;

                let defaultPrevented = false;
                const defaultApplied = applyScaledWheelScroll({
                  target: child,
                  deltaX: 0,
                  deltaY: 100,
                  deltaMode: 0,
                  preventDefault() {
                    defaultPrevented = true;
                  },
                }, root, 100);

                child.scrollTop = 800;
                root.scrollTop = 0;
                let parentPrevented = false;
                const parentApplied = applyScaledWheelScroll({
                  target: child,
                  deltaX: 0,
                  deltaY: 100,
                  deltaMode: 0,
                  preventDefault() {
                    parentPrevented = true;
                  },
                }, root, 50);

                console.log(JSON.stringify({
                  applied,
                  childScrollTop: childScrollTopAfterScaledWheel,
                  prevented,
                  defaultApplied,
                  defaultPrevented,
                  parentApplied,
                  parentScrollTop: root.scrollTop,
                  parentPrevented,
                }));
            """
        )

        self.assertEqual(
            result,
            {
                "applied": True,
                "childScrollTop": 50,
                "prevented": True,
                "defaultApplied": False,
                "defaultPrevented": False,
                "parentApplied": True,
                "parentScrollTop": 50,
                "parentPrevented": True,
            },
        )


if __name__ == "__main__":
    unittest.main()
