import {
  TAGEBUCH_ENTRIES_COLLAPSED_STORAGE_KEY,
  TAGEBUCH_NOTES_OPEN_STORAGE_KEY,
  TAGEBUCH_SPEECH_VOICE_STORAGE_KEY,
  TAGEBUCH_DRAFT_STORAGE_KEY,
  persistBooleanPreference,
  persistStringPreference,
  storedBooleanPreference,
  storedStringPreference,
} from "../preferences.js";

const CORRECTED_HEADING_RE = /^\s{0,3}#{1,6}\s+korrigierter\s+text\s*#*\s*$/iu;
const BETTER_HEADING_RE = /^\s{0,3}#{1,6}\s+bessere\s+version\s*#*\s*$/iu;
const NOTES_HEADING_RE = /^\s{0,3}#{1,6}\s+anmerkungen\s*#*\s*$/iu;
const AUTOSAVE_DELAY_MS = 800;
// How long "Saved" stays in the page header.
const SAVED_STATE_MS = 2500;
const COPIED_FLASH_MS = 2000;
// Audio made before comes back almost at once; the spinner only shows once
// the wait is long enough to be real.
const SPEAK_LOADING_DELAY_MS = 300;

export function tagebuchDateKey(date = new Date()) {
  const year = String(date.getFullYear()).padStart(4, "0");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function tagebuchDateFromKey(value) {
  return new Date(`${String(value || "")}T12:00:00`);
}

export function formatTagebuchDateLabel(dateKey) {
  const key = String(dateKey || "").trim();
  if (!/^\d{4}-\d{2}-\d{2}$/u.test(key)) {
    return "";
  }

  const date = tagebuchDateFromKey(key);
  if (Number.isNaN(date.getTime())) {
    return key;
  }

  try {
    return new Intl.DateTimeFormat("de-DE", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(date);
  } catch {
    return key;
  }
}

export function formatTagebuchShortDateLabel(dateKey) {
  const key = String(dateKey || "").trim();
  if (!/^\d{4}-\d{2}-\d{2}$/u.test(key)) {
    return key;
  }

  const date = tagebuchDateFromKey(key);
  if (Number.isNaN(date.getTime())) {
    return key;
  }

  try {
    return new Intl.DateTimeFormat("de-DE", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    }).format(date);
  } catch {
    return key;
  }
}

const WEEKDAY_LETTERS = ["M", "T", "W", "T", "F", "S", "S"];

// The seven days of the week holding todayKey, Monday first, each marked
// with whether a page was written that day.
export function buildTagebuchWeek(dateKeys, todayKey = tagebuchDateKey()) {
  const written = new Set(Array.isArray(dateKeys) ? dateKeys.map(String) : []);
  const day = tagebuchDateFromKey(todayKey);
  day.setDate(day.getDate() - ((day.getDay() + 6) % 7));
  return WEEKDAY_LETTERS.map((letter) => {
    const key = tagebuchDateKey(day);
    day.setDate(day.getDate() + 1);
    return { key, letter, done: written.has(key), today: key === todayKey };
  });
}

// The card's badge: the day of the month over its short month name.
export function tagebuchBadgeParts(dateKey) {
  const key = String(dateKey || "").trim();
  const date = tagebuchDateFromKey(key);
  if (!/^\d{4}-\d{2}-\d{2}$/u.test(key) || Number.isNaN(date.getTime())) {
    return { day: key, month: "" };
  }

  let month = "";
  try {
    month = new Intl.DateTimeFormat("de-DE", { month: "short" }).format(date).replace(/\.$/u, "");
  } catch {
    month = key.slice(5, 7);
  }
  return { day: String(date.getDate()), month };
}

const NO_LOCAL_VOICE_MESSAGE = "No local voice is installed. Download a Thorsten voice in Library > Create first.";

// "thorsten-medium" reads as "Thorsten Medium".
export function tagebuchVoiceLabel(voice) {
  return String(voice || "")
    .split("-")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function buildTagebuchPrompt(entryText) {
  const entry = String(entryText || "").trim();
  if (!entry) {
    return "";
  }

  return [
    "You are a German tutor correcting a learner's diary entry (Tagebuch).",
    "",
    "Respond with Markdown only, using exactly these three headings and nothing else.",
    "Always include all three headings, even if the entry has no mistakes:",
    "",
    "## Korrigierter Text",
    "The full entry rewritten in correct, natural German. No commentary in this section.",
    "If there are no mistakes, repeat my entry here unchanged.",
    "",
    "## Bessere Version",
    "The full entry as a fluent native speaker would write it. Correct German can still",
    "read like a list (\"Ich habe ... gemacht, dann habe ich ... gemacht, dann ...\"):",
    "vary sentence openings and connectors, join short sentences where it reads",
    "naturally, and prefer idiomatic phrasing and precise words. Keep my content and",
    "add no new ideas; aim one step above my level, not far beyond it. No commentary",
    "in this section. Write this section even if my entry has no mistakes: correct",
    "is not the same as natural, so there is almost always a better way to say it.",
    "",
    "## Anmerkungen",
    "One bullet per mistake. For each bullet give the original phrase, the correction,",
    "and a one-line explanation in English of the rule behind it (case, gender, word",
    "order, tense, preposition, word choice, spelling). If there are no mistakes, write",
    "the single bullet \"- Keine Fehler.\"",
    "",
    "Rules:",
    "- In Korrigierter Text, keep my voice, my content and my level; do not add new ideas.",
    "- Fix grammar, spelling, word order and unnatural word choice.",
    "- Anmerkungen covers the mistakes in Korrigierter Text, not the changes in Bessere Version.",
    "- Do not translate the entry into English.",
    "- If a sentence is already correct, leave it untouched and do not comment on it.",
    "",
    "Entry:",
    entry,
  ].join("\n");
}

export function tagebuchCorrectionFromMarkdown(markdown) {
  const source = String(markdown || "").trim();
  if (!source) {
    return { correctedText: "", betterText: "", notesMarkdown: "", matchedHeadings: false };
  }

  const lines = source.split(/\r?\n/u);
  const correctedIndex = lines.findIndex((line) => CORRECTED_HEADING_RE.test(line));
  const betterIndex = lines.findIndex((line) => BETTER_HEADING_RE.test(line));
  const notesIndex = lines.findIndex((line) => NOTES_HEADING_RE.test(line));
  if (correctedIndex < 0 && betterIndex < 0 && notesIndex < 0) {
    return { correctedText: "", betterText: "", notesMarkdown: source, matchedHeadings: false };
  }

  // A section runs to the next known heading, so sub-headings the tutor
  // puts inside it (### Grammatik) stay part of it.
  const isSectionHeading = (line) => (
    CORRECTED_HEADING_RE.test(line) || BETTER_HEADING_RE.test(line) || NOTES_HEADING_RE.test(line)
  );
  const sectionEnd = (startIndex) => {
    for (let index = startIndex + 1; index < lines.length; index += 1) {
      if (isSectionHeading(lines[index])) {
        return index;
      }
    }
    return lines.length;
  };

  const sectionText = (headingIndex) => (
    headingIndex < 0
      ? ""
      : lines.slice(headingIndex + 1, sectionEnd(headingIndex)).join("\n").trim()
  );

  return {
    correctedText: sectionText(correctedIndex),
    betterText: sectionText(betterIndex),
    notesMarkdown: sectionText(notesIndex),
    // The correction is required. A reply from before the better version was
    // asked for is still whole, and so is one that dropped the notes because
    // there were no mistakes to list.
    matchedHeadings: correctedIndex >= 0 && (notesIndex >= 0 || betterIndex >= 0),
  };
}

export function createTagebuchController({
  state,
  api,
  refs = {},
  writeClipboardText,
  renderMarkdownPreview,
  openInSpeechMode,
  onEntryDeleted,
  root = document,
  windowRef = typeof window === "undefined" ? undefined : window,
} = {}) {
  const {
    tagebuchPanel,
    tagebuchEntryList,
    tagebuchEntryListEmpty,
    tagebuchEntryInput,
    tagebuchCopyPromptButton,
    tagebuchResponseInput,
    tagebuchFlip,
    tagebuchWriteFace,
    tagebuchResponseFace,
    tagebuchShowResponseButton,
    tagebuchEditTextButton,
    tagebuchBackToWritingButton,
    tagebuchApplyResponseButton,
    tagebuchReview,
    tagebuchCorrectedTab,
    tagebuchBetterTab,
    tagebuchSpeakButton,
    tagebuchSpeakVoiceMenu,
    tagebuchCorrectedPreview,
    tagebuchNotesPreview,
    tagebuchNotesPane,
    tagebuchNewEntryButton,
    tagebuchToggleEntriesButton,
    tagebuchSearchInput,
    tagebuchStatEntries,
    tagebuchStatWords,
    tagebuchStatMonth,
    tagebuchWeekCount,
    tagebuchWeekDays,
    tagebuchDeleteButton,
    tagebuchStatus,
    tagebuchSaveState,
    tagebuchAskChatgptButton,
    tagebuchError,
    deleteTagebuchDialog,
    deleteTagebuchDialogText,
    cancelDeleteTagebuchButton,
    confirmDeleteTagebuchButton,
  } = refs;

  let eventsBound = false;
  let selectedWordCountNode = null;
  let selectedPreviewNode = null;
  let autosaveTimer = null;
  let copiedFlashTimer = null;
  let speakLoadingTimer = null;
  let latestOpenRequest = 0;
  let openingDate = null;
  let saveInFlight = null;
  let unsavedChanges = false;
  let latestSpeechRequest = 0;
  const savedDates = new Map();

  function journalState() {
    return state.tagebuch;
  }

  // The list of past days folds away to a rail so the page gets the width.
  // Which way it was left is remembered across visits.
  function renderEntriesCollapsed() {
    const collapsed = Boolean(journalState().entriesCollapsed);
    if (tagebuchPanel instanceof HTMLElement) {
      tagebuchPanel.classList.toggle("entries-collapsed", collapsed);
    }
    if (tagebuchToggleEntriesButton instanceof HTMLButtonElement) {
      const label = collapsed ? "Show entries" : "Hide entries";
      tagebuchToggleEntriesButton.setAttribute("aria-expanded", collapsed ? "false" : "true");
      tagebuchToggleEntriesButton.setAttribute("aria-label", label);
      tagebuchToggleEntriesButton.title = label;
    }
  }

  function setEntriesCollapsed(collapsed, { persist = true } = {}) {
    journalState().entriesCollapsed = Boolean(collapsed);
    if (persist) {
      persistBooleanPreference(TAGEBUCH_ENTRIES_COLLAPSED_STORAGE_KEY, journalState().entriesCollapsed);
    }
    renderEntriesCollapsed();
    renderEntryList();
  }

  function toggleEntriesCollapsed() {
    setEntriesCollapsed(!journalState().entriesCollapsed);
  }

  function setError(message = "") {
    journalState().error = String(message || "");
    renderStatus();
  }

  function setStatus(message = "") {
    journalState().status = String(message || "");
    renderStatus();
  }

  // "Saving…" while a save runs, then "Saved" for a moment. A failed save
  // shows in the error line instead.
  let saveStateTimer = null;
  function setSaveState(text) {
    if (saveStateTimer !== null) {
      clearTimeout(saveStateTimer);
      saveStateTimer = null;
    }
    if (tagebuchSaveState instanceof HTMLElement) {
      tagebuchSaveState.textContent = text;
      tagebuchSaveState.hidden = !text;
    }
    if (text === "Saved") {
      saveStateTimer = setTimeout(() => {
        saveStateTimer = null;
        setSaveState("");
      }, SAVED_STATE_MS);
    }
  }

  function renderStatus() {
    const journal = journalState();
    if (tagebuchError instanceof HTMLElement) {
      tagebuchError.textContent = journal.error;
      tagebuchError.hidden = !journal.error;
    }
    if (tagebuchStatus instanceof HTMLElement) {
      tagebuchStatus.textContent = journal.status;
      tagebuchStatus.hidden = !journal.status;
    }
  }

  function countWords(value) {
    return String(value || "").trim().split(/\s+/u).filter(Boolean).length;
  }

  function formatWordCount(words) {
    return `${words} ${words === 1 ? "word" : "words"}`;
  }

  function isSelectedEntrySaved() {
    const journal = journalState();
    if (savedDates.has(journal.selectedDate)) {
      return savedDates.get(journal.selectedDate);
    }
    return (journal.entries || []).some((entry) => entry.date === journal.selectedDate);
  }

  function renderPreview(node, text) {
    const preview = String(text || "").split(/\s+/u).filter(Boolean).join(" ");
    node.textContent = preview || "Nothing written yet";
    node.classList.toggle("empty", !preview);
  }

  // The selected day is counted and previewed from the draft, so it follows
  // the typing.
  function renderSelectedWordCount() {
    const entryText = journalState().draft.entryText;
    if (selectedWordCountNode) {
      selectedWordCountNode.textContent = formatWordCount(countWords(entryText));
    }
    if (selectedPreviewNode) {
      renderPreview(selectedPreviewNode, entryText);
    }
  }

  // Delete belongs to the selected day's card. Folded to a rail, the card is
  // just its date badge, so delete stays in it out of sight. With no card to
  // hold it, it waits by the header buttons.
  function placeEntryActions(cardActions) {
    const actionButtons = [tagebuchDeleteButton]
      .filter((button) => button instanceof HTMLElement);
    // Moving a node drops its focus, and saving re-renders the list.
    const focusedButton = actionButtons.find((button) => button === root.activeElement);
    if (cardActions) {
      for (const button of actionButtons) {
        cardActions.append(button);
      }
    } else if (typeof tagebuchNewEntryButton?.before === "function") {
      tagebuchNewEntryButton.before(...actionButtons);
    }
    if (focusedButton && !focusedButton.hidden && root.activeElement !== focusedButton) {
      focusedButton.focus();
    }
  }

  function renderStats() {
    const entries = Array.isArray(journalState().entries) ? journalState().entries : [];
    const words = entries.reduce((total, entry) => total + Math.max(0, Number(entry.word_count) || 0), 0);
    const monthPrefix = tagebuchDateKey().slice(0, 8);
    const thisMonth = entries.filter((entry) => String(entry.date || "").startsWith(monthPrefix)).length;
    if (tagebuchStatEntries instanceof HTMLElement) {
      tagebuchStatEntries.textContent = String(entries.length);
    }
    if (tagebuchStatWords instanceof HTMLElement) {
      tagebuchStatWords.textContent = words.toLocaleString();
    }
    if (tagebuchStatMonth instanceof HTMLElement) {
      tagebuchStatMonth.textContent = String(thisMonth);
    }

    const week = buildTagebuchWeek(entries.map((entry) => entry.date));
    if (tagebuchWeekCount instanceof HTMLElement) {
      tagebuchWeekCount.textContent = `${week.filter((day) => day.done).length} / 7 days`;
    }
    if (tagebuchWeekDays instanceof HTMLElement) {
      tagebuchWeekDays.replaceChildren(...week.map((day) => {
        const cell = root.createElement("li");
        cell.className = "tagebuch-week-day";
        cell.classList.toggle("done", day.done);
        cell.classList.toggle("today", day.today);
        cell.textContent = day.letter;
        const label = formatTagebuchDateLabel(day.key) || day.key;
        cell.title = label;
        cell.setAttribute("aria-label", `${label}: ${day.done ? "written" : "not written"}`);
        return cell;
      }));
    }
  }

  // The open day is matched on what is in the box now, and always stays in
  // the list, since its card holds the delete button.
  function entryMatchesSearch(entry, query) {
    const journal = journalState();
    if (!query || entry.date === journal.selectedDate) {
      return true;
    }
    const haystack = `${formatTagebuchShortDateLabel(entry.date)} ${entry.date} ${entry.search_text || ""}`;
    return haystack.toLocaleLowerCase().includes(query);
  }

  function renderEntryList() {
    let selectedActions = null;
    selectedWordCountNode = null;
    selectedPreviewNode = null;

    if (tagebuchEntryList instanceof HTMLElement) {
      const journal = journalState();
      const entries = Array.isArray(journal.entries) ? journal.entries : [];
      tagebuchEntryList.replaceChildren();

      if (tagebuchEntryListEmpty instanceof HTMLElement) {
        tagebuchEntryListEmpty.hidden = entries.length > 0;
      }

      // A day that has not been saved yet still gets a card, so its count
      // and its save button have somewhere to live.
      const rows = !journal.selectedDate || isSelectedEntrySaved()
        ? entries
        : [...entries, { date: journal.selectedDate }]
          .sort((left, right) => String(right.date).localeCompare(String(left.date)));

      // The search box is hidden in the rail, so the rail shows every day.
      const query = journal.entriesCollapsed
        ? ""
        : String(journal.searchQuery || "").trim().toLocaleLowerCase();
      for (const entry of rows.filter((row) => entryMatchesSearch(row, query))) {
        const isSelected = entry.date === journal.selectedDate;
        const item = root.createElement("li");
        item.className = "tagebuch-entry-item";
        item.classList.toggle("active", isSelected);

        const button = root.createElement("button");
        button.type = "button";
        button.className = "tagebuch-entry-button";
        button.dataset.tagebuchDate = entry.date;
        button.setAttribute("aria-current", isSelected ? "true" : "false");
        button.setAttribute("aria-label", formatTagebuchDateLabel(entry.date) || entry.date);
        button.title = formatTagebuchShortDateLabel(entry.date);
        button.classList.toggle("active", isSelected);

        const badgeParts = tagebuchBadgeParts(entry.date);
        const badge = root.createElement("span");
        badge.className = "tagebuch-entry-badge";
        badge.setAttribute("aria-hidden", "true");
        const badgeDay = root.createElement("span");
        badgeDay.className = "tagebuch-entry-badge-day";
        badgeDay.textContent = badgeParts.day;
        const badgeMonth = root.createElement("span");
        badgeMonth.className = "tagebuch-entry-badge-month";
        badgeMonth.textContent = badgeParts.month;
        badge.append(badgeDay, badgeMonth);
        button.append(badge);

        // The preview line, then the count and whether the tutor has read it.
        const body = root.createElement("span");
        body.className = "tagebuch-entry-body";
        const preview = root.createElement("span");
        preview.className = "tagebuch-entry-preview";
        renderPreview(preview, entry.preview);
        const meta = root.createElement("span");
        meta.className = "tagebuch-entry-meta";
        const wordCount = root.createElement("span");
        wordCount.className = "tagebuch-entry-word-count";
        wordCount.textContent = formatWordCount(Math.max(0, Number(entry.word_count) || 0));
        const status = root.createElement("span");
        status.className = "tagebuch-entry-status";
        status.classList.toggle("corrected", Boolean(entry.has_correction));
        status.textContent = entry.has_correction ? "Corrected" : "Draft";
        meta.append(wordCount, status);
        body.append(preview, meta);
        button.append(body);

        item.append(button);
        if (isSelected) {
          selectedWordCountNode = wordCount;
          selectedPreviewNode = preview;
          selectedActions = root.createElement("span");
          selectedActions.className = "tagebuch-entry-actions";
          item.append(selectedActions);
        }
        tagebuchEntryList.append(item);
      }
    }

    renderStats();
    renderSelectedWordCount();
    placeEntryActions(selectedActions);
  }

  // The face that is turned away stays in the DOM so its draft survives,
  // and is made inert so it cannot be tabbed or clicked into.
  function renderFace({ focus = false } = {}) {
    const journal = journalState();
    const showingResponse = journal.face === "response";

    if (tagebuchFlip instanceof HTMLElement) {
      tagebuchFlip.classList.toggle("flipped", showingResponse);
    }
    if (tagebuchWriteFace instanceof HTMLElement) {
      tagebuchWriteFace.inert = showingResponse;
    }
    if (tagebuchResponseFace instanceof HTMLElement) {
      tagebuchResponseFace.inert = !showingResponse;
    }
    if (!focus) {
      return;
    }

    const target = showingResponse ? tagebuchResponseInput : tagebuchEntryInput;
    if (target instanceof HTMLElement) {
      target.focus();
    }
  }

  function showFace(name, { focus = true } = {}) {
    const journal = journalState();
    journal.face = name === "response" ? "response" : "write";
    renderFace({ focus });
  }

  // The correction is there once the reply has been split out, which only
  // happens when asked for. A pasted reply on its own shows nothing.
  function hasCorrection() {
    const { draft } = journalState();
    return Boolean(draft.correctedText.trim() || draft.betterText?.trim() || draft.notesMarkdown.trim());
  }

  // The corrected text and the better version share one box; the strip
  // along its top switches between them.
  // A day opens on its better version, the one worth reading and speaking;
  // a day corrected before there was one opens on the correction instead.
  function defaultReviewVersion() {
    return journalState().draft.betterText?.trim() ? "better" : "corrected";
  }

  function reviewVersion() {
    return journalState().reviewVersion === "better" ? "better" : "corrected";
  }

  function renderReviewVersion() {
    const version = reviewVersion();
    const tabs = [
      [tagebuchCorrectedTab, version === "corrected"],
      [tagebuchBetterTab, version === "better"],
    ];
    for (const [tab, selected] of tabs) {
      if (tab instanceof HTMLButtonElement) {
        tab.setAttribute("aria-selected", selected ? "true" : "false");
        tab.tabIndex = selected ? 0 : -1;
        tab.classList?.toggle("active", selected);
      }
    }
    const activeTab = version === "better" ? tagebuchBetterTab : tagebuchCorrectedTab;
    if (tagebuchCorrectedPreview instanceof HTMLElement && activeTab instanceof HTMLElement && activeTab.id) {
      tagebuchCorrectedPreview.setAttribute("aria-labelledby", activeTab.id);
    }
  }

  // The better version is practiced aloud: its text becomes a speech
  // session with audio from a local voice. With several voices installed a
  // menu asks which one, the last one used first in mind.
  function speakAvailable() {
    const journal = journalState();
    return hasCorrection()
      && reviewVersion() === "better"
      && Boolean(journal.draft.betterText?.trim())
      && Boolean(journal.selectedDate);
  }

  function renderSpeakButton() {
    const journal = journalState();
    const available = speakAvailable();
    if (!available) {
      closeVoiceMenu();
    }
    if (tagebuchSpeakButton instanceof HTMLButtonElement) {
      tagebuchSpeakButton.hidden = !available;
      tagebuchSpeakButton.disabled = journal.pending || Boolean(journal.speaking);
      // While the audio is made the button says so itself, beside a spinner.
      const loading = Boolean(journal.speaking && journal.speakLoadingShown);
      tagebuchSpeakButton.setAttribute("aria-busy", loading ? "true" : "false");
      tagebuchSpeakButton.classList?.toggle("button-loading", loading);
      const labelText = loading ? "Creating audio…" : "Practice in Speech mode";
      tagebuchSpeakButton.title = labelText;
      const label = tagebuchSpeakButton.querySelector?.(".tagebuch-speak-label");
      if (label) {
        label.textContent = labelText;
      }
    }
  }

  function voiceMenuOpen() {
    return tagebuchSpeakVoiceMenu instanceof HTMLElement && !tagebuchSpeakVoiceMenu.hidden;
  }

  function closeVoiceMenu({ focus = false } = {}) {
    if (!voiceMenuOpen()) {
      return;
    }
    tagebuchSpeakVoiceMenu.hidden = true;
    tagebuchSpeakVoiceMenu.replaceChildren?.();
    if (tagebuchSpeakButton instanceof HTMLElement) {
      tagebuchSpeakButton.removeAttribute?.("aria-expanded");
      if (focus) {
        tagebuchSpeakButton.focus();
      }
    }
  }

  function openVoiceMenu(voices) {
    if (!(tagebuchSpeakVoiceMenu instanceof HTMLElement) || typeof root.createElement !== "function") {
      void startSpeech(voices[0]);
      return;
    }

    const lastVoice = storedStringPreference(TAGEBUCH_SPEECH_VOICE_STORAGE_KEY, "");
    const title = root.createElement("p");
    title.className = "tagebuch-speak-menu-title";
    title.textContent = "Speak with";
    const items = voices.map((voice) => {
      const item = root.createElement("button");
      item.type = "button";
      item.className = "tagebuch-speak-voice";
      item.setAttribute("role", "menuitem");
      item.dataset.voice = voice;
      const name = root.createElement("span");
      name.textContent = tagebuchVoiceLabel(voice);
      item.append(name);
      if (voice === lastVoice) {
        const hint = root.createElement("span");
        hint.className = "tagebuch-speak-voice-last";
        hint.textContent = "Last used";
        item.append(hint);
      }
      return item;
    });
    tagebuchSpeakVoiceMenu.replaceChildren(title, ...items);
    tagebuchSpeakVoiceMenu.hidden = false;
    if (tagebuchSpeakButton instanceof HTMLElement) {
      tagebuchSpeakButton.setAttribute("aria-expanded", "true");
    }
    const initial = items.find((item) => item.dataset.voice === lastVoice) || items[0];
    initial?.focus();
  }

  async function speakBetterVersion() {
    const journal = journalState();
    if (voiceMenuOpen()) {
      closeVoiceMenu({ focus: true });
      return;
    }
    if (journal.pending || journal.speaking || !speakAvailable()) {
      return;
    }

    let voices = [];
    try {
      const payload = await api.listTagebuchSpeechVoices();
      voices = Array.isArray(payload?.voices) ? payload.voices.map(String).filter(Boolean) : [];
    } catch (error) {
      setError(error?.message || "Could not check the local voices.");
      return;
    }

    if (!voices.length) {
      setError(NO_LOCAL_VOICE_MESSAGE);
      return;
    }
    if (voices.length === 1) {
      await startSpeech(voices[0]);
      return;
    }
    openVoiceMenu(voices);
  }

  async function startSpeech(voice) {
    const journal = journalState();
    closeVoiceMenu();
    if (journal.pending || journal.speaking || !speakAvailable()) {
      return;
    }

    const request = ++latestSpeechRequest;
    const date = journal.selectedDate;
    const text = journal.draft.betterText;
    const isCurrent = () => request === latestSpeechRequest && journal.selectedDate === date;

    persistStringPreference(TAGEBUCH_SPEECH_VOICE_STORAGE_KEY, voice);
    journal.speaking = true;
    journal.speakLoadingShown = false;
    journal.error = "";
    renderDraft();
    clearTimeout(speakLoadingTimer);
    speakLoadingTimer = setTimeout(() => {
      speakLoadingTimer = null;
      if (journal.speaking) {
        journal.speakLoadingShown = true;
        renderSpeakButton();
      }
    }, SPEAK_LOADING_DELAY_MS);
    renderStatus();
    try {
      // What is on the page is what gets spoken, so it is saved first.
      await flushAutosave();
      if (!isCurrent() || unsavedChanges) {
        return;
      }
      const item = await api.createTagebuchSpeech({
        date,
        text,
        voice,
      });
      if (isCurrent() && typeof openInSpeechMode === "function") {
        await openInSpeechMode(item);
      }
    } catch (error) {
      if (isCurrent()) {
        journal.error = error?.message || "Could not create the audio.";
      }
    } finally {
      clearTimeout(speakLoadingTimer);
      speakLoadingTimer = null;
      journal.speaking = false;
      journal.speakLoadingShown = false;
      renderDraft();
      renderStatus();
    }
  }

  // The day's spoken audio is deleted with it on the server; whatever is
  // still holding that audio is told.
  function entryDeleted(date) {
    savedDates.set(date, false);
    latestSpeechRequest += 1;
    if (typeof onEntryDeleted === "function") {
      onEntryDeleted(date);
    }
  }

  function setReviewVersion(version, { focus = false } = {}) {
    journalState().reviewVersion = version === "better" ? "better" : "corrected";
    renderDraft();
    const tab = reviewVersion() === "better" ? tagebuchBetterTab : tagebuchCorrectedTab;
    if (focus && tab instanceof HTMLElement) {
      tab.focus();
    }
    if (tagebuchCorrectedPreview instanceof HTMLElement) {
      tagebuchCorrectedPreview.scrollTop = 0;
    }
  }

  function renderDraft() {
    const journal = journalState();
    const { draft } = journal;

    if (tagebuchEntryInput instanceof HTMLTextAreaElement && tagebuchEntryInput.value !== draft.entryText) {
      tagebuchEntryInput.value = draft.entryText;
    }
    if (tagebuchResponseInput instanceof HTMLTextAreaElement && tagebuchResponseInput.value !== draft.rawResponse) {
      tagebuchResponseInput.value = draft.rawResponse;
    }

    const showReview = hasCorrection();
    if (tagebuchReview instanceof HTMLElement) {
      tagebuchReview.hidden = !showReview;
    }
    if (tagebuchShowResponseButton instanceof HTMLButtonElement) {
      tagebuchShowResponseButton.hidden = !draft.rawResponse.trim();
    }
    // Once corrected, your text is held still to be read against the
    // correction, and is only changed on purpose.
    // Nothing is typed while a day loads, or when no day could be opened.
    const textLocked = journal.pending
      || !journal.selectedDate
      || (showReview && !journal.editingText);
    if (tagebuchEntryInput instanceof HTMLTextAreaElement) {
      tagebuchEntryInput.readOnly = textLocked;
    }
    if (tagebuchResponseInput instanceof HTMLTextAreaElement) {
      tagebuchResponseInput.readOnly = journal.pending;
    }
    if (tagebuchEditTextButton instanceof HTMLButtonElement) {
      tagebuchEditTextButton.hidden = !showReview;
      tagebuchEditTextButton.setAttribute("aria-pressed", journal.editingText ? "true" : "false");
      const labelText = journal.editingText ? "Done" : "Edit text";
      const label = tagebuchEditTextButton.querySelector?.(".tagebuch-edit-text-label");
      if (label) {
        label.textContent = labelText;
      }
      tagebuchEditTextButton.title = labelText;
    }
    if (tagebuchApplyResponseButton instanceof HTMLButtonElement) {
      tagebuchApplyResponseButton.disabled = journal.pending || !draft.rawResponse.trim();
      // The first reply adds feedback; later ones update it.
      tagebuchApplyResponseButton.textContent = showReview ? "Update feedback" : "Add feedback";
    }
    // With a reply in the box, Update feedback is the way back. Without one
    // it cannot be pressed, so this stays as the way out.
    if (tagebuchBackToWritingButton instanceof HTMLButtonElement) {
      tagebuchBackToWritingButton.hidden = Boolean(draft.rawResponse.trim());
    }
    if (showReview) {
      renderReviewVersion();
    }
    renderSpeakButton();
    if (showReview && typeof renderMarkdownPreview === "function") {
      if (reviewVersion() === "better") {
        renderMarkdownPreview(tagebuchCorrectedPreview, draft.betterText || "", {
          emptyMessage: "The tutor's reply had no better version in it. Copy the prompt again to ask for one.",
        });
      } else {
        renderMarkdownPreview(tagebuchCorrectedPreview, draft.correctedText, {
          emptyMessage: "The tutor's reply had no corrected text in it.",
        });
      }
      renderMarkdownPreview(tagebuchNotesPreview, draft.notesMarkdown, {
        emptyMessage: "The tutor's reply had no notes in it.",
      });
    }

    const hasEntry = Boolean(draft.entryText.trim());
    if (tagebuchCopyPromptButton instanceof HTMLButtonElement) {
      tagebuchCopyPromptButton.disabled = journal.pending || !hasEntry;
    }
    renderFeedbackButton();
    if (tagebuchDeleteButton instanceof HTMLButtonElement) {
      const isSaved = isSelectedEntrySaved();
      tagebuchDeleteButton.disabled = journal.pending || !isSaved;
      tagebuchDeleteButton.hidden = !isSaved;
    }
    renderSelectedWordCount();
  }

  function renderPanel() {
    renderEntriesCollapsed();
    renderEntryList();
    renderDraft();
    renderFace();
    renderStatus();
  }

  function applyEntry(entry, dateKey) {
    const journal = journalState();
    latestSpeechRequest += 1;
    journal.selectedDate = entry?.date || dateKey;
    savedDates.set(journal.selectedDate, Boolean(entry));
    journal.editingText = false;
    journal.draft = {
      entryText: entry?.entry_text || "",
      rawResponse: entry?.raw_response || "",
      correctedText: entry?.corrected_text || "",
      betterText: entry?.better_text || "",
      notesMarkdown: entry?.notes_markdown || "",
    };
    journal.reviewVersion = defaultReviewVersion();
  }

  async function loadEntryList() {
    const journal = journalState();
    try {
      const payload = await api.listTagebuchEntries();
      journal.entries = Array.isArray(payload?.entries) ? payload.entries : [];
      journal.needsRefresh = false;
      journal.error = "";
      return true;
    } catch (error) {
      // The last list that loaded stays; emptying it would make saved days
      // look unsaved, and clearing one would then skip its delete.
      journal.needsRefresh = true;
      journal.error = error?.message || "Could not load Tagebuch entries.";
      return false;
    }
  }

  async function refreshEntries({ silent = true } = {}) {
    const journal = journalState();
    // With no day open yet, today's page is about to be loaded into the box;
    // hold the box still until then so nothing typed meanwhile is dropped.
    const opensToday = !journal.selectedDate;
    if (opensToday) {
      journal.pending = true;
      renderDraft();
    }
    const loaded = await loadEntryList();
    if (opensToday) {
      journal.pending = false;
    }
    const recovery = readPendingDraft();
    if ((loaded || recovery) && opensToday) {
      await openEntry(recovery?.date || tagebuchDateKey(), { silent });
      return;
    }
    renderPanel();
  }

  async function openEntry(dateKey, { silent = true } = {}) {
    const journal = journalState();
    const key = String(dateKey || "").trim() || tagebuchDateKey();
    // Days can be clicked faster than they load. Only the last one asked
    // for is shown; an earlier load that lands late is dropped.
    const request = ++latestOpenRequest;
    const isLatest = () => request === latestOpenRequest;
    openingDate = key;

    // The box is held still from here until the new day is in, so nothing
    // is typed into a page that is about to be replaced.
    journal.pending = true;
    renderDraft();

    // The day being left is written first. If that fails, stay on it so
    // nothing is lost; the error says why.
    await flushAutosave();
    if (!isLatest()) {
      return;
    }
    if (unsavedChanges) {
      openingDate = null;
      journal.pending = false;
      renderPanel();
      return;
    }

    if (!silent) {
      journal.status = "";
    }
    renderPanel();

    let entry = null;
    let loadError = null;
    try {
      const payload = await api.getTagebuchEntry(key);
      entry = payload?.entry;
    } catch (error) {
      loadError = error;
    }
    if (!isLatest()) {
      return;
    }

    const recovery = readPendingDraft();
    const recover = recovery?.date === key;
    if (loadError && !recover) {
      journal.error = loadError?.message || "Could not load that entry.";
    } else {
      applyEntry(entry, key);
      if (recover) {
        applyEntry(recovery, key);
        // An empty local draft is a pending deletion, too.
        scheduleAutosave();
      }
      journal.face = "write";
      journal.error = "";
      journal.status = "";
    }
    openingDate = null;
    journal.pending = false;
    renderPanel();
  }

  // Asking again for the day already showing, while another is loading,
  // means staying here: the other load is dropped when it lands.
  function cancelOpening() {
    if (openingDate === null) {
      return;
    }
    latestOpenRequest += 1;
    openingDate = null;
    journalState().pending = false;
    renderPanel();
  }

  function startNewEntry() {
    const journal = journalState();
    const todayKey = tagebuchDateKey();
    if (journal.selectedDate === todayKey) {
      cancelOpening();
      focusEntryInput();
      return;
    }
    void openEntry(todayKey, { silent: false }).then(focusEntryInput);
  }

  // Anything that sends you back to your own words turns the page over
  // first: the away face is inert, so it cannot take focus.
  function focusEntryInput() {
    showFace("write", { focus: false });
    if (tagebuchEntryInput instanceof HTMLElement) {
      tagebuchEntryInput.focus();
    }
  }

  function toggleEditingText() {
    const journal = journalState();
    journal.editingText = !journal.editingText;
    renderDraft();
    if (journal.editingText) {
      focusEntryInput();
    }
  }

  function holdPastedResponse(rawResponse) {
    const journal = journalState();
    journal.draft.rawResponse = String(rawResponse || "");
    journal.status = "";
  }

  // Splitting the reply is the moment the correction appears, and the reply
  // itself has done its job: the page turns back to your own words.
  function applyPastedResponse() {
    const journal = journalState();
    const raw = journal.draft.rawResponse.trim();
    if (journal.pending || !raw) {
      return;
    }

    const { correctedText, betterText, notesMarkdown, matchedHeadings } = tagebuchCorrectionFromMarkdown(raw);
    latestSpeechRequest += 1;
    journal.draft.correctedText = correctedText;
    journal.draft.betterText = betterText;
    journal.reviewVersion = defaultReviewVersion();
    journal.draft.notesMarkdown = notesMarkdown;
    const foundAnyHeading = Boolean(correctedText || betterText) || notesMarkdown !== raw;
    journal.status = matchedHeadings
      ? ""
      : foundAnyHeading
        ? "Some headings were missing from the reply. Check what was split out."
        : "Could not find the headings, so the whole reply was kept as notes.";
    journal.face = "write";
    journal.editingText = false;
    renderPanel();
    renderFace({ focus: true });
    scheduleAutosave();
    // Your text and the corrected text are read against each other from
    // the top.
    if (tagebuchEntryInput instanceof HTMLElement) {
      tagebuchEntryInput.scrollTop = 0;
    }
  }

  // The button itself says the prompt was copied, then goes back.
  function flashCopied() {
    if (!(tagebuchCopyPromptButton instanceof HTMLButtonElement)) {
      return;
    }
    const label = tagebuchCopyPromptButton.querySelector?.(".tagebuch-copy-prompt-label");
    const show = (copied) => {
      tagebuchCopyPromptButton.classList?.toggle("copied", copied);
      const labelText = copied ? "Prompt copied" : "Copy prompt";
      if (label) {
        label.textContent = labelText;
      }
      tagebuchCopyPromptButton.title = labelText;
    };
    show(true);
    if (copiedFlashTimer !== null) {
      clearTimeout(copiedFlashTimer);
    }
    copiedFlashTimer = setTimeout(() => {
      copiedFlashTimer = null;
      show(false);
    }, COPIED_FLASH_MS);
  }

  // "Get feedback" sends the same prompt as Copy prompt to the connected
  // ChatGPT plan and applies the reply as if it had been pasted. It shows
  // only while ChatGPT is ready; Copy prompt stays for the manual way.
  let feedbackPending = false;

  function renderFeedbackButton() {
    if (!(tagebuchAskChatgptButton instanceof HTMLButtonElement)) {
      return;
    }
    const journal = journalState();
    const hasEntry = Boolean(journal.draft.entryText.trim());
    // ai_ready only says the plan is connected; the route also refuses pages
    // not opened on this computer (e.g. over the LAN), as Generate with AI does.
    tagebuchAskChatgptButton.hidden = !state.serverStatus?.ai_ready
      || state.serverStatus?.local_app_request === false;
    tagebuchAskChatgptButton.disabled = journal.pending || feedbackPending || !hasEntry;
    tagebuchAskChatgptButton.classList?.toggle("button-loading", feedbackPending);
    const label = tagebuchAskChatgptButton.querySelector?.(".tagebuch-feedback-label");
    if (label) {
      label.textContent = feedbackPending ? "Getting feedback…" : "Get feedback";
    }
  }

  function feedbackSnapshot(draft) {
    return JSON.stringify([
      draft?.entryText, draft?.rawResponse, draft?.correctedText, draft?.betterText, draft?.notesMarkdown,
    ]);
  }

  async function askChatgptFeedback() {
    const journal = journalState();
    if (journal.pending || feedbackPending) {
      return;
    }
    const prompt = buildTagebuchPrompt(journal.draft.entryText);
    if (!prompt) {
      setStatus("Write something before asking for feedback.");
      focusEntryInput();
      return;
    }
    // The reply belongs to the day, the words and the feedback it was asked
    // for: a day that is loading, an edit, or a reply pasted meanwhile wins.
    const date = journal.selectedDate;
    const askedDraft = journal.draft;
    const snapshot = feedbackSnapshot(askedDraft);
    feedbackPending = true;
    journal.error = "";
    journal.status = "";
    renderStatus();
    renderFeedbackButton();
    try {
      const payload = await api.getTagebuchFeedback(prompt);
      const current = journalState();
      if (
        current.pending
        || current.selectedDate !== date
        || current.draft !== askedDraft
        || feedbackSnapshot(current.draft) !== snapshot
      ) {
        setStatus("The page changed while the feedback was on its way, so it was not applied. Ask again.");
        return;
      }
      holdPastedResponse(payload?.raw_response);
      applyPastedResponse();
    } catch (error) {
      setError(error?.message || "Could not get feedback. Try again.");
    } finally {
      feedbackPending = false;
      renderFeedbackButton();
    }
  }

  async function copyPrompt() {
    const journal = journalState();
    if (journal.pending) {
      return;
    }

    const prompt = buildTagebuchPrompt(journal.draft.entryText);
    if (!prompt) {
      setStatus("Write something before copying the prompt.");
      focusEntryInput();
      return;
    }

    // The first time round, the reply is the next thing to paste, so the
    // page turns to take it. With a correction already here, copying only
    // copies; Edit feedback is the way to the reply.
    const turnToReply = !hasCorrection();
    try {
      await writeClipboardText(prompt);
      journal.status = "";
      journal.error = "";
      if (turnToReply) {
        journal.face = "response";
      }
      flashCopied();
    } catch {
      // The shared clipboard helper speaks of sentences; this is a prompt.
      journal.error = "Could not copy the prompt.";
    }
    renderPanel();
    renderFace({ focus: turnToReply });
  }

  function clearAutosaveTimer() {
    if (autosaveTimer !== null) {
      clearTimeout(autosaveTimer);
      autosaveTimer = null;
    }
  }

  function draftPayload() {
    const journal = journalState();
    return {
      date: journal.selectedDate,
      entry_text: journal.draft.entryText,
      corrected_text: journal.draft.correctedText,
      better_text: journal.draft.betterText || "",
      notes_markdown: journal.draft.notesMarkdown,
      raw_response: journal.draft.rawResponse,
    };
  }

  function readPendingDraft() {
    try {
      const payload = JSON.parse(windowRef?.localStorage?.getItem(TAGEBUCH_DRAFT_STORAGE_KEY) || "null");
      return payload && /^\d{4}-\d{2}-\d{2}$/u.test(payload.date)
        && ["entry_text", "corrected_text", "better_text", "notes_markdown", "raw_response"]
          .every((field) => typeof payload[field] === "string") ? payload : null;
    } catch {
      return null;
    }
  }

  // Synchronous recovery copy: tab teardown cannot wait for an in-flight save.
  function preserveDraft() {
    const payload = draftPayload();
    const snapshot = JSON.stringify(payload);
    if (payload.date) {
      try {
        windowRef?.localStorage?.setItem(TAGEBUCH_DRAFT_STORAGE_KEY, snapshot);
      } catch {
        // Network saving remains available if browser storage is unavailable.
      }
    }
    return snapshot;
  }

  function acknowledgeDraft(snapshot) {
    try {
      const storage = windowRef?.localStorage;
      // An older response must not discard edits made while it was in flight.
      if (storage?.getItem(TAGEBUCH_DRAFT_STORAGE_KEY) === snapshot) {
        storage.removeItem(TAGEBUCH_DRAFT_STORAGE_KEY);
      }
    } catch {
      // Keep the recovery copy if storage cannot be accessed.
    }
  }

  // Every change is written a moment after the typing pauses.
  function scheduleAutosave() {
    unsavedChanges = true;
    preserveDraft();
    clearAutosaveTimer();
    autosaveTimer = setTimeout(() => {
      autosaveTimer = null;
      void saveEntry();
    }, AUTOSAVE_DELAY_MS);
  }

  async function waitForSaveInFlight() {
    while (saveInFlight) {
      await saveInFlight;
    }
  }

  // Writes the draft as it stands. Saves run one at a time, and the draft is
  // never replaced by the server's copy, so typing during a save is kept and
  // goes out with the next one.
  function saveEntry({ keepalive = false } = {}) {
    clearAutosaveTimer();
    // Register the whole queue before yielding, so a flush also waits for
    // saves that have not started their network request yet.
    const saving = Promise.resolve(saveInFlight)
      .then(() => saveDraft({ keepalive }))
      .finally(() => {
        if (saveInFlight === saving) {
          saveInFlight = null;
        }
      });
    saveInFlight = saving;
    return saving;
  }

  async function saveDraft({ keepalive }) {
    const journal = journalState();
    const { draft } = journal;
    // A draft belongs to the day it was opened for. With no day open there
    // is nowhere to write it, and guessing today could overwrite that page.
    const date = journal.selectedDate;
    if (!date) {
      unsavedChanges = false;
      return;
    }
    // Clearing the page removes the day. The draft is left as it is, so an
    // undo brings the text back and the next save restores the entry.
    const cleared = !draft.entryText.trim();
    unsavedChanges = false;
    const snapshot = preserveDraft();
    const payload = JSON.parse(snapshot);
    if (!keepalive) {
      setSaveState("Saving…");
    }

    try {
      if (cleared) {
        latestSpeechRequest += 1;
        await api.deleteTagebuchEntry(date, { keepalive });
        entryDeleted(date);
      } else {
        await api.saveTagebuchEntry(payload, { keepalive });
        savedDates.set(date, true);
      }
      acknowledgeDraft(snapshot);
      journal.error = "";
    } catch (error) {
      unsavedChanges = true;
      journal.error = error?.message || "Could not save the entry.";
      setSaveState("");
      renderStatus();
      return;
    }
    // Typing during the save is saved next; until then nothing is claimed.
    if (!keepalive) {
      setSaveState(unsavedChanges ? "" : "Saved");
    }
    // The list carries each day's count and correction flag. Only the list:
    // opening a day waits for this save, so it must not be started here.
    await loadEntryList();
    renderPanel();
  }

  async function flushAutosave({ keepalive = false } = {}) {
    clearAutosaveTimer();
    if (keepalive && (unsavedChanges || saveInFlight)) {
      preserveDraft();
    }
    await waitForSaveInFlight();
    if (unsavedChanges) {
      await saveEntry({ keepalive });
    }
  }

  function supportsDeleteDialogElement() {
    return typeof HTMLDialogElement !== "undefined" && deleteTagebuchDialog instanceof HTMLDialogElement;
  }

  function openDeleteDialog() {
    const journal = journalState();
    if (journal.pending || !journal.selectedDate) {
      return;
    }
    if (deleteTagebuchDialogText instanceof HTMLElement) {
      deleteTagebuchDialogText.textContent = (
        `${formatTagebuchDateLabel(journal.selectedDate)} will be removed permanently.`
      );
    }
    if (supportsDeleteDialogElement() && !deleteTagebuchDialog.open) {
      deleteTagebuchDialog.showModal();
    }
  }

  function closeDeleteDialog() {
    if (supportsDeleteDialogElement() && deleteTagebuchDialog.open) {
      deleteTagebuchDialog.close();
    }
  }

  async function confirmDelete() {
    const journal = journalState();
    if (journal.pending || !journal.selectedDate) {
      return;
    }

    // A save still on its way would bring the entry straight back.
    clearAutosaveTimer();
    const hadUnsavedChanges = unsavedChanges;
    unsavedChanges = false;
    latestSpeechRequest += 1;
    journal.pending = true;
    renderPanel();
    await waitForSaveInFlight();

    try {
      await api.deleteTagebuchEntry(journal.selectedDate);
      unsavedChanges = false;
      const recovery = readPendingDraft();
      if (recovery?.date === journal.selectedDate) {
        acknowledgeDraft(JSON.stringify(recovery));
      }
      entryDeleted(journal.selectedDate);
      journal.status = "Entry deleted";
      journal.error = "";
    } catch (error) {
      unsavedChanges = unsavedChanges || hadUnsavedChanges;
      journal.error = error?.message || "Could not delete the entry.";
    } finally {
      journal.pending = false;
      closeDeleteDialog();
    }

    if (!journal.error) {
      // The removed page leaves the box with it, so its text cannot be
      // saved again under another day.
      applyEntry(null, "");
      await refreshEntries();
    }
    renderPanel();
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    setEntriesCollapsed(
      storedBooleanPreference(TAGEBUCH_ENTRIES_COLLAPSED_STORAGE_KEY, false),
      { persist: false },
    );

    // Leaving the page (another app, closing the tab) writes what is waiting.
    if (typeof root.addEventListener === "function") {
      root.addEventListener("visibilitychange", () => {
        if (root.visibilityState === "hidden") {
          // keepalive lets the save finish even if the tab is closing.
          void flushAutosave({ keepalive: true });
        }
      });
    }

    // The two versions are tabs: a click picks one, and the arrow keys move
    // between them.
    for (const [tab, version] of [[tagebuchCorrectedTab, "corrected"], [tagebuchBetterTab, "better"]]) {
      if (!(tab instanceof HTMLButtonElement)) {
        continue;
      }
      tab.addEventListener("click", () => {
        setReviewVersion(version);
      });
      tab.addEventListener("keydown", (event) => {
        if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) {
          event.preventDefault();
          const next = event.key === "Home" ? "corrected"
            : event.key === "End" ? "better"
              : (reviewVersion() === "better" ? "corrected" : "better");
          setReviewVersion(next, { focus: true });
        }
      });
    }

    if (tagebuchSpeakButton instanceof HTMLButtonElement) {
      tagebuchSpeakButton.addEventListener("click", () => {
        void speakBetterVersion();
      });
    }

    if (tagebuchSpeakVoiceMenu instanceof HTMLElement) {
      tagebuchSpeakVoiceMenu.addEventListener("click", (event) => {
        const item = event.target?.closest?.(".tagebuch-speak-voice");
        if (item?.dataset?.voice) {
          void startSpeech(item.dataset.voice);
        }
      });
      tagebuchSpeakVoiceMenu.addEventListener("keydown", (event) => {
        const items = [...tagebuchSpeakVoiceMenu.querySelectorAll(".tagebuch-speak-voice")];
        const index = items.indexOf(root.activeElement);
        if (event.key === "Escape") {
          event.preventDefault();
          closeVoiceMenu({ focus: true });
        } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault();
          const step = event.key === "ArrowDown" ? 1 : -1;
          items[(index + step + items.length) % items.length]?.focus();
        } else if (event.key === "Tab") {
          closeVoiceMenu();
        }
      });
    }

    // A click anywhere else puts the menu of voices away.
    if (typeof root.addEventListener === "function") {
      root.addEventListener("pointerdown", (event) => {
        if (!voiceMenuOpen()) {
          return;
        }
        const target = event.target;
        if (tagebuchSpeakVoiceMenu.contains?.(target) || tagebuchSpeakButton?.contains?.(target)) {
          return;
        }
        closeVoiceMenu();
      });
    }

    // The remarks stay folded or open the way they were last left.
    if (tagebuchNotesPane instanceof HTMLElement) {
      tagebuchNotesPane.open = storedBooleanPreference(TAGEBUCH_NOTES_OPEN_STORAGE_KEY, false);
      tagebuchNotesPane.addEventListener("toggle", () => {
        persistBooleanPreference(TAGEBUCH_NOTES_OPEN_STORAGE_KEY, tagebuchNotesPane.open);
      });
    }

    if (tagebuchToggleEntriesButton instanceof HTMLButtonElement) {
      tagebuchToggleEntriesButton.addEventListener("click", () => {
        toggleEntriesCollapsed();
      });
    }

    if (tagebuchEntryInput instanceof HTMLTextAreaElement) {
      tagebuchEntryInput.addEventListener("input", () => {
        const journal = journalState();
        journal.draft.entryText = tagebuchEntryInput.value;
        journal.status = "";
        renderDraft();
        renderStatus();
        scheduleAutosave();
      });
    }

    if (tagebuchResponseInput instanceof HTMLTextAreaElement) {
      tagebuchResponseInput.addEventListener("input", () => {
        holdPastedResponse(tagebuchResponseInput.value);
        renderDraft();
        renderStatus();
        scheduleAutosave();
      });
    }

    if (tagebuchAskChatgptButton instanceof HTMLButtonElement) {
      tagebuchAskChatgptButton.addEventListener("click", () => {
        void askChatgptFeedback();
      });
    }

    if (tagebuchCopyPromptButton instanceof HTMLButtonElement) {
      tagebuchCopyPromptButton.addEventListener("click", () => {
        void copyPrompt();
      });
    }

    if (tagebuchEditTextButton instanceof HTMLButtonElement) {
      tagebuchEditTextButton.addEventListener("click", () => {
        toggleEditingText();
      });
    }

    if (tagebuchShowResponseButton instanceof HTMLButtonElement) {
      tagebuchShowResponseButton.addEventListener("click", () => {
        showFace("response");
      });
    }

    if (tagebuchBackToWritingButton instanceof HTMLButtonElement) {
      tagebuchBackToWritingButton.addEventListener("click", () => {
        showFace("write");
      });
    }

    if (tagebuchApplyResponseButton instanceof HTMLButtonElement) {
      tagebuchApplyResponseButton.addEventListener("click", () => {
        applyPastedResponse();
      });
    }

    if (tagebuchNewEntryButton instanceof HTMLButtonElement) {
      tagebuchNewEntryButton.addEventListener("click", () => {
        startNewEntry();
      });
    }

    if (tagebuchSearchInput instanceof HTMLElement) {
      tagebuchSearchInput.addEventListener("input", () => {
        journalState().searchQuery = tagebuchSearchInput.value;
        renderEntryList();
      });
    }

    if (tagebuchDeleteButton instanceof HTMLButtonElement) {
      tagebuchDeleteButton.addEventListener("click", () => {
        openDeleteDialog();
      });
    }

    if (cancelDeleteTagebuchButton instanceof HTMLButtonElement) {
      cancelDeleteTagebuchButton.addEventListener("click", () => {
        closeDeleteDialog();
      });
    }

    if (confirmDeleteTagebuchButton instanceof HTMLButtonElement) {
      confirmDeleteTagebuchButton.addEventListener("click", () => {
        void confirmDelete();
      });
    }

    if (supportsDeleteDialogElement()) {
      deleteTagebuchDialog.addEventListener("cancel", (event) => {
        if (journalState().pending) {
          event.preventDefault();
        }
      });
    }

    if (tagebuchEntryList instanceof HTMLElement) {
      tagebuchEntryList.addEventListener("click", (event) => {
        const target = event.target instanceof HTMLElement
          ? event.target.closest("[data-tagebuch-date]")
          : null;
        if (!(target instanceof HTMLElement)) {
          return;
        }
        const dateKey = target.dataset.tagebuchDate || "";
        if (!dateKey) {
          return;
        }
        if (dateKey === journalState().selectedDate) {
          cancelOpening();
          return;
        }
        void openEntry(dateKey, { silent: false }).then(() => {
          if (windowRef?.requestAnimationFrame) {
            windowRef.requestAnimationFrame(focusEntryInput);
          }
        });
      });
    }
  }

  return {
    askChatgptFeedback,
    bindEvents,
    copyPrompt,
    renderFeedbackButton,
    openEntry,
    refreshEntries,
    renderPanel,
    applyPastedResponse,
    saveEntry,
    flushAutosave,
    setEntriesCollapsed,
    setError,
    setReviewVersion,
    speakBetterVersion,
    startSpeech,
    setStatus,
    showFace,
    toggleEditingText,
    toggleEntriesCollapsed,
  };
}
