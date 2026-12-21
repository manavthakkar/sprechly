import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import assert from 'node:assert/strict';
import { createReadingSlide } from './practice/reading-slide.js';

let reduced = false;
let frames = [];
globalThis.matchMedia = () => ({ matches: reduced });
globalThis.window = {
  requestAnimationFrame: fn => frames.push(fn),
  cancelAnimationFrame: () => { frames = []; },
  getComputedStyle: () => ({ display: 'flex', opacity: '1', marginBottom: '0px' }),
};
const animations = [];
function part(name, top, height) {
  const element = {
    name, top, height, style: { setProperty(key, value) { this[key] = value; } },
    classList: { contains: value => value === name },
    getBoundingClientRect: () => ({ top: element.top, height: element.height }),
    removeAttribute: () => { element.style = { setProperty: element.style.setProperty }; },
    animate(keyframes) {
      const animation = { element, keyframes, cancel() { this.cancelled = true; } };
      animations.push(animation);
      return animation;
    },
  };
  return element;
}
const card = part('sentence-card', 40, 100);
const transcript = part('transcript-panel', 150, 300);
const classes = new Set();
const textPanel = { children: [card] };
const column = {
  children: [textPanel, transcript], querySelector: () => textPanel,
  classList: { add: name => classes.add(name), remove: name => classes.delete(name) },
};
let layouts = 0;
const slide = createReadingSlide({ column, onLayoutChange: () => { layouts += 1; } });
const hide = () => { card.height = 410; transcript.height = 0; };
const show = () => { card.height = 100; transcript.height = 300; };
const runFrame = () => frames.splice(0).forEach(fn => fn());

slide(hide);
runFrame();
const [leave, grow] = animations;
assert.equal(grow.keyframes[0].height, '100px');
assert.equal(grow.keyframes[0].marginBottom, '310px');
assert.equal(grow.keyframes[1].height, '410px');
assert.equal(leave.element, transcript);
assert.equal(transcript.style.display, 'flex');
leave.onfinish();
assert.equal(transcript.style.display, undefined);
assert.equal(classes.size, 0);
assert.equal(layouts, 1);

// A second press mid-move drops the first slide and its leftovers.
slide(show); runFrame();
slide(hide); runFrame();
assert.equal(transcript.style.display, 'flex');
slide(show);
assert.equal(transcript.style.display, undefined);
assert.ok(animations.slice(2, -1).every(animation => animation.cancelled));
runFrame();

// The speech text is uncovered as it grows, and keeps its scroll range as it shrinks.
const text = part('speech-session', 40, 300);
const pane = part('speech-english-pane', 340, 100);
textPanel.children = [text, pane];
column.children = [textPanel];
const seen = animations.length;
slide(() => { text.height = 400; pane.height = 0; }); runFrame();
assert.equal(animations[seen].keyframes[0].clipPath, 'inset(0 0 100px)');
assert.equal(animations[seen].keyframes[0].height, undefined);
assert.equal(pane.style.display, 'flex');
slide(() => { text.height = 300; pane.height = 100; }); runFrame();
assert.equal(animations[seen + 2].keyframes[0].height, '400px');
assert.equal(animations[seen + 2].keyframes[0].paddingBottom, '100px');
textPanel.children = [card];
column.children = [textPanel, transcript];
show();

// Reduced motion hides the transcript at once.
reduced = true;
slide(hide); runFrame();
assert.equal(transcript.style.display, undefined);
assert.equal(classes.size, 0);
"""


class ReadingSlideTests(unittest.TestCase):
    def test_slides_parts_and_leaves_nothing_behind(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the reading slide")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "practice").mkdir()
            shutil.copy(ROOT / "static/js/motion.js", path)
            shutil.copy(ROOT / "static/js/practice/reading-slide.js", path / "practice")
            (path / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(["node", "--input-type=module", "-e", SCRIPT], cwd=path,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
