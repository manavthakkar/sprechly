// Writes a day's bucket from the server into the loaded summary, so the header
// and Stats agree without a refetch. For days other than today: the previous
// day's carried time, and its own time logged after midnight. A summary loaded
// before midnight still calls that day "today", so it is matched by date.
// `addedSeconds` is what the log added to the overall total.
export function applyDayBucketToStatsSummary(summary, bucket, { addedSeconds = 0, yesterdayKey = "" } = {}) {
  const date = String(bucket?.date || "");
  if (!summary || typeof summary !== "object" || !date) {
    return;
  }

  const speakingSeconds = Math.max(0, Math.round(Number(bucket.speaking_seconds) || 0));
  const sessionCount = Math.max(0, Math.round(Number(bucket.session_count) || 0));
  if (!summary.relative_days || typeof summary.relative_days !== "object") {
    summary.relative_days = {};
  }
  for (const key of ["yesterday", "today"]) {
    const day = summary.relative_days[key];
    if (day?.date === date) {
      summary.relative_days[key] = { ...day, speaking_seconds: speakingSeconds, session_count: sessionCount };
    }
  }
  if (date === yesterdayKey && summary.relative_days.yesterday?.date !== date) {
    summary.relative_days.yesterday = {
      date,
      speaking_seconds: speakingSeconds,
      session_count: sessionCount,
      is_today: false,
    };
  }
  if (Array.isArray(summary.periods?.week?.days)) {
    summary.periods.week.days = summary.periods.week.days.map((day) => (
      day?.date === date ? { ...day, speaking_seconds: speakingSeconds, session_count: sessionCount } : day
    ));
  }
  summary.total_speaking_seconds = Math.max(0, Math.round(Number(summary.total_speaking_seconds) || 0))
    + Math.max(0, Math.round(Number(addedSeconds) || 0));
}
