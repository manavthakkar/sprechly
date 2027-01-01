// Settings → Downloads: everything that runs on this computer in one place.
// Closing Settings or losing a reply does not stop the queue.
const POLL_MS = 1000;
const READY_NOTE = "Everything is ready. Local audio and translation now work without internet.";

export function createDownloadsController({
  root, api, viewport = window, translationNeeded = true, onLocalStatus = () => {}, onFinished = () => {},
} = {}) {
  const note = root.querySelector("[data-downloads-note]");
  const allButton = root.querySelector("[data-downloads-all]");
  const startNote = note.textContent;
  let shownNote = startNote;
  const queue = [];
  const errors = new Map();
  let local = null;
  let nouns = null;
  let current = "";
  let loadError = "";
  let pollTimer = 0;
  let pendingRefresh = Promise.resolve();

  // An installed Thorsten voice is kept; otherwise the server takes its default one.
  function voiceToInstall() {
    const installed = (local?.voices || []).map(entry => entry.installed && entry.voice)
      .filter(voice => voice && voice.startsWith("thorsten-"));
    return installed.includes(local?.default_voice) ? local.default_voice : installed[0] || "";
  }

  function localPart(part) {
    return {
      installed: () => Boolean(local?.downloads?.[part]),
      operation: () => (local?.operation?.active && local.operation.part === part ? local.operation : null),
      failure: () => (local?.operation?.phase === "error" && local.operation.part === part ? local.operation.error : ""),
      install: () => api.installLocalProviderVoice(voiceToInstall(), { part }),
    };
  }

  // The app uses one recognition model at a time. The small one is never needed.
  function recognitionModel(part, { needed }) {
    return {
      ...localPart(part),
      installed: () => local?.recognition?.model === part,
      stored: () => Boolean(local?.recognition?.installed.includes(part)),
      optional: () => !needed || Boolean(local?.recognition?.model),
    };
  }

  const items = {
    "supertonic-3": localPart("supertonic-3"),
    // Thorsten is never needed.
    voice: { ...localPart("voice"), optional: () => true },
    translation: { ...localPart("translation"), optional: () => !translationNeeded },
    nouns: {
      installed: () => Boolean(nouns?.installed),
      operation: () => (nouns?.operation?.active ? nouns.operation : null),
      failure: () => "",
      install: () => api.downloadGrammarDictionary(),
    },
    "parakeet-v3": recognitionModel("parakeet-v3", { needed: true }),
    "german-small": recognitionModel("german-small", { needed: false }),
  };
  const ids = Object.keys(items);
  const rows = Object.fromEntries(ids.map((id) => {
    const row = root.querySelector(`[data-download="${id}"]`);
    const progress = row.querySelector("[data-download-progress]");
    return [id, {
      button: row.querySelector("[data-download-button]"),
      badge: row.querySelector("[data-download-installed]"),
      error: row.querySelector("[data-download-error]"),
      progress,
      bar: progress.querySelector("span"),
    }];
  }));

  const operationActive = () => ids.some(id => items[id].operation());
  const isBusy = id => id === current || queue.includes(id) || Boolean(items[id].operation());
  const canStart = id => Boolean(local && nouns && !loadError) && !items[id].installed() && !isBusy(id);
  const missing = () => ids.filter(id => !items[id].installed() && !items[id].optional?.());

  function operationPercent(operation) {
    if (!String(operation?.phase || "").startsWith("downloading") || operation.percent == null) return null;
    return Math.max(0, Math.min(100, Math.round(operation.percent)));
  }

  function renderRow(id) {
    const { button, badge, error, progress, bar } = rows[id];
    const operation = items[id].operation();
    const busy = isBusy(id);
    const installed = items[id].installed() && !busy;
    const percent = operationPercent(operation);
    const message = busy ? "" : errors.get(id) || "";

    badge.hidden = !installed;
    button.hidden = installed;
    button.disabled = !canStart(id);
    if (!busy) button.textContent = message ? "Try again" : items[id].stored?.() ? "Use this one" : "Download";
    else if (!operation) button.textContent = "Waiting…";
    else if (percent !== null) button.textContent = `${percent}%`;
    else button.textContent = "Installing…";

    progress.hidden = !operation;
    progress.classList.toggle("is-indeterminate", percent === null);
    bar.style.width = percent === null ? "" : `${percent}%`;
    if (percent === null) progress.removeAttribute("aria-valuenow");
    else progress.setAttribute("aria-valuenow", String(percent));

    error.textContent = message;
    error.hidden = !message;
  }

  function render() {
    ids.forEach(renderRow);
    const ready = !missing().length && !ids.some(isBusy);
    const text = loadError || (ready ? READY_NOTE : startNote);
    // Writing the same text again would make screen readers repeat it.
    if (text !== shownNote) note.textContent = text;
    shownNote = text;
    allButton.hidden = ready;
    allButton.disabled = !missing().some(canStart);
  }

  async function load() {
    const before = local && nouns
      ? ids.map(id => ({ id, installed: items[id].installed(), active: Boolean(items[id].operation()) }))
      : [];
    try {
      [local, nouns] = await Promise.all([api.getLocalProviderStatus(), api.getGrammarStatus()]);
      loadError = "";
    } catch (error) {
      loadError = error?.message || "Could not load the downloads.";
    }
    // Another screen may have installed what failed here.
    for (const id of ids) if (items[id].installed()) errors.delete(id);
    render();
    // The first read can already include an install completed in another tab.
    if (!loadError && !local.operation?.active) onLocalStatus(local);
    for (const { id, installed, active } of before) {
      if (id === current) continue;
      if ((!installed && items[id].installed()) || (active && !items[id].operation())) onFinished(id);
    }
    if (current || operationActive()) schedulePoll();
    return !loadError;
  }

  // One at a time, so a refresh asked for after a download never gets an older answer.
  function refresh() {
    pendingRefresh = pendingRefresh.then(load);
    return pendingRefresh;
  }

  function schedulePoll() {
    if (pollTimer) return;
    pollTimer = viewport.setTimeout(() => {
      pollTimer = 0;
      void refresh();
    }, POLL_MS);
  }

  async function waitForIdle() {
    while (!await refresh() || operationActive()) {
      await new Promise(resolve => viewport.setTimeout(resolve, POLL_MS));
    }
  }

  async function install(id) {
    const item = items[id];
    let failure = "";
    try {
      await item.install();
    } catch (error) {
      failure = error?.message || "The download failed. Try again.";
    }
    // The browser can give up on a long request while the server keeps going:
    // the next download waits until the server says that nothing is running.
    await waitForIdle();
    if (!item.installed()) {
      errors.set(id, item.failure() || failure || "The download did not finish. Try again.");
    }
  }

  async function start(requested) {
    for (const id of requested.filter(canStart)) {
      errors.delete(id);
      queue.push(id);
    }
    render();
    if (current) return;
    while (queue.length) {
      const next = queue.shift();
      if (items[next].installed()) continue;
      current = next;
      render();
      if (operationActive() || loadError) await waitForIdle();
      if (!items[current].installed()) {
        schedulePoll();
        await install(current);
      }
      onFinished(current);
      current = "";
    }
    render();
  }

  for (const id of ids) rows[id].button.addEventListener("click", () => start([id]));
  allButton.addEventListener("click", () => start(missing()));

  return { refresh };
}
