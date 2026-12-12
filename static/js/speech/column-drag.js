// The grip at the top of the control panel: drag it across the text to swap
// the two columns, or click it (or press Enter) to swap them at once.

const DRAG_START_DISTANCE = 6;
const SETTLE_MS = 180;

export function createColumnDragController({
  practiceLayout,
  readingColumn,
  controlsColumn,
  handle,
  enabled = () => false,
  swap = () => {},
  windowRef = window,
} = {}) {
  let drag = null;
  let settleTimer = 0;
  let suppressClick = false;

  function scaleOf(element) {
    return element.offsetWidth ? element.getBoundingClientRect().width / element.offsetWidth : 1;
  }

  function clearStyles() {
    for (const column of [readingColumn, controlsColumn]) {
      column.style.removeProperty("transform");
      column.style.removeProperty("transition");
    }
    practiceLayout.classList.remove("is-dragging-column", "column-drag-settling");
    windowRef.document.body.classList.remove("practice-column-is-dragging");
  }

  // Slide the controls column from where it was let go to where it now sits.
  function settle(fromLeft) {
    windowRef.clearTimeout(settleTimer);
    const offset = (fromLeft - controlsColumn.getBoundingClientRect().left) / scaleOf(controlsColumn);
    if (Math.abs(offset) < 1) {
      clearStyles();
      return;
    }
    practiceLayout.classList.add("column-drag-settling");
    controlsColumn.style.transition = "none";
    controlsColumn.style.transform = `translateX(${offset}px)`;
    controlsColumn.getBoundingClientRect();
    controlsColumn.style.transition = `transform ${SETTLE_MS}ms ease`;
    controlsColumn.style.transform = "";
    settleTimer = windowRef.setTimeout(clearStyles, SETTLE_MS + 40);
  }

  function start() {
    windowRef.clearTimeout(settleTimer);
    clearStyles();
    const layoutRect = practiceLayout.getBoundingClientRect();
    const controlsRect = controlsColumn.getBoundingClientRect();
    const readingRect = readingColumn.getBoundingClientRect();
    const onLeft = controlsRect.left < readingRect.left;
    Object.assign(drag, {
      started: true,
      onLeft,
      scale: scaleOf(controlsColumn),
      layoutMiddle: layoutRect.left + layoutRect.width / 2,
      grabOffset: drag.startX - (controlsRect.left + controlsRect.width / 2),
      // Where the text goes if dropped now: to the side the controls left.
      readingShift: onLeft ? layoutRect.left - readingRect.left : layoutRect.right - readingRect.right,
      pending: false,
    });
    practiceLayout.classList.add("is-dragging-column");
    windowRef.document.body.classList.add("practice-column-is-dragging");
    readingColumn.style.transition = `transform ${SETTLE_MS}ms ease`;
  }

  function move(event) {
    controlsColumn.style.transform = `translateX(${(event.clientX - drag.startX) / drag.scale}px)`;
    const center = event.clientX - drag.grabOffset;
    const pending = drag.onLeft ? center > drag.layoutMiddle : center < drag.layoutMiddle;
    if (pending !== drag.pending) {
      drag.pending = pending;
      readingColumn.style.transform = pending ? `translateX(${drag.readingShift / drag.scale}px)` : "";
    }
  }

  function finish({ keep = true } = {}) {
    const current = drag;
    drag = null;
    if (handle.hasPointerCapture?.(current?.pointerId)) {
      handle.releasePointerCapture(current.pointerId);
    }
    if (!current?.started) {
      return;
    }
    // The click that may follow this release must not swap again: a drag
    // already decided. It is cleared by that click, the next press or a key.
    suppressClick = true;
    const droppedLeft = controlsColumn.getBoundingClientRect().left;
    clearStyles();
    if (keep && current.pending) {
      swap();
    }
    settle(droppedLeft);
  }

  function bindEvents() {
    if (!practiceLayout || !readingColumn || !controlsColumn || !handle) {
      return;
    }
    handle.addEventListener("pointerdown", (event) => {
      if (event.button !== 0 || drag || !enabled()) {
        return;
      }
      suppressClick = false;
      drag = { pointerId: event.pointerId, startX: event.clientX, started: false };
      handle.setPointerCapture?.(event.pointerId);
      event.preventDefault();
    });
    handle.addEventListener("pointermove", (event) => {
      if (!drag || event.pointerId !== drag.pointerId) {
        return;
      }
      if (!drag.started) {
        if (Math.abs(event.clientX - drag.startX) < DRAG_START_DISTANCE) {
          return;
        }
        start();
      }
      move(event);
      event.preventDefault();
    });
    handle.addEventListener("pointerup", (event) => {
      if (drag && event.pointerId === drag.pointerId) {
        finish();
      }
    });
    handle.addEventListener("pointercancel", () => finish({ keep: false }));
    handle.addEventListener("lostpointercapture", () => {
      if (drag) {
        finish({ keep: false });
      }
    });
    windowRef.addEventListener("blur", () => {
      if (drag) {
        finish({ keep: false });
      }
    });
    windowRef.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && drag?.started) {
        event.preventDefault();
        event.stopPropagation();
        finish({ keep: false });
      }
    }, true);
    handle.addEventListener("keydown", () => {
      suppressClick = false;
    });
    handle.addEventListener("click", (event) => {
      if (suppressClick || !enabled()) {
        suppressClick = false;
        event.preventDefault();
        return;
      }
      const fromLeft = controlsColumn.getBoundingClientRect().left;
      swap();
      settle(fromLeft);
    });
  }

  function cancel() {
    if (drag) {
      finish({ keep: false });
    }
  }

  return { bindEvents, cancel };
}
