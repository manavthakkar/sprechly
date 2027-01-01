import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class FrontendSearchAndReviewKeyTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("node is required for frontend keyboard tests")
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script],
                cwd=temp_root, text=True, capture_output=True, check=False,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_r_presses_the_visible_sentence_button_in_a_review(self):
        # The replay button is found by the class the deck renderer gives it.
        self.assertIn(
            'replayButton.className = "vocab-review-audio-button vocab-review-replay-button"',
            (ROOT / "static/js/vocab/deck.js").read_text(encoding="utf-8"),
        )
        result = self.run_node_script("""
            globalThis.Audio = class {};
            globalThis.HTMLElement = class {};
            globalThis.HTMLButtonElement = class extends HTMLElement {
              constructor(name) { super(); this.name = name; }
              click() { clicks.push(this.name); }
            };
            const clicks = [];
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState(), review = state.vocabDeck.review;
            const front = new HTMLButtonElement("front"), back = new HTMLButtonElement("back");
            const controller = createVocabDeckController({
              state, root: {}, api: {}, windowRef: {},
              refs: { vocabReviewAudioButton: front, vocabReviewCardContent: {
                querySelector: (selector) => selector === ".vocab-review-replay-button" ? back : null } },
              renderer: { setStatus() {}, render() {}, currentReviewCard: () => review.cards[0] },
            });
            const press = () => controller.handleReviewKey({ key: "R", preventDefault() {} });
            const handled = [press()];
            Object.assign(review, { active: true, revealed: false, cards: [{ key: "haus" }] });
            handled.push(press());
            front.hidden = true;
            handled.push(press());
            review.revealed = true;
            handled.push(press());
            back.disabled = true;
            handled.push(press());
            console.log(JSON.stringify({ handled, clicks }));
        """)
        self.assertEqual(result, {"handled": [False, True, False, True, False], "clicks": ["front", "back"]})

    def test_r_starts_a_review_only_when_the_button_can(self):
        result = self.run_node_script("""
            globalThis.Audio = class {};
            globalThis.HTMLElement = class {};
            let clicks = 0;
            globalThis.HTMLButtonElement = class extends HTMLElement { click() { clicks += 1; } };
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState(), start = new HTMLButtonElement();
            const controller = createVocabDeckController({
              state, root: {}, api: {}, windowRef: {}, refs: { vocabStartReviewButton: start },
              renderer: { setStatus() {}, render() {}, currentReviewCard: () => null },
            });
            const press = (key) => controller.handleReviewKey({ key, preventDefault() {} });
            const handled = [press("r"), press(" "), press("1")];
            start.disabled = true;
            handled.push(press("r"));
            Object.assign(start, { disabled: false, hidden: true });
            handled.push(press("r"));
            start.hidden = false;
            state.vocabDeck.review.active = true;
            handled.push(press("r"));
            console.log(JSON.stringify({ handled, clicks }));
        """)
        self.assertEqual(result, {"handled": [True, False, False, False, False, False], "clicks": 1})

    def test_undo_and_exit_shortcuts_work_also_after_the_last_card(self):
        result = self.run_node_script("""
            globalThis.Audio = class {};
            globalThis.HTMLElement = class {};
            const clicks = [];
            globalThis.HTMLButtonElement = class extends HTMLElement {
              click() { clicks.push(this === undo ? "undo" : "exit"); }
            };
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState(), review = state.vocabDeck.review;
            const undo = new HTMLButtonElement(), exit = new HTMLButtonElement();
            const controller = createVocabDeckController({
              state, root: {}, api: {}, windowRef: {}, refs: { vocabUndoButton: undo, vocabEndReviewButton: exit },
              renderer: { setStatus() {}, render() {}, currentReviewCard: () => review.cards[0] },
            });
            const press = (key) => controller.handleReviewKey({ key, preventDefault() {} });
            const handled = [press("z"), press("x")];
            Object.assign(review, { active: true, cards: [{ key: "haus" }] });
            handled.push(press("z"), press("x"));
            review.cards = [];
            handled.push(press("Z"), press("X"), press("r"));
            undo.disabled = true;
            handled.push(press("z"));
            Object.assign(undo, { disabled: false, hidden: true });
            handled.push(press("z"));
            console.log(JSON.stringify({ handled, clicks }));
        """)
        self.assertEqual(result, {
            "handled": [False, False, True, True, True, True, False, False, False],
            "clicks": ["undo", "exit", "undo", "exit"],
        })

    def test_pointer_clicks_release_practice_buttons_but_keyboard_clicks_do_not(self):
        source = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
        start = source.index("// Let go of a button clicked with the pointer")
        block = source[start:source.index('// "?" opens the list of shortcuts', start)]
        result = self.run_node_script("""
            let listener, blurred = 0;
            globalThis.Element = class { closest() { return this.button; } };
            globalThis.document = { addEventListener(_type, fn) { listener = fn; } };
        """ + block + """
            const button = { blur() { blurred += 1; } }, target = new Element();
            const click = (detail, found, active) => {
              blurred = 0;
              target.button = found;
              document.activeElement = active;
              listener({ target, detail });
              return blurred;
            };
            console.log(JSON.stringify([
              click(1, button, button), click(0, button, button), click(1, button, {}), click(1, null, null),
            ]));
        """)
        self.assertEqual(result, [1, 0, 0, 0])

    def test_slash_focuses_the_visible_search_and_escape_clears_it(self):
        source = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
        start = source.index("const searchInputs = [")
        block = source[start:source.index('window.addEventListener("keydown", async (event)', start)]
        result = self.run_node_script("""
            const log = [];
            const input = (name, visible, disabled = false) => ({
              name, disabled, value: "haus", listeners: {},
              checkVisibility: () => visible,
              focus() { log.push(`focus ${name}`); }, select() { log.push(`select ${name}`); },
              addEventListener(type, fn) { this.listeners[type] = fn; },
              dispatchEvent(event) { log.push(`${event.type} ${name} "${this.value}"`); },
            });
            const savedSearchInput = input("library", false), vocabSearchInput = input("vocab", true, true);
            const tagebuchSearchInput = input("writing", true), topicSearchInput = input("topics", false);
            let slash, blocked = false;
            const window = { addEventListener(type, fn) { slash = fn; } };
            const letterShortcutBlocked = () => blocked;
        """ + block + """
            const key = (name, extra = {}) => ({ key: name, prevented: false,
              preventDefault() { this.prevented = true; }, ...extra });
            slash(key("/", { shiftKey: true }));
            slash(key("/", { ctrlKey: true }));
            blocked = true;
            slash(key("/"));
            const escape = tagebuchSearchInput.listeners.keydown;
            const first = key("Escape"), second = key("Escape");
            escape(first);
            escape(second);
            console.log(JSON.stringify({ log, prevented: [first.prevented, second.prevented] }));
        """)
        self.assertEqual(result, {
            "log": ["focus writing", "select writing", 'input writing ""'],
            "prevented": [True, False],
        })


if __name__ == "__main__":
    unittest.main()
