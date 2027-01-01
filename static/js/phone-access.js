import { uiIsGerman } from "./i18n/language.js";

// Settings, General, Phone: opens the exercises to a phone in the same Wi-Fi (sprechly/phone_access.py).
const REFRESH_MS = 5000;
const QR_BORDER = 4;

const appLanguage = () => (uiIsGerman() ? "de" : "en");

export function bindPhoneAccess(dialog, { api }) {
  const group = dialog.querySelector("[data-phone-access]");
  const toggle = dialog.querySelector("#phoneAccessToggle");
  const details = dialog.querySelector("#phoneAccessDetails");
  const qr = dialog.querySelector("#phoneAccessQr");
  const address = dialog.querySelector("#phoneAccessAddress");
  const code = dialog.querySelector("#phoneAccessCode");
  const count = dialog.querySelector("#phoneAccessCount");
  const otherAddress = dialog.querySelector("#phoneAccessOtherAddress");
  const message = dialog.querySelector("#phoneAccessMessage");
  let enabled = false;
  let switching = false;
  let latest = 0;
  let timer = null;

  function render(status) {
    enabled = status.enabled;
    const links = status.links || [];
    toggle.setAttribute("aria-pressed", String(enabled));
    toggle.textContent = enabled ? "On" : "Off";
    details.hidden = !links.length;
    message.textContent = "";
    if (enabled && !links.length) {
      message.textContent = "This computer is not in a network right now. Connect it to your Wi-Fi.";
    } else if (status.locked) {
      message.textContent = "Too many wrong codes were entered. Turn this off and on again to get a new access code.";
    }
    if (details.hidden) return;
    const size = status.qr.size + 2 * QR_BORDER;
    qr.setAttribute("viewBox", `${-QR_BORDER} ${-QR_BORDER} ${size} ${size}`);
    qr.querySelector("path").setAttribute("d", status.qr.path);
    address.textContent = links.join("\n");
    otherAddress.hidden = links.length < 2;
    code.textContent = `${status.code.slice(0, 4)} ${status.code.slice(4)}`;
    count.textContent = String(status.phones);
  }

  async function update(request) {
    latest += 1;
    const current = latest;
    window.clearTimeout(timer);
    try {
      const status = await request();
      if (current !== latest) return;
      render(status);
    } catch (error) {
      if (current !== latest) return;
      message.textContent = error.message;
    }
    if (enabled) timer = window.setTimeout(refresh, REFRESH_MS);
  }

  // While Settings is open, so new phones, another network or another language show up.
  function refresh() {
    if (group.hidden || switching || !dialog.open) return;
    void update(async () => {
      const status = await api.getPhoneAccess();
      return status.enabled && status.language !== appLanguage()
        ? api.setPhoneAccess(true, appLanguage())
        : status;
    });
  }

  toggle.addEventListener("click", async () => {
    if (switching) return;
    switching = true;
    await update(() => api.setPhoneAccess(!enabled, appLanguage()));
    switching = false;
  });

  return { refresh };
}
