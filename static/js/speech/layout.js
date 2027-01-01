import {
  persistBooleanPreference,
  persistNumberPreference,
  SPEECH_COLUMNS_SWAPPED_STORAGE_KEY,
  storedBooleanPreference,
  storedNumberPreference,
  YOUTUBE_CONTROL_COLUMN_RATIO_STORAGE_KEY,
} from "../preferences.js";
import { createColumnDragController } from "./column-drag.js";
import { youtubeVideoIdForImportedItem } from "./youtube-video.js";

const KEYBOARD_RATIO_STEP = 0.02;
const REWRAP_PAUSE_MS = 200;

function savedRatio(value) {
  return Number.isFinite(value) && value > 0 && value <= 0.5 ? value : null;
}

export function createSpeechLayoutController({ refs = {}, callbacks = {}, windowRef = window } = {}) {
  const {
    practiceLayout,
    practiceReadingColumn,
    practiceControlsColumn,
    speechColumnsDragHandle,
    youtubeColumnsResizeHandle: handle,
  } = refs;
  const {
    currentSessionIsSpeech = () => false,
    currentItem = () => null,
    textIsLong = () => false,
    onLayoutChange = () => {},
  } = callbacks;
  let swapped = storedBooleanPreference(SPEECH_COLUMNS_SWAPPED_STORAGE_KEY, false);
  let preferredRatio = storedNumberPreference(YOUTUBE_CONTROL_COLUMN_RATIO_STORAGE_KEY, null, savedRatio);
  const desktopQuery = windowRef.matchMedia("(min-width: 721px)");
  let activeDrag = null;
  let rewrapTimer = null;
  const columnDrag = createColumnDragController({
    practiceLayout,
    readingColumn: practiceReadingColumn,
    controlsColumn: practiceControlsColumn,
    handle: speechColumnsDragHandle,
    enabled: () => desktopQuery.matches,
    swap: toggleSwapped,
    windowRef,
  });

  function canResize() {
    return Boolean(practiceLayout && practiceControlsColumn && handle && desktopQuery.matches
      && currentSessionIsSpeech() && youtubeVideoIdForImportedItem(currentItem()));
  }

  function geometry() {
    const rect = practiceLayout.getBoundingClientRect();
    if (rect.width <= 0 || practiceLayout.clientWidth <= 0) {
      return null;
    }
    const scale = rect.width / practiceLayout.clientWidth;
    const style = windowRef.getComputedStyle(practiceLayout);
    const gap = (Number.parseFloat(style.columnGap) || 0) * scale;
    const defaultWidth = Number.parseFloat(style.getPropertyValue("--youtube-control-default-width"));
    const dividerWidth = handle.getBoundingClientRect().width;
    const usableWidth = rect.width - dividerWidth - (2 * gap);
    if (usableWidth <= 0) {
      return null;
    }
    return {
      rect,
      scale,
      usableWidth,
      inset: gap + dividerWidth / 2,
      minRatio: Math.min(0.5, defaultWidth * scale / usableWidth),
      ratio: practiceControlsColumn.getBoundingClientRect().width / usableWidth,
    };
  }

  function clampRatio(ratio, bounds) {
    return Math.min(0.5, Math.max(bounds.minRatio, ratio));
  }

  function updateHandle(ratio, minRatio) {
    const percent = Math.round(ratio * 100);
    handle.setAttribute("aria-valuemin", String(Math.round(minRatio * 100)));
    handle.setAttribute("aria-valuenow", String(percent));
    handle.setAttribute("aria-valuetext", `Control panel ${percent}%, text ${100 - percent}%`);
  }

  function setTracks(ratio) {
    practiceLayout.style.setProperty("--youtube-controls-track", `${ratio}fr`);
    practiceLayout.style.setProperty("--youtube-script-track", `${1 - ratio}fr`);
  }

  function setRatio(ratio, { persist = false } = {}) {
    if (!canResize()) {
      return;
    }
    const bounds = geometry();
    if (!bounds) {
      return;
    }
    preferredRatio = clampRatio(ratio, bounds);
    setTracks(preferredRatio);
    updateHandle(preferredRatio, bounds.minRatio);
    if (persist) {
      persistNumberPreference(YOUTUBE_CONTROL_COLUMN_RATIO_STORAGE_KEY, preferredRatio);
    }
    onLayoutChange();
  }

  // Any change to the columns lays out the whole text again, which takes too long
  // per frame for a long one. Until the drag pauses or ends, only the controls and the
  // divider move. The divider draws the text's box (practice.css); the text keeps its lines.
  function previewRatio(ratio) {
    const { bounds, swapped: controlsOnLeft } = activeDrag;
    activeDrag.previewed = true;
    preferredRatio = clampRatio(ratio, bounds);
    const grown = (preferredRatio - bounds.ratio) * bounds.usableWidth / bounds.scale;
    const shift = `${controlsOnLeft ? grown : -grown}px`;
    practiceControlsColumn.style.setProperty(controlsOnLeft ? "margin-right" : "margin-left", `${-grown}px`);
    handle.style.setProperty("translate", shift);
    practiceReadingColumn.style.setProperty("clip-path", `inset(0 ${Math.max(0, grown)}px 0 0 round 16px)`);
    if (controlsOnLeft) {
      practiceReadingColumn.style.setProperty("translate", shift);
    }
    handle.style.setProperty("--text-box-width", `${(1 - preferredRatio) * bounds.usableWidth / bounds.scale}px`);
    practiceLayout.classList.add("is-previewing-columns");
    updateHandle(preferredRatio, bounds.minRatio);
    windowRef.clearTimeout(rewrapTimer);
    rewrapTimer = windowRef.setTimeout(() => {
      if (activeDrag?.previewed) {
        applyPreview();
        bounds.ratio = preferredRatio;
        activeDrag.previewed = false;
      }
    }, REWRAP_PAUSE_MS);
  }

  function applyPreview() {
    windowRef.clearTimeout(rewrapTimer);
    practiceLayout.classList.remove("is-previewing-columns");
    for (const name of ["margin-left", "margin-right"]) {
      practiceControlsColumn.style.removeProperty(name);
    }
    handle.style.removeProperty("translate");
    handle.style.removeProperty("--text-box-width");
    practiceReadingColumn.style.removeProperty("translate");
    practiceReadingColumn.style.removeProperty("clip-path");
    setTracks(preferredRatio);
    onLayoutChange();
  }

  function endDrag() {
    if (!activeDrag) {
      return;
    }
    const { pointerId, previewed } = activeDrag;
    activeDrag = null;
    if (previewed) {
      applyPreview();
    }
    if (handle.hasPointerCapture?.(pointerId)) {
      handle.releasePointerCapture(pointerId);
    }
    practiceLayout.classList.remove("is-resizing-columns");
    windowRef.document.body.classList.remove("youtube-columns-is-resizing");
    if (preferredRatio !== null) {
      persistNumberPreference(YOUTUBE_CONTROL_COLUMN_RATIO_STORAGE_KEY, preferredRatio);
    }
  }

  function render() {
    practiceLayout?.classList.toggle("speech-columns-swapped", swapped);
    if (speechColumnsDragHandle) {
      const label = swapped ? "Drag or click to move the controls to the right"
        : "Drag or click to move the controls to the left";
      speechColumnsDragHandle.setAttribute("aria-label", label);
      speechColumnsDragHandle.title = label;
    }
    const resizable = canResize();
    practiceLayout?.classList.toggle("youtube-columns-resizable", resizable);
    if (handle) {
      handle.hidden = !resizable;
    }
    if (!resizable) {
      endDrag();
      practiceLayout?.style.removeProperty("--youtube-controls-track");
      practiceLayout?.style.removeProperty("--youtube-script-track");
      return;
    }
    const bounds = geometry();
    if (bounds) {
      const ratio = clampRatio(preferredRatio ?? bounds.ratio, bounds);
      if (preferredRatio !== null && !activeDrag?.previewed) {
        setTracks(ratio);
      }
      updateHandle(ratio, bounds.minRatio);
    }
  }

  function toggleSwapped() {
    endDrag();
    swapped = !swapped;
    persistBooleanPreference(SPEECH_COLUMNS_SWAPPED_STORAGE_KEY, swapped);
    render();
    onLayoutChange();
  }

  function bindEvents() {
    columnDrag.bindEvents();
    handle?.addEventListener("pointerdown", (event) => {
      if (event.button !== 0 || !canResize()) {
        return;
      }
      const bounds = geometry();
      if (!bounds) {
        return;
      }
      endDrag();
      const rect = handle.getBoundingClientRect();
      activeDrag = {
        pointerId: event.pointerId,
        offset: event.clientX - (rect.left + rect.width / 2),
        bounds,
        swapped,
        preview: Boolean(practiceReadingColumn) && textIsLong(),
      };
      handle.focus({ preventScroll: true });
      handle.setPointerCapture?.(event.pointerId);
      practiceLayout.classList.add("is-resizing-columns");
      windowRef.document.body.classList.add("youtube-columns-is-resizing");
      event.preventDefault();
    });
    windowRef.addEventListener("pointermove", (event) => {
      if (!activeDrag || event.pointerId !== activeDrag.pointerId) {
        return;
      }
      const { bounds, offset, swapped: controlsOnLeft } = activeDrag;
      const dividerX = event.clientX - offset;
      const width = controlsOnLeft
        ? dividerX - bounds.rect.left - bounds.inset
        : bounds.rect.right - dividerX - bounds.inset;
      (activeDrag.preview ? previewRatio : setRatio)(width / bounds.usableWidth);
      event.preventDefault();
    });
    for (const name of ["pointerup", "pointercancel"]) {
      windowRef.addEventListener(name, (event) => {
        if (activeDrag && event.pointerId === activeDrag.pointerId) {
          endDrag();
        }
      });
    }
    handle?.addEventListener("lostpointercapture", endDrag);
    windowRef.addEventListener("blur", endDrag);
    windowRef.addEventListener("resize", () => {
      endDrag();
      columnDrag.cancel();
      render();
      onLayoutChange();
    });
    handle?.addEventListener("dblclick", () => setRatio(0.5, { persist: true }));
    handle?.addEventListener("keydown", (event) => {
      if (!canResize()) {
        return;
      }
      const bounds = geometry();
      if (!bounds) {
        return;
      }
      let ratio;
      if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
        const direction = event.key === "ArrowRight" ? 1 : -1;
        ratio = bounds.ratio + direction * (swapped ? 1 : -1) * KEYBOARD_RATIO_STEP;
      } else if (event.key === "Home") {
        ratio = bounds.minRatio;
      } else if (event.key === "End") {
        ratio = 0.5;
      } else {
        return;
      }
      event.preventDefault();
      endDrag();
      setRatio(ratio, { persist: true });
    });
  }

  return { render, bindEvents };
}
