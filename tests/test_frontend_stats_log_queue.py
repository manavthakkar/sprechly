import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = r"""
import assert from 'node:assert/strict';
import { createStatsLogQueue, sendSpeakingWindow, statsLogId } from './log-queue.mjs';

function harness() {
  const sent = [], timers = new Map();
  let nextTimerId = 0;
  const queue = createStatsLogQueue({
    send: payload => new Promise((resolve, reject) => sent.push({ payload, resolve, reject })),
    timers: {
      setTimeout: callback => { timers.set(++nextTimerId, callback); return nextTimerId; },
      clearTimeout: id => timers.delete(id),
    },
  });
  return { queue, sent, names: () => sent.map(entry => entry.payload), timers };
}
const settle = () => new Promise(resolve => setImmediate(resolve));

// Each tab writes its own records, including logs still waiting behind an earlier one.
{
  globalThis.localStorage = {
    setItem(key, value) { this[key] = value; },
    getItem(key) { return this[key]; },
    removeItem(key) { delete this[key]; },
  };
  const pending = () => Object.values(localStorage).filter(value => typeof value === "string").map(JSON.parse);
  const h = harness();
  const a = { log_id: statsLogId(), date: "2026-04-25", speaking_seconds: 10, session_increment: 1 };
  const b = { ...a, log_id: statsLogId(), date: "2026-04-26", carry_over_previous_day: true };
  const saved = h.queue.enqueue(a);
  h.queue.enqueue(b);
  assert.deepEqual(pending(), [a, b]);
  h.sent[0].reject(new TypeError("offline"));
  await settle();
  assert.deepEqual(h.names(), [a]);
  assert.deepEqual(pending(), [a, b]);
  h.queue.reopen();
  assert.deepEqual(h.names(), [a, a]);
  h.sent[1].resolve({ok: true});
  assert.equal((await saved).retried, true);
  assert.deepEqual(pending(), [b]);
  assert.deepEqual(h.names(), [a, a, b]);
  // The page closes after the server saves b but before the reply arrives.
  const next = harness();
  const restored = next.queue.restore();
  assert.deepEqual(next.names(), [b]);
  next.sent[0].resolve({ok: true});
  await restored;
  assert.deepEqual(pending(), []);

  // A permanently invalid record cannot keep the next valid window waiting.
  const invalid = harness();
  const bad = invalid.queue.enqueue({...a, speaking_seconds:"1e309"});
  const valid = invalid.queue.enqueue(b);
  invalid.sent[0].reject({status:400});
  await assert.rejects(bad, {status:400});
  assert.deepEqual(pending(), [b]);
  invalid.sent[1].resolve({ok:true});
  await valid;
  assert.deepEqual(pending(), []);

  // A server storage error preserves both counters. On reload the item is
  // still the original text, even when only the stats POST was acknowledged.
  const practice = {slug:"rede", created_at:"2026-03-01T10:00:00Z",
    practiced_at:"2026-04-25T10:00:00Z", count_session:true};
  const window = {...a, log_id:statsLogId(), practice};
  // A slow Library write must not keep the same seconds in the live header.
  let finishPractice, logged;
  const slow = {
    logStats: async () => ({ok:true, bucket:{speaking_seconds:10}}),
    markLibraryItemPracticed: () => new Promise(resolve => { finishPractice = resolve; }),
  };
  const queue = createStatsLogQueue({
    send: (payload, onLogged) => sendSpeakingWindow(slow, payload, () => {}, onLogged),
  });
  queue.enqueue(window).then(result => { logged = result; });
  await settle();
  assert.equal(logged.bucket.speaking_seconds, 10);
  assert.deepEqual(pending(), [window]);
  let ready = false;
  const backup = queue.flush().then(ok => { ready = ok; });
  await settle();
  assert.equal(ready, false);
  finishPractice({ok:true});
  await backup;
  assert.equal(ready, true);
  assert.deepEqual(pending(), []);

  // A tab closed after the stats write. Finish its log before replacing the data.
  localStorage.setItem("sprechly-stats-log-" + window.log_id, JSON.stringify(window));
  const beforeRestore = harness();
  const flushed = beforeRestore.queue.flush();
  assert.deepEqual(beforeRestore.names(), [window]);
  beforeRestore.sent[0].resolve({ok:true});
  assert.equal(await flushed, true);
  const afterRestore = harness();
  assert.equal(await afterRestore.queue.restore(), false);
  assert.deepEqual(afterRestore.names(), []);

  const offline = harness();
  offline.queue.enqueue(window);
  offline.sent[0].reject({status:503});
  await settle();
  assert.deepEqual(pending(), [window]);
  const calls = [], applied = [];
  const api = {
    async logStats(log) { calls.push(log); return {ok:true}; },
    async markLibraryItemPracticed(slug, options) {
      calls.push({slug, options});
      if (calls.length === 2) throw new TypeError("lost practice reply");
      return {ok:true, slug, practice_seconds:10};
    },
  };
  const reload = () => createStatsLogQueue({
    send: log => sendSpeakingWindow(api, log, data => applied.push(data)),
    timers: {setTimeout() {}, clearTimeout() {}},
  }).restore();
  await reload();
  assert.deepEqual(pending(), [window]);
  await reload();
  assert.deepEqual(pending(), []);
  assert.deepEqual(calls.slice(0,2), calls.slice(2));
  assert.deepEqual(calls[0], {...a, log_id:window.log_id});
  assert.deepEqual(calls[1], {slug:"rede", options:{practiceSeconds:10, countSession:true,
    logId:window.log_id, createdAt:practice.created_at, practicedAt:practice.practiced_at}});
  assert.equal(applied.length, 1);
  // An unavailable text must not hold up the next day's stats.
  const separate = harness();
  const practiceJob = separate.queue.enqueue(window);
  separate.queue.enqueue(b);
  separate.sent[0].resolve({ok:true, practicePending:true});
  await practiceJob;
  assert.deepEqual(separate.names(), [window, b]);
  assert.deepEqual(pending(), [window, b]);
  separate.sent[1].resolve({ok:true});
  await settle();
  assert.deepEqual(pending(), [window]);
  const blocked = separate.queue.flush();
  [...separate.timers.values()].at(-1)();
  assert.equal(await blocked, false);
  assert.deepEqual(pending(), [window]);
  [...separate.timers.values()][0]();
  assert.deepEqual(separate.names(), [window, b, window]);
  separate.sent[2].resolve({ok:true});
  await settle();
  assert.deepEqual(pending(), []);

  // Only an explicit recovery after a failed storage write can stop retries.
  const damaged = harness();
  damaged.queue.enqueue(a);
  damaged.queue.enqueue(b);
  damaged.sent[0].reject({status:503});
  await settle();
  assert.equal(damaged.queue.setAsideForRestore(() => false), undefined);
  assert.deepEqual(pending(), [a, b]);
  const write = localStorage.setItem;
  localStorage.setItem = () => { throw Error("quota"); };
  assert.throws(() => damaged.queue.setAsideForRestore(() => true), /browser storage/);
  localStorage.setItem = write;
  assert.deepEqual(pending(), [a, b]);
  const resume = damaged.queue.setAsideForRestore(() => true);
  assert.deepEqual(pending(), [[a, b]]);
  assert.equal(await harness().queue.restore(), false);
  damaged.queue.close();
  damaged.queue.reopen();
  assert.deepEqual(damaged.names(), [a]);
  resume();
  assert.deepEqual(pending(), [a, b]);
  assert.deepEqual(damaged.names(), [a, a]);
  damaged.sent[1].resolve({ok:true});
  await settle();
  assert.deepEqual(damaged.names(), [a, a, b]);
  damaged.sent[2].resolve({ok:true});
  await settle();

  // A closed tab's log must not block this tab's own recovery.
  const own = harness();
  own.queue.enqueue(a);
  own.sent[0].reject({status:503});
  await settle();
  localStorage.setItem("sprechly-stats-log-" + b.log_id, JSON.stringify(b));
  assert.equal(own.queue.setAsideForRestore(() => true), undefined);
  const ownFlush = own.queue.flush();
  assert.deepEqual(own.names(), [a, a]);
  own.sent[1].reject({status:503});
  await settle();
  for (const callback of [...own.timers.values()]) callback();
  assert.equal(await ownFlush, false);
  assert.deepEqual(own.names(), [a, a, a]);
  own.sent[2].reject({status:503});
  await settle();
  assert.equal(typeof own.queue.setAsideForRestore(() => true), "function");
  assert.deepEqual(pending().at(-1), [a, b]);
  for (const key of Object.keys(localStorage)) if (key.startsWith("sprechly-")) delete localStorage[key];

  const library = harness();
  library.queue.enqueue(window);
  library.queue.enqueue(b);
  library.sent[0].resolve({ok:true, practicePending:true, storageError:true});
  await settle();
  assert.equal(library.queue.setAsideForRestore(() => true), undefined);
  library.sent[1].resolve({ok:true});
  await settle();
  assert.equal(typeof library.queue.setAsideForRestore(() => true), "function");
  assert.equal(library.timers.size, 0);
  assert.equal(await harness().queue.restore(), false);
  delete globalThis.localStorage;
}

// A slow request can release the queue and still be writing when backup starts.
{
  const h = harness();
  h.queue.enqueue({log_id: statsLogId()});
  [...h.timers.values()][0]();
  let ready = false;
  const flushed = h.queue.flush().then(ok => { ready = ok; });
  await settle();
  assert.equal(ready, false);
  h.sent[0].resolve({ok:true});
  await flushed;
  assert.equal(ready, true);
}
// A malformed success reply is not an acknowledgement. Retry even without browser storage.
{
  const h = harness();
  const payload = {log_id: statsLogId(), date: "2026-04-25", speaking_seconds: 10};
  const saved = h.queue.enqueue(payload);
  h.sent[0].resolve({});
  await settle();
  assert.equal(h.timers.size, 1);
  [...h.timers.values()][0]();
  assert.deepEqual(h.names(), [payload, payload]);
  h.sent[1].resolve({ok: true});
  assert.equal((await saved).retried, true);
}

// One at a time, in order, and a failure does not stop the rest.
{
  const h = harness();
  const a = h.queue.enqueue('a'), b = h.queue.enqueue('b');
  h.queue.enqueue('c');
  assert.deepEqual(h.names(), ['a']);
  h.sent[0].reject(new Error('offline'));
  await assert.rejects(a, /offline/);
  await settle();
  assert.deepEqual(h.names(), ['a', 'b']);
  h.sent[1].resolve('done');
  assert.equal(await b, 'done');
  await settle();
  assert.deepEqual(h.names(), ['a', 'b', 'c']);
}
// A closing page sends what waits, and later logs at once, in order.
{
  const h = harness();
  for (const name of ['a', 'b', 'c']) h.queue.enqueue(name);
  h.queue.close();
  assert.deepEqual(h.names(), ['a', 'b', 'c']);
  h.queue.enqueue('d');
  h.queue.enqueue('e');
  assert.deepEqual(h.names(), ['a', 'b', 'c', 'd', 'e']);
  for (const entry of h.sent) entry.resolve();
  await settle();
  h.queue.reopen();
  h.queue.enqueue('f');
  h.queue.enqueue('g');
  assert.deepEqual(h.names().slice(5), ['f']);
}
// A stalled log stops holding up the next one, and does not run it twice.
{
  const h = harness();
  h.queue.enqueue('a');
  h.queue.enqueue('b');
  h.queue.enqueue('c');
  [...h.timers.values()][0]();
  assert.deepEqual(h.names(), ['a', 'b']);
  h.sent[0].resolve();
  await settle();
  assert.deepEqual(h.names(), ['a', 'b']);
  h.sent[1].resolve();
  await settle();
  assert.deepEqual(h.names(), ['a', 'b', 'c']);
}
"""


class FrontendStatsLogQueueTests(unittest.TestCase):
    def test_orders_logs_without_losing_them(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the stats log queue")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            shutil.copy(ROOT / "static/js/stats/log-queue.js", path / "log-queue.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", SCRIPT], cwd=path,
                                    capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_logs_outlive_the_page_and_pagehide_stops_the_waiting(self):
        api = (ROOT / "static/js/api.js").read_text(encoding="utf-8")
        app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
        self.assertIn('fetchJson("/api/stats/log", payload, "POST", { keepalive: true })', api)
        pagehide = app.split('window.addEventListener("pagehide"', 1)[1].split("\n});", 1)[0]
        self.assertLess(
            pagehide.index("statsLogQueue.close()"), pagehide.index("pauseSpeechPlaybackForBackground()"),
        )


if __name__ == "__main__":
    unittest.main()
