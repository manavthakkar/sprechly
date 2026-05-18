export const SPEECH_SCROLL_SENSITIVITY_MIN = 5;
export const SPEECH_SCROLL_SENSITIVITY_MAX = 125;
export const SPEECH_SCROLL_SENSITIVITY_STEP = 5;
export const SPEECH_SCROLL_SENSITIVITY_DEFAULT = 100;

const WHEEL_DELTA_LINE = 1;
const WHEEL_DELTA_PAGE = 2;
const WHEEL_LINE_PX = 16;

export function normalizeSpeechScrollSensitivity(value) {
  const numericValue = Number(value);
  if (!Number.isFinite(numericValue)) {
    return SPEECH_SCROLL_SENSITIVITY_DEFAULT;
  }

  const steppedValue = Math.round(numericValue / SPEECH_SCROLL_SENSITIVITY_STEP)
    * SPEECH_SCROLL_SENSITIVITY_STEP;
  return Math.min(
    SPEECH_SCROLL_SENSITIVITY_MAX,
    Math.max(SPEECH_SCROLL_SENSITIVITY_MIN, steppedValue),
  );
}

export function formatSpeechScrollSensitivity(value) {
  return `${normalizeSpeechScrollSensitivity(value)}%`;
}

function wheelDeltaToPixels(delta, deltaMode, pageSize) {
  const numericDelta = Number(delta) || 0;
  if (!numericDelta) {
    return 0;
  }

  if (deltaMode === WHEEL_DELTA_LINE) {
    return numericDelta * WHEEL_LINE_PX;
  }
  if (deltaMode === WHEEL_DELTA_PAGE) {
    return numericDelta * Math.max(1, Number(pageSize) || 1);
  }

  return numericDelta;
}

function elementFromWheelTarget(target) {
  if (!target) {
    return null;
  }
  if (target.nodeType === 1) {
    return target;
  }
  return target.parentElement || null;
}

function elementContains(root, element) {
  if (!root || !element) {
    return false;
  }
  if (typeof root.contains === "function") {
    return root.contains(element);
  }

  let current = element;
  while (current) {
    if (current === root) {
      return true;
    }
    current = current.parentElement || null;
  }
  return false;
}

function scrollOverflowAllows(element, axis) {
  if (typeof globalThis.getComputedStyle !== "function") {
    return true;
  }

  const styles = globalThis.getComputedStyle(element);
  const overflow = axis === "x" ? styles?.overflowX : styles?.overflowY;
  if (!overflow) {
    return true;
  }

  return overflow === "auto" || overflow === "scroll" || overflow === "overlay";
}

function scrollRange(element, axis) {
  const scrollSize = axis === "x" ? Number(element.scrollWidth) : Number(element.scrollHeight);
  const clientSize = axis === "x" ? Number(element.clientWidth) : Number(element.clientHeight);
  return Math.max(0, scrollSize - clientSize);
}

function scrollPosition(element, axis) {
  return axis === "x" ? Number(element.scrollLeft) || 0 : Number(element.scrollTop) || 0;
}

function canScrollAxis(element, axis, delta) {
  if (!delta || !scrollOverflowAllows(element, axis)) {
    return false;
  }

  const maxPosition = scrollRange(element, axis);
  if (maxPosition <= 0) {
    return false;
  }

  const currentPosition = scrollPosition(element, axis);
  return delta > 0
    ? currentPosition < maxPosition
    : currentPosition > 0;
}

function canScrollByWheelDelta(element, deltaX, deltaY) {
  return canScrollAxis(element, "y", deltaY) || canScrollAxis(element, "x", deltaX);
}

function findWheelScrollTarget(event, root) {
  const startElement = elementFromWheelTarget(event?.target);
  if (!elementContains(root, startElement)) {
    return null;
  }

  let current = startElement;
  while (current) {
    if (canScrollByWheelDelta(current, event.deltaX, event.deltaY)) {
      return current;
    }
    if (current === root) {
      break;
    }
    current = current.parentElement || null;
  }
  return null;
}

function clampScrollPosition(element, axis, value) {
  return Math.min(scrollRange(element, axis), Math.max(0, value));
}

function setScaledScrollPosition(element, leftDelta, topDelta) {
  const previousLeft = scrollPosition(element, "x");
  const previousTop = scrollPosition(element, "y");
  if (leftDelta) {
    element.scrollLeft = clampScrollPosition(element, "x", previousLeft + leftDelta);
  }
  if (topDelta) {
    element.scrollTop = clampScrollPosition(element, "y", previousTop + topDelta);
  }
  return previousLeft !== scrollPosition(element, "x") || previousTop !== scrollPosition(element, "y");
}

export function applyScaledWheelScroll(event, root, sensitivity, { active = true } = {}) {
  if (!active || !event || !root || event.ctrlKey || event.cancelable === false) {
    return false;
  }

  const normalizedSensitivity = normalizeSpeechScrollSensitivity(sensitivity);
  if (normalizedSensitivity === SPEECH_SCROLL_SENSITIVITY_DEFAULT) {
    return false;
  }

  const target = findWheelScrollTarget(event, root);
  if (!target) {
    return false;
  }

  const scale = normalizedSensitivity / SPEECH_SCROLL_SENSITIVITY_DEFAULT;
  const leftDelta = wheelDeltaToPixels(event.deltaX, event.deltaMode, target.clientWidth) * scale;
  const topDelta = wheelDeltaToPixels(event.deltaY, event.deltaMode, target.clientHeight) * scale;
  if (!leftDelta && !topDelta) {
    return false;
  }

  const scrolled = setScaledScrollPosition(target, leftDelta, topDelta);
  if (!scrolled) {
    return false;
  }

  if (typeof event.preventDefault === "function") {
    event.preventDefault();
  }
  return true;
}
