import { persistBooleanPreference, persistStringPreference, storedBooleanPreference } from "./preferences.js";

const MOTION_KEY = "sprechly-ambient-motion";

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

  setMotion(storedBooleanPreference(MOTION_KEY, false));
  toggle.addEventListener("click", () => {
    const enabled = root.dataset.ambientMotion !== "true";
    setMotion(enabled);
    persistBooleanPreference(MOTION_KEY, enabled);
  });
}
