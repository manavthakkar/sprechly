// Click a word in YouTube's German captions to save it. Hovering the captions pauses the video.

const WORD = /[\p{L}\p{M}\p{N}]+(?:[-'’][\p{L}\p{M}\p{N}]+)*/gu;
const DRAG_PX = 5;

const box = document.createElement("div");
box.className = "sprechly-caption-box";
const note = document.createElement("div");
note.className = "sprechly-caption-note";
note.setAttribute("role", "status");
box.append(note);

let hovered = null; // the player whose captions are under the pointer
let paused = null; // the video this script paused
let pressed = null;
let last = { x: -1, y: -1 };
let noteTimer;

// YouTube's own script knows the caption language; youtube-language.js answers while this event runs.
function hasGermanCaptions(player) {
  player.dispatchEvent(new CustomEvent("sprechly-caption-language", { bubbles: true }));
  return /^de\b/.test(player.dataset.sprechlyCaptions || "");
}

function germanPlayerAt(target) {
  const player = target.closest?.(".caption-window")?.closest(".html5-video-player");
  return player && hasGermanCaptions(player) ? player : null;
}

function wordAt(player, x, y) {
  const range = document.createRange();
  for (const segment of player.querySelectorAll(".ytp-caption-segment")) {
    const nodes = document.createTreeWalker(segment, NodeFilter.SHOW_TEXT);
    while (nodes.nextNode()) {
      for (const match of nodes.currentNode.data.matchAll(WORD)) {
        if (!/\p{L}/u.test(match[0])) continue;
        range.setStart(nodes.currentNode, match.index);
        range.setEnd(nodes.currentNode, match.index + match[0].length);
        for (const rect of range.getClientRects()) {
          if (x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom) return { word: match[0], rect };
        }
      }
    }
  }
  return null;
}

function mark(player, hit) {
  player.classList.toggle("sprechly-caption-word", Boolean(hit));
  box.classList.toggle("is-word", Boolean(hit));
  if (!hit) return;
  // Inside the player, so it also shows in fullscreen.
  if (box.parentElement !== player) player.append(box);
  const frame = player.getBoundingClientRect();
  box.style.left = `${hit.rect.left - frame.left}px`;
  box.style.top = `${hit.rect.top - frame.top}px`;
  box.style.width = `${hit.rect.width}px`;
  box.style.height = `${hit.rect.height}px`;
}

function showNote(text) {
  note.textContent = text;
  clearTimeout(noteTimer);
  noteTimer = setTimeout(() => (note.textContent = ""), 1800);
}

// When YouTube hides its controls, the captions slide away from a resting pointer. youtube.css
// holds them where they are.
function hold(player, caption) {
  const { marginTop, marginBottom } = getComputedStyle(caption);
  player.style.setProperty("--sprechly-caption-top", marginTop);
  player.style.setProperty("--sprechly-caption-bottom", marginBottom);
  player.dataset.sprechlyHold = "";
}

function enter(player, target) {
  if (hovered === player) return;
  leave();
  hovered = player;
  hold(player, target.closest(".caption-window"));
  const video = player.querySelector("video");
  if (video && !video.paused) {
    video.pause();
    paused = video;
  }
}

function leave() {
  if (!hovered) return;
  mark(hovered, null);
  delete hovered.dataset.sprechlyHold;
  hovered = null;
  const video = paused;
  paused = null;
  video?.play().catch(() => {});
}

async function save(word) {
  try {
    const added = await chrome.runtime.sendMessage({ type: "add", word });
    if (added?.error) throw new Error(added.error);
    showNote(`Saved ${word}`);
    // The background script keeps the word and retries if Sprechly is not running.
    await chrome.runtime.sendMessage({ type: "send" });
  } catch {
    // An updated or reloaded extension loses contact with pages that were already open.
    showNote("Not saved. Reload this page.");
  }
}

document.addEventListener("mousemove", (event) => {
  // Browsers repeat the last position when a caption appears under a resting pointer.
  if (event.clientX === last.x && event.clientY === last.y) return;
  last = { x: event.clientX, y: event.clientY };
  if (event.buttons) {
    // Dragging the captions: YouTube places them itself.
    if (hovered) delete hovered.dataset.sprechlyHold;
    return;
  }
  const player = germanPlayerAt(event.target);
  if (!player) return leave();
  enter(player, event.target);
  mark(player, wordAt(player, event.clientX, event.clientY));
}, true);

document.documentElement.addEventListener("mouseleave", leave);

// Playing again by hand takes over from the hover pause. The event can arrive late, when the
// pointer is already back on the captions and the video is paused again.
document.addEventListener("play", (event) => {
  if (!event.target.paused) paused = null;
}, true);

document.addEventListener("mousedown", (event) => {
  pressed = { x: event.clientX, y: event.clientY };
}, true);

document.addEventListener("click", (event) => {
  if (event.button !== 0 || !pressed) return;
  if (Math.hypot(event.clientX - pressed.x, event.clientY - pressed.y) > DRAG_PX) return;
  const player = germanPlayerAt(event.target);
  const hit = player && wordAt(player, event.clientX, event.clientY);
  if (!hit) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  // A caption can appear under a resting pointer, so a click may come without a move before it.
  enter(player, event.target);
  mark(player, hit);
  save(hit.word);
}, true);
