import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendSelectMenuTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the select menu")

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

    DOM = """
            class Element {
              constructor(tag = "div") {
                Object.assign(this, { tagName: tag.toUpperCase(), children: [], parent: null, attributes: {},
                  listeners: {}, dataset: {}, hidden: false, disabled: false, textContent: "", className: "" });
                const classes = () => new Set(this.className.split(" ").filter(Boolean));
                this.classList = {
                  add: (name) => { this.className = [...classes().add(name)].join(" "); },
                  contains: (name) => classes().has(name),
                  toggle: (name, on) => {
                    const set = classes();
                    on ? set.add(name) : set.delete(name);
                    this.className = [...set].join(" ");
                  },
                };
              }
              get firstChild() { return this.children[0]; }
              append(...nodes) { for (const node of nodes) { node.parent = this; this.children.push(node); } }
              replaceWith(node) {
                const siblings = this.parent.children;
                siblings[siblings.indexOf(this)] = node;
                node.parent = this.parent;
              }
              closest(selector) {
                const match = (node) => selector.startsWith(".")
                  ? node.classList?.contains(selector.slice(1)) : node.tagName === selector.toUpperCase();
                for (let node = this; node; node = node.parent) if (match(node)) return node;
                return null;
              }
              contains(node) { for (; node; node = node.parent) if (node === this) return true; return false; }
              querySelectorAll() { return this.children.filter((node) => node.classList.contains("saved-library-menu-option")); }
              setAttribute(name, value) { this.attributes[name] = String(value); }
              getAttribute(name) { return this.attributes[name] ?? null; }
              set innerHTML(value) { this.children = []; }
              addEventListener(name, fn) { (this.listeners[name] ||= []).push(fn); }
              dispatchEvent(event) {
                Object.defineProperty(event, "target", { value: event.target || this, configurable: true });
                for (const fn of this.listeners[event.type] || []) fn(event);
                if (event.bubbles && this.parent) this.parent.dispatchEvent(event);
              }
              click() { this.dispatchEvent({ type: "click", bubbles: true, target: this }); }
              focus() { root.activeElement = this; }
            }
            class HTMLButtonElement extends Element {}
            class HTMLSelectElement extends Element {
              replaceChildren(...options) { this.children = []; this.append(...options); }
              get options() { return this.children; }
              get selectedOptions() { return this.children.filter((option) => option.selected); }
              get value() { return this.selectedOptions[0]?.value ?? ""; }
              set value(value) { for (const option of this.children) option.selected = option.value === value; }
            }
            const observers = [];
            Object.assign(globalThis, { Element, HTMLButtonElement, HTMLSelectElement,
              MutationObserver: class { constructor(fn) { this.fn = fn; observers.push(this); } observe() {} } });
            const option = (text, value, selected = false) => Object.assign(new Element("option"),
              { textContent: text, value, selected });

            const root = new Element("body");
            root.activeElement = root;
            root.createElement = (tag) => tag === "button" ? new HTMLButtonElement(tag) : new Element(tag);
            root.defaultView = { requestAnimationFrame(fn) { fn(); } };
            const label = new Element("label");
            const select = new HTMLSelectElement("select");
            select.name = "level";
            select.append(option("Any level", "", true), option("A1", "A1"));
            label.append({ textContent: "CEFR level", parent: null }, select);
            root.append(label);
        """

    def test_enhanced_select_button_follows_value_and_option_changes(self):
        result = self.run_node_script(self.DOM + """
            const { enhanceSelects } = await import("./static/js/select-menu.js");
            enhanceSelects(root, [select]);
            const field = select.parent;
            const [, button, menu] = field.children;
            const result = { wrapped: field.className, initial: button.textContent,
              label: button.getAttribute("aria-label") };

            // A keyboard change on the hidden select, as after a label click.
            select.value = "A1";
            select.dispatchEvent({ type: "change" });
            result.afterChange = button.textContent;

            select.append(option("B1", "B1"));
            observers[0].fn();
            button.click();
            result.options = menu.children.map((node) => node.textContent);
            menu.dispatchEvent({ type: "click", target: menu.children[2], bubbles: true });
            result.picked = [select.value, button.textContent, menu.hidden];
            console.log(JSON.stringify(result));
        """)

        self.assertEqual(result["wrapped"], "saved-library-menu-field")
        self.assertEqual(result["initial"], "Any level")
        self.assertEqual(result["label"], "CEFR level, Any level")
        self.assertEqual(result["afterChange"], "A1")
        self.assertEqual(result["options"], ["Any level", "A1", "B1"])
        self.assertEqual(result["picked"], ["B1", "B1", True])

    def test_open_list_keeps_focus_when_redrawn_and_unnamed_selects_get_their_own_menu(self):
        result = self.run_node_script(self.DOM + """
            const { enhanceSelects } = await import("./static/js/select-menu.js");
            const speakers = [new HTMLSelectElement("select"), new HTMLSelectElement("select")];
            for (const speaker of speakers) {
              speaker.setAttribute("aria-label", "Voice");
              speaker.append(option("Alloy", "alloy", true), option("Ash", "ash"));
              root.append(speaker);
              enhanceSelects(root, [speaker]);
            }
            const [, button, menu] = speakers[0].parent.children;
            const scrolled = [];
            menu.scrollIntoView = ({ block }) => scrolled.push(block);
            button.click();
            menu.dispatchEvent({ type: "keydown", key: "ArrowDown", preventDefault() {} });
            const before = root.activeElement;
            speakers[0].replaceChildren(option("Alloy", "alloy", true), option("Ash", "ash"));
            speakers[0].setAttribute("aria-label", "Model");
            observers.forEach((observer) => observer.fn());
            console.log(JSON.stringify({
              ids: speakers.map((speaker) => speaker.parent.children[2].id),
              redrawn: root.activeElement !== before, focused: root.activeElement.textContent,
              open: !menu.hidden, label: button.getAttribute("aria-label"), scrolled,
            }));
        """)
        self.assertEqual(len(set(result["ids"])), 2)
        self.assertEqual([result["redrawn"], result["focused"], result["open"]], [True, "Ash", True])
        self.assertEqual(result["label"], "Model, Alloy")
        self.assertEqual(result["scrolled"], ["nearest"])

    def test_card_voice_follows_other_tabs_and_keeps_session_choice_if_storage_fails(self):
        result = self.run_node_script(self.DOM + """
            const { createCardVoiceSetting } = await import("./static/js/vocab/card-voice.js");
            const { VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY: key } = await import("./static/js/preferences.js");
            globalThis.document = root;
            globalThis.window = root.defaultView = new Element();
            globalThis.Option = class { constructor(text, value) { return option(text, value); } };
            let stored = "nova";
            window.localStorage = { getItem: () => stored, setItem() { throw Error("blocked"); } };
            const previews = [];
            const setting = createCardVoiceSetting({ select, playPreview: voice => previews.push(voice) });
            const status = { api_key_present: true, voice_options: ["shimmer", "alloy"], retired_voice_options: ["nova", "onyx"] };
            const state = () => [setting.voice(), select.parent.children[1].textContent];
            setting.render(status);
            // A repeated status with nothing new keeps the drawn list, so an open menu keeps focus.
            const drawnOption = select.parent.children[2].children[0];
            setting.render({ ...status });
            const kept = select.parent.children[2].children[0] === drawnOption;
            const states = [state()];
            const options = () => Array.from(select.options, option => option.value);
            const initialOptions = options();
            stored = "shimmer";
            window.dispatchEvent({ type: "storage", key });
            states.push(state());
            const activeOptions = options();
            stored = "";
            window.dispatchEvent({ type: "storage", key });
            states.push(state());
            stored = "alloy";
            window.dispatchEvent({ type: "storage", key });
            states.push(state());
            stored = "onyx";
            window.dispatchEvent({ type: "storage", key });
            states.push(state());
            select.value = "";
            select.dispatchEvent({ type: "change" });
            const changedOptions = options();
            setting.render(status);
            states.push(state());
            console.log(JSON.stringify({ states, previews, kept, initialOptions, activeOptions, changedOptions }));
        """)
        self.assertTrue(result["kept"])
        self.assertEqual(result["states"], [
            ["nova", "Nova (cached only)"], ["shimmer", "Shimmer"], ["", "Local TTS"],
            ["alloy", "Alloy"], ["onyx", "Onyx (cached only)"], ["", "Local TTS"],
        ])
        self.assertEqual(result["initialOptions"], ["", "shimmer", "alloy", "nova"])
        self.assertEqual(result["activeOptions"], ["", "shimmer", "alloy"])
        self.assertEqual(result["changedOptions"], result["activeOptions"])
        self.assertEqual(result["previews"], [])

    def test_card_voice_offers_the_local_voices_once_supertonic_is_installed(self):
        result = self.run_node_script(self.DOM + """
            const { createCardVoiceSetting } = await import("./static/js/vocab/card-voice.js");
            globalThis.document = root;
            globalThis.window = root.defaultView = new Element();
            globalThis.Option = class { constructor(text, value) { return option(text, value); } };
            let stored = "supertonic-man";
            window.localStorage = { getItem: () => stored, setItem: (key, value) => { stored = value; } };
            const previews = [];
            const setting = createCardVoiceSetting({ select, playPreview: voice => previews.push(voice) });
            const noKey = { api_key_present: false, voice_options: ["alloy"] };
            const withKey = { ...noKey, api_key_present: true };
            const thorsten = [{ voice: "thorsten-low", ready: false }, { voice: "thorsten-high", ready: true }];
            const supertonic = ["supertonic-woman", "supertonic-man"].map(voice => ({ voice, ready: true }));
            const view = () => ({
              shown: select.parent.children[1].textContent, disabled: select.disabled,
              options: Array.from(select.options, option => `${option.textContent}=${option.value}`),
              asks: [setting.voice(), setting.localVoice()],
            });
            const choose = (value) => {
              select.value = value;
              select.dispatchEvent({ type: "change" });
              return view();
            };
            setting.render(noKey);
            const early = view();
            setting.render(noKey, { default_voice: "thorsten-high", voices: thorsten });
            const thorstenAlone = view();
            setting.render(noKey, { default_voice: "supertonic-woman", voices: [...supertonic, ...thorsten] });
            const installed = view();
            const automatic = choose("");
            setting.render(withKey);
            const keyAdded = view();
            const openai = choose("alloy");
            const local = choose("thorsten-high");
            console.log(JSON.stringify({ early, thorstenAlone, installed, automatic, keyAdded, openai, local, previews, stored }));
        """)
        for view in (result["early"], result["thorstenAlone"]):
            self.assertEqual((view["shown"], view["disabled"], view["asks"]), ("Local TTS", True, ["", ""]))
        local = ["Supertonic, woman=", "Supertonic, man=supertonic-man", "Thorsten High=thorsten-high"]
        self.assertEqual(result["installed"], {
            "shown": "Supertonic, man", "disabled": False, "options": local, "asks": ["", "supertonic-man"],
        })
        self.assertEqual((result["automatic"]["shown"], result["automatic"]["asks"]), ("Supertonic, woman", ["", ""]))
        self.assertEqual(result["keyAdded"]["options"], [*local, "Alloy=alloy"])
        self.assertEqual((result["openai"]["shown"], result["openai"]["asks"]), ("Alloy", ["alloy", ""]))
        self.assertEqual((result["local"]["shown"], result["local"]["asks"]), ("Thorsten High", ["", "thorsten-high"]))
        self.assertEqual(result["previews"], ["supertonic-woman", "alloy", "thorsten-high"])
        self.assertEqual(result["stored"], "thorsten-high")


if __name__ == "__main__":
    unittest.main()
