import { splitCarryOverSeconds } from "./carry-over.js";

// What the header shows. During the window, an unmet goal for yesterday stays
// on screen between lines and after they are logged; today's progress shows
// once new practice passes it.
export function dailyGoalHeaderProgress({
  todaySeconds = 0,
  yesterdaySeconds = 0,
  thresholdSeconds = 0,
  newSeconds = 0,
  carryOverActive = false,
  carrySeconds = carryOverActive ? newSeconds : 0,
} = {}) {
  // Speech from before 01:00 is still eligible when the window closes.
  const { carried, remaining } = splitCarryOverSeconds(yesterdaySeconds, thresholdSeconds, carrySeconds);
  if (carryOverActive && yesterdaySeconds < thresholdSeconds && !remaining) {
    return { seconds: yesterdaySeconds + carried, finishingYesterday: true };
  }
  return { seconds: todaySeconds + (newSeconds - carried), finishingYesterday: false };
}
