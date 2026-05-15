const APP_SHELL_ZOOM_STORAGE_KEY = "sprechly-app-shell-zoom";
const LEGACY_APP_SHELL_X_SCALE_STORAGE_KEY = "sprechly-app-shell-x-scale";
const APP_SHELL_ZOOM_PROPERTY = "--app-shell-zoom";
const APP_SHELL_ZOOM_INVERSE_PROPERTY = "--app-shell-zoom-inverse";
const APP_SHELL_RESIZING_CLASS = "is-resizing";
const BODY_RESIZING_CLASS = "app-shell-is-resizing";
const HANDLE_SELECTOR = "[data-app-shell-resize-handle]";
const MOBILE_WIDTH_QUERY = "(max-width: 720px)";
const VIEWPORT_SIDE_GAP_PX = 40;
const MIN_APP_SHELL_ZOOM = 1;

function numericZoom(value) {
  const zoom = Number.parseFloat(value);
  return Number.isFinite(zoom) && zoom > 0 ? zoom : null;
}

function storedAppShellZoom() {
  try {
    return numericZoom(window.localStorage.getItem(APP_SHELL_ZOOM_STORAGE_KEY))
      ?? numericZoom(window.localStorage.getItem(LEGACY_APP_SHELL_X_SCALE_STORAGE_KEY));
  } catch (_error) {
    return null;
  }
}

function persistAppShellZoom(zoom) {
  try {
    window.localStorage.setItem(APP_SHELL_ZOOM_STORAGE_KEY, zoom.toFixed(3));
  } catch (_error) {
    // Ignore storage failures and keep the selected zoom for this session.
  }
}

function maximumAppShellWidth() {
  return Math.max(1, window.innerWidth - VIEWPORT_SIDE_GAP_PX);
}

function handleSide(handle) {
  return handle?.dataset?.appShellResizeHandle === "left" ? "left" : "right";
}

function formatZoom(zoom) {
  return String(Math.round(zoom * 1000) / 1000);
}

export function createAppShellResizeController({
  appShell,
  onScaleChange = () => {},
} = {}) {
  if (!(appShell instanceof HTMLElement)) {
    return { destroy() {} };
  }

  const handles = Array.from(appShell.querySelectorAll(HANDLE_SELECTOR))
    .filter((handle) => handle instanceof HTMLElement);
  if (!handles.length) {
    return { destroy() {} };
  }

  const abortController = new AbortController();
  const { signal } = abortController;
  const mobileQuery = window.matchMedia(MOBILE_WIDTH_QUERY);
  let preferredZoom = storedAppShellZoom();
  let appliedZoom = MIN_APP_SHELL_ZOOM;
  let activeDrag = null;

  function currentBaseWidth() {
    const rect = appShell.getBoundingClientRect();
    return Math.max(1, rect.width / appliedZoom);
  }

  function clampAppShellZoom(zoom, baseWidth = currentBaseWidth()) {
    const maxZoom = Math.max(MIN_APP_SHELL_ZOOM, maximumAppShellWidth() / baseWidth);
    return Math.min(Math.max(zoom, MIN_APP_SHELL_ZOOM), maxZoom);
  }

  function applyPreferredZoom() {
    if (preferredZoom === null) {
      appShell.style.removeProperty(APP_SHELL_ZOOM_PROPERTY);
      appShell.style.removeProperty(APP_SHELL_ZOOM_INVERSE_PROPERTY);
      appliedZoom = MIN_APP_SHELL_ZOOM;
      return;
    }

    appliedZoom = clampAppShellZoom(preferredZoom);
    appShell.style.setProperty(APP_SHELL_ZOOM_PROPERTY, formatZoom(appliedZoom));
    appShell.style.setProperty(APP_SHELL_ZOOM_INVERSE_PROPERTY, formatZoom(1 / appliedZoom));
  }

  function setPreferredZoom(zoom, { persist = true } = {}) {
    const nextZoom = clampAppShellZoom(zoom, activeDrag?.baseWidth);
    preferredZoom = nextZoom;
    applyPreferredZoom();
    if (persist) {
      persistAppShellZoom(nextZoom);
    }
    onScaleChange();
  }

  function endDrag({ persist = true } = {}) {
    if (!activeDrag) {
      return;
    }

    const { handle, pointerId } = activeDrag;
    if (handle.hasPointerCapture?.(pointerId)) {
      handle.releasePointerCapture(pointerId);
    }
    activeDrag = null;
    appShell.classList.remove(APP_SHELL_RESIZING_CLASS);
    document.body.classList.remove(BODY_RESIZING_CLASS);

    if (persist && preferredZoom !== null) {
      persistAppShellZoom(appliedZoom);
    }
  }

  function handlePointerDown(event) {
    if (event.button !== 0 || mobileQuery.matches) {
      return;
    }

    const handle = event.currentTarget;
    if (!(handle instanceof HTMLElement)) {
      return;
    }

    const rect = appShell.getBoundingClientRect();
    activeDrag = {
      baseWidth: currentBaseWidth(),
      centerX: rect.left + (rect.width / 2),
      handle,
      pointerId: event.pointerId,
      side: handleSide(handle),
    };

    handle.setPointerCapture?.(event.pointerId);
    appShell.classList.add(APP_SHELL_RESIZING_CLASS);
    document.body.classList.add(BODY_RESIZING_CLASS);
    event.preventDefault();
  }

  function handlePointerMove(event) {
    if (!activeDrag || event.pointerId !== activeDrag.pointerId) {
      return;
    }

    const edgeDistance = activeDrag.side === "left"
      ? activeDrag.centerX - event.clientX
      : event.clientX - activeDrag.centerX;
    setPreferredZoom((edgeDistance * 2) / activeDrag.baseWidth, { persist: false });
    event.preventDefault();
  }

  function handlePointerUp(event) {
    if (!activeDrag || event.pointerId !== activeDrag.pointerId) {
      return;
    }

    endDrag();
  }

  function handlePointerCancel(event) {
    if (!activeDrag || event.pointerId !== activeDrag.pointerId) {
      return;
    }

    endDrag();
  }

  function handleWindowResize() {
    if (activeDrag && mobileQuery.matches) {
      endDrag();
    }
    applyPreferredZoom();
    if (preferredZoom !== null) {
      onScaleChange();
    }
  }

  for (const handle of handles) {
    handle.addEventListener("pointerdown", handlePointerDown, { signal });
  }

  window.addEventListener("pointermove", handlePointerMove, { signal });
  window.addEventListener("pointerup", handlePointerUp, { signal });
  window.addEventListener("pointercancel", handlePointerCancel, { signal });
  window.addEventListener("resize", handleWindowResize, { signal });
  window.addEventListener("blur", () => endDrag(), { signal });

  applyPreferredZoom();

  return {
    destroy() {
      endDrag({ persist: false });
      abortController.abort();
    },
  };
}
