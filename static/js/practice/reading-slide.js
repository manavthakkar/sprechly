import { animateFeedback, SLIDE_MS } from "../motion.js";

// Runs a change to the Practice reading column (expanding the text or cards,
// hiding the transcript or the English), then slides each part from where it was on screen.
// A quick second press continues from mid-move.
export function createReadingSlide({ column, onLayoutChange = () => {} }) {
  const textPanel = column.querySelector(".practice-text-panel");
  let frame = 0;
  let moves = [];
  let leaving = [];

  function parts() {
    return [...column.children, ...textPanel.children].filter((part) => part !== textPanel);
  }

  function measure(part) {
    const { top, height } = part.getBoundingClientRect();
    const { display, opacity, clipPath } = window.getComputedStyle(part);
    return {
      top,
      // Mid-slide, the speech text may be clipped at the bottom.
      height: height - (Number.parseFloat(clipPath?.split(" ")[2]) || 0) * (column.currentCSSZoom || 1),
      offsetTop: part.offsetTop,
      offsetLeft: part.offsetLeft,
      width: part.offsetWidth,
      display,
      opacity,
    };
  }

  function stop() {
    window.cancelAnimationFrame(frame);
    moves.forEach((move) => move.cancel());
    moves = [];
    leaving.forEach((part) => part.removeAttribute("style"));
    leaving = [];
    column.classList.remove("is-sliding");
  }

  function animate(part, keyframes) {
    const move = animateFeedback(part, keyframes, SLIDE_MS);
    if (move) moves.push(move);
    return move;
  }

  // The title row comes and goes upwards, the transcript and English pane downwards.
  function offscreen(part, height) {
    return part.classList.contains("practice-status-row") ? `0 ${-height}px` : `0 ${height}px`;
  }

  function leave(part, from, zoom) {
    const height = from.height / zoom;
    // Out of the layout, but still drawn where it was. Its own rules hide it with !important.
    leaving.push(part);
    part.style.setProperty("display", from.display, "important");
    Object.assign(part.style, {
      position: "absolute",
      top: `${from.offsetTop}px`,
      left: `${from.offsetLeft}px`,
      width: `${from.width}px`,
      height: `${height}px`,
      margin: "0",
      pointerEvents: "none",
    });
    const shift = (from.top - part.getBoundingClientRect().top) / zoom;
    animate(part, [
      { opacity: from.opacity, translate: `0 ${shift}px` },
      { opacity: 0, translate: offscreen(part, height) },
    ]);
  }

  function move(part, from, to, zoom) {
    const shift = (from.top - to.top) / zoom;
    const extra = (from.height - to.height) / zoom;
    if (!shift && !extra && from.opacity === to.opacity) return;
    const keyframes = [
      { translate: `0 ${shift}px`, opacity: from.opacity },
      { translate: "0 0", opacity: to.opacity },
    ];
    const speechText = part.classList.contains("speech-session");
    if (speechText && extra < 0) {
      // Uncover the longer text from the top down; it would show through the English pane.
      keyframes[0].clipPath = `inset(0 0 ${-extra}px)`;
      keyframes[1].clipPath = "inset(0 0 0px)";
    } else if (extra) {
      // The margin makes up for the height, so the parts below stay put.
      const styles = window.getComputedStyle(part);
      const margin = Number.parseFloat(styles.marginBottom) || 0;
      Object.assign(keyframes[0], { flex: "0 0 auto", height: `${from.height / zoom}px`, marginBottom: `${margin - extra}px` });
      Object.assign(keyframes[1], { flex: "0 0 auto", height: `${to.height / zoom}px`, marginBottom: `${margin}px` });
      if (speechText) {
        // Padding makes up for it too, so the text keeps its scroll range and position.
        const padding = Number.parseFloat(styles.paddingBottom) || 0;
        keyframes[0].paddingBottom = `${padding + extra}px`;
        keyframes[1].paddingBottom = `${padding}px`;
      }
    }
    animate(part, keyframes);
  }

  return function slide(change) {
    const before = new Map(parts().map((part) => [part, measure(part)]));
    stop();
    change();
    // The change sizes the column in a frame it requested just above, so this
    // runs after that and before anything is painted.
    frame = window.requestAnimationFrame(() => {
      const zoom = column.currentCSSZoom || 1;
      const after = new Map(parts().map((part) => [part, measure(part)]));
      for (const [part, to] of after) {
        const from = before.get(part);
        if (from?.height && to.height) {
          move(part, from, to, zoom);
        } else if (from?.height) {
          leave(part, from, zoom);
        } else if (from && to.height) {
          animate(part, [
            { opacity: 0, translate: offscreen(part, to.height / zoom) },
            { opacity: to.opacity, translate: "0 0" },
          ]);
        }
      }
      // Reduced motion: nothing moves, so nothing may linger either.
      if (!moves.length) {
        stop();
        return;
      }
      column.classList.add("is-sliding");
      moves[0].onfinish = () => {
        stop();
        // Text fitted during the slide was measured against a moving card.
        onLayoutChange();
      };
    });
  };
}
