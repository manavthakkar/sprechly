import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendSavedControllerTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend saved controller")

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

    def test_saved_item_normalization_preserves_audio_provider(self):
        result = self.run_node_script(
            """
                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const controller = createSavedLibraryController({
                  state: {},
                  callbacks: {
                    buildLibraryTagCatalog() { return []; },
                    canonicalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    legacyLibraryTagFromItem() { return ""; },
                    normalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    normalizePracticeLines(lines) { return Array.isArray(lines) ? lines : []; },
                    normalizeSourceText(source) { return String(source || "").trim(); },
                  },
                  root: {},
                  viewport: {},
                });

                const item = controller.normalizeSavedLibraryItem({
                  slug: "local-demo",
                  title: "Local Demo",
                  audio_provider: " thorsten_libretranslate ",
                  lines: [],
                });

                console.log(JSON.stringify({
                  audioProvider: item.audio_provider,
                }));
            """
        )

        self.assertEqual(result["audioProvider"], "thorsten_libretranslate")

    def test_local_tts_saved_item_defaults_to_slower_playback(self):
        result = self.run_node_script(
            """
                const {
                  playbackSpeedDefaultForSavedItem,
                  savedItemUsesLocalTts,
                } = await import("./static/js/library/audio-provider.js");

                console.log(JSON.stringify({
                  local: playbackSpeedDefaultForSavedItem({ audio_provider: "thorsten_libretranslate" }),
                  openai: playbackSpeedDefaultForSavedItem({ audio_provider: "" }),
                  legacy: playbackSpeedDefaultForSavedItem({}),
                  localMatch: savedItemUsesLocalTts({ audio_provider: "thorsten_libretranslate" }),
                }));
            """
        )

        self.assertEqual(result["local"], 0.8)
        self.assertEqual(result["openai"], 1)
        self.assertEqual(result["legacy"], 1)
        self.assertTrue(result["localMatch"])

    def test_saved_conversation_preview_turns_support_line_and_ranged_conversations(self):
        result = self.run_node_script(
            """
                const { savedConversationPreviewTurns } = await import("./static/js/library/saved.js");

                const lineTurns = savedConversationPreviewTurns({
                  conversation_enabled: true,
                  speaker_voices: [{ name: "Anna" }, { name: "Ben" }],
                  lines: [
                    { german: "Im Park war es still." },
                    { german: "Hallo!", speaker_slot: 0 },
                    { german: "Guten Morgen.", speaker_slot: 1, speaker_name: "Benjamin" },
                  ],
                });
                const rangedTurns = savedConversationPreviewTurns({
                  conversation_enabled: true,
                  speaker_voices: [{ name: "Mia" }, { name: "Noah" }],
                  lines: [{
                    german: "Wie geht es? Sehr gut!",
                    speech_conversation_turns: [
                      { speaker_slot: 0, start_char_index: 0, end_char_index: 12 },
                      { speaker_slot: 1, start_char_index: 13, end_char_index: 22 },
                    ],
                  }],
                });
                const unicodeRangedTurns = savedConversationPreviewTurns({
                  conversation_enabled: true,
                  lines: [{
                    german: "Hallo 👋 Schön dich zu sehen.",
                    speech_conversation_turns: [
                      { speaker_slot: 0, start_char_index: 0, end_char_index: 7 },
                      { speaker_slot: 1, start_char_index: 8, end_char_index: 28 },
                    ],
                  }],
                });
                const plainTurns = savedConversationPreviewTurns({
                  conversation_enabled: false,
                  lines: [{ german: "Nur ein Text.", speaker_slot: 0 }],
                });

                console.log(JSON.stringify({ lineTurns, rangedTurns, unicodeRangedTurns, plainTurns }));
            """
        )

        self.assertEqual(result["lineTurns"], [
            {"text": "Im Park war es still.", "speakerSlot": None},
            {"text": "Hallo!", "speakerSlot": 0},
            {"text": "Guten Morgen.", "speakerSlot": 1},
        ])
        self.assertEqual(result["rangedTurns"], [
            {"text": "Wie geht es?", "speakerSlot": 0},
            {"text": "Sehr gut!", "speakerSlot": 1},
        ])
        self.assertEqual(result["unicodeRangedTurns"], [
            {"text": "Hallo 👋", "speakerSlot": 0},
            {"text": "Schön dich zu sehen.", "speakerSlot": 1},
        ])
        self.assertEqual(result["plainTurns"], [])

    def test_saved_youtube_preview_uses_canonical_youtube_url_when_source_empty(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                }
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.textContent = "";
                    this.hidden = false;
                    this.disabled = false;
                    this.title = "";
                    this.attributes = {};
                    this.dataset = {};
                    this.classList = new ClassList();
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const savedPreviewSourceButtonWrap = new HTMLElement();
                const savedPreviewSourceButton = new HTMLButtonElement();
                const controller = createSavedLibraryController({
                  state: {
                    savedLibrary: {
                      disabled: false,
                      items: [],
                      selectedSlug: "yt-demo",
                      query: "",
                      tag: "",
                      sort: "",
                    },
                    savedPreview: {
                      item: {
                        slug: "yt-demo",
                        title: "YouTube Demo",
                        source: "",
                        source_kind: "youtube",
                        youtube_url: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                        lines: [{ id: 1, german: "Hallo Welt.", audio_url: "/library/yt-demo/audio/001.mp3" }],
                      },
                      loading: false,
                      message: "",
                    },
                    savedPreviewEdit: {
                      editing: false,
                      saving: false,
                      title: "",
                      initialTitle: "",
                      source: "",
                      initialSource: "",
                      tags: [],
                      initialTags: [],
                    },
                    deleteDialog: { pending: false },
                  },
                  refs: {
                    savedPreviewStatus: new HTMLElement(),
                    savedPreviewSection: new HTMLElement(),
                    savedPreviewEditSection: new HTMLElement(),
                    savedPreviewSourceButtonWrap,
                    savedPreviewSourceButton,
                    savedPreviewTitle: new HTMLElement(),
                    savedPreviewText: new HTMLElement(),
                    savedPreviewActions: new HTMLElement(),
                    loadSavedButton: new HTMLButtonElement(),
                    openSavedSpeechButton: new HTMLButtonElement(),
                    deleteSavedButton: new HTMLButtonElement(),
                    editSavedButton: new HTMLButtonElement(),
                  },
                  callbacks: {
                    buildLibraryTagCatalog() { return []; },
                    canonicalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    libraryTagKey(tag) { return String(tag || "").trim().toLowerCase(); },
                    normalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    normalizePracticeLines(lines) { return Array.isArray(lines) ? lines : []; },
                    normalizeSourceText(source) { return String(source || "").trim(); },
                    normalizeUiText(text) { return String(text || "").trim(); },
                    renderTagEditor() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    sourceLinkHref(source) {
                      const candidate = String(source || "").trim();
                      if (!candidate) {
                        return "";
                      }
                      try {
                        const parsed = new URL(candidate);
                        return ["http:", "https:"].includes(parsed.protocol) ? parsed.href : "";
                      } catch (_error) {
                        return "";
                      }
                    },
                    syncSetupViewButtons() {},
                  },
                  root: { createElement() { return new HTMLElement(); } },
                  viewport: {},
                });

                controller.renderSavedPreview();

                console.log(JSON.stringify({
                  hidden: savedPreviewSourceButtonWrap.hidden,
                  href: savedPreviewSourceButton.dataset.href,
                  disabled: savedPreviewSourceButton.disabled,
                  title: savedPreviewSourceButton.title,
                  ariaLabel: savedPreviewSourceButton.attributes["aria-label"],
                }));
            """
        )

        self.assertFalse(result["hidden"])
        self.assertFalse(result["disabled"])
        self.assertEqual(result["href"], "https://www.youtube.com/watch?v=nGFZAe2az9Q")
        self.assertEqual(result["title"], "https://www.youtube.com/watch?v=nGFZAe2az9Q")
        self.assertEqual(result["ariaLabel"], "Open source link")

    def test_saved_youtube_preview_uses_canonical_url_for_legacy_source_url_without_scheme(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                }
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.textContent = "";
                    this.hidden = false;
                    this.disabled = false;
                    this.title = "";
                    this.attributes = {};
                    this.dataset = {};
                    this.classList = new ClassList();
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const savedPreviewSourceButtonWrap = new HTMLElement();
                const savedPreviewSourceButton = new HTMLButtonElement();
                const controller = createSavedLibraryController({
                  state: {
                    savedLibrary: {
                      disabled: false,
                      items: [],
                      selectedSlug: "yt-demo",
                      query: "",
                      tag: "",
                      sort: "",
                    },
                    savedPreview: {
                      item: {
                        slug: "yt-demo",
                        title: "YouTube Demo",
                        source: "music.youtube.com/watch?v=nGFZAe2az9Q",
                        source_kind: "youtube",
                        youtube_url: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                        lines: [{ id: 1, german: "Hallo Welt.", audio_url: "/library/yt-demo/audio/001.mp3" }],
                      },
                      loading: false,
                      message: "",
                    },
                    savedPreviewEdit: {
                      editing: false,
                      saving: false,
                      title: "",
                      initialTitle: "",
                      source: "",
                      initialSource: "",
                      tags: [],
                      initialTags: [],
                    },
                    deleteDialog: { pending: false },
                  },
                  refs: {
                    savedPreviewStatus: new HTMLElement(),
                    savedPreviewSection: new HTMLElement(),
                    savedPreviewEditSection: new HTMLElement(),
                    savedPreviewSourceButtonWrap,
                    savedPreviewSourceButton,
                    savedPreviewTitle: new HTMLElement(),
                    savedPreviewText: new HTMLElement(),
                    savedPreviewActions: new HTMLElement(),
                    loadSavedButton: new HTMLButtonElement(),
                    openSavedSpeechButton: new HTMLButtonElement(),
                    deleteSavedButton: new HTMLButtonElement(),
                    editSavedButton: new HTMLButtonElement(),
                  },
                  callbacks: {
                    buildLibraryTagCatalog() { return []; },
                    canonicalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    libraryTagKey(tag) { return String(tag || "").trim().toLowerCase(); },
                    normalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    normalizePracticeLines(lines) { return Array.isArray(lines) ? lines : []; },
                    normalizeSourceText(source) { return String(source || "").trim(); },
                    normalizeUiText(text) { return String(text || "").trim(); },
                    renderTagEditor() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    sourceLinkHref(source) {
                      const candidate = String(source || "").trim();
                      if (!candidate) {
                        return "";
                      }
                      try {
                        const parsed = new URL(candidate);
                        return ["http:", "https:"].includes(parsed.protocol) ? parsed.href : "";
                      } catch (_error) {
                        return "";
                      }
                    },
                    syncSetupViewButtons() {},
                  },
                  root: { createElement() { return new HTMLElement(); } },
                  viewport: {},
                });

                controller.renderSavedPreview();

                console.log(JSON.stringify({
                  hidden: savedPreviewSourceButtonWrap.hidden,
                  href: savedPreviewSourceButton.dataset.href,
                  disabled: savedPreviewSourceButton.disabled,
                  title: savedPreviewSourceButton.title,
                  ariaLabel: savedPreviewSourceButton.attributes["aria-label"],
                }));
            """
        )

        self.assertFalse(result["hidden"])
        self.assertFalse(result["disabled"])
        self.assertEqual(result["href"], "https://www.youtube.com/watch?v=nGFZAe2az9Q")
        self.assertEqual(result["title"], "music.youtube.com/watch?v=nGFZAe2az9Q")
        self.assertEqual(result["ariaLabel"], "Open source link")

    def test_saved_youtube_preview_does_not_open_youtube_for_custom_source_text(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                }
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.textContent = "";
                    this.hidden = false;
                    this.disabled = false;
                    this.title = "";
                    this.attributes = {};
                    this.dataset = {};
                    this.classList = new ClassList();
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const savedPreviewSourceButtonWrap = new HTMLElement();
                const savedPreviewSourceButton = new HTMLButtonElement();
                const controller = createSavedLibraryController({
                  state: {
                    savedLibrary: {
                      disabled: false,
                      items: [],
                      selectedSlug: "yt-demo",
                      query: "",
                      tag: "",
                      sort: "",
                    },
                    savedPreview: {
                      item: {
                        slug: "yt-demo",
                        title: "YouTube Demo",
                        source: "Interview notes from class",
                        source_kind: "youtube",
                        youtube_url: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                        lines: [{ id: 1, german: "Hallo Welt.", audio_url: "/library/yt-demo/audio/001.mp3" }],
                      },
                      loading: false,
                      message: "",
                    },
                    savedPreviewEdit: {
                      editing: false,
                      saving: false,
                      title: "",
                      initialTitle: "",
                      source: "",
                      initialSource: "",
                      tags: [],
                      initialTags: [],
                    },
                    deleteDialog: { pending: false },
                  },
                  refs: {
                    savedPreviewStatus: new HTMLElement(),
                    savedPreviewSection: new HTMLElement(),
                    savedPreviewEditSection: new HTMLElement(),
                    savedPreviewSourceButtonWrap,
                    savedPreviewSourceButton,
                    savedPreviewTitle: new HTMLElement(),
                    savedPreviewText: new HTMLElement(),
                    savedPreviewActions: new HTMLElement(),
                    loadSavedButton: new HTMLButtonElement(),
                    openSavedSpeechButton: new HTMLButtonElement(),
                    deleteSavedButton: new HTMLButtonElement(),
                    editSavedButton: new HTMLButtonElement(),
                  },
                  callbacks: {
                    buildLibraryTagCatalog() { return []; },
                    canonicalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    libraryTagKey(tag) { return String(tag || "").trim().toLowerCase(); },
                    normalizeLibraryTags(tags) { return Array.isArray(tags) ? tags : []; },
                    normalizePracticeLines(lines) { return Array.isArray(lines) ? lines : []; },
                    normalizeSourceText(source) { return String(source || "").trim(); },
                    normalizeUiText(text) { return String(text || "").trim(); },
                    renderTagEditor() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    sourceLinkHref(source) {
                      const candidate = String(source || "").trim();
                      if (!candidate) {
                        return "";
                      }
                      try {
                        const parsed = new URL(candidate);
                        return ["http:", "https:"].includes(parsed.protocol) ? parsed.href : "";
                      } catch (_error) {
                        return "";
                      }
                    },
                    syncSetupViewButtons() {},
                  },
                  root: { createElement() { return new HTMLElement(); } },
                  viewport: {},
                });

                controller.renderSavedPreview();

                console.log(JSON.stringify({
                  hidden: savedPreviewSourceButtonWrap.hidden,
                  href: savedPreviewSourceButton.dataset.href,
                  disabled: savedPreviewSourceButton.disabled,
                  title: savedPreviewSourceButton.title,
                  ariaLabel: savedPreviewSourceButton.attributes["aria-label"],
                }));
            """
        )

        self.assertFalse(result["hidden"])
        self.assertTrue(result["disabled"])
        self.assertEqual(result["href"], "")
        self.assertEqual(result["title"], "Interview notes from class")
        self.assertEqual(result["ariaLabel"], "Source information")


if __name__ == "__main__":
    unittest.main()
