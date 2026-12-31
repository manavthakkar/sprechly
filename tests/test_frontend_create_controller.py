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

    def test_youtube_creation_option_and_form_are_present(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        forms_css = (ROOT / "static" / "css" / "components" / "forms.css").read_text(encoding="utf-8")
        library_css = (ROOT / "static" / "css" / "features" / "library.css").read_text(encoding="utf-8")
        dialogs_css = (ROOT / "static" / "css" / "components" / "dialogs.css").read_text(encoding="utf-8")
        app_js = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")

        self.assertLess(index.index("chooseAudioTextButton"), index.index("chooseThorstenLibreButton"))
        self.assertLess(index.index("chooseThorstenLibreButton"), index.index("chooseSpeechTextButton"))
        self.assertLess(index.index("chooseSpeechTextButton"), index.index("chooseYoutubeButton"))
        self.assertLess(index.index("chooseYoutubeButton"), index.index("chooseEasyGermanButton"))
        self.assertLess(index.index("chooseEasyGermanButton"), index.index("chooseAiTextButton"))
        self.assertIn('id="savedLibraryAiView"', index)
        self.assertIn('chooseCreateType("ai")', app_js)
        self.assertIn("OpenAI TTS", index)
        self.assertIn("Local TTS", index)
        self.assertLess(index.index("generateAudioLocalProvider"), index.index("generateAudioOpenAiProvider"))
        self.assertIn('id="generateAudioLocalProvider" type="radio" name="generateAudioProvider" value="thorsten_libretranslate" checked', index)
        self.assertIn('id="generateAudioOpenAiProvider" type="radio" name="generateAudioProvider" value="openai"', index)
        self.assertIn('id="generateAudioOpenAiProvider"', index)
        self.assertIn('id="generateAudioLocalProvider"', index)
        self.assertIn('name="generateAudioProvider"', index)
        self.assertIn("generateAudioOpenAiProvider.checked = false;", app_js)
        self.assertIn("generateAudioLocalProvider.checked = true;", app_js)
        self.assertNotIn('id="chooseAudioTextButton" class="primary"', index)
        self.assertIn('id="chooseThorstenLibreButton" class="primary"', index)
        self.assertIn('id="createProviderLabel"', index)
        self.assertIn('id="createVoiceField"', index)
        self.assertIn('id="createVoiceLabel"', index)
        self.assertIn('id="createPromptField"', index)
        self.assertIn('id="downloadThorstenVoiceButton" type="button">Download Supertonic</button>', index)
        self.assertIn('id="youtubeTitleInput"', index)
        self.assertIn('id="youtubeUrlInput"', index)
        self.assertIn('id="youtubeTagsList"', index)
        self.assertIn('id="youtubeImportProgress"', index)
        self.assertIn('id="easyGermanAudioInput"', index)
        self.assertIn('id="easyGermanTranscriptInput"', index)
        self.assertIn('id="easyGermanTitleInput"', index)
        self.assertIn('id="easyGermanTagsList"', index)
        self.assertIn('id="startEasyGermanImportButton"', index)
        self.assertIn('input[type="url"]', forms_css)
        self.assertIn("#createConversationPanel[hidden]", library_css)
        self.assertIn('#savedLibraryCreateView[data-create-provider="thorsten_libretranslate"] #createPromptField', library_css)
        self.assertIn(".saved-create-local-provider-title.is-warning", library_css)
        self.assertIn(".generate-audio-provider-options", dialogs_css)
        self.assertIn("grid-template-columns: minmax(0, 1fr) minmax(280px, 340px);", library_css)
        self.assertIn(".saved-create-studio-layout", library_css)
        # Every create view shares the top bar, main column and sidebar layout.
        for view_id in (
            "savedLibraryCreateView",
            "savedLibrarySpeechView",
            "savedLibraryYoutubeView",
            "savedLibraryEasyGermanView",
            "savedLibraryAiView",
        ):
            view = index.split(f'id="{view_id}"', 1)[1].split("\n          </section>\n", 1)[0]
            self.assertIn("saved-create-topbar", view)
            self.assertIn("saved-create-studio-layout", view)
        self.assertIn(".saved-create-text-field", library_css)
        self.assertIn('chooseCreateType("easy-german")', app_js)
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr));", dialogs_css)
        self.assertNotIn(".create-choice-actions #chooseYoutubeButton", dialogs_css)

    def test_easy_german_controller_loads_title_uploads_files_and_opens_speech_mode(self):
        result = self.run_node_script(
            """
                class ClassList { toggle() {} }
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.value = "";
                    this.textContent = "";
                    this.files = [];
                    this.attributes = {};
                    this.dataset = {};
                    this.listeners = {};
                    this.classList = new ClassList();
                  }
                  addEventListener(name, listener) { this.listeners[name] = listener; }
                  setAttribute(name, value) { this.attributes[name] = String(value); }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.Element = HTMLElement;
                globalThis.DOMParser = class DOMParser {
                  parseFromString() {
                    return { querySelector: () => ({ textContent: "600: Hier klicken" }) };
                  }
                };
                globalThis.FormData = class FormData {
                  constructor() { this.values = new Map(); }
                  set(key, value) { this.values.set(key, value); }
                };

                const { createLibraryEasyGermanCreateController } = await import(
                  "./static/js/library/easy-german-create.js"
                );
                const title = new HTMLInputElement();
                const audio = new HTMLInputElement();
                audio.files = [{ name: "episode.mp3" }];
                const transcript = new HTMLInputElement();
                transcript.files = [{ name: "episode.html", text: async () => "<h1 id='title'>600</h1>" }];
                const tagsInput = new HTMLInputElement();
                tagsInput.value = "Neu";
                const start = new HTMLButtonElement();
                start.textContent = "Start import";
                const status = new HTMLElement();
                const calls = [];
                let uploaded = null;
                const state = {
                  easyGermanImport: { loading: false, status: "", error: false, requestId: 0, titleEdited: false },
                  easyGermanTags: ["Podcast"],
                  savedLibrary: { query: "old", tag: "old", selectedSlug: "" },
                };
                const controller = createLibraryEasyGermanCreateController({
                  state,
                  refs: {
                    easyGermanTitleInput: title,
                    easyGermanAudioInput: audio,
                    easyGermanTranscriptInput: transcript,
                    easyGermanTagsInput: tagsInput,
                    startEasyGermanImportButton: start,
                    easyGermanImportStatus: status,
                  },
                  api: {
                    createLibraryEasyGermanImport: async (form) => {
                      uploaded = form;
                      return { slug: "episode-600", title: "600: Hier klicken", lines: [] };
                    },
                  },
                  callbacks: {
                    loadItemIntoPractice: (_item, options) => calls.push(["practice", options.sessionType]),
                    refreshLibrary: async () => calls.push(["refresh"]),
                    renderTagEditor: () => {},
                    renderSavedLibraryList: () => calls.push(["render"]),
                    setActiveTab: (tab) => calls.push(["tab", tab]),
                    setEasyGermanTags: (tags) => { state.easyGermanTags = tags; },
                    setSavedPreviewItem: (item) => calls.push(["preview", item.slug]),
                    setSetupView: (view) => calls.push(["view", view]),
                    syncSetupViewButtons: () => {},
                    tagEditorValues: (tags, input) => [...tags, input.value],
                  },
                });

                await controller.populateTitleFromTranscript();
                const loadedTitle = title.value;
                await controller.startEasyGermanImport();
                console.log(JSON.stringify({
                  loadedTitle,
                  audioName: uploaded.values.get("audio").name,
                  transcriptName: uploaded.values.get("transcript").name,
                  tags: JSON.parse(uploaded.values.get("tags")),
                  calls,
                }));
            """
        )

        self.assertEqual(result["loadedTitle"], "600: Hier klicken")
        self.assertEqual(result["audioName"], "episode.mp3")
        self.assertEqual(result["transcriptName"], "episode.html")
        self.assertEqual(result["tags"], ["Podcast", "Neu"])
        self.assertIn(["practice", "speech"], result["calls"])
        self.assertIn(["tab", "practice"], result["calls"])

    AI_CONTROLLER_HARNESS = """
        class ClassList { toggle() {} }
        globalThis.HTMLElement = class HTMLElement {
          constructor() {
            this.value = "";
            this.textContent = "";
            this.checked = false;
            this.disabled = false;
            this.hidden = false;
            this.style = {};
            this.attributes = {};
            this.listeners = {};
            this.classList = new ClassList();
          }
          addEventListener(name, listener) { this.listeners[name] = listener; }
          setAttribute(name, value) { this.attributes[name] = String(value); }
        };
        globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
        globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};
        globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

        const { createLibraryAiCreateController } = await import("./static/js/library/ai-create.js");
        function radio(value) {
          const input = new HTMLInputElement();
          input.value = value;
          return input;
        }
        const description = new HTMLTextAreaElement();
        const badge = new HTMLElement();
        const local = radio("thorsten_libretranslate");
        const openai = radio("openai");
        const none = radio("none");
        const start = new HTMLButtonElement();
        start.textContent = "Generate";
        const status = new HTMLElement();
        const retry = new HTMLButtonElement();
        const calls = [];
        const state = {
          activeTab: "setup",
          setupView: "ai",
          serverStatus: SERVER_STATUS,
          aiText: {
            loading: false, status: "", error: false, requestId: 0, operationId: "",
            phase: "", current: 0, total: 0, localStatus: null,
          },
          savedLibrary: { query: "old", tag: "old", selectedSlug: "" },
        };
        const controller = createLibraryAiCreateController({
          state,
          refs: {
            chooseAiTextButton: { querySelector: () => badge },
            aiDescriptionInput: description,
            aiAudioLocal: local,
            aiAudioOpenAi: openai,
            aiAudioNone: none,
            startAiTextButton: start,
            aiTextStatus: status,
            aiAudioLocalRetryButton: retry,
          },
          api: {
            getLocalProviderStatus: async () => (LOCAL_STATUS),
            getLibraryTextCreateProgress: async (id) => (
              globalThis.progressImpl ? globalThis.progressImpl(id) : { phase: "writing" }
            ),
            createLibraryFromDescription: async (payload) => {
              calls.push(["create", payload.description, payload.provider, Boolean(payload.progress_id)]);
              if (globalThis.createImpl) return globalThis.createImpl(payload);
              return { slug: "generated", title: "Generiert", lines: [] };
            },
          },
          callbacks: {
            loadItemIntoPractice: (_item, options) => calls.push(["practice", options?.sessionType || "saved"]),
            refreshLibrary: async () => {
              calls.push(["refresh", state.aiText.loading]);
              globalThis.onRefresh?.();
              if (globalThis.failRefresh) throw new Error("offline");
            },
            renderSavedLibraryList: () => {},
            setActiveTab: (tab) => calls.push(["tab", tab]),
            setSavedPreviewItem: () => {},
            setSetupView: (view) => calls.push(["view", view]),
            syncSetupViewButtons: () => {},
          },
          // Timers only run when a test turns them on.
          viewport: {
            setTimeout: (fn, ms) => (globalThis.realTimers ? setTimeout(fn, 0) : 0),
            clearTimeout: (timer) => clearTimeout(timer),
          },
        });
        const settle = () => new Promise((resolve) => setTimeout(resolve, 20));
    """

    def test_ai_create_shows_text_charges_even_with_local_audio(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, ai_provider: 'api_key', api_key_present: true }"
        ).replace("LOCAL_STATUS", "{ voices: [{ ready: true }], libretranslate_ready: true }")
        result = self.run_node_script(script + """
            controller.openAiComposer();
            await settle();
            const key = { badge: badge.textContent, status: status.textContent };
            state.serverStatus.ai_provider = "chatgpt";
            controller.syncAiComposer();
            console.log(JSON.stringify({ key, badge: badge.textContent, status: status.textContent }));
        """)
        self.assertIn("Paid API key", result["key"]["badge"])
        self.assertIn("OpenAI bills", result["key"]["status"])
        self.assertEqual(result["badge"], "ChatGPT plan")
        self.assertEqual(result["status"], "")

    def test_ai_create_controller_defaults_to_local_and_opens_practice(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace(
            "LOCAL_STATUS", "{ voices: [{ voice: 'thorsten-high', ready: true }], translation: { ready: true } }"
        )
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const defaultChoice = { local: local.checked, none: none.checked, openaiDisabled: openai.disabled };
                description.value = "Drei Freunde planen ein Geschenk";
                controller.syncAiComposer();
                const startEnabled = !start.disabled;
                await controller.startAiText();
                console.log(JSON.stringify({ defaultChoice, startEnabled, calls, query: state.savedLibrary.query }));
            """
        )

        self.assertEqual(result["defaultChoice"], {"local": True, "none": False, "openaiDisabled": True})
        self.assertTrue(result["startEnabled"])
        self.assertIn(["create", "Drei Freunde planen ein Geschenk", "thorsten_libretranslate", True], result["calls"])
        self.assertIn(["practice", "saved"], result["calls"])
        self.assertIn(["tab", "practice"], result["calls"])
        # Loading stays on until the saved item has opened.
        self.assertIn(["refresh", True], result["calls"])
        self.assertEqual(result["query"], "")

    def test_ai_create_says_which_local_voices_will_speak(self):
        script = self.AI_CONTROLLER_HARNESS.replace("SERVER_STATUS", "{ ai_ready: true }").replace(
            "LOCAL_STATUS", "globalThis.localStatus",
        ).replace(
            "const calls = [];", "const calls = []; const hint = new HTMLElement(); hint.textContent = 'One voice.';",
        ).replace("aiAudioLocalRetryButton: retry,", "aiAudioLocalRetryButton: retry, aiAudioLocalHint: hint,")
        result = self.run_node_script(script + """
            const hints = [];
            const thorsten = { voice: "thorsten-high", ready: true };
            const supertonic = { voice: "supertonic-woman", ready: true };
            for (const [voices, translation] of [
              [[thorsten], true], [[supertonic, thorsten], true], [[supertonic], false],
              [[{ ...thorsten, ready: false }], false],
            ]) {
              globalThis.localStatus = { voices, translation: { ready: translation } };
              controller.openAiComposer();
              await settle();
              hints.push([hint.textContent, local.disabled]);
            }
            console.log(JSON.stringify(hints));
        """)
        self.assertEqual(result, [
            ["One voice.", False],
            ["The free Supertonic voices on this computer, with a different one for each speaker.", False],
            ["Download the translation model from the Local TTS screen first.", True],
            ["Download a voice and the translation model from the Local TTS screen first.", True],
        ])

    def test_ai_create_controller_never_swaps_an_audio_choice_that_becomes_unavailable(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: true }"
        ).replace(
            "LOCAL_STATUS",
            "(globalThis.localStatusCalls = (globalThis.localStatusCalls || 0) + 1, "
            "{ voices: [{ voice: 'thorsten-high', ready: true }], translation: { ready: true } })",
        )
        result = self.run_node_script(
            script
            + """
                controller.bindEvents();
                controller.openAiComposer();
                await settle();
                openai.checked = true;
                local.checked = false;
                openai.listeners.change();
                description.value = "Ein kurzer Text";
                // A status refresh reports the API key gone.
                state.serverStatus = { ai_ready: true, api_key_present: false };
                controller.syncAiComposer();
                const whileGone = {
                  anyChecked: local.checked || openai.checked || none.checked,
                  startDisabled: start.disabled,
                  status: status.textContent,
                };
                state.serverStatus = { ai_ready: true, api_key_present: true };
                controller.syncAiComposer();
                const back = { openai: openai.checked, status: status.textContent };
                const checksBefore = globalThis.localStatusCalls;
                await controller.startAiText();
                await settle();
                console.log(JSON.stringify({
                  whileGone, back, calls,
                  checksAfterFinishing: globalThis.localStatusCalls - checksBefore,
                }));
            """
        )

        self.assertEqual(result["whileGone"]["anyChecked"], False)
        self.assertTrue(result["whileGone"]["startDisabled"])
        self.assertIn("OpenAI TTS is not available", result["whileGone"]["status"])
        self.assertEqual(result["back"], {"openai": True, "status": ""})
        self.assertIn(["create", "Ein kurzer Text", "openai", True], result["calls"])
        # Finishing does not re-check the local voice; only opening the screen does.
        self.assertEqual(result["checksAfterFinishing"], 0)

    def test_ai_create_controller_clears_hints_once_they_are_settled(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: true }"
        ).replace("LOCAL_STATUS", "globalThis.localStatusResponse")
        result = self.run_node_script(
            script.replace("const { createLibraryAiCreateController }", """
                let release;
                globalThis.localStatusResponse = new Promise((resolve) => { release = resolve; });
                const { createLibraryAiCreateController }""")
            + """
                controller.bindEvents();
                controller.openAiComposer();
                description.value = "Ein Text";
                await controller.startAiText();
                const whileChecking = status.textContent;
                release({ voices: [], translation: { ready: false } });
                await settle();
                const afterCheck = status.textContent;

                globalThis.createImpl = async () => {
                  throw Object.assign(new Error("OpenAI TTS needs OPENAI_API_KEY."), { status: 400 });
                };
                await controller.startAiText();
                const failed = status.textContent;
                none.checked = true;
                none.listeners.change();
                console.log(JSON.stringify({ whileChecking, afterCheck, failed, afterChoice: status.textContent }));
            """
        )

        self.assertIn("Checking the local voice", result["whileChecking"])
        self.assertEqual(result["afterCheck"], "")
        self.assertIn("OPENAI_API_KEY", result["failed"])
        self.assertEqual(result["afterChoice"], "")

    def test_ai_create_controller_leaves_a_resumed_practice_session_alone(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await new Promise((resolve) => setTimeout(resolve, 0));
                description.value = "Ein Text";
                controller.syncAiComposer();
                const pending = controller.startAiText();
                // The learner goes back to practice while the text is written.
                state.activeTab = "practice";
                await pending;
                console.log(JSON.stringify({
                  calls,
                  status: status.textContent,
                  selected: state.savedLibrary.selectedSlug,
                  loading: state.aiText.loading,
                }));
            """
        )

        self.assertEqual([call for call in result["calls"] if call[0] in {"practice", "tab", "view"}], [])
        self.assertIn("Saved", result["status"])
        self.assertEqual(result["selected"], "")
        self.assertFalse(result["loading"])

    def test_settings_install_updates_open_ai_composer_without_clearing_draft(self):
        app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
        downloads = app[app.index("const downloadsController = "):].split("\n});", 1)[0] + "\n});"
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "globalThis.localStatusResponse")
        result = self.run_node_script(script + """
            const libraryAiCreateController = controller;
            const libraryCreateController = { refreshLocalProviderStatus() {} };
            const createDownloadsController = options => options;
            const uiIsGerman = () => false;
            const appInfoDialog = {}, sprechlyApi = {};
        """ + downloads + """
            globalThis.localStatusResponse = { voices: [], translation: { ready: false } };
            controller.openAiComposer();
            await settle();
            const before = local.disabled;
            description.value = "Ein Tag am Strand";
            globalThis.localStatusResponse = { voices: [{ ready: true }], translation: { ready: true } };
            downloadsController.onFinished("translation");
            await settle();
            console.log(JSON.stringify({ before, enabled: !local.disabled, local: local.checked, draft: description.value }));
        """)
        self.assertEqual(result, {"before": True, "enabled": True, "local": True, "draft": "Ein Tag am Strand"})

    def test_ai_create_controller_rechecks_local_status_on_reopen(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "globalThis.localStatusResponse")
        result = self.run_node_script(
            script.replace("const { createLibraryAiCreateController }", """
                globalThis.localStatusResponse = { voices: [], translation: { ready: false } };
                const { createLibraryAiCreateController }""")
            + """
                controller.openAiComposer();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const firstVisit = none.checked;
                // Local TTS gets installed; the next status request is slow.
                let release;
                globalThis.localStatusResponse = new Promise((resolve) => { release = resolve; });
                controller.openAiComposer();
                const whileChecking = {
                  anyChecked: local.checked || openai.checked || none.checked,
                  disabled: start.disabled,
                };
                release({ voices: [{ voice: "thorsten-high", ready: true }], translation: { ready: true } });
                await new Promise((resolve) => setTimeout(resolve, 0));
                console.log(JSON.stringify({ firstVisit, whileChecking, local: local.checked }));
            """
        )

        self.assertTrue(result["firstVisit"])
        self.assertEqual(result["whileChecking"], {"anyChecked": False, "disabled": True})
        self.assertTrue(result["local"])

    def lost_response_result(self, progress_impl, *, check_after="await controller.startAiText();"):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        return self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                globalThis.realTimers = true;
                // fetch() fails without an HTTP status when the answer is lost.
                globalThis.createImpl = async () => { throw new TypeError("Failed to fetch"); };
                globalThis.progressImpl = PROGRESS_IMPL;
                CHECK_AFTER
                console.log(JSON.stringify({
                  description: description.value,
                  status: status.textContent,
                  loading: state.aiText.loading,
                  creates: calls.filter((call) => call[0] === "create").length,
                  refreshed: calls.some((call) => call[0] === "refresh"),
                }));
            """.replace("PROGRESS_IMPL", progress_impl).replace("CHECK_AFTER", check_after)
        )

    def test_ai_create_controller_confirms_a_save_whose_response_was_lost(self):
        result = self.lost_response_result(
            """(() => {
                let checks = 0;
                return async () => {
                  checks += 1;
                  return checks < 2
                    ? { active: true, phase: "generating_audio", current: 1, total: 3 }
                    : { active: false, phase: "complete" };
                };
              })()"""
        )

        self.assertEqual(result["description"], "")
        self.assertIn("saved to the library", result["status"])
        self.assertFalse(result["loading"])
        self.assertTrue(result["refreshed"])
        self.assertEqual(result["creates"], 1)

    def test_ai_create_controller_offers_retry_when_the_lost_request_failed(self):
        result = self.lost_response_result(
            "async () => ({ active: false, phase: 'error', error: 'ChatGPT usage limit reached.' })"
        )

        self.assertEqual(result["description"], "Ein Text")
        self.assertIn("usage limit", result["status"])
        self.assertFalse(result["loading"])

    def test_ai_create_controller_warns_when_a_lost_save_cannot_be_checked(self):
        result = self.lost_response_result("async () => { throw new TypeError('Failed to fetch'); }")

        self.assertEqual(result["description"], "Ein Text")
        self.assertIn("Check the Library before trying again", result["status"])
        self.assertFalse(result["loading"])

    def test_ai_create_controller_does_not_check_progress_after_a_server_error(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                let progressChecks = 0;
                globalThis.progressImpl = async () => { progressChecks += 1; return {}; };
                globalThis.createImpl = async () => {
                  const error = new Error("ChatGPT did not return a usable text.");
                  error.status = 502;
                  throw error;
                };
                await controller.startAiText();
                console.log(JSON.stringify({
                  progressChecks,
                  description: description.value,
                  status: status.textContent,
                }));
            """
        )

        self.assertEqual(result["progressChecks"], 0)
        self.assertEqual(result["description"], "Ein Text")
        self.assertIn("usable text", result["status"])

    def test_ai_create_controller_explains_lan_pages_cannot_generate(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: true, local_app_request: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                const disabled = start.disabled;
                await controller.startAiText();
                console.log(JSON.stringify({ disabled, status: status.textContent, calls }));
            """
        )

        self.assertTrue(result["disabled"])
        self.assertIn("opened on this computer", result["status"])
        self.assertEqual([call for call in result["calls"] if call[0] == "create"], [])

    def test_ai_create_controller_does_not_default_to_no_audio_when_the_local_check_fails(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "await globalThis.localStatusImpl()")
        result = self.run_node_script(
            script
            + """
                globalThis.localStatusImpl = async () => { throw new TypeError("Failed to fetch"); };
                controller.bindEvents();
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                const failed = {
                  anyChecked: local.checked || openai.checked || none.checked,
                  disabled: start.disabled,
                  retryVisible: !retry.hidden,
                };
                globalThis.localStatusImpl = async () => ({
                  voices: [{ voice: "thorsten-high", ready: true }],
                  translation: { ready: true },
                });
                retry.listeners.click({ preventDefault() {} });
                await settle();
                console.log(JSON.stringify({ failed, local: local.checked, retryHidden: retry.hidden }));
            """
        )

        self.assertEqual(result["failed"], {"anyChecked": False, "disabled": True, "retryVisible": True})
        self.assertTrue(result["local"])
        self.assertTrue(result["retryHidden"])

    def test_ai_create_controller_rechecks_the_view_after_the_library_refresh(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                state.savedLibrary.query = "berlin";
                // The learner switches to Vocabulary while the library refreshes.
                globalThis.onRefresh = () => { state.activeTab = "vocab"; };
                await controller.startAiText();
                console.log(JSON.stringify({
                  opened: calls.filter((call) => ["practice", "tab", "view"].includes(call[0])),
                  query: state.savedLibrary.query,
                  status: status.textContent,
                }));
            """
        )

        self.assertEqual(result["opened"], [])
        self.assertEqual(result["query"], "berlin")
        self.assertIn("Saved", result["status"])

    def test_ai_create_controller_keeps_the_audio_choice_when_a_lost_request_failed(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: true }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                openai.checked = true;
                none.checked = false;
                controller.bindEvents();
                openai.listeners.change();
                globalThis.realTimers = true;
                globalThis.createImpl = async () => { throw new TypeError("Failed to fetch"); };
                globalThis.progressImpl = async () => ({ active: false, phase: "error", error: "Failed." });
                await controller.startAiText();
                await settle();
                console.log(JSON.stringify({
                  openai: openai.checked,
                  none: none.checked,
                  description: description.value,
                  startEnabled: !start.disabled,
                }));
            """
        )

        self.assertEqual(
            result,
            {"openai": True, "none": False, "description": "Ein Text", "startEnabled": True},
        )

    def test_ai_create_controller_clears_a_list_filter_that_hides_the_new_item(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                state.savedLibrary.sort = "title";
                state.savedLibrary.type = "with-audio";
                state.savedLibrary.tag = "Grammatik";
                // "With audio" would hide the new No audio item.
                await controller.startAiText();
                console.log(JSON.stringify({
                  type: state.savedLibrary.type, tag: state.savedLibrary.tag, sort: state.savedLibrary.sort,
                }));
            """
        )

        self.assertEqual(result, {"type": "", "tag": "", "sort": "title"})

    def test_ai_create_controller_reports_an_unreachable_server(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ api_key_present: false, unreachable: true }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                console.log(JSON.stringify({ status: status.textContent, disabled: start.disabled }));
            """
        )

        self.assertIn("Could not reach Sprechly", result["status"])
        self.assertNotIn("ChatGPT", result["status"])
        self.assertTrue(result["disabled"])

    def test_ai_create_controller_keeps_library_filters_when_finishing_in_the_background(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await settle();
                description.value = "Ein Text";
                controller.syncAiComposer();
                const pending = controller.startAiText();
                state.activeTab = "setup";
                state.setupView = "library";
                state.savedLibrary.query = "berlin";
                state.savedLibrary.tag = "B1";
                await pending;
                console.log(JSON.stringify({ query: state.savedLibrary.query, tag: state.savedLibrary.tag }));
            """
        )

        self.assertEqual(result, {"query": "berlin", "tag": "B1"})

    def test_text_create_progress_poller_stop_cancels_an_in_flight_poll(self):
        result = self.run_node_script(
            """
                const { createTextCreateProgressPoller } = await import(
                  "./static/js/library/text-create-progress.js"
                );
                let releaseGet;
                let gets = 0;
                const reported = [];
                const poller = createTextCreateProgressPoller({
                  api: {
                    getLibraryTextCreateProgress: () => {
                      gets += 1;
                      return new Promise((resolve) => { releaseGet = resolve; });
                    },
                  },
                  viewport: { setTimeout: (fn) => setTimeout(fn, 0), clearTimeout: (t) => clearTimeout(t) },
                  isCurrent: () => true,
                  onProgress: (payload) => reported.push(payload.phase),
                });
                poller.start("op-1");
                await new Promise((resolve) => setTimeout(resolve, 10));
                // The GET is in flight when the create request finishes.
                poller.stop();
                releaseGet({ active: true, phase: "translating" });
                await new Promise((resolve) => setTimeout(resolve, 30));
                console.log(JSON.stringify({ gets, reported }));
            """
        )

        self.assertEqual(result, {"gets": 1, "reported": []})

    def test_ai_create_controller_waits_for_local_status_before_choosing(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: true }"
        ).replace("LOCAL_STATUS", "await new Promise(() => {})")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                description.value = "Ein Text";
                controller.syncAiComposer();
                const pending = {
                  disabled: start.disabled,
                  anyChecked: local.checked || openai.checked || none.checked,
                };
                await controller.startAiText();
                console.log(JSON.stringify({ pending, calls }));
            """
        )

        self.assertEqual(result["pending"], {"disabled": True, "anyChecked": False})
        self.assertEqual([call for call in result["calls"] if call[0] == "create"], [])

    def test_ai_create_controller_does_not_offer_a_duplicate_retry_after_saving(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: true, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                globalThis.failRefresh = true;
                controller.openAiComposer();
                await new Promise((resolve) => setTimeout(resolve, 0));
                description.value = "Ein Text";
                controller.syncAiComposer();
                await controller.startAiText();
                console.log(JSON.stringify({
                  description: description.value,
                  status: status.textContent,
                  loading: state.aiText.loading,
                  calls,
                }));
            """
        )

        self.assertEqual(result["description"], "")
        self.assertIn("Saved", result["status"])
        self.assertIn("offline", result["status"])
        self.assertFalse(result["loading"])

    def test_ai_create_controller_needs_chatgpt_and_uses_speech_mode_without_audio(self):
        script = self.AI_CONTROLLER_HARNESS.replace(
            "SERVER_STATUS", "{ ai_ready: false, api_key_present: false }"
        ).replace("LOCAL_STATUS", "{ voices: [], translation: { ready: false } }")
        result = self.run_node_script(
            script
            + """
                controller.openAiComposer();
                await new Promise((resolve) => setTimeout(resolve, 0));
                description.value = "Ein Text";
                controller.syncAiComposer();
                const blocked = { disabled: start.disabled, status: status.textContent, none: none.checked };
                state.serverStatus = { ai_ready: true, api_key_present: false };
                controller.syncAiComposer();
                await controller.startAiText();
                console.log(JSON.stringify({ blocked, calls }));
            """
        )

        self.assertTrue(result["blocked"]["disabled"])
        self.assertIn("ChatGPT", result["blocked"]["status"])
        self.assertTrue(result["blocked"]["none"])
        self.assertIn(["create", "Ein Text", "none", True], result["calls"])
        self.assertIn(["practice", "speech"], result["calls"])

    def test_youtube_create_controller_sends_tags_and_opens_speech_mode_on_complete(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                }
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.value = "";
                    this.textContent = "";
                    this.hidden = false;
                    this.attributes = {};
                    this.dataset = {};
                    this.style = {};
                    this.listeners = {};
                    this.classList = new ClassList();
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  async click() {
                    return this.listeners.click?.({ target: this });
                  }
                };

                const { createLibraryYoutubeCreateController } = await import("./static/js/library/youtube-create.js");
                const youtubeTitleInput = new HTMLInputElement();
                youtubeTitleInput.value = "YouTube Demo";
                const youtubeUrlInput = new HTMLInputElement();
                youtubeUrlInput.value = "https://youtu.be/nGFZAe2az9Q";
                const startYoutubeImportButton = new HTMLButtonElement();
                startYoutubeImportButton.textContent = "Start import";
                const youtubeTagsInput = new HTMLInputElement();
                youtubeTagsInput.value = "Neu";
                const youtubeImportStatus = new HTMLElement();
                const youtubeImportProgress = new HTMLElement();
                const youtubeImportProgressFill = new HTMLElement();
                const youtubeImportProgressLabel = new HTMLElement();

                const calls = [];
                const state = {
                  youtubeImport: {
                    loading: false,
                    status: "",
                    error: false,
                    operationId: "",
                    requestId: 0,
                    phase: "",
                    current: 0,
                    total: 0,
                  },
                  youtubeTags: ["Existing"],
                  savedLibrary: { query: "old", tag: "old", selectedSlug: "" },
                };

                const item = {
                  slug: "yt-demo",
                  title: "YouTube Demo",
                  source_type: "speech",
                  source_kind: "youtube",
                  lines: [{ id: 1, german: "Hallo Welt.", audio_url: "/library/yt-demo/audio/001.mp3" }],
                };
                const controller = createLibraryYoutubeCreateController({
                  state,
                  refs: {
                    youtubeTitleInput,
                    youtubeUrlInput,
                    youtubeTagsInput,
                    startYoutubeImportButton,
                    youtubeImportStatus,
                    youtubeImportProgress,
                    youtubeImportProgressFill,
                    youtubeImportProgressLabel,
                  },
                  api: {
                    async startLibraryYoutubeImport(payload) {
                      calls.push(["start", payload]);
                      return { operation_id: "yt-1", active: true, phase: "queued", current: 0, total: 6 };
                    },
                    async getLibraryYoutubeImportStatus(operationId) {
                      calls.push(["status", operationId]);
                      return { operation_id: operationId, active: false, phase: "complete", current: 6, total: 6, item };
                    },
                  },
                  callbacks: {
                    tagEditorValues(tags, input) {
                      return [...tags, input.value];
                    },
                    async refreshLibrary() {
                      calls.push(["refresh"]);
                    },
                    renderSavedLibraryList() {
                      calls.push(["render-list"]);
                    },
                    setSavedPreviewItem(savedItem) {
                      calls.push(["preview", savedItem.slug]);
                    },
                    loadItemIntoPractice(savedItem, options) {
                      calls.push(["practice", savedItem.slug, options.sessionType]);
                      return true;
                    },
                    setSetupView(view) {
                      calls.push(["view", view]);
                    },
                    setActiveTab(tab) {
                      calls.push(["tab", tab]);
                    },
                    setYouTubeTags(tags) {
                      state.youtubeTags = tags;
                    },
                    renderTagEditor() {},
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    syncSelectAddButtonState() {},
                  },
                  viewport: {
                    setTimeout() {},
                    clearTimeout() {},
                  },
                });

                controller.bindEvents();
                await startYoutubeImportButton.click();
                await new Promise((resolve) => setTimeout(resolve, 0));
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  calls,
                  selectedSlug: state.savedLibrary.selectedSlug,
                  status: state.youtubeImport.status,
                }));
            """
        )

        self.assertEqual(result["calls"][0], [
            "start",
            {
                "title": "YouTube Demo",
                "youtube_url": "https://youtu.be/nGFZAe2az9Q",
                "download_video": False,
                "tags": ["Existing", "Neu"],
            },
        ])
        self.assertIn(["practice", "yt-demo", "speech"], result["calls"])
        self.assertEqual(result["selectedSlug"], "yt-demo")

    def test_media_url_comparison_treats_loaded_absolute_audio_as_same_source(self):
        result = self.run_node_script(
            """
                const { mediaUrlsReferToSameSource } = await import("./static/js/speech/playback.js");
                console.log(JSON.stringify({
                  sameAbsolute: mediaUrlsReferToSameSource(
                    "http://127.0.0.1:8025/library/yt/audio/001.mp3?v=1",
                    "/library/yt/audio/001.mp3?v=1",
                    "http://127.0.0.1:8025/"
                  ),
                  differentVersion: mediaUrlsReferToSameSource(
                    "http://127.0.0.1:8025/library/yt/audio/001.mp3?v=1",
                    "/library/yt/audio/001.mp3?v=2",
                    "http://127.0.0.1:8025/"
                  ),
                }));
            """
        )

        self.assertTrue(result["sameAbsolute"])
        self.assertFalse(result["differentVersion"])

    def test_sentence_word_click_preserves_hidden_context_flag(self):
        source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
        click_handler_start = source.index('sentenceCard.addEventListener("click"')
        click_handler_end = source.index('translationCard.addEventListener("click"', click_handler_start)
        click_handler = source[click_handler_start:click_handler_end]

        self.assertIn('const contextHidden = wordElement.dataset.contextHidden === "true";', click_handler)
        self.assertIn(
            """await activateSpeechMeaningWord(surfaceWord, tokenIndex, normalizedWord, context, {
      contextHidden,
      autoCopyPrompt: true,
    });""",
            click_handler,
        )
        self.assertIn(
            """await activateVocabWord(surfaceWord, tokenIndex, normalizedWord, context, {
    contextHidden,
    autoCopyPrompt: true,
  });""",
            click_handler,
        )

    def test_conversation_sentence_click_seeks_to_turn_start_word(self):
        source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
        renderer_start = source.index("function speechConversationTurnsForRender(")
        renderer_end = source.index("function renderSentenceWords(", renderer_start)
        renderer = source[renderer_start:renderer_end]
        click_handler_start = source.index('sentenceCard.addEventListener("click"')
        click_handler_end = source.index('translationCard.addEventListener("click"', click_handler_start)
        click_handler = source[click_handler_start:click_handler_end]

        self.assertIn("start_word_index: Math.max(0, Number(turn?.start_word_index) || 0)", renderer)
        self.assertIn("turnElement.dataset.startWordIndex = String(turn.start_word_index);", renderer)
        self.assertIn('target.closest(".speech-conversation-turn")', click_handler)
        self.assertIn("moveSpeechCursorToWord(turnStartWordIndex);", click_handler)
        move_start = source.index("function moveSpeechCursorToWord(")
        move_end = source.index("\n}\n", move_start)
        move_cursor = source[move_start:move_end]
        self.assertIn("speechPlaybackController.moveSpeechCursorToWord(wordIndex);", move_cursor)
        playback = (ROOT / "static" / "js" / "speech" / "playback.js").read_text(encoding="utf-8")
        move_start = playback.index("function moveSpeechCursorToWord(")
        move_end = playback.index("\n  }\n", move_start)
        move_cursor = playback[move_start:move_end]
        self.assertIn("state.speech.pendingResumeWordIndex = wordIndex;", move_cursor)
        self.assertIn("if (!seekSpeechSourceAudioToWord(wordIndex)) {", move_cursor)

    def test_loading_saved_audio_does_not_reset_speech_speed(self):
        source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
        loader_start = source.index("function loadItemIntoPractice(")
        loader_end = source.index("function discardSessionRecordingAndResetPractice", loader_start)
        loader = source[loader_start:loader_end]

        self.assertIn("setPracticePlaybackSpeed(playbackSpeed);", loader)
        self.assertIn(
            "if (speechSession) {\n"
            "    state.speech.speed = playbackSpeed;\n"
            "    setAudioMuted(false);\n"
            "  }",
            loader,
        )
        self.assertNotIn(
            "setPracticePlaybackSpeed(playbackSpeed);\n"
            "  state.speech.speed = playbackSpeed;",
            loader,
        )

    def test_mode_switch_restores_speech_word_only_for_the_same_text(self):
        source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
        loader = source[source.index("function loadItemIntoPractice("):
                        source.index("function discardSessionRecordingAndResetPractice")]
        switch = source[source.index("async function switchCurrentPracticeMode()"):
                        source.index("function sessionRecordingSegmentAtTime")]
        result = self.run_node_script(
            """
                import vm from 'node:vm';
                const item = { slug: 'ki-summit', lines: [{ id: 1, german: 'eins zwei drei vier' }] };
                const state = { practiceSessionType: 'speech', practiceSourceItem: item,
                  currentItem: item, currentIndex: 0, speech: { wordIndex: 2, recordingMode: 'off' },
                  speechPracticeWordState: { slug: '', wordIndex: -1 } };
                const context = { state,
                  currentPracticeSourceItem: () => state.practiceSourceItem,
                  currentSessionIsSpeech: () => state.practiceSessionType === 'speech',
                  currentLine: () => state.currentItem.lines[state.currentIndex],
                  speechTakeFinalizing: () => false,
                  speechRecordingModeValue: () => state.speech.recordingMode,
                  unsavedPracticeWork: () => "",
                  practiceItemHasAudio: () => true,
                  practiceItemIsYouTubeSource: () => false,
                  rememberedAudioPracticeLineStateForItem: () => ({ lineId: 1, index: 0 }),
                  normalizeSavedPreviewItem: item => structuredClone(item),
                  speechPracticeItemFromSavedItem: item => item,
                  resolvePracticeLineIndex: () => 0,
                  resetSpeechPlaybackState() { state.speech.wordIndex = -1; state.speech.pendingResumeWordIndex = null; },
                  speechWordCount: () => state.currentItem.lines[0].german.split(' ').length,
                  rememberedPlaybackSpeed: () => 1,
                  speechSourceAudioAvailable: () => true,
                  currentPracticeTitle: () => 'KI Summit',
                };
                for (const name of [
                  'persistTimedPlaybackProgress', 'closeClearNoteDialog', 'closeGrammarLegendDialog',
                  'stopEverything', 'clearSessionRecordingState', 'resetStatsSessionTracking',
                  'setRecordingStatus', 'resetGrammarDictionaryState', 'releaseMicStream',
                  'setPracticePlaybackSpeed', 'setAudioMuted', 'clearPracticeDrafts',
                  'syncNotesDraftForCurrentLine', 'syncTabUi', 'updateSliderLabels',
                  'setSentenceCardFromLine', 'lookupGrammarHintsForLines', 'setSpeechPracticePhase',
                  'setPhase', 'setSessionStatus', 'updateProgress', 'renderPracticeSidebar',
                  'setRecordingEnabled', 'rememberAudioPracticeLineState', 'setSpeechRecordingMode',
                ]) context[name] = () => {};
                vm.createContext(context);
            """
            + "vm.runInContext(" + json.dumps(loader + "\n" + switch) + ", context);"
            + """
                await context.switchCurrentPracticeMode();
                const audioMode = state.practiceSessionType;
                const resetWord = state.speech.wordIndex;
                await context.switchCurrentPracticeMode();
                const restoredWord = state.speech.wordIndex;
                const pendingWord = state.speech.pendingResumeWordIndex;
                state.speech.wordIndex = 0;
                await context.switchCurrentPracticeMode();
                await context.switchCurrentPracticeMode();
                const firstWord = state.speech.wordIndex;
                state.speech.wordIndex = 3;
                await context.switchCurrentPracticeMode();
                state.practiceSourceItem.lines[0].german = 'eins zwei';
                await context.switchCurrentPracticeMode();
                const shortenedWord = state.speech.wordIndex;
                state.speech.wordIndex = 1;
                await context.switchCurrentPracticeMode();
                state.practiceSourceItem = { ...item, slug: 'other-text' };
                await context.switchCurrentPracticeMode();
                console.log(JSON.stringify({ audioMode, resetWord, restoredWord, pendingWord,
                  firstWord, shortenedWord, otherWord: state.speech.wordIndex }));
            """
        )
        self.assertEqual(result, {
            "audioMode": "saved", "resetWord": -1, "restoredWord": 2, "pendingWord": 2,
            "firstWord": 0, "shortenedWord": -1, "otherWord": -1,
        })

    def test_loading_timed_speech_restores_saved_word_progress(self):
        source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
        loader_start = source.index("function loadItemIntoPractice(")
        loader_end = source.index("function discardSessionRecordingAndResetPractice", loader_start)
        loader = source[loader_start:loader_end]

        self.assertIn("speechSession && practiceItemIsYouTubeSource(sourceItem)", loader)
        self.assertIn("sourceItem.playback_progress?.word_index", loader)
        self.assertIn("state.speech.wordIndex = savedWordIndex;", loader)
        self.assertIn("state.speech.pendingResumeWordIndex = savedWordIndex;", loader)

    def test_a_failed_save_of_the_previous_text_does_not_count_against_the_next(self):
        source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
        code = (source[source.index("function timedPlaybackProgressSnapshot("):
                       source.index("function scheduleTimedPlaybackProgressSave(")]
                + source[source.index("function loadItemIntoPractice("):
                         source.index("function discardSessionRecordingAndResetPractice")])
        result = self.run_node_script(
            "const code = " + json.dumps(code) + ";"
            + """
                const text = slug => ({ slug, lines: [{}], playback_progress: { word_index: 3 } });
                const saves = [];
                const state = { practiceSessionType: 'speech', speech: { wordIndex: 5 },
                  practiceSourceItem: text('deleted') };
                const known = { state, playbackProgressSaveTimer: null, lastPlaybackProgressKey: '',
                  playbackProgressSync: Promise.resolve(true), playbackProgressPositionVersion: 0,
                  unsavedPlaybackPositions: new Map(),
                  currentPracticeSourceItem: () => state.practiceSourceItem,
                  currentSessionIsSpeech: () => state.practiceSessionType === 'speech',
                  practiceItemIsYouTubeSource: () => true, speechWordCount: () => 9,
                  normalizeSavedPreviewItem: item => item, speechPracticeItemFromSavedItem: item => item,
                  getSprechlyApi: () => ({ async saveLibraryPlaybackProgress(slug) {
                    saves.push(slug);
                    if (slug === 'deleted') throw Error('Saved practice not found.');
                    return { ok: true };
                  } }),
                };
                // Everything else the loader calls does nothing here.
                const scope = new Proxy(known, {
                  has: () => true,
                  get: (target, key) => typeof key === 'symbol' ? undefined
                    : key in target ? target[key] : globalThis[key] ?? (() => {}),
                });
                const app = new Function('scope',
                  `with (scope) { ${code}; return { loadItemIntoPractice, persistTimedPlaybackProgress }; }`)(scope);
                app.loadItemIntoPractice(text('next'), { sessionType: 'speech' });
                const saved = await app.persistTimedPlaybackProgress();
                console.log(JSON.stringify({ saved, saves, word: state.speech.wordIndex }));
            """
        )
        self.assertEqual(result, {"saved": True, "saves": ["deleted"], "word": 3})

    def test_timed_playback_progress_is_throttled_and_saved_on_background(self):
        source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")

        self.assertIn("const PLAYBACK_PROGRESS_SAVE_INTERVAL_MS = 10 * 1000;", source)
        self.assertIn("saveLibraryPlaybackProgress(snapshot.slug", source)
        self.assertIn("positionVersion,", source)
        self.assertIn("persistTimedPlaybackProgress({ force: true, keepalive: true })", source)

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
                  serverStatus: { api_key_present: true, ai_ready: true },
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

    def test_normalize_create_preview_lines_accepts_multiple_speakers_and_narration(self):
        result = self.run_node_script(
            """
                const { normalizeCreatePreviewLines } = await import("./static/js/library/create.js");
                console.log(JSON.stringify(normalizeCreatePreviewLines([
                  { text: "Erzaehlung.", speaker_slot: null, speaker_name: "" },
                  { text: "Hallo.", speaker_slot: 0, speaker_name: "Harry" },
                  { text: "Guten Abend.", speaker_slot: 2, speaker_name: "Ron" },
                ])));
            """
        )

        self.assertEqual(result, [
            {"text": "Erzaehlung.", "speakerSlot": None, "speakerName": ""},
            {"text": "Hallo.", "speakerSlot": 0, "speakerName": "Harry"},
            {"text": "Guten Abend.", "speakerSlot": 2, "speakerName": "Ron"},
        ])

    def test_speech_mode_script_prefers_saved_original_content(self):
        result = self.run_node_script(
            """
                const {
                  speechAudioGenerationTargetFromItem,
                  speechScriptFromSavedItem,
                } = await import("./static/js/library/speech-create.js");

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
                const speechItem = {
                  slug: "rede",
                  source_type: "speech",
                  content: "Hallo Welt.",
                  lines: [{ german: "Hallo Welt.", audio_url: "" }],
                };
                const eligibleTarget = speechAudioGenerationTargetFromItem(speechItem, {
                  apiKeyPresent: true,
                  currentSessionIsSpeech: true,
                });
                const localOnlyTarget = speechAudioGenerationTargetFromItem(speechItem, {
                  apiKeyPresent: false,
                  localProviderAvailable: true,
                  currentSessionIsSpeech: true,
                });
                const noProviderTarget = speechAudioGenerationTargetFromItem(speechItem, {
                  apiKeyPresent: false,
                  localProviderAvailable: false,
                  currentSessionIsSpeech: true,
                });
                const recordingBlockedTarget = speechAudioGenerationTargetFromItem(speechItem, {
                  apiKeyPresent: true,
                  currentSessionIsSpeech: true,
                  recordingBlocked: true,
                });
                const busyTarget = speechAudioGenerationTargetFromItem(speechItem, {
                  apiKeyPresent: true,
                  currentSessionIsSpeech: true,
                  setupViewBusy: true,
                });

                console.log(JSON.stringify({
                  manualWithContent,
                  manualWithoutContent,
                  manualConversation,
                  speechConversation,
                  eligibleSlug: eligibleTarget?.slug || "",
                  localOnlySlug: localOnlyTarget?.slug || "",
                  noProviderSlug: noProviderTarget?.slug || "",
                  recordingBlockedSlug: recordingBlockedTarget?.slug || "",
                  busySlug: busyTarget?.slug || "",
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
        self.assertEqual(result["eligibleSlug"], "rede")
        self.assertEqual(result["localOnlySlug"], "rede")
        self.assertEqual(result["noProviderSlug"], "")
        self.assertEqual(result["recordingBlockedSlug"], "rede")
        # A running create job keeps its screen.
        self.assertEqual(result["busySlug"], "")

    def test_speech_text_creation_returns_setup_view_to_library(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                }
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.classList = new ClassList();
                    this.textContent = "";
                  }
                  setAttribute() {}
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};

                const { createLibrarySpeechCreateController } = await import("./static/js/library/speech-create.js");
                const speechTitleInput = new HTMLInputElement();
                speechTitleInput.value = "Speech Demo";
                const speechTextInput = new HTMLTextAreaElement();
                const state = {
                  speech: {
                    text: "Hallo Welt.",
                    loading: false,
                    status: "",
                    error: false,
                    requestId: 0,
                  },
                  speechTags: [],
                  savedLibrary: { query: "alt", tag: "old", selectedSlug: "" },
                };
                const setupViews = [];
                const activeTabs = [];
                const loadedSessions = [];

                const controller = createLibrarySpeechCreateController({
                  state,
                  refs: {
                    speechTitleInput,
                    speechTextInput,
                  },
                  api: {
                    async createLibrarySpeechText(payload) {
                      return { slug: "speech-demo", title: payload.title, source_type: "speech", lines: [] };
                    },
                  },
                  callbacks: {
                    loadItemIntoPractice(_item, options = {}) {
                      loadedSessions.push(options.sessionType || "saved");
                      return true;
                    },
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    setActiveTab(tab) {
                      activeTabs.push(tab);
                    },
                    setSavedPreviewItem() {},
                    setSetupView(view) {
                      setupViews.push(view);
                    },
                    setSpeechTags(tags) {
                      state.speechTags = tags;
                    },
                    syncSetupViewButtons() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                await controller.startSpeechPractice();

                console.log(JSON.stringify({
                  setupViews,
                  activeTabs,
                  loadedSessions,
                  selectedSlug: state.savedLibrary.selectedSlug,
                  status: state.speech.status,
                }));
            """
        )

        self.assertEqual(result["setupViews"], ["library"])
        self.assertEqual(result["activeTabs"], ["practice"])
        self.assertEqual(result["loadedSessions"], ["speech"])
        self.assertEqual(result["selectedSlug"], "speech-demo")
        self.assertEqual(result["status"], "Speech session ready")

    def test_prefilling_audio_creation_from_speech_item_sends_replace_slug(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                };
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.options = [];
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const sourceInput = new HTMLInputElement();
                const tagsInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement();
                promptInput.value = "Prompt";
                const conversationToggle = new HTMLInputElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                const secondaryVoiceSelect = new HTMLSelectElement("ash");
                secondaryVoiceSelect.options = [{ value: "alloy" }, { value: "ash" }];
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true, ai_ready: true },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  createTags: [],
                  savedLibrary: { query: "old", tag: "old", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    sourceInput,
                    tagsInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    secondaryVoiceSelect,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "rede", title: "Rede", lines: [] };
                    },
                  },
                  root: {},
                  viewport: {
                    setTimeout() { return 0; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.prefillCreateFromSavedSpeechItem({
                  slug: "rede",
                  title: "Rede",
                  source: "notes",
                  tags: ["Speech"],
                  conversation_enabled: true,
                  content: "Anna: Hallo.\\nBen: Guten Morgen.",
                });
                const prefill = {
                  title: titleInput.value,
                  source: sourceInput.value,
                  text: textInput.value,
                  conversation: conversationToggle.checked,
                  tags: state.createTags,
                  replaceSlug: state.createReplaceSlug,
                };

                await controller.createFromText();

                console.log(JSON.stringify({
                  prefill,
                  payload: payloads[0],
                  replaceSlugAfterSave: state.createReplaceSlug,
                }));
            """
        )

        self.assertEqual(
            result["prefill"],
            {
                "title": "Rede",
                "source": "notes",
                "text": "Anna: Hallo.\nBen: Guten Morgen.",
                "conversation": True,
                "tags": ["Speech"],
                "replaceSlug": "rede",
            },
        )
        self.assertEqual(result["payload"]["replace_slug"], "rede")
        self.assertTrue(result["payload"]["conversation_enabled"])
        self.assertEqual(result["payload"]["secondary_voice"], "ash")
        self.assertEqual(result["payload"]["tags"], ["Speech"])
        self.assertEqual(result["replaceSlugAfterSave"], "")

    def test_prefilling_audio_creation_from_speech_item_can_use_local_provider(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.dataset = {};
                    this.style = {};
                    this.classList = { toggle() {} };
                  }
                  setAttribute() {}
                  removeAttribute() {}
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.disabled = false;
                    this.textContent = "Generate";
                  }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                };
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.options = [];
                  }
                  replaceChildren(...nodes) {
                    this.options = nodes;
                    const selected = nodes.find((option) => option.selected) || nodes[0];
                    this.value = selected?.value || "";
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const sourceInput = new HTMLInputElement();
                const tagsInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement();
                promptInput.value = "Prompt";
                const conversationToggle = new HTMLInputElement();
                conversationToggle.checked = true;
                const voiceSelect = new HTMLSelectElement("alloy");
                voiceSelect.options = [{ value: "alloy" }, { value: "echo" }];
                const createProviderLabel = new HTMLElement();
                const createPromptField = new HTMLElement();
                const createConversationPanel = new HTMLElement();
                const saveTextButton = new HTMLButtonElement();
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: {
                    api_key_present: true, ai_ready: true,
                    thorsten_voice_options: ["thorsten-low", "thorsten-high"],
                    default_thorsten_voice: "thorsten-high",
                  },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "echo",
                  defaultThorstenVoice: "thorsten-high",
                  defaultVoicePrompt: "Prompt",
                  localProvider: {
                    status: {
                      libretranslate_ready: true,
                      voice_options: ["thorsten-low", "thorsten-high"],
                      default_voice: "thorsten-high",
                      voices: [
                        { voice: "thorsten-low", installed: true, ready: true },
                        { voice: "thorsten-high", installed: true, ready: true },
                      ],
                      translation: { label: "German to English translation", installed: true, ready: true, managed: true },
                      operation: { active: false },
                    },
                    loading: false,
                    installing: false,
                    requestId: 0,
                    error: false,
                  },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                let localStatusCalls = 0;
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    sourceInput,
                    tagsInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    saveTextButton,
                    createProviderLabel,
                    createPromptField,
                    createConversationPanel,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "rede", title: "Rede", lines: [] };
                    },
                    async getLocalProviderStatus() {
                      localStatusCalls += 1;
                      return state.localProvider.status;
                    },
                  },
                  root: {
                    createElement(tagName) {
                      return { tagName, value: "", textContent: "", selected: false };
                    },
                  },
                  viewport: {
                    setTimeout() { return 0; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.prefillCreateFromSavedSpeechItem(
                  {
                    slug: "rede",
                    title: "Rede",
                    source: "notes",
                    tags: ["Speech"],
                    conversation_enabled: true,
                    content: "Anna: Hallo.\\nBen: Guten Morgen.",
                    lines: [
                      { german: "Hallo." },
                      { german: "Guten Morgen." },
                    ],
                  },
                  { provider: "thorsten_libretranslate" },
                );
                await Promise.resolve();
                const prefill = {
                  provider: state.createProvider,
                  label: createProviderLabel.textContent,
                  promptHidden: createPromptField.hidden,
                  conversationHidden: createConversationPanel.hidden,
                  conversationChecked: conversationToggle.checked,
                  conversationDisabled: conversationToggle.disabled,
                  voice: voiceSelect.value,
                  replaceSlug: state.createReplaceSlug,
                  text: textInput.value,
                  localStatusCalls,
                };

                controller.prefillCreateFromSavedSpeechItem(
                  {
                    slug: "alte-rede",
                    title: "Alte Rede",
                    conversation_enabled: true,
                    content: "Anna: Hallo.\\nBen: Guten Morgen.",
                  },
                  { provider: "thorsten_libretranslate" },
                );
                const fallbackText = textInput.value;

                await controller.createFromText();

                // Edited down to one speaker: the turns can be turned off.
                const saved = {
                  slug: "alte-rede",
                  title: "Alte Rede",
                  conversation_enabled: true,
                  content: "Anna: Hallo.\\nBen: Guten Morgen.",
                };
                controller.prefillCreateFromSavedSpeechItem(saved, { provider: "thorsten_libretranslate" });
                textInput.value = "Hallo.";
                conversationToggle.checked = false;
                controller.syncConversationCreateState?.();
                await controller.createFromText();
                // Lines without speaker labels cannot be read as turns.
                controller.prefillCreateFromSavedSpeechItem(
                  { ...saved, content: "", lines: [{ german: "Hallo." }] },
                  { provider: "thorsten_libretranslate" },
                );
                const unlabelledChecked = conversationToggle.checked;

                // Turned off with the labels still there: their names are not read.
                const withSpeakers = {
                  ...saved,
                  speaker_voices: [{ name: "Anna" }, { name: "Ben" }],
                  content: "Anna: Hallo.\\nUm 10:30 Uhr.\\nFazit: Gut.\\nben : Guten Morgen.",
                };
                controller.prefillCreateFromSavedSpeechItem(withSpeakers, { provider: "thorsten_libretranslate" });
                conversationToggle.checked = false;
                const boxText = textInput.value;
                await controller.createFromText();
                // OpenAI and kept turns send the text as it is.
                controller.prefillCreateFromSavedSpeechItem(withSpeakers, { provider: "thorsten_libretranslate" });
                await controller.createFromText();
                controller.prefillCreateFromSavedSpeechItem(withSpeakers, { provider: "openai" });
                conversationToggle.checked = false;
                await controller.createFromText();

                console.log(JSON.stringify({
                  prefill,
                  fallbackText,
                  payload: payloads[0],
                  plainPayload: payloads[1],
                  unlabelledChecked,
                  boxText,
                  unlabelledText: payloads[2].text,
                  keptText: payloads[3].text,
                  openAiText: payloads[4].text,
                }));
            """
        )

        self.assertEqual(result["prefill"]["provider"], "thorsten_libretranslate")
        self.assertEqual(result["prefill"]["label"], "Local TTS")
        self.assertTrue(result["prefill"]["promptHidden"])
        self.assertFalse(result["prefill"]["conversationHidden"])
        self.assertTrue(result["prefill"]["conversationChecked"])
        self.assertFalse(result["prefill"]["conversationDisabled"])
        self.assertEqual(result["prefill"]["voice"], "thorsten-high")
        self.assertEqual(result["prefill"]["replaceSlug"], "rede")
        # A saved conversation keeps its speaker turns, read in the one local voice.
        self.assertEqual(result["prefill"]["text"], "Anna: Hallo.\nBen: Guten Morgen.")
        self.assertGreaterEqual(result["prefill"]["localStatusCalls"], 1)
        self.assertEqual(result["fallbackText"], "Anna: Hallo.\nBen: Guten Morgen.")
        self.assertEqual(result["payload"]["replace_slug"], "alte-rede")
        self.assertEqual(result["payload"]["provider"], "thorsten_libretranslate")
        self.assertEqual(result["payload"]["voice"], "thorsten-high")
        self.assertEqual(result["payload"]["text"], "Anna: Hallo.\nBen: Guten Morgen.")
        self.assertNotIn("prompt", result["payload"])
        self.assertTrue(result["payload"]["conversation_enabled"])
        self.assertTrue(result["payload"]["keep_local_conversation"])
        self.assertEqual(result["plainPayload"]["replace_slug"], "alte-rede")
        self.assertNotIn("conversation_enabled", result["plainPayload"])
        self.assertNotIn("keep_local_conversation", result["plainPayload"])
        self.assertFalse(result["unlabelledChecked"])
        labelled = "Anna: Hallo.\nUm 10:30 Uhr.\nFazit: Gut.\nben : Guten Morgen."
        self.assertEqual(result["boxText"], labelled)
        self.assertEqual(result["unlabelledText"], "Hallo.\nUm 10:30 Uhr.\nFazit: Gut.\nGuten Morgen.")
        self.assertEqual(result["keptText"], labelled)
        self.assertEqual(result["openAiText"], labelled)

    def test_speaker_names_are_removed_from_inline_and_header_turns(self):
        result = self.run_node_script(
            """
                const { withoutSpeakerNames } = await import("./static/js/library/create.js");
                console.log(JSON.stringify([
                  withoutSpeakerNames("Anna:\\nHallo.\\n\\nBen：\\nTag.", ["Anna", "Ben"]),
                  withoutSpeakerNames("Frau  Meier: Guten Tag.", ["Frau Meier"]),
                  withoutSpeakerNames("Anna: Hallo.", []),
                  withoutSpeakerNames("Anna: Hallo.", undefined),
                ]));
            """
        )

        self.assertEqual(result, ["Hallo.\n\nTag.", "Guten Tag.", "Anna: Hallo.", "Anna: Hallo."])

    def test_prefilling_audio_creation_from_speech_item_populates_all_speaker_rows(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.children = [];
                    this.parent = null;
                    this.className = "";
                    this.dataset = {};
                    this.hidden = false;
                    this.disabled = false;
                    this.textContent = "";
                  }
                  append(...nodes) {
                    for (const node of nodes) {
                      node.parent = this;
                      this.children.push(node);
                    }
                  }
                  remove() {
                    if (!this.parent) {
                      return;
                    }
                    this.parent.children = this.parent.children.filter((child) => child !== this);
                  }
                  setAttribute() {}
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  querySelectorAll(selector) {
                    const className = selector.startsWith(".") ? selector.slice(1) : "";
                    const matches = [];
                    const visit = (node) => {
                      if (className && String(node.className || "").split(/\\s+/u).includes(className)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    visit(this);
                    return matches;
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                }
                class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [];
                  }
                  replaceChildren(...nodes) {
                    this.children = nodes;
                    this.options = nodes;
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                class HTMLTextAreaElement extends HTMLInputElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;
                globalThis.HTMLInputElement = HTMLInputElement;
                globalThis.HTMLSelectElement = HTMLSelectElement;
                globalThis.HTMLTextAreaElement = HTMLTextAreaElement;
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const root = {
                  createElement(tag) {
                    if (tag === "input") {
                      return new HTMLInputElement();
                    }
                    if (tag === "select") {
                      return new HTMLSelectElement();
                    }
                    if (tag === "button") {
                      return new HTMLButtonElement();
                    }
                    return new HTMLElement();
                  },
                };
                const voiceOptions = ["alloy", "echo", "shimmer", "verse"].map((voice) => ({
                  value: voice,
                  textContent: voice,
                }));
                function speakerRow(name = "", voice = "") {
                  const row = root.createElement("div");
                  row.className = "saved-create-speaker-row";
                  const nameInput = new HTMLInputElement(name);
                  nameInput.className = "conversation-speaker-name-input";
                  const voiceInput = new HTMLSelectElement(voice);
                  voiceInput.className = "conversation-speaker-voice-select";
                  voiceInput.options = [...voiceOptions];
                  row.append(nameInput, voiceInput);
                  return row;
                }

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const sourceInput = new HTMLInputElement();
                const tagsInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement("Prompt");
                const conversationToggle = new HTMLInputElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                voiceSelect.options = [...voiceOptions];
                const secondaryVoiceSelect = new HTMLSelectElement("echo");
                secondaryVoiceSelect.options = [...voiceOptions];
                const conversationSpeakerList = new HTMLElement();
                conversationSpeakerList.append(speakerRow(), speakerRow());
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true, ai_ready: true },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "echo",
                  defaultVoicePrompt: "Prompt",
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    sourceInput,
                    tagsInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    secondaryVoiceSelect,
                    conversationSpeakerList,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "rede", title: "Rede", lines: [] };
                    },
                  },
                  root,
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.prefillCreateFromSavedSpeechItem({
                  slug: "rede",
                  title: "Rede",
                  conversation_enabled: true,
                  content: "Harry: Hallo.\\nSara: Hallo.\\nRon: Abend.",
                  speaker_voices: [
                    { name: "Harry", voice: "echo" },
                    { name: "Sara", voice: "shimmer" },
                    { name: "Ron", voice: "verse" },
                  ],
                });
                const rowCountAfterPrefill = conversationSpeakerList
                  .querySelectorAll(".saved-create-speaker-row")
                  .length;
                await controller.createFromText();

                console.log(JSON.stringify({
                  rowCountAfterPrefill,
                  payload: payloads[0],
                }));
            """
        )

        self.assertEqual(result["rowCountAfterPrefill"], 3)
        self.assertEqual(result["payload"]["conversation_speakers"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "shimmer"},
            {"name": "Ron", "voice": "verse"},
        ])

    def test_conversation_creation_sends_speaker_voice_rows(self):
        result = self.run_node_script(
            """
                class HTMLElement {}
                class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                    this.disabled = false;
                  }
                }
                class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [];
                  }
                }
                class HTMLTextAreaElement extends HTMLInputElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = HTMLInputElement;
                globalThis.HTMLSelectElement = HTMLSelectElement;
                globalThis.HTMLTextAreaElement = HTMLTextAreaElement;
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                class SpeakerRow extends HTMLElement {
                  constructor(name, voice) {
                    super();
                    this.nameInput = new HTMLInputElement(name);
                    this.voiceInput = new HTMLSelectElement(voice);
                  }
                  querySelector(selector) {
                    if (selector === ".conversation-speaker-name-input") {
                      return this.nameInput;
                    }
                    if (selector === ".conversation-speaker-voice-select") {
                      return this.voiceInput;
                    }
                    return null;
                  }
                }
                class SpeakerList extends HTMLElement {
                  constructor(rows) {
                    super();
                    this.rows = rows;
                  }
                  querySelectorAll(selector) {
                    return selector === ".saved-create-speaker-row" ? this.rows : [];
                  }
                }

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement("Dialog");
                const textInput = new HTMLTextAreaElement("Harry: Hallo.\\nSara: Hallo.\\nRon: Abend.");
                const promptInput = new HTMLTextAreaElement("Prompt");
                const conversationToggle = new HTMLInputElement();
                conversationToggle.checked = true;
                const voiceSelect = new HTMLSelectElement("alloy");
                const conversationSpeakerList = new SpeakerList([
                  new SpeakerRow("Harry", "echo"),
                  new SpeakerRow("Sara", "shimmer"),
                  new SpeakerRow("Ron", "verse"),
                ]);
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true, ai_ready: true },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    conversationSpeakerList,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "dialog", title: "Dialog", lines: [] };
                    },
                  },
                  root: {},
                  viewport: {
                    setTimeout() { return 0; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                await controller.createFromText();
                console.log(JSON.stringify(payloads[0]));
            """
        )

        self.assertTrue(result["conversation_enabled"])
        self.assertEqual(result["voice"], "alloy")
        self.assertEqual(result["secondary_voice"], "shimmer")
        self.assertEqual(result["conversation_speakers"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "shimmer"},
            {"name": "Ron", "voice": "verse"},
        ])

    def test_supertonic_gives_each_speaker_an_own_local_voice(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.dataset = {};
                    this.style = {};
                    this.classes = {};
                    this.classList = { toggle: (name, on) => { this.classes[name] = on; } };
                  }
                  setAttribute() {}
                  removeAttribute() {}
                  addEventListener(name, listener) { this[name] = listener; }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                    this.disabled = false;
                  }
                }
                // Like a real one: only its options can be chosen, and new options choose the first.
                class HTMLSelectElement extends HTMLElement {
                  constructor(...voices) {
                    super();
                    this.replaceChildren(...voices.map((value) => ({ value, textContent: value })));
                  }
                  replaceChildren(...options) {
                    this.options = options;
                    this.value = (options.find((option) => option.selected) || options[0])?.value || "";
                  }
                  get value() { return this.current; }
                  set value(value) { this.current = this.options.some((option) => option.value === value) ? value : ""; }
                }
                Object.assign(globalThis, {
                  HTMLElement, HTMLInputElement, HTMLSelectElement,
                  HTMLTextAreaElement: class extends HTMLInputElement {},
                  HTMLButtonElement: class extends HTMLElement {},
                  HTMLOListElement: class extends HTMLElement {},
                });
                class SpeakerRow extends HTMLElement {
                  constructor(voice) {
                    super();
                    this.name = new HTMLInputElement();
                    this.voice = new HTMLSelectElement("alloy", "ash", "echo");
                    this.voice.value = voice;
                  }
                  querySelector(selector) {
                    return {
                      ".conversation-speaker-name-input": this.name, ".conversation-speaker-voice-select": this.voice,
                    }[selector] || null;
                  }
                }

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                let finishDownload;
                const rows = [new SpeakerRow("ash"), new SpeakerRow("echo")];
                const conversationSpeakerList = new HTMLElement();
                conversationSpeakerList.querySelectorAll = () => rows;
                const refs = {
                  titleInput: new HTMLInputElement("Gespräch"),
                  textInput: new HTMLTextAreaElement("Anna: Hallo.\\nBen: Guten Tag."),
                  promptInput: new HTMLTextAreaElement(),
                  conversationToggle: new HTMLInputElement(),
                  voiceSelect: new HTMLSelectElement("alloy", "echo"),
                  createConversationPanel: new HTMLElement(),
                  conversationDetails: new HTMLElement(),
                  localProviderSetupPanel: new HTMLElement(),
                  localProviderSetupTitle: new HTMLElement(),
                  downloadThorstenVoiceButton: new HTMLButtonElement(),
                  conversationSpeakerList,
                };
                const localVoices = ["supertonic-woman", "supertonic-man", "supertonic-woman-2", "thorsten-low", "thorsten-high"];
                const supertonic = localVoices.slice(0, 3);
                const providerStatus = (ready, defaultVoice, operation = { active: false }) => ({
                  voices: localVoices.map((voice) => ({
                    voice, installed: ready.includes(voice), ready: ready.includes(voice), piper_available: true,
                  })),
                  voice_options: localVoices, default_voice: defaultVoice,
                  translation: { installed: ready.length > 0, ready: ready.length > 0, managed: true }, operation,
                });
                let localStatus = providerStatus([], "supertonic-woman");
                const state = {
                  creatingText: false, createReplaceSlug: "", createTags: [], defaultVoice: "alloy",
                  serverStatus: { api_key_present: true, ai_ready: true, voice_options: ["alloy", "echo"] },
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: { loading: false, lines: [], lineCount: 0, undoStack: [], message: "", requestId: 0 },
                };
                const payloads = [];
                const downloads = [];
                const controller = createLibraryCreateController({
                  state, refs,
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "gespraech", title: "Gespräch", lines: [] };
                    },
                    getLocalProviderStatus: async () => localStatus,
                    installLocalProviderVoice(...asked) {
                      downloads.push(asked);
                      return new Promise((resolve) => { finishDownload = resolve; });
                    },
                  },
                  root: { createElement: () => ({ value: "", textContent: "", selected: false }) },
                  viewport: { setTimeout: () => 0, clearTimeout() {} },
                  callbacks: { setCreateTags: (tags) => { state.createTags = tags; }, tagEditorValues: (tags) => tags },
                });
                const view = () => ({
                  voice: refs.voiceSelect.value, setup: !refs.localProviderSetupPanel.hidden && [
                    refs.localProviderSetupTitle.textContent, refs.downloadThorstenVoiceButton.textContent,
                  ],
                  panel: !refs.createConversationPanel.hidden, details: !refs.conversationDetails.hidden,
                  onlyKeepsTurns: refs.createConversationPanel.classes["is-local"],
                  options: refs.voiceSelect.options.map((option) => option.textContent),
                  speakers: rows.map((row) => row.voice.value),
                  speakerOptions: rows[1].voice.options.map((option) => option.value),
                });
                const settle = () => new Promise((resolve) => setImmediate(resolve));
                const chooseVoice = (voice) => {
                  refs.voiceSelect.value = voice;
                  refs.voiceSelect.change();
                  return view();
                };
                controller.bindEvents();

                // Nothing is installed yet. All Supertonic voices are one download.
                controller.setCreateProvider("thorsten_libretranslate");
                refs.conversationToggle.checked = true;
                await settle();
                const newcomer = view();
                const otherVoice = chooseVoice("supertonic-man");
                refs.downloadThorstenVoiceButton.click({});
                localStatus = providerStatus([], "supertonic-woman", { active: true, part: "supertonic-3", phase: "downloading_model" });
                await controller.refreshLocalProviderStatus();
                const downloading = view();
                localStatus = providerStatus(supertonic, "supertonic-woman");
                finishDownload(localStatus);
                await settle();
                const downloaded = view();

                // Someone who has only Thorsten keeps that voice, and can download Supertonic from the list.
                localStatus = providerStatus(["thorsten-high"], "thorsten-high");
                controller.resetCreateTextComposer({ provider: "thorsten_libretranslate" });
                await settle();
                refs.conversationToggle.checked = true;
                controller.syncConversationCreateState();
                const thorstenAlone = view();
                const offered = chooseVoice("supertonic-woman");
                controller.resetCreateTextComposer({ provider: "thorsten_libretranslate" });
                await settle();

                // The voices are downloaded in Settings while the form is open.
                localStatus = providerStatus([...supertonic, "thorsten-high"], "supertonic-woman");
                await controller.refreshLocalProviderStatus();
                refs.titleInput.value = "Gespräch";
                refs.textInput.value = "Anna: Hallo.\\nBen: Guten Tag.";
                refs.conversationToggle.checked = true;
                controller.syncConversationCreateState();
                const installed = view();

                // The learner may choose any voice for anyone, also the same one twice.
                rows[1].voice.value = "supertonic-woman";
                controller.syncConversationCreateState();
                const same = view().speakers;

                // With more people than voices they start again. Thorsten speaks only when chosen.
                rows.push(new SpeakerRow(""), new SpeakerRow(""), new SpeakerRow(""));
                controller.syncConversationCreateState();
                const many = view().speakers;
                rows.length = 2;

                rows[0].voice.value = "thorsten-high";
                rows[1].voice.value = "supertonic-man";
                rows[0].name.value = "Anna";
                controller.syncConversationCreateState();
                await controller.createFromText();

                // While something else downloads, the form does not name its own voice.
                localStatus = { ...localStatus, operation: { active: true, part: "parakeet-v3", phase: "downloading_model" } };
                controller.setCreateProvider("thorsten_libretranslate");
                await settle();
                const otherDownload = refs.localProviderSetupTitle.textContent;

                controller.setCreateProvider("openai");
                const openai = view();
                console.log(JSON.stringify({
                  newcomer, otherVoice, downloads, downloading, downloaded, thorstenAlone, offered,
                  installed, same, many, payload: payloads[0], otherDownload, openai,
                }));
            """
        )

        missing = ["Supertonic model is not downloaded", "Download Supertonic"]
        voices = ["Supertonic, woman", "Supertonic, man", "Supertonic, woman 2", "Thorsten Low", "Thorsten High"]
        for name, voice, setup, panel in (
            ("newcomer", "supertonic-woman", missing, False), ("otherVoice", "supertonic-man", missing, False),
            ("downloading", "supertonic-man", ["Downloading Supertonic model…", "Setting up…"], False),
            ("downloaded", "supertonic-man", False, True),
            ("thorstenAlone", "thorsten-high", False, False), ("offered", "supertonic-woman", missing, False),
            ("installed", "supertonic-woman", False, True),
        ):
            with self.subTest(name):
                view = result[name]
                self.assertEqual((view["voice"], view["setup"], view["panel"]), (voice, setup, panel))
                self.assertEqual(view["options"], voices)
        # Without a part, so the translation follows.
        self.assertEqual(result["downloads"], [["supertonic-man"]])
        installed = result["installed"]
        self.assertEqual((installed["details"], installed["onlyKeepsTurns"]), (True, False))
        self.assertEqual(installed["speakers"], ["supertonic-woman", "supertonic-man"])
        # A voice that still has to be downloaded can only be chosen above, where its button is.
        self.assertEqual(installed["speakerOptions"],
                         ["supertonic-woman", "supertonic-man", "supertonic-woman-2", "thorsten-high"])
        self.assertEqual(result["same"], ["supertonic-woman"] * 2)
        self.assertEqual(result["many"][2:], ["supertonic-man", "supertonic-woman-2", "supertonic-woman"])
        payload = result["payload"]
        self.assertEqual((payload["provider"], payload["voice"]), ("thorsten_libretranslate", "supertonic-woman"))
        self.assertTrue(payload["conversation_enabled"] and payload["keep_local_conversation"])
        self.assertEqual(payload["conversation_speakers"], [
            {"name": "Anna", "voice": "thorsten-high"}, {"name": "", "voice": "supertonic-man"},
        ])
        self.assertEqual(result["otherDownload"], "Setting up local models…")
        self.assertEqual(set(result["openai"]["speakerOptions"]), {"alloy", "echo"})

    def test_openai_create_mode_preserves_selected_voice_when_syncing_options(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.disabled = false;
                    this.attributes = {};
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [
                      { value: "alloy" },
                      { value: "ash" },
                      { value: "shimmer" },
                    ];
                    this.selectedIndex = this.options.findIndex((option) => option.value === value);
                  }
                  replaceChildren(...nodes) {
                    this.options = nodes;
                    const selected = nodes.find((option) => option.selected) || nodes[0];
                    this.value = selected ? selected.value : "";
                    this.selectedIndex = selected ? nodes.indexOf(selected) : -1;
                  }
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement("OpenAI Voice");
                const textInput = new HTMLTextAreaElement("Hallo.");
                const promptInput = new HTMLTextAreaElement("Prompt");
                const voiceSelect = new HTMLSelectElement("ash");
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: {
                    api_key_present: true, ai_ready: true,
                    voice_options: ["alloy", "ash", "shimmer"],
                    default_voice: "alloy",
                  },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "shimmer",
                  defaultVoicePrompt: "Prompt",
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "openai-voice", title: "OpenAI Voice", lines: [] };
                    },
                  },
                  root: {
                    createElement(tagName) {
                      return tagName === "option"
                        ? { value: "", textContent: "", selected: false }
                        : new HTMLElement();
                    },
                  },
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                await controller.createFromText();
                console.log(JSON.stringify({ voice: payloads[0].voice }));
            """
        )

        self.assertEqual(result["voice"], "ash")

    def test_thorsten_libretranslate_create_mode_sends_local_provider_payload(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.disabled = false;
                    this.attributes = {};
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                };
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [{ value: "alloy" }, { value: "ash" }];
                    this.selectedIndex = 0;
                  }
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement("Prompt");
                const voiceSelect = new HTMLSelectElement("alloy");
                const conversationToggle = new HTMLInputElement();
                conversationToggle.checked = true;
                const createVoiceField = new HTMLElement();
                const createPromptField = new HTMLElement();
                const createConversationPanel = new HTMLElement();
                const createProviderLabel = new HTMLElement();
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: {
                    api_key_present: false,
                    thorsten_voice_options: ["thorsten-low", "thorsten-medium", "thorsten-high"],
                    default_thorsten_voice: "thorsten-medium",
                  },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  localProvider: {
                    status: {
                      libretranslate_ready: true,
                      voice_options: ["thorsten-low", "thorsten-medium", "thorsten-high"],
                      default_voice: "thorsten-medium",
                      voices: [
                        { voice: "thorsten-low", installed: true, piper_available: true, ready: true },
                        { voice: "thorsten-medium", installed: true, piper_available: true, ready: true },
                        { voice: "thorsten-high", installed: true, piper_available: true, ready: true },
                      ],
                      translation: { label: "German to English translation", installed: true, ready: true, managed: true },
                      operation: { active: false },
                    },
                    loading: false,
                    installing: false,
                    requestId: 0,
                    error: false,
                  },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                    conversationToggle,
                    createVoiceField,
                    createPromptField,
                    createConversationPanel,
                    createProviderLabel,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "lokal", title: "Lokal", lines: [] };
                    },
                  },
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.resetCreateTextComposer({ provider: "openai" });
                const openAiUi = {
                  label: createProviderLabel.textContent,
                };
                controller.resetCreateTextComposer({ provider: "thorsten_libretranslate" });
                voiceSelect.value = "thorsten-high";
                const modeUi = {
                  label: createProviderLabel.textContent,
                  voiceHidden: createVoiceField.hidden,
                  promptHidden: createPromptField.hidden,
                  conversationHidden: createConversationPanel.hidden,
                  conversationDisabled: conversationToggle.disabled,
                };
                titleInput.value = "Lokal";
                textInput.value = "Hallo.";
                await controller.createFromText();
                console.log(JSON.stringify({ openAiUi, modeUi, payload: payloads[0], status: state.sourceStatus }));
            """
        )

        self.assertEqual(result["openAiUi"]["label"], "OpenAI TTS")
        self.assertEqual(result["modeUi"]["label"], "Local TTS")
        self.assertFalse(result["modeUi"]["voiceHidden"])
        self.assertTrue(result["modeUi"]["promptHidden"])
        self.assertTrue(result["modeUi"]["conversationHidden"])
        self.assertTrue(result["modeUi"]["conversationDisabled"])
        self.assertEqual(result["payload"]["provider"], "thorsten_libretranslate")
        self.assertEqual(result["payload"]["voice"], "thorsten-high")
        self.assertNotIn("prompt", result["payload"])
        self.assertNotIn("conversation_enabled", result["payload"])
        self.assertNotEqual(result["status"], "OPENAI_API_KEY is required to create new practice.")

    def test_thorsten_create_mode_downloads_selected_local_voice(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.disabled = false;
                    this.attributes = {};
                    this.dataset = {};
                    this.style = {};
                    this.classList = { toggle() {} };
                    this.listeners = {};
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  removeAttribute(name) {
                    delete this.attributes[name];
                  }
                }
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [
                      { value: "thorsten-medium" },
                      { value: "thorsten-high" },
                    ];
                    this.selectedIndex = 0;
                  }
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  async click() {
                    return this.listeners.click?.({ target: this });
                  }
                };
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement("Lokal");
                const textInput = new HTMLTextAreaElement("Hallo.");
                const promptInput = new HTMLTextAreaElement("Prompt");
                const voiceSelect = new HTMLSelectElement("thorsten-high");
                const savedLibraryCreateView = new HTMLElement();
                const saveTextButton = new HTMLButtonElement();
                const downloadThorstenVoiceButton = new HTMLButtonElement();
                const localProviderSetupPanel = new HTMLElement();
                const localProviderSetupTitle = new HTMLElement();
                const localProviderSetupStatus = new HTMLElement();
                const localProviderSetupProgress = new HTMLElement();
                const localProviderSetupProgressFill = new HTMLElement();
                const localProviderSetupProgressLabel = new HTMLElement();
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: {
                    api_key_present: false,
                    thorsten_voice_options: ["thorsten-medium", "thorsten-high"],
                    default_thorsten_voice: "thorsten-medium",
                  },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  localProvider: {
                    status: {
                      libretranslate_ready: true,
                      voice_options: ["thorsten-medium", "thorsten-high"],
                      default_voice: "thorsten-medium",
                      voices: [
                        { voice: "thorsten-medium", installed: true, piper_available: true, ready: true },
                        {
                          voice: "thorsten-high",
                          installed: false,
                          piper_available: true,
                          ready: false,
                          model_path: "/tmp/de_DE-thorsten-high.onnx",
                        },
                      ],
                      translation: {
                        label: "German to English translation",
                        package_dir: "/tmp/translation",
                        installed: false,
                        ready: false,
                        managed: true,
                      },
                      operation: { active: false },
                    },
                    loading: false,
                    installing: false,
                    requestId: 0,
                    error: false,
                  },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const installs = [];
                let resolveInstall;
                const installPromise = new Promise((resolve) => {
                  resolveInstall = resolve;
                });
                const installedStatus = {
                  libretranslate_ready: true,
                  voice_options: ["thorsten-medium", "thorsten-high"],
                  default_voice: "thorsten-medium",
                  voices: [
                    { voice: "thorsten-medium", installed: true, piper_available: true, ready: true },
                    { voice: "thorsten-high", installed: true, piper_available: true, ready: true },
                  ],
                  translation: { label: "German to English translation", installed: true, ready: true, managed: true },
                  operation: { active: false },
                };
                let statusRefreshes = 0;
                const api = {
                  async installLocalProviderVoice(voice) {
                    installs.push(voice);
                    return installPromise;
                  },
                };
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    savedLibraryCreateView,
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                    saveTextButton,
                    downloadThorstenVoiceButton,
                    localProviderSetupPanel,
                    localProviderSetupTitle,
                    localProviderSetupStatus,
                    localProviderSetupProgress,
                    localProviderSetupProgressFill,
                    localProviderSetupProgressLabel,
                  },
                  api,
                  root: {},
                  viewport: {
                    setTimeout() { return 0; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.bindEvents();
                const initial = { ...state.localProvider.status, default_voice: "thorsten-high" };
                api.getLocalProviderStatus = async () => initial;
                state.localProvider.status = null;
                state.defaultThorstenVoice = "thorsten-high";
                controller.resetCreateTextComposer({ provider: "thorsten_libretranslate" });
                await Promise.resolve();
                const fallback = voiceSelect.value;
                titleInput.value = "Lokal";
                textInput.value = "Hallo.";
                voiceSelect.value = "thorsten-high";
                voiceSelect.listeners.change();
                await controller.refreshLocalProviderStatus();
                controller.syncCreateButtonState();
                const before = {
                  fallback,
                  generateDisabled: saveTextButton.disabled,
                  generateTitle: saveTextButton.title,
                  setupHidden: localProviderSetupPanel.hidden,
                  setupTitle: localProviderSetupTitle.textContent,
                  setupStatus: localProviderSetupStatus.textContent,
                  downloadHidden: downloadThorstenVoiceButton.hidden,
                  downloadText: downloadThorstenVoiceButton.textContent,
                };
                api.getLocalProviderStatus = async () => {
                  statusRefreshes += 1;
                  return installedStatus;
                };
                downloadThorstenVoiceButton.click();
                controller.setCreateProvider("thorsten_libretranslate");
                await Promise.resolve();
                const during = {
                  generateDisabled: saveTextButton.disabled,
                  generateTitle: saveTextButton.title,
                  downloadDisabled: downloadThorstenVoiceButton.disabled,
                  downloadText: downloadThorstenVoiceButton.textContent,
                  progressHidden: localProviderSetupProgress.hidden,
                  progressLabel: localProviderSetupProgressLabel.textContent,
                  status: state.sourceStatus,
                };
                resolveInstall(installedStatus);
                await Promise.resolve();
                await Promise.resolve();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const after = {
                  installs,
                  statusRefreshes,
                  generateDisabled: saveTextButton.disabled,
                  generateTitle: saveTextButton.title,
                  downloadHidden: downloadThorstenVoiceButton.hidden,
                  downloadDisabled: downloadThorstenVoiceButton.disabled,
                  progressHidden: localProviderSetupProgress.hidden,
                  status: localProviderSetupStatus.textContent,
                };
                console.log(JSON.stringify({ before, during, after }));
            """
        )

        self.assertTrue(result["before"]["generateDisabled"])
        self.assertEqual(result["before"]["fallback"], "thorsten-medium")
        # Hovering the disabled Generate button says why it is off.
        self.assertEqual(result["before"]["generateTitle"], "Download the selected voice first.")
        self.assertEqual(result["during"]["generateTitle"], "Wait for the local voice to finish setting up.")
        self.assertEqual(result["after"]["generateTitle"], "")
        self.assertFalse(result["before"]["setupHidden"])
        self.assertEqual(result["before"]["setupTitle"], "Thorsten High model is not downloaded")
        self.assertEqual(result["before"]["setupStatus"], "First time download and setup can take a few minutes")
        self.assertNotIn("/tmp/de_DE-thorsten-high.onnx", result["before"]["setupTitle"])
        self.assertNotIn("/tmp/translation", result["before"]["setupStatus"])
        self.assertFalse(result["before"]["downloadHidden"])
        self.assertEqual(result["before"]["downloadText"], "Download Thorsten High")
        self.assertTrue(result["during"]["generateDisabled"])
        self.assertTrue(result["during"]["downloadDisabled"])
        self.assertEqual(result["during"]["downloadText"], "Setting up…")
        self.assertFalse(result["during"]["progressHidden"])
        self.assertEqual(result["during"]["progressLabel"], "Working")
        self.assertIn("Setting up Thorsten High and local translation", result["during"]["status"])
        self.assertEqual(result["after"]["installs"], ["thorsten-high"])
        self.assertGreaterEqual(result["after"]["statusRefreshes"], 1)
        self.assertFalse(result["after"]["generateDisabled"])
        self.assertTrue(result["after"]["downloadHidden"])
        self.assertFalse(result["after"]["downloadDisabled"])
        self.assertTrue(result["after"]["progressHidden"])

    def test_thorsten_create_mode_prompts_for_missing_translation_model(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.disabled = false;
                    this.attributes = {};
                    this.dataset = {};
                    this.style = {};
                    this.classList = { toggle() {} };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  removeAttribute(name) {
                    delete this.attributes[name];
                  }
                }
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [{ value: "thorsten-high" }];
                  }
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement("Lokal");
                const textInput = new HTMLTextAreaElement("Hallo.");
                const promptInput = new HTMLTextAreaElement("Prompt");
                const voiceSelect = new HTMLSelectElement("thorsten-high");
                const saveTextButton = new HTMLButtonElement();
                const downloadThorstenVoiceButton = new HTMLButtonElement();
                const localProviderSetupPanel = new HTMLElement();
                const localProviderSetupTitle = new HTMLElement();
                const localProviderSetupStatus = new HTMLElement();
                const localProviderSetupProgress = new HTMLElement();
                const localProviderSetupProgressFill = new HTMLElement();
                const localProviderSetupProgressLabel = new HTMLElement();
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: {
                    api_key_present: false,
                    thorsten_voice_options: ["thorsten-high"],
                    default_thorsten_voice: "thorsten-high",
                  },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  localProvider: {
                    status: {
                      libretranslate_ready: false,
                      voice_options: ["thorsten-high"],
                      default_voice: "thorsten-high",
                      voices: [
                        { voice: "thorsten-high", installed: true, piper_available: true, ready: true },
                      ],
                      translation: {
                        label: "German to English translation",
                        package_dir: "/tmp/translation",
                        installed: false,
                        ready: false,
                        managed: true,
                      },
                      operation: { active: false },
                    },
                    loading: false,
                    installing: false,
                    requestId: 0,
                    error: false,
                  },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                    saveTextButton,
                    downloadThorstenVoiceButton,
                    localProviderSetupPanel,
                    localProviderSetupTitle,
                    localProviderSetupStatus,
                    localProviderSetupProgress,
                    localProviderSetupProgressFill,
                    localProviderSetupProgressLabel,
                  },
                  api: {},
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.setCreateProvider("thorsten_libretranslate");
                controller.syncCreateButtonState();
                console.log(JSON.stringify({
                  setupHidden: localProviderSetupPanel.hidden,
                  downloadHidden: downloadThorstenVoiceButton.hidden,
                  downloadText: downloadThorstenVoiceButton.textContent,
                  generateDisabled: saveTextButton.disabled,
                  title: localProviderSetupTitle.textContent,
                  status: localProviderSetupStatus.textContent,
                }));
            """
        )

        self.assertFalse(result["setupHidden"])
        self.assertFalse(result["downloadHidden"])
        self.assertEqual(result["downloadText"], "Download German to English translation")
        self.assertTrue(result["generateDisabled"])
        self.assertEqual(result["title"], "German to English translation model is not downloaded")
        self.assertEqual(result["status"], "")

    def test_thorsten_create_mode_retries_failed_local_setup_with_force(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.disabled = false;
                    this.attributes = {};
                    this.dataset = {};
                    this.style = {};
                    this.listeners = {};
                    this.classList = { toggle() {} };
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  removeAttribute(name) {
                    delete this.attributes[name];
                  }
                }
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [{ value: "thorsten-high" }];
                  }
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  async click() {
                    return this.listeners.click?.({
                      target: this,
                      preventDefault() {},
                      stopPropagation() {},
                    });
                  }
                };
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement("Lokal");
                const textInput = new HTMLTextAreaElement("Hallo.");
                const promptInput = new HTMLTextAreaElement("Prompt");
                const voiceSelect = new HTMLSelectElement("thorsten-high");
                const saveTextButton = new HTMLButtonElement();
                const downloadThorstenVoiceButton = new HTMLButtonElement();
                const localProviderSetupPanel = new HTMLElement();
                const localProviderSetupTitle = new HTMLElement();
                const localProviderSetupStatus = new HTMLElement();
                const localProviderSetupProgress = new HTMLElement();
                const localProviderSetupProgressFill = new HTMLElement();
                const localProviderSetupProgressLabel = new HTMLElement();
                const readyStatus = {
                  libretranslate_ready: false,
                  voice_options: ["thorsten-high"],
                  default_voice: "thorsten-high",
                  voices: [
                    { voice: "thorsten-high", installed: true, piper_available: true, ready: true },
                  ],
                  translation: {
                    label: "German to English translation",
                    installed: true,
                    ready: true,
                    managed: true,
                  },
                  operation: { active: false },
                };
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: {
                    api_key_present: false,
                    thorsten_voice_options: ["thorsten-high"],
                    default_thorsten_voice: "thorsten-high",
                  },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  localProvider: {
                    status: {
                      ...readyStatus,
                      operation: { active: false, phase: "error", error: "download failed" },
                    },
                    loading: false,
                    installing: false,
                    requestId: 0,
                    error: true,
                  },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const installs = [];
                const api = {
                  async installLocalProviderVoice(voice, options) {
                    installs.push({ voice, options });
                    return readyStatus;
                  },
                };
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                    saveTextButton,
                    downloadThorstenVoiceButton,
                    localProviderSetupPanel,
                    localProviderSetupTitle,
                    localProviderSetupStatus,
                    localProviderSetupProgress,
                    localProviderSetupProgressFill,
                    localProviderSetupProgressLabel,
                  },
                  api,
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.bindEvents();
                controller.setCreateProvider("thorsten_libretranslate");
                controller.syncCreateButtonState();
                const before = {
                  setupHidden: localProviderSetupPanel.hidden,
                  downloadHidden: downloadThorstenVoiceButton.hidden,
                  downloadText: downloadThorstenVoiceButton.textContent,
                  title: localProviderSetupTitle.textContent,
                  status: localProviderSetupStatus.textContent,
                };
                const translation = { ...readyStatus.translation, installed: false, ready: false };
                state.localProvider.status = { ...readyStatus, translation };
                controller.syncCreateButtonState();
                const translationMissingTitle = saveTextButton.title;
                translation.installed = true;
                controller.syncCreateButtonState();
                const programMissing = [localProviderSetupTitle.textContent, saveTextButton.title];
                translation.installed = false;
                await downloadThorstenVoiceButton.click();
                await Promise.resolve();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const retried = [...installs];
                api.installLocalProviderVoice = async () => { throw new Error("no connection"); };
                state.localProvider.status = { ...readyStatus, translation };
                await downloadThorstenVoiceButton.click();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const failed = {
                  title: localProviderSetupTitle.textContent,
                  source: state.sourceStatus,
                  button: downloadThorstenVoiceButton.textContent,
                };
                // Through the real requests, because in German the answer counts the translation as done.
                const sent = [];
                globalThis.fetch = async (_url, { body }) => {
                  sent.push(JSON.parse(body));
                  return new Response(JSON.stringify({ ...readyStatus, translation }));
                };
                api.installLocalProviderVoice = (await import("./static/js/api.js")).installLocalProviderVoice;
                const german = [];
                globalThis.document = { documentElement: { dataset: { uiLanguage: "de" } } };
                for (const voice of ["thorsten-high", "supertonic-man"]) {
                  voiceSelect.value = voice;
                  await downloadThorstenVoiceButton.click();
                  await new Promise((resolve) => setTimeout(resolve, 0));
                  german.push([sent.pop(), state.localProvider.status.translation.ready]);
                  state.localProvider.status = { ...readyStatus, translation };
                }
                console.log(JSON.stringify({ before, installs: retried, translationMissingTitle, programMissing, failed, german }));
            """
        )

        self.assertFalse(result["before"]["setupHidden"])
        self.assertFalse(result["before"]["downloadHidden"])
        self.assertEqual(result["before"]["downloadText"], "Retry local setup")
        self.assertEqual(result["before"]["title"], "download failed")
        self.assertEqual(result["before"]["status"], "")
        self.assertEqual(
            result["installs"],
            [{"voice": "thorsten-high"}],
        )
        self.assertEqual(result["translationMissingTitle"], "Download the translation model first.")
        self.assertEqual(result["programMissing"], [
            "The translation program needs to be installed.", "Finish local setup first.",
        ])
        self.assertEqual(result["german"], [
            [{"voice": "thorsten-high", "part": "voice"}, True],
            [{"voice": "supertonic-man", "part": "supertonic-3"}, True],
        ])
        # A failure shows once, in the panel.
        self.assertEqual(
            result["failed"],
            {"title": "no connection", "source": "", "button": "Retry local setup"},
        )

    def test_thorsten_create_mode_hides_setup_panel_when_selected_model_is_ready(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.disabled = false;
                    this.dataset = {};
                    this.attributes = {};
                    this.style = {};
                    this.classList = { toggle() {} };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  removeAttribute(name) {
                    delete this.attributes[name];
                  }
                }
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [
                      { value: "thorsten-medium" },
                      { value: "thorsten-high" },
                    ];
                  }
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement("Lokal");
                const textInput = new HTMLTextAreaElement("Hallo.");
                const promptInput = new HTMLTextAreaElement("Prompt");
                const voiceSelect = new HTMLSelectElement("thorsten-high");
                const savedLibraryCreateView = new HTMLElement();
                const saveTextButton = new HTMLButtonElement();
                const downloadThorstenVoiceButton = new HTMLButtonElement();
                const localProviderSetupPanel = new HTMLElement();
                const localProviderSetupStatus = new HTMLElement();
                const localProviderSetupProgress = new HTMLElement();
                const localProviderSetupProgressFill = new HTMLElement();
                const localProviderSetupProgressLabel = new HTMLElement();
                const createPromptField = new HTMLElement();
                const createConversationPanel = new HTMLElement();
                const conversationToggle = new HTMLInputElement();
                conversationToggle.checked = true;
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: {
                    api_key_present: false,
                    thorsten_voice_options: ["thorsten-medium", "thorsten-high"],
                    default_thorsten_voice: "thorsten-medium",
                  },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  localProvider: {
                    status: {
                      libretranslate_ready: false,
                      voice_options: ["thorsten-medium", "thorsten-high"],
                      default_voice: "thorsten-medium",
                      voices: [
                        { voice: "thorsten-medium", installed: true, piper_available: true, ready: true },
                        { voice: "thorsten-high", installed: true, piper_available: true, ready: true },
                      ],
                      translation: { label: "German to English translation", installed: true, ready: true, managed: true },
                      operation: { active: false },
                    },
                    loading: false,
                    installing: false,
                    requestId: 0,
                    error: false,
                  },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    savedLibraryCreateView,
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                    saveTextButton,
                    downloadThorstenVoiceButton,
                    localProviderSetupPanel,
                    localProviderSetupStatus,
                    localProviderSetupProgress,
                    localProviderSetupProgressFill,
                    localProviderSetupProgressLabel,
                    createPromptField,
                    createConversationPanel,
                    conversationToggle,
                  },
                  api: {},
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.setCreateProvider("thorsten_libretranslate");
                voiceSelect.value = "thorsten-high";
                controller.syncCreateButtonState();
                console.log(JSON.stringify({
                  setupHidden: localProviderSetupPanel.hidden,
                  downloadHidden: downloadThorstenVoiceButton.hidden,
                  generateDisabled: saveTextButton.disabled,
                  promptHidden: createPromptField.hidden,
                  conversationHidden: createConversationPanel.hidden,
                  conversationDisabled: conversationToggle.disabled,
                  providerMarker: savedLibraryCreateView.dataset.createProvider,
                }));
            """
        )

        self.assertTrue(result["setupHidden"])
        self.assertTrue(result["downloadHidden"])
        self.assertFalse(result["generateDisabled"])
        self.assertTrue(result["promptHidden"])
        self.assertTrue(result["conversationHidden"])
        self.assertTrue(result["conversationDisabled"])
        self.assertEqual(result["providerMarker"], "thorsten_libretranslate")

    def test_unavailable_speech_audio_button_can_trigger_generation_flow(self):
        result = self.run_node_script(
            """
                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.disabled = false;
                    this.dataset = {};
                    this.attributes = {};
                    this.listeners = {};
                    this.classList = { toggle() {} };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = value;
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  async click() {
                    await this.listeners.click?.({ target: this });
                  }
                }
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const speechAudioToggleButton = new HTMLButtonElement();
                const state = {
                  speech: {
                    audioEnabled: false,
                    speed: 1,
                    wordIndex: -1,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                  },
                  sessionRecordingMode: false,
                  compareSourceAudioPlaying: false,
                };
                let unavailableClicks = 0;
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { speechAudioToggleButton },
                  windowRef: { HTMLElement, HTMLButtonElement },
                  callbacks: {
                    currentLine: () => ({ id: 1, german: "Hallo Welt.", audio_url: "" }),
                    currentSessionIsSpeech: () => true,
                    handleSpeechSourceAudioUnavailable: async () => {
                      unavailableClicks += 1;
                    },
                    speechSourceAudioUnavailableActionAvailable: () => true,
                  },
                });

                controller.syncSpeechAudioToggle();
                controller.bindEvents();
                await speechAudioToggleButton.click();

                console.log(JSON.stringify({
                  disabled: speechAudioToggleButton.disabled,
                  mode: speechAudioToggleButton.dataset.audioMode,
                  label: speechAudioToggleButton.attributes["aria-label"],
                  unavailableClicks,
                }));
            """
        )

        self.assertEqual(
            result,
            {
                "disabled": False,
                "mode": "unavailable",
                "label": "Source audio unavailable",
                "unavailableClicks": 1,
            },
        )

    def test_starting_speech_playback_closes_active_meaning_panel(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  querySelectorAll() {
                    return [];
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const state = {
                  speech: {
                    audioEnabled: false,
                    pauseOnMeaningEnabled: false,
                    punctuationPausesEnabled: true,
                    speed: 1,
                    wordIndex: 4,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                    playing: false,
                  },
                  sessionRecordingMode: false,
                  compareSourceAudioPlaying: false,
                  speechTickStartedAt: 0,
                  speechTickDurationMs: 0,
                  highlightTimer: null,
                };
                const calls = [];
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { sentenceCard: new HTMLElement() },
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    performance: { now: () => 1000 },
                    setTimeout() {
                      calls.push("timer");
                      return 1;
                    },
                    clearTimeout() {},
                    clearInterval() {},
                  },
                  callbacks: {
                    clearActiveVocabHelp() {
                      calls.push("clear-meaning");
                    },
                    currentLine: () => ({ id: 1, german: "Hallo Welt heute." }),
                    currentSessionIsSpeech: () => true,
                    startSpeechStatsTimer() {
                      calls.push("stats");
                    },
                    startSpeechTurnRecording: async () => {
                      calls.push("recording");
                    },
                    setSessionStatus(status) {
                      calls.push(`status:${status}`);
                    },
                  },
                });

                await controller.startSpeechWordPlayback();
                console.log(JSON.stringify({
                  calls,
                  playing: state.speech.playing,
                }));
            """
        )

        self.assertIn("clear-meaning", result["calls"])
        self.assertLess(result["calls"].index("clear-meaning"), result["calls"].index("recording"))
        self.assertTrue(result["playing"])

    def test_speech_phase_uses_current_text_title_for_every_playback_state(self):
        result = self.run_node_script(
            """
                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const phases = [];
                const state = { speech: { playing: false, wordIndex: -1 } };
                const controller = createSpeechPlaybackController({
                  state,
                  windowRef: { HTMLElement, HTMLButtonElement },
                  callbacks: {
                    currentLine: () => ({ id: 1, german: "Hallo Welt." }),
                    currentPracticeTitle: () => "Rede zur Pruefung",
                    setPhase(text, detail = "") {
                      phases.push({ text, detail });
                    },
                  },
                });

                controller.setSpeechPracticePhase();
                state.speech.playing = true;
                state.speech.wordIndex = 0;
                controller.setSpeechPracticePhase();
                state.speech.playing = false;
                controller.setSpeechPracticePhase();
                state.speech.wordIndex = 2;
                controller.setSpeechPracticePhase();
                console.log(JSON.stringify(phases));
            """
        )

        self.assertEqual(
            result,
            [
                {"text": "Rede zur Pruefung", "detail": ""},
                {"text": "Rede zur Pruefung", "detail": ""},
                {"text": "Rede zur Pruefung", "detail": ""},
                {"text": "Rede zur Pruefung", "detail": ""},
            ],
        )

    def test_source_audio_word_timing_normalization_spaces_overlaps(self):
        result = self.run_node_script(
            """
                const { normalizeSpeechSourceWordTimingsForPlayback } = await import("./static/js/speech/playback.js");
                const timings = normalizeSpeechSourceWordTimingsForPlayback([
                  { word_index: 0, start: 0.2, end: 1.2 },
                  { word_index: 1, start: 1.2, end: 2.2 },
                  { word_index: 2, start: 2.2, end: 3.2 },
                  { word_index: 3, start: 1.5, end: 2.5 },
                  { word_index: 4, start: 1.7, end: 2.7 },
                ], {
                  wordCount: 5,
                  audioStart: 0.2,
                  audioEnd: 4.2,
                });
                const deltas = timings.slice(1).map((timing, index) => (
                  Number((timing.start - timings[index].start).toFixed(3))
                ));
                console.log(JSON.stringify({
                  wordIndexes: timings.map((timing) => timing.wordIndex),
                  starts: timings.map((timing) => Number(timing.start.toFixed(3))),
                  deltas,
                  cappedEnd: Number(timings[2].end.toFixed(3)),
                }));
            """
        )

        self.assertEqual(result["wordIndexes"], [0, 1, 2, 3, 4])
        self.assertEqual(result["starts"], [0.2, 0.633, 1.067, 1.5, 2.1])
        self.assertTrue(all(delta >= 0.26 for delta in result["deltas"]))
        self.assertEqual(result["cappedEnd"], result["starts"][3])

    def test_source_audio_word_timing_normalization_offsets_line_relative_indexes(self):
        result = self.run_node_script(
            """
                const { normalizeSpeechSourceWordTimingsForPlayback } = await import("./static/js/speech/playback.js");
                const timings = normalizeSpeechSourceWordTimingsForPlayback([
                  { word_index: 0, start: 0.0, end: 0.2 },
                  { word_index: 1, start: 0.2, end: 0.4 },
                  { word_index: 2, start: 0.4, end: 0.6 },
                  { word_index: 3, start: 0.6, end: 0.8 },
                  { word_index: 4, start: 0.8, end: 1.0 },
                  { word_index: 5, start: 1.0, end: 1.2 },
                  { word_index: 6, start: 1.2, end: 1.4 },
                ], {
                  startWordIndex: 5,
                  wordCount: 10,
                  audioStart: 0.0,
                  audioEnd: 2.0,
                });

                console.log(JSON.stringify({
                  wordIndexes: timings.map((timing) => timing.wordIndex),
                }));
            """
        )

        self.assertEqual(result["wordIndexes"], [5, 6, 7, 8, 9, 10, 11])

    def test_source_audio_seek_interpolates_inserted_words_between_timing_anchors(self):
        result = self.run_node_script(
            """
                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const line = {
                  id: 1,
                  german: "eins zwei drei",
                  audio_url: "/media/source.mp3",
                  audio_start: 0,
                  audio_end: 3,
                  audio_duration: 3,
                  word_timings: [
                    { word_index: 0, word: "eins", start: 0, end: 1 },
                    { word_index: 2, word: "drei", start: 2, end: 3 },
                  ],
                };
                const audio = {
                  currentTime: 0,
                  src: "/media/source.mp3",
                  currentSrc: "/media/source.mp3",
                  getAttribute(name) {
                    return name === "src" ? "/media/source.mp3" : "";
                  },
                };
                const state = {
                  audio,
                  speech: {
                    audioEnabled: true,
                    wordIndex: 0,
                  },
                };
                const controller = createSpeechPlaybackController({
                  state,
                  refs: {},
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://localhost/" },
                  },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });

                const sought = controller.seekSpeechSourceAudioToWord(1);

                const trailingLine = {
                  id: 2,
                  german: "eins zwei",
                  audio_url: "/media/trailing.mp3",
                  audio_start: 0,
                  audio_end: 2,
                  audio_duration: 2,
                  word_timings: [
                    { word_index: 0, word: "eins", start: 0, end: 2 },
                  ],
                };
                const trailingAudio = {
                  currentTime: 0,
                  src: "/media/trailing.mp3",
                  currentSrc: "/media/trailing.mp3",
                  getAttribute(name) {
                    return name === "src" ? "/media/trailing.mp3" : "";
                  },
                };
                const trailingState = {
                  audio: trailingAudio,
                  speech: {
                    audioEnabled: true,
                    wordIndex: 0,
                  },
                };
                const trailingController = createSpeechPlaybackController({
                  state: trailingState,
                  refs: {},
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://localhost/" },
                  },
                  callbacks: {
                    currentLine: () => trailingLine,
                    currentSessionIsSpeech: () => true,
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });
                const trailingSought = trailingController.seekSpeechSourceAudioToWord(1);

                const intervals = [];
                const playbackAudio = {
                  currentTime: 0,
                  duration: 2,
                  src: "/media/trailing.mp3",
                  currentSrc: "/media/trailing.mp3",
                  defaultPlaybackRate: 1,
                  playbackRate: 1,
                  error: null,
                  addEventListener(_name, _callback, _options) {},
                  removeEventListener(_name, _callback) {},
                  getAttribute(name) {
                    return name === "src" ? "/media/trailing.mp3" : "";
                  },
                  load() {},
                  pause() {},
                  async play() {},
                };
                const playbackState = {
                  audio: playbackAudio,
                  speech: {
                    audioEnabled: true,
                    audioRequestId: 0,
                    wordIndex: -1,
                    playing: false,
                    speed: 1,
                  },
                  highlightTimer: null,
                };
                const playbackController = createSpeechPlaybackController({
                  state: playbackState,
                  refs: {},
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://localhost/" },
                    performance: { now: () => 0 },
                    setInterval(callback, _delay) {
                      intervals.push(callback);
                      return intervals.length;
                    },
                    clearInterval(_timerId) {},
                    clearTimeout(_timerId) {},
                  },
                  callbacks: {
                    currentLine: () => trailingLine,
                    currentSessionIsSpeech: () => true,
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });
                await playbackController.startSpeechWordPlayback({ restart: true });
                playbackAudio.currentTime = 1.6;
                intervals[0]();

                console.log(JSON.stringify({
                  sought,
                  currentTime: audio.currentTime,
                  wordIndex: state.speech.wordIndex,
                  trailingSought,
                  trailingCurrentTime: trailingAudio.currentTime,
                  trailingWordIndex: trailingState.speech.wordIndex,
                  playbackWordIndex: playbackState.speech.wordIndex,
                }));
            """
        )

        self.assertTrue(result["sought"])
        self.assertEqual(result["currentTime"], 1)
        self.assertEqual(result["wordIndex"], 1)
        self.assertTrue(result["trailingSought"])
        self.assertEqual(result["trailingCurrentTime"], 1)
        self.assertEqual(result["trailingWordIndex"], 1)
        self.assertEqual(result["playbackWordIndex"], 1)

    def test_source_audio_ranges_are_cached_for_unchanged_line(self):
        result = self.run_node_script(
            """
                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const line = {
                  id: 1,
                  german: "eins zwei drei vier",
                  audio_url: "/media/source.mp3",
                  audio_start: 0,
                  audio_end: 4,
                  audio_duration: 4,
                  word_timings: [
                    { word_index: 0, start: 0, end: 1 },
                    { word_index: 1, start: 1, end: 2 },
                    { word_index: 2, start: 2, end: 3 },
                    { word_index: 3, start: 3, end: 4 },
                  ],
                };
                let tokenizeCalls = 0;
                const controller = createSpeechPlaybackController({
                  state: { speech: {} },
                  refs: {},
                  windowRef: { HTMLElement, HTMLButtonElement },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    tokenizePracticeGerman(text) {
                      tokenizeCalls += 1;
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });

                const firstAvailable = controller.speechSourceAudioAvailable();
                const callsAfterFirst = tokenizeCalls;
                const secondAvailable = controller.speechSourceAudioAvailable();

                console.log(JSON.stringify({
                  firstAvailable,
                  secondAvailable,
                  callsAfterFirst,
                  callsAfterSecond: tokenizeCalls,
                }));
            """
        )

        self.assertTrue(result["firstAvailable"])
        self.assertTrue(result["secondAvailable"])
        self.assertEqual(result["callsAfterFirst"], 2)
        self.assertEqual(result["callsAfterSecond"], 2)

    def test_source_audio_playback_reloads_matching_source_after_media_error(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                  remove() {}
                }
                class HTMLElement {
                  constructor() {
                    this.classList = new ClassList();
                  }
                  querySelectorAll() {
                    return [];
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const listeners = new Map();
                let loadCalls = 0;
                let playCalls = 0;
                const state = {
                  audio: {
                    currentTime: 0,
                    currentSrc: "http://127.0.0.1/media/source.mp3",
                    src: "http://127.0.0.1/media/source.mp3",
                    error: { code: 4 },
                    addEventListener(name, handler) {
                      listeners.set(name, handler);
                    },
                    removeEventListener(name, handler) {
                      if (listeners.get(name) === handler) {
                        listeners.delete(name);
                      }
                    },
                    getAttribute(name) {
                      return name === "src" ? this.src : "";
                    },
                    load() {
                      loadCalls += 1;
                      this.error = null;
                    },
                    pause() {},
                    play() {
                      playCalls += 1;
                      return Promise.resolve();
                    },
                  },
                  speech: {
                    audioEnabled: true,
                    autoscrollEnabled: false,
                    pauseOnMeaningEnabled: false,
                    punctuationPausesEnabled: true,
                    speed: 1,
                    wordIndex: -1,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                    playing: false,
                  },
                };
                const line = {
                  id: 1,
                  german: "eins zwei",
                  audio_url: "/media/source.mp3",
                  audio_start: 0,
                  audio_end: 2,
                  audio_duration: 2,
                  word_timings: [
                    { word_index: 0, start: 0, end: 1 },
                    { word_index: 1, start: 1, end: 2 },
                  ],
                };
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { sentenceCard: new HTMLElement() },
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://127.0.0.1/" },
                    performance: { now: () => 1000 },
                    setInterval() { return 1; },
                    clearInterval() {},
                    setTimeout() { return 1; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    startSpeechStatsTimer() {},
                    startSpeechTurnRecording: async () => {},
                    setSessionStatus() {},
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });

                await controller.startSpeechWordPlayback();

                console.log(JSON.stringify({
                  loadCalls,
                  playCalls,
                  errorCleared: state.audio.error === null,
                }));
            """
        )

        self.assertEqual(result["loadCalls"], 1)
        self.assertEqual(result["playCalls"], 1)
        self.assertTrue(result["errorCleared"])

    def test_source_audio_restart_ignores_stale_pending_resume_word(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                  remove() {}
                }
                class HTMLElement {
                  constructor() {
                    this.classList = new ClassList();
                  }
                  querySelectorAll() {
                    return [];
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const state = {
                  audio: {
                    currentTime: 0,
                    currentSrc: "http://127.0.0.1/media/source.mp3",
                    src: "http://127.0.0.1/media/source.mp3",
                    addEventListener() {},
                    removeEventListener() {},
                    getAttribute(name) {
                      return name === "src" ? this.src : "";
                    },
                    load() {},
                    pause() {},
                    play() {
                      return Promise.resolve();
                    },
                  },
                  speech: {
                    audioEnabled: true,
                    autoscrollEnabled: false,
                    pauseOnMeaningEnabled: false,
                    punctuationPausesEnabled: true,
                    speed: 1,
                    wordIndex: 0,
                    pendingResumeWordIndex: 3,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                    playing: false,
                  },
                };
                const line = {
                  id: 1,
                  german: "eins zwei drei vier",
                  audio_url: "/media/source.mp3",
                  audio_start: 0,
                  audio_end: 4,
                  audio_duration: 4,
                  word_timings: [
                    { word_index: 0, start: 0, end: 1 },
                    { word_index: 1, start: 1, end: 2 },
                    { word_index: 2, start: 2, end: 3 },
                    { word_index: 3, start: 3, end: 4 },
                  ],
                };
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { sentenceCard: new HTMLElement() },
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://127.0.0.1/" },
                    performance: { now: () => 1000 },
                    setInterval() { return 1; },
                    clearInterval() {},
                    setTimeout() { return 1; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    startSpeechStatsTimer() {},
                    startSpeechTurnRecording: async () => {},
                    setSessionStatus() {},
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });

                await controller.startSpeechWordPlayback({ restart: true });

                console.log(JSON.stringify({
                  wordIndex: state.speech.wordIndex,
                  currentTime: state.audio.currentTime,
                  pendingResumeWordIndex: state.speech.pendingResumeWordIndex,
                }));
            """
        )

        self.assertEqual(result["wordIndex"], 0)
        self.assertEqual(result["currentTime"], 0)
        self.assertIsNone(result["pendingResumeWordIndex"])

    def test_source_audio_live_seek_preserves_latest_pending_resume_word(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                  remove() {}
                }
                class HTMLElement {
                  constructor() {
                    this.classList = new ClassList();
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const words = Array.from({ length: 4 }, () => new HTMLElement());
                const sentenceCard = new HTMLElement();
                sentenceCard.querySelectorAll = (selector) => (
                  selector === ".sentence-word" ? words : []
                );

                const state = {
                  audio: {
                    currentTime: 0,
                    currentSrc: "/media/source.mp3",
                    src: "/media/source.mp3",
                    getAttribute(name) {
                      return name === "src" ? this.src : "";
                    },
                  },
                  speech: {
                    audioEnabled: true,
                    autoscrollEnabled: false,
                    wordIndex: 0,
                    pendingResumeWordIndex: 1,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                    speed: 1,
                  },
                };
                const line = {
                  id: 1,
                  german: "eins zwei drei vier",
                  audio_url: "/media/source.mp3",
                  audio_start: 0,
                  audio_end: 4,
                  audio_duration: 4,
                  word_timings: [
                    { word_index: 0, start: 0, end: 1 },
                    { word_index: 1, start: 1, end: 2 },
                    { word_index: 2, start: 2, end: 3 },
                    { word_index: 3, start: 3, end: 4 },
                  ],
                };

                const controller = createSpeechPlaybackController({
                  state,
                  refs: { sentenceCard },
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://127.0.0.1/" },
                  },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });

                const applied = controller.seekSpeechSourceAudioToWord(2);
                const currentTimeAfterAppliedSeek = state.audio.currentTime;
                const wordIndexAfterAppliedSeek = state.speech.wordIndex;
                const pendingAfterAppliedSeek = state.speech.pendingResumeWordIndex;

                state.audio.src = "/media/other.mp3";
                state.audio.currentSrc = "/media/other.mp3";
                const mismatched = controller.seekSpeechSourceAudioToWord(3);

                console.log(JSON.stringify({
                  applied,
                  currentTimeAfterAppliedSeek,
                  wordIndexAfterAppliedSeek,
                  pendingAfterAppliedSeek,
                  mismatched,
                  pendingAfterMismatch: state.speech.pendingResumeWordIndex,
                }));
            """
        )

        self.assertTrue(result["applied"])
        self.assertEqual(result["currentTimeAfterAppliedSeek"], 2)
        self.assertEqual(result["wordIndexAfterAppliedSeek"], 2)
        self.assertEqual(result["pendingAfterAppliedSeek"], 2)
        self.assertFalse(result["mismatched"])
        self.assertEqual(result["pendingAfterMismatch"], 3)

    def test_timed_playback_clears_pending_resume_before_audio_switch(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                  remove() {}
                  add() {}
                }
                class HTMLElement {
                  constructor() {
                    this.classList = new ClassList();
                  }
                  querySelectorAll() {
                    return [];
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const audio = {
                  currentTime: 0,
                  currentSrc: "http://127.0.0.1/media/source.mp3",
                  src: "http://127.0.0.1/media/source.mp3",
                  duration: 4,
                  error: null,
                  addEventListener() {},
                  removeEventListener() {},
                  getAttribute(name) {
                    return name === "src" ? this.src : "";
                  },
                  load() {},
                  pause() {},
                  play() {
                    return Promise.resolve();
                  },
                };
                const state = {
                  audio,
                  speech: {
                    audioEnabled: false,
                    autoscrollEnabled: false,
                    pauseOnMeaningEnabled: false,
                    punctuationPausesEnabled: true,
                    speed: 1,
                    wordIndex: 1,
                    pendingResumeWordIndex: 1,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                    playing: false,
                  },
                  highlightTimer: null,
                };
                const line = {
                  id: 1,
                  german: "eins zwei drei vier",
                  audio_url: "/media/source.mp3",
                  audio_start: 0,
                  audio_end: 4,
                  audio_duration: 4,
                  word_timings: [
                    { word_index: 0, start: 0, end: 1 },
                    { word_index: 1, start: 1, end: 2 },
                    { word_index: 2, start: 2, end: 3 },
                    { word_index: 3, start: 3, end: 4 },
                  ],
                };
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { sentenceCard: new HTMLElement() },
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://127.0.0.1/" },
                    performance: { now: () => 1000 },
                    setInterval() { return 1; },
                    clearInterval() {},
                    setTimeout() { return 1; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    startSpeechStatsTimer() {},
                    startSpeechTurnRecording: async () => {},
                    setSessionStatus() {},
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });

                await controller.startSpeechWordPlayback();
                const pendingAfterTimedStart = state.speech.pendingResumeWordIndex;
                controller.advanceSpeechWordPlayback();
                const wordIndexBeforeAudioSwitch = state.speech.wordIndex;
                await controller.setSpeechAudioEnabled(true);

                console.log(JSON.stringify({
                  pendingAfterTimedStart,
                  wordIndexBeforeAudioSwitch,
                  wordIndexAfterAudioSwitch: state.speech.wordIndex,
                  audioTimeAfterSwitch: audio.currentTime,
                }));
            """
        )

        self.assertIsNone(result["pendingAfterTimedStart"])
        self.assertEqual(result["wordIndexBeforeAudioSwitch"], 2)
        self.assertEqual(result["wordIndexAfterAudioSwitch"], 2)
        self.assertEqual(result["audioTimeAfterSwitch"], 2)

    def test_source_audio_backward_resume_retries_until_browser_applies_seek(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                  remove() {}
                  add() {}
                }
                class HTMLElement {
                  constructor() {
                    this.classList = new ClassList();
                  }
                  querySelectorAll() {
                    return [];
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const intervalCallbacks = [];
                let storedCurrentTime = 80;
                let ignoredSeekWrites = 2;
                const audio = {
                  duration: 100,
                  currentSrc: "/media/source.mp3",
                  src: "/media/source.mp3",
                  defaultPlaybackRate: 1,
                  playbackRate: 1,
                  error: null,
                  get currentTime() {
                    return storedCurrentTime;
                  },
                  set currentTime(value) {
                    if (ignoredSeekWrites > 0) {
                      ignoredSeekWrites -= 1;
                      return;
                    }
                    storedCurrentTime = value;
                  },
                  addEventListener() {},
                  removeEventListener() {},
                  getAttribute(name) {
                    return name === "src" ? this.src : "";
                  },
                  load() {},
                  pause() {},
                  play() {
                    return Promise.resolve();
                  },
                };
                const state = {
                  audio,
                  speech: {
                    audioEnabled: true,
                    autoscrollEnabled: false,
                    pauseOnMeaningEnabled: false,
                    punctuationPausesEnabled: true,
                    speed: 1,
                    wordIndex: 8,
                    pendingResumeWordIndex: null,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                    playing: false,
                  },
                  highlightTimer: null,
                };
                const words = "null eins zwei drei vier fünf sechs sieben acht neun".split(" ");
                const line = {
                  id: 1,
                  german: words.join(" "),
                  audio_url: "/media/source.mp3",
                  audio_start: 0,
                  audio_end: 100,
                  audio_duration: 100,
                  word_timings: words.map((_word, index) => ({
                    word_index: index,
                    start: index * 10,
                    end: (index + 1) * 10,
                  })),
                };
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { sentenceCard: new HTMLElement() },
                  windowRef: {
                    HTMLElement,
                    HTMLButtonElement,
                    location: { href: "http://127.0.0.1/" },
                    performance: { now: () => 1000 },
                    setInterval(callback) {
                      intervalCallbacks.push(callback);
                      return intervalCallbacks.length;
                    },
                    clearInterval() {},
                    setTimeout() { return 1; },
                    clearTimeout() {},
                  },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    startSpeechStatsTimer() {},
                    startSpeechTurnRecording: async () => {},
                    setSessionStatus() {},
                    tokenizePracticeGerman(text) {
                      return {
                        segments: String(text || "").split(/\\s+/u)
                          .filter(Boolean)
                          .map((word, index) => ({
                            text: word,
                            kind: "word",
                            wordIndex: index,
                          })),
                      };
                    },
                  },
                });

                const sought = controller.seekSpeechSourceAudioToWord(1);
                const pendingBeforePlay = state.speech.pendingResumeWordIndex;
                await controller.startSpeechWordPlayback();
                const wordIndexBeforeGuard = state.speech.wordIndex;
                const currentTimeBeforeGuard = audio.currentTime;
                intervalCallbacks[0]();

                console.log(JSON.stringify({
                  sought,
                  pendingBeforePlay,
                  pendingAfterPlay: state.speech.pendingResumeWordIndex,
                  wordIndexBeforeGuard,
                  currentTimeBeforeGuard,
                  wordIndexAfterGuard: state.speech.wordIndex,
                  currentTimeAfterGuard: audio.currentTime,
                }));
            """
        )

        self.assertTrue(result["sought"])
        self.assertEqual(result["pendingBeforePlay"], 1)
        self.assertIsNone(result["pendingAfterPlay"])
        self.assertEqual(result["wordIndexBeforeGuard"], 1)
        self.assertEqual(result["currentTimeBeforeGuard"], 80)
        self.assertEqual(result["wordIndexAfterGuard"], 1)
        self.assertEqual(result["currentTimeAfterGuard"], 10)

    def test_untimed_audio_highlight_advances_after_sentence_change_and_resume(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() { this.classList = { toggle() {}, add() {}, remove() {} }; }
                  querySelectorAll() { return []; }
                }
                class HTMLButtonElement extends HTMLElement {}
                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const listeners = new Map();
                let tick;
                const audio = {
                  duration: 2, currentTime: 0, src: "", currentSrc: "",
                  addEventListener(name, callback) { listeners.set(name, callback); },
                  removeEventListener(name, callback) {
                    if (listeners.get(name) === callback) listeners.delete(name);
                  },
                  getAttribute() { return this.src; },
                  load() { this.currentTime = 0; this.currentSrc = this.src; },
                  pause() {}, play: async () => {},
                };
                const sourceLines = [
                  { german: "eins zwei drei vier", audio_url: "/first.wav" },
                  { german: "fünf sechs sieben acht", audio_url: "/second.wav" },
                ];
                const line = {
                  german: sourceLines.map((line) => line.german).join(" "),
                  speech_source_lines: sourceLines,
                };
                const state = { audio, speech: {
                  audioEnabled: true, autoscrollEnabled: false, pauseOnMeaningEnabled: false,
                  speed: 1, wordIndex: -1, audioSourceIndex: -1, audioRequestId: 0, playing: false,
                } };
                const controller = createSpeechPlaybackController({
                  state, refs: { sentenceCard: new HTMLElement() },
                  windowRef: {
                    HTMLElement, HTMLButtonElement,
                    performance: { now: () => 1000 },
                    location: { href: "http://localhost/" },
                    setInterval(callback) { tick = callback; return 1; },
                    clearInterval() {}, clearTimeout() {}, setTimeout() { return 1; },
                  },
                  callbacks: {
                    currentLine: () => line, currentSessionIsSpeech: () => true,
                    startSpeechStatsTimer() {}, startSpeechTurnRecording: async () => {},
                    setSessionStatus() {},
                    tokenizePracticeGerman(text) {
                      return { segments: text.split(" ").map((text, wordIndex) => ({
                        text, wordIndex, kind: "word",
                      })) };
                    },
                  },
                });
                await controller.startSpeechWordPlayback();
                audio.currentTime = 0.6;
                tick();
                const firstSentence = state.speech.wordIndex;
                listeners.get("ended")();
                await Promise.resolve();
                audio.currentTime = 0.6;
                tick();
                const secondSentence = state.speech.wordIndex;
                // Resume at the third word of the second sentence.
                state.speech.playing = false;
                state.speech.wordIndex = 6;
                state.speech.pendingResumeWordIndex = 6;
                await controller.startSpeechWordPlayback();
                const resumeTime = audio.currentTime;
                audio.currentTime = 1.6;
                tick();
                console.log(JSON.stringify({ firstSentence, secondSentence, resumeTime,
                  resumedWord: state.speech.wordIndex }));
            """
        )
        self.assertEqual(result["firstSentence"], 1)
        self.assertEqual(result["secondSentence"], 5)
        self.assertEqual(result["resumeTime"], 1)
        self.assertEqual(result["resumedWord"], 7)

    def test_source_audio_transcript_end_prefers_audio_end_then_last_timing(self):
        result = self.run_node_script(
            """
                const {
                  speechSourceAudioReachedTranscriptEnd,
                  speechSourceAudioTranscriptEndTime,
                } = await import("./static/js/speech/playback.js");

                const withAudioEnd = {
                  audioEnd: 12.5,
                  wordTimings: [
                    { wordIndex: 0, start: 4.0, end: 5.0 },
                    { wordIndex: 1, start: 5.0, end: 6.0 },
                  ],
                };
                const withTimingEnd = {
                  wordTimings: [
                    { wordIndex: 0, start: 2.0, end: 3.0 },
                    { wordIndex: 1, start: 3.0, end: 4.25 },
                  ],
                };

                console.log(JSON.stringify({
                  audioEnd: speechSourceAudioTranscriptEndTime(withAudioEnd),
                  timingEnd: speechSourceAudioTranscriptEndTime(withTimingEnd),
                  beforeEnd: speechSourceAudioReachedTranscriptEnd(withAudioEnd, 12.0),
                  atEnd: speechSourceAudioReachedTranscriptEnd(withAudioEnd, 12.5),
                  fallbackAtEnd: speechSourceAudioReachedTranscriptEnd(withTimingEnd, 4.25),
                }));
            """
        )

        self.assertEqual(result["audioEnd"], 12.5)
        self.assertEqual(result["timingEnd"], 4.25)
        self.assertFalse(result["beforeEnd"])
        self.assertTrue(result["atEnd"])
        self.assertTrue(result["fallbackAtEnd"])

    def test_resetting_create_composer_clears_stale_replace_slug(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                };
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.options = [];
                    this.selectedIndex = 0;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const sourceInput = new HTMLInputElement();
                const tagsInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement();
                promptInput.value = "Prompt";
                const conversationToggle = new HTMLInputElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                voiceSelect.options = [{ value: "alloy" }, { value: "ash" }];
                const secondaryVoiceSelect = new HTMLSelectElement("ash");
                secondaryVoiceSelect.options = [{ value: "alloy" }, { value: "ash" }];
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true, ai_ready: true },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    sourceInput,
                    tagsInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    secondaryVoiceSelect,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "neu", title: "Neu", lines: [] };
                    },
                  },
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.prefillCreateFromSavedSpeechItem({
                  slug: "alte-rede",
                  title: "Alte Rede",
                  content: "Alter Text.",
                });
                controller.resetCreateTextComposer();
                titleInput.value = "Neu";
                textInput.value = "Neuer Text.";

                await controller.createFromText();

                console.log(JSON.stringify({
                  replaceSlugBeforeSave: state.createReplaceSlug,
                  payload: payloads[0],
                }));
            """
        )

        self.assertEqual(result["replaceSlugBeforeSave"], "")
        self.assertNotIn("replace_slug", result["payload"])

    AUDIO_CONTROLLER_HARNESS = """
                class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.attributes = {};
                    this.style = {};
                    this.classList = {
                      toggles: {},
                      toggle: (name, value) => {
                        this.classList.toggles[name] = Boolean(value);
                      },
                    };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = value;
                  }
                  removeAttribute(name) {
                    delete this.attributes[name];
                  }
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.disabled = false;
                    this.textContent = "Generate";
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                }
                class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.options = [];
                  }
                }
                class HTMLTextAreaElement extends HTMLInputElement {}
                class HTMLOListElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;
                globalThis.HTMLInputElement = HTMLInputElement;
                globalThis.HTMLSelectElement = HTMLSelectElement;
                globalThis.HTMLTextAreaElement = HTMLTextAreaElement;
                globalThis.HTMLOListElement = HTMLOListElement;

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                titleInput.value = "Demo";
                const textInput = new HTMLTextAreaElement();
                textInput.value = "Satz 1. Satz 2.";
                const promptInput = new HTMLTextAreaElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                const saveTextButton = new HTMLButtonElement();
                const createAudioProgress = new HTMLElement();
                const createAudioProgressFill = new HTMLElement();
                const createAudioProgressLabel = new HTMLElement();
                const scheduled = [];
                const viewport = {
                  setTimeout(callback) {
                    scheduled.push(callback);
                    return scheduled.length;
                  },
                  clearTimeout() {},
                  crypto: {
                    randomUUID() {
                      return "create-progress-test";
                    },
                  },
                };
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true, ai_ready: true },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: Array.from({ length: 21 }, (_value, index) => ({
                      text: `Satz ${index + 1}.`,
                      speakerSlot: null,
                      speakerName: "",
                    })),
                    lineCount: 21,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                let resolveCreate;
                const createPromise = new Promise((resolve) => {
                  resolveCreate = resolve;
                });
                let create = () => createPromise;
                let progress;
                let refresh = async () => {};
                const editor = new HTMLElement();
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                    saveTextButton,
                    createAudioProgress,
                    createAudioProgressFill,
                    createAudioProgressLabel,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return create();
                    },
                    async getLibraryTextCreateProgress(operationId) {
                      if (progress) return progress(operationId);
                      return {
                        operation_id: operationId,
                        active: true,
                        phase: "generating_audio",
                        current: 6,
                        total: 21,
                      };
                    },
                  },
                  root: { getElementById: id => id === "savedCreateLayout" ? editor : null },
                  viewport,
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: () => refresh(),
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

    """

    def test_audio_creation_clears_a_saved_draft_if_refresh_fails(self):
        result = self.run_node_script(self.AUDIO_CONTROLLER_HARNESS + """
            refresh = async () => { throw new Error("Refresh failed"); };
            const first = controller.createFromText();
            const second = controller.createFromText();
            const locked = editor.inert;
            resolveCreate({ slug: "demo", title: "Demo" });
            await Promise.all([first, second]);
            console.log(JSON.stringify({
              locked, unlocked: editor.inert === false,
              count: payloads.length, text: textInput.value, disabled: saveTextButton.disabled,
              status: state.sourceStatus, busy: state.creatingText,
            }));
        """)
        self.assertTrue(result["locked"])
        self.assertTrue(result["unlocked"])
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["text"], "")
        self.assertTrue(result["disabled"])
        self.assertFalse(result["busy"])
        self.assertIn("saved", result["status"].lower())
        self.assertIn("Refresh failed", result["status"])

    def test_audio_creation_checks_the_same_job_after_losing_the_reply(self):
        result = self.run_node_script(self.AUDIO_CONTROLLER_HARNESS + """
            viewport.setTimeout = (fn, delay) => delay === 1000 ? setTimeout(fn, 0) : 1;
            create = async () => { throw new TypeError("Failed to fetch"); };
            const checks = [];
            progress = (id) => {
              checks.push(id);
              return checks.length === 1 ? { active: true, phase: "saving" } : { phase: "complete" };
            };
            refresh = async () => { throw new Error("Offline"); };
            await controller.createFromText();
            console.log(JSON.stringify({
              checks, count: payloads.length, text: textInput.value, disabled: saveTextButton.disabled,
              status: state.sourceStatus, busy: state.creatingText,
            }));
        """)
        self.assertEqual(result["checks"], ["create-progress-test"] * 2)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["text"], "")
        self.assertTrue(result["disabled"])
        self.assertFalse(result["busy"])
        self.assertIn("saved to the library", result["status"])

    def test_audio_creation_keeps_draft_on_unverified_save_and_server_error(self):
        result = self.run_node_script(self.AUDIO_CONTROLLER_HARNESS + """
            viewport.setTimeout = (fn, delay) => delay === 1000 ? setTimeout(fn, 0) : 1;
            create = async () => ({});
            let checks = 0;
            progress = () => { checks++; return {}; };
            await controller.createFromText();
            const warning = state.sourceStatus;
            create = async () => { throw Object.assign(new Error("Speech failed"), { status: 502 }); };
            await controller.createFromText();
            console.log(JSON.stringify({ warning, checks, text: textInput.value, status: state.sourceStatus }));
        """)
        self.assertIn("Check the Library before trying again", result["warning"])
        self.assertEqual(result["checks"], 1)
        self.assertEqual(result["text"], "Satz 1. Satz 2.")
        self.assertEqual(result["status"], "Speech failed")

    def test_audio_creation_progress_polling_updates_line_count(self):
        result = self.run_node_script(
            self.AUDIO_CONTROLLER_HARNESS + """
                const task = controller.createFromText();
                await Promise.resolve();
                const beforePoll = {
                  hidden: createAudioProgress.hidden,
                  label: createAudioProgressLabel.textContent,
                  width: createAudioProgressFill.style.width,
                  progressId: payloads[0]?.progress_id || "",
                  lineTexts: payloads[0]?.line_texts?.length || 0,
                };

                await scheduled.shift()();
                const afterPoll = {
                  hidden: createAudioProgress.hidden,
                  label: createAudioProgressLabel.textContent,
                  width: createAudioProgressFill.style.width,
                  status: state.sourceStatus,
                };

                resolveCreate({ slug: "demo", title: "Demo", lines: [] });
                await task;

                console.log(JSON.stringify({
                  beforePoll,
                  afterPoll,
                  afterSaveHidden: createAudioProgress.hidden,
                }));
            """
        )

        self.assertEqual(
            result["beforePoll"],
            {
                "hidden": False,
                "label": "0/21",
                "width": "0%",
                "progressId": "create-progress-test",
                "lineTexts": 21,
            },
        )
        self.assertEqual(result["afterPoll"]["hidden"], False)
        self.assertEqual(result["afterPoll"]["label"], "6/21")
        self.assertEqual(result["afterPoll"]["width"], "28.57142857142857%")
        self.assertEqual(result["afterPoll"]["status"], "Generating audio… 6/21")
        self.assertTrue(result["afterSaveHidden"])


if __name__ == "__main__":
    unittest.main()
