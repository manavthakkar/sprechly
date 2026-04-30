import {
  STATS_MIN_YEAR,
  currentCalendarMonth,
  currentCalendarYear,
  emptyStatsSummary,
} from "../state.js";

function defaultNormalizeUiText(text) {
  if (!text) {
    return "";
  }

  return String(text)
    .trim()
    .replace(/\.{3,}$/u, "")
    .replace(/\.$/u, "");
}

export function formatDurationStat(seconds) {
  const totalSeconds = Math.max(0, Math.round(seconds));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const remainder = totalSeconds % 60;

  if (hours > 0) {
    return `${hours}h ${String(minutes).padStart(2, "0")}m`;
  }

  if (minutes > 0) {
    return `${minutes}m ${String(remainder).padStart(2, "0")}s`;
  }

  return totalSeconds > 0 ? `${totalSeconds}s` : "0m";
}

export function statsDateKey(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function statsDateFromKey(value) {
  return new Date(`${value}T12:00:00`);
}

export function normalizeStatsSummary(summary, {
  selectedYearFallback = currentCalendarYear(),
} = {}) {
  const selectedYear = Number(summary?.selected_year) || selectedYearFallback || currentCalendarYear();
  const base = emptyStatsSummary(selectedYear);
  const periods = summary?.periods || {};
  const week = periods.week || {};
  const month = periods.month || {};
  const year = periods.year || {};
  const streaks = summary?.streaks || {};
  const heatmap = summary?.heatmap || {};
  const relativeDays = summary?.relative_days || {};
  const availableYears = Array.isArray(summary?.available_years) && summary.available_years.length
    ? [...new Set(summary.available_years.map((value) => Number(value)).filter(Number.isFinite))].sort((left, right) => right - left)
    : [selectedYear];

  return {
    ...base,
    ...summary,
    selected_year: selectedYear,
    available_years: availableYears,
    total_speaking_seconds: Number(summary?.total_speaking_seconds) || 0,
    total_sessions: Number(summary?.total_sessions) || 0,
    active_days: Number(summary?.active_days) || 0,
    relative_days: {
      today: {
        ...base.relative_days.today,
        ...(relativeDays.today || {}),
        speaking_seconds: Number(relativeDays?.today?.speaking_seconds) || 0,
        session_count: Number(relativeDays?.today?.session_count) || 0,
        date: String(relativeDays?.today?.date || ""),
        is_today: true,
      },
      yesterday: {
        ...base.relative_days.yesterday,
        ...(relativeDays.yesterday || {}),
        speaking_seconds: Number(relativeDays?.yesterday?.speaking_seconds) || 0,
        session_count: Number(relativeDays?.yesterday?.session_count) || 0,
        date: String(relativeDays?.yesterday?.date || ""),
        is_today: false,
      },
    },
    streaks: {
      ...base.streaks,
      threshold_seconds: Number(streaks.threshold_seconds) || base.streaks.threshold_seconds,
      current_days: Number(streaks.current_days) || 0,
      longest_days: Number(streaks.longest_days) || 0,
    },
    periods: {
      week: {
        ...base.periods.week,
        ...week,
        speaking_seconds: Number(week.speaking_seconds) || 0,
        active_days: Number(week.active_days) || 0,
        session_count: Number(week.session_count) || 0,
        days: Array.isArray(week.days) ? week.days : [],
      },
      month: {
        ...base.periods.month,
        ...month,
        year: Number(month.year) || base.periods.month.year,
        month: Number(month.month) || base.periods.month.month,
        speaking_seconds: Number(month.speaking_seconds) || 0,
        active_days: Number(month.active_days) || 0,
        session_count: Number(month.session_count) || 0,
        days: Array.isArray(month.days) ? month.days : [],
      },
      year: {
        ...base.periods.year,
        ...year,
        year: Number(year.year) || selectedYear,
        speaking_seconds: Number(year.speaking_seconds) || 0,
        active_days: Number(year.active_days) || 0,
        session_count: Number(year.session_count) || 0,
        months: Array.isArray(year.months) ? year.months : [],
      },
    },
    heatmap: {
      ...base.heatmap,
      ...heatmap,
      year: Number(heatmap.year) || selectedYear,
      week_count: Number(heatmap.week_count) || base.heatmap.week_count,
      month_labels: Array.isArray(heatmap.month_labels) ? heatmap.month_labels : [],
      days: Array.isArray(heatmap.days) ? heatmap.days : [],
    },
    updated_at: String(summary?.updated_at || ""),
  };
}

export function normalizeStatsMonthValue(value, fallback = currentCalendarMonth()) {
  const month = Number(value);
  if (!Number.isFinite(month)) {
    return fallback;
  }
  return Math.min(12, Math.max(1, Math.trunc(month)));
}

export function normalizeStatsMonthSelection(year = currentCalendarYear(), month = currentCalendarMonth()) {
  let targetYear = Number(year) || currentCalendarYear();
  let targetMonth = normalizeStatsMonthValue(month, currentCalendarMonth());

  if (targetYear < STATS_MIN_YEAR) {
    targetYear = STATS_MIN_YEAR;
    targetMonth = 1;
  }

  if (targetYear === currentCalendarYear() && targetMonth > currentCalendarMonth()) {
    targetMonth = currentCalendarMonth();
  }

  return { year: targetYear, month: targetMonth };
}

export function shiftStatsMonthSelection(year, month, delta) {
  const selection = normalizeStatsMonthSelection(year, month);
  const shifted = new Date(selection.year, selection.month - 1 + Number(delta || 0), 1);
  return normalizeStatsMonthSelection(shifted.getFullYear(), shifted.getMonth() + 1);
}

export function canAdvanceStatsMonth(year = currentCalendarYear(), month = currentCalendarMonth()) {
  const selection = normalizeStatsMonthSelection(year, month);
  return selection.year < currentCalendarYear()
    || (selection.year === currentCalendarYear() && selection.month < currentCalendarMonth());
}

export function canRetreatStatsMonth(year = currentCalendarYear(), month = currentCalendarMonth()) {
  const selection = normalizeStatsMonthSelection(year, month);
  return selection.year > STATS_MIN_YEAR
    || (selection.year === STATS_MIN_YEAR && selection.month > 1);
}

function formatStatsUpdatedAt(value) {
  if (!value) {
    return "No stats yet";
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "Stats updated";
  }

  return `Updated ${new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(parsed)}`;
}

function formatStatsDateLabel(dateKey) {
  const parsed = statsDateFromKey(dateKey);
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(parsed);
}

function formatStatsRange(startDateKey, endDateKey) {
  if (!startDateKey || !endDateKey) {
    return "";
  }

  const start = statsDateFromKey(startDateKey);
  const end = statsDateFromKey(endDateKey);
  const sameMonth = start.getMonth() === end.getMonth() && start.getFullYear() === end.getFullYear();
  const startLabel = new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(start);
  const endLabel = new Intl.DateTimeFormat(undefined, sameMonth ? {
    day: "numeric",
  } : {
    month: "short",
    day: "numeric",
  }).format(end);
  return `${startLabel} - ${endLabel}`;
}

function formatStatsMonthName(year, month) {
  const parsed = new Date(Number(year) || currentCalendarYear(), Math.max(0, Number(month) - 1), 1);
  if (Number.isNaN(parsed.getTime())) {
    return "Month";
  }

  return new Intl.DateTimeFormat(undefined, {
    month: "long",
  }).format(parsed);
}

function statsBarIntensity(speakingSeconds, peakSeconds) {
  if (speakingSeconds <= 0) {
    return 0;
  }

  return Math.min(4, Math.max(1, Math.ceil((speakingSeconds / Math.max(peakSeconds, 1)) * 4)));
}

export function createStatsDashboardController({
  state,
  api,
  refs = {},
  normalizeUiText = defaultNormalizeUiText,
  root = document,
} = {}) {
  const {
    statsUpdatedAt,
    statsError,
    statsEmpty,
    statsYearSelect,
    totalSpeakingValue,
    todaySpeakingValue,
    yesterdaySpeakingValue,
    weeklySpeakingValue,
    monthlySpeakingValue,
    yearlySpeakingValue,
    todayPeriodMeta,
    yesterdayPeriodMeta,
    monthlyChartLabel,
    yearlyChartLabel,
    currentStreakValue,
    longestStreakValue,
    weeklyPeriodMeta,
    monthlyPeriodMeta,
    yearlyPeriodMeta,
    statsPreviousMonthButton,
    statsNextMonthButton,
    heatmapSubtitle,
    monthlyBarChart,
    yearlyBarChart,
    statsHeatmapMonthLabels,
    statsHeatmap,
  } = refs;
  let eventsBound = false;

  function normalizeMonthSelection(year = state.statsSelectedYear, month = state.statsSelectedMonth) {
    return normalizeStatsMonthSelection(year, month);
  }

  function canAdvanceMonth(year = state.statsSelectedYear, month = state.statsSelectedMonth) {
    return canAdvanceStatsMonth(year, month);
  }

  function canRetreatMonth(year = state.statsSelectedYear, month = state.statsSelectedMonth) {
    return canRetreatStatsMonth(year, month);
  }

  function setError(message = "") {
    state.statsError = normalizeUiText(message);
    statsError.textContent = state.statsError;
    statsError.classList.toggle("hidden", !state.statsError);
  }

  function populateYearOptions(summary) {
    const years = Array.isArray(summary.available_years) && summary.available_years.length
      ? summary.available_years.filter((value) => Number(value) >= STATS_MIN_YEAR)
      : [];
    if (!years.length) {
      years.push(Math.max(Number(summary.selected_year) || currentCalendarYear(), STATS_MIN_YEAR));
    }
    statsYearSelect.innerHTML = "";

    for (const year of years) {
      const option = root.createElement("option");
      option.value = String(year);
      option.textContent = String(year);
      statsYearSelect.append(option);
    }

    statsYearSelect.value = String(summary.selected_year);
  }

  function syncSelectionFromSummary(summary = state.statsSummary) {
    const monthPeriod = summary?.periods?.month || {};
    const selection = normalizeMonthSelection(
      Number(monthPeriod.year) || Number(summary?.selected_year) || currentCalendarYear(),
      monthPeriod.month,
    );
    state.statsSelectedYear = selection.year;
    state.statsSelectedMonth = selection.month;
    return selection;
  }

  function syncMonthNavigation(selection = normalizeMonthSelection()) {
    if (statsYearSelect instanceof HTMLSelectElement) {
      const targetValue = String(selection.year);
      if (!Array.from(statsYearSelect.options).some((option) => option.value === targetValue)) {
        const option = root.createElement("option");
        option.value = targetValue;
        option.textContent = targetValue;
        statsYearSelect.append(option);
        const sortedYears = Array.from(statsYearSelect.options)
          .map((optionNode) => Number(optionNode.value))
          .filter(Number.isFinite)
          .sort((left, right) => right - left);
        statsYearSelect.innerHTML = "";
        for (const yearValue of sortedYears) {
          const sortedOption = root.createElement("option");
          sortedOption.value = String(yearValue);
          sortedOption.textContent = String(yearValue);
          statsYearSelect.append(sortedOption);
        }
      }
      statsYearSelect.value = targetValue;
    }

    if (statsPreviousMonthButton instanceof HTMLButtonElement) {
      statsPreviousMonthButton.disabled = !canRetreatMonth(selection.year, selection.month);
    }
    if (statsNextMonthButton instanceof HTMLButtonElement) {
      statsNextMonthButton.disabled = !canAdvanceMonth(selection.year, selection.month);
    }
  }

  function renderBarChart(container, items, {
    compact = false,
    labelStep = 1,
    alwaysShowLast = true,
  } = {}) {
    container.innerHTML = "";
    container.style.setProperty("--bar-count", String(Math.max(items.length, 1)));
    const peakSeconds = Math.max(1, ...items.map((item) => Number(item.speaking_seconds) || 0));

    for (let index = 0; index < items.length; index += 1) {
      const item = items[index];
      const speakingSeconds = Number(item.speaking_seconds) || 0;
      const bar = root.createElement("div");
      bar.className = `stats-bar${compact ? " stats-bar-compact" : ""}`;
      if (item.in_future) {
        bar.classList.add("stats-bar-future");
      }
      if (item.is_today || item.is_current_month) {
        bar.classList.add("stats-bar-current");
      }

      const track = root.createElement("div");
      track.className = "stats-bar-track";

      const fill = root.createElement("div");
      fill.className = `stats-bar-fill stats-bar-fill-level-${statsBarIntensity(speakingSeconds, peakSeconds)}`;
      fill.style.height = `${speakingSeconds <= 0 ? 6 : Math.max(6, (speakingSeconds / peakSeconds) * 100)}%`;
      track.append(fill);

      const label = root.createElement("span");
      label.className = "stats-bar-label";
      const shouldShowLabel = !compact || index % labelStep === 0 || (alwaysShowLast && index === items.length - 1);
      label.textContent = shouldShowLabel ? String(item.short_label || item.label || "") : "";

      bar.title = `${item.label || item.short_label || ""} • ${formatDurationStat(speakingSeconds)} speaking`;
      bar.setAttribute(
        "aria-label",
        `${item.label || item.short_label || ""}: ${formatDurationStat(speakingSeconds)} speaking`,
      );

      bar.append(track, label);
      container.append(bar);
    }
  }

  function renderHeatmap(heatmap) {
    statsHeatmap.innerHTML = "";
    statsHeatmapMonthLabels.innerHTML = "";

    const weekCount = Math.max(1, Number(heatmap.week_count) || 1);
    statsHeatmap.style.setProperty("--week-count", String(weekCount));
    statsHeatmapMonthLabels.style.setProperty("--week-count", String(weekCount));

    const inYearDays = heatmap.days.filter((day) => day.in_year);
    const peakSeconds = Math.max(1, ...inYearDays.map((day) => Number(day.speaking_seconds) || 0));

    for (const month of heatmap.month_labels) {
      const label = root.createElement("span");
      label.textContent = month.label;
      label.style.gridColumn = `${Number(month.week_index) + 1}`;
      statsHeatmapMonthLabels.append(label);
    }

    for (const day of heatmap.days) {
      const speakingSeconds = Number(day.speaking_seconds) || 0;
      const cell = root.createElement("div");
      cell.className = `stats-day stats-day-level-${statsBarIntensity(speakingSeconds, peakSeconds)}`;
      cell.style.gridColumn = `${Number(day.week_index) + 1}`;
      cell.style.gridRow = `${Number(day.weekday_index) + 1}`;

      if (!day.in_year) {
        cell.classList.add("stats-day-outside");
      }
      if (day.qualifies_for_streak) {
        cell.classList.add("stats-day-streak");
      }
      if (day.is_today) {
        cell.classList.add("stats-day-today");
      }

      if (day.in_year) {
        cell.title = `${formatStatsDateLabel(day.date)} • ${formatDurationStat(speakingSeconds)} speaking`;
        cell.setAttribute(
          "aria-label",
          `${formatStatsDateLabel(day.date)}: ${formatDurationStat(speakingSeconds)} speaking`,
        );
      } else {
        cell.setAttribute("aria-hidden", "true");
      }

      statsHeatmap.append(cell);
    }
  }

  function renderSummary() {
    const summary = state.statsSummary;
    const week = summary.periods.week;
    const month = summary.periods.month;
    const year = summary.periods.year;
    const todayBucket = summary.relative_days.today || week.days.find((day) => day.is_today) || null;
    const yesterdayBucket = summary.relative_days.yesterday || null;
    const todaySpeakingSeconds = Number(todayBucket?.speaking_seconds) || 0;
    const yesterdaySpeakingSeconds = Number(yesterdayBucket?.speaking_seconds) || 0;

    syncSelectionFromSummary(summary);
    populateYearOptions(summary);
    syncMonthNavigation({ year: month.year, month: month.month });

    totalSpeakingValue.textContent = formatDurationStat(summary.total_speaking_seconds);
    todaySpeakingValue.textContent = formatDurationStat(todaySpeakingSeconds);
    yesterdaySpeakingValue.textContent = formatDurationStat(yesterdaySpeakingSeconds);
    weeklySpeakingValue.textContent = formatDurationStat(week.speaking_seconds);
    monthlySpeakingValue.textContent = formatDurationStat(month.speaking_seconds);
    yearlySpeakingValue.textContent = formatDurationStat(year.speaking_seconds);
    monthlyChartLabel.textContent = formatStatsMonthName(month.year, month.month);
    yearlyChartLabel.textContent = String(year.year || summary.selected_year);
    currentStreakValue.textContent = `${summary.streaks.current_days} day${summary.streaks.current_days === 1 ? "" : "s"}`;
    longestStreakValue.textContent = `${summary.streaks.longest_days} day${summary.streaks.longest_days === 1 ? "" : "s"}`;

    todayPeriodMeta.textContent = todayBucket?.date
      ? `${formatStatsDateLabel(todayBucket.date)}${todaySpeakingSeconds > 0 ? ` • ${todayBucket.session_count} session${todayBucket.session_count === 1 ? "" : "s"}` : ""}`
      : "Today";
    yesterdayPeriodMeta.textContent = yesterdayBucket?.date
      ? `${formatStatsDateLabel(yesterdayBucket.date)}${yesterdaySpeakingSeconds > 0 ? ` • ${yesterdayBucket.session_count} session${yesterdayBucket.session_count === 1 ? "" : "s"}` : ""}`
      : "Yesterday";
    weeklyPeriodMeta.textContent = formatStatsRange(week.start_date, week.end_date) || "Calendar week";
    monthlyPeriodMeta.textContent = `${month.year || currentCalendarYear()}${month.active_days ? ` • ${month.active_days} active days` : ""}`;
    yearlyPeriodMeta.textContent = year.active_days ? `${year.active_days} active days` : "Calendar year";

    const hasStats = summary.total_speaking_seconds > 0;
    statsUpdatedAt.textContent = hasStats ? formatStatsUpdatedAt(summary.updated_at) : "No stats yet";
    heatmapSubtitle.textContent = hasStats
      ? `${summary.selected_year} at a glance with ${year.active_days} active days and ${formatDurationStat(year.speaking_seconds)} of speaking.`
      : `GitHub-style daily activity view for ${summary.selected_year}.`;
    statsEmpty.hidden = hasStats;

    renderBarChart(monthlyBarChart, month.days, {
      labelStep: month.days.length > 28 ? 6 : 5,
    });
    renderBarChart(yearlyBarChart, year.months);
    renderHeatmap(summary.heatmap);
  }

  async function shiftVisibleMonth(delta) {
    const direction = Number(delta) || 0;
    if (!direction) {
      return;
    }
    if (direction < 0 && !canRetreatMonth()) {
      return;
    }
    if (direction > 0 && !canAdvanceMonth()) {
      return;
    }

    const selection = shiftStatsMonthSelection(state.statsSelectedYear, state.statsSelectedMonth, direction);
    await refreshSummary({ year: selection.year, month: selection.month });
  }

  async function refreshSummary({
    silent = false,
    year = state.statsSelectedYear,
    month = state.statsSelectedMonth,
  } = {}) {
    const requestId = ++state.statsRequestId;
    const selection = normalizeMonthSelection(year, month);
    state.statsSelectedYear = selection.year;
    state.statsSelectedMonth = selection.month;
    syncMonthNavigation(selection);

    if (!silent) {
      statsUpdatedAt.textContent = "Loading stats...";
    }

    try {
      const today = statsDateKey();
      const summary = await api.getStatsSummary({
        year: selection.year,
        month: selection.month,
        today,
      });
      if (requestId !== state.statsRequestId) {
        return;
      }

      state.statsSummary = normalizeStatsSummary(summary, {
        selectedYearFallback: state.statsSelectedYear,
      });
      syncSelectionFromSummary(state.statsSummary);
      state.statsNeedsRefresh = false;
      setError("");
    } catch (error) {
      if (requestId !== state.statsRequestId) {
        return;
      }
      syncSelectionFromSummary(state.statsSummary);
      setError(error?.message || "Could not load stats.");
    }

    renderSummary();
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    statsYearSelect.addEventListener("change", async () => {
      const selection = normalizeMonthSelection(
        Number(statsYearSelect.value) || currentCalendarYear(),
        state.statsSelectedMonth,
      );
      await refreshSummary({ year: selection.year, month: selection.month });
    });
    if (statsPreviousMonthButton instanceof HTMLButtonElement) {
      statsPreviousMonthButton.addEventListener("click", async () => {
        await shiftVisibleMonth(-1);
      });
    }
    if (statsNextMonthButton instanceof HTMLButtonElement) {
      statsNextMonthButton.addEventListener("click", async () => {
        await shiftVisibleMonth(1);
      });
    }
  }

  return {
    bindEvents,
    formatDurationStat,
    normalizeStatsMonthSelection: normalizeMonthSelection,
    refreshSummary,
    renderSummary,
    setError,
    shiftVisibleMonth,
    statsDateKey,
    syncMonthNavigation,
    syncSelectionFromSummary,
  };
}

export function installStatsDashboardBridge(target = window) {
  target.sprechlyStatsDashboard = {
    canAdvanceStatsMonth,
    canRetreatStatsMonth,
    createStatsDashboardController,
    formatDurationStat,
    normalizeStatsMonthSelection,
    normalizeStatsMonthValue,
    normalizeStatsSummary,
    shiftStatsMonthSelection,
    statsDateKey,
  };
}
