import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = r"""
import assert from 'node:assert/strict';
import { createStatsLogQueue } from './log-queue.mjs';

function harness() {
  const sent = [], timers = new Map();
  const queue = createStatsLogQueue({
    send: payload => new Promise((resolve, reject) => sent.push({ payload, resolve, reject })),
    timers: {
      setTimeout: callback => { timers.set(timers.size + 1, callback); return timers.size; },
      clearTimeout: id => timers.delete(id),
    },
  });
  return { queue, sent, names: () => sent.map(entry => entry.payload), timers };
}
const settle = () => new Promise(resolve => setImmediate(resolve));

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
