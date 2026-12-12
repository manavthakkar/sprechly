// A refresh or a later log can win the race with a reply. Apply only the
// difference from the count we already have for that date.
export function applyDayBucketToStatsSummary(summary, bucket, { addedSeconds = 0, todayKey = "", yesterdayKey = "" } = {}) {
  const date = String(bucket?.date || "");
  if (!summary || typeof summary !== "object" || !date) {
    return;
  }

  if (!summary.relative_days || typeof summary.relative_days !== "object") {
    summary.relative_days = {};
  }
  const relative = summary.relative_days;
  const week = Array.isArray(summary.periods?.week?.days) ? summary.periods.week.days : [];
  const previous = [relative.today, relative.yesterday].find(day => day?.date === date)
    || week.find(day => day?.date === date);
  const counts = {
    speaking_seconds: Math.max(0, Math.round(Number(bucket.speaking_seconds) || 0)),
    session_count: Math.max(0, Math.round(Number(bucket.session_count) || 0)),
  };
  if (previous && (counts.speaking_seconds < previous.speaking_seconds || counts.session_count < previous.session_count)) {
    return;
  }
  const delta = previous ? counts.speaking_seconds - previous.speaking_seconds : addedSeconds;
  summary.total_speaking_seconds = Math.max(0, Math.round(Number(summary.total_speaking_seconds) || 0))
    + Math.max(0, Math.round(Number(delta) || 0));

  // At midnight the loaded summary can still call yesterday "today".
  if (date === todayKey && relative.today?.date !== date) {
    if (relative.today?.date === yesterdayKey) {
      relative.yesterday = { ...relative.today, is_today: false };
    }
    relative.today = { date, is_today: true };
  }
  if (date === yesterdayKey && relative.yesterday?.date !== date) {
    relative.yesterday = { date, is_today: false };
  }
  for (const key of ["yesterday", "today"]) {
    if (relative[key]?.date === date) {
      relative[key] = { ...relative[key], ...counts };
    }
  }
  for (const day of week) {
    if (day.date === date) Object.assign(day, counts);
    if (date === todayKey) {
      day.is_today = day.date === todayKey;
      day.in_future = day.date > todayKey;
    }
  }
}
