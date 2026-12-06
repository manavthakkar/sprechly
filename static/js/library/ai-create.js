import { SETTINGS_LOCATION } from "../chatgpt.js";
import { createTextCreateProgressPoller, textCreateOperationId } from "./text-create-progress.js";

function noop() {}

function defaultNormalizeUiText(text) {
  return String(text || "").trim();
}

export const AI_TEXT_PROVIDER_LOCAL = "thorsten_libretranslate";
export const AI_TEXT_PROVIDER_OPENAI = "openai";
export const AI_TEXT_PROVIDER_NONE = "none";

const AI_TEXT_PHASE_LABELS = {
  starting: "Starting",
  writing: "Writing your text",
  translating: "Translating",
  generating_audio: "Generating audio",
  saving: "Saving",
  complete: "Complete",
  error: "Failed",
};

// How often, and for how many failed lookups in a row, to check on a create
// request whose response never arrived.
const LOST_RESPONSE_CHECK_MS = 1000;
const LOST_RESPONSE_MAX_FAILED_CHECKS = 3;

const LOCAL_APP_ONLY_MESSAGE = "Generate with AI works only when Sprechly is opened on this computer "
  + "(127.0.0.1 or localhost).";
const LOCAL_CHECK_PENDING_MESSAGE = "Checking the local voice. Try again in a moment.";
const CHOOSE_AUDIO_MESSAGE = "Choose the audio first.";
const UNVERIFIED_SAVE_MESSAGE = "Lost contact with Sprechly, so it is not clear whether the text was saved. "
  + "Check the Library before trying again.";

// Writes a German text from a description through the connected ChatGPT plan
// and saves it with local audio, OpenAI audio, or as a speech script.
export function createLibraryAiCreateController({
  state,
  refs = {},
  api,
  callbacks = {},
  viewport = window,
} = {}) {
  const {
    aiDescriptionInput,
    aiAudioLocal,
    aiAudioOpenAi,
    aiAudioNone,
    aiAudioLocalHint,
    aiAudioLocalRetryButton,
    aiAudioOpenAiHint,
    aiAudioNotice,
    startAiTextButton,
    aiTextProgress,
    aiTextProgressFill,
    aiTextProgressLabel,
    aiTextStatus,
  } = refs;

  const {
    filteredSavedLibraryItems = null,
    loadItemIntoPractice = noop,
    normalizeSavedPreviewItem = (item) => item,
    normalizeUiText = defaultNormalizeUiText,
    refreshLibrary = async () => {},
    renderSavedLibraryList = noop,
    resetSpeechPlaybackState = noop,
    setActiveTab = noop,
    setSavedPreviewItem = noop,
    setSetupView = noop,
    syncSetupViewButtons = noop,
  } = callbacks;

  const localHintText = aiAudioLocalHint?.textContent.trim() || "";
  const openAiHintText = aiAudioOpenAiHint?.textContent.trim() || "";
  const startButtonLabel = startAiTextButton?.textContent.trim() || "Generate";
  const providerInputs = [aiAudioLocal, aiAudioOpenAi, aiAudioNone];

  let eventsBound = false;
  let localStatusRequestId = 0;
  // The audio the learner picked, kept even while it is unavailable so it is
  // never swapped for another one behind their back.
  let userProvider = "";

  const PROVIDER_LABELS = {
    [AI_TEXT_PROVIDER_LOCAL]: "Local TTS",
    [AI_TEXT_PROVIDER_OPENAI]: "OpenAI TTS",
    [AI_TEXT_PROVIDER_NONE]: "No audio",
  };

  function aiState() {
    return state.aiText;
  }

  function setAiStatus(text, { error = false } = {}) {
    aiState().status = normalizeUiText(text);
    aiState().error = error && Boolean(aiState().status);
  }

  function aiReady() {
    return Boolean(state.serverStatus?.ai_ready);
  }

  // /api/status failed: the server, not the ChatGPT sign-in, is the problem.
  function serverUnreachable() {
    return Boolean(state.serverStatus?.unreachable);
  }

  // ai_ready only says the plan is connected. The generate route also
  // refuses pages that are not opened on this computer, e.g. over the LAN.
  function localAppRequest() {
    return state.serverStatus?.local_app_request !== false;
  }

  function canGenerate() {
    return !serverUnreachable() && aiReady() && localAppRequest();
  }

  // The message explaining why Generate cannot be used, if it cannot.
  function blockedReason() {
    if (serverUnreachable()) {
      return "Could not reach Sprechly. Check that it is still running, then reload the page.";
    }
    if (!localAppRequest()) {
      return LOCAL_APP_ONLY_MESSAGE;
    }
    if (!aiReady()) {
      return `Continue with ChatGPT in ${SETTINGS_LOCATION} to generate texts.`;
    }
    return "";
  }

  function openAiAvailable() {
    return Boolean(state.serverStatus?.api_key_present);
  }

  // localStatus is null while it is being checked, { checkFailed: true }
  // when the check failed, and the server's status otherwise.
  function localStatusPending() {
    return aiState().localStatus === null;
  }

  function localStatusCheckFailed() {
    return Boolean(aiState().localStatus?.checkFailed);
  }

  function localAvailable() {
    const status = aiState().localStatus;
    if (!status || status.checkFailed) {
      return false;
    }
    const voiceReady = Array.isArray(status.voices) && status.voices.some((voice) => voice?.ready);
    const translationReady = status.translation
      ? Boolean(status.translation.ready)
      : Boolean(status.libretranslate_ready);
    return voiceReady && translationReady;
  }

  function providerAvailable(provider) {
    if (provider === AI_TEXT_PROVIDER_OPENAI) {
      return openAiAvailable();
    }
    if (provider === AI_TEXT_PROVIDER_LOCAL) {
      return localAvailable();
    }
    return true;
  }

  function selectedProvider() {
    const checked = providerInputs.find((input) => input instanceof HTMLInputElement && input.checked);
    return checked ? checked.value : "";
  }

  function selectProvider(provider) {
    for (const input of providerInputs) {
      if (input instanceof HTMLInputElement) {
        input.checked = input.value === provider;
      }
    }
  }

  // Default to Local TTS when it is ready, otherwise No audio. A choice the
  // learner made is never replaced: while it is unavailable nothing is
  // selected, so Generate waits until they choose again or it comes back.
  // While the local status is unknown (still checking, or the check failed)
  // nothing is chosen for the learner, so Generate cannot quietly skip audio.
  // The choice is left alone while a request runs.
  function ensureAvailableProvider() {
    if (aiState().loading) {
      return;
    }
    if (userProvider) {
      selectProvider(providerAvailable(userProvider) ? userProvider : "");
      return;
    }
    if (localStatusPending() || localStatusCheckFailed()) {
      selectProvider("");
      return;
    }
    selectProvider(localAvailable() ? AI_TEXT_PROVIDER_LOCAL : AI_TEXT_PROVIDER_NONE);
  }

  function progressPercent() {
    const progress = aiState();
    const total = Math.max(0, Number(progress.total) || 0);
    const current = Math.max(0, Number(progress.current) || 0);
    if (!total) {
      return progress.loading ? 8 : 0;
    }
    return Math.max(8, Math.min(100, Math.round((current / total) * 100)));
  }

  function progressLabel() {
    const progress = aiState();
    const label = AI_TEXT_PHASE_LABELS[progress.phase] || "Working";
    const total = Math.max(0, Number(progress.total) || 0);
    if (total && (progress.phase === "translating" || progress.phase === "generating_audio")) {
      return `${label} ${Math.min(Number(progress.current) || 0, total)}/${total}`;
    }
    return label;
  }

  function setStartButtonLoading(loading) {
    if (!(startAiTextButton instanceof HTMLButtonElement)) {
      return;
    }
    startAiTextButton.classList.toggle("button-loading", loading);
    startAiTextButton.setAttribute("aria-busy", loading ? "true" : "false");
    startAiTextButton.textContent = loading ? "Generating" : startButtonLabel;
  }

  // Why the learner's audio choice is not selected, if it is not.
  function unavailableChoiceReason() {
    if (!userProvider || providerAvailable(userProvider)) {
      return "";
    }
    if (userProvider === AI_TEXT_PROVIDER_LOCAL && localStatusPending()) {
      return "";
    }
    return `${PROVIDER_LABELS[userProvider] || "That audio"} is not available right now. Choose the audio again.`;
  }

  function localHint() {
    if (localAvailable()) {
      return localHintText;
    }
    if (localStatusPending()) {
      return "Checking the local voice...";
    }
    if (localStatusCheckFailed()) {
      return "Could not check the local voice.";
    }
    return "Download a Thorsten voice and the translation model from the Local TTS screen first.";
  }

  function syncAiComposer() {
    const loading = aiState().loading;
    const hasDescription = Boolean(String(aiDescriptionInput?.value || "").trim());

    ensureAvailableProvider();

    if (aiDescriptionInput instanceof HTMLTextAreaElement) {
      aiDescriptionInput.disabled = loading;
    }
    if (aiAudioLocal instanceof HTMLInputElement) {
      aiAudioLocal.disabled = loading || !localAvailable();
    }
    if (aiAudioOpenAi instanceof HTMLInputElement) {
      aiAudioOpenAi.disabled = loading || !openAiAvailable();
    }
    if (aiAudioNone instanceof HTMLInputElement) {
      aiAudioNone.disabled = loading;
    }
    if (aiAudioLocalHint instanceof HTMLElement) {
      aiAudioLocalHint.textContent = localHint();
    }
    if (aiAudioLocalRetryButton instanceof HTMLButtonElement) {
      aiAudioLocalRetryButton.hidden = !localStatusCheckFailed();
      aiAudioLocalRetryButton.disabled = loading;
    }
    if (aiAudioOpenAiHint instanceof HTMLElement) {
      aiAudioOpenAiHint.textContent = openAiAvailable()
        ? openAiHintText
        : "Needs OPENAI_API_KEY, which is billed separately.";
    }
    // The hints show on hover, which touch screens lack and a disabled
    // option never gets: say why an option is unavailable where it is seen.
    if (aiAudioNotice instanceof HTMLElement) {
      // An option whose status is still being checked is not listed yet.
      const unavailable = [];
      if (!localStatusPending() && !localAvailable()) {
        unavailable.push(`Local TTS: ${localHint()}`);
      }
      if (state.serverStatus && !openAiAvailable()) {
        unavailable.push("OpenAI TTS: Needs OPENAI_API_KEY, which is billed separately.");
      }
      aiAudioNotice.textContent = unavailable.join(" ");
      aiAudioNotice.hidden = unavailable.length === 0;
    }

    let status = aiState().status;
    let statusIsError = aiState().error;
    if (!status && !loading && state.serverStatus && blockedReason()) {
      status = blockedReason();
      statusIsError = true;
    }
    if (!status && !loading && unavailableChoiceReason()) {
      status = unavailableChoiceReason();
      statusIsError = true;
    }
    if (aiTextStatus instanceof HTMLElement) {
      aiTextStatus.textContent = status;
      aiTextStatus.classList.toggle("is-error", statusIsError);
    }

    if (aiTextProgress instanceof HTMLElement) {
      aiTextProgress.hidden = !loading;
      aiTextProgress.setAttribute("aria-hidden", loading ? "false" : "true");
    }
    if (aiTextProgressFill instanceof HTMLElement) {
      aiTextProgressFill.style.width = `${progressPercent()}%`;
    }
    if (aiTextProgressLabel instanceof HTMLElement) {
      aiTextProgressLabel.textContent = loading ? progressLabel() : "";
    }

    setStartButtonLoading(loading);
    if (startAiTextButton instanceof HTMLButtonElement) {
      startAiTextButton.disabled = loading || !hasDescription || !canGenerate() || !selectedProvider();
    }
  }

  async function refreshLocalStatus() {
    localStatusRequestId += 1;
    const requestId = localStatusRequestId;
    aiState().localStatus = null;
    syncAiComposer();
    let status = { checkFailed: true };
    try {
      if (api?.getLocalProviderStatus) {
        const payload = await api.getLocalProviderStatus();
        if (payload && typeof payload === "object") {
          status = payload;
        }
      }
    } catch (_error) {
      // Leave it marked as failed: the learner can check again or choose
      // the audio by hand, but nothing defaults to a text-only item.
    }
    if (requestId === localStatusRequestId) {
      aiState().localStatus = status;
      // The check these hints were waiting for is over.
      if ([LOCAL_CHECK_PENDING_MESSAGE, CHOOSE_AUDIO_MESSAGE].includes(aiState().status)) {
        setAiStatus("");
      }
      syncAiComposer();
    }
  }

  const progressPoller = createTextCreateProgressPoller({
    api,
    viewport,
    isCurrent: (operationId) => aiState().loading && aiState().operationId === operationId,
    onProgress: (progress) => applyProgress(progress),
  });

  function applyProgress(progress) {
    const phase = String(progress?.phase || "");
    if (phase && phase !== "complete" && phase !== "error") {
      aiState().phase = phase;
      aiState().current = Math.max(0, Number(progress?.current) || 0);
      aiState().total = Math.max(0, Number(progress?.total) || 0);
      syncAiComposer();
    }
  }

  function resetProgress() {
    progressPoller.stop();
    aiState().operationId = "";
    aiState().phase = "";
    aiState().current = 0;
    aiState().total = 0;
  }

  function resetAiComposer() {
    aiState().requestId += 1;
    aiState().loading = false;
    resetProgress();
    setAiStatus("");
    if (aiDescriptionInput instanceof HTMLTextAreaElement) {
      aiDescriptionInput.value = "";
    }
    userProvider = "";
    selectProvider("");
  }

  // Opening the screen re-checks the local voice: one may have been
  // installed since, so nothing is chosen until the fresh status arrives.
  function openAiComposer() {
    resetAiComposer();
    void refreshLocalStatus();
  }

  function learnerIsWaitingInComposer() {
    return state.activeTab === "setup" && state.setupView === "ai";
  }

  // keepDraft restores the description and an audio choice the learner made,
  // so a retry asks for the same thing. The choice stays only while that
  // audio is still available.
  function finishWithStatus(text, { error = false, keepDraft = false } = {}) {
    const description = aiDescriptionInput?.value || "";
    const chosenProvider = userProvider;
    resetAiComposer();
    if (keepDraft) {
      if (aiDescriptionInput instanceof HTMLTextAreaElement) {
        aiDescriptionInput.value = description;
      }
      userProvider = chosenProvider;
    }
    setAiStatus(text, { error });
    syncAiComposer();
    syncSetupViewButtons();
  }

  // Runs while loading is still set, so no other create flow can start and
  // replace this one before the saved item opens.
  async function completeGeneration(item, provider, requestId) {
    await refreshLibrary();
    if (requestId !== aiState().requestId) {
      return;
    }
    // Opening the item replaces the practice session and stops any take in
    // progress, so only do it while the learner is still waiting here. This
    // is checked after the refresh, since the learner can leave during it.
    // Otherwise the new text just waits in the library, the library keeps
    // its search and tag, and this screen says so when the learner returns.
    if (!learnerIsWaitingInComposer()) {
      const title = String(item?.title || "").trim();
      finishWithStatus(`Saved "${title || "the new text"}" to the library.`);
      return;
    }

    state.savedLibrary.query = "";
    state.savedLibrary.tag = "";
    // A list filter such as "Texts with audio" can still hide the new item
    // (e.g. a No audio text); fall back to the unfiltered recent order.
    if (
      typeof filteredSavedLibraryItems === "function"
      && !filteredSavedLibraryItems().some((entry) => entry.slug === item.slug)
    ) {
      state.savedLibrary.sort = "recent";
    }
    state.savedLibrary.selectedSlug = item.slug;
    renderSavedLibraryList();
    const savedItem = normalizeSavedPreviewItem(item);
    setSavedPreviewItem(savedItem);
    if (provider === AI_TEXT_PROVIDER_NONE) {
      resetSpeechPlaybackState();
      loadItemIntoPractice(savedItem, { sessionType: "speech" });
    } else {
      loadItemIntoPractice(savedItem);
    }
    resetAiComposer();
    setSetupView("library");
    setActiveTab("practice");
  }

  function wait(ms) {
    return new Promise((resolve) => {
      viewport.setTimeout(resolve, ms);
    });
  }

  // The create request got no answer (e.g. the connection dropped), so the
  // server may still have saved the text. Ask its progress entry before
  // offering a retry that could save, and bill, the same text twice.
  async function settleLostResponse(operationId, requestId) {
    let failedChecks = 0;
    while (requestId === aiState().requestId) {
      await wait(LOST_RESPONSE_CHECK_MS);
      if (requestId !== aiState().requestId) {
        return;
      }
      let progress = null;
      try {
        progress = await api.getLibraryTextCreateProgress(operationId);
      } catch (_error) {
        failedChecks += 1;
        if (failedChecks >= LOST_RESPONSE_MAX_FAILED_CHECKS) {
          break;
        }
        continue;
      }
      if (requestId !== aiState().requestId) {
        return;
      }
      failedChecks = 0;
      const phase = String(progress?.phase || "");
      if (progress?.active) {
        applyProgress(progress);
        continue;
      }
      if (phase === "complete") {
        try {
          await refreshLibrary();
        } catch (_error) {
          // The status below still tells the learner where to look.
        }
        if (requestId === aiState().requestId) {
          finishWithStatus("Your text was saved to the library.");
        }
        return;
      }
      if (phase === "error") {
        finishWithStatus(progress?.error || "Could not generate the text.", { error: true, keepDraft: true });
        return;
      }
      break;
    }
    if (requestId === aiState().requestId) {
      finishWithStatus(UNVERIFIED_SAVE_MESSAGE, { error: true, keepDraft: true });
    }
  }

  async function startAiText() {
    if (aiState().loading) {
      return;
    }
    const description = String(aiDescriptionInput?.value || "").trim();
    if (!description) {
      setAiStatus("Describe the text you want first.", { error: true });
      syncAiComposer();
      return;
    }
    if (blockedReason()) {
      setAiStatus(blockedReason(), { error: true });
      syncAiComposer();
      return;
    }
    ensureAvailableProvider();
    const provider = selectedProvider();
    if (!provider) {
      setAiStatus(localStatusPending()
        ? LOCAL_CHECK_PENDING_MESSAGE
        : CHOOSE_AUDIO_MESSAGE);
      syncAiComposer();
      return;
    }

    const requestId = aiState().requestId + 1;
    const id = textCreateOperationId(viewport, "ai");
    aiState().requestId = requestId;
    aiState().loading = true;
    aiState().operationId = id;
    aiState().phase = "writing";
    aiState().current = 0;
    aiState().total = 0;
    setAiStatus("");
    syncAiComposer();
    syncSetupViewButtons();
    progressPoller.start(id);

    let item = null;
    try {
      item = await api.createLibraryFromDescription({ description, provider, progress_id: id });
    } catch (error) {
      if (requestId !== aiState().requestId) {
        return;
      }
      progressPoller.stop();
      if (error?.status) {
        // The server answered with an error, so nothing was saved: keep the
        // description so the learner can retry.
        aiState().loading = false;
        resetProgress();
        setAiStatus(error.message || "Could not generate the text.", { error: true });
        syncAiComposer();
        syncSetupViewButtons();
        return;
      }
      setAiStatus("Checking whether the text was saved...");
      syncAiComposer();
      await settleLostResponse(id, requestId);
      return;
    }
    if (requestId !== aiState().requestId) {
      return;
    }

    progressPoller.stop();
    aiState().phase = "saving";
    syncAiComposer();
    try {
      await completeGeneration(item, provider, requestId);
    } catch (error) {
      if (requestId !== aiState().requestId) {
        return;
      }
      // The text is already in the library. Clear the description so a
      // retry does not save a second copy.
      const title = String(item?.title || "").trim();
      finishWithStatus(
        `Saved "${title || "the new text"}" to the library, but could not open it: ${error?.message || error}`,
        { error: true },
      );
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (aiDescriptionInput instanceof HTMLTextAreaElement) {
      aiDescriptionInput.addEventListener("input", () => {
        if (aiState().error && aiState().status) {
          setAiStatus("");
        }
        syncAiComposer();
      });
      aiDescriptionInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
          event.preventDefault();
          void startAiText();
        }
      });
    }
    for (const input of providerInputs) {
      if (input instanceof HTMLInputElement) {
        input.addEventListener("change", () => {
          if (input.checked) {
            userProvider = input.value;
            setAiStatus("");
          }
          syncAiComposer();
        });
      }
    }
    if (aiAudioLocalRetryButton instanceof HTMLButtonElement) {
      aiAudioLocalRetryButton.addEventListener("click", (event) => {
        event.preventDefault();
        void refreshLocalStatus();
      });
    }
    if (startAiTextButton instanceof HTMLButtonElement) {
      startAiTextButton.addEventListener("click", () => {
        void startAiText();
      });
    }
  }

  return {
    bindEvents,
    openAiComposer,
    refreshLocalStatus,
    startAiText,
    syncAiComposer,
  };
}
