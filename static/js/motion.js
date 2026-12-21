// How long the top bar and the parts of Practice take to slide.
export const SLIDE_MS = 220;

// Play feedback on the action itself, so rebuilding a panel can't replay it.
export function animateFeedback(element, keyframes, duration) {
  if (!element?.animate || globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
    return null;
  }
  return element.animate(keyframes, { duration, easing: "ease-out" });
}

export function popIcon(element) {
  animateFeedback(element, [
    { scale: "0.65" },
    { scale: "1.18", offset: 0.45 },
    { scale: "1" },
  ], 240);
}

export function revealMeaning(element) {
  animateFeedback(element, [
    { opacity: 0, translate: "0 6px" },
    { opacity: 1, translate: "0 0" },
  ], 180);
}
