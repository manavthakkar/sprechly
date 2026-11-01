// Where user-facing messages send people to connect ChatGPT or pick a model.
export const SETTINGS_LOCATION = "Sprechly Settings";

export function createChatGPTController({
  refs = {}, api, onConnectionChanged = async () => {}, appConnection = () => null, viewport = window,
} = {}) {
  const {
    chatgptStatus, chatgptAccountSelect, chatgptConnectButton, chatgptDisconnectButton,
    chatgptModelField, chatgptModelSelect, chatgptRefreshModelsButton,
  } = refs;
  let connection = null;
  let busy = false;
  let timer = null;
  let polling = false;
  let message = "";
  let accountSelection = null;
  const welcomedAccounts = new Set();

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

  function render() {
    if (!chatgptStatus) return;
    const accounts = connection?.accounts || [];
    const previous = accountSelection ?? connection?.active_account_id ?? "";
    syncOptions(chatgptAccountSelect, [
      ...accounts.map(account => ({ text: account.label, value: account.id })),
      { text: accounts.length ? "Add another ChatGPT account" : "Your ChatGPT account", value: "" },
    ]);
    chatgptAccountSelect.value = accounts.some(account => account.id === previous) ? previous : "";
    chatgptAccountSelect.hidden = accounts.length === 0;
    chatgptAccountSelect.disabled = busy || polling;
    chatgptConnectButton.disabled = busy;
    chatgptConnectButton.textContent = polling ? "Restart ChatGPT sign-in" : "Continue with ChatGPT";
    chatgptDisconnectButton.hidden = !connection?.connected && !polling;
    chatgptDisconnectButton.disabled = busy;
    const models = connection?.models || [];
    chatgptModelField.hidden = !connection?.ready;
    syncOptions(chatgptModelSelect, models.map(model => ({ text: model.display_name, value: model.slug })));
    const selectedModel = models.some(model => model.slug === connection?.model)
      ? connection.model : models[0]?.slug || "";
    if (chatgptModelSelect.value !== selectedModel) chatgptModelSelect.value = selectedModel;
    chatgptModelSelect.disabled = busy || !connection?.ready || models.length === 0;
    chatgptRefreshModelsButton.disabled = busy || !connection?.ready;
    chatgptStatus.textContent = message || connection?.error || (
      connection?.ready ? (polling
        ? "Connected. Your current ChatGPT account is ready while another sign-in is pending."
        : "Connected. AI requests use your ChatGPT plan.")
        : polling ? "Finish signing in in the new window."
          : connection?.connected ? "Reconnect and allow ‘Use your ChatGPT plan’ to enable AI features."
            : "Connect your ChatGPT Plus or Pro plan for meanings, text generation, and translation."
    );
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
      message = "";
    } catch (error) {
      message = error?.message || "Could not load the ChatGPT connection.";
    }
    // Reloading app status resets create-form state, so only do it when the
    // app's status is out of date (for example after a change in another tab).
    if (changed) await onConnectionChanged();
    render();
  }

  function welcome() {
    const key = `sprechly-chatgpt-welcome-${connection.active_account_id}`;
    if (welcomedAccounts.has(key)) return;
    try {
      if (viewport.localStorage.getItem(key) === "true") return;
      viewport.localStorage.setItem(key, "true");
    } catch (_error) {
      // Connection does not depend on browser preference storage.
    }
    welcomedAccounts.add(key);
    viewport.alert("You’re using your ChatGPT plan. Eligible AI requests in Sprechly use your plan. Manage usage in ChatGPT Settings > Usage.");
  }

  async function poll() {
    try {
      connection = await api.getChatGPTStatus();
      if (!connection.pending) {
        stopPolling();
        message = "";
        accountSelection = connection.active_account_id;
        await onConnectionChanged();
        if (connection.ready) {
          await loadModels();
          if (!connection.error) {
            welcome();
          }
        }
        render();
        return;
      }
      message = "";
      render();
    } catch (error) {
      message = error?.message || "Could not check ChatGPT sign-in.";
      stopPolling();
      render();
      return;
    }
    timer = viewport.setTimeout(() => { void poll(); }, 1200);
  }

  async function connect() {
    const accountId = chatgptAccountSelect.value;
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

  async function changeModel() {
    busy = true;
    const model = chatgptModelSelect.value;
    render();
    try {
      connection = await api.setChatGPTModel(model);
      message = "Model updated.";
    } catch (error) {
      message = error?.message || "Could not change the ChatGPT model.";
    } finally {
      busy = false;
      render();
    }
  }

  function bindEvents() {
    chatgptAccountSelect?.addEventListener("change", () => { accountSelection = chatgptAccountSelect.value; });
    chatgptConnectButton?.addEventListener("click", () => { void connect(); });
    chatgptDisconnectButton?.addEventListener("click", () => { void disconnect(); });
    chatgptModelSelect?.addEventListener("change", () => { void changeModel(); });
    chatgptRefreshModelsButton?.addEventListener("click", () => { void refresh({ forceModels: true }); });
    viewport.addEventListener("beforeunload", stopPolling);
  }

  return { bindEvents, refresh };
}
