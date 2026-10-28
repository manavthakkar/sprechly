import {
  HEADER_AUTOHIDE_STORAGE_KEY,
  persistBooleanPreference,
  storedBooleanPreference,
} from "./preferences.js";

const AUTOHIDE_CLASS = "app-header-autohide";
const REVEALED_CLASS = "is-revealed";
const HEADER_HEIGHT_PROPERTY = "--app-header-autohide-height";
// Matches the CSS: without a hovering pointer there is no way to reveal
// the bar, so it stays in place even when the setting is on.
const HOVER_POINTER_QUERY = "(hover: hover) and (pointer: fine)";
const REVEAL_EDGE_PX = 8;
const HIDE_DELAY_MS = 400;

export function createHeaderAutoHideController({
  appShell,
  appHeader,
  toggleButton,
  onLayoutChange = () => {},
} = {}) {
  if (!(appShell instanceof HTMLElement) || !(appHeader instanceof HTMLElement)) {
    return { destroy() {} };
  }

  const abortController = new AbortController();
  const { signal } = abortController;
  const hoverPointerQuery = window.matchMedia(HOVER_POINTER_QUERY);
  let enabled = storedBooleanPreference(HEADER_AUTOHIDE_STORAGE_KEY, false);
  let hideTimer = 0;
  let resizeObserver = null;

  function active() {
    return enabled && hoverPointerQuery.matches;
  }

  function cancelHide() {
    window.clearTimeout(hideTimer);
    hideTimer = 0;
  }

  function reveal() {
    cancelHide();
    appHeader.classList.add(REVEALED_CLASS);
  }

  function scheduleHide() {
    if (hideTimer || !appHeader.classList.contains(REVEALED_CLASS)) {
      return;
    }
    hideTimer = window.setTimeout(() => {
      hideTimer = 0;
      // The bar may have slid in under a pointer that has since stopped.
      if (appHeader.matches(":hover")) {
        return;
      }
      appHeader.classList.remove(REVEALED_CLASS);
    }, HIDE_DELAY_MS);
  }

  function syncHeaderHeight() {
    appShell.style.setProperty(HEADER_HEIGHT_PROPERTY, `${appHeader.offsetHeight}px`);
  }

  function renderToggle() {
    if (!(toggleButton instanceof HTMLButtonElement)) {
      return;
    }
    toggleButton.textContent = enabled ? "On" : "Off";
    toggleButton.setAttribute("aria-pressed", enabled ? "true" : "false");
  }

  function clearAutoHide() {
    cancelHide();
    resizeObserver?.disconnect();
    resizeObserver = null;
    appHeader.classList.remove(REVEALED_CLASS);
    appShell.classList.remove(AUTOHIDE_CLASS);
    appShell.style.removeProperty(HEADER_HEIGHT_PROPERTY);
  }

  function apply() {
    clearAutoHide();
    if (active()) {
      appShell.classList.add(AUTOHIDE_CLASS);
      syncHeaderHeight();
      if (typeof ResizeObserver === "function") {
        resizeObserver = new ResizeObserver(syncHeaderHeight);
        resizeObserver.observe(appHeader);
      }
    }
    renderToggle();
    // Panels size themselves from where they start, which just moved.
    onLayoutChange();
  }

  function setEnabled(nextEnabled) {
    enabled = Boolean(nextEnabled);
    persistBooleanPreference(HEADER_AUTOHIDE_STORAGE_KEY, enabled);
    apply();
  }

  function pointerIsOnHeader(event) {
    if (event.target instanceof Node && appHeader.contains(event.target)) {
      return true;
    }
    // The strip between the reveal edge and the bar counts as the bar, so a
    // slow pointer heading for it does not lose it on the way.
    return appHeader.classList.contains(REVEALED_CLASS)
      && event.clientY <= appHeader.getBoundingClientRect().bottom;
  }

  document.addEventListener("mousemove", (event) => {
    if (!active()) {
      return;
    }
    if (event.clientY <= REVEAL_EDGE_PX) {
      reveal();
      return;
    }
    if (pointerIsOnHeader(event)) {
      cancelHide();
      return;
    }
    scheduleHide();
  }, { passive: true, signal });

  // Leaving the window (say, up into the browser's tab strip) sends no
  // more mousemoves, so hide from here instead.
  document.documentElement.addEventListener("mouseleave", () => {
    if (active()) {
      scheduleHide();
    }
  }, { signal });

  // Keyboard focus shows the bar; the next pointer move away hides it.
  appHeader.addEventListener("focusin", (event) => {
    if (active() && event.target instanceof Element && event.target.matches(":focus-visible")) {
      reveal();
    }
  }, { signal });

  hoverPointerQuery.addEventListener("change", apply, { signal });

  if (toggleButton instanceof HTMLButtonElement) {
    toggleButton.addEventListener("click", () => {
      setEnabled(!enabled);
    }, { signal });
  }

  apply();

  return {
    destroy() {
      abortController.abort();
      clearAutoHide();
    },
  };
}
