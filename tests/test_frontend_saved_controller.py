import json
import re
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
                  pending_meaning_count: 3,
                });

                console.log(JSON.stringify({
                  audioProvider: item.audio_provider,
                  pendingCount: controller.normalizeSavedLibraryItem(item).pending_meaning_count,
                  resolvedCount: controller.normalizeSavedLibraryItem({
                    ...item,
                    lines: [{ speech_marks: [], speech_meanings: [] }],
                    speech_word_state: { pending: [], lines: [] },
                  }).pending_meaning_count,
                }));
            """
        )

        self.assertEqual(result["audioProvider"], "thorsten_libretranslate")
        self.assertEqual(result["pendingCount"], 3)
        self.assertEqual(result["resolvedCount"], 0)

    def test_library_filter_menu_combines_and_clears_types_tags_and_search(self):
        result = self.run_node_script(
            """
                globalThis.Element = globalThis.HTMLElement = class {
                  children = [];
                  dataset = {};
                  attributes = {};
                  listeners = {};
                  classList = { toggle() {} };
                  set innerHTML(value) { this.children = []; }
                  append(...nodes) { this.children.push(...nodes); }
                  contains(node) { return this.children.includes(node); }
                  querySelectorAll() { return this.children.filter(node => node instanceof HTMLButtonElement); }
                  closest(selector) { return selector === "." + this.className ? this : null; }
                  setAttribute(name, value) { this.attributes[name] = value; }
                  addEventListener(type, handler) { this.listeners[type] = handler; }
                  dispatchEvent(event) { this.listeners[event.type](event); }
                  click(target = this) { this.dispatchEvent({ type: "click", target }); }
                  focus() {}
                };
                globalThis.HTMLInputElement = class extends HTMLElement {};
                globalThis.HTMLButtonElement = class extends HTMLElement {};
                globalThis.HTMLSelectElement = class extends HTMLElement {
                  options = [];
                  replaceChildren(...options) { this.options = options; }
                  get selectedOptions() { return this.options.filter(option => option.selected); }
                  get value() { return this.selectedOptions[0]?.value || ""; }
                  set value(value) { this.options.forEach(option => { option.selected = option.value === value; }); }
                };
                globalThis.Option = class extends HTMLElement {
                  constructor(textContent, value, defaultSelected, selected) {
                    super();
                    Object.assign(this, { textContent, value, selected });
                  }
                };
                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const { createLibraryTagsController } = await import("./static/js/library/tags.js");
                const items = [
                  { slug: "a", title: "Am Bahnhof", tags: ["A1", "type:conversation"], has_audio: true, lines: [] },
                  { slug: "b", title: "Grammatik eins", tags: ["Grammatik", "type:news"], has_audio: false, lines: [] },
                  { slug: "c", title: "Grammatik zwei", tags: ["Grammatik", "tag:A1"], has_audio: true, source_kind: "easy_german_podcast", lines: [] },
                  { slug: "d", title: "Ein Gespräch", tags: [], has_audio: true, conversation_enabled: true, lines: [] },
                ];
                const state = { savedLibrary: {
                  items, query: "", tag: "", type: "", sort: "title", selectedSlug: "", loaded: true, disabled: false,
                }, savedPreview: {}, savedPreviewEdit: {} };
                const root = new HTMLElement();
                root.activeElement = root;
                root.createElement = name => name === "button" ? new HTMLButtonElement() : new HTMLElement();
                const clear = new HTMLButtonElement();
                const refs = {
                  savedSearchInput: new HTMLInputElement(), savedLibraryList: new HTMLElement(),
                  savedTagPicker: new HTMLSelectElement(), savedTagPickerButton: new HTMLButtonElement(),
                  savedTagPickerMenu: new HTMLElement(), savedPreviewSection: new HTMLElement(),
                  savedPreviewEmpty: new HTMLElement(), savedPreviewEmptyHeading: new HTMLElement(),
                  savedPreviewEmptyText: new HTMLElement(),
                };
                root.querySelector = refs.savedPreviewEmpty.querySelector =
                  selector => selector === "#savedPreviewClearFiltersButton" ? clear : null;
                const { savedTagPickerButton: button, savedTagPickerMenu: menu, savedSearchInput: search } = refs;
                menu.hidden = true;
                const controller = createSavedLibraryController({
                  state, refs, root, viewport: { requestAnimationFrame() {} },
                  callbacks: { ...createLibraryTagsController({ state }), scheduleSavedLibraryLayoutUpdate() {} },
                });
                controller.bindEvents();
                controller.renderSavedLibraryList();
                const slugs = () => refs.savedLibraryList.children.map(card => card.dataset.savedSlug).filter(Boolean);
                const pick = label => {
                  button.click();
                  const option = menu.children.find(node => node.textContent === label);
                  if (menu.hidden || !option) throw new Error("Missing option " + label);
                  menu.click(option);
                  return slugs();
                };
                const result = {
                  newsTag: pick("type:news"),
                  conversationTag: pick("type:conversation"),
                  prefixedTag: pick("tag:A1"),
                  toggleTag: pick("tag:A1"),
                  podcastType: pick("Podcasts"),
                  conversationType: pick("Conversations"),
                  withoutAudio: pick("Without audio"),
                  plusTag: pick("Grammatik"),
                  typeSwapped: pick("With audio"),
                  sameTypeAgainTurnsItOff: pick("With audio"),
                  conversations: pick("Conversations"),
                };
                result.selected = menu.children.filter(node => node.attributes["aria-selected"] === "true")
                  .map(node => node.textContent);
                result.tabStops = menu.children.filter(node => node.tabIndex === 0).map(node => node.textContent);
                result.label = button.attributes["aria-label"];
                search.value = "Bahnhof";
                search.dispatchEvent(new Event("input"));
                result.noMatch = [refs.savedPreviewEmptyHeading.textContent, refs.savedPreviewEmptyText.textContent, clear.hidden];
                result.allTexts = pick("All texts");
                pick("Without audio");
                pick("Grammatik");
                clear.click();
                result.cleared = [slugs(), search.value, button.textContent, button.attributes["aria-label"],
                  state.savedLibrary.sort, clear.hidden];
                console.log(JSON.stringify(result));
            """
        )

        self.assertEqual(result["newsTag"], ["b"])
        self.assertEqual(result["conversationTag"], ["a"])
        self.assertEqual(result["prefixedTag"], ["c"])
        self.assertEqual(result["toggleTag"], ["a", "d", "b", "c"])
        self.assertEqual(result["podcastType"], ["c"])
        self.assertEqual(result["conversationType"], ["d"])
        self.assertEqual(result["withoutAudio"], ["b"])
        self.assertEqual(result["plusTag"], ["b"])
        self.assertEqual(result["typeSwapped"], ["c"])
        self.assertEqual(result["sameTypeAgainTurnsItOff"], ["b", "c"])
        self.assertEqual(result["conversations"], [])
        self.assertEqual(result["selected"], ["Conversations", "Grammatik"])
        self.assertEqual(result["tabStops"], ["Conversations"])
        self.assertEqual(result["label"], "Filter library, Conversations · Grammatik")
        self.assertEqual(result["noMatch"], [
            "No matching texts", "No conversations tagged “Grammatik” match “Bahnhof”.", False,
        ])
        self.assertEqual(result["allTexts"], ["a"])
        self.assertEqual(result["cleared"], [
            ["a", "d", "b", "c"], "", "All texts", "Filter library, All texts", "title", True,
        ])

    def test_favorite_star_reacts_before_the_save_and_quick_clicks_stay_in_order(self):
        result = self.run_node_script(
            """
                globalThis.Element = globalThis.HTMLElement = class {
                  children = []; dataset = {}; listeners = {};
                  classes = new Set();
                  classList = {
                    toggle() {}, add: name => this.classes.add(name), remove: name => this.classes.delete(name),
                  };
                  set innerHTML(value) { this.children = []; }
                  append(...nodes) { this.children.push(...nodes); }
                  setAttribute() {}
                  addEventListener(type, handler) { this.listeners[type] = handler; }
                  closest() { return this; }
                  querySelector() { return this.find(node => node.className === "saved-library-favorite active"); }
                  find(test) {
                    for (const node of this.children) {
                      const found = test(node) ? node : node.find?.(test);
                      if (found) return found;
                    }
                    return null;
                  }
                };
                globalThis.HTMLButtonElement = class extends HTMLElement {};
                globalThis.HTMLInputElement = globalThis.HTMLSelectElement = class extends HTMLElement {};
                globalThis.CSS = { escape: value => value };
                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const { createLibraryTagsController } = await import("./static/js/library/tags.js");
                const item = { slug: "a", title: "A", tags: [], lines: [], favorite: false, updated_at: "old" };
                const state = { savedLibrary: {
                  items: [item], query: "", tag: "", type: "", sort: "title", selectedSlug: "", loaded: true,
                }, savedPreview: {}, savedPreviewEdit: {} };
                const root = new HTMLElement();
                root.createElement = name => name === "button" ? new HTMLButtonElement() : new HTMLElement();
                root.createTextNode = text => text;
                const list = new HTMLElement();
                const requests = [], timers = [];
                const controller = createSavedLibraryController({
                  state, root,
                  refs: new Proxy({ savedLibraryList: list }, { get: (known, name) => known[name] ??= new HTMLElement() }),
                  viewport: { requestAnimationFrame() {}, setTimeout: run => timers.push(run) },
                  api: { updateLibraryItem: payload => new Promise((resolve, reject) => requests.push({
                    favorite: payload.favorite,
                    ok: () => resolve({ ...item, favorite: payload.favorite, updated_at: "saved" }),
                    fail: () => reject(new Error("offline")),
                  })) },
                  callbacks: new Proxy({
                    ...createLibraryTagsController({ state }),
                    normalizePracticeLines: lines => lines, normalizeSourceText: source => source || "",
                    normalizeUiText: text => text || "",
                  }, { get: (known, name) => known[name] || (() => {}) }),
                });
                controller.bindEvents();
                controller.renderSavedLibraryList();
                const settle = () => new Promise(resolve => setTimeout(resolve));
                const click = () => {
                  const button = new HTMLButtonElement();
                  button.dataset.savedSlug = "a";
                  list.listeners.click({ target: button });
                };
                const shown = () => state.savedLibrary.items[0].favorite;
                const out = {};
                click();
                const star = list.querySelector();
                out.instant = [shown(), star.classes.has("just-favorited")];
                await settle();
                requests[0].ok();
                await settle();
                out.sameStarAfterReply = list.querySelector() === star;
                out.updatedAt = state.savedLibrary.items[0].updated_at;
                timers.forEach(run => run());
                out.animationCleared = !star.classes.has("just-favorited");

                click(); click();
                await settle();
                out.oneAtATime = requests.length;
                requests[1].ok();
                await settle();
                out.keepsLatest = [shown(), requests[2].favorite];
                requests[2].fail();
                await settle();
                out.failed = [shown(), state.savedPreview.errorMessage];

                click(); click();
                await settle();
                requests[3].fail();
                await settle();
                requests[4].fail();
                await settle();
                out.bothFailed = shown();
                console.log(JSON.stringify(out));
            """
        )
        self.assertEqual(result, {
            "instant": [True, True],
            "sameStarAfterReply": True,
            "updatedAt": "saved",
            "animationCleared": True,
            "oneAtATime": 2,
            "keepsLatest": [True, True],
            "failed": [False, "offline"],
            "bothFailed": False,
        })

    def test_add_sample_texts_button_fills_the_list_and_recovers_from_a_lost_reply(self):
        ids = re.findall(r'id="([^"]+)"', (ROOT / "index.html").read_text(encoding="utf-8"))
        result = self.run_node_script(
            "const pageIds = new Set(" + json.dumps(ids) + ");" + """
                globalThis.HTMLElement = class {
                  children = []; dataset = {}; listeners = {}; hidden = false; disabled = false; textContent = "";
                  classList = { toggle() {}, add() {}, remove() {}, contains() { return false; } };
                  set innerHTML(value) { this.children = []; }
                  append(...nodes) { this.children.push(...nodes); }
                  closest() { return null; }
                  setAttribute() {}
                  removeAttribute() {}
                  addEventListener(type, handler) { this.listeners[type] = handler; }
                };
                globalThis.Element = HTMLElement;
                globalThis.HTMLButtonElement = class extends HTMLElement {};
                globalThis.HTMLInputElement = class extends HTMLElement {};
                globalThis.HTMLSelectElement = class extends HTMLElement {};
                const { createSavedLibraryController } = await import("./static/js/library/saved.js");

                async function clickAddSamples(error, saved, status = {}) {
                  const page = {};
                  // Like the real page: only ids in index.html can be found.
                  const find = (selector) => {
                    const id = selector.slice(1);
                    return pageIds.has(id) ? (page[id] ||= new HTMLButtonElement()) : null;
                  };
                  const refs = {};
                  for (const id of ["savedLibraryList", "savedPreviewStatus", "savedPreviewEmpty", "savedPreviewTitle",
                    "savedPreviewEmptyHeading", "savedPreviewEmptyText", "savedPreviewText", "savedPreviewSection", "loadSavedButton"]) {
                    refs[id] = new HTMLElement();
                    refs[id].querySelector = find;
                  }
                  const state = {
                    savedLibrary: { items: [], query: "", tag: "", type: "", sort: "title", selectedSlug: "", loaded: true },
                    savedPreview: { requestId: 0 }, savedPreviewEdit: {}, deleteDialog: {}, createTags: [],
                    savedPreviewDiscardDialog: {}, ...status,
                  };
                  const text = (value) => String(value || "").trim();
                  const tags = (value) => value || [];
                  const named = {
                    normalizeUiText: text, normalizeSourceText: text, libraryTagKey: text,
                    buildLibraryTagCatalog: () => [], canonicalizeLibraryTags: tags, normalizeLibraryTags: tags,
                    normalizePracticeLines: tags, tagEditorValues: tags,
                  };
                  const controller = createSavedLibraryController({
                    state, refs, viewport: { requestAnimationFrame() {} },
                    root: {
                      querySelector: find, addEventListener() {},
                      createElement: () => new HTMLElement(), createTextNode: (value) => ({ textContent: value }),
                    },
                    callbacks: new Proxy(named, { get: (target, name) => target[name] || (() => "") }),
                    api: {
                      async addSampleLibraryItems() {
                        if (error) throw new Error(error);
                        saved = ["a", "b"];
                      },
                      async listLibraryItems() { return { items: saved.map((slug) => ({ slug, title: slug, lines: [] })) }; },
                      async loadLibraryItem(slug) { return { slug, title: slug, lines: [] }; },
                    },
                  });
                  controller.bindEvents();
                  controller.renderSavedPreview();
                  const screen = refs.savedPreviewEmpty.hidden ? null
                    : [refs.savedPreviewEmptyHeading.textContent, !find("#savedPreviewDownloadsButton").hidden];
                  if (status.serverStatus?.phone_connection) return refs.savedPreviewEmptyText.textContent;
                  if (Object.keys(status).length) return screen;
                  const button = find("#savedPreviewAddSamplesButton");
                  button.textContent = "Add sample texts";
                  const pending = button.listeners.click({ currentTarget: button });
                  const busy = button.disabled;
                  await pending;
                  return {
                    busy, disabled: button.disabled, label: button.textContent,
                    items: state.savedLibrary.items.map((item) => item.slug),
                    selected: state.savedLibrary.selectedSlug,
                    status: refs.savedPreviewStatus.textContent,
                  };
                }
                console.log(JSON.stringify({
                  added: await clickAddSamples("", []),
                  empty: await clickAddSamples("Disk full", []),
                  lostReply: await clickAddSamples("No reply", ["a", "b"]),
                  screens: await Promise.all([
                    [true, { status: { ready: false } }],
                    [true, { status: { ready: true } }],
                    [true, { status: null, loading: true }],
                    [true, { status: { operation: { phase: "error" } } }],
                    [false, { status: { ready: false } }],
                  ].map(([local_app_request, localProvider]) =>
                    clickAddSamples("", [], { serverStatus: { local_app_request }, localProvider }))),
                  phone: await clickAddSamples("", [], { serverStatus: { phone_connection: true } }),
                }));
            """
        )
        done = {"busy": True, "disabled": False, "label": "Add sample texts"}
        self.assertEqual(result["added"], {**done, "items": ["a", "b"], "selected": "a", "status": ""})
        self.assertEqual(result["empty"], {**done, "items": [], "selected": "", "status": "Disk full"})
        self.assertEqual(result["lostReply"], {**done, "items": ["a", "b"], "selected": "", "status": "No reply"})
        # Missing downloads come first; not while loading, after an error or on other devices.
        empty = ["Your library is empty", False]
        self.assertEqual(result["screens"], [["Welcome to Sprechly", True], empty, None, empty, empty])
        # A phone can't create texts.
        self.assertIn("on your computer", result["phone"])

    def test_delete_dialog_names_the_text_once_and_says_it_is_permanent(self):
        result = self.run_node_script(
            """
                for (const name of ["HTMLElement", "HTMLInputElement", "HTMLSelectElement", "HTMLButtonElement"]) {
                  globalThis[name] = class {};
                }
                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                globalThis.HTMLDialogElement = class extends HTMLElement {
                  constructor() { super(); this.open = false; }
                  showModal() { this.open = true; }
                };
                const title = new HTMLElement(), text = new HTMLElement(), dialog = new HTMLDialogElement();
                const item = { slug: "a", title: "Am Bahnhof", tags: [], lines: [{ audio_url: "/a.mp3" }] };
                const state = {
                  savedLibrary: { items: [item], query: "", tag: "", type: "", sort: "recent", selectedSlug: "a", loaded: true },
                  savedPreview: { item }, savedPreviewEdit: {}, deleteDialog: {},
                };
                const controller = createSavedLibraryController({
                  state,
                  refs: { deleteSavedDialog: dialog, deleteSavedDialogTitle: title, deleteSavedDialogText: text },
                  callbacks: { normalizeUiText: (value) => String(value || ""), unsavedPracticeWork: () => "recording" },
                  root: {},
                  viewport: { requestAnimationFrame() {} },
                });
                controller.openDeleteSavedDialog();
                const original = text.textContent;
                state.currentItem = item;
                controller.openDeleteSavedDialog();
                console.log(JSON.stringify({ title: title.textContent, text: original, warning: text.textContent }));
            """
        )
        self.assertEqual(result["title"], "Delete this text?")
        self.assertEqual(result["text"], "“Am Bahnhof” and its audio will be deleted permanently. This can’t be undone.")
        self.assertIn("discard your recording", result["warning"])

    def test_saved_item_audio_keeps_its_server_version_over_the_item_timestamp(self):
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

                const keys = (item) => item.lines.map((line) => line.audio_cache_key || "");
                const item = controller.normalizeSavedLibraryItem({
                  slug: "demo",
                  updated_at: "2026-10-23T10:00:00Z",
                  lines: [
                    { id: 1, german: "Eins.", audio_url: "/a/1.mp3", audio_version: "file-v1" },
                    { id: 2, german: "Zwei.", audio_url: "/a/2.mp3" },
                    { id: 3, german: "Drei.", audio_url: "" },
                  ],
                });
                // Normalizing again after an edit keeps the file version and refreshes the fallback.
                const edited = controller.normalizeSavedLibraryItem({
                  ...item,
                  updated_at: "2026-10-23T11:00:00Z",
                  lines: item.lines.map((line) => (line.audio_url ? { ...line, audio_cache_key: "stale" } : line)),
                });

                console.log(JSON.stringify({ first: keys(item), edited: keys(edited) }));
            """
        )

        self.assertEqual(result["first"], ["file-v1", "2026-10-23T10:00:00Z", ""])
        self.assertEqual(result["edited"], ["file-v1", "2026-10-23T11:00:00Z", ""])

    def test_local_tts_saved_item_defaults_to_slower_playback(self):
        result = self.run_node_script(
            """
                const {
                  playbackSpeedDefaultForSavedItem,
                  savedItemUsesLocalTts,
                } = await import("./static/js/library/audio-provider.js");

                console.log(JSON.stringify({
                  local: playbackSpeedDefaultForSavedItem({ audio_provider: "thorsten_libretranslate" }),
                  thorsten: playbackSpeedDefaultForSavedItem({
                    audio_provider: "thorsten_libretranslate", voice: "thorsten-high",
                  }),
                  supertonic: playbackSpeedDefaultForSavedItem({
                    audio_provider: "thorsten_libretranslate", voice: "supertonic-man",
                  }),
                  openai: playbackSpeedDefaultForSavedItem({ audio_provider: "" }),
                  legacy: playbackSpeedDefaultForSavedItem({}),
                  localMatch: savedItemUsesLocalTts({ audio_provider: "thorsten_libretranslate" }),
                }));
            """
        )

        self.assertEqual((result["local"], result["thorsten"]), (0.8, 0.8))
        # The Supertonic voices already speak at a normal pace.
        self.assertEqual(result["supertonic"], 1)
        self.assertEqual(result["openai"], 1)
        self.assertEqual(result["legacy"], 1)
        self.assertTrue(result["localMatch"])

    def test_playback_speed_is_remembered_per_mode_and_kind_of_audio(self):
        result = self.run_node_script(
            """
                const stored = new Map();
                globalThis.window = { localStorage: {
                  getItem: (key) => stored.get(key) ?? null, setItem: (key, value) => stored.set(key, value),
                } };
                const { persistPlaybackSpeed, rememberedPlaybackSpeed } =
                  await import("./static/js/library/audio-provider.js");
                const local = { has_audio: true, audio_provider: "thorsten_libretranslate" };
                const other = { has_audio: true };
                const supertonic = { ...local, voice: "supertonic-woman" };
                persistPlaybackSpeed(local, "1.1");
                persistPlaybackSpeed(other, 0.7000000000000001, { speech: true });
                console.log(JSON.stringify([
                  rememberedPlaybackSpeed(supertonic), rememberedPlaybackSpeed(supertonic, { speech: true }),
                  rememberedPlaybackSpeed(local), rememberedPlaybackSpeed(local, { speech: true }),
                  rememberedPlaybackSpeed(other), rememberedPlaybackSpeed(other, { speech: true }),
                  rememberedPlaybackSpeed({}, { speech: true }),
                ]));
            """
        )
        self.assertEqual(result, [1, 0.7, 1.1, 0.8, 1, 0.7, 1])

    def test_voices_have_readable_names(self):
        result = self.run_node_script(
            """
                const { voiceLabel } = await import("./static/js/library/audio-provider.js");
                const voices = ["supertonic-woman", "supertonic-man-2", "thorsten-medium", "thorsten", "alloy", "", null];
                console.log(JSON.stringify(voices.map(voiceLabel)));
            """
        )
        self.assertEqual(result, ["Supertonic, woman", "Supertonic, man 2", "Thorsten Medium", "Thorsten", "Alloy", "", ""])

    def test_library_pending_meanings_follow_word_count_and_disappear_at_zero(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() { this.children = []; this.dataset = {}; this.className = ""; this.copy = ""; }
                  set textContent(value) { this.copy = String(value); this.children = []; }
                  get textContent() { return this.copy + this.children.map((child) => child.textContent).join(""); }
                  set innerHTML(value) { this.copy = ""; this.children = []; }
                  get childElementCount() { return this.children.length; }
                  append(...children) { this.children.push(...children); }
                  setAttribute() {}
                };
                globalThis.HTMLInputElement = class extends HTMLElement {};
                globalThis.HTMLSelectElement = class extends HTMLElement {};
                globalThis.HTMLButtonElement = class extends HTMLElement {};
                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const item = {
                  slug: "demo", title: "Demo", word_count: 120, pending_meaning_count: 4,
                  tags: [], has_audio: false,
                };
                const list = new HTMLElement();
                const controller = createSavedLibraryController({
                  state: {
                    savedLibrary: { items: [item], query: "", tag: "", sort: "title", selectedSlug: "" },
                    savedPreviewEdit: {},
                  },
                  refs: { savedLibraryList: list },
                  callbacks: {
                    buildLibraryTagCatalog: () => [], libraryTagKey: (value) => String(value || ""),
                    scheduleSavedLibraryLayoutUpdate() {},
                  },
                  root: {
                    createElement: () => new HTMLElement(),
                    createTextNode: (textContent) => ({ textContent }),
                  },
                  viewport: {},
                });
                const findCount = (element) => element.className === "saved-library-count"
                  ? element : (element.children || []).map(findCount).find(Boolean);
                const labels = [];
                for (const count of [4, 1, 0]) {
                  item.pending_meaning_count = count;
                  controller.renderSavedLibraryList();
                  labels.push(findCount(list).textContent);
                }
                console.log(JSON.stringify({ labels }));
            """
        )
        # The two parts are spaced by CSS, with no "•" to strand when they wrap.
        self.assertEqual(result["labels"], [
            "120 words4 meanings pending",
            "120 words1 meaning pending",
            "120 words",
        ])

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
        self.assertFalse(result["disabled"])
        self.assertEqual(result["href"], "")
        self.assertEqual(result["title"], "")
        self.assertEqual(result["ariaLabel"], "Source: Interview notes from class")

    def test_saved_preview_plain_text_source_click_toggles_bubble(self):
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
                  removeAttribute(name) {
                    delete this.attributes[name];
                  }
                  addEventListener(type, handler) {
                    (this.listeners ||= {})[type] = [...((this.listeners || {})[type] || []), handler];
                  }
                  dispatch(type, event = {}) {
                    for (const handler of (this.listeners || {})[type] || []) {
                      handler({ target: this, preventDefault() {}, stopPropagation() {}, ...event });
                    }
                  }
                  getClientRects() {
                    return this.layoutHidden ? [] : [{}];
                  }
                  contains(node) {
                    return node === this || (this.children || []).includes(node);
                  }
                  focus() {
                    this.focused = true;
                  }
                };
                globalThis.Node = globalThis.HTMLElement;
                globalThis.Element = globalThis.HTMLElement;
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const savedPreviewSourceButtonWrap = new HTMLElement();
                const savedPreviewSourceButton = new HTMLButtonElement();
                const savedPreviewSourceBubble = new HTMLElement();
                savedPreviewSourceButtonWrap.children = [savedPreviewSourceButton, savedPreviewSourceBubble];
                const root = new HTMLElement();
                root.createElement = () => new HTMLElement();
                const outside = new HTMLElement();
                const opened = [];
                let controllerState;
                const controller = createSavedLibraryController({
                  state: controllerState = {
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
                    savedPreviewSourceBubble,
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
                  root,
                  viewport: { open(url) { opened.push(url); } },
                });

                controller.bindEvents();
                controller.renderSavedPreview();

                const snapshot = () => ({
                  bubbleHidden: savedPreviewSourceBubble.hidden,
                  bubbleText: savedPreviewSourceBubble.textContent,
                  expanded: savedPreviewSourceButton.attributes["aria-expanded"],
                  title: savedPreviewSourceButton.title,
                  wrapTitle: savedPreviewSourceButtonWrap.title,
                });
                const steps = { initial: snapshot() };
                savedPreviewSourceButton.dispatch("click");
                steps.afterClick = snapshot();
                root.dispatch("click", { target: savedPreviewSourceButton });
                steps.rootClickOnButton = snapshot();
                savedPreviewSourceButton.dispatch("click");
                steps.afterSecondClick = snapshot();
                savedPreviewSourceButton.dispatch("click");
                root.dispatch("click", { target: outside });
                steps.afterOutsideClick = snapshot();
                savedPreviewSourceButton.dispatch("click");
                root.dispatch("keydown", { key: "Escape" });
                steps.afterEscape = snapshot();
                steps.focusedAfterEscape = Boolean(savedPreviewSourceButton.focused);
                steps.opened = opened;

                // Another item with the same source text starts closed.
                savedPreviewSourceButton.dispatch("click");
                controllerState.savedPreview.item = {
                  ...controllerState.savedPreview.item,
                  slug: "other-item",
                };
                controllerState.savedLibrary.selectedSlug = "other-item";
                controller.renderSavedPreview();
                steps.afterItemSwitch = snapshot();

                // With the Library hidden, Escape closes the bubble but is left to other handlers.
                savedPreviewSourceButton.dispatch("click");
                savedPreviewSourceButton.focused = false;
                savedPreviewSourceButtonWrap.layoutHidden = true;
                let stopped = false;
                root.dispatch("keydown", { key: "Escape", stopPropagation() { stopped = true; } });
                steps.afterHiddenEscape = snapshot();
                steps.hiddenEscapeStopped = stopped;
                steps.focusedAfterHiddenEscape = Boolean(savedPreviewSourceButton.focused);

                // Hover shows the bubble as the tooltip; a click keeps it, a second click hides it
                // until the pointer leaves.
                savedPreviewSourceButtonWrap.layoutHidden = false;
                savedPreviewSourceButtonWrap.dispatch("pointerenter", { pointerType: "touch" });
                steps.afterTouchEnter = snapshot();
                savedPreviewSourceButtonWrap.dispatch("pointerenter", { pointerType: "mouse" });
                steps.afterHover = snapshot();
                savedPreviewSourceButton.dispatch("click");
                steps.afterHoverClick = snapshot();
                savedPreviewSourceButtonWrap.dispatch("pointerleave");
                steps.afterLeavePinned = snapshot();
                savedPreviewSourceButtonWrap.dispatch("pointerenter", { pointerType: "mouse" });
                savedPreviewSourceButton.dispatch("click");
                steps.afterUnpinUnderPointer = snapshot();
                savedPreviewSourceButtonWrap.dispatch("pointerleave");
                savedPreviewSourceButtonWrap.dispatch("pointerenter", { pointerType: "mouse" });
                steps.afterReenter = snapshot();
                savedPreviewSourceButton.focused = false;
                let hoverEscapeStopped = false;
                root.dispatch("keydown", { key: "Escape", stopPropagation() { hoverEscapeStopped = true; } });
                steps.afterHoverEscape = snapshot();
                steps.hoverEscapeStopped = hoverEscapeStopped;
                steps.focusedAfterHoverEscape = Boolean(savedPreviewSourceButton.focused);
                console.log(JSON.stringify(steps));
            """
        )

        closed = {
            "bubbleHidden": True,
            "bubbleText": "",
            "expanded": "false",
            "title": "",
            "wrapTitle": "",
        }
        opened = {
            "bubbleHidden": False,
            "bubbleText": "Interview notes from class",
            "expanded": "true",
            "title": "",
            "wrapTitle": "",
        }
        hovered = {**opened, "expanded": "false"}
        self.assertEqual(result["initial"], closed)
        self.assertEqual(result["afterClick"], opened)
        self.assertEqual(result["rootClickOnButton"], opened)
        self.assertEqual(result["afterSecondClick"], closed)
        self.assertEqual(result["afterOutsideClick"], closed)
        self.assertEqual(result["afterEscape"], closed)
        self.assertTrue(result["focusedAfterEscape"])
        self.assertEqual(result["opened"], [])
        self.assertEqual(result["afterItemSwitch"], closed)
        self.assertEqual(result["afterHiddenEscape"], closed)
        self.assertFalse(result["hiddenEscapeStopped"])
        self.assertFalse(result["focusedAfterHiddenEscape"])
        self.assertEqual(result["afterTouchEnter"], closed)
        self.assertEqual(result["afterHover"], hovered)
        self.assertEqual(result["afterHoverClick"], opened)
        self.assertEqual(result["afterLeavePinned"], opened)
        self.assertEqual(result["afterUnpinUnderPointer"], closed)
        self.assertEqual(result["afterReenter"], hovered)
        self.assertEqual(result["afterHoverEscape"], closed)
        self.assertFalse(result["hoverEscapeStopped"])
        self.assertFalse(result["focusedAfterHoverEscape"])

    def test_saved_preview_hides_source_button_without_any_source(self):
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
                        source_kind: "",
                        youtube_url: "",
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

        self.assertTrue(result["hidden"])
        self.assertTrue(result["disabled"])
        self.assertEqual(result["href"], "")
        self.assertEqual(result["title"], "")

    def test_saving_details_keeps_a_tag_typed_but_not_added(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.value = "";
                    this.textContent = "";
                    this.hidden = false;
                    this.disabled = false;
                    this.title = "";
                    this.dataset = {};
                    this.listeners = {};
                    this.classList = { toggle() {}, add() {}, remove() {} };
                  }
                  setAttribute() {}
                  append() {}
                  focus() {}
                  addEventListener(type, listener) { this.listeners[type] = listener; }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const { createSavedLibraryController } = await import("./static/js/library/saved.js");
                const { createLibraryTagsController } = await import("./static/js/library/tags.js");
                const item = { slug: "cafe", title: "Im Cafe", source: "", tags: ["Alltag"], lines: [] };
                const state = {
                  savedLibrary: { disabled: false, items: [item], selectedSlug: "cafe", query: "", tag: "", sort: "" },
                  savedPreview: { item, loading: false, message: "" },
                  savedPreviewEdit: { editing: false, saving: false, title: "", source: "", tags: [], initialTags: [] },
                  savedPreviewDiscardDialog: { open: false, requestedSlug: "", returnFocus: null },
                  deleteDialog: { pending: false },
                };
                const tags = createLibraryTagsController({ state });
                const input = new HTMLInputElement();
                const editButton = new HTMLButtonElement();
                const cancelButton = new HTMLButtonElement();
                const saveButton = new HTMLButtonElement();
                const updates = [];
                let fail = true;
                let confirms = 0;
                const refs = {
                  savedPreviewTagsInput: input,
                  editSavedButton: editButton,
                  backSavedPreviewButton: cancelButton,
                  saveSavedPreviewButton: saveButton,
                  loadSavedButton: new HTMLButtonElement(),
                  savedPreviewAddTagButton: new HTMLButtonElement(),
                };
                for (const name of ["savedPreviewStatus", "savedPreviewSection", "savedPreviewEditSection",
                  "savedPreviewTitle", "savedPreviewText", "savedPreviewActions"]) {
                  refs[name] = new HTMLElement();
                }
                const controller = createSavedLibraryController({
                  state,
                  api: {
                    async updateLibraryItem(payload) {
                      updates.push(payload);
                      if (fail) throw new Error("Offline.");
                      return { ...item, ...payload };
                    },
                  },
                  refs,
                  callbacks: {
                    ...tags,
                    normalizePracticeLines(lines) { return lines || []; },
                    normalizeSourceText(source) { return String(source || "").trim(); },
                    normalizeUiText(text) { return String(text || "").trim(); },
                    renderTagEditor() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    sourceLinkHref() { return ""; },
                    syncSetupViewButtons() {},
                  },
                  root: { createElement() { return new HTMLElement(); }, contains() { return true; }, addEventListener() {} },
                  viewport: {
                    requestAnimationFrame(callback) { callback(); },
                    confirm() { confirms += 1; return false; },
                    addEventListener() {},
                  },
                });
                controller.bindEvents();
                const settle = async () => { for (let i = 0; i < 20; i += 1) await Promise.resolve(); };
                const steps = {};

                editButton.listeners.click();
                steps.saveDisabledAtFirst = saveButton.disabled;
                input.value = "Grammatik";
                input.listeners.input();
                steps.saveDisabledAfterTyping = saveButton.disabled;
                cancelButton.listeners.click();
                await settle();
                steps.cancelAsks = confirms;
                steps.stillTyped = input.value;

                saveButton.listeners.click();
                await settle();
                steps.sentTags = updates[0].tags;
                steps.keptAfterFailure = state.savedPreviewEdit.tags;
                fail = false;
                saveButton.listeners.click();
                await settle();
                steps.savedTags = updates[1].tags;
                steps.editing = state.savedPreviewEdit.editing;
                input.value = "left over";
                editButton.listeners.click();
                steps.inputOnReopen = input.value;
                console.log(JSON.stringify(steps));
            """
        )

        self.assertEqual(result, {
            "saveDisabledAtFirst": True,
            "saveDisabledAfterTyping": False,
            "cancelAsks": 1,
            "stillTyped": "Grammatik",
            "sentTags": ["Alltag", "Grammatik"],
            "keptAfterFailure": ["Alltag", "Grammatik"],
            "savedTags": ["Alltag", "Grammatik"],
            "editing": False,
            "inputOnReopen": "",
        })


if __name__ == "__main__":
    unittest.main()
