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
} = {}) {
  if (carryOverActive && yesterdaySeconds < thresholdSeconds) {
    const { carried, remaining } = splitCarryOverSeconds(yesterdaySeconds, thresholdSeconds, newSeconds);
    return remaining > 0
      ? { seconds: todaySeconds + remaining, finishingYesterday: false }
      : { seconds: yesterdaySeconds + carried, finishingYesterday: true };
  }
  return { seconds: todaySeconds + newSeconds, finishingYesterday: false };
}
