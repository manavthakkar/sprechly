// Late-night carry-over: with the setting on, practice in the first hour
// after local midnight finishes the previous day's goal before it counts
// for the new day. The server does the split; these helpers only decide
// which practice time is eligible.

// The window closes at this local hour (01:00), built from the calendar
// so a clock change at midnight does not shift it.
export const GOAL_CARRY_OVER_END_HOUR = 1;

const CARRY_KEY_SUFFIX = "#carry";

function localMidnightMs(wallMs) {
  const date = new Date(wallMs);
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

function carryOverWindowEndMs(wallMs) {
  const date = new Date(wallMs);
  return new Date(date.getFullYear(), date.getMonth(), date.getDate(), GOAL_CARRY_OVER_END_HOUR).getTime();
}

export function nextLocalMidnightMs(wallMs) {
  const date = new Date(wallMs);
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + 1).getTime();
}

export function carryOverWindowActiveAt(wallMs, enabled) {
  if (!enabled) {
    return false;
  }
  const ms = Number(wallMs);
  return ms >= localMidnightMs(ms) && ms < carryOverWindowEndMs(ms);
}

// The next moment practice time must be split at: local midnight, or the
// end of today's grace window while it is still ahead.
export function nextStatsCreditBoundaryMs(wallMs, enabled) {
  const midnightMs = nextLocalMidnightMs(wallMs);
  if (!enabled) {
    return midnightMs;
  }
  const windowEndMs = carryOverWindowEndMs(wallMs);
  return windowEndMs > wallMs ? Math.min(windowEndMs, midnightMs) : midnightMs;
}

export function statsCreditKey(dateKey, carryOver) {
  return carryOver ? `${dateKey}${CARRY_KEY_SUFFIX}` : String(dateKey);
}

export function parseStatsCreditKey(key) {
  const value = String(key || "");
  if (value.endsWith(CARRY_KEY_SUFFIX)) {
    return { date: value.slice(0, -CARRY_KEY_SUFFIX.length), carryOver: true };
  }
  return { date: value, carryOver: false };
}

// Splits seconds the way the server will: the previous day takes only
// what it still needs to reach the goal. Returns { carried, remaining }.
export function splitCarryOverSeconds(previousSeconds, thresholdSeconds, speakingSeconds) {
  const speaking = Math.max(0, Number(speakingSeconds) || 0);
  const missing = Math.max(0, (Number(thresholdSeconds) || 0) - Math.max(0, Number(previousSeconds) || 0));
  const carried = Math.min(speaking, missing);
  return { carried, remaining: speaking - carried };
}
