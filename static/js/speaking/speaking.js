import { germanTextMatcher, noMatchesText } from "../german-search.js";
import { createSpeakingResults, recordingDate } from "./results.js";
import { clockText, createSpeakingSession } from "./session.js";

const DEFAULT_MINUTES = { talk: 4, discussion: 5 };
// A search field is worth its place only for a long list.
const MANY_TOPICS = 8;
const VIEWS = ["speakingLibrary", "speakingEditor", "speakingSession", "speakingResult"];

// The Speaking tab: the learner's own topics, a timed session and what the app understood.
export function createSpeakingController({ root, api, toWav, callbacks }) {
  const element = (id) => root.getElementById(id);
  const error = element("speakingError");
  const list = element("speakingTopics");
  const empty = element("speakingEmpty");
  const search = element("speakingSearch");
  const editor = element("speakingEditor");
  const titleInput = element("speakingTitle");
  const pointsInput = element("speakingPoints");
  const minutesInput = element("speakingMinutes");
  const saveButton = element("speakingSave");
  const dialog = element("speakingDialog");
  const dialogConfirm = element("speakingDialogConfirm");

  let topics = [];
  let loaded = false;
  let draft = { mode: "talk" };
  const waiting = [];
  let saving = false;
  let confirmed = null;

  const session = createSpeakingSession({ root, api, callbacks: { ...callbacks, onFinished: keep } });
  const results = createSpeakingResults({
    root, api, toWav, callbacks: { ...callbacks, onEvaluated: () => void load() },
  });

  function show(view, heading) {
    for (const id of VIEWS) element(id).hidden = id !== view;
    if (view !== "speakingResult") results.close();
    if (view !== "speakingSession") session.close();
    setError("");
    if (heading) element(heading).focus({ preventScroll: true });
    root.querySelector(".speaking-panel").scrollTop = 0;
  }

  function setError(message) {
    error.textContent = message;
    error.hidden = !message;
  }

  function button(label, action, { primary = false, describe = "" } = {}) {
    const node = root.createElement("button");
    node.type = "button";
    node.textContent = label;
    if (primary) node.className = "primary";
    if (describe) node.setAttribute("aria-describedby", describe);
    node.addEventListener("click", action);
    return node;
  }

  function recordingRow(topic, recording) {
    const row = root.createElement("li");
    const open = button(recordingDate(recording), () => openRecording(topic.id, recording.id));
    const details = root.createElement("small");
    details.textContent = clockText(recording.duration_seconds);
    row.append(open, " ", details);
    if (recording.words_per_minute !== null) {
      const pace = root.createElement("small");
      pace.textContent = `${recording.words_per_minute} words per minute`;
      row.append(" ", pace);
    }
    return row;
  }

  function topicCard(topic) {
    const card = root.createElement("li");
    card.className = "speaking-topic";
    const heading = root.createElement("h3");
    heading.id = `speakingTopic-${topic.id}`;
    heading.lang = "de";
    heading.textContent = topic.title;
    const kind = root.createElement("p");
    kind.className = "speaking-kind";
    kind.append(...[topic.mode === "talk" ? "Talk" : "Discussion", `${topic.minutes} min`].map((text) => {
      const part = root.createElement("span");
      part.textContent = text;
      return part;
    }));
    const actions = root.createElement("div");
    actions.className = "speaking-actions";
    actions.append(
      button("Practise", () => openSession(topic), { primary: true, describe: heading.id }),
      button("Edit", () => openEditor(topic), { describe: heading.id }),
      button("Delete", () => confirm("topic", () => removeTopic(topic)), { describe: heading.id }),
    );
    card.append(kind, heading, actions);
    if (topic.recordings.length) {
      const recordings = root.createElement("details");
      const summary = root.createElement("summary");
      summary.textContent = topic.recordings.length === 1 ? "1 recording" : `${topic.recordings.length} recordings`;
      const rows = root.createElement("ul");
      rows.append(...topic.recordings.map((recording) => recordingRow(topic, recording)));
      recordings.append(summary, rows);
      card.append(recordings);
    }
    return card;
  }

  function renderList() {
    const opened = new Set([...list.querySelectorAll("details[open]")].map((node) => node.parentNode.dataset.topic));
    const matches = germanTextMatcher(search.value);
    const found = topics.filter((topic) => matches([topic.title, ...topic.points].join("\n")));
    list.replaceChildren(...found.map((topic) => {
      const card = topicCard(topic);
      card.dataset.topic = topic.id;
      const recordings = card.querySelector("details");
      if (recordings) recordings.open = opened.has(topic.id);
      return card;
    }));
    empty.hidden = !loaded || topics.length > 0;
    element("speakingSearchField").hidden = topics.length <= MANY_TOPICS && !search.value;
    element("speakingNoMatch").textContent = topics.length && !found.length ? noMatchesText("topics match", search.value) : "";
  }

  async function load() {
    try {
      ({ topics } = await api.listSpeakingTopics());
      loaded = true;
      renderList();
    } catch (failure) {
      setError(failure?.message || "Your topics could not be loaded.");
    }
  }

  function renderEditor() {
    const talk = draft.mode === "talk";
    element("speakingEditorHeading").textContent = draft.id
      ? (talk ? "Edit talk" : "Edit discussion")
      : (talk ? "New talk" : "New discussion");
    element("speakingTitleLabel").textContent = talk ? "Topic" : "Question";
    element("speakingPointsLabel").textContent = talk ? "Your points, one per line" : "Arguments of the other side, one per line";
    element("speakingPointsNote").textContent = talk
      ? "You see them while you speak. Afterwards the app looks for them in your talk."
      : "The app speaks them one after the other and waits for your answer.";
  }

  function openEditor(topic) {
    draft = { mode: topic.mode, id: topic.id };
    titleInput.value = topic.title || "";
    pointsInput.value = (topic.points || []).join("\n");
    minutesInput.value = topic.minutes || DEFAULT_MINUTES[topic.mode];
    renderEditor();
    show("speakingEditor");
    titleInput.focus();
  }

  async function saveTopic(event) {
    event.preventDefault();
    if (saveButton.disabled) return;
    saveButton.disabled = true;
    try {
      const { topic } = await api.saveSpeakingTopic({
        ...draft, title: titleInput.value, points: pointsInput.value.split("\n"), minutes: Number(minutesInput.value),
      });
      void load();
      openSession(topic);
    } catch (failure) {
      setError(failure?.message || "Your topic could not be saved.");
    } finally {
      saveButton.disabled = false;
    }
  }

  function openSession(topic) {
    session.open(topic);
    show("speakingSession", "speakingSessionTitle");
  }

  async function openRecording(topicId, id, options) {
    try {
      await results.open(topicId, id, options);
      show("speakingResult", "speakingResultTitle");
    } catch (failure) {
      setError(failure?.message || "This recording could not be opened.");
    }
  }

  // Holds on to each recording until the server has it, so nothing that was said gets lost.
  function keep(recording) {
    waiting.push(recording);
    return saveWaiting();
  }

  async function saveWaiting() {
    if (saving) return;
    saving = true;
    let last = null;
    try {
      while (waiting.length) {
        const { topic, blob, seconds, turns } = waiting[0];
        const { recording } = await api.saveSpeakingRecording(topic.id, { blob, seconds, turns });
        waiting.shift();
        callbacks.logSpeakingTime(seconds);
        last = { topicId: topic.id, id: recording.id, blob };
      }
    } catch (failure) {
      setError(failure?.message || "Your recording could not be saved.");
    }
    saving = false;
    element("speakingUnsaved").hidden = !waiting.length;
    if (!last) return;
    void load();
    if (!session.running()) await openRecording(last.topicId, last.id, { blob: last.blob });
  }

  async function removeTopic(topic) {
    await api.deleteSpeakingTopic(topic.id);
    await load();
  }

  async function removeRecording() {
    const recording = results.shown();
    await api.deleteSpeakingRecording(recording);
    await load();
    show("speakingLibrary", "speakingLibraryHeading");
  }

  const QUESTIONS = {
    topic: ["Delete this topic?", "Its recordings and results are deleted too.", "Delete"],
    recording: ["Delete this recording?", "The text and the results are deleted too.", "Delete"],
    session: ["Discard this recording?", "What you just said is not kept.", "Discard"],
  };

  function confirm(kind, action) {
    const [title, text, label] = QUESTIONS[kind];
    element("speakingDialogTitle").textContent = title;
    element("speakingDialogText").textContent = text;
    dialogConfirm.textContent = label;
    confirmed = action;
    dialog.showModal();
  }

  async function confirmDialog() {
    const action = confirmed;
    confirmed = null;
    dialog.close();
    try {
      await action?.();
    } catch (failure) {
      setError(failure?.message || "That did not work. Try again.");
    }
  }

  function bindEvents() {
    for (const node of root.querySelectorAll("[data-speaking-new]")) {
      node.addEventListener("click", () => openEditor({ mode: node.dataset.speakingNew }));
    }
    for (const node of root.querySelectorAll("[data-speaking-back]")) {
      node.addEventListener("click", () => {
        show("speakingLibrary", "speakingLibraryHeading");
        void load();
      });
    }
    for (const node of root.querySelectorAll("[data-speaking-downloads]")) {
      node.addEventListener("click", () => callbacks.openDownloads(node));
    }
    search.addEventListener("input", renderList);
    editor.addEventListener("submit", saveTopic);
    element("speakingRetry").addEventListener("click", saveWaiting);
    element("speakingDiscard").addEventListener("click", () => confirm("session", session.discard));
    element("speakingDeleteRecording").addEventListener("click", () => confirm("recording", removeRecording));
    element("speakingAgain").addEventListener("click", () => {
      const { topic_id: id } = results.shown();
      const topic = topics.find((entry) => entry.id === id);
      if (topic) openSession(topic);
    });
    element("speakingDialogCancel").addEventListener("click", () => dialog.close());
    dialogConfirm.addEventListener("click", confirmDialog);
  }

  return {
    bindEvents,
    enter: load,
    // Another tab is no reason to lose the recording: it ends here and is saved.
    leave: () => session.finish(),
    refresh: results.refresh,
    running: session.running,
    unsaved: () => session.running() || waiting.length > 0,
  };
}
