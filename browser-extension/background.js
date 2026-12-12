// Sprechly Basket: keeps words picked up while browsing until Sprechly is
// running, then hands them to its vocabulary basket (/api/vocab/basket/add).

const DEFAULT_SERVER = "http://127.0.0.1:8000";
const MAX_WORD_LENGTH = 200;
const MAX_SENTENCE_LENGTH = 1000;
const REQUEST_TIMEOUT_MS = 4000;
const MENU_ID = "sprechly-save-selection";
const MENU_WORD_ID = "sprechly-save-word";
const ALARM_NAME = "sprechly-send";

// Pages hyphenate long words with invisible characters; they must not end up in a saved word.
const INVISIBLE = /[\u00AD\u200B-\u200D\u2060\uFEFF]/g;

function cleanText(value) {
  return String(value ?? "").replace(INVISIBLE, "").replace(/\s+/g, " ").trim();
}

function wordKey(word) {
  return word.toLocaleLowerCase("de").replaceAll("ß", "ss");
}

// Only a loopback address is accepted, which is all the host permissions cover.
function normalizeServer(value) {
  const text = cleanText(value) || DEFAULT_SERVER;
  let url;
  try {
    url = new URL(text.includes("://") ? text : `http://${text}`);
  } catch {
    return null;
  }
  if (url.protocol !== "http:" || !["127.0.0.1", "localhost"].includes(url.hostname)) return null;
  return url.origin;
}

async function getServer() {
  const { server } = await chrome.storage.local.get("server");
  return normalizeServer(server) || DEFAULT_SERVER;
}

async function getPending() {
  const { pending } = await chrome.storage.local.get("pending");
  return Array.isArray(pending) ? pending : [];
}

async function setPending(items) {
  await chrome.storage.local.set({ pending: items });
  await updateBadge(items.length);
}

// The badge counts the waiting words, and the retry alarm only runs while there are some.
async function updateBadge(count) {
  await chrome.action.setBadgeBackgroundColor({ color: "#2f6f5e" });
  await chrome.action.setBadgeText({ text: count ? String(count) : "" });
  if (!count) await chrome.alarms.clear(ALARM_NAME);
  else if (!(await chrome.alarms.get(ALARM_NAME))) chrome.alarms.create(ALARM_NAME, { periodInMinutes: 1 });
}

// Storage changes run one after another so two saves cannot overwrite each other.
let storageQueue = Promise.resolve();
function serial(task) {
  const run = storageQueue.then(task, task);
  storageQueue = run.catch(() => {});
  return run;
}

function addWord(word, sentence = "") {
  const text = cleanText(word).slice(0, MAX_WORD_LENGTH);
  let note = cleanText(sentence).slice(0, MAX_SENTENCE_LENGTH);
  if (note === text) note = "";
  if (!text) return Promise.resolve({ added: false });
  return serial(async () => {
    const pending = await getPending();
    const existing = pending.find((item) => wordKey(item.word) === wordKey(text));
    if (existing) {
      if (note) existing.sentence = note;
      await setPending(pending);
      return { added: false };
    }
    pending.unshift({
      id: crypto.randomUUID(),
      word: text,
      sentence: note,
      created_at: new Date().toISOString(),
    });
    await setPending(pending);
    return { added: true };
  });
}

function clearSentence(id) {
  return serial(async () => {
    const pending = await getPending();
    const item = pending.find((entry) => entry.id === id);
    if (item) item.sentence = "";
    await setPending(pending);
  });
}

function removeWord(id) {
  return serial(async () => {
    const pending = await getPending();
    await setPending(pending.filter((item) => item.id !== id));
  });
}

// A response can be lost after the basket write. Remember which sentence may
// have arrived, without retaining its text after the learner removes it.
async function sentenceHash(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
}

function prepareSend(server, basket) {
  return serial(async () => {
    const pending = await getPending();
    const replaceIds = [];
    for (const item of pending) {
      const remote = basket.find(entry => wordKey(entry.word) === wordKey(item.word));
      if (item.sentence) {
        item.attempt = { server, hash: await sentenceHash(item.sentence) };
        item.replace_id = remote?.id;
      } else if (remote?.id && (!item.replace_id || remote.id === item.replace_id)) {
        const matches = item.attempt
          ? item.attempt.server === server && item.attempt.hash === await sentenceHash(remote.sentence || "")
          : item.replace_id === remote.id; // A clear queued by 0.1.3.
        if (matches) replaceIds.push(remote.id);
      }
    }
    if (pending.some(item => item.sentence)) await chrome.storage.local.set({ pending });
    return { pending, replaceIds };
  });
}

function acknowledgeSentWords(sent, basket) {
  const byId = new Map(sent.map((item) => [item.id, item]));
  return serial(async () => {
    const remaining = [];
    let unconfirmed = 0;
    for (const item of await getPending()) {
      const previous = byId.get(item.id);
      if (previous?.word === item.word) {
        const remote = basket.find(entry => wordKey(entry.word) === wordKey(item.word));
        if (previous.sentence === item.sentence) {
          // A plain word may keep an existing sentence. An explicit clear must be visible.
          const wordOnly = !item.sentence && !item.attempt && !item.replace_id;
          if (remote && (wordOnly || cleanText(remote.sentence) === item.sentence)) continue;
          unconfirmed++;
        } else if (!item.sentence && remote?.sentence === previous.sentence) {
          item.replace_id = remote.id;
        }
      }
      remaining.push(item);
    }
    await setPending(remaining);
    return unconfirmed;
  });
}

async function request(url, options = {}) {
  const response = await fetch(url, { ...options, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  return { ok: response.ok, body };
}

// Sends everything waiting. Returns { state, sent } where state is
// "empty", "sent", "offline" (Sprechly is not running there) or "error".
async function sendPending() {
  if (!(await getPending()).length) return { state: "empty", sent: 0 };
  const server = await getServer();
  let result, pending;
  try {
    // Something else may be listening on the port; only Sprechly answers with a basket.
    const probe = await request(`${server}/api/vocab/basket`);
    if (!probe.ok || !Array.isArray(probe.body?.items)) return { state: "offline", sent: 0 };
    const prepared = await prepareSend(server, probe.body.items);
    pending = prepared.pending;
    if (!pending.length) return { state: "empty", sent: 0 };
    result = await request(`${server}/api/vocab/basket/add`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        words: pending.map((item) => item.word),
        sentences: pending.map((item) => item.sentence || ""),
        ...(prepared.replaceIds.length ? { replace_ids: prepared.replaceIds } : {}),
      }),
    });
    if (!result.ok || !result.body?.ok || !Array.isArray(result.body.items)) {
      return { state: "error", sent: 0, error: cleanText(result.body?.error) || "Sprechly did not accept the words." };
    }
  } catch {
    return { state: "offline", sent: 0 };
  }
  const unconfirmed = await acknowledgeSentWords(pending, result.body.items);
  if (unconfirmed) {
    return {
      state: "error", sent: pending.length - unconfirmed,
      error: "A basket entry differs. Check it in Sprechly. The word is still waiting here.",
    };
  }
  return { state: "sent", sent: pending.length };
}

// Sends run one after another: one asked for during another starts afterwards,
// so it also covers a word saved in the meantime and nothing is posted twice.
let sending = Promise.resolve();
function flush() {
  const run = sending.then(sendPending);
  sending = run.catch(() => {});
  return run;
}

// Runs inside the page: the selected text and the sentence around it.
function readSelection(menuText = "") {
  const tidy = (value) => value.replace(/[\u00AD\u200B-\u200D\u2060\uFEFF]/g, "").replace(/[^\S\n]+/g, " ");
  const selection = window.getSelection();
  const selected = tidy(selection?.toString() || "").trim();
  let word = tidy(menuText).trim() || selected;
  try {
    let text;
    let offset;
    const field = document.activeElement;
    const inField = field && typeof field.value === "string" && typeof field.selectionStart === "number";
    if (inField && field.selectionEnd > field.selectionStart) {
      // A text field's selection is not part of the page's ranges, so it is read from its value.
      const fieldWord = tidy(field.value.slice(field.selectionStart, field.selectionEnd)).trim();
      if (menuText && fieldWord !== word) return { word, sentence: "" };
      word = fieldWord;
      text = tidy(field.value);
      offset = tidy(field.value.slice(0, field.selectionStart)).length;
    } else {
      if (!word) return { word, sentence: "" };
      // Some webmail viewers collapse the selection while the menu is open.
      // In that case only use a unique match in the focused message, never the whole page.
      if (selected && selected !== word) return { word, sentence: "" };
      const range = selected && selection.rangeCount ? selection.getRangeAt(0) : null;
      let block = range ? range.commonAncestorContainer : field;
      if (!block || (!range && (inField || block === document.body || block === document.documentElement))) {
        return { word, sentence: "" };
      }
      if (block.nodeType !== Node.ELEMENT_NODE) block = block.parentElement;
      while (range && block?.parentElement && /^(inline|contents)/.test(getComputedStyle(block).display)) {
        block = block.parentElement;
      }
      if (!block) return { word, sentence: "" };
      // innerText keeps visible line breaks (including <br>) and omits hidden email previews.
      text = tidy(block.innerText ?? block.textContent ?? "");
      offset = text.indexOf(word);
      if (offset < 0) return { word, sentence: "" };
      if (offset !== text.lastIndexOf(word)) {
        if (!range) return { word, sentence: "" };
        // Range offsets refer to the raw DOM. Match occurrences, since rendered offsets differ.
        const lead = document.createRange();
        lead.selectNodeContents(block);
        lead.setEnd(range.startContainer, range.startOffset);
        const parts = text.split(word);
        let before = lead.toString();
        if (parts.length !== tidy(block.textContent).split(word).length) {
          // Hidden newsletter previews can contain extra copies of the word.
          const nodes = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
          const span = document.createRange();
          let visible = "";
          before = "";
          while (nodes.nextNode()) {
            const node = nodes.currentNode;
            span.selectNodeContents(node);
            if (!span.getClientRects().length || getComputedStyle(node.parentElement).visibility !== "visible") continue;
            visible += node.data;
            if (node === range.startContainer) before += node.data.slice(0, range.startOffset);
            else if (lead.intersectsNode(node)) before += node.data;
          }
          if (parts.length !== tidy(visible).split(word).length) return { word, sentence: "" };
        }
        const occurrence = tidy(before).split(word).length;
        offset = parts.slice(0, occurrence).join(word).length;
      }
    }
    if (!word) return { word: "", sentence: "" };
    const windowSize = 1500;
    const start = Math.max(0, offset - windowSize);
    text = text.slice(start, offset + windowSize);
    offset -= start;
    // The segmenter stops after abbreviations and ordinals ("z. B.", "ca.", "3."); join those back.
    // A lone capital only counts inside such a chain, so "Plan B." still ends its sentence.
    const abbreviation =
      /(?:(?:^|[\s(„"])(?:\p{Ll}|\d{1,2}|bzw|ca|Nr|Dr|Prof|evtl|ggf|inkl|sog|vgl|Mio|Mrd|Str)|\s\p{Ll}\.\s?\p{Lu})\.\s*$/u;
    const parts = [];
    for (const part of new Intl.Segmenter("de", { granularity: "sentence" }).segment(text)) {
      const last = parts[parts.length - 1];
      if (last && abbreviation.test(last.text)) last.text += part.segment;
      else parts.push({ index: part.index, text: part.segment });
    }
    const found = parts.find((part) => offset >= part.index && offset < part.index + part.text.length);
    if (!found || !found.text.includes(word)) return { word, sentence: "" };
    let sentence = found.text.trim();
    if (sentence.length > 600) {
      // Some emails have no sentence breaks. Keep a short excerpt around the selected occurrence.
      const at = offset - found.index;
      const left = found.text.slice(0, at);
      const right = found.text.slice(at + word.length);
      const prefix = left.length > 160 ? "… " + left.slice(-160).replace(/^\S*\s*/, "") : left;
      const suffix = right.length > 160 ? right.slice(0, 160).replace(/\s*\S*$/, "") + " …" : right;
      sentence = (prefix + word + suffix).trim();
    }
    return { word, sentence };
  } catch {
    return { word, sentence: "" };
  }
}

async function selectionFromTab(tabId, frameId, menuText = "") {
  if (tabId === undefined || tabId < 0) return null;
  try {
    const target = frameId === undefined ? { tabId, allFrames: true } : { tabId, frameIds: [frameId] };
    // Only the clicked frame should receive the menu selection.
    const args = frameId === undefined ? [] : [menuText];
    const results = await chrome.scripting.executeScript({ target, func: readSelection, args });
    return results.map((entry) => entry.result).find((picked) => picked?.word) || null;
  } catch {
    // Pages the extension may not script (PDF viewer, browser pages, other-site frames).
    return null;
  }
}

async function saveSelection(tab, frameId, fallbackText = "", withSentence = true) {
  const picked = await selectionFromTab(tab?.id, frameId, fallbackText);
  const word = picked?.word || fallbackText;
  if (!cleanText(word)) {
    // A shortcut on a page that cannot be read (PDF viewer, browser pages) has nothing to save.
    await flashBadge("!");
    return;
  }
  await addWord(word, withSentence ? picked?.sentence || "" : "");
  const result = await flush();
  // With Sprechly running the count would vanish at once, so a tick shows the word arrived.
  if (result.state === "sent") await flashBadge("✓");
}

// Shows a mark on the icon for a moment. If the browser stops this script first,
// the next start restores the count.
async function flashBadge(text) {
  await chrome.action.setBadgeText({ text });
  setTimeout(async () => updateBadge((await getPending()).length), 2500);
}

// Runs every time the browser starts this script, so the menu, badge and retry
// alarm also come back after the extension was disabled or updated.
function ensureSetup() {
  // Two entries, so the browser groups them in a submenu named after the extension.
  // Creating an entry that is still there fails harmlessly; reading lastError says so.
  const ignoreExisting = () => void chrome.runtime.lastError;
  chrome.contextMenus.create({ id: MENU_WORD_ID, title: "Save “%s”", contexts: ["selection"] }, ignoreExisting);
  chrome.contextMenus.create(
    { id: MENU_ID, title: "Save “%s” with its sentence", contexts: ["selection"] },
    ignoreExisting,
  );
  getPending().then((pending) => updateBadge(pending.length));
  flush();
}

ensureSetup();

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId !== MENU_ID && info.menuItemId !== MENU_WORD_ID) return;
  saveSelection(tab, info.frameId, info.selectionText, info.menuItemId === MENU_ID);
});

chrome.commands.onCommand.addListener(async (command, tab) => {
  if (command !== "save-selection" && command !== "save-word") return;
  const target = tab || (await chrome.tabs.query({ active: true, currentWindow: true }))[0];
  saveSelection(target, undefined, "", command === "save-selection");
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) flush();
});

async function handleMessage(message) {
  switch (message?.type) {
    case "state":
      return { pending: await getPending(), server: await getServer() };
    case "add":
      await addWord(message.word, message.sentence);
      return { pending: await getPending() };
    case "clear-sentence":
      await clearSentence(message.id);
      return { pending: await getPending() };
    case "remove":
      await removeWord(message.id);
      return { pending: await getPending() };
    case "send": {
      const result = await flush();
      return { ...result, pending: await getPending() };
    }
    case "set-server": {
      const server = normalizeServer(message.server);
      if (!server) return { error: "Use a local address such as http://127.0.0.1:8000." };
      await chrome.storage.local.set({ server });
      return { server };
    }
    default:
      return { error: "Unknown request." };
  }
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  handleMessage(message).then(sendResponse, (error) => sendResponse({ error: String(error?.message || error) }));
  return true;
});
