// The OpenAI API key on the OpenAI TTS card in Settings. The server keeps the
// key; the page only learns whether one is set, where from, whether OpenAI
// turned it down, and its last characters.
export function createOpenAiKeyController({ refs, api, onChange = () => {}, onStatus = () => {} }) {
  const { status, form, input, saveButton, removeButton, replaceButton, envDetails, message } = refs;
  let serverStatus = null;
  let busy = false;
  let replacing = false;
  // Bumped by every save or remove, so an older status read cannot undo it.
  let generation = 0;

  function showMessage(text, { error = false } = {}) {
    if (!(message instanceof HTMLElement)) return;
    message.textContent = text;
    message.hidden = !text;
    message.classList.toggle("is-success", !error);
  }

  function statusText(source, rejected, hint) {
    const ending = hint ? ` (ends in ${hint})` : "";
    if (!source) return "No key set, so OpenAI TTS is off";
    if (rejected && source === "environment") {
      return `OpenAI rejected the key from OPENAI_API_KEY${ending}. Set a new one and restart Sprechly.`;
    }
    if (rejected) return `OpenAI rejected this key${ending}. Paste a new one.`;
    return `${source === "saved" ? "Key saved" : "Key found"}${ending}`;
  }

  function render(nextStatus = serverStatus) {
    serverStatus = nextStatus;
    if (!(status instanceof HTMLElement)) return;
    const known = Boolean(serverStatus) && !serverStatus.unreachable;
    const source = known ? serverStatus.api_key_source || (serverStatus.api_key_present ? "environment" : "") : "";
    const rejected = Boolean(source && serverStatus.api_key_rejected);
    // Only the local app may change the key, and an environment key wins over a saved one.
    const editable = known && serverStatus.local_app_request !== false && source !== "environment";
    if (!source || rejected) replacing = false;
    status.hidden = !known;
    status.classList.toggle("is-ready", Boolean(source) && !rejected);
    status.classList.toggle("is-error", rejected);
    status.textContent = statusText(source, rejected, serverStatus?.api_key_hint || "");
    if (form instanceof HTMLElement) form.hidden = !editable || (source === "saved" && !rejected && !replacing);
    if (replaceButton instanceof HTMLElement) {
      replaceButton.hidden = !editable || source !== "saved" || rejected || replacing;
    }
    if (removeButton instanceof HTMLElement) removeButton.hidden = !editable || source !== "saved";
    if (envDetails instanceof HTMLDetailsElement && rejected && source === "environment") envDetails.open = true;
    for (const control of [saveButton, removeButton, replaceButton, input]) {
      if (control instanceof HTMLButtonElement || control instanceof HTMLInputElement) control.disabled = busy;
    }
  }

  // OpenAI may have turned the key down since the app status loaded.
  async function refresh() {
    if (!serverStatus || serverStatus.unreachable || busy) return;
    const started = generation;
    try {
      const keyStatus = await api.getOpenAiKeyStatus();
      if (started !== generation || busy) return;
      onStatus(keyStatus);
      render({ ...serverStatus, ...keyStatus });
    } catch (_error) {
      // Keep the last known status; the next open tries again.
    }
  }

  async function run(request, pendingText = "") {
    if (busy) return;
    busy = true;
    generation += 1;
    showMessage(pendingText);
    render();
    try {
      const keyStatus = await request();
      if (input instanceof HTMLInputElement) input.value = "";
      replacing = false;
      showMessage("");
      render({ ...serverStatus, ...keyStatus });
      await onChange();
    } catch (error) {
      showMessage(error?.message || "Could not update the OpenAI API key.", { error: true });
    } finally {
      busy = false;
      render();
    }
  }

  function bindEvents() {
    form?.addEventListener("submit", event => {
      event.preventDefault();
      const key = input instanceof HTMLInputElement ? input.value.trim() : "";
      if (!key) {
        showMessage("Paste an OpenAI API key.", { error: true });
        input?.focus();
        return;
      }
      void run(() => api.saveOpenAiKey(key), "Checking the key with OpenAI…");
    });
    replaceButton?.addEventListener("click", () => {
      replacing = true;
      showMessage("");
      render();
      input?.focus();
    });
    removeButton?.addEventListener("click", () => {
      void run(() => api.removeOpenAiKey());
    });
  }

  return { bindEvents, refresh, render };
}
