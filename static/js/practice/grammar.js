function noop() {}

function supportsDialogElement(dialog) {
  return typeof HTMLDialogElement !== "undefined" && dialog instanceof HTMLDialogElement;
}

function grammarLineKey(german) {
  return String(german || "").trim().replace(/\s+/gu, " ");
}

function normalizeLookupHints(value) {
  if (!value || typeof value !== "object" || !Array.isArray(value.highlights)) {
    return { tokens: [], highlights: [] };
  }
  return {
    tokens: Array.isArray(value.tokens) ? value.tokens.map((token) => String(token || "")) : [],
    highlights: value.highlights
      .filter((highlight) => highlight && typeof highlight === "object")
      .map((highlight) => ({
        type: String(highlight.type || ""),
        token_index: Number(highlight.token_index),
        surface: String(highlight.surface || ""),
        gender: String(highlight.gender || ""),
        article: String(highlight.article || ""),
        lemma: String(highlight.lemma || ""),
      }))
      .filter((highlight) => (
        highlight.type === "noun_gender"
        && Number.isInteger(highlight.token_index)
        && ["masculine", "feminine", "neuter", "plural"].includes(highlight.gender)
      )),
  };
}

export function createPracticeGrammarController({
  state,
  refs = {},
  api,
  callbacks = {},
  preferences = {},
  root = document,
  viewport = window,
} = {}) {
  const {
    grammarLegendButton,
    practiceNounKeyButton,
    grammarLineShapesToggle,
    appInfoNounLineShapesToggle,
    grammarLegendDialog,
    appInfoDictionaryDescription,
    grammarCloseButton,
    speechGrammarToggleButton,
    transcriptList,
    grammarLegendDialogText,
    grammarDialogStatus,
    grammarDictionaryPanel,
    grammarDictionaryMeta,
    grammarDownloadProgress,
    grammarDownloadProgressBar,
    grammarDownloadButton,
    grammarReinstallButton,
    grammarExistingPanel,
    grammarMainToggleButton,
    grammarTranscriptToggleButton,
    sentenceCard,
  } = refs;

  const {
    currentLine = () => null,
    currentLines = () => [],
    pausePlaybackForGrammarDialog = noop,
    refreshTranscriptIfVisible = noop,
    setSentenceCardFromLine = noop,
  } = callbacks;

  const {
    GRAMMAR_HINTS_MAIN_STORAGE_KEY = "sprechly-grammar-hints-main",
    GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY = "sprechly-grammar-hints-transcript",
    NOUN_LINE_SHAPES_STORAGE_KEY = "sprechly-noun-line-shapes",
    persistBooleanPreference = noop,
  } = preferences;

  const colourButtons = [grammarMainToggleButton, speechGrammarToggleButton, grammarTranscriptToggleButton];
  const lineShapeButtons = [grammarLineShapesToggle, appInfoNounLineShapesToggle];
  let dialogOpener = null;
  let eventsBound = false;
  let grammarProgressTimer = 0;

  function dictionaryStatus() {
    return state.grammarDictionary?.metadata || {};
  }

  function dictionaryInstalled() {
    return Boolean(dictionaryStatus().installed);
  }

  function dictionaryOperation() {
    const operation = dictionaryStatus().operation;
    return operation && typeof operation === "object" ? operation : {};
  }

  function operationProgressPercent(operation) {
    const percent = Number(operation?.percent);
    if (Number.isFinite(percent)) {
      return Math.max(0, Math.min(100, Math.round(percent)));
    }
    const received = Number(operation?.bytes_received);
    const total = Number(operation?.bytes_total);
    if (Number.isFinite(received) && Number.isFinite(total) && total > 0) {
      return Math.max(0, Math.min(100, Math.round((received / total) * 100)));
    }
    return null;
  }

  function grammarOperationStatusText(operation, fallbackText = "") {
    if (!operation?.active) {
      return fallbackText;
    }

    const phase = String(operation.phase || "");
    const percent = operationProgressPercent(operation);
    if (phase === "downloading") {
      return percent === null ? "Downloading noun list…" : `Downloading noun list… ${percent}%`;
    }
    if (phase === "preparing") {
      return "Preparing article hints…";
    }
    if (phase === "finishing" || phase === "installing") {
      return "Finishing setup…";
    }
    return fallbackText || "Setting up noun list…";
  }

  function setGrammarStatus(text, { error = false } = {}) {
    state.grammarDictionary.status = String(text || "").trim();
    state.grammarDictionary.error = error && Boolean(state.grammarDictionary.status);
  }

  function resetGrammarDictionaryState({ invalidatePending = false } = {}) {
    if (invalidatePending) {
      state.grammarHintPendingKeys.clear();
      if (!state.grammarDictionary.downloading && !dictionaryOperation().active) {
        setGrammarStatus("");
      }
      return;
    }

    stopGrammarProgressPolling();
    setGrammarStatus("");
    state.grammarDictionary.loading = false;
    state.grammarDictionary.downloading = false;
    state.grammarDictionary.requestId += 1;
    state.grammarHintPendingKeys.clear();
  }

  function stopGrammarProgressPolling() {
    if (!grammarProgressTimer) {
      return;
    }
    viewport.clearTimeout(grammarProgressTimer);
    grammarProgressTimer = 0;
  }

  function scheduleGrammarProgressPolling(requestId, fallbackText) {
    stopGrammarProgressPolling();
    if (!api?.getGrammarStatus || !viewport.setTimeout) {
      return;
    }

    grammarProgressTimer = viewport.setTimeout(async () => {
      grammarProgressTimer = 0;
      if (requestId !== state.grammarDictionary.requestId || !state.grammarDictionary.downloading) {
        return;
      }

      try {
        const status = await api.getGrammarStatus();
        if (requestId !== state.grammarDictionary.requestId) {
          return;
        }
        state.grammarDictionary.metadata = status || state.grammarDictionary.metadata;
        setGrammarStatus(grammarOperationStatusText(status?.operation, fallbackText));
        renderGrammarLegendDialog();
      } catch (_error) {
        if (requestId === state.grammarDictionary.requestId) {
          setGrammarStatus(fallbackText);
          renderGrammarLegendDialog();
        }
      }

      if (requestId === state.grammarDictionary.requestId && state.grammarDictionary.downloading) {
        scheduleGrammarProgressPolling(requestId, fallbackText);
      }
    }, 500);
  }

  function lineGrammarKey(line) {
    return grammarLineKey(line?.german);
  }

  function grammarHintsForLine(line) {
    const key = lineGrammarKey(line);
    if (!key) {
      return null;
    }
    return state.grammarHintCache.get(key) || null;
  }

  function lineHasGrammarHints(line) {
    return Boolean(grammarHintsForLine(line)?.highlights?.length);
  }

  function currentItemHasGrammarHints() {
    return currentLines().some((line) => lineHasGrammarHints(line));
  }

  async function refreshGrammarStatus({ silent = false } = {}) {
    if (!api?.getGrammarStatus) {
      return;
    }
    const requestId = state.grammarDictionary.requestId + 1;
    state.grammarDictionary.requestId = requestId;
    state.grammarDictionary.loading = true;
    if (!silent) {
      setGrammarStatus("");
      renderGrammarLegendDialog();
    }

    try {
      const status = await api.getGrammarStatus();
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      state.grammarDictionary.metadata = status || {};
      if (!silent && status?.operation?.active) {
        setGrammarStatus(grammarOperationStatusText(status.operation));
      }
    } catch (error) {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      if (!silent) {
        setGrammarStatus(error?.message || "Could not load the noun list status.", { error: true });
      }
    } finally {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      state.grammarDictionary.loading = false;
      renderGrammarLegendDialog();
      if (dictionaryInstalled()) {
        void lookupGrammarHintsForLines(currentLines());
      }
    }
  }

  async function installGrammarDictionary({ reinstall = false } = {}) {
    const action = reinstall ? api?.reinstallGrammarDictionary : api?.downloadGrammarDictionary;
    if (!action || state.grammarDictionary.downloading) {
      return;
    }

    const requestId = state.grammarDictionary.requestId + 1;
    state.grammarDictionary.requestId = requestId;
    // The new ID cancels any status request, so that request can no longer clear this.
    state.grammarDictionary.loading = false;
    state.grammarDictionary.downloading = true;
    const fallbackText = reinstall ? "Reinstalling noun list…" : "Downloading noun list…";
    setGrammarStatus(fallbackText);
    renderGrammarLegendDialog();
    scheduleGrammarProgressPolling(requestId, fallbackText);

    try {
      const status = await action();
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      state.grammarDictionary.metadata = status || {};
      state.grammarHintCache.clear();
      state.grammarHintPendingKeys.clear();
      setGrammarStatus(reinstall ? "Noun list reinstalled." : "Noun list downloaded.");
      void lookupGrammarHintsForLines(currentLines(), { force: true });
    } catch (error) {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      // The server may have removed the old index before failing: reload its real status below.
      state.grammarDictionary.metadata = null;
      setGrammarStatus(error?.message || "Could not download the noun list.", { error: true });
    } finally {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      stopGrammarProgressPolling();
      state.grammarDictionary.requestId += 1;
      state.grammarDictionary.downloading = false;
      renderGrammarLegendDialog();
      if (!state.grammarDictionary.metadata) {
        void refreshGrammarStatus({ silent: true });
      }
    }
  }

  async function lookupGrammarHintsForLines(lines = currentLines(), { force = false } = {}) {
    if (!dictionaryInstalled() || !api?.lookupGrammarHints || !Array.isArray(lines) || !lines.length) {
      return;
    }

    const requested = [];
    for (const line of lines) {
      const key = lineGrammarKey(line);
      if (!key || (!force && (state.grammarHintCache.has(key) || state.grammarHintPendingKeys.has(key)))) {
        continue;
      }
      state.grammarHintPendingKeys.add(key);
      requested.push({
        id: Number(line?.id) || requested.length + 1,
        german: String(line?.german || "").trim(),
        key,
      });
    }
    if (!requested.length) {
      return;
    }

    try {
      const payload = await api.lookupGrammarHints({
        lines: requested.map((line) => ({ id: line.id, german: line.german })),
      });
      const keyById = new Map(requested.map((line) => [line.id, line.key]));
      for (const line of payload?.lines || []) {
        const key = keyById.get(Number(line?.id));
        if (!key) {
          continue;
        }
        state.grammarHintCache.set(key, normalizeLookupHints(line.hints));
      }
    } catch (_error) {
      for (const line of requested) {
        state.grammarHintCache.set(line.key, { tokens: [], highlights: [] });
      }
    } finally {
      for (const line of requested) {
        state.grammarHintPendingKeys.delete(line.key);
      }
      const line = currentLine();
      if (line && !(sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"))) {
        setSentenceCardFromLine(line, false, { preserveVocabHelp: true });
      }
      refreshTranscriptIfVisible({ suppressActiveLineScroll: true });
      renderGrammarLegendDialog();
    }
  }

  function supportsGrammarLegendDialogElement() {
    return supportsDialogElement(grammarLegendDialog);
  }

  function renderGrammarControls() {
    const installed = dictionaryInstalled();
    const busy = state.grammarDictionary.loading
      || state.grammarDictionary.downloading
      || Boolean(dictionaryOperation().active);
    const hintsAvailable = currentItemHasGrammarHints();
    // Keep word nodes in place so changing colours never restarts highlighting or scrolls the text.
    sentenceCard.classList.toggle("noun-colours-off", !state.showGrammarHintsMain);
    transcriptList.classList.toggle("noun-colours-off", !state.showGrammarHintsTranscript);
    for (const element of [sentenceCard, transcriptList, grammarLegendDialog]) {
      element.classList.toggle("noun-lines-plain", !state.nounLineShapes);
    }
    for (const button of lineShapeButtons) {
      button.textContent = state.nounLineShapes ? "On" : "Off";
      button.setAttribute("aria-pressed", String(state.nounLineShapes));
    }
    for (const button of colourButtons) {
      const transcript = button === grammarTranscriptToggleButton;
      const on = installed && (transcript ? state.showGrammarHintsTranscript : state.showGrammarHintsMain);
      button.textContent = on ? "On" : "Off";
      button.setAttribute("aria-pressed", String(on));
      button.disabled = installed ? !hintsAvailable : busy;
      button.title = !installed ? "Download the noun list to enable colours."
        : hintsAvailable ? "Underline nouns by gender and mark plurals."
        : "No noun hints available for this text.";
    }

    if (grammarDownloadButton instanceof HTMLButtonElement) {
      grammarDownloadButton.hidden = installed;
      grammarDownloadButton.disabled = busy;
      grammarDownloadButton.textContent = state.grammarDictionary.downloading && !installed ? "Downloading…" : "Download noun list";
    }
    if (grammarReinstallButton instanceof HTMLButtonElement) {
      grammarReinstallButton.hidden = !installed;
      grammarReinstallButton.disabled = busy;
      grammarReinstallButton.textContent = state.grammarDictionary.downloading && installed ? "Reinstalling…" : "Reinstall noun list";
    }
  }

  function renderGrammarDownloadProgress() {
    if (!(grammarDownloadProgress instanceof HTMLElement)) {
      return;
    }
    const operation = dictionaryOperation();
    const visible = state.grammarDictionary.downloading || Boolean(operation.active);
    const percent = operationProgressPercent(operation);

    grammarDownloadProgress.hidden = !visible;
    grammarDownloadProgress.setAttribute("aria-hidden", visible ? "false" : "true");
    grammarDownloadProgress.classList.toggle("is-indeterminate", visible && percent === null);
    if (visible) {
      grammarDownloadProgress.setAttribute("role", "progressbar");
      if (percent === null) {
        grammarDownloadProgress.removeAttribute("aria-valuenow");
      } else {
        grammarDownloadProgress.setAttribute("aria-valuemin", "0");
        grammarDownloadProgress.setAttribute("aria-valuemax", "100");
        grammarDownloadProgress.setAttribute("aria-valuenow", String(percent));
      }
    } else {
      grammarDownloadProgress.removeAttribute("role");
      grammarDownloadProgress.removeAttribute("aria-valuenow");
    }

    if (grammarDownloadProgressBar instanceof HTMLElement) {
      grammarDownloadProgressBar.style.width = visible && percent !== null ? `${percent}%` : "";
    }
  }

  function renderGrammarLegendDialog() {
    const installed = dictionaryInstalled();
    grammarLegendButton.disabled = false;
    grammarLegendButton.textContent = installed ? "Manage" : "Download";
    grammarLegendButton.setAttribute("aria-label", installed ? "Manage noun genders" : "Download noun list");
    appInfoDictionaryDescription.textContent = installed
      ? "View the colour key for der, die and das or reinstall the noun list."
      : "Download the noun list to colour nouns by gender in Practice.";
    grammarDictionaryMeta.textContent = installed ? "Installed" : "One-time download";
    grammarDictionaryMeta.classList.toggle("is-installed", installed);
    grammarLegendDialogText.textContent = installed
      ? "Underlines show gender or plural. In “vor dem Haus”, the line under Haus still means it’s neuter (das Haus)."
      : "Download the noun list to underline nouns by gender in Practice. Your text stays on this device.";
    grammarDictionaryPanel.hidden = installed;
    renderGrammarDownloadProgress();
    if (grammarExistingPanel instanceof HTMLElement) {
      grammarExistingPanel.hidden = !installed;
    }
    if (grammarDialogStatus instanceof HTMLElement) {
      const status = String(state.grammarDictionary.status || "").trim();
      grammarDialogStatus.textContent = status;
      grammarDialogStatus.hidden = !status;
      grammarDialogStatus.classList.toggle("is-success", Boolean(status) && !state.grammarDictionary.error);
    }
    renderGrammarControls();
  }

  function closeGrammarLegendDialog({ restoreFocus = true } = {}) {
    if (supportsGrammarLegendDialogElement() && grammarLegendDialog.open) {
      grammarLegendDialog.close();
    }
    if (!state.grammarDictionary.downloading) {
      setGrammarStatus("");
    }
    const opener = dialogOpener;
    dialogOpener = null;
    if (restoreFocus && opener && root.contains(opener)) {
      opener.focus();
    }
  }

  function openGrammarLegendDialog(opener) {
    if (!supportsGrammarLegendDialogElement()) {
      viewport.alert(appInfoDictionaryDescription.textContent);
      return;
    }
    dialogOpener = opener;
    renderGrammarLegendDialog();
    if (!grammarLegendDialog.open) {
      grammarLegendDialog.showModal();
    }
    if ((!state.grammarDictionary.metadata || dictionaryOperation().active)
      && !state.grammarDictionary.loading && !state.grammarDictionary.downloading) {
      void refreshGrammarStatus();
    }
  }

  async function openPracticeNounKey(button) {
    await pausePlaybackForGrammarDialog();
    openGrammarLegendDialog(button);
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (supportsGrammarLegendDialogElement()) {
      grammarLegendDialog.addEventListener("cancel", (event) => {
        event.preventDefault();
        closeGrammarLegendDialog();
      });
      grammarLegendDialog.addEventListener("click", (event) => {
        if (event.target === grammarLegendDialog) {
          closeGrammarLegendDialog();
        }
      });
    }
    grammarCloseButton.addEventListener("click", () => closeGrammarLegendDialog());
    grammarLegendButton.addEventListener("click", () => openGrammarLegendDialog(grammarLegendButton));
    practiceNounKeyButton.addEventListener("click", () => openPracticeNounKey(practiceNounKeyButton));
    if (grammarDownloadButton instanceof HTMLButtonElement) {
      grammarDownloadButton.addEventListener("click", async () => {
        await installGrammarDictionary();
      });
    }
    if (grammarReinstallButton instanceof HTMLButtonElement) {
      grammarReinstallButton.addEventListener("click", async () => {
        await installGrammarDictionary({ reinstall: true });
      });
    }
    for (const button of lineShapeButtons) {
      button.addEventListener("click", () => {
        state.nounLineShapes = !state.nounLineShapes;
        persistBooleanPreference(NOUN_LINE_SHAPES_STORAGE_KEY, state.nounLineShapes);
        renderGrammarControls();
      });
    }
    for (const button of colourButtons) {
      button.addEventListener("click", async () => {
        // Status unknown (startup fetch failed): ask again before offering a download.
        if (!state.grammarDictionary.metadata) {
          await refreshGrammarStatus({ silent: true });
        }
        if (!dictionaryInstalled()) {
          return openPracticeNounKey(button);
        }
        if (button === grammarTranscriptToggleButton) {
          state.showGrammarHintsTranscript = !state.showGrammarHintsTranscript;
          persistBooleanPreference(GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY, state.showGrammarHintsTranscript);
        } else {
          state.showGrammarHintsMain = !state.showGrammarHintsMain;
          persistBooleanPreference(GRAMMAR_HINTS_MAIN_STORAGE_KEY, state.showGrammarHintsMain);
        }
        renderGrammarControls();
        const transcript = button === grammarTranscriptToggleButton;
        const target = transcript ? transcriptList : sentenceCard;
        const enabled = transcript ? state.showGrammarHintsTranscript : state.showGrammarHintsMain;
        target.classList.toggle("draw-nouns", enabled);
        if (enabled) viewport.setTimeout(() => target.classList.toggle("draw-nouns", false), 350);
      });
    }
  }

  return {
    bindEvents,
    closeGrammarLegendDialog,
    currentItemHasGrammarHints,
    grammarHintsForLine,
    lineHasGrammarHints,
    lookupGrammarHintsForLines,
    refreshGrammarStatus,
    renderGrammarControls,
    renderGrammarLegendDialog,
    resetGrammarDictionaryState,
    setGrammarDictionaryStatus: setGrammarStatus,
  };
}
