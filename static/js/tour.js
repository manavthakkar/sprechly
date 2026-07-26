export const APP_TOUR_STORAGE_KEY = "sprechly-tour-version";
export const APP_TOUR_VERSION = "2";

function isElement(value) {
  return typeof HTMLElement !== "undefined" && value instanceof HTMLElement;
}

function clamp(value, minimum, maximum) {
  return Math.min(Math.max(value, minimum), maximum);
}

function storageForTour(storage) {
  if (storage) {
    return storage;
  }

  try {
    return window.localStorage;
  } catch (_error) {
    return null;
  }
}

export function appTourHasBeenSeen(storage = null) {
  const resolvedStorage = storageForTour(storage);
  if (!resolvedStorage) {
    return true;
  }

  try {
    return resolvedStorage.getItem(APP_TOUR_STORAGE_KEY) === APP_TOUR_VERSION;
  } catch (_error) {
    // Do not repeatedly interrupt people when storage is unavailable.
    return true;
  }
}

export function markAppTourSeen(storage = null) {
  const resolvedStorage = storageForTour(storage);
  if (!resolvedStorage) {
    return;
  }

  try {
    resolvedStorage.setItem(APP_TOUR_STORAGE_KEY, APP_TOUR_VERSION);
  } catch (_error) {
    // The tour still works for this session when persistence is unavailable.
  }
}

function focusableTourControls(refs) {
  return [refs.tourDragHandle, refs.tourSkipButton, refs.tourBackButton, refs.tourNextButton]
    .filter((control) => (
      isElement(control)
      && !control.hidden
      && !("disabled" in control && control.disabled)
    ));
}

function constrainCardPosition(position, cardRect, viewportWidth, viewportHeight, margin = 16) {
  const cardWidth = Math.min(Number(cardRect?.width || 380), viewportWidth - (margin * 2));
  const cardHeight = Math.min(Number(cardRect?.height || 260), viewportHeight - (margin * 2));
  return {
    left: clamp(Number(position?.left || 0), margin, Math.max(margin, viewportWidth - cardWidth - margin)),
    top: clamp(Number(position?.top || 0), margin, Math.max(margin, viewportHeight - cardHeight - margin)),
  };
}

function normalizeRect(rect, viewportWidth, viewportHeight, padding = 8) {
  const left = clamp(Number(rect?.left || 0) - padding, 8, Math.max(8, viewportWidth - 8));
  const top = clamp(Number(rect?.top || 0) - padding, 8, Math.max(8, viewportHeight - 8));
  const right = clamp(Number(rect?.right || 0) + padding, left, Math.max(left, viewportWidth - 8));
  const bottom = clamp(Number(rect?.bottom || 0) + padding, top, Math.max(top, viewportHeight - 8));

  return {
    left,
    top,
    right,
    bottom,
    width: Math.max(0, right - left),
    height: Math.max(0, bottom - top),
  };
}

function positionNearTarget(targetRect, cardRect, viewportWidth, viewportHeight) {
  const margin = 16;
  const gap = 16;
  const cardWidth = Math.min(Number(cardRect?.width || 380), viewportWidth - (margin * 2));
  const cardHeight = Math.min(Number(cardRect?.height || 260), viewportHeight - (margin * 2));

  if (viewportWidth <= 720) {
    return {
      left: margin,
      top: Math.max(margin, viewportHeight - cardHeight - margin),
    };
  }

  const centeredLeft = targetRect.left + ((targetRect.width - cardWidth) / 2);
  const centeredTop = targetRect.top + ((targetRect.height - cardHeight) / 2);
  const candidates = [
    { left: centeredLeft, top: targetRect.bottom + gap },
    { left: centeredLeft, top: targetRect.top - cardHeight - gap },
    { left: targetRect.right + gap, top: centeredTop },
    { left: targetRect.left - cardWidth - gap, top: centeredTop },
  ];

  const fittingCandidate = candidates.find((candidate) => (
    candidate.left >= margin
    && candidate.top >= margin
    && candidate.left + cardWidth <= viewportWidth - margin
    && candidate.top + cardHeight <= viewportHeight - margin
  ));
  const candidate = fittingCandidate || candidates[0];

  return {
    left: clamp(candidate.left, margin, Math.max(margin, viewportWidth - cardWidth - margin)),
    top: clamp(candidate.top, margin, Math.max(margin, viewportHeight - cardHeight - margin)),
  };
}

export function createAppTourController({
  refs = {},
  steps = [],
  prepareStep = async () => {},
  onEnd = async () => {},
  viewport = typeof window !== "undefined" ? window : null,
  documentRoot = typeof document !== "undefined" ? document : null,
  storage = null,
} = {}) {
  const {
    appShell,
    tourRoot,
    tourHighlight,
    tourCard,
    tourDragHandle,
    tourStepLabel,
    tourTitle,
    tourDescription,
    tourDetails,
    tourProgressFill,
    tourSkipButton,
    tourBackButton,
    tourNextButton,
  } = refs;

  let active = false;
  let ending = false;
  let stepIndex = 0;
  let renderRequestId = 0;
  let returnFocusTarget = null;
  let appShellWasInert = false;
  let manualCardPosition = null;
  let dragState = null;

  function viewportSize() {
    return {
      width: Math.max(1, Number(viewport?.innerWidth || documentRoot?.documentElement?.clientWidth || 1024)),
      height: Math.max(1, Number(viewport?.innerHeight || documentRoot?.documentElement?.clientHeight || 768)),
    };
  }

  function nextFrame() {
    return new Promise((resolve) => {
      if (typeof viewport?.requestAnimationFrame === "function") {
        viewport.requestAnimationFrame(() => resolve());
        return;
      }
      resolve();
    });
  }

  function currentStep() {
    return steps[stepIndex] || null;
  }

  function targetForStep(step) {
    const target = typeof step?.target === "function" ? step.target() : step?.target;
    return isElement(target) ? target : null;
  }

  function targetIsOutsideViewport(target) {
    if (!target || typeof target.getBoundingClientRect !== "function") {
      return false;
    }
    const rect = target.getBoundingClientRect();
    const { width, height } = viewportSize();
    return (
      Number(rect?.width || 0) <= 0
      || Number(rect?.height || 0) <= 0
      || Number(rect?.left || 0) < 8
      || Number(rect?.top || 0) < 8
      || Number(rect?.right || 0) > width - 8
      || Number(rect?.bottom || 0) > height - 8
    );
  }

  function setCardPosition(position, { remember = false } = {}) {
    if (!isElement(tourCard)) {
      return null;
    }
    const { width: viewportWidth, height: viewportHeight } = viewportSize();
    const constrained = constrainCardPosition(
      position,
      tourCard.getBoundingClientRect(),
      viewportWidth,
      viewportHeight,
    );
    tourCard.style.left = `${Math.round(constrained.left)}px`;
    tourCard.style.top = `${Math.round(constrained.top)}px`;
    if (remember) {
      manualCardPosition = constrained;
    }
    return constrained;
  }

  function positionCard(defaultPosition) {
    const position = setCardPosition(manualCardPosition || defaultPosition);
    if (manualCardPosition && position) {
      manualCardPosition = position;
    }
    tourCard.style.visibility = "visible";
  }

  function positionTour() {
    if (!active || !isElement(tourHighlight) || !isElement(tourCard)) {
      return;
    }

    const target = targetForStep(currentStep());
    const { width: viewportWidth, height: viewportHeight } = viewportSize();
    if (!target) {
      tourHighlight.hidden = true;
      const cardRect = tourCard.getBoundingClientRect();
      const left = Math.max(16, (viewportWidth - Number(cardRect.width || 380)) / 2);
      const top = Math.max(16, (viewportHeight - Number(cardRect.height || 260)) / 2);
      positionCard({ left, top });
      return;
    }

    const targetRect = normalizeRect(
      target.getBoundingClientRect(),
      viewportWidth,
      viewportHeight,
    );
    if (!targetRect.width || !targetRect.height) {
      tourHighlight.hidden = true;
      const cardRect = tourCard.getBoundingClientRect();
      positionCard({
        left: Math.max(16, (viewportWidth - Number(cardRect.width || 380)) / 2),
        top: Math.max(16, (viewportHeight - Number(cardRect.height || 260)) / 2),
      });
      return;
    }

    tourHighlight.hidden = false;
    tourHighlight.style.left = `${Math.round(targetRect.left)}px`;
    tourHighlight.style.top = `${Math.round(targetRect.top)}px`;
    tourHighlight.style.width = `${Math.round(targetRect.width)}px`;
    tourHighlight.style.height = `${Math.round(targetRect.height)}px`;

    const cardPosition = positionNearTarget(
      targetRect,
      tourCard.getBoundingClientRect(),
      viewportWidth,
      viewportHeight,
    );
    positionCard(cardPosition);
  }

  function renderStepCopy(step) {
    if (isElement(tourStepLabel)) {
      const section = String(step?.section || "").trim();
      tourStepLabel.textContent = section
        ? `${section} · ${stepIndex + 1} of ${steps.length}`
        : `Step ${stepIndex + 1} of ${steps.length}`;
    }
    if (isElement(tourTitle)) {
      tourTitle.textContent = step?.title || "Sprechly tour";
    }
    if (isElement(tourDescription)) {
      tourDescription.textContent = step?.description || "";
    }
    if (isElement(tourDetails)) {
      const details = Array.isArray(step?.details) ? step.details : [];
      tourDetails.hidden = details.length === 0;
      tourDetails.replaceChildren();
      details.forEach((detail) => {
        const item = documentRoot?.createElement?.("li");
        const label = documentRoot?.createElement?.("strong");
        const description = documentRoot?.createElement?.("span");
        if (!item || !label || !description) {
          return;
        }
        item.className = "app-tour-detail";
        label.textContent = detail?.label || "";
        description.textContent = detail?.description || "";
        item.append(label, description);
        tourDetails.append(item);
      });
    }
    if (isElement(tourProgressFill)) {
      tourProgressFill.style.width = `${((stepIndex + 1) / steps.length) * 100}%`;
    }
    if (isElement(tourBackButton)) {
      const hideBackButton = stepIndex === 0;
      if (
        hideBackButton
        && documentRoot?.activeElement === tourBackButton
        && isElement(tourNextButton)
      ) {
        tourNextButton.focus({ preventScroll: true });
      }
      tourBackButton.hidden = hideBackButton;
    }
    if (isElement(tourNextButton)) {
      tourNextButton.textContent = stepIndex === steps.length - 1 ? "Finish" : "Next";
    }
  }

  async function showStep(nextIndex, { focusNext = false } = {}) {
    if (!active || !steps.length) {
      return;
    }

    stepIndex = clamp(nextIndex, 0, steps.length - 1);
    const step = currentStep();
    const requestId = ++renderRequestId;
    if (isElement(tourHighlight)) {
      tourHighlight.hidden = true;
    }
    renderStepCopy(step);

    try {
      await prepareStep(step, stepIndex);
    } catch (_error) {
      // Keep the tour usable if an optional tab refresh fails.
    }
    if (!active || requestId !== renderRequestId) {
      return;
    }

    const target = targetForStep(step);
    const { width: viewportWidth } = viewportSize();
    if (
      target
      && (
        (step?.scrollOnSmallScreen && viewportWidth <= 720)
        || targetIsOutsideViewport(target)
      )
      && typeof target.scrollIntoView === "function"
    ) {
      target.scrollIntoView({ block: "center", inline: "nearest", behavior: "auto" });
    }

    await nextFrame();
    await nextFrame();
    if (!active || requestId !== renderRequestId) {
      return;
    }

    positionTour();
    if (focusNext && isElement(tourNextButton)) {
      tourNextButton.focus({ preventScroll: true });
    }
  }

  async function end(reason = "skipped") {
    if (!active || ending) {
      return;
    }

    ending = true;
    active = false;
    finishDrag();
    manualCardPosition = null;
    renderRequestId += 1;
    if (isElement(tourRoot)) {
      tourRoot.hidden = true;
      tourRoot.setAttribute("aria-hidden", "true");
    }
    if (isElement(tourHighlight)) {
      tourHighlight.hidden = true;
    }
    if (isElement(tourCard)) {
      tourCard.style.visibility = "hidden";
    }
    if (isElement(appShell)) {
      appShell.inert = appShellWasInert;
    }

    try {
      await onEnd({ reason, stepIndex });
    } finally {
      const focusTarget = returnFocusTarget;
      returnFocusTarget = null;
      ending = false;
      if (
        isElement(focusTarget)
        && documentRoot?.contains?.(focusTarget)
        && !focusTarget.hidden
        && !("disabled" in focusTarget && focusTarget.disabled)
      ) {
        await nextFrame();
        focusTarget.focus({ preventScroll: true });
      }
    }
  }

  async function next() {
    if (!active || ending) {
      return;
    }
    if (stepIndex >= steps.length - 1) {
      await end("completed");
      return;
    }
    await showStep(stepIndex + 1);
  }

  async function back() {
    if (!active || ending || stepIndex === 0) {
      return;
    }
    await showStep(stepIndex - 1);
  }

  async function start({
    focusTarget = documentRoot?.activeElement || null,
    markSeen = true,
  } = {}) {
    if (active || ending || !steps.length || !isElement(tourRoot) || !isElement(tourCard)) {
      return false;
    }

    active = true;
    manualCardPosition = null;
    dragState = null;
    returnFocusTarget = isElement(focusTarget) ? focusTarget : null;
    if (isElement(appShell)) {
      appShellWasInert = Boolean(appShell.inert);
      appShell.inert = true;
    }
    tourRoot.hidden = false;
    tourRoot.setAttribute("aria-hidden", "false");
    tourCard.style.visibility = "hidden";
    if (markSeen) {
      markAppTourSeen(storage);
    }

    await showStep(0, { focusNext: true });
    return true;
  }

  function handleKeydown(event) {
    if (!active || event.defaultPrevented) {
      return;
    }

    if (event.key === "Escape") {
      event.preventDefault();
      void end("skipped");
      return;
    }
    if (event.key === "ArrowRight") {
      event.preventDefault();
      void next();
      return;
    }
    if (event.key === "ArrowLeft" && stepIndex > 0) {
      event.preventDefault();
      void back();
      return;
    }
    if (["PageUp", "PageDown", "Home", "End"].includes(event.key)) {
      event.preventDefault();
      return;
    }
    if (event.key !== "Tab") {
      return;
    }

    const controls = focusableTourControls(refs);
    if (!controls.length) {
      event.preventDefault();
      tourCard.focus({ preventScroll: true });
      return;
    }

    const currentIndex = controls.indexOf(documentRoot?.activeElement);
    const nextIndex = event.shiftKey
      ? (currentIndex <= 0 ? controls.length - 1 : currentIndex - 1)
      : (currentIndex === controls.length - 1 ? 0 : currentIndex + 1);
    event.preventDefault();
    controls[nextIndex].focus({ preventScroll: true });
  }

  function handleViewportChange() {
    if (active) {
      positionTour();
    }
  }

  function handleBackgroundScroll(event) {
    if (!active) {
      return;
    }
    if (isElement(tourCard) && tourCard.contains?.(event.target)) {
      return;
    }
    event.preventDefault();
  }

  function handleDragStart(event) {
    if (!active || !isElement(tourCard)) {
      return;
    }
    if (event?.button !== undefined && event.button !== 0) {
      return;
    }
    const startX = Number(event?.clientX);
    const startY = Number(event?.clientY);
    if (!Number.isFinite(startX) || !Number.isFinite(startY)) {
      return;
    }

    const cardRect = tourCard.getBoundingClientRect();
    dragState = {
      pointerId: event?.pointerId,
      startX,
      startY,
      startLeft: Number(cardRect.left) || 0,
      startTop: Number(cardRect.top) || 0,
    };
    manualCardPosition = {
      left: dragState.startLeft,
      top: dragState.startTop,
    };
    event.preventDefault?.();
    event.stopPropagation?.();
    tourDragHandle?.setPointerCapture?.(event.pointerId);
    tourCard.classList?.add("is-dragging");
  }

  function handleDragMove(event) {
    if (!active || !dragState) {
      return;
    }
    if (
      dragState.pointerId !== undefined
      && event?.pointerId !== undefined
      && event.pointerId !== dragState.pointerId
    ) {
      return;
    }
    const clientX = Number(event?.clientX);
    const clientY = Number(event?.clientY);
    if (!Number.isFinite(clientX) || !Number.isFinite(clientY)) {
      return;
    }
    event.preventDefault?.();
    setCardPosition({
      left: dragState.startLeft + clientX - dragState.startX,
      top: dragState.startTop + clientY - dragState.startY,
    }, { remember: true });
  }

  function finishDrag(event = null) {
    if (!dragState) {
      return;
    }
    const pointerId = dragState.pointerId;
    dragState = null;
    if (pointerId !== undefined && tourDragHandle?.hasPointerCapture?.(pointerId)) {
      tourDragHandle.releasePointerCapture(pointerId);
    }
    event?.preventDefault?.();
    tourCard?.classList?.remove("is-dragging");
  }

  function handleDragKeydown(event) {
    const directions = {
      ArrowLeft: [-1, 0],
      ArrowRight: [1, 0],
      ArrowUp: [0, -1],
      ArrowDown: [0, 1],
    };
    const direction = directions[event?.key];
    if (!active || !direction || !isElement(tourCard)) {
      return;
    }
    event.preventDefault?.();
    event.stopPropagation?.();
    const distance = event.shiftKey ? 40 : 12;
    const cardRect = tourCard.getBoundingClientRect();
    setCardPosition({
      left: Number(cardRect.left || 0) + (direction[0] * distance),
      top: Number(cardRect.top || 0) + (direction[1] * distance),
    }, { remember: true });
  }

  function handleSkip() {
    void end("skipped");
  }

  function handleBack() {
    void back();
  }

  function handleNext() {
    void next();
  }

  tourSkipButton?.addEventListener?.("click", handleSkip);
  tourBackButton?.addEventListener?.("click", handleBack);
  tourNextButton?.addEventListener?.("click", handleNext);
  tourDragHandle?.addEventListener?.("pointerdown", handleDragStart);
  tourDragHandle?.addEventListener?.("keydown", handleDragKeydown);
  tourRoot?.addEventListener?.("wheel", handleBackgroundScroll, { passive: false });
  tourRoot?.addEventListener?.("touchmove", handleBackgroundScroll, { passive: false });
  documentRoot?.addEventListener?.("keydown", handleKeydown);
  documentRoot?.addEventListener?.("pointermove", handleDragMove);
  documentRoot?.addEventListener?.("pointerup", finishDrag);
  documentRoot?.addEventListener?.("pointercancel", finishDrag);
  viewport?.addEventListener?.("resize", handleViewportChange);
  viewport?.addEventListener?.("scroll", handleViewportChange, true);

  return {
    back,
    end,
    isActive: () => active,
    next,
    shouldAutoStart: () => !appTourHasBeenSeen(storage),
    start,
    destroy() {
      tourSkipButton?.removeEventListener?.("click", handleSkip);
      tourBackButton?.removeEventListener?.("click", handleBack);
      tourNextButton?.removeEventListener?.("click", handleNext);
      tourDragHandle?.removeEventListener?.("pointerdown", handleDragStart);
      tourDragHandle?.removeEventListener?.("keydown", handleDragKeydown);
      tourRoot?.removeEventListener?.("wheel", handleBackgroundScroll);
      tourRoot?.removeEventListener?.("touchmove", handleBackgroundScroll);
      documentRoot?.removeEventListener?.("keydown", handleKeydown);
      documentRoot?.removeEventListener?.("pointermove", handleDragMove);
      documentRoot?.removeEventListener?.("pointerup", finishDrag);
      documentRoot?.removeEventListener?.("pointercancel", finishDrag);
      viewport?.removeEventListener?.("resize", handleViewportChange);
      viewport?.removeEventListener?.("scroll", handleViewportChange, true);
    },
  };
}
