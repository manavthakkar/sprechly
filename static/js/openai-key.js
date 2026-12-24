// Whether this page may request paid OpenAI speech.
export function openAiSpeechAvailable(serverStatus) {
  return Boolean(serverStatus?.api_key_present && !serverStatus.api_key_rejected
    && serverStatus.local_app_request !== false);
}

const OPENAI = { name: "OpenAI", env: "OPENAI_API_KEY", prefix: "api_key", noKey: "No key set. Also needed for OpenAI TTS voices." };
export const ANTHROPIC = { name: "Anthropic", env: "ANTHROPIC_API_KEY", prefix: "anthropic_key", noKey: "No key set. For AI features only, not voices." };

// The server keeps the key and remembers the AI text opt-in for that key.
export function createOpenAiKeyController({ refs, api, provider = OPENAI, onChange = () => {} }) {
  const { name, env, prefix, noKey } = provider;
  const { status, form, input, saveButton, removeButton, replaceButton, textToggle, textDescription, envDetails, message, card } = refs;
  let serverStatus = null;
  let busy = false;
  let replacing = false;
  // An older status read cannot undo a settings change.
  let generation = 0;

  function showMessage(text, { error = false } = {}) {
    if (!(message instanceof HTMLElement)) return;
    message.textContent = text;
    message.hidden = !text;
    message.classList.toggle("is-success", !error);
  }

  function statusText(source, rejected, hint) {
    const ending = hint ? ` (ends in ${hint})` : "";
    if (!source) return noKey;
    if (rejected && source === "environment") {
      return `${name} rejected the key from ${env}${ending}. Set a new one and restart Sprechly.`;
    }
    if (rejected) return `${name} rejected this key${ending}. Paste a new one.`;
    return `${source === "saved" ? "Key saved" : "Key found"}${ending}`;
  }

  function render(nextStatus = serverStatus) {
    serverStatus = nextStatus;
    if (!(status instanceof HTMLElement)) return;
    const known = Boolean(serverStatus) && !serverStatus.unreachable;
    const source = known ? serverStatus[`${prefix}_source`] || (serverStatus[`${prefix}_present`] ? "environment" : "") : "";
    const rejected = Boolean(source && serverStatus[`${prefix}_rejected`]);
    // Only the local app may change the key, and an environment key wins over a saved one.
    const editable = known && serverStatus.local_app_request !== false && source !== "environment";
    if (!source || rejected) replacing = false;
    status.hidden = !known;
    // The switch and model matter only once there is a key.
    if (card instanceof HTMLElement) card.classList.toggle("has-key", Boolean(source));
    status.classList.toggle("is-ready", Boolean(source) && !rejected);
    status.classList.toggle("is-error", rejected);
    status.textContent = statusText(source, rejected, serverStatus?.[`${prefix}_hint`] || "");
    if (form instanceof HTMLElement) form.hidden = !editable || (source === "saved" && !rejected && !replacing);
    if (replaceButton instanceof HTMLElement) {
      replaceButton.hidden = !editable || source !== "saved" || rejected || replacing;
    }
    if (removeButton instanceof HTMLElement) removeButton.hidden = !editable || source !== "saved";
    if (textToggle instanceof HTMLButtonElement) {
      const enabled = Boolean(source && serverStatus[`${prefix}_text_enabled`]);
      textToggle.textContent = enabled ? "On" : "Off";
      textToggle.setAttribute("aria-pressed", String(enabled));
      textToggle.disabled = busy || !source || !serverStatus.local_app_request || (rejected && !enabled);
    }
    if (textDescription instanceof HTMLElement) {
      textDescription.textContent = serverStatus?.chatgpt_connected
        ? "Not used while ChatGPT is connected."
        : `${name} bills each request. Only one API key can be on.`;
    }
    if (envDetails instanceof HTMLDetailsElement && rejected && source === "environment") envDetails.open = true;
    for (const control of [saveButton, removeButton, replaceButton, input]) {
      if (control instanceof HTMLButtonElement || control instanceof HTMLInputElement) control.disabled = busy;
    }
  }

  // A rejection or a change in another tab can affect either key.
  async function refresh() {
    if (!serverStatus || serverStatus.unreachable || busy) return;
    const started = ++generation;
    const previous = serverStatus;
    try {
      const keyStatus = await api.getOpenAiKeyStatus();
      if (started !== generation || busy || previous !== serverStatus) return;
      const changed = Object.entries(keyStatus).some(([field, value]) => serverStatus[field] !== value);
      render({ ...serverStatus, ...keyStatus });
      if (changed) await onChange();
    } catch (_error) {
      // Keep the last known status; the next open tries again.
    }
  }

  async function run(request, pendingText = "", keepDraft = false) {
    if (busy) return;
    busy = true;
    generation += 1;
    showMessage(pendingText);
    render();
    try {
      const keyStatus = await request();
      if (!keepDraft) {
        if (input instanceof HTMLInputElement) input.value = "";
        replacing = false;
      }
      showMessage("");
      render({ ...serverStatus, ...keyStatus });
      await onChange();
    } catch (error) {
      showMessage(error?.message || `Could not update the ${name} API key.`, { error: true });
    } finally {
      busy = false;
      render();
    }
  }

  function bindEvents() {
    textToggle?.addEventListener("click", () => {
      const enabled = !serverStatus[`${prefix}_text_enabled`];
      void run(() => api.setOpenAiKeyTextEnabled(enabled), "Saving your choice…", true);
    });
    form?.addEventListener("submit", event => {
      event.preventDefault();
      const key = input instanceof HTMLInputElement ? input.value.trim() : "";
      if (!key) {
        showMessage(`Paste an ${name} API key.`, { error: true });
        input?.focus();
        return;
      }
      void run(() => api.saveOpenAiKey(key), `Checking the key with ${name}…`);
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

// What the three AI option tiles show, and one line on which of them is in use.
export function aiOptions(serverStatus) {
  const inUse = !serverStatus?.ai_ready ? ""
    : { api_key: "openai", anthropic_key: "anthropic" }[serverStatus.ai_provider] || "chatgpt";
  const keyState = prefix => serverStatus?.[`${prefix}_rejected`] ? "Key rejected"
    : serverStatus?.[`${prefix}_present`] ? "Key saved" : "Not set up";
  const states = {
    chatgpt: serverStatus?.chatgpt_connected ? "Needs attention" : "Not connected",
    openai: keyState("api_key"),
    anthropic: keyState("anthropic_key"),
  };
  if (inUse) states[inUse] = "In use";
  const note = {
    chatgpt: "Using your ChatGPT plan. Your API keys are not used for AI features.",
    openai: "Using your OpenAI API key. If you connect ChatGPT, it is used instead.",
    anthropic: "Using your Anthropic API key. If you connect ChatGPT, it is used instead.",
  }[inUse] || (serverStatus?.chatgpt_connected
    ? "ChatGPT needs your attention. API keys are used only after you disconnect it."
    : "For meanings, texts, translation and feedback. You need only one of these.");
  return { inUse, states, note };
}

// The Claude models the key may use. "" is automatic: the newest Sonnet.
export function createClaudeModelSetting({ select, description, api, onError = () => {} }) {
  let loadedFor = null;
  let request = 0;

  function show({ models = [], model = "", active_model: active = "" } = {}) {
    const nameOf = id => models.find(item => item.id === id)?.name || id;
    // A key without model-list permission can still use or clear a saved choice.
    const choices = !models.length && model && active ? [{ id: active, name: active }] : models;
    const automatic = !model && active ? `Automatic (${nameOf(active).replace("Claude ", "")})` : "Automatic";
    select.replaceChildren(...[{ id: "", name: automatic }, ...choices].map(item => new Option(item.name, item.id)));
    select.value = model ? active : "";
    if (!models.length && active) {
      description.textContent = `Anthropic didn’t list models. Using ${active}.`;
      return;
    }
    description.textContent = model && model !== active
      ? `${model} is no longer available, so Sprechly uses ${nameOf(active)}.`
      : "Automatic uses the newest Sonnet.";
  }

  async function load(send) {
    const started = ++request;
    select.disabled = true;
    try {
      await send();
      const result = await api.getClaudeModels();
      if (started !== request) return;
      show(result);
      select.disabled = false;
    } catch (error) {
      if (started !== request) return;
      description.textContent = error?.message || "Could not load the Claude models.";
      void onError();
    }
  }

  // Reads the list again when Settings opens or the key changes.
  function render(status, { reload = false } = {}) {
    if (!(select instanceof HTMLSelectElement)) return;
    const usable = status?.anthropic_key_present && !status.anthropic_key_rejected && status.local_app_request;
    const key = usable ? `${status.anthropic_key_source} ${status.anthropic_key_hint}` : "";
    if (key === loadedFor && !(reload && key)) return;
    loadedFor = key;
    if (key) {
      void load(async () => {});
      return;
    }
    request += 1;
    show();
    select.disabled = true;
  }

  select?.addEventListener("change", () => {
    const model = select.value;
    void load(() => api.setClaudeModel(model));
  });

  return { render };
}
