import {
  persistBooleanPreference,
  persistNumberPreference,
  persistStringPreference,
  storedBooleanPreference,
  storedNumberPreference,
} from "./preferences.js";

const MOTION_KEY = "sprechly-ambient-motion";
const WINDOW_OPACITY_KEY = "sprechly-window-opacity";
const CARD_SHADOWS_KEY = "sprechly-card-shadows";
const WINDOW_OPACITY_MIN = 40;
// The head script in index.html repeats this default.
const WINDOW_OPACITY_DEFAULT = 55;

export function normalizeWindowOpacity(value) {
  const number = Math.round((Number(value) || 100) / 5) * 5;
  return Number.isFinite(number) ? Math.min(100, Math.max(WINDOW_OPACITY_MIN, number)) : 100;
}

export function bindBackgroundSettings(dialog) {
  const root = dialog.ownerDocument.documentElement;
  const choices = Array.from(dialog.querySelectorAll('input[name="background"]'));
  // The head script applies the saved background before first paint.
  const selected = choices.find(choice => choice.value === root.dataset.background)
    || choices.find(choice => choice.defaultChecked);
  selected.checked = true;
  root.dataset.background = selected.value;
  for (const choice of choices) {
    choice.addEventListener("change", () => {
      root.dataset.background = choice.value;
      persistStringPreference("sprechly-background", choice.value);
    });
  }

  const toggle = dialog.querySelector("#ambientMotionToggle");
  function setMotion(enabled) {
    root.dataset.ambientMotion = String(enabled);
    toggle.setAttribute("aria-pressed", String(enabled));
    toggle.textContent = enabled ? "On" : "Off";
  }

  setMotion(storedBooleanPreference(MOTION_KEY, true));
  toggle.addEventListener("click", () => {
    const enabled = root.dataset.ambientMotion !== "true";
    setMotion(enabled);
    persistBooleanPreference(MOTION_KEY, enabled);
  });

  const shadowsToggle = dialog.querySelector("#cardShadowsToggle");
  function setCardShadows(enabled) {
    root.toggleAttribute("data-card-shadows", enabled);
    shadowsToggle.setAttribute("aria-pressed", String(enabled));
    shadowsToggle.textContent = enabled ? "On" : "Off";
  }

  setCardShadows(storedBooleanPreference(CARD_SHADOWS_KEY, true));
  shadowsToggle.addEventListener("click", () => {
    const enabled = !root.hasAttribute("data-card-shadows");
    setCardShadows(enabled);
    persistBooleanPreference(CARD_SHADOWS_KEY, enabled);
  });

  // The head script in index.html applies the saved value before first paint.
  const opacityInput = dialog.querySelector("#windowOpacityInput");
  const opacityValue = dialog.querySelector("#windowOpacityValue");
  function setWindowOpacity(value) {
    const opacity = normalizeWindowOpacity(value);
    opacityInput.value = String(opacity);
    opacityInput.style.setProperty(
      "--app-info-range-progress",
      `${((opacity - WINDOW_OPACITY_MIN) / (100 - WINDOW_OPACITY_MIN)) * 100}%`,
    );
    opacityValue.textContent = `${opacity}%`;
    if (opacity < 100) {
      root.style.setProperty("--window-opacity", `${opacity}%`);
      root.dataset.windowGlass = "";
    } else {
      root.style.removeProperty("--window-opacity");
      delete root.dataset.windowGlass;
    }
    return opacity;
  }

  setWindowOpacity(storedNumberPreference(WINDOW_OPACITY_KEY, WINDOW_OPACITY_DEFAULT, normalizeWindowOpacity));
  opacityInput.addEventListener("input", () => {
    persistNumberPreference(WINDOW_OPACITY_KEY, setWindowOpacity(opacityInput.value));
  });
}
