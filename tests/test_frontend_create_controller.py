import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendCreateControllerTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend create controller")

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

    def test_merging_preview_lines_preserves_pasted_text_formatting(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                  }
                };
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const originalText = "Erste Zeile.\\n\\nZweite Zeile.\\n  Dritte Zeile.";
                const textInput = new HTMLTextAreaElement();
                textInput.value = originalText;
                const state = {
                  creatingText: false,
                  serverStatus: { api_key_present: true },
                  createPreview: {
                    loading: false,
                    lines: [
                      { text: "Erste Zeile.", speakerSlot: null, speakerName: "" },
                      { text: "Zweite Zeile.", speakerSlot: null, speakerName: "" },
                      { text: "Dritte Zeile.", speakerSlot: null, speakerName: "" },
                    ],
                    lineCount: 3,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const controller = createLibraryCreateController({
                  state,
                  refs: { textInput },
                  root: {},
                  viewport: {},
                  callbacks: {
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                  },
                });

                controller.applyCreatePreviewMerge(0);
                const afterMerge = {
                  textValue: textInput.value,
                  previewLines: state.createPreview.lines.map((line) => line.text),
                };

                controller.undoCreatePreviewMerge();
                const afterUndo = {
                  textValue: textInput.value,
                  previewLines: state.createPreview.lines.map((line) => line.text),
                };

                console.log(JSON.stringify({ afterMerge, afterUndo }));
            """
        )

        self.assertEqual(
            result["afterMerge"],
            {
                "textValue": "Erste Zeile.\n\nZweite Zeile.\n  Dritte Zeile.",
                "previewLines": ["Erste Zeile. Zweite Zeile.", "Dritte Zeile."],
            },
        )
        self.assertEqual(
            result["afterUndo"],
            {
                "textValue": "Erste Zeile.\n\nZweite Zeile.\n  Dritte Zeile.",
                "previewLines": ["Erste Zeile.", "Zweite Zeile.", "Dritte Zeile."],
            },
        )

    def test_speech_mode_script_prefers_saved_original_content(self):
        result = self.run_node_script(
            """
                const { speechScriptFromSavedItem } = await import("./static/js/library/speech-create.js");

                const manualWithContent = speechScriptFromSavedItem({
                  source_type: "manual",
                  content: "Erste Zeile.\\n\\nZweite Zeile.\\n  Dritte Zeile.",
                  lines: [
                    { german: "Erste Zeile. Zweite Zeile." },
                    { german: "Dritte Zeile." },
                  ],
                });
                const manualWithoutContent = speechScriptFromSavedItem({
                  source_type: "manual",
                  content: "",
                  lines: [
                    { german: "Erste Zeile. Zweite Zeile." },
                    { german: "Dritte Zeile." },
                  ],
                });
                const manualConversation = speechScriptFromSavedItem({
                  source_type: "manual",
                  conversation_enabled: true,
                  content: "Anna: Hallo.\\nBen: Guten Morgen.",
                  lines: [
                    { german: "Hallo." },
                    { german: "Guten Morgen." },
                  ],
                });
                const speechConversation = speechScriptFromSavedItem({
                  source_type: "speech",
                  conversation_enabled: true,
                  content: "Anna: Hallo.\\nBen: Guten Morgen.",
                  lines: [
                    { german: "Hallo." },
                    { german: "Guten Morgen." },
                  ],
                });

                console.log(JSON.stringify({
                  manualWithContent,
                  manualWithoutContent,
                  manualConversation,
                  speechConversation,
                }));
            """
        )

        self.assertEqual(
            result["manualWithContent"],
            "Erste Zeile.\n\nZweite Zeile.\n  Dritte Zeile.",
        )
        self.assertEqual(
            result["manualWithoutContent"],
            "Erste Zeile. Zweite Zeile.\nDritte Zeile.",
        )
        self.assertEqual(result["manualConversation"], "Hallo.\nGuten Morgen.")
        self.assertEqual(result["speechConversation"], "Hallo.\nGuten Morgen.")


if __name__ == "__main__":
    unittest.main()
