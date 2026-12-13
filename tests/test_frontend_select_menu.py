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

    def test_enhanced_select_button_follows_value_and_option_changes(self):
        result = self.run_node_script("""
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
              focus() {}
            }
            class HTMLButtonElement extends Element {}
            class HTMLSelectElement extends Element {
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
            root.createElement = (tag) => tag === "button" ? new HTMLButtonElement(tag) : new Element(tag);
            root.defaultView = { requestAnimationFrame(fn) { fn(); } };
            const label = new Element("label");
            const select = new HTMLSelectElement("select");
            select.name = "level";
            select.append(option("Any level", "", true), option("A1", "A1"));
            label.append({ textContent: "CEFR level", parent: null }, select);
            root.append(label);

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


if __name__ == "__main__":
    unittest.main()
