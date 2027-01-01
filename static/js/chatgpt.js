// Where user-facing messages send people to connect ChatGPT or pick a model.
export const SETTINGS_LOCATION = "Sprechly settings";

// The company that bills AI text to the learner's key, or "" when the ChatGPT plan is used.
export function keyBiller(provider) {
  return { api_key: "OpenAI", anthropic_key: "Anthropic" }[provider] || "";
}

export function aiUsageText(provider) {
  return keyBiller(provider)
    ? `${keyBiller(provider)} bills each request to your API key.`
    : "This counts toward your ChatGPT plan’s usage limits.";
}

export const AI_SETUP = `Connect ChatGPT or allow your API key for AI features in ${SETTINGS_LOCATION}`;
export const ASK_AI_UNAVAILABLE_MESSAGE = `${AI_SETUP} to use Ask AI.`;

const linkedTexts = new WeakMap();

// Shows a message, making its "Sprechly settings" a link that opens Settings on
// the AI & voice tab (app.js handles [data-settings-open] outside Settings).
// An unchanged message is left alone, so a focused link stays in place.
export function setTextWithSettingsLink(element, text) {
  const value = String(text ?? "");
  const at = value.indexOf(SETTINGS_LOCATION);
  const doc = element?.ownerDocument;
  if (at < 0 || typeof doc?.createElement !== "function" || typeof element.replaceChildren !== "function") {
    element.textContent = value;
    return;
  }
  if (linkedTexts.get(element) === value && element.querySelector?.(".settings-link")) {
    return;
  }
  const link = doc.createElement("button");
  link.type = "button";
  link.className = "settings-link";
  link.dataset.settingsOpen = "ai";
  link.textContent = SETTINGS_LOCATION;
  element.replaceChildren(value.slice(0, at), link, value.slice(at + SETTINGS_LOCATION.length));
  linkedTexts.set(element, value);
}

export function createChatGPTController({
  refs = {}, api, modelMenu, onConnectionChanged = async () => {}, appConnection = () => null, viewport = window,
} = {}) {
  const {
    chatgptStatus, chatgptConnectButton, chatgptDisconnectButton,
    chatgptModelField, chatgptModelSelect, chatgptRefreshModelsButton,
    // Optional: the redesigned Settings dialog's connection summary.
    chatgptSettings, chatgptAccountLabel, chatgptSummary, chatgptSummaryTitle, chatgptSummaryDetail, appInfoAiTabDot,
  } = refs;
  let connection = null;
  let busy = false;
  let timer = null;
  let polling = false;
  let message = "";
  let refreshingModels = false;
  let noticeTimer = null;
  const welcomedAccounts = new Set();
  // A welcome waiting for Settings to be open, so it is seen before it counts.
  let pendingWelcomeKey = "";

  // True when the app's loaded status (appConnection: { connected, ready },
  // or null if not loaded) disagrees with this ChatGPT status.
  function appStatusIsStale(value) {
    const app = appConnection();
    return !app || Boolean(app.connected) !== Boolean(value?.connected)
      || Boolean(app.ready) !== Boolean(value?.ready);
  }

  function syncOptions(select, options) {
    const current = Array.from(select.options);
    if (current.length === options.length && current.every((option, index) => (
      option.value === options[index].value && option.text === options[index].text
    ))) return;
    select.replaceChildren();
    for (const option of options) select.add(new Option(option.text, option.value));
  }

  // One of: ready, pending, attention (signed in without plan access),
  // disconnected. Until this controller's first status arrives, the app's own
  // status is used. Worked out once per render so every part agrees.
  function connectionState() {
    if (!connection) {
      const app = appConnection();
      if (app?.ready) return "ready";
      return app?.connected ? "attention" : "disconnected";
    }
    if (connection.ready) return "ready";
    if (polling) return "pending";
    return connection.connected ? "attention" : "disconnected";
  }

  // One account at a time: to use another one, disconnect and sign in again.
  function connectLabel(state) {
    if (polling) return "Restart sign-in";
    return state === "attention" ? "Allow plan access" : "Continue with ChatGPT";
  }

  function statusText(state) {
    if (state === "ready") {
      return polling
        ? "Connected. Your current ChatGPT account is ready while another sign-in is pending."
        : "Connected. AI requests use your ChatGPT plan.";
    }
    if (state === "pending") return "Finish signing in in the ChatGPT window. Closed it? Cancel sign-in or restart.";
    if (state === "attention") {
      return "Signed in without plan access. Choose Allow plan access and turn on ‘Use your ChatGPT plan’ to enable AI features.";
    }
    return "Use the paid ChatGPT plan you already have.";
  }

  function render() {
    if (!chatgptStatus) return;
    const state = connectionState();
    // Until the first status loads, the buttons cannot act on a known account.
    const loaded = Boolean(connection);
    const accounts = connection?.accounts || [];
    chatgptConnectButton.disabled = busy || !loaded;
    chatgptConnectButton.textContent = connectLabel(state);
    // Signing in again to an account that is already ready changes nothing.
    chatgptConnectButton.hidden = state === "ready" && !polling;
    chatgptDisconnectButton.hidden = !polling && state !== "ready" && state !== "attention";
    chatgptDisconnectButton.disabled = busy || !loaded;
    chatgptDisconnectButton.textContent = polling ? "Cancel sign-in" : "Disconnect";
    const models = connection?.models || [];
    chatgptModelField.hidden = !connection?.ready;
    syncOptions(chatgptModelSelect, models.map(model => ({ text: model.display_name, value: model.slug })));
    const selectedModel = models.some(model => model.slug === connection?.model)
      ? connection.model : models[0]?.slug || "";
    if (chatgptModelSelect.value !== selectedModel) {
      chatgptModelSelect.value = selectedModel;
      modelMenu?.sync();
    }
    chatgptModelSelect.disabled = busy || !connection?.ready || models.length === 0;
    chatgptRefreshModelsButton.disabled = busy || refreshingModels || !connection?.ready;
    chatgptRefreshModelsButton.dataset.busy = refreshingModels ? "true" : "false";
    chatgptStatus.textContent = message || connection?.error || statusText(state);
    renderSummary(state, accounts, models, selectedModel);
  }

  function renderSummary(state, accounts, models, selectedModel) {
    // Without ChatGPT, an API key may be doing the work: say so instead of asking to connect.
    const key = state === "disconnected" ? keyBiller(appConnection()?.provider) : "";
    const [title, detail] = key ? [`${key} API key`, "In use for AI features"] : {
      ready: ["ChatGPT connected", models.find(model => model.slug === selectedModel)?.display_name || "Your ChatGPT plan"],
      pending: ["Signing in…", "Finish in the ChatGPT window"],
      attention: ["ChatGPT needs plan access", "Allow it to turn on AI"],
      disconnected: ["ChatGPT not connected", "Connect to use your plan"],
    }[state];
    if (chatgptSettings) chatgptSettings.dataset.state = state;
    if (chatgptSummary) chatgptSummary.dataset.state = key ? "ready" : state;
    if (chatgptSummaryTitle) chatgptSummaryTitle.textContent = title;
    if (chatgptSummaryDetail) chatgptSummaryDetail.textContent = detail;
    if (appInfoAiTabDot) {
      appInfoAiTabDot.hidden = state === "ready" || Boolean(key);
      appInfoAiTabDot.title = title;
    }
    if (chatgptAccountLabel) {
      chatgptAccountLabel.textContent = accounts.find(account => account.id === connection?.active_account_id)?.label
        || "ChatGPT account";
    }
  }

  function stopPolling() {
    polling = false;
    if (timer !== null) viewport.clearTimeout(timer);
    timer = null;
  }

  async function loadModels({ force = false } = {}) {
    const payload = await api.getChatGPTModels({ refresh: force });
    connection = { ...connection, ...payload };
  }

  async function refresh({ forceModels = false } = {}) {
    let changed = false;
    if (!connection) render();
    try {
      connection = await api.getChatGPTStatus();
      changed = appStatusIsStale(connection);
      if (connection.pending) {
        if (!polling) {
          polling = true;
          timer = viewport.setTimeout(() => { void poll(); }, 1200);
        }
      } else {
        stopPolling();
      }
      if (connection.ready && (forceModels || !connection.models?.length)) await loadModels({ force: forceModels });
      // A notice still on its timer stays; it clears itself.
      if (noticeTimer === null) message = "";
    } catch (error) {
      message = error?.message || "Could not load the ChatGPT connection.";
    }
    // Reloading app status resets create-form state, so only do it when the
    // app's status is out of date (for example after a change in another tab).
    if (changed) await onConnectionChanged();
    showPendingWelcome();
    render();
  }

  function welcome() {
    const key = `sprechly-chatgpt-welcome-${connection.active_account_id}`;
    if (welcomedAccounts.has(key)) return;
    try {
      if (viewport.localStorage.getItem(key) === "true") {
        welcomedAccounts.add(key);
        return;
      }
    } catch (_error) {
      // Connection does not depend on browser preference storage.
    }
    pendingWelcomeKey = key;
    showPendingWelcome();
  }

  // The ChatGPT card is on screen unless its Settings dialog is closed.
  function cardVisible() {
    const dialog = chatgptStatus?.closest?.("dialog");
    return !dialog || Boolean(dialog.open);
  }

  // Shows a waiting welcome in the ChatGPT card, long enough to read, in place
  // of a browser alert. Only then is the account marked as welcomed, so
  // signing in with Settings closed keeps it for the next time they open.
  function showPendingWelcome() {
    if (!pendingWelcomeKey || !cardVisible() || !connection?.ready) return;
    const key = pendingWelcomeKey;
    pendingWelcomeKey = "";
    welcomedAccounts.add(key);
    try {
      viewport.localStorage.setItem(key, "true");
    } catch (_error) {
      // Connection does not depend on browser preference storage.
    }
    showNotice("You’re using your ChatGPT plan. Eligible AI requests in Sprechly use your plan. Manage usage in ChatGPT Settings > Usage.", 12000);
  }

  async function poll() {
    try {
      connection = await api.getChatGPTStatus();
    } catch (error) {
      // The server may still be waiting for the sign-in, so keep checking
      // (more slowly) and keep Cancel sign-in available.
      message = error?.message || "Could not check ChatGPT sign-in.";
      render();
      timer = viewport.setTimeout(() => { void poll(); }, 5000);
      return;
    }
    if (connection.pending) {
      message = "";
      render();
      timer = viewport.setTimeout(() => { void poll(); }, 1200);
      return;
    }
    // Sign-in is over: stop for good, even if a step below fails.
    stopPolling();
    message = "";
    try {
      await onConnectionChanged();
      if (connection.ready) {
        await loadModels();
        if (!connection.error) {
          welcome();
        }
      }
    } catch (error) {
      message = error?.message || "Could not load the ChatGPT models.";
    }
    render();
  }

  async function connect() {
    // Reuse the saved account's registration: Allow plan access asks it for
    // consent again, and after a disconnect the server keeps the model when
    // the same person signs in, or saves a different person as a new account.
    const accountId = connection?.active_account_id || "";
    // Open synchronously so the sign-in window is not blocked as a popup.
    const popup = viewport.open("about:blank", "_blank", "popup,width=600,height=760");
    if (!popup) {
      message = "Allow popups for Sprechly, then continue with ChatGPT again.";
      render();
      return;
    }
    busy = true;
    message = "Opening ChatGPT sign-in…";
    render();
    try {
      const result = await api.connectChatGPT(accountId);
      popup.opener = null;
      popup.location.replace(result.sign_in_url);
      stopPolling();
      polling = true;
      message = "";
      timer = viewport.setTimeout(() => { void poll(); }, 1200);
    } catch (error) {
      popup.close();
      message = error?.message || "Could not start ChatGPT sign-in.";
    } finally {
      busy = false;
      render();
    }
  }

  async function cancelSignIn() {
    busy = true;
    render();
    try {
      connection = await api.cancelChatGPTSignIn();
      // Only now is the sign-in known to be gone; on failure polling goes on.
      stopPolling();
      showNotice("Sign-in cancelled.");
    } catch (error) {
      message = error?.message || "Could not cancel ChatGPT sign-in.";
    } finally {
      busy = false;
      render();
    }
  }

  async function disconnect() {
    busy = true;
    stopPolling();
    render();
    try {
      connection = await api.disconnectChatGPT();
      message = connection.warning || "Disconnected from ChatGPT.";
      await onConnectionChanged();
    } catch (error) {
      message = error?.message || "Could not disconnect ChatGPT.";
    } finally {
      busy = false;
      render();
    }
  }

  // Shows a short-lived status message that gives way to the normal status.
  function showNotice(text, duration = 4000) {
    if (noticeTimer !== null) viewport.clearTimeout(noticeTimer);
    message = text;
    noticeTimer = viewport.setTimeout(() => {
      noticeTimer = null;
      if (message === text) {
        message = "";
        render();
      }
    }, duration);
  }

  async function refreshModels() {
    // busy also locks connect, disconnect and the model menu, so a late
    // refresh cannot overwrite what they changed.
    busy = true;
    refreshingModels = true;
    message = "Refreshing models…";
    render();
    try {
      await refresh({ forceModels: true });
    } catch (error) {
      message = error?.message || "Could not refresh the ChatGPT models.";
    } finally {
      busy = false;
      refreshingModels = false;
    }
    // A connection error stays visible instead of being replaced by success.
    if (!message && connection?.ready && !connection.error) {
      showNotice(`Models refreshed. ${connection.models?.length || 0} available.`);
    }
    render();
  }

  async function changeModel() {
    busy = true;
    const model = chatgptModelSelect.value;
    render();
    try {
      connection = await api.setChatGPTModel(model);
      showNotice("Model updated.");
    } catch (error) {
      message = error?.message || "Could not change the ChatGPT model.";
    } finally {
      busy = false;
      render();
    }
  }

  function bindEvents() {
    chatgptConnectButton?.addEventListener("click", () => { void connect(); });
    chatgptDisconnectButton?.addEventListener("click", () => { void (polling ? cancelSignIn() : disconnect()); });
    chatgptModelSelect?.addEventListener("change", () => { void changeModel(); });
    chatgptRefreshModelsButton?.addEventListener("click", () => { void refreshModels(); });
    viewport.addEventListener("pagehide", stopPolling);
  }

  return { bindEvents, refresh, render };
}
