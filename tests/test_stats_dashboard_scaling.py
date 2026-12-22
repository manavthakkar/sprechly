import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class StatsDashboardScalingTests(unittest.TestCase):
    def run_node_cases(self, script, cases):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend stats module")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")

            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script, json.dumps(cases)],
                cwd=temp_root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_heatmap_waits_for_today_to_be_visible_and_pulses_once(self):
        result = self.run_node_cases(
            """
                import { createStatsDashboardController } from "./static/js/stats/dashboard.js";
                let observe, watching = false, pulses = 0;
                globalThis.IntersectionObserver = class {
                  constructor(callback) { observe = callback; }
                  observe() { watching = true; }
                  unobserve() { watching = false; }
                  disconnect() { watching = false; }
                };
                const makeCell = () => ({
                  isConnected: true, dataset: {}, classList: { contains: () => true }, animate() { pulses++; },
                });
                let cell = makeCell();
                const state = { activeTab: "stats", statsPulseToday: true };
                const statsHeatmap = { querySelectorAll: () => [cell] };
                const dashboard = createStatsDashboardController({
                  state, refs: {statsHeatmap}, root: {},
                });
                dashboard.watchHeatmap();
                const counts = JSON.parse(process.argv[1]).map(intersectionRatio => {
                  if (watching) observe([{target: cell, intersectionRatio}]);
                  return pulses;
                });
                const showRebuilt = () => {
                  cell = makeCell();
                  dashboard.watchHeatmap();
                  observe([{target: cell, intersectionRatio: 1}]);
                  counts.push(pulses);
                };
                showRebuilt(); // A month change.
                cell.dataset.goalDate = state.goalFillDate = "2026-12-22";
                observe([{target: cell, intersectionRatio: 1}]);
                counts.push(pulses); // Reaching the goal still pulses and fills.
                state.statsPulseToday = true; // The next visit.
                showRebuilt();
                console.log(JSON.stringify(counts));
            """,
            [0, 0.3, 1, 0, 1],
        )
        self.assertEqual(result, [0, 0, 1, 1, 1, 1, 3, 4])

    def run_visual_peak_cases(self, cases):
        return self.run_node_cases(
            """
                import { robustStatsVisualPeak } from "./static/js/stats/dashboard.js";

                const cases = JSON.parse(process.argv[1]);
                const results = cases.map((testCase) => (
                  robustStatsVisualPeak(testCase.values, testCase.options)
                ));
                console.log(JSON.stringify(results));
            """,
            cases,
        )

    def run_visual_ratio_cases(self, cases):
        return self.run_node_cases(
            """
                import { statsVisualRatio } from "./static/js/stats/dashboard.js";

                const cases = JSON.parse(process.argv[1]);
                const results = cases.map((testCase) => (
                  statsVisualRatio(testCase.seconds, testCase.scale)
                ));
                console.log(JSON.stringify(results));
            """,
            cases,
        )

    def run_axis_value_cases(self, cases):
        return self.run_node_cases(
            """
                import { statsSecondsAtVisualRatio } from "./static/js/stats/dashboard.js";

                const cases = JSON.parse(process.argv[1]);
                const results = cases.map((testCase) => (
                  statsSecondsAtVisualRatio(testCase.ratio, testCase.scale)
                ));
                console.log(JSON.stringify(results));
            """,
            cases,
        )

    def run_axis_label_cases(self, cases):
        return self.run_node_cases(
            """
                import { statsAxisLabels } from "./static/js/stats/dashboard.js";

                const cases = JSON.parse(process.argv[1]);
                const results = cases.map((testCase) => (
                  statsAxisLabels(testCase.scale, testCase.options).map((axisLabel) => axisLabel.label)
                ));
                console.log(JSON.stringify(results));
            """,
            cases,
        )

    def test_visual_peak_caps_single_large_outlier(self):
        normal_days = [15 * 60, 16 * 60, 17 * 60, 18 * 60] * 6

        results = self.run_visual_peak_cases([
            {"values": normal_days + [53 * 60]},
        ])

        self.assertEqual(results, [18 * 60])

    def test_visual_peak_caps_single_large_outlier_for_short_active_month(self):
        normal_days = [
            12 * 60,
            15 * 60,
            16 * 60,
            17 * 60,
            18 * 60,
            18 * 60,
            18 * 60,
            18 * 60,
            18 * 60,
        ]

        results = self.run_visual_peak_cases([
            {"values": normal_days + [53 * 60]},
        ])

        self.assertEqual(results, [18 * 60])

    def test_visual_peak_keeps_high_normal_days_below_outlier(self):
        common_days = [12 * 60] * 23

        results = self.run_visual_peak_cases([
            {"values": common_days + [20 * 60, 53 * 60]},
        ])

        self.assertEqual(results, [20 * 60])

    def test_visual_ratio_reserves_height_for_outlier(self):
        results = self.run_visual_ratio_cases([
            {"seconds": 18 * 60, "scale": {"peakSeconds": 18 * 60, "maxSeconds": 53 * 60}},
            {"seconds": 53 * 60, "scale": {"peakSeconds": 18 * 60, "maxSeconds": 53 * 60}},
        ])

        self.assertLess(results[0], results[1])
        self.assertAlmostEqual(results[0], 0.82)
        self.assertAlmostEqual(results[1], 1)

    def test_visual_ratio_separates_normal_range_and_outlier(self):
        results = self.run_visual_ratio_cases([
            {"seconds": 12 * 60, "scale": {"peakSeconds": 20 * 60, "maxSeconds": 53 * 60}},
            {"seconds": 20 * 60, "scale": {"peakSeconds": 20 * 60, "maxSeconds": 53 * 60}},
            {"seconds": 53 * 60, "scale": {"peakSeconds": 20 * 60, "maxSeconds": 53 * 60}},
        ])

        self.assertLess(results[0], results[1])
        self.assertLess(results[1], results[2])
        self.assertAlmostEqual(results[0], 0.492)
        self.assertAlmostEqual(results[1], 0.82)
        self.assertAlmostEqual(results[2], 1)

    def test_axis_values_match_outlier_visual_scale(self):
        results = self.run_axis_value_cases([
            {"ratio": 0.5, "scale": {"peakSeconds": 18 * 60, "maxSeconds": 53 * 60}},
            {"ratio": 0.82, "scale": {"peakSeconds": 18 * 60, "maxSeconds": 53 * 60}},
            {"ratio": 1, "scale": {"peakSeconds": 18 * 60, "maxSeconds": 53 * 60}},
        ])

        self.assertAlmostEqual(results[0], (0.5 / 0.82) * 18 * 60)
        self.assertAlmostEqual(results[1], 18 * 60)
        self.assertAlmostEqual(results[2], 53 * 60)

    def test_axis_labels_hide_rounded_duplicates(self):
        results = self.run_axis_label_cases([
            {"scale": {"peakSeconds": 20.6 * 60, "maxSeconds": 21.4 * 60}},
        ])

        self.assertEqual(results, [["21m", "", "13m", "6m"]])

    def test_axis_labels_round_large_scales_to_quarter_hours(self):
        results = self.run_axis_label_cases([
            {"scale": {"peakSeconds": 269 * 60, "maxSeconds": 269 * 60}},
        ])

        self.assertEqual(results, [["4h 30m", "3h 15m", "2h 15m", "1h 00m"]])

    def test_year_axis_labels_use_whole_hour_marks(self):
        results = self.run_axis_label_cases([
            {
                "scale": {"peakSeconds": 269 * 60, "maxSeconds": 269 * 60},
                "options": {"labelMode": "hours", "valueStepSeconds": 60 * 60},
            },
        ])

        self.assertEqual(results, [["4h", "3h", "2h", "1h"]])

    def test_axis_labels_preserve_sub_minute_scales(self):
        results = self.run_axis_label_cases([
            {"scale": {"peakSeconds": 10, "maxSeconds": 10}},
        ])

        self.assertEqual(results, [["10s", "8s", "5s", "3s"]])

    def test_month_axis_labels_prefer_five_minute_steps(self):
        results = self.run_axis_label_cases([
            {
                "scale": {"peakSeconds": 20.6 * 60, "maxSeconds": 21.4 * 60},
                "options": {"labelStepSeconds": 5 * 60, "valueStepSeconds": 5 * 60},
            },
        ])

        self.assertEqual(results, [["20m", "15m", "10m", "5m"]])

    def test_month_outlier_axis_uses_sparse_reference_labels(self):
        results = self.run_axis_label_cases([
            {
                "scale": {"peakSeconds": 18 * 60, "maxSeconds": 53 * 60},
                "options": {
                    "axisMode": "monthly",
                    "labelStepSeconds": 5 * 60,
                    "valueStepSeconds": 5 * 60,
                },
            },
        ])

        self.assertEqual(results, [["53m", "15m", "5m"]])

    def test_month_outlier_axis_keeps_small_normal_references(self):
        results = self.run_axis_label_cases([
            {
                "scale": {"peakSeconds": 4 * 60, "maxSeconds": 11 * 60},
                "options": {
                    "axisMode": "monthly",
                    "labelStepSeconds": 5 * 60,
                    "valueStepSeconds": 5 * 60,
                },
            },
        ])

        self.assertEqual(results, [["11m", "4m", "2m"]])

    def test_visual_peak_uses_true_max_for_small_samples(self):
        results = self.run_visual_peak_cases([
            {"values": [15 * 60, 18 * 60, 53 * 60]},
        ])

        self.assertEqual(results, [53 * 60])

    def test_visual_peak_ignores_zero_values_and_keeps_minimum_scale(self):
        results = self.run_visual_peak_cases([
            {"values": [0, 0, 0]},
            {"values": [0, 10 * 60, 0, 12 * 60, 30 * 60]},
        ])

        self.assertEqual(results, [1, 30 * 60])


if __name__ == "__main__":
    unittest.main()
