// Sends stats logs one at a time, in the order they were made, so a carry-over
// log never measures the previous day before that day's own seconds have
// landed. Order gives way to not losing time: a log that takes longer than
// `waitMs` no longer holds up the next one, and a closing page sends everything
// at once. `send(payload)` should use keepalive so it outlives the page.
export function createStatsLogQueue({ send, waitMs = 5000, timers = globalThis } = {}) {
  const waiting = [];
  let running = null;
  let closing = false;

  function start({ payload, resolve, reject }) {
    const job = {};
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
    let request;
    try {
      request = Promise.resolve(send(payload));
    } catch (error) {
      request = Promise.reject(error);
    }
    request.then(resolve, reject);
    request.then(next, next);
  }

  function startNext() {
    if (!running && waiting.length) {
      start(waiting.shift());
    }
  }

  function enqueue(payload) {
    return new Promise((resolve, reject) => {
      waiting.push({ payload, resolve, reject });
      if (closing) {
        sendAllWaiting();
      } else {
        startNext();
      }
    });
  }

  function sendAllWaiting() {
    while (waiting.length) {
      start(waiting.shift());
    }
  }

  // The page is going away: nothing may wait any more, now or later.
  function close() {
    closing = true;
    sendAllWaiting();
  }

  // The page came back from the back/forward cache.
  function reopen() {
    closing = false;
  }

  return { enqueue, close, reopen };
}
