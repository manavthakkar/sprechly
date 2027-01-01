import { AI_SETUP } from "../chatgpt.js";
import { uiIsGerman, uiLocale } from "../i18n/language.js";
import { isSupertonicVoice, voiceLabel } from "./audio-provider.js";
import { createTextCreateProgressPoller, textCreateOperationId } from "./text-create-progress.js";

const EMPTY_CREATE_PREVIEW_SUMMARY = "Paste German text to preview the line breaks before generating audio and translations.";
const EMPTY_CREATE_PREVIEW_CONVERSATION_SUMMARY = "Paste dialogue with speaker-prefixed turns, speaker headers, or narration lines to preview speaker voices.";
const CREATE_PREVIEW_QUEUED_MESSAGE = "Updating preview…";
const CREATE_PREVIEW_DEBOUNCE_MS = 280;
const LOCAL_PROVIDER_STATUS_POLL_MS = 1000;
const CREATE_PROVIDER_OPENAI = "openai";
const CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE = "thorsten_libretranslate";
const FALLBACK_THORSTEN_VOICE_OPTIONS = ["thorsten-low", "thorsten-medium", "thorsten-high"];
const MIN_CONVERSATION_SPEAKER_ROWS = 2;
const CONVERSATION_SPEAKER_ROW_SELECTOR = ".saved-create-speaker-row";
const CONVERSATION_SPEAKER_NAME_SELECTOR = ".conversation-speaker-name-input";
const CONVERSATION_SPEAKER_VOICE_SELECTOR = ".conversation-speaker-voice-select";
const CONVERSATION_SPEAKER_NAME_PLACEHOLDERS = [
  "Anna",
  "Ben",
  "Clara",
  "David",
  "Emma",
  "Felix",
  "Greta",
  "Hanna",
];

function normalizeCreateComposerText(value) {
  return String(value || "").replace(/\r\n?/gu, "\n");
}

export function normalizeCreatePreviewLines(lines) {
  if (!Array.isArray(lines)) {
    return [];
  }

  return lines
    .map((line) => {
      if (line && typeof line === "object" && !Array.isArray(line)) {
        const text = String(line.text ?? line.german ?? "").trim();
        if (!text) {
          return null;
        }
        const rawSpeakerSlot = line.speaker_slot;
        const speakerSlot = Number(rawSpeakerSlot);
        return {
          text,
          speakerSlot: rawSpeakerSlot !== null
            && rawSpeakerSlot !== undefined
            && rawSpeakerSlot !== ""
            && Number.isInteger(speakerSlot)
            && speakerSlot >= 0
            ? speakerSlot
            : null,
          speakerName: String(line.speaker_name || "").trim(),
        };
      }

      const text = String(line || "").trim();
      if (!text) {
        return null;
      }
      return { text, speakerSlot: null, speakerName: "" };
    })
    .filter(Boolean);
}

export function availableVoiceOptions(source) {
  if (Array.isArray(source)) {
    return source
      .map((option) => String(option || "").trim())
      .filter(Boolean);
  }
  if (!(source instanceof HTMLSelectElement)) {
    return [];
  }
  return Array.from(source.options)
    .map((option) => String(option.value || "").trim())
    .filter(Boolean);
}

export function firstAlternativeVoice(primaryVoice, preferredVoice = "", optionsSource = []) {
  const options = availableVoiceOptions(optionsSource);
  if (!options.length) {
    return "";
  }
  if (preferredVoice && preferredVoice !== primaryVoice && options.includes(preferredVoice)) {
    return preferredVoice;
  }
  return options.find((voice) => voice !== primaryVoice) || options[0];
}

function noop() { }

function defaultNormalizeSourceText(source) {
  return String(source || "").trim();
}

// Removes "Name:" from the start of lines, for the given names only: other
// text before a colon ("Um 10:30 Uhr", "Fazit: ...") belongs to the sentence.
export function withoutSpeakerNames(text, names) {
  const known = new Set((Array.isArray(names) ? names : []).map((name) => String(name || "").trim().toLowerCase()));
  return String(text || "")
    .split("\n")
    .map((line) => {
      const match = line.match(/^\s*([^:：]+?)\s*[:：]\s*(.*)$/u);
      return match && known.has(match[1].replace(/\s+/gu, " ").toLowerCase()) ? match[2] : line;
    })
    .join("\n")
    .replace(/\n{3,}/gu, "\n\n")
    .trim();
}

export function createLibraryCreateController({
  state,
  refs = {},
  api,
  callbacks = {},
  root = document,
  viewport = window,
} = {}) {
  const {
    savedLibraryCreateView,
    titleInput,
    createProviderLabel,
    createVoiceField,
    voiceSelect,
    localProviderSetupPanel,
    localProviderSetupTitle,
    localProviderSetupStatus,
    downloadThorstenVoiceButton,
    localProviderSetupProgress,
    localProviderSetupProgressFill,
    localProviderSetupProgressLabel,
    createConversationPanel,
    conversationToggle,
    conversationDetails,
    secondaryVoiceField,
    secondaryVoiceSelect,
    conversationSpeakerList,
    addConversationSpeakerButton,
    conversationHelpText,
    tagsList,
    tagsInput,
    addTagButton,
    sourceInput,
    createPromptField,
    promptInput,
    textInput,
    createTextCharCount,
    createPreviewPanel,
    createPreviewSummary,
    createPreviewUndoButton,
    createPreviewStatus,
    createPreviewList,
    previewLinesButton,
    saveTextButton,
    createAudioProgress,
    createAudioProgressFill,
    createAudioProgressLabel,
  } = refs;

  const {
    addTagToEditor = noop,
    enhanceVoiceSelect = noop,
    loadItemIntoPractice = noop,
    normalizeSavedPreviewItem = (item) => item,
    normalizeSourceText = defaultNormalizeSourceText,
    onLocalProviderStatus = noop,
    refreshLibrary = async () => { },
    removeTagFromEditor = noop,
    renderSavedLibraryList = noop,
    renderTagSuggestions = noop,
    scheduleSavedLibraryLayoutUpdate = noop,
    setActiveTab = noop,
    setCreateTags = noop,
    setSavedPreviewItem = noop,
    setSetupView = noop,
    setSourceStatus = noop,
    syncSetupViewButtons = noop,
    syncTagAddButtonState = noop,
    tagEditorValues = (tags) => tags,
  } = callbacks;

  let eventsBound = false;
  let createPreviewDebounceTimer = null;
  // The text the line preview was last rebuilt for, so text the browser
  // restored into the field without an input event can be spotted.
  let createPreviewSourceText = "";
  let localProviderStatusTimer = 0;
  let chosenLocalVoice = "";
  let openAiVoiceOptionsSnapshot = null;

  const previewLinesButtonLabel = previewLinesButton?.textContent.trim() || "Preview lines";
  const generateButtonLabel = saveTextButton?.textContent.trim() || "Generate";

  function normalizeCreateProvider(provider) {
    return String(provider || "").trim() === CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE
      ? CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE
      : CREATE_PROVIDER_OPENAI;
  }

  function createUsesLocalProvider() {
    return normalizeCreateProvider(state.createProvider) === CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE;
  }

  function voiceOptionsFromSelect(select) {
    if (!(select instanceof HTMLSelectElement)) {
      return [];
    }
    return Array.from(select.options)
      .map((option) => String(option.value || "").trim())
      .filter(Boolean);
  }

  function openAiVoiceOptions() {
    if (Array.isArray(openAiVoiceOptionsSnapshot) && openAiVoiceOptionsSnapshot.length) {
      return openAiVoiceOptionsSnapshot;
    }
    const serverOptions = Array.isArray(state.serverStatus?.voice_options)
      ? state.serverStatus.voice_options.map((voice) => String(voice || "").trim()).filter(Boolean)
      : [];
    const selectOptions = voiceOptionsFromSelect(voiceSelect)
      .filter((voice) => !voice.startsWith("thorsten-") && voice !== "thorsten" && !isSupertonicVoice(voice));
    openAiVoiceOptionsSnapshot = serverOptions.length ? serverOptions : selectOptions;
    return openAiVoiceOptionsSnapshot;
  }

  function thorstenVoiceOptions() {
    const localStatusOptions = Array.isArray(state.localProvider?.status?.voice_options)
      ? state.localProvider.status.voice_options.map((voice) => String(voice || "").trim()).filter(Boolean)
      : [];
    if (localStatusOptions.length) {
      return localStatusOptions;
    }
    const serverOptions = Array.isArray(state.serverStatus?.thorsten_voice_options)
      ? state.serverStatus.thorsten_voice_options.map((voice) => String(voice || "").trim()).filter(Boolean)
      : [];
    return serverOptions.length ? serverOptions : FALLBACK_THORSTEN_VOICE_OPTIONS;
  }

  // Supertonic has a voice for every speaker, Thorsten alone reads all roles.
  function localSpeakerVoicesAvailable() {
    return createUsesLocalProvider()
      && (state.localProvider?.status?.voices || []).some(({ voice, ready }) => ready && isSupertonicVoice(voice));
  }

  function localProviderState() {
    if (!state.localProvider || typeof state.localProvider !== "object") {
      state.localProvider = {
        status: null,
        loading: false,
        installing: false,
        installVoice: "",
        requestId: 0,
        statusRequestId: 0,
        error: false,
      };
    }
    return state.localProvider;
  }

  function thorstenVoiceStatus(voice = voiceSelect?.value) {
    const selectedVoice = String(voice || "").trim();
    const voices = Array.isArray(state.localProvider?.status?.voices)
      ? state.localProvider.status.voices
      : [];
    return voices.find((entry) => String(entry?.voice || "").trim() === selectedVoice) || null;
  }

  function selectedThorstenVoiceReady() {
    if (!createUsesLocalProvider()) {
      return true;
    }
    return Boolean(thorstenVoiceStatus()?.ready);
  }

  function selectedThorstenVoiceInstalled() {
    if (!createUsesLocalProvider()) {
      return true;
    }
    return Boolean(thorstenVoiceStatus()?.installed);
  }

  function localProviderTranslationStatus() {
    return state.localProvider?.status?.translation || null;
  }

  function localProviderTranslationLabel() {
    return localProviderTranslationStatus()?.label || "German to English translation";
  }

  function selectedTranslationReady() {
    if (!createUsesLocalProvider()) {
      return true;
    }
    const translation = localProviderTranslationStatus();
    if (!translation) {
      return Boolean(state.localProvider?.status?.libretranslate_ready);
    }
    return Boolean(translation.ready);
  }

  function selectedTranslationInstalled() {
    if (!createUsesLocalProvider()) {
      return true;
    }
    const translation = localProviderTranslationStatus();
    if (!translation) {
      return Boolean(state.localProvider?.status?.libretranslate_ready);
    }
    return Boolean(translation.installed);
  }

  function selectedLocalProviderReady() {
    if (!createUsesLocalProvider()) {
      return true;
    }
    return selectedThorstenVoiceReady() && selectedTranslationReady();
  }

  function selectedLocalProviderInstalled() {
    if (!createUsesLocalProvider()) {
      return true;
    }
    return selectedThorstenVoiceInstalled() && selectedTranslationInstalled();
  }

  function localVoicePart(voice = voiceSelect?.value) {
    return isSupertonicVoice(voice) ? "supertonic-3" : "voice";
  }

  function localProviderVoiceLabel(voice = voiceSelect?.value) {
    return isSupertonicVoice(voice) ? "Supertonic" : voiceLabel(voice) || "Thorsten";
  }

  function stopLocalProviderStatusPolling() {
    if (!localProviderStatusTimer) {
      return;
    }
    viewport.clearTimeout?.(localProviderStatusTimer);
    localProviderStatusTimer = 0;
  }

  function scheduleLocalProviderStatusPolling(requestId) {
    stopLocalProviderStatusPolling();
    if (!api?.getLocalProviderStatus) {
      return;
    }
    localProviderStatusTimer = viewport.setTimeout(async () => {
      localProviderStatusTimer = 0;
      const providerState = localProviderState();
      if (requestId !== providerState.requestId || !providerState.installing) {
        return;
      }
      try {
        const status = await api.getLocalProviderStatus();
        // A late answer must not replace the error of a failed setup.
        if (requestId === providerState.requestId && providerState.installing) {
          applyLocalProviderStatus(status);
        }
      } catch (_error) {
        // Keep the install request in charge of surfacing the final error.
      } finally {
        const latestState = localProviderState();
        if (requestId === latestState.requestId && latestState.installing) {
          scheduleLocalProviderStatusPolling(requestId);
        }
      }
    }, LOCAL_PROVIDER_STATUS_POLL_MS);
  }

  function replaceVoiceOptions(voices, selectedVoice = "") {
    if (!(voiceSelect instanceof HTMLSelectElement)) {
      return;
    }
    const voiceOptions = Array.isArray(voices)
      ? voices.map((voice) => String(voice || "").trim()).filter(Boolean)
      : [];
    const currentSelection = String(voiceSelect.value || "").trim();
    const preferredSelection = String(selectedVoice || "").trim();
    const resolvedSelection = voiceOptions.includes(currentSelection)
      ? currentSelection
      : (voiceOptions.includes(preferredSelection) ? preferredSelection : (voiceOptions[0] || ""));
    if (typeof voiceSelect.replaceChildren === "function" && root?.createElement) {
      const optionNodes = voiceOptions.map((voice) => {
        const option = root.createElement("option");
        option.value = voice;
        option.textContent = voiceLabel(voice);
        option.selected = voice === resolvedSelection;
        return option;
      });
      voiceSelect.replaceChildren(...optionNodes);
    } else if ("innerHTML" in voiceSelect && root?.createElement) {
      voiceSelect.innerHTML = "";
      for (const voice of voiceOptions) {
        const option = root.createElement("option");
        option.value = voice;
        option.textContent = voiceLabel(voice);
        option.selected = voice === resolvedSelection;
        voiceSelect.append?.(option);
      }
    }
    if (resolvedSelection) {
      voiceSelect.value = resolvedSelection;
    }
  }

  function syncCreateProviderVoiceOptions({ resetLocalVoice = false } = {}) {
    if (!(voiceSelect instanceof HTMLSelectElement)) {
      return;
    }
    if (!openAiVoiceOptionsSnapshot && !createUsesLocalProvider()) {
      openAiVoiceOptionsSnapshot = openAiVoiceOptions();
    }
    if (createUsesLocalProvider()) {
      const preferred = state.defaultThorstenVoice || state.serverStatus?.default_thorsten_voice || "thorsten-high";
      const ready = state.localProvider?.status?.voices?.find(voice => voice.ready);
      const initial = thorstenVoiceStatus(preferred)?.ready ? preferred : ready?.voice || preferred;
      if (resetLocalVoice) voiceSelect.value = "";
      replaceVoiceOptions(thorstenVoiceOptions(), chosenLocalVoice || initial);
      return;
    }
    replaceVoiceOptions(openAiVoiceOptions(), state.defaultVoice || state.serverStatus?.default_voice || "");
  }

  function createPreviewHasLines() {
    return Array.isArray(state.createPreview.lines) && state.createPreview.lines.length > 0;
  }

  // Thorsten alone has one voice, so a new local text then has no conversation
  // option. Audio for a saved conversation keeps its turns in that voice, unless
  // the learner turns them off.
  function conversationModeAvailable() {
    return !createUsesLocalProvider() || localSpeakerVoicesAvailable() || Boolean(state.createReplaceConversation);
  }

  function conversationModeEnabled() {
    return conversationModeAvailable()
      && conversationToggle instanceof HTMLInputElement && conversationToggle.checked;
  }

  // The text to read. With a saved conversation's turns turned off, the one
  // local voice reads it as plain text, so its speakers' names are left out.
  function createSourceText() {
    const text = String(textInput?.value || "").trim();
    if (!createUsesLocalProvider() || !state.createReplaceConversation || conversationModeEnabled()) {
      return text;
    }
    return withoutSpeakerNames(text, state.createReplaceSpeakers);
  }

  function createPreviewEmptySummaryText() {
    return conversationModeEnabled()
      ? EMPTY_CREATE_PREVIEW_CONVERSATION_SUMMARY
      : EMPTY_CREATE_PREVIEW_SUMMARY;
  }

  function setGenerateButtonLoading(loading) {
    if (!(saveTextButton instanceof HTMLButtonElement)) {
      return;
    }

    saveTextButton.classList.toggle("button-loading", loading);
    saveTextButton.setAttribute("aria-busy", loading ? "true" : "false");
    saveTextButton.textContent = loading ? "Generating" : generateButtonLabel;
  }

  function setPreviewLinesButtonLoading(loading) {
    if (!(previewLinesButton instanceof HTMLButtonElement)) {
      return;
    }

    previewLinesButton.classList.toggle("button-loading", loading);
    previewLinesButton.setAttribute("aria-busy", loading ? "true" : "false");
    previewLinesButton.textContent = loading ? "Previewing" : previewLinesButtonLabel;
  }

  function createAudioProgressState() {
    if (!state.createAudioProgress || typeof state.createAudioProgress !== "object") {
      state.createAudioProgress = {
        operationId: "",
        active: false,
        phase: "",
        current: 0,
        total: 0,
        requestId: 0,
      };
    }
    return state.createAudioProgress;
  }

  function boundedCreateAudioProgressValue(value, fallback = 0) {
    const number = Number(value);
    if (!Number.isFinite(number)) {
      return fallback;
    }
    return Math.max(0, Math.floor(number));
  }

  function createAudioProgressCountLabel(progress = createAudioProgressState()) {
    const total = boundedCreateAudioProgressValue(progress.total);
    const current = Math.min(boundedCreateAudioProgressValue(progress.current), total || Infinity);
    return total > 0 ? `${current}/${total}` : "Preparing";
  }

  function createAudioProgressStatusText(progress = createAudioProgressState()) {
    const label = createAudioProgressCountLabel(progress);
    const phase = String(progress.phase || "");
    if (phase === "translating") {
      return label === "Preparing"
        ? "Translating text before audio…"
        : `Translating text before audio… ${label}`;
    }
    if (phase === "generating_audio") {
      return label === "Preparing" ? "Generating audio…" : `Generating audio… ${label}`;
    }
    if (phase === "saving") {
      return label === "Preparing" ? "Saving generated audio…" : `Saving generated audio… ${label}`;
    }
    return createUsesLocalProvider()
      ? "Saving text, translating with LibreTranslate, and generating local audio…"
      : "Saving text, translating it, and generating audio…";
  }

  function renderCreateAudioProgress() {
    const progress = createAudioProgressState();
    const visible = Boolean(progress.active) || Boolean(state.creatingText);
    const total = boundedCreateAudioProgressValue(progress.total);
    const current = Math.min(boundedCreateAudioProgressValue(progress.current), total || Infinity);
    const percent = total > 0 ? Math.max(0, Math.min(100, (current / total) * 100)) : null;

    if (createAudioProgress instanceof HTMLElement) {
      createAudioProgress.hidden = !visible;
      createAudioProgress.setAttribute("aria-hidden", visible ? "false" : "true");
      createAudioProgress.classList?.toggle("is-indeterminate", visible && percent === null);
      if (visible) {
        createAudioProgress.setAttribute("role", "progressbar");
        if (total > 0) {
          createAudioProgress.setAttribute("aria-valuemin", "0");
          createAudioProgress.setAttribute("aria-valuemax", String(total));
          createAudioProgress.setAttribute("aria-valuenow", String(current));
          createAudioProgress.setAttribute("aria-valuetext", createAudioProgressCountLabel(progress));
        } else {
          createAudioProgress.removeAttribute?.("aria-valuenow");
          createAudioProgress.removeAttribute?.("aria-valuetext");
        }
      } else {
        createAudioProgress.removeAttribute?.("role");
        createAudioProgress.removeAttribute?.("aria-valuenow");
        createAudioProgress.removeAttribute?.("aria-valuetext");
      }
    }

    if (createAudioProgressLabel instanceof HTMLElement) {
      createAudioProgressLabel.textContent = visible ? createAudioProgressCountLabel(progress) : "0/0";
    }

    if (createAudioProgressFill instanceof HTMLElement) {
      createAudioProgressFill.style.width = visible && percent !== null ? `${percent}%` : "";
    }
  }

  function localProviderOperation() {
    return state.localProvider?.status?.operation || {};
  }

  function localProviderSetupStatusText() {
    const providerState = localProviderState();
    const voiceLabel = localProviderVoiceLabel();
    const voiceStatus = thorstenVoiceStatus();
    const operation = localProviderOperation();
    const phase = String(operation.phase || "");

    if (providerState.installing || operation.active) {
      // Settings can be downloading something else.
      if (phase === "downloading_model" && (operation.part || localVoicePart()) === localVoicePart()) {
        return `Downloading ${voiceLabel} model…`;
      }
      if (phase === "downloading_config") {
        return `Downloading ${voiceLabel} config…`;
      }
      if (phase === "downloading_translation_model") {
        return `Downloading ${localProviderTranslationLabel()} model…`;
      }
      if (phase === "starting_libretranslate") {
        return "Starting LibreTranslate…";
      }
      return "Setting up local models…";
    }
    if (providerState.error && operation.error) {
      return operation.error;
    }
    if (!voiceStatus) {
      return "Checking local provider setup…";
    }
    if (!voiceStatus.installed) {
      return `${voiceLabel} model is not downloaded`;
    }
    if (!voiceStatus.piper_available) {
      return "Piper is not installed yet.";
    }
    const translation = localProviderTranslationStatus();
    if (translation && !translation.ready) {
      if (translation.managed === false) {
        return "LibreTranslate is not reachable.";
      }
      if (translation.installed) return "The translation program needs to be installed.";
      return `${localProviderTranslationLabel()} model is not downloaded`;
    }
    if (!translation && !state.localProvider?.status?.libretranslate_ready) {
      return "LibreTranslate is not reachable.";
    }
    return `${voiceLabel} and ${localProviderTranslationLabel()} are ready.`;
  }

  function localProviderSetupIsWarning() {
    const providerState = localProviderState();
    const operation = localProviderOperation();
    if (providerState.installing || operation.active) {
      return false;
    }
    if (providerState.error) {
      return true;
    }
    const voiceStatus = thorstenVoiceStatus();
    const translation = localProviderTranslationStatus();
    return Boolean(
      voiceStatus && !voiceStatus.installed
      || translation && translation.managed !== false && !translation.ready,
    );
  }

  function localProviderSetupCopy() {
    return !selectedThorstenVoiceInstalled() && !selectedTranslationInstalled()
      ? "First time download and setup can take a few minutes"
      : "";
  }

  function localProviderSetupButtonLabel() {
    const providerState = localProviderState();
    const voiceLabel = localProviderVoiceLabel();
    const translation = localProviderTranslationStatus();
    const translationLabel = localProviderTranslationLabel();
    const voiceInstalled = selectedThorstenVoiceInstalled();
    const translationInstalled = selectedTranslationInstalled();
    if (providerState.error || localProviderOperation().phase === "error") {
      return "Retry local setup";
    }
    if (voiceInstalled && translation?.managed === false && !selectedTranslationReady()) {
      return "Check LibreTranslate";
    }
    if (!voiceInstalled) {
      return `Download ${voiceLabel}`;
    }
    if (!translationInstalled) {
      return `Download ${translationLabel}`;
    }
    return "Start local provider";
  }

  function renderLocalProviderProgress() {
    const providerState = localProviderState();
    const operation = localProviderOperation();
    const visible = createUsesLocalProvider() && (providerState.installing || Boolean(operation.active));
    const rawPercent = operation.percent;
    const percent = rawPercent !== null && rawPercent !== undefined && Number.isFinite(Number(rawPercent))
      ? Math.max(0, Math.min(100, Number(rawPercent)))
      : null;

    if (localProviderSetupProgress instanceof HTMLElement) {
      localProviderSetupProgress.hidden = !visible;
      localProviderSetupProgress.setAttribute("aria-hidden", visible ? "false" : "true");
      localProviderSetupProgress.classList?.toggle("is-indeterminate", visible && percent === null);
      if (visible) {
        localProviderSetupProgress.setAttribute("role", "progressbar");
        if (percent !== null) {
          localProviderSetupProgress.setAttribute("aria-valuemin", "0");
          localProviderSetupProgress.setAttribute("aria-valuemax", "100");
          localProviderSetupProgress.setAttribute("aria-valuenow", String(Math.round(percent)));
        } else {
          localProviderSetupProgress.removeAttribute?.("aria-valuenow");
        }
      } else {
        localProviderSetupProgress.removeAttribute?.("role");
        localProviderSetupProgress.removeAttribute?.("aria-valuenow");
      }
    }
    if (localProviderSetupProgressFill instanceof HTMLElement) {
      localProviderSetupProgressFill.style.width = visible && percent !== null ? `${percent}%` : "";
    }
    if (localProviderSetupProgressLabel instanceof HTMLElement) {
      localProviderSetupProgressLabel.textContent = visible
        ? (percent !== null ? `${Math.round(percent)}%` : "Working")
        : "";
    }
  }

  function renderLocalProviderSetup() {
    const localProvider = createUsesLocalProvider();
    const providerState = localProviderState();
    const busy = providerState.loading || providerState.installing || Boolean(localProviderOperation().active);
    const installed = selectedLocalProviderInstalled();
    const ready = selectedLocalProviderReady();
    const visible = localProvider && (!ready || busy || providerState.error);

    if (localProviderSetupPanel instanceof HTMLElement) {
      localProviderSetupPanel.hidden = !visible;
    }
    const setupIsWarning = localProvider && localProviderSetupIsWarning();
    const setupText = localProvider ? localProviderSetupStatusText() : "";
    if (localProviderSetupTitle instanceof HTMLElement) {
      localProviderSetupTitle.textContent = setupText;
      localProviderSetupTitle.classList?.toggle("is-warning", setupIsWarning);
    }
    if (localProviderSetupStatus instanceof HTMLElement) {
      localProviderSetupStatus.textContent = localProvider ? localProviderSetupCopy() : "";
    }
    if (downloadThorstenVoiceButton instanceof HTMLButtonElement) {
      downloadThorstenVoiceButton.hidden = !visible || (ready && !providerState.error);
      downloadThorstenVoiceButton.disabled = busy;
      downloadThorstenVoiceButton.classList?.toggle("button-loading", busy);
      downloadThorstenVoiceButton.setAttribute("aria-busy", busy ? "true" : "false");
      downloadThorstenVoiceButton.textContent = busy
        ? "Setting up…"
        : (installed && !providerState.error ? "Set up local provider" : localProviderSetupButtonLabel());
    }
    renderLocalProviderProgress();
  }

  // The empty Library suggests the downloads until they are installed.
  function renderEmptyLibrary() {
    if (!state.savedLibrary?.items?.length) renderSavedLibraryList();
  }

  function applyLocalProviderStatus(status) {
    const providerState = localProviderState();
    const hadSpeakerVoices = localSpeakerVoicesAvailable();
    providerState.status = status && typeof status === "object" ? status : null;
    providerState.error = false;
    if (Array.isArray(status?.voice_options) && status.voice_options.length) {
      state.defaultThorstenVoice = status.voice_options.includes(status.default_voice)
        ? status.default_voice
        : status.voice_options[0];
      if (createUsesLocalProvider()) {
        syncCreateProviderVoiceOptions({ resetLocalVoice: true });
      }
    }
    if (!hadSpeakerVoices && localSpeakerVoicesAvailable()) clearConversationSpeakerVoices();
    renderLocalProviderSetup();
    syncConversationCreateState();
    syncCreateButtonState();
    renderEmptyLibrary();
    onLocalProviderStatus();
  }

  async function refreshLocalProviderStatus(knownStatus = null) {
    const providerState = localProviderState();
    if (!api?.getLocalProviderStatus || providerState.loading) {
      // The answer on its way may already be out of date.
      providerState.refreshAgain = providerState.loading;
      renderLocalProviderSetup();
      return null;
    }
    const requestId = (providerState.statusRequestId || 0) + 1;
    providerState.statusRequestId = requestId;
    providerState.loading = true;
    renderLocalProviderSetup();
    try {
      const status = knownStatus ?? await api.getLocalProviderStatus();
      if (requestId !== providerState.statusRequestId) {
        return null;
      }
      applyLocalProviderStatus(status);
      return status;
    } catch (error) {
      if (requestId !== providerState.statusRequestId) {
        return null;
      }
      providerState.error = true;
      providerState.status = {
        ...(providerState.status || {}),
        operation: { active: false, phase: "error", error: error?.message || "Could not load local provider status." },
      };
      renderLocalProviderSetup();
      syncCreateButtonState();
      renderEmptyLibrary();
      return null;
    } finally {
      if (requestId === providerState.statusRequestId) {
        providerState.loading = false;
        renderLocalProviderSetup();
        syncCreateButtonState();
        if (providerState.refreshAgain) {
          providerState.refreshAgain = false;
          void refreshLocalProviderStatus();
        }
      }
    }
  }

  async function installSelectedLocalProviderVoice() {
    const providerState = localProviderState();
    if (!api?.installLocalProviderVoice) {
      providerState.error = true;
      providerState.status = {
        ...(providerState.status || {}),
        operation: { active: false, phase: "error", error: "Local provider setup is unavailable. Refresh the app and try again." },
      };
      renderLocalProviderSetup();
      setSourceStatus("Local provider setup is unavailable. Refresh the app and try again.");
      return;
    }
    if (providerState.installing) {
      setSourceStatus("Local provider setup is already running.");
      return;
    }
    const selectedVoice = String(voiceSelect?.value || state.defaultThorstenVoice || "thorsten-high").trim();
    const selectedVoiceLabel = localProviderVoiceLabel(selectedVoice);
    const requestId = providerState.requestId + 1;
    providerState.requestId = requestId;
    providerState.installing = true;
    providerState.installVoice = selectedVoice;
    providerState.error = false;
    providerState.status = {
      ...(providerState.status || {}),
      operation: { active: true, phase: "starting", voice: selectedVoice, percent: null },
    };
    renderLocalProviderSetup();
    syncCreateButtonState();
    setSourceStatus(`Setting up ${selectedVoiceLabel} and local translation. This can take a while on the first run.`);
    scheduleLocalProviderStatusPolling(requestId);
    try {
      const status = uiIsGerman()
        // German audio needs no translation.
        ? await api.installLocalProviderVoice(selectedVoice, { part: localVoicePart(selectedVoice) })
        : await api.installLocalProviderVoice(selectedVoice);
      if (requestId !== providerState.requestId) {
        return;
      }
      applyLocalProviderStatus(status);
      setSourceStatus(`${selectedVoiceLabel} and local translation are ready.`);
    } catch (error) {
      if (requestId !== providerState.requestId) {
        return;
      }
      providerState.error = true;
      providerState.status = {
        ...(providerState.status || {}),
        operation: { active: false, phase: "error", voice: selectedVoice, error: error?.message || "Could not set up local provider." },
      };
      // The setup panel shows the error next to Retry.
      setSourceStatus("");
    } finally {
      if (requestId === providerState.requestId || providerState.installing) {
        stopLocalProviderStatusPolling();
        providerState.installing = false;
        renderLocalProviderSetup();
        syncCreateButtonState();
      }
    }
  }

  const createAudioProgressPoller = createTextCreateProgressPoller({
    api,
    viewport,
    isCurrent: (operationId) => {
      const progress = createAudioProgressState();
      return Boolean(operationId) && progress.operationId === operationId && progress.active;
    },
    onProgress: (payload) => {
      applyCreateAudioProgressPayload(payload);
      setSourceStatus(createAudioProgressStatusText());
    },
    onError: () => renderCreateAudioProgress(),
  });

  function stopCreateAudioProgressPolling() {
    createAudioProgressPoller.stop();
  }

  function resetCreateAudioProgress({ invalidate = false } = {}) {
    stopCreateAudioProgressPolling();
    const progress = createAudioProgressState();
    if (invalidate) {
      progress.requestId += 1;
    }
    progress.operationId = "";
    progress.active = false;
    progress.phase = "";
    progress.current = 0;
    progress.total = 0;
    renderCreateAudioProgress();
  }

  function applyCreateAudioProgressPayload(payload) {
    if (!payload || typeof payload !== "object") {
      return;
    }
    const progress = createAudioProgressState();
    progress.active = Boolean(payload.active);
    progress.phase = String(payload.phase || progress.phase || "");
    progress.current = boundedCreateAudioProgressValue(payload.current, progress.current);
    progress.total = boundedCreateAudioProgressValue(payload.total, progress.total);
    renderCreateAudioProgress();
  }

  function startCreateAudioProgress(initialTotal = 0) {
    const progress = createAudioProgressState();
    progress.requestId += 1;
    progress.operationId = textCreateOperationId(viewport);
    progress.active = true;
    progress.phase = "starting";
    progress.current = 0;
    progress.total = boundedCreateAudioProgressValue(initialTotal);
    renderCreateAudioProgress();
    createAudioProgressPoller.start(progress.operationId);
    return {
      operationId: progress.operationId,
      requestId: progress.requestId,
    };
  }

  function createPreviewCanMergeLines() {
    return !conversationModeEnabled()
      && createPreviewHasLines()
      && !state.createPreview.loading
      && !state.createPreview.stale;
  }

  function createPreviewCanUndoMerge() {
    return !conversationModeEnabled()
      && Array.isArray(state.createPreview.undoStack)
      && state.createPreview.undoStack.length > 0
      && !state.createPreview.loading
      && !state.createPreview.stale;
  }

  function shouldReuseCreatePreviewLines() {
    return !conversationModeEnabled()
      && createPreviewHasLines()
      && !state.createPreview.loading
      && !state.createPreview.stale;
  }

  function clearCreatePreviewUndoHistory() {
    state.createPreview.undoStack = [];
  }

  function clearCreatePreviewDebounce() {
    if (!createPreviewDebounceTimer) {
      return;
    }

    viewport.clearTimeout(createPreviewDebounceTimer);
    createPreviewDebounceTimer = null;
  }

  function speakerSlotIsValid(speakerSlot) {
    if (speakerSlot === null || speakerSlot === undefined || speakerSlot === "") {
      return false;
    }
    const number = Number(speakerSlot);
    return Number.isInteger(number) && number >= 0;
  }

  function conversationSpeakerNamePlaceholder(index) {
    return CONVERSATION_SPEAKER_NAME_PLACEHOLDERS[index] || "Speaker";
  }

  function conversationSpeakerRows() {
    if (!(conversationSpeakerList instanceof HTMLElement)) {
      return [];
    }
    return Array.from(conversationSpeakerList.querySelectorAll(CONVERSATION_SPEAKER_ROW_SELECTOR));
  }

  function conversationSpeakerVoiceOptions() {
    const primaryOptions = availableVoiceOptions(voiceSelect)
      .filter((voice) => !createUsesLocalProvider() || thorstenVoiceStatus(voice)?.ready);
    if (primaryOptions.length) {
      return primaryOptions;
    }
    return availableVoiceOptions(secondaryVoiceSelect);
  }

  function fallbackSpeakerVoice(index, usedVoices = new Set()) {
    const options = conversationSpeakerVoiceOptions();
    const narratorVoice = String(voiceSelect?.value || "").trim();
    if (createUsesLocalProvider()) {
      // The first speaker keeps the voice chosen above, the second one gets the other.
      const ordered = [...options.filter((voice) => voice === narratorVoice), ...options.filter(isSupertonicVoice)];
      return ordered.find((voice) => !usedVoices.has(voice)) || ordered[index % ordered.length] || "";
    }
    return options.find((voice) => voice !== narratorVoice && !usedVoices.has(voice))
      || options.find((voice) => !usedVoices.has(voice))
      || options.find((voice) => voice !== narratorVoice)
      || options[index % Math.max(1, options.length)]
      || "";
  }

  function populateSpeakerVoiceSelect(select, selectedVoice = "") {
    if (!(select instanceof HTMLSelectElement)) {
      return;
    }
    const sourceSelect = voiceSelect instanceof HTMLSelectElement
      ? voiceSelect
      : secondaryVoiceSelect;
    const offered = conversationSpeakerVoiceOptions();
    const sourceOptions = sourceSelect instanceof HTMLSelectElement
      ? Array.from(sourceSelect.options).map((option) => ({
        value: String(option.value || "").trim(),
        label: String(option.textContent || option.value || "").trim(),
      })).filter((option) => offered.includes(option.value))
      : [];

    if (sourceOptions.length && typeof select.replaceChildren === "function" && root?.createElement) {
      const currentValue = selectedVoice || select.value;
      const optionNodes = sourceOptions.map((option) => {
        const node = root.createElement("option");
        node.value = option.value;
        node.textContent = option.label || option.value;
        return node;
      });
      select.replaceChildren(...optionNodes);
      if (sourceOptions.some((option) => option.value === currentValue)) {
        select.value = currentValue;
      }
    }
  }

  function createConversationSpeakerRow(index) {
    if (!root?.createElement) {
      return null;
    }

    const row = root.createElement("div");
    row.className = "saved-create-speaker-row";
    row.dataset.speakerIndex = String(index);

    const nameLabel = root.createElement("label");
    const nameLabelText = root.createElement("span");
    nameLabelText.className = "field-label";
    nameLabelText.textContent = "Name";
    const nameInput = root.createElement("input");
    nameInput.className = CONVERSATION_SPEAKER_NAME_SELECTOR.slice(1);
    nameInput.type = "text";
    nameInput.placeholder = conversationSpeakerNamePlaceholder(index);
    nameLabel.append(nameLabelText, nameInput);

    const voiceLabel = root.createElement("label");
    const voiceLabelText = root.createElement("span");
    voiceLabelText.className = "field-label";
    voiceLabelText.textContent = "Voice";
    const voiceInput = root.createElement("select");
    voiceInput.className = CONVERSATION_SPEAKER_VOICE_SELECTOR.slice(1);
    populateSpeakerVoiceSelect(voiceInput);
    voiceInput.setAttribute?.("aria-label", "Voice");
    voiceLabel.append(voiceLabelText, voiceInput);
    enhanceVoiceSelect(voiceInput);

    const removeButton = root.createElement("button");
    removeButton.type = "button";
    removeButton.className = "saved-create-speaker-remove-button";
    removeButton.dataset.action = "remove-conversation-speaker";
    removeButton.setAttribute("aria-label", `Remove speaker ${index + 1}`);
    removeButton.title = `Remove speaker ${index + 1}`;
    removeButton.textContent = "×";

    row.append(nameLabel, voiceLabel, removeButton);
    return row;
  }

  function syncConversationSpeakerRows() {
    const rows = conversationSpeakerRows();
    if (!rows.length) {
      return;
    }

    while (conversationSpeakerRows().length < MIN_CONVERSATION_SPEAKER_ROWS) {
      const row = createConversationSpeakerRow(conversationSpeakerRows().length);
      if (!row) {
        break;
      }
      conversationSpeakerList.append(row);
    }

    const enabled = conversationModeEnabled();
    const usedVoices = new Set();
    for (const [index, row] of conversationSpeakerRows().entries()) {
      if (row.dataset) {
        row.dataset.speakerIndex = String(index);
      }
      const nameInput = row.querySelector(CONVERSATION_SPEAKER_NAME_SELECTOR);
      const voiceInput = row.querySelector(CONVERSATION_SPEAKER_VOICE_SELECTOR);
      const removeButton = row.querySelector(".saved-create-speaker-remove-button");

      if (nameInput instanceof HTMLInputElement) {
        nameInput.placeholder = conversationSpeakerNamePlaceholder(index);
        nameInput.disabled = !enabled;
      }
      if (voiceInput instanceof HTMLSelectElement) {
        const currentVoice = voiceInput.value;
        populateSpeakerVoiceSelect(voiceInput, currentVoice);
        const options = conversationSpeakerVoiceOptions();
        const narratorVoice = String(voiceSelect?.value || "").trim();
        const hasUnusedAlternative = options.some((voice) => voice !== narratorVoice && !usedVoices.has(voice));
        // There are only a few local voices, so the learner may also use one twice.
        const voicesMustDiffer = !createUsesLocalProvider();
        if (
          !options.includes(currentVoice)
          || (voicesMustDiffer && voiceInput.value === narratorVoice && options.some((voice) => voice !== narratorVoice))
          || (voicesMustDiffer && usedVoices.has(voiceInput.value) && hasUnusedAlternative)
        ) {
          voiceInput.value = fallbackSpeakerVoice(index, usedVoices);
        }
        if (voiceInput.value) {
          usedVoices.add(voiceInput.value);
        }
        voiceInput.disabled = !enabled || options.length <= 1;
      }
      if (removeButton instanceof HTMLButtonElement) {
        removeButton.disabled = !enabled || conversationSpeakerRows().length <= MIN_CONVERSATION_SPEAKER_ROWS;
        removeButton.hidden = index < MIN_CONVERSATION_SPEAKER_ROWS;
      }
    }
  }

  function conversationSpeakerPayload() {
    const rows = conversationSpeakerRows();
    if (!rows.length) {
      return [];
    }

    return rows
      .map((row) => {
        const nameInput = row.querySelector(CONVERSATION_SPEAKER_NAME_SELECTOR);
        const voiceInput = row.querySelector(CONVERSATION_SPEAKER_VOICE_SELECTOR);
        return {
          name: nameInput instanceof HTMLInputElement ? String(nameInput.value || "").trim() : "",
          voice: voiceInput instanceof HTMLSelectElement ? String(voiceInput.value || "").trim() : "",
        };
      })
      .filter((speaker) => speaker.name || speaker.voice);
  }

  function conversationSecondaryVoiceValue() {
    const speakers = conversationSpeakerPayload();
    if (speakers.length >= 2 && speakers[1].voice) {
      return speakers[1].voice;
    }
    return secondaryVoiceSelect instanceof HTMLSelectElement ? secondaryVoiceSelect.value : "";
  }

  function addConversationSpeakerRow() {
    if (!(conversationSpeakerList instanceof HTMLElement)) {
      return;
    }
    const index = conversationSpeakerRows().length;
    const usedBeforeAdd = new Set(conversationSpeakerPayload().map((speaker) => speaker.voice).filter(Boolean));
    const row = createConversationSpeakerRow(index);
    if (!row) {
      return;
    }
    conversationSpeakerList.append(row);
    syncConversationSpeakerRows();
    const voiceInput = row.querySelector(CONVERSATION_SPEAKER_VOICE_SELECTOR);
    if (voiceInput instanceof HTMLSelectElement) {
      voiceInput.value = fallbackSpeakerVoice(index, usedBeforeAdd);
    }
    const nameInput = row.querySelector(CONVERSATION_SPEAKER_NAME_SELECTOR);
    if (nameInput instanceof HTMLInputElement) {
      nameInput.focus();
    }
    syncCreateButtonState();
  }

  // Until now Thorsten read every role, so these voices were no choice of the learner.
  function clearConversationSpeakerVoices() {
    for (const row of conversationSpeakerRows()) {
      const voiceInput = row.querySelector(CONVERSATION_SPEAKER_VOICE_SELECTOR);
      if (voiceInput instanceof HTMLSelectElement) voiceInput.value = "";
    }
  }

  function resetConversationSpeakerRows() {
    const rows = conversationSpeakerRows();
    for (const row of rows.slice(MIN_CONVERSATION_SPEAKER_ROWS)) {
      row.remove?.();
    }

    const usedVoices = new Set();
    for (const [index, row] of conversationSpeakerRows().entries()) {
      const nameInput = row.querySelector(CONVERSATION_SPEAKER_NAME_SELECTOR);
      const voiceInput = row.querySelector(CONVERSATION_SPEAKER_VOICE_SELECTOR);
      if (nameInput instanceof HTMLInputElement) {
        nameInput.value = "";
      }
      if (voiceInput instanceof HTMLSelectElement) {
        const preferred = index === 1
          ? state.defaultSecondaryVoice
          : fallbackSpeakerVoice(index, usedVoices);
        populateSpeakerVoiceSelect(voiceInput, preferred);
        voiceInput.value = availableVoiceOptions(voiceInput).includes(preferred) && !usedVoices.has(preferred)
          ? preferred
          : fallbackSpeakerVoice(index, usedVoices);
        if (voiceInput.value) {
          usedVoices.add(voiceInput.value);
        }
      }
    }
  }

  function pushConversationSpeaker(speakers, seen, speaker) {
    const name = String(speaker?.name || speaker?.speaker_name || "").trim();
    const voice = String(speaker?.voice || "").trim();
    const key = name.toLowerCase();
    if (!name || seen.has(key)) {
      return;
    }
    seen.add(key);
    speakers.push({ name, voice });
  }

  function savedItemConversationSpeakers(item) {
    const speakers = [];
    const seen = new Set();
    if (Array.isArray(item?.speaker_voices)) {
      for (const speaker of item.speaker_voices) {
        pushConversationSpeaker(speakers, seen, speaker);
      }
    }
    if (!speakers.length && Array.isArray(item?.lines)) {
      for (const line of item.lines) {
        pushConversationSpeaker(speakers, seen, {
          name: line?.speaker_name,
          voice: "",
        });
      }
    }
    return speakers;
  }

  function applyConversationSpeakerRows(speakers = []) {
    if (!(conversationSpeakerList instanceof HTMLElement)) {
      return;
    }

    const requestedSpeakers = Array.isArray(speakers) ? speakers : [];
    const targetCount = Math.max(MIN_CONVERSATION_SPEAKER_ROWS, requestedSpeakers.length);
    while (conversationSpeakerRows().length > targetCount) {
      const rows = conversationSpeakerRows();
      rows[rows.length - 1]?.remove?.();
    }
    while (conversationSpeakerRows().length < targetCount) {
      const row = createConversationSpeakerRow(conversationSpeakerRows().length);
      if (!row) {
        break;
      }
      conversationSpeakerList.append(row);
    }

    const usedVoices = new Set();
    for (const [index, row] of conversationSpeakerRows().entries()) {
      const speaker = requestedSpeakers[index] || {};
      const nameInput = row.querySelector(CONVERSATION_SPEAKER_NAME_SELECTOR);
      const voiceInput = row.querySelector(CONVERSATION_SPEAKER_VOICE_SELECTOR);
      if (nameInput instanceof HTMLInputElement) {
        nameInput.value = String(speaker.name || "").trim();
      }
      if (voiceInput instanceof HTMLSelectElement) {
        const preferredVoice = String(speaker.voice || "").trim();
        populateSpeakerVoiceSelect(voiceInput, preferredVoice);
        voiceInput.value = availableVoiceOptions(voiceInput).includes(preferredVoice)
          && !usedVoices.has(preferredVoice)
          ? preferredVoice
          : fallbackSpeakerVoice(index, usedVoices);
        if (voiceInput.value) {
          usedVoices.add(voiceInput.value);
        }
      }
    }
  }

  function createPreviewBadgeLabel(speakerSlot, speakerName = "") {
    const normalizedSpeakerName = String(speakerName || "").trim();
    if (normalizedSpeakerName) {
      return normalizedSpeakerName;
    }
    return speakerSlotIsValid(speakerSlot) ? `Speaker ${Number(speakerSlot) + 1}` : "Narration";
  }

  function renderCreatePreview() {
    if (
      !(createPreviewPanel instanceof HTMLElement)
      || !(createPreviewSummary instanceof HTMLElement)
      || !(createPreviewUndoButton instanceof HTMLButtonElement)
      || !(createPreviewStatus instanceof HTMLElement)
      || !(createPreviewList instanceof HTMLOListElement)
    ) {
      return;
    }

    const hasLines = createPreviewHasLines();
    const lineCount = Math.max(0, Number(state.createPreview.lineCount) || state.createPreview.lines.length);
    createPreviewPanel.classList.toggle("is-stale", state.createPreview.stale && hasLines);
    createPreviewSummary.textContent = hasLines
      ? (conversationModeEnabled()
        ? `${lineCount} ${lineCount === 1 ? "turn" : "turns"} • speaker voices`
        : `${lineCount} ${lineCount === 1 ? "line" : "lines"}`)
      : createPreviewEmptySummaryText();
    createPreviewUndoButton.disabled = !createPreviewCanUndoMerge();
    createPreviewStatus.textContent = String(state.createPreview.message || "").trim();
    createPreviewList.replaceChildren();

    if (hasLines) {
      const mergeEnabled = createPreviewCanMergeLines();
      for (const [index, line] of state.createPreview.lines.entries()) {
        const item = root.createElement("li");
        const lineNumber = root.createElement("span");
        lineNumber.className = "create-preview-line-index";
        lineNumber.textContent = `${index + 1}.`;
        if (conversationModeEnabled()) {
          const wrapper = root.createElement("div");
          wrapper.className = "create-preview-line";

          const badge = root.createElement("span");
          badge.className = "create-preview-line-badge";
          if (speakerSlotIsValid(line?.speakerSlot) && line.speakerName) {
            badge.classList.add("create-preview-line-badge-name");
          }
          if (!speakerSlotIsValid(line?.speakerSlot)) {
            badge.classList.add("create-preview-line-badge-narration");
          }
          badge.textContent = createPreviewBadgeLabel(line.speakerSlot, line.speakerName);

          const text = root.createElement("span");
          text.className = "create-preview-line-text";
          text.textContent = line.text;

          wrapper.append(lineNumber, badge, text);
          item.append(wrapper);
        } else {
          const wrapper = root.createElement("div");
          wrapper.className = "create-preview-line create-preview-line-mergeable";

          wrapper.append(lineNumber);

          const text = root.createElement("span");
          text.className = "create-preview-line-text";
          text.textContent = line?.text || "";
          wrapper.append(text);

          if (mergeEnabled && index < state.createPreview.lines.length - 1) {
            const button = root.createElement("button");
            button.type = "button";
            button.className = "create-preview-merge-button";
            button.dataset.action = "merge-create-preview-line";
            button.dataset.lineIndex = String(index);
            button.setAttribute("aria-label", `Merge line ${index + 1} with line ${index + 2}`);
            button.title = `Merge line ${index + 1} with line ${index + 2}`;
            button.innerHTML = `
              <span class="create-preview-merge-button-label">Merge</span>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path
                  d="M6.2 8.2h7.4v8.1"
                  fill="none"
                  stroke="currentColor"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="1.8"
                ></path>
                <path
                  d="m10.9 13.5 2.7 2.8 2.8-2.8"
                  fill="none"
                  stroke="currentColor"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="1.8"
                ></path>
              </svg>
            `;
            wrapper.append(button);
          }

          item.append(wrapper);
        }
        createPreviewList.append(item);
      }
    }

    scheduleSavedLibraryLayoutUpdate();
  }

  function resetCreatePreview({ render = true, syncButtons = true } = {}) {
    clearCreatePreviewDebounce();
    state.createPreview.requestId += 1;
    state.createPreview.loading = false;
    state.createPreview.lines = [];
    state.createPreview.lineCount = 0;
    clearCreatePreviewUndoHistory();
    state.createPreview.message = "";
    state.createPreview.stale = false;

    if (render) {
      setPreviewLinesButtonLoading(false);
      renderCreatePreview();
    }
    if (syncButtons) {
      syncCreateButtonState();
    }
  }

  function syncCreateTextCharCount() {
    if (!(createTextCharCount instanceof HTMLElement)) {
      return;
    }
    // Characters as people count them, so an emoji is one, not two.
    const count = Array.from(String(textInput?.value || "")).length;
    createTextCharCount.textContent = `${count.toLocaleString(uiLocale())} ${count === 1 ? "character" : "characters"}`;
  }

  // Code that fills the text field goes through here, so the page-restore
  // check below only reacts to text the browser put back.
  function setCreateTextValue(value) {
    if (textInput instanceof HTMLTextAreaElement) {
      textInput.value = value;
    }
    createPreviewSourceText = String(textInput?.value || "");
    syncCreateTextCharCount();
  }

  function invalidateCreatePreview() {
    createPreviewSourceText = String(textInput?.value || "");
    syncCreateTextCharCount();
    const text = String(textInput?.value || "").trim();
    clearCreatePreviewDebounce();
    if (!text) {
      resetCreatePreview();
      return;
    }

    const hasExistingLines = createPreviewHasLines();
    state.createPreview.requestId += 1;
    state.createPreview.loading = false;
    clearCreatePreviewUndoHistory();
    state.createPreview.stale = hasExistingLines;
    state.createPreview.message = CREATE_PREVIEW_QUEUED_MESSAGE;
    if (!hasExistingLines) {
      state.createPreview.lines = [];
      state.createPreview.lineCount = 0;
    }

    setPreviewLinesButtonLoading(false);
    renderCreatePreview();
    syncCreateButtonState();
    createPreviewDebounceTimer = viewport.setTimeout(() => {
      createPreviewDebounceTimer = null;
      void previewLinesFromText();
    }, CREATE_PREVIEW_DEBOUNCE_MS);
  }

  function createFormIsComplete() {
    return Boolean(
      String(titleInput?.value || "").trim()
      && String(textInput?.value || "").trim(),
    );
  }

  function syncCreateProviderUi(options) {
    const localProvider = createUsesLocalProvider();
    if (savedLibraryCreateView instanceof HTMLElement) {
      savedLibraryCreateView.dataset.createProvider = localProvider
        ? CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE
        : CREATE_PROVIDER_OPENAI;
      savedLibraryCreateView.classList.toggle("is-thorsten-create-mode", localProvider);
    }
    if (createProviderLabel instanceof HTMLElement) {
      createProviderLabel.textContent = localProvider ? "Local TTS" : "OpenAI TTS";
    }
    if (createVoiceField instanceof HTMLElement) {
      createVoiceField.hidden = false;
    }
    if (voiceSelect instanceof HTMLSelectElement) {
      voiceSelect.disabled = false;
    }
    if (createPromptField instanceof HTMLElement) {
      createPromptField.hidden = localProvider;
    }
    if (createConversationPanel instanceof HTMLElement) {
      createConversationPanel.hidden = !conversationModeAvailable();
      createConversationPanel.classList?.toggle("is-local", localProvider && !localSpeakerVoicesAvailable());
    }
    if (!conversationModeAvailable() && conversationToggle instanceof HTMLInputElement) {
      conversationToggle.checked = false;
    }
    syncCreateProviderVoiceOptions(options);
    renderLocalProviderSetup();
  }

  function setCreateProvider(provider) {
    state.createProvider = normalizeCreateProvider(provider);
    syncCreateProviderUi();
    syncConversationCreateState();
    renderCreatePreview();
    syncCreateButtonState();
    if (createUsesLocalProvider()) {
      void refreshLocalProviderStatus();
    }
  }

  function syncCreateButtonState() {
    // Keep progress visible, but lock everything a confirmed save will clear.
    const editor = root.getElementById?.("savedCreateLayout");
    if (editor) editor.inert = state.creatingText;
    syncCreateProviderUi();
    // Also catches text the browser restored into the field without an
    // input event.
    syncCreateTextCharCount();
    const requiresOpenAi = !createUsesLocalProvider();
    const localProviderBusy = !requiresOpenAi
      && (localProviderState().installing || Boolean(localProviderOperation().active));
    if (previewLinesButton instanceof HTMLButtonElement) {
      previewLinesButton.disabled = state.creatingText
        || state.createPreview.loading
        || !String(textInput?.value || "").trim();
      setPreviewLinesButtonLoading(state.createPreview.loading);
    }
    if (saveTextButton instanceof HTMLButtonElement) {
      // The first reason that applies, shown on hover over the disabled button.
      let blockedReason = "";
      if (state.creatingText) {
        blockedReason = "";
      } else if (requiresOpenAi && !state.serverStatus?.api_key_present) {
        blockedReason = "OpenAI TTS needs your own OpenAI API key. Choose Local TTS to make audio without it.";
      } else if (requiresOpenAi && !uiIsGerman() && !state.serverStatus?.ai_ready) {
        blockedReason = `${AI_SETUP} to translate your text.`;
      } else if (localProviderBusy) {
        blockedReason = "Wait for the local voice to finish setting up.";
      } else if (!requiresOpenAi && !selectedLocalProviderReady()) {
        if (selectedLocalProviderInstalled()) blockedReason = "Finish local setup first.";
        else if (!selectedThorstenVoiceReady()) blockedReason = "Download the selected voice first.";
        else if (localProviderTranslationStatus()?.managed === false) blockedReason = "Start LibreTranslate first.";
        else blockedReason = "Download the translation model first.";
      } else if (!createFormIsComplete()) {
        blockedReason = "Add a title and German text first.";
      }
      saveTextButton.disabled = state.creatingText || Boolean(blockedReason);
      saveTextButton.title = blockedReason;
    }
    syncTagAddButtonState(tagsInput, addTagButton, state.creatingText);
    renderTagSuggestions("create");
    syncSetupViewButtons();
  }

  function syncConversationCreateState() {
    // The speaker rows offer the same voices as the field above them.
    syncCreateProviderVoiceOptions();
    const enabled = conversationModeEnabled();
    const localProvider = createUsesLocalProvider();

    if (conversationDetails instanceof HTMLElement) {
      conversationDetails.hidden = !enabled || (localProvider && !localSpeakerVoicesAvailable());
    }
    if (createConversationPanel instanceof HTMLElement) {
      createConversationPanel.hidden = !conversationModeAvailable();
    }
    if (secondaryVoiceField instanceof HTMLElement) {
      secondaryVoiceField.hidden = !enabled;
    }
    if (conversationHelpText instanceof HTMLElement) {
      conversationHelpText.hidden = !enabled;
    }
    if (addConversationSpeakerButton instanceof HTMLButtonElement) {
      addConversationSpeakerButton.disabled = !enabled;
    }
    if (conversationToggle instanceof HTMLInputElement) {
      conversationToggle.disabled = !conversationModeAvailable();
      if (conversationToggle.disabled) {
        conversationToggle.checked = false;
      }
    }
    syncConversationSpeakerRows();
    if (!conversationSpeakerRows().length && secondaryVoiceSelect instanceof HTMLSelectElement) {
      const nextSecondaryVoice = firstAlternativeVoice(
        voiceSelect?.value || "",
        secondaryVoiceSelect.value || state.defaultSecondaryVoice,
        secondaryVoiceSelect,
      );
      if (nextSecondaryVoice) {
        secondaryVoiceSelect.value = nextSecondaryVoice;
      }
      secondaryVoiceSelect.disabled = !enabled || availableVoiceOptions(secondaryVoiceSelect).length <= 1;
    }
  }

  function resetCreateTextComposer({ provider = CREATE_PROVIDER_OPENAI } = {}) {
    chosenLocalVoice = "";
    state.createProvider = normalizeCreateProvider(provider);
    state.createReplaceSlug = "";
    state.createReplaceConversation = false;
    state.createReplaceSpeakers = [];
    resetCreateAudioProgress({ invalidate: true });
    if (titleInput instanceof HTMLInputElement) {
      titleInput.value = "";
    }
    setCreateTextValue("");
    if (tagsInput instanceof HTMLInputElement) {
      tagsInput.value = "";
    }
    if (sourceInput instanceof HTMLInputElement) {
      sourceInput.value = "";
    }
    setCreateTags([]);
    resetCreatePreview({ render: true, syncButtons: false });
    if (promptInput instanceof HTMLTextAreaElement || promptInput instanceof HTMLInputElement) {
      promptInput.value = state.defaultVoicePrompt;
    }
    if (conversationToggle instanceof HTMLInputElement) {
      conversationToggle.checked = false;
    }

    if (voiceSelect instanceof HTMLSelectElement) {
      if (Array.from(voiceSelect.options).some((option) => option.value === state.defaultVoice)) {
        voiceSelect.value = state.defaultVoice;
      } else if (voiceSelect.options.length) {
        voiceSelect.selectedIndex = 0;
      }
    }
    if (secondaryVoiceSelect instanceof HTMLSelectElement) {
      const nextSecondaryVoice = firstAlternativeVoice(
        voiceSelect?.value || "",
        state.defaultSecondaryVoice,
        secondaryVoiceSelect,
      );
      if (nextSecondaryVoice) {
        secondaryVoiceSelect.value = nextSecondaryVoice;
      }
    }
    syncCreateProviderVoiceOptions({ resetLocalVoice: true });
    resetConversationSpeakerRows();

    syncConversationCreateState();
    syncCreateProviderUi({ resetLocalVoice: true });
    setSourceStatus("");
    syncCreateButtonState();
    if (createUsesLocalProvider()) {
      void refreshLocalProviderStatus();
    }
  }

  function savedItemLineTextForCreatePrefill(item) {
    if (!Array.isArray(item?.lines)) {
      return "";
    }
    return item.lines
      .map((line) => normalizeCreateComposerText(line?.german || "").trim())
      .filter(Boolean)
      .join("\n");
  }

  function savedItemTextForCreatePrefill(item) {
    const content = normalizeCreateComposerText(item?.content || "").trim();
    return content || savedItemLineTextForCreatePrefill(item);
  }

  function prefillCreateFromSavedSpeechItem(item, { provider = CREATE_PROVIDER_OPENAI } = {}) {
    chosenLocalVoice = "";
    const resolvedProvider = normalizeCreateProvider(provider);
    state.createProvider = resolvedProvider;
    const slug = String(item?.slug || "").trim();
    state.createReplaceSlug = slug;
    state.createReplaceConversation = Boolean(item?.conversation_enabled);
    state.createReplaceSpeakers = savedItemConversationSpeakers(item).map((speaker) => speaker.name);
    if (titleInput instanceof HTMLInputElement) {
      titleInput.value = String(item?.title || "").trim();
    }
    if (sourceInput instanceof HTMLInputElement) {
      sourceInput.value = normalizeSourceText(item?.source);
    }
    setCreateTextValue(savedItemTextForCreatePrefill(item));
    if (tagsInput instanceof HTMLInputElement) {
      tagsInput.value = "";
    }
    if (conversationToggle instanceof HTMLInputElement) {
      // Text rebuilt from unlabelled lines has no speakers to keep.
      conversationToggle.checked = Boolean(item?.conversation_enabled)
        && (!createUsesLocalProvider() || Boolean(String(item?.content || "").trim()));
    }
    syncCreateProviderVoiceOptions({ resetLocalVoice: true });
    if (item?.conversation_enabled) {
      applyConversationSpeakerRows(savedItemConversationSpeakers(item));
    } else {
      resetConversationSpeakerRows();
    }
    setCreateTags(Array.isArray(item?.tags) ? item.tags : []);
    resetCreatePreview({ render: true, syncButtons: false });
    syncCreateProviderUi({ resetLocalVoice: true });
    syncConversationCreateState();
    setSourceStatus("Review settings, preview lines, then generate audio for this saved text.");
    syncCreateButtonState();
    if (createUsesLocalProvider()) {
      void refreshLocalProviderStatus();
    }
  }

  function applyCreatePreviewMerge(index) {
    if (!createPreviewCanMergeLines()) {
      return;
    }

    const mergeIndex = Number(index);
    if (!Number.isInteger(mergeIndex) || mergeIndex < 0) {
      return;
    }

    const current = state.createPreview.lines[mergeIndex];
    const next = state.createPreview.lines[mergeIndex + 1];
    if (!current || !next) {
      return;
    }

    const mergedText = [current.text, next.text]
      .map((value) => String(value || "").trim())
      .filter(Boolean)
      .join(" ");
    if (!mergedText) {
      return;
    }

    state.createPreview.undoStack.push({
      lines: state.createPreview.lines.map((line) => ({
        text: String(line?.text || "").trim(),
        speakerSlot: speakerSlotIsValid(line?.speakerSlot) ? Number(line.speakerSlot) : null,
        speakerName: String(line?.speakerName || "").trim(),
      })),
      lineCount: state.createPreview.lineCount || state.createPreview.lines.length,
    });

    const nextLines = [...state.createPreview.lines];
    nextLines.splice(mergeIndex, 2, {
      text: mergedText,
      speakerSlot: null,
      speakerName: "",
    });

    clearCreatePreviewDebounce();
    state.createPreview.lines = nextLines;
    state.createPreview.lineCount = nextLines.length;
    state.createPreview.message = "";
    state.createPreview.stale = false;
    renderCreatePreview();
    syncCreateButtonState();
  }

  function undoCreatePreviewMerge() {
    if (!createPreviewCanUndoMerge()) {
      return;
    }

    const previousState = state.createPreview.undoStack.pop();
    if (!previousState || !Array.isArray(previousState.lines)) {
      clearCreatePreviewUndoHistory();
      renderCreatePreview();
      syncCreateButtonState();
      return;
    }

    clearCreatePreviewDebounce();
    state.createPreview.lines = previousState.lines;
    state.createPreview.lineCount = Math.max(0, Number(previousState.lineCount) || previousState.lines.length);
    state.createPreview.message = "";
    state.createPreview.stale = false;
    renderCreatePreview();
    syncCreateButtonState();
  }

  async function previewLinesFromText() {
    const text = createSourceText();
    const conversationEnabled = conversationModeEnabled();
    const shouldReusePreviewLines = shouldReuseCreatePreviewLines();
    if (!text) {
      state.createPreview.lines = [];
      state.createPreview.lineCount = 0;
      state.createPreview.message = "Paste German text first.";
      state.createPreview.stale = false;
      renderCreatePreview();
      syncCreateButtonState();
      return;
    }

    const requestId = state.createPreview.requestId + 1;
    const preserveExistingLinesOnError = !state.createPreview.stale && createPreviewHasLines();
    state.createPreview.requestId = requestId;
    state.createPreview.loading = true;
    state.createPreview.message = conversationEnabled ? "Checking dialogue turns…" : "Checking line breaks…";
    renderCreatePreview();
    syncCreateButtonState();

    try {
      const payload = await api.previewLibraryLines({
        text,
        conversation_enabled: conversationEnabled,
        ...(shouldReusePreviewLines
          ? { line_texts: state.createPreview.lines.map((line) => line.text) }
          : {}),
      });
      if (requestId !== state.createPreview.requestId) {
        return;
      }

      const lines = normalizeCreatePreviewLines(payload?.lines);
      state.createPreview.lines = lines;
      state.createPreview.lineCount = Math.max(0, Number(payload?.line_count) || lines.length);
      clearCreatePreviewUndoHistory();
      state.createPreview.message = "";
      state.createPreview.stale = false;
    } catch (error) {
      if (requestId !== state.createPreview.requestId) {
        return;
      }

      if (!preserveExistingLinesOnError) {
        state.createPreview.lines = [];
        state.createPreview.lineCount = 0;
        state.createPreview.stale = false;
      }
      state.createPreview.message = error?.message || "Could not preview the line breaks.";
    } finally {
      if (requestId !== state.createPreview.requestId) {
        return;
      }

      state.createPreview.loading = false;
      renderCreatePreview();
      syncCreateButtonState();
    }
  }

  async function createFromText() {
    if (state.creatingText) {
      return;
    }
    const title = String(titleInput?.value || "").trim();
    const text = createSourceText();
    const localProvider = createUsesLocalProvider();
    const conversationEnabled = conversationModeEnabled();
    const shouldUsePreviewLines = shouldReuseCreatePreviewLines();
    if (!title) {
      setSourceStatus("Add a title first.");
      return;
    }
    if (!text) {
      setSourceStatus("Paste German text first.");
      return;
    }
    if (!localProvider && !state.serverStatus?.api_key_present) {
      setSourceStatus("OpenAI audio needs your own OpenAI API key, which OpenAI bills. Choose Local TTS to create audio locally.");
      return;
    }
    if (!localProvider && !uiIsGerman() && !state.serverStatus?.ai_ready) {
      setSourceStatus(`${AI_SETUP} to translate your text.`);
      return;
    }
    if (localProvider && !selectedLocalProviderReady()) {
      renderLocalProviderSetup();
      setSourceStatus(localProviderSetupStatusText());
      return;
    }

    state.creatingText = true;
    syncCreateButtonState();
    setGenerateButtonLoading(true);
    setSourceStatus(localProvider
      ? "Saving text, translating with LibreTranslate, and generating local audio…"
      : "Saving text, translating it, and generating audio…");
    const progressTotal = shouldUsePreviewLines
      ? Math.max(0, Number(state.createPreview.lineCount) || state.createPreview.lines.length)
      : 0;
    const progressOperation = startCreateAudioProgress(progressTotal);
    let item;

    try {
      const requestedTags = tagEditorValues(state.createTags, tagsInput);
      const requestedSource = normalizeSourceText(sourceInput?.value);
      const payload = {
        title,
        text,
        provider: localProvider ? CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE : CREATE_PROVIDER_OPENAI,
        voice: voiceSelect?.value || "",
        progress_id: progressOperation.operationId,
      };
      if (!localProvider) {
        payload.prompt = String(promptInput?.value || "").trim();
      }
      if (state.createReplaceSlug) {
        payload.replace_slug = state.createReplaceSlug;
      }
      if (shouldUsePreviewLines) {
        payload.line_texts = state.createPreview.lines.map((line) => line.text);
      }
      if (conversationEnabled) {
        const speakers = conversationSpeakerPayload();
        payload.conversation_enabled = true;
        if (localProvider) {
          payload.keep_local_conversation = true;
        }
        payload.secondary_voice = conversationSecondaryVoiceValue();
        if (speakers.length) {
          payload.conversation_speakers = speakers;
        }
      }
      if (requestedTags.length || state.createReplaceSlug) {
        payload.tags = requestedTags;
      }
      if (requestedSource || state.createReplaceSlug) {
        payload.source = requestedSource;
      }

      try {
        item = await api.createLibraryFromText(payload);
      } catch (error) {
        if (error?.status) {
          throw error;
        }
      }
      if (!item?.slug) {
        setSourceStatus("Checking whether the text was saved…");
        const result = await createAudioProgressPoller.recover(progressOperation.operationId, refreshLibrary);
        if (result?.saved) {
          resetCreateTextComposer({ provider: state.createProvider });
        }
        if (result) {
          setSourceStatus(result.message);
        }
        return;
      }
      stopCreateAudioProgressPolling();
      state.savedLibrary.query = "";
      state.savedLibrary.tag = "";
      state.savedLibrary.type = "";
      await refreshLibrary();
      state.savedLibrary.selectedSlug = item.slug;
      renderSavedLibraryList();
      const savedItem = normalizeSavedPreviewItem(item);
      setSavedPreviewItem(savedItem);
      const opened = await loadItemIntoPractice(savedItem);
      resetCreateTextComposer();
      setSourceStatus(`Saved "${item.title}" • Future practice will use the saved copy`);
      setSetupView("library");
      if (opened) setActiveTab("practice");
    } catch (error) {
      const message = error?.message || String(error);
      if (item?.slug) {
        resetCreateTextComposer({ provider: state.createProvider });
        setSourceStatus(`Saved "${item.title || title}" to the library, but could not open it. ${message}`);
      } else {
        setSourceStatus(message);
      }
    } finally {
      state.creatingText = false;
      resetCreateAudioProgress({ invalidate: true });
      setGenerateButtonLoading(false);
      syncCreateButtonState();
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (previewLinesButton instanceof HTMLButtonElement) {
      previewLinesButton.addEventListener("click", async () => {
        clearCreatePreviewDebounce();
        await previewLinesFromText();
      });
    }
    if (createPreviewUndoButton instanceof HTMLButtonElement) {
      createPreviewUndoButton.addEventListener("click", () => {
        undoCreatePreviewMerge();
        // Undo hides itself once there is nothing left to undo: keep keyboard
        // focus in the preview rather than dropping it to the page.
        if (createPreviewUndoButton.disabled) {
          if (previewLinesButton instanceof HTMLButtonElement && !previewLinesButton.disabled) {
            previewLinesButton.focus?.();
          } else if (createPreviewPanel instanceof HTMLElement) {
            // Focusable only for this hand-off, not afterwards.
            createPreviewPanel.setAttribute?.("tabindex", "-1");
            createPreviewPanel.addEventListener?.("blur", () => {
              createPreviewPanel.removeAttribute?.("tabindex");
            }, { once: true });
            createPreviewPanel.focus?.();
          }
        }
      });
    }
    if (saveTextButton instanceof HTMLButtonElement) {
      saveTextButton.addEventListener("click", createFromText);
    }
    if (downloadThorstenVoiceButton instanceof HTMLButtonElement) {
      downloadThorstenVoiceButton.addEventListener("click", (event) => {
        event.preventDefault?.();
        event.stopPropagation?.();
        void installSelectedLocalProviderVoice();
      });
    }
    if (localProviderSetupPanel instanceof HTMLElement) {
      localProviderSetupPanel.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }
        const button = target.closest("#downloadThorstenVoiceButton");
        if (!(button instanceof HTMLButtonElement) || button.disabled) {
          return;
        }
        event.preventDefault?.();
        void installSelectedLocalProviderVoice();
      });
    }
    if (titleInput instanceof HTMLInputElement) {
      titleInput.addEventListener("input", syncCreateButtonState);
    }
    if (voiceSelect instanceof HTMLSelectElement) {
      voiceSelect.addEventListener("change", () => {
        if (createUsesLocalProvider()) chosenLocalVoice = voiceSelect.value;
        renderLocalProviderSetup();
        syncConversationCreateState();
        syncCreateButtonState();
      });
    }
    if (textInput instanceof HTMLTextAreaElement) {
      textInput.addEventListener("input", () => {
        invalidateCreatePreview();
      });
    }
    if (conversationToggle instanceof HTMLInputElement) {
      conversationToggle.addEventListener("input", () => {
        syncConversationCreateState();
        invalidateCreatePreview();
      });
      conversationToggle.addEventListener("change", () => {
        syncConversationCreateState();
        invalidateCreatePreview();
      });
    }
    if (addConversationSpeakerButton instanceof HTMLButtonElement) {
      addConversationSpeakerButton.addEventListener("click", addConversationSpeakerRow);
    }
    if (conversationSpeakerList instanceof HTMLElement) {
      conversationSpeakerList.addEventListener("input", () => {
        syncCreateButtonState();
      });
      conversationSpeakerList.addEventListener("change", () => {
        syncConversationCreateState();
        syncCreateButtonState();
      });
      conversationSpeakerList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }
        const button = target.closest("[data-action='remove-conversation-speaker']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        const row = button.closest(CONVERSATION_SPEAKER_ROW_SELECTOR);
        if (!(row instanceof HTMLElement) || conversationSpeakerRows().length <= MIN_CONVERSATION_SPEAKER_ROWS) {
          return;
        }
        row.remove();
        syncConversationSpeakerRows();
        syncCreateButtonState();
      });
    }
    if (tagsInput instanceof HTMLInputElement) {
      tagsInput.addEventListener("input", () => {
        syncTagAddButtonState(tagsInput, addTagButton, state.creatingText);
      });
      tagsInput.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== ",") {
          return;
        }
        event.preventDefault();
        // Only Enter takes the suggested tag; a comma ends the tag as typed.
        addTagToEditor("create", { preferSuggestion: event.key === "Enter" });
      });
    }
    if (addTagButton instanceof HTMLButtonElement) {
      addTagButton.addEventListener("click", () => {
        addTagToEditor("create");
      });
    }
    if (tagsList instanceof HTMLElement) {
      tagsList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof HTMLElement)) {
          return;
        }
        const button = target.closest("[data-action='remove-create-tag']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        removeTagFromEditor("create", button.dataset.tagIndex);
      });
    }
    if (createPreviewList instanceof HTMLOListElement) {
      createPreviewList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }
        const button = target.closest("[data-action='merge-create-preview-line']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        applyCreatePreviewMerge(button.dataset.lineIndex);
      });
    }
  }

  // Browser form restoration (a reload or restored session) fills the text
  // field without an input event. A page back from the back/forward cache
  // kept its own state, preview and merges included, so leave that alone.
  viewport.addEventListener?.("pageshow", (event) => {
    if (!event?.persisted && String(textInput?.value || "") !== createPreviewSourceText) {
      invalidateCreatePreview();
    } else {
      syncCreateTextCharCount();
    }
  });

  return {
    applyCreatePreviewMerge,
    bindEvents,
    clearCreatePreviewDebounce,
    conversationModeEnabled,
    createFromText,
    createPreviewHasLines,
    firstAlternativeVoice,
    invalidateCreatePreview,
    prefillCreateFromSavedSpeechItem,
    previewLinesFromText,
    refreshLocalProviderStatus,
    renderCreatePreview,
    resetCreatePreview,
    resetCreateTextComposer,
    setCreateProvider,
    syncConversationCreateState,
    syncCreateButtonState,
    undoCreatePreviewMerge,
  };
}
