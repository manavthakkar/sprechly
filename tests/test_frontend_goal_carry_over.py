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

    def test_delayed_log_cannot_double_or_roll_back_a_refreshed_summary(self):
        result = self.run_node_script(
            """
                const { applyDayBucketToStatsSummary } = await import("./static/js/stats/summary-bucket.js");
                const today = {date: "2026-11-19", speaking_seconds: 34, session_count: 1};
                const yesterday = {date: "2026-11-18", speaking_seconds: 600, session_count: 2};
                const keys = {todayKey: today.date, yesterdayKey: yesterday.date};
                const summary = {
                  relative_days: {today: {...today}, yesterday: {...yesterday}},
                  periods: {week: {days: [{...yesterday}, {...today}]}},
                  total_speaking_seconds: 634,
                };
                const apply = (bucket, addedSeconds) =>
                  applyDayBucketToStatsSummary(summary, bucket, {...keys, addedSeconds});
                apply(today, 34);
                apply(yesterday, 20);
                apply({...today, speaking_seconds: 12, session_count: 0}, 12);
                console.log(JSON.stringify(summary));
            """
        )
        self.assertEqual(result["total_speaking_seconds"], 634)
        self.assertEqual(result["relative_days"]["today"]["speaking_seconds"], 34)
        self.assertEqual(result["relative_days"]["today"]["session_count"], 1)
        self.assertEqual([day["speaking_seconds"] for day in result["periods"]["week"]["days"]], [600, 34])

    def test_first_log_after_midnight_moves_yesterday_and_credits_the_split_once(self):
        result = self.run_node_script(
            """
                const { applyDayBucketToStatsSummary } = await import("./static/js/stats/summary-bucket.js");
                const keys = {todayKey: "2026-11-19", yesterdayKey: "2026-11-18"};
                const prior = {date: keys.yesterdayKey, speaking_seconds: 580, session_count: 1, is_today: true};
                const summary = {
                  relative_days: {today: {...prior}},
                  periods: {week: {days: [prior, {date: keys.todayKey, speaking_seconds: 0, session_count: 0}]}},
                  total_speaking_seconds: 580,
                };
                for (let i = 0; i < 2; i++) {
                  applyDayBucketToStatsSummary(summary, {date: keys.yesterdayKey, speaking_seconds: 600, session_count: 2},
                    {...keys, addedSeconds: 20});
                  applyDayBucketToStatsSummary(summary, {date: keys.todayKey, speaking_seconds: 10, session_count: 0},
                    {...keys, addedSeconds: 10});
                }
                console.log(JSON.stringify(summary));
            """
        )
        self.assertEqual(result["total_speaking_seconds"], 610)
        self.assertEqual(result["relative_days"]["yesterday"]["session_count"], 2)
        self.assertEqual(result["relative_days"]["today"]["speaking_seconds"], 10)
        self.assertEqual([day["is_today"] for day in result["periods"]["week"]["days"]], [False, True])

    def test_earlier_days_bucket_updates_a_summary_loaded_before_midnight(self):
        result = self.run_node_script(
            """
                const { applyDayBucketToStatsSummary } = await import("./static/js/stats/summary-bucket.js");
                const { dailyGoalHeaderProgress } = await import("./static/js/stats/goal-header.js");
                const bucket = { date: "2026-11-18", speaking_seconds: 660, session_count: 2 };
                // Loaded on the 18th, so that day is still called "today".
                const stale = {
                  relative_days: { today: { date: "2026-11-18", speaking_seconds: 540, session_count: 2, is_today: true } },
                  periods: { week: { days: [
                    { date: "2026-11-17", speaking_seconds: 30, session_count: 1 },
                    { date: "2026-11-18", speaking_seconds: 540, session_count: 2 },
                  ] } },
                  total_speaking_seconds: 1000,
                };
                applyDayBucketToStatsSummary(stale, bucket, { addedSeconds: 120, yesterdayKey: "2026-11-18" });
                const unknown = { total_speaking_seconds: 5 };
                applyDayBucketToStatsSummary(unknown, bucket, { addedSeconds: 1, yesterdayKey: "2026-11-18" });
                const older = { relative_days: { yesterday: { date: "2026-11-18", speaking_seconds: 7 } } };
                applyDayBucketToStatsSummary(older, { date: "2026-11-10", speaking_seconds: 9 }, {
                  yesterdayKey: "2026-11-18",
                });
                applyDayBucketToStatsSummary(null, bucket);
                console.log(JSON.stringify({
                  stale,
                  unknown,
                  older,
                  header: dailyGoalHeaderProgress({
                    todaySeconds: 20,
                    yesterdaySeconds: stale.relative_days.yesterday.speaking_seconds,
                    thresholdSeconds: 600,
                    carryOverActive: true,
                  }),
                }));
            """
        )

        self.assertEqual(result["stale"]["relative_days"]["today"]["speaking_seconds"], 660)
        self.assertEqual(result["stale"]["relative_days"]["yesterday"]["speaking_seconds"], 660)
        self.assertEqual(
            [day["speaking_seconds"] for day in result["stale"]["periods"]["week"]["days"]], [30, 660]
        )
        self.assertEqual(result["stale"]["total_speaking_seconds"], 1120)
        self.assertEqual(result["unknown"]["relative_days"]["yesterday"]["speaking_seconds"], 660)
        self.assertEqual(result["older"]["relative_days"]["yesterday"]["speaking_seconds"], 7)
        # The met goal no longer hides today's progress.
        self.assertEqual(result["header"], {"seconds": 20, "finishingYesterday": False})

    def test_repeat_goal_and_logs_exclude_only_listening_intervals(self):
        result = self.run_node_script(
            """
                import { createPracticePlaybackController } from "./static/js/practice/playback.js";
                let now = 0, finish;
                const logs = [];
                const state = { audio: { duration: 5 }, activeLoopId: 1, listeningModeEnabled: false };
                const player = createPracticePlaybackController({
                  state,
                  refs: { rateInput: { value: 1 }, pauseInput: { value: 0 } },
                  windowRef: {
                    performance: { now: () => now },
                    setTimeout(callback) { finish = callback; return 1; }, clearTimeout() {},
                  },
                  callbacks: { logSpeakingWindow: seconds => logs.push(seconds) },
                });
                const turn = () => player.runRepeatWindowForLine(0, {}, 1, "", { recordTurn: false });
                const toggleAfter = ms => {
                  now += ms;
                  player.setListeningMode(!state.listeningModeEnabled);
                };
                const first = turn();
                toggleAfter(2000);
                now += 3000;
                const frozen = player.repeatSpeakingSeconds();
                finish();
                await first;
                const second = turn();
                toggleAfter(1000);
                toggleAfter(1500);
                toggleAfter(1000);
                now += 2000;
                const capped = player.repeatSpeakingSeconds();
                finish();
                await second;
                player.setListeningMode(true);
                const listen = turn();
                now += 5000;
                finish();
                await listen;
                const partial = turn();
                toggleAfter(2000);
                toggleAfter(1000);
                const skipped = player.partialSpeakingSecondsForRepeatWindow(player.clearRepeatWindowWait());
                await partial;
                console.log(JSON.stringify({ logs, frozen, capped, skipped }));
            """
        )
        self.assertEqual(result, {"logs": [2, 3], "frozen": 2, "capped": 3, "skipped": 1})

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
