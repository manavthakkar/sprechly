import { animateFeedback, SLIDE_MS } from "./motion.js";
import {
  HEADER_AUTOHIDE_STORAGE_KEY,
  HEADER_COLLAPSED_STORAGE_KEY,
  persistBooleanPreference,
  storedBooleanPreference,
} from "./preferences.js";

const AUTOHIDE_CLASS = "app-header-autohide";
const REVEALED_CLASS = "is-revealed";
// With auto-hide off (or unavailable), the bar can be collapsed by hand
// from its tab or with T, and brought back from a small tab at the top.
const COLLAPSED_CLASS = "app-header-collapsed";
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
  collapseButton,
  expandButton,
  onLayoutChange = () => {},
  canSlide = () => true,
} = {}) {
  if (!(appShell instanceof HTMLElement) || !(appHeader instanceof HTMLElement)) {
    return { toggleCollapsed() { return false; }, destroy() {} };
  }

  const abortController = new AbortController();
  const { signal } = abortController;
  const hoverPointerQuery = window.matchMedia(HOVER_POINTER_QUERY);
  let enabled = storedBooleanPreference(HEADER_AUTOHIDE_STORAGE_KEY, false);
  let collapsed = storedBooleanPreference(HEADER_COLLAPSED_STORAGE_KEY, false);
  let hideTimer = 0;
  let resizeObserver = null;
  let moveFrame = 0;
  let moveAnimations = [];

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

  function collapseActive() {
    return collapsed && !active();
  }

  function renderCollapse() {
    const isCollapsed = collapseActive();
    const focused = document.activeElement;
    appShell.classList.toggle(COLLAPSED_CLASS, isCollapsed);
    // The bar's own tab is pointless while auto-hide manages the bar.
    if (collapseButton instanceof HTMLButtonElement) {
      collapseButton.hidden = active();
    }
    if (expandButton instanceof HTMLButtonElement) {
      expandButton.hidden = !isCollapsed;
    }
    // Auto-hide taking over can hide the focused tab; keep keyboard users in
    // the bar (focusing it also reveals it) instead of dropping to the page.
    if (focused instanceof HTMLButtonElement && focused.hidden
      && (focused === collapseButton || focused === expandButton)) {
      appHeader.querySelector("button:not([hidden])")?.focus();
    }
  }

  function stopMove() {
    window.cancelAnimationFrame(moveFrame);
    moveAnimations.forEach((animation) => animation.cancel());
    moveAnimations = [];
  }

  // Shows or hides the bar, then slides the bar and the open tab from where they
  // were on screen, so a quick second press continues from mid-move. The box
  // that fills the tab changes height in step, which keeps its bottom still.
  function slideCollapse() {
    const panel = appShell.querySelector(".tab-panel:not([hidden])");
    const top = (element) => element?.getBoundingClientRect().top ?? 0;
    const panelBefore = top(panel);
    const headerBefore = top(appHeader);
    const opacityBefore = moveAnimations.length ? window.getComputedStyle(appHeader).opacity : null;
    // The layout code gives that box its height inline.
    const box = [...(panel?.querySelectorAll('[style*="height"]') ?? [])]
      .find((element) => element.style.height && element.offsetHeight);
    const boxBefore = box?.getBoundingClientRect().height;
    stopMove();
    renderCollapse();
    onLayoutChange();
    // Panels are sized from their screen position in frames requested just
    // above, so the slide starts after those, before anything is painted.
    moveFrame = window.requestAnimationFrame(() => {
      const zoom = appShell.currentCSSZoom || 1;
      const panelFrom = (panelBefore - top(panel)) / zoom;
      if (!panelFrom) {
        return;
      }
      const headerFrom = collapsed ? (headerBefore - top(appHeader)) / zoom : panelFrom;
      // A margin, unlike a transform, keeps the page from growing past the window.
      const panelMargin = Number.parseFloat(window.getComputedStyle(panel).marginTop) || 0;
      const panelMove = animateFeedback(panel, [
        { marginTop: `${panelMargin + panelFrom}px` },
        { marginTop: `${panelMargin}px` },
      ], SLIDE_MS);
      if (!panelMove) {
        return;
      }
      const headerMove = animateFeedback(appHeader, [
        { visibility: "visible", opacity: opacityBefore ?? (collapsed ? 1 : 0), translate: `0 ${headerFrom}px` },
        {
          visibility: "visible",
          opacity: collapsed ? 0 : 1,
          translate: `0 ${collapsed ? headerFrom - panelFrom : 0}px`,
        },
      ], SLIDE_MS);
      moveAnimations = [panelMove, headerMove];
      if (box) {
        moveAnimations.push(animateFeedback(box, [
          { height: `${boxBefore / zoom}px` },
          { height: box.style.height },
        ], SLIDE_MS));
      }
      panelMove.onfinish = () => {
        stopMove();
        // Anything that resized a panel mid-slide measured it out of place.
        onLayoutChange();
      };
    });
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
    stopMove();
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
    renderCollapse();
    // Panels size themselves from where they start, which just moved.
    onLayoutChange();
  }

  function setEnabled(nextEnabled) {
    enabled = Boolean(nextEnabled);
    persistBooleanPreference(HEADER_AUTOHIDE_STORAGE_KEY, enabled);
    apply();
  }

  // Returns true when the bar was collapsed or expanded; with auto-hide
  // active there is nothing to toggle.
  function setCollapsed(nextCollapsed, { moveFocus = false } = {}) {
    if (active()) {
      return false;
    }
    const focusWasInHeader = appHeader.contains(document.activeElement);
    const focusWasOnExpand = document.activeElement === expandButton;
    collapsed = Boolean(nextCollapsed);
    persistBooleanPreference(HEADER_COLLAPSED_STORAGE_KEY, collapsed);
    if (canSlide()) slideCollapse();
    else apply();
    // Keep keyboard focus from falling to the page with the hidden control.
    if (collapsed && (moveFocus || focusWasInHeader)) {
      expandButton?.focus();
    } else if (!collapsed && (moveFocus || focusWasOnExpand)) {
      collapseButton?.focus();
    }
    return true;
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

  if (collapseButton instanceof HTMLButtonElement) {
    collapseButton.addEventListener("click", () => {
      setCollapsed(true, { moveFocus: true });
    }, { signal });
  }

  if (expandButton instanceof HTMLButtonElement) {
    expandButton.addEventListener("click", () => {
      setCollapsed(false, { moveFocus: true });
    }, { signal });
  }

  apply();

  return {
    toggleCollapsed() {
      return setCollapsed(!collapsed);
    },
    destroy() {
      abortController.abort();
      stopMove();
      clearAutoHide();
      appShell.classList.remove(COLLAPSED_CLASS);
    },
  };
}
