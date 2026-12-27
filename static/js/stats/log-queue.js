const STORAGE_PREFIX = "sprechly-stats-log-";
let lastTimestamp = 0;

export function statsLogId() {
  // Keep the original order when several windows are flushed in the same millisecond.
  lastTimestamp = Math.max(Date.now(), lastTimestamp + 1);
  const suffix = globalThis.crypto?.randomUUID?.() || Math.random().toString(36).slice(2);
  return `${lastTimestamp}-${suffix}`;
}

function storePending(payload, pending) {
  if (!payload.log_id) return;
  const key = STORAGE_PREFIX + payload.log_id;
  try {
    if (pending) globalThis.localStorage.setItem(key, JSON.stringify(payload));
    else globalThis.localStorage.removeItem(key);
  } catch {
    // Restricted storage still allows in-memory retries while the page is open.
  }
}

// Both counters use the same ID. A reload between the two acknowledgements
// can safely repeat either write, even if a different text is now open.
export async function sendSpeakingWindow(api, { practice, ...log }, onPracticed, onLogged) {
  const result = await api.logStats(log);
  if (result?.ok && practice?.slug) {
    // Stop showing pending seconds as soon as the daily count is confirmed.
    // Keep the stored log until the Library confirms its own write.
    onLogged?.(result);
    let saved;
    try {
      saved = await api.markLibraryItemPracticed(practice.slug, {
        logId: log.log_id,
        practiceSeconds: log.speaking_seconds,
        countSession: practice.count_session,
        createdAt: practice.created_at,
        practicedAt: practice.practiced_at,
      });
    } catch (error) {
      if (error?.status === 400) throw error;
    }
    if (!saved?.ok) return { ...result, practicePending: true };
    if (!saved.skipped) onPracticed(saved, practice.created_at);
  }
  return result;
}

// Sends stats logs one at a time, in the order they were made, so a carry-over
// log never measures the previous day before that day's own seconds have
// landed. Order gives way to not losing time: a log that takes longer than
// `waitMs` no longer holds up the next one, and a closing page sends everything
// at once. `send(payload)` should use keepalive so it outlives the page.
export function createStatsLogQueue({ send, waitMs = 5000, timers = globalThis } = {}) {
  const waiting = [];
  const idleWaiters = new Set();
  let pending = 0;
  let running = null;
  let closing = false;
  let retryTimer = null;

  // The header can acknowledge Stats early. Backups also need the Library write,
  // including slow requests and retries that aren't in the waiting list.
  function finish(payload) {
    storePending(payload, false);
    pending--;
    if (!pending) {
      for (const done of idleWaiters) done();
    }
  }

  async function start(job) {
    const { payload, resolve, reject } = job;
    running = job;
    const next = () => {
      if (running !== job) {
        return;
      }
      running = null;
      timers.clearTimeout(timer);
      startNext();
    };
    const timer = timers.setTimeout(next, waitMs);
    try {
      const acknowledge = result => resolve(job.retried ? { ...result, retried: true } : result);
      const result = await send(payload, acknowledge);
      if (payload.log_id && !result?.ok) throw new Error("Missing stats acknowledgement.");
      if (result?.practicePending) {
        // The daily count is final. A problem with one text must not block
        // other windows. Keep the durable entry until both writes succeed.
        timers.setTimeout(() => {
          waiting.push(job);
          startNext();
        }, waitMs);
      } else {
        finish(payload);
      }
      acknowledge(result);
    } catch (error) {
      if (!payload.log_id || error?.status === 400) {
        finish(payload);
        reject(error);
      } else {
        job.retried = true;
        waiting.unshift(job);
        if (!closing && retryTimer === null) {
          retryTimer = timers.setTimeout(reopen, waitMs);
        }
      }
    } finally {
      next();
    }
  }

  function startNext() {
    if (!closing && retryTimer === null && !running && waiting.length) {
      start(waiting.shift());
    }
  }

  function enqueue(payload) {
    pending++;
    storePending(payload, true);
    return new Promise((resolve, reject) => {
      waiting.push({ payload, resolve, reject });
      if (closing) {
        sendAllWaiting();
      } else {
        startNext();
      }
    });
  }

  function storedLogs() {
    let keys;
    try {
      keys = Object.keys(globalThis.localStorage).filter(key => key.startsWith(STORAGE_PREFIX)).sort();
    } catch {
      return [];
    }
    const jobs = [];
    for (const key of keys) {
      try {
        const payload = JSON.parse(globalThis.localStorage.getItem(key));
        if (payload?.log_id && key === STORAGE_PREFIX + payload.log_id) jobs.push(payload);
      } catch {
        // A damaged record must not block other windows.
      }
    }
    return jobs;
  }

  async function restore() {
    const jobs = storedLogs();
    await Promise.allSettled(jobs.map(enqueue));
    return jobs.length > 0;
  }

  async function flush() {
    // Another tab may have closed since startup, leaving a log for this tab.
    if (!pending) void restore();
    if (pending) {
      if (retryTimer !== null) reopen();
      await new Promise(resolve => {
        const done = () => {
          timers.clearTimeout(timeout);
          idleWaiters.delete(done);
          resolve();
        };
        const timeout = timers.setTimeout(done, 2 * waitMs);
        idleWaiters.add(done);
      });
    }
    return !pending && !storedLogs().length;
  }

  function sendAllWaiting() {
    for (const job of waiting.splice(0)) start(job);
  }

  // The page is going away: nothing may wait any more, now or later.
  function close() {
    closing = true;
    timers.clearTimeout(retryTimer);
    retryTimer = null;
    sendAllWaiting();
  }

  // The page came back from the back/forward cache.
  function reopen() {
    closing = false;
    timers.clearTimeout(retryTimer);
    retryTimer = null;
    startNext();
  }

  return { enqueue, close, reopen, restore, flush };
}
