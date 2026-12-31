import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STATIC_JS_DIR = ROOT / "static" / "js"
STATIC_CSS_DIR = ROOT / "static" / "css"


class AssetReferenceParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.script_sources = []
        self.module_script_sources = []
        self.stylesheets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.script_sources.append(attrs["src"])
            if attrs.get("type") == "module":
                self.module_script_sources.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet" and attrs.get("href"):
            self.stylesheets.append(attrs["href"])


def parse_html_assets():
    parser = AssetReferenceParser()
    parser.feed((ROOT / "index.html").read_text(encoding="utf-8"))
    return parser


def js_static_imports(source):
    imports = []
    pending = []

    for line in source.splitlines():
        if not pending and not line.lstrip().startswith("import "):
            continue

        pending.append(line)
        if ";" not in line:
            continue

        statement = "\n".join(pending)
        pending = []
        match = re.search(r'\bfrom\s+["\']([^"\']+)["\']', statement)
        if not match:
            match = re.search(r'^\s*import\s+["\']([^"\']+)["\']', statement)
        if match:
            imports.append(match.group(1))

    return imports


def css_imports(source):
    return re.findall(r'@import\s+url\(["\']?([^"\')]+)["\']?\)', source)


def resolve_graph(entrypoint, root, import_parser):
    seen = set()
    pending = [entrypoint]

    while pending:
        path = pending.pop()
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)

        source = resolved.read_text(encoding="utf-8")
        for specifier in import_parser(source):
            if not specifier.startswith("."):
                raise AssertionError(f"{resolved.relative_to(ROOT)} imports non-relative asset {specifier!r}")
            dependency = (resolved.parent / specifier).resolve()
            dependency.relative_to(root)
            if not dependency.is_file():
                raise AssertionError(f"{resolved.relative_to(ROOT)} imports missing asset {specifier!r}")
            pending.append(dependency)

    return seen


class FrontendAssetTests(unittest.TestCase):
    def test_practice_switches_and_dictionary_settings(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        repeat = index.split('id="controlPanelContent"')[1].split('id="speechControlPanel"')[0]
        speech = index.split('class="speech-control-settings"')[1].split('id="notesPanelContent"')[0]
        settings = index.split('id="appInfoGroupPractice"')[1].split('id="appInfoGroupDisplay"')[0]
        for panel, buttons in (
            (repeat, ("repeatEnglishToggleButton", "grammarMainToggleButton", "grammarTranscriptToggleButton")),
            (speech, ("speechEnglishToggleButton", "speechGrammarToggleButton")),
        ):
            for button in buttons:
                self.assertIn(f'id="{button}" class="switch"', panel)
                self.assertEqual(index.count(f'id="{button}"'), 1)
        self.assertIn('id="grammarLegendButton"', settings)
        self.assertEqual(index.count('id="grammarLegendButton"'), 1)

    def test_library_filter_allows_both_a_type_and_a_tag(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertRegex(index, r'<select id="savedTagPicker"[^>]*\bmultiple\b')
        self.assertRegex(index, r'id="savedTagPickerMenu"[^>]*aria-multiselectable="true"')
        self.assertIn('id="savedPreviewClearFiltersButton"', index)

    def test_vocab_review_prompt_uses_horizontal_space_before_vertical_space(self):
        vocab_js = (STATIC_JS_DIR / "vocab" / "deck.js").read_text(encoding="utf-8")
        vocab_css = (STATIC_CSS_DIR / "features" / "vocab.css").read_text(encoding="utf-8")

        self.assertNotIn("What does this mean?", vocab_js)
        self.assertNotIn("vocab-review-hint", vocab_css)
        self.assertIn("width: min(960px, 100%);", vocab_css)
        self.assertIn("width: fit-content;", vocab_css)
        self.assertIn("min-width: min(680px, 100%);", vocab_css)
        self.assertIn("gap: clamp(20px, 2.4vh, 28px);", vocab_css)
        self.assertIn("flex: 0 0 auto;\n  justify-content: flex-start;", vocab_css)
        self.assertIn("sentenceLength > 240", vocab_js)
        self.assertIn("sentenceLength > 140", vocab_js)
        self.assertIn("overflow: auto;", vocab_css)
        self.assertIn("justify-content: flex-start;\n  margin-block: auto;", vocab_css)
        self.assertIn(".vocab-review-prompt-sentence.is-long", vocab_css)
        self.assertIn(".vocab-review-prompt-sentence.is-very-long", vocab_css)

    def test_fullscreen_header_shows_a_local_24_hour_clock(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        app = (STATIC_JS_DIR / "app.js").read_text(encoding="utf-8")
        dom = (STATIC_JS_DIR / "dom.js").read_text(encoding="utf-8")
        layout_css = (STATIC_CSS_DIR / "layout.css").read_text(encoding="utf-8")

        self.assertIn(
            'id="appFullscreenClock" class="app-fullscreen-clock" aria-label="Current time" hidden',
            index,
        )
        self.assertIn(
            'id="appFullscreenClock" class="app-fullscreen-clock" aria-label="Current time" hidden></time>\n'
            '          <button id="appFullscreenButton"',
            index,
        )
        self.assertIn('class="theme-clock-control"', index)
        self.assertIn('appFullscreenClock: queryOne(root, "#appFullscreenClock")', dom)
        self.assertIn('return `${hours}:${minutes}`;', app)
        self.assertIn("appFullscreenClock.hidden = !active;", app)
        self.assertIn("syncAppFullscreenClock(active);", app)
        self.assertIn("millisecondsUntilNextMinute + 25", app)
        self.assertIn(".app-fullscreen-clock[hidden]", layout_css)
        self.assertIn("font-variant-numeric: tabular-nums;", layout_css)
        self.assertIn("border-left: 1px solid var(--theme-switch-border);", layout_css)
        self.assertIn("--app-header-action-height: 54px;", layout_css)
        self.assertIn("height: var(--app-header-action-height);", layout_css)
        self.assertIn("border-radius: 0 999px 999px 0;", layout_css)
        self.assertIn("background: transparent;\n  color: var(--theme-switch-text);", layout_css)
        self.assertIn(
            ".app-fullscreen-clock[hidden] + .app-fullscreen-button {\n  margin-left: 12px;",
            layout_css,
        )

    def test_listening_mode_is_persisted_and_blocks_practice_tracking(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        app = (STATIC_JS_DIR / "app.js").read_text(encoding="utf-8")
        dom = (STATIC_JS_DIR / "dom.js").read_text(encoding="utf-8")
        preferences = (STATIC_JS_DIR / "preferences.js").read_text(encoding="utf-8")
        practice_css = (STATIC_CSS_DIR / "features" / "practice.css").read_text(encoding="utf-8")

        repeat = index.split('id="controlPanelContent"')[1].split('id="speechControlPanel"')[0]
        speech = index.split('class="speech-control-settings"')[1].split('id="notesPanelContent"')[0]
        for panel, recording, listening in (
            (repeat, "recordingToggleButton", "appInfoListeningModeToggle"),
            (speech, "speechRecordingToggleButton", "speechListeningModeToggle"),
        ):
            buttons = re.findall(r'<button id="([^"]+)"', panel)
            self.assertEqual(buttons[buttons.index(recording) + 1], listening)
            self.assertIn('data-listening-mode', panel)
            self.assertIn('aria-describedby="appInfoListeningModeDescription"', panel)
        self.assertEqual(index.count('data-listening-mode'), 3)
        self.assertIn('id="practiceTabListeningModeIcon"', index)
        self.assertIn('class="practice-tab-listening-mode-icon" aria-hidden="true"', index)
        self.assertIn('id="timePausedNote"', index)
        self.assertIn('timePausedNote: queryOne(root, "#timePausedNote")', dom)
        self.assertIn("timePausedNote.hidden = !enabled", app)
        self.assertIn('LISTENING_MODE_STORAGE_KEY = "sprechly-listening-mode"', preferences)
        self.assertIn('storedBooleanPreference(LISTENING_MODE_STORAGE_KEY, false)', app)
        self.assertIn('persistBooleanPreference(LISTENING_MODE_STORAGE_KEY, nextEnabled)', app)
        self.assertIn('listeningModeToggles: queryAll(root, "[data-listening-mode]")', dom)
        self.assertIn('practiceTabListeningModeIcon: queryOne(root, "#practiceTabListeningModeIcon")', dom)

        controls = (STATIC_CSS_DIR / "components" / "controls.css").read_text(encoding="utf-8")
        self.assertIn(".session-ended .toggle-card:not(:has(> [data-listening-mode]))", controls)
        self.assertIn("practicePlaybackController.setListeningMode(nextEnabled)", app)
        self.assertIn("practicePlaybackController.repeatSpeakingSeconds()", app)
        log = app.split("async function logSpeakingWindow(")[1].split("\n}\n")[0]
        self.assertNotIn("state.listeningModeEnabled", log)
        self.assertLess(log.index("if (!speakingSeconds)"), log.index("statsLogQueue.enqueue({"))
        self.assertIn("sendSpeakingWindow(getSprechlyApi(), payload, applyLibraryPractice, onLogged)", app)
        speech_timer = app.split("function startSpeechStatsTimer()")[1].split("\n}\n")[0]
        self.assertIn("state.listeningModeEnabled", speech_timer)
        tabs_css = (STATIC_CSS_DIR / "components" / "tabs.css").read_text(encoding="utf-8")
        self.assertIn(".practice-tab-listening-mode-icon", tabs_css)
        self.assertNotIn("listening-mode-indicator", practice_css)

    def test_practice_header_keeps_title_on_one_line_in_both_modes(self):
        css = (STATIC_CSS_DIR / "features" / "practice.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.practice-status-row\s*\{[^}]*flex-wrap: wrap")
        self.assertRegex(css, r"(?m)^\.session-title\s*\{[^}]*text-overflow: ellipsis;\s*white-space: nowrap")
        self.assertRegex(css, r"(?m)^\.practice-status-copy\s*\{[^}]*flex: 1 1 0;[^}]*min-width: 0;")

    def test_vocab_utility_actions_use_accessible_icon_buttons(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")

        self.assertIn(
            'id="vocabAddButton" class="vocab-deck-icon-button" type="button"\n'
            '              aria-label="Add vocabulary card" title="Add vocabulary card">',
            index,
        )

    def test_manual_vocab_dialog_exposes_prompt_copy_and_markdown_preview(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")

        self.assertIn('id="addVocabDialog"', index)
        self.assertIn('id="addVocabWordInput" type="text"', index)
        self.assertNotIn('id="addVocabExampleInput"', index)
        self.assertIn('id="addVocabMeaningInput" class="add-vocab-meaning-input"', index)
        self.assertIn(
            'id="addVocabCopyPromptButton" class="add-vocab-copy-prompt-button" type="button"',
            index,
        )
        self.assertIn(
            'id="addVocabPreviewButton" class="add-vocab-view-button add-vocab-preview-button" type="button"',
            index,
        )
        self.assertIn('aria-pressed="false"', index)
        self.assertIn('id="confirmAddVocabButton" type="submit" class="primary"', index)
        self.assertIn('id="addVocabAskAiButton" class="add-vocab-generate-button" type="button"', index)
        for element_id in (
            "addVocabModeAiButton", "addVocabModeWriteButton", "addVocabWriteButton",
            "addVocabRegenerateButton", "addVocabGeneratePane", "addVocabGenerateHint", "addVocabAskAiLabel",
        ):
            self.assertIn(f'id="{element_id}"', index)
        self.assertIn('class="add-vocab-copied-icon"', index)
        # app.js destructures the DOM refs, then hands the deck its own list.
        dom = (ROOT / "static/js/dom.js").read_text(encoding="utf-8")
        app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
        deck_refs = app.split("const vocabDeckRefs = {", 1)[1].split("};", 1)[0]
        for name in re.findall(r"^    (\w*AddVocab\w*|addVocab\w+): queryOne", dom, re.MULTILINE):
            self.assertIn(f"  {name},\n", deck_refs)
        # Basket words copy the AI prompt as the dialog opens.
        open_add_cards = app.split("openAddCards: (basketItems) => {", 1)[1].split("return { opened: true };", 1)[0]
        self.assertIn("void vocabDeckController.copyAddVocabPrompt();", open_add_cards)
        self.assertIn(
            'id="confirmAddVocabButton" type="submit" class="primary">Save card</button>',
            index,
        )
        self.assertNotIn(">Create Card</button>", index)

    def test_conversation_help_examples_stay_visible(self):
        css = (STATIC_CSS_DIR / "features" / "library.css").read_text(encoding="utf-8")
        rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        help_code = [body for selectors, body in rules if ".saved-create-conversation-help code" in selectors]
        self.assertTrue(help_code)
        for body in help_code:
            self.assertNotIn("display: none", body)

    def test_only_the_hidden_attribute_hides_the_conversation_panel(self):
        # Local audio for a saved conversation shows it for "Keep speaker turns".
        css = (STATIC_CSS_DIR / "features" / "library.css").read_text(encoding="utf-8")
        hiding = [
            selector.strip()
            for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
            if "display: none" in body
            for selector in selectors.split(",")
            if selector.strip().endswith(("#createConversationPanel", "#createConversationPanel[hidden]"))
        ]
        self.assertEqual(hiding, ["#createConversationPanel[hidden]"])

    def test_time_logged_for_an_earlier_day_reaches_the_loaded_stats(self):
        app = (STATIC_JS_DIR / "app.js").read_text(encoding="utf-8")
        log = app[app.index("async function logSpeakingWindow("):]
        log = log[:log.index("\n}\n")]
        self.assertIn("applyDayBucketToLoadedStats(result.bucket, speakingSeconds - carriedSeconds)", log)

    def test_generating_audio_waits_for_a_running_create_job(self):
        app = (STATIC_JS_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("setupViewBusy: setupViewIsBusy()", app)

    def test_index_uses_final_module_and_css_entrypoints(self):
        assets = parse_html_assets()

        self.assertEqual(assets.module_script_sources, ["./static/js/main.js"])
        self.assertNotIn("./app.js", assets.script_sources)
        self.assertEqual(assets.stylesheets, ["./static/css/main.css"])
        self.assertNotIn("./styles.css", assets.stylesheets)

    def test_the_installed_app_has_every_file_of_the_page(self):
        project = (ROOT / "pyproject.toml").read_text(encoding="utf-8").split("[tool.setuptools.data-files]", 1)[1]
        packaged = set()
        for folder, patterns in re.findall(r'^"share/sprechly-assets/?([^"]*)" = (\[.*\])$', project, re.MULTILINE):
            for pattern in json.loads(patterns):
                self.assertEqual(folder, Path(pattern).parent.as_posix().removeprefix("."), pattern)
                packaged.update(ROOT.glob(pattern))
        missing = [path.relative_to(ROOT).as_posix() for folder in ("static", "assets")
                   for path in (ROOT / folder).rglob("*") if path.is_file() and path not in packaged]
        self.assertEqual(missing, [])

    def test_static_js_import_graph_is_resolvable_and_complete(self):
        reachable = resolve_graph(STATIC_JS_DIR / "main.js", STATIC_JS_DIR, js_static_imports)
        js_files = {path.resolve() for path in STATIC_JS_DIR.rglob("*.js")}

        self.assertEqual(js_files, reachable)

    def test_static_css_import_graph_is_resolvable_and_complete(self):
        reachable = resolve_graph(STATIC_CSS_DIR / "main.css", STATIC_CSS_DIR, css_imports)
        css_files = {path.resolve() for path in STATIC_CSS_DIR.rglob("*.css")}

        self.assertEqual(css_files, reachable)

    def test_frontend_bridge_globals_are_not_reintroduced(self):
        for path in sorted(STATIC_JS_DIR.rglob("*.js")):
            source = path.read_text(encoding="utf-8")

            with self.subTest(path=path.relative_to(ROOT)):
                self.assertNotIn("window.sprechly", source)
                self.assertIsNone(re.search(r"\binstall[A-Z][A-Za-z]+Bridge\b", source))


if __name__ == "__main__":
    unittest.main()
