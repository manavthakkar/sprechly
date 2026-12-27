// Finds what changed between the learner's text and the corrected one, and
// which remark explains each change.

const TOKEN_RE = /[\p{L}\p{N}]+|[^\s\p{L}\p{N}]/gu;
const WORD_RE = /^[\p{L}\p{N}]/u;
const ARROW_RE = /→|⇒|⟶|⟹|➔|➜|➡|->|=>|\bshould be\b/gu;
const QUOTED = "(?:„([^“”\"]+)[“”\"]|\"([^\"]+)\"|“([^”]+)”|»([^«]+)«|«([^»]+)»|‚([^‘’]+)[‘’]|'(.+?)'(?!\\p{L}))";
const QUOTED_BEFORE_RE = new RegExp(`${QUOTED}\\s*$`, "u");
const QUOTED_AFTER_RE = new RegExp(`^\\s*${QUOTED}`, "u");
// Without quotes, a phrase ends at the punctuation around the explanation.
const PHRASE_STOP_RE = /[:;(–—\n]|\s-\s/u;

function tokens(text) {
  return Array.from(String(text || "").matchAll(TOKEN_RE), (match) => ({
    text: match[0].replace(/[„“”»«]/gu, "\"").replace(/[’‘‚]/gu, "'"),
    start: match.index,
    end: match.index + match[0].length,
  }));
}

// changed[j]: corrected token j is new.
// matches[i]: the corrected token that entry token i became, or -1.
function compareTokens(before, after) {
  const width = after.length + 1;
  const lengths = new Uint32Array((before.length + 1) * width);
  for (let i = before.length - 1; i >= 0; i -= 1) {
    for (let j = after.length - 1; j >= 0; j -= 1) {
      lengths[i * width + j] = before[i].text === after[j].text
        ? lengths[(i + 1) * width + j + 1] + 1
        : Math.max(lengths[(i + 1) * width + j], lengths[i * width + j + 1]);
    }
  }
  const changed = new Array(after.length).fill(false);
  const matches = new Array(before.length).fill(-1);
  let i = 0;
  let j = 0;
  while (i < before.length || j < after.length) {
    if (i < before.length && j < after.length && before[i].text === after[j].text) {
      matches[i] = j;
      i += 1;
      j += 1;
    } else if (j >= after.length || (i < before.length && lengths[(i + 1) * width + j] >= lengths[i * width + j + 1])) {
      i += 1;
    } else {
      changed[j] = true;
      j += 1;
    }
  }
  return { changed, matches };
}

// The words of a phrase, in parts: "lade ich Sie … ein" is two.
function phraseParts(phrase) {
  return phrase.split(/…|\.{3}|\s\/\s/u)
    .map((part) => tokens(part).filter((token) => WORD_RE.test(token.text)).map((token) => token.text.toLowerCase()))
    .filter((words) => words.length);
}

// The „original“ → „correction“ pairs in a remark. An unquoted correction can
// run into the explanation at a comma, so shorter readings follow the longest.
function phrasePairs(remark) {
  const text = String(remark || "");
  return Array.from(text.matchAll(ARROW_RE), (arrow) => {
    const left = text.slice(0, arrow.index);
    const right = text.slice(arrow.index + arrow[0].length);
    const original = (left.match(QUOTED_BEFORE_RE)?.slice(1).find(Boolean) ?? left.split(PHRASE_STOP_RE).at(-1)).trim();
    const quoted = right.match(QUOTED_AFTER_RE)?.slice(1).find(Boolean);
    const correction = (quoted ?? right.split(PHRASE_STOP_RE)[0]).trim();
    const pieces = quoted ? [correction] : correction.split(",");
    return {
      original: phraseParts(original),
      deletedPunctuation: original.slice(0, -1) === correction && /[.,;:!?]$/u.test(original)
        ? original.at(-1) : "",
      corrections: pieces.map((_, index) => phraseParts(pieces.slice(0, pieces.length - index).join(","))),
    };
  });
}

function wordPositions(list) {
  return list.flatMap((token, index) => (
    WORD_RE.test(token.text) ? [{ text: token.text.toLowerCase(), index }] : []
  ));
}

// Keep the parts of each occurrence together, in reading order.
function placements(parts, words, toRange) {
  if (!parts.length) return [];
  const found = [];
  for (let start = 0; start < words.length; start += 1) {
    const ranges = [];
    let at = start;
    for (const part of parts) {
      const matches = () => part.every((word, offset) => words[at + offset]?.text === word);
      if (ranges.length) {
        while (at < words.length && !matches()) at += 1;
      }
      if (!matches()) break;
      const range = toRange(words[at].index, words[at + part.length - 1].index);
      if (!range) break;
      ranges.push({ ...range, length: part.length });
      at += part.length;
    }
    if (ranges.length === parts.length) found.push(ranges);
  }
  return found;
}

function comparison(entryText, correctedText) {
  if (entryText === correctedText) return null;
  const before = tokens(entryText);
  const after = tokens(correctedText);
  // Limit the comparison table to 4 MiB even for long pasted entries.
  if (!before.length || !after.length || (before.length + 1) * (after.length + 1) > 1_048_576) return null;
  if (before.length === after.length && before.every((token, i) => token.text === after[i].text)) return null;
  return { before, after };
}

// Stretches of the corrected text to mark: { start, end, remarks }. The first
// remark is the closest one; a change no remark explains has none.
export function correctionMarks(entryText, correctedText, remarks) {
  const pair = comparison(entryText, correctedText);
  if (!pair) return [];
  const { before, after } = pair;
  const { changed, matches } = compareTokens(before, after);
  const covering = after.map(() => []);

  // What a stretch of the learner's text became: only its changed words, or
  // the words left when something was just removed. Null when nothing changed
  // or the text around it was rewritten too far to tell.
  const becameRange = (firstBefore, lastBefore) => {
    // Some of it, or the words on both sides, must have survived.
    const survived = matches.slice(firstBefore, lastBefore + 1).some((index) => index >= 0)
      || (matches[firstBefore - 1] !== -1 && matches[lastBefore + 1] !== -1);
    if (!survived) return null;
    const previous = matches.slice(0, firstBefore).findLast((index) => index >= 0) ?? -1;
    const next = matches.slice(lastBefore + 1).find((index) => index >= 0) ?? after.length;
    let first = previous + 1;
    let last = next - 1;
    if (first > last || last - first > 2 * (lastBefore - firstBefore + 1) + 1) return null;
    if (changed.slice(first, last + 1).includes(true)) {
      while (!changed[first]) first += 1;
      while (!changed[last]) last -= 1;
      return { first, last };
    }
    return matches.slice(firstBefore, lastBefore + 1).includes(-1) ? { first, last } : null;
  };

  const beforeWords = wordPositions(before);
  const afterWords = wordPositions(after);
  const removed = new Set(beforeWords.filter(({ index }) => matches[index] < 0).map(({ text }) => text));
  const pairs = new Map();
  remarks.forEach((remark, index) => {
    for (const pair of phrasePairs(remark)) {
      const key = JSON.stringify(pair);
      if (!pairs.has(key)) pairs.set(key, { ...pair, indices: [] });
      pairs.get(key).indices.push(index);
    }
  });

  for (const { original, corrections, deletedPunctuation, indices } of pairs.values()) {
    const sources = placements(original, beforeWords, (first, last) => {
      if (!deletedPunctuation) return becameRange(first, last);
      if (before[last + 1]?.text !== deletedPunctuation || matches[last + 1] !== -1) return null;
      // Link the surviving words, even if the next word (such as a signature) changed too.
      if (matches[first] < 0 || matches[last] < 0) return null;
      const next = matches[last] + 1;
      if (changed[next] && !WORD_RE.test(after[next].text)) return null;
      return { first: matches[first], last: matches[last] };
    });
    // An old remark must not move to another change after the learner fixes it.
    if (!sources.length && deletedPunctuation) continue;
    if (!sources.length && original.length && !original.flat().some((word) => removed.has(word))) continue;

    const changes = sources.flat();
    let occurrences = [];
    for (const parts of corrections) {
      // A split phrase can include unchanged words, such as the "ein" in "lade Sie … ein".
      occurrences = placements(parts, afterWords, (first, last) => ({ first, last }))
        .filter((ranges) => ranges.some(({ first, last }) => changes.length
          ? changes.some((range) => range.first <= last && range.last >= first)
          : changed.slice(first, last + 1).includes(true)));
      if (occurrences.length) break;
    }
    if (!occurrences.length && sources.length === 1) occurrences = sources;
    if (occurrences.length > 1 && occurrences.length > sources.length) continue;

    // One remark explains every repeat. Separate remarks for the same pair follow the text.
    occurrences.forEach((ranges, occurrence) => {
      const remark = indices.length === 1 ? indices[0] : indices[occurrence];
      if (remark === undefined) return;
      for (const range of ranges) {
        for (let index = range.first; index <= range.last; index += 1) {
          covering[index].push({ remark, length: range.length });
        }
      }
    });
  }

  const marks = [];
  let previousKey = "";
  after.forEach((token, index) => {
    const linked = [...new Set(
      covering[index].sort((a, b) => a.length - b.length).map((cover) => cover.remark),
    )];
    const key = linked.length ? linked.join() : changed[index] ? "changed" : "";
    if (key && key === previousKey) {
      marks.at(-1).end = token.end;
    } else if (key) {
      marks.push({ start: token.start, end: token.end, remarks: linked });
    }
    previousKey = key;
  });
  return marks;
}

function textNodes(container) {
  // 4 is NodeFilter.SHOW_TEXT.
  const walker = container.ownerDocument.createTreeWalker(container, 4);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  return nodes;
}

// Marks the rendered corrected text and links it to the rendered remarks.
// Returns whether there is anything to mark; with show false nothing is drawn.
export function markCorrections(correctedBox, notesBox, entryText, show = true) {
  if (!correctedBox?.ownerDocument || !notesBox) {
    return false;
  }
  const nodes = textNodes(correctedBox);
  const correctedText = nodes.map((node) => node.data).join("\n");
  if (!show) {
    const pair = comparison(entryText, correctedText);
    if (!pair) return false;
    // A changed text of equal or greater length always has a token to underline.
    if (pair.after.length >= pair.before.length) return true;
  }
  const remarks = [...notesBox.querySelectorAll("li:not(li li)")];
  const marks = correctionMarks(entryText, correctedText, remarks.map((remark) => remark.textContent));
  if (!show || !marks.length) return marks.length > 0;

  let offset = 0;
  for (const node of nodes) {
    const start = offset;
    const end = start + node.data.length;
    offset = end + 1;
    // From the end, so earlier positions in the node stay valid.
    for (const mark of marks.filter((item) => item.start < end && item.end > start).reverse()) {
      const from = Math.max(mark.start - start, 0);
      const target = node.splitText(from);
      target.splitText(Math.min(mark.end, end) - start - from);
      const element = correctedBox.ownerDocument.createElement("mark");
      element.className = "writing-correction";
      if (mark.remarks.length) {
        element.dataset.remarks = mark.remarks.join(" ");
        element.title = remarks[mark.remarks[0]].textContent;
        element.tabIndex = 0;
        element.setAttribute("role", "button");
      }
      target.replaceWith(element);
      element.append(target);
    }
  }
  for (const index of new Set(marks.flatMap((mark) => mark.remarks))) {
    remarks[index].dataset.remark = String(index);
    remarks[index].tabIndex = 0;
    remarks[index].setAttribute("role", "button");
  }
  return true;
}

// A marked phrase leads to its remark, and a remark to its phrases.
export function bindCorrectionLinks(correctedBox, notesBox, { showNotes, showCorrected }) {
  if (!correctedBox?.addEventListener || !notesBox?.addEventListener) {
    return;
  }
  const select = (index, scrollTo) => {
    const remark = notesBox.querySelector(`[data-remark="${index}"]`);
    const phrases = [...correctedBox.querySelectorAll(`[data-remarks~="${index}"]`)];
    for (const box of [correctedBox, notesBox]) {
      box.querySelectorAll(".is-selected").forEach((element) => element.classList.remove("is-selected"));
    }
    [remark, ...phrases].forEach((element) => element?.classList.add("is-selected"));
    const destination = scrollTo === "remark" ? remark : phrases[0];
    destination?.focus({ preventScroll: true });
    destination?.scrollIntoView({ block: "nearest" });
  };
  const bind = (box, selector, open) => {
    box.addEventListener("click", (event) => {
      const target = event.target.closest?.(selector);
      // Selecting text to copy is not a click on the link.
      if (target && box.ownerDocument.getSelection().isCollapsed) open(target);
    });
    box.addEventListener("keydown", (event) => {
      if ((event.key === "Enter" || event.key === " ") && event.target.matches?.(selector)) {
        event.preventDefault();
        open(event.target);
      }
    });
  };
  bind(correctedBox, "[data-remarks]", (mark) => {
    showNotes();
    select(mark.dataset.remarks.split(" ")[0], "remark");
  });
  bind(notesBox, "[data-remark]", (remark) => {
    const index = remark.dataset.remark;
    showCorrected();
    select(index, "phrase");
  });
}
