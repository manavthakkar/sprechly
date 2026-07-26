import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendMarkdownTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend Markdown renderer")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")

            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script],
                cwd=temp_root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_nested_italic_examples_do_not_leave_markdown_asterisks(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};

                class FakeNode extends HTMLElement {
                  constructor(tagName = "div", ownText = "") {
                    super();
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.ownText = ownText;
                    this.className = "";
                    this.style = {};
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  replaceChildren(...nodes) {
                    this.children = [...nodes];
                    this.ownText = "";
                  }
                  set textContent(value) {
                    this.ownText = String(value || "");
                    this.children = [];
                  }
                  get textContent() {
                    return this.ownText + this.children.map((child) => child.textContent || "").join("");
                  }
                }

                globalThis.document = {
                  createElement(tagName) {
                    return new FakeNode(tagName);
                  },
                  createTextNode(text) {
                    return new FakeNode("#text", String(text || ""));
                  },
                  createDocumentFragment() {
                    return new FakeNode("#fragment");
                  },
                };

                const { renderMarkdownPreview } = await import("./static/js/markdown.js");
                const markdown = [
                  "**die Erfahrung** means **experience**.",
                  "",
                  "It can refer to:",
                  "",
                  "1. **Knowledge or skills gained over time**",
                  "",
                  "   * *Ich habe viel Erfahrung in der Produktion.*",
                  "     = I have a lot of experience in production.",
                  "",
                  "2. **An event or situation someone personally experiences**",
                  "",
                  "   * *Das war eine schöne Erfahrung.*",
                  "     = That was a nice experience.",
                  "",
                  "**Plural:** die Erfahrungen = experiences",
                  "",
                  "**Verb:** *erfahren* = to find out / to learn",
                ].join("\\n");
                const container = new FakeNode("div");

                renderMarkdownPreview(container, markdown);

                function descendants(node) {
                  return [
                    node,
                    ...node.children.flatMap((child) => descendants(child)),
                  ];
                }

                const nodes = descendants(container);
                const orderedList = nodes.find((node) => node.tagName === "OL");
                const nestedLists = orderedList
                  ? descendants(orderedList).filter((node) => node.tagName === "UL")
                  : [];
                const emphasizedExamples = nodes
                  .filter((node) => node.tagName === "EM")
                  .map((node) => node.textContent)
                  .filter((text) => text.includes("Erfahrung"));

                console.log(JSON.stringify({
                  text: container.textContent,
                  nestedListCount: nestedLists.length,
                  emphasizedExamples,
                }));
            """
        )

        self.assertNotIn("*", result["text"])
        self.assertEqual(result["nestedListCount"], 2)
        self.assertEqual(
            result["emphasizedExamples"],
            [
                "Ich habe viel Erfahrung in der Produktion.",
                "Das war eine schöne Erfahrung.",
            ],
        )


if __name__ == "__main__":
    unittest.main()
