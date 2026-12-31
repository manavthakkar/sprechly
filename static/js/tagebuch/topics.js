import { germanTextMatcher, noMatchesText } from "../german-search.js";
import { uiIsGerman, uiSpelling } from "../i18n/language.js";
import { uiText } from "../i18n/text.js";
import { enhanceSelects, learnerOption } from "../select-menu.js";

// Library's pencil and the Vocab card bin.
const EDIT_ICON = [
  "M4.5 19.5 8.7 18.6 18.9 8.4a1.5 1.5 0 0 0 0-2.1l-1.2-1.2a1.5 1.5 0 0 0-2.1 0L5.4 15.3 4.5 19.5Z",
  "M13.8 6.9 17.1 10.2",
];
const DELETE_ICON = [
  "M4 7h16",
  "M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2",
  "M6.5 7l.8 12a2 2 0 0 0 2 1.9h5.4a2 2 0 0 0 2-1.9l.8-12",
  "M10 11v6",
  "M14 11v6",
];

export const LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"];

const BUILT_IN = [
  ["Daily Diary", "", ["Daily Diary"],
    "Was ist heute passiert? Wie hast du dich dabei gefühlt?",
    "What happened today? How did you feel about it?"],
  ["My last vacation", "A2", ["Travel", "Personal"],
    "Wo warst du im letzten Urlaub? Beschreibe einen Tag, an den du dich besonders gern erinnerst.",
    "Where did you go on your last vacation? Describe a day you remember fondly."],
  ["A farewell card", "A1", ["Card", "Work"],
    "Dein Kollege Leo zieht nach Berlin. Schreib ihm eine Karte. Bedanke dich und wünsche ihm Glück.",
    "Your colleague Leo is moving to Berlin. Write him a card, thank him and wish him luck."],
  ["A complaint to the city", "B1", ["Letter", "Formal"],
    "Seit Wochen ist die Straßenbeleuchtung in deiner Straße kaputt. Schreibe dem zuständigen Amt. Erkläre das Problem, beschreibe die Folgen und bitte um eine Lösung.",
    "The streetlights on your street have been broken for weeks. Write to the local authority. Explain the problem, describe its effects and request a solution."],
  ["Christmas plans", "A1", ["Everyday life", "Personal"],
    "Was machst du an Weihnachten? Wo bist du, wen triffst du und was gibt es zu essen?",
    "What are your plans for Christmas? Where will you be, whom will you see and what will you eat?"],
  ["A surprise birthday party", "A2", ["Planning", "Message"],
    "Du planst eine Überraschungsparty für eine Freundin. Schreib der Gruppe, wann und wo ihr feiert. Wer bringt was mit?",
    "You’re planning a surprise party for a friend. Tell the group when and where you’ll celebrate. Who will bring what?"],
  ["My happiest memory", "B1", ["Personal", "Story"],
    "Erzähle von deinem schönsten Erlebnis. Wer war dabei? Was macht diesen Moment für dich so besonders?",
    "Tell the story of your happiest memory. Who was there? What makes that moment special to you?"],
  ["A missed appointment", "A2", ["Email", "Formal"],
    "Du hast deinen Zahnarzttermin verpasst. Entschuldige dich per E-Mail, nenne den Grund und schlage zwei neue Termine vor.",
    "You missed a dentist appointment. Email an apology, explain why and suggest two new dates."],
  ["An invitation to dinner", "A1", ["Invitation", "Message"],
    "Lade einen Freund zum Abendessen ein. Sag ihm, wann er kommen soll, wo du wohnst und was du kochst.",
    "Invite a friend to dinner. Tell him when to come, where you live and what you’re cooking."],
  ["A job application", "B2", ["Letter", "Work", "Formal"],
    "Bewirb dich um eine Stelle in einem Reisebüro. Begründe dein Interesse und zeige anhand eines Beispiels, wie du mit schwierigen Kunden umgehst.",
    "Apply for a job at a travel agency. Explain your interest and give an example of how you handle difficult customers."],
  ["Free public transport?", "B2", ["Opinion", "Travel"],
    "Sollte der Nahverkehr kostenlos sein? Verfasse einen Forumsbeitrag, wäge Kosten und Nutzen ab und begründe deine Position.",
    "Should local public transport be free? Write a forum post weighing the costs and benefits and justify your position."],
  ["The four-day week", "C1", ["Opinion", "Work"],
    "Verfasse für den Betriebsrat eine Stellungnahme zur Viertagewoche. Berücksichtige unterschiedliche Interessen und schlage Kriterien für einen Pilotversuch vor.",
    "Write a position paper on the four-day week for the works council. Account for competing interests and propose criteria for a trial."],
  ["A changing neighbourhood", "C1", ["Story", "Personal"],
    "Schreibe für eine Lokalzeitung eine Reportage über den Wandel deines Viertels. Verknüpfe persönliche Beobachtungen mit den Perspektiven zweier Generationen.",
    "Write a feature for a local newspaper about changes in your neighbourhood. Weave your observations together with the perspectives of two generations."],
  ["The art of waiting", "C2", ["Essay", "Opinion"],
    "Schreibe ein satirisches Feuilleton über das Warten im Zeitalter der Sofortlieferung. Entwickle aus einer Alltagsszene eine gesellschaftliche These und hinterfrage sie ironisch.",
    "Write a satirical column on waiting in the age of instant delivery. Develop a social thesis from an everyday scene and question it with irony."],
].map(([title, level, tags, task, english]) => ({ title, level, tags, task, english }));

// The built-in names and tasks as this interface shows them. What gets saved keeps the original
// ones, so a writing and its hints belong to the same topic in both languages.
const shown = new Map(BUILT_IN.flatMap(({ title, tags, task }) => [
  ...[title, ...tags].map((name) => [name, uiText(name)]), [task, uiSpelling(task)],
]));
const stored = new Map([...shown].map(([original, local]) => [local, original]));

function renamed(topic, names) {
  if (!uiIsGerman() || !topic) return topic;
  const name = (text) => names.get(text) ?? text;
  return { ...topic, title: name(topic.title), task: name(topic.task), tags: (topic.tags || []).map(name) };
}

const originals = new WeakMap();
export function localTopic(topic) {
  const local = renamed(topic, shown);
  if (local !== topic) originals.set(local, topic);
  return local;
}
export const storedTopic = (topic) => originals.get(topic) ?? renamed(topic, stored);
export const TOPICS = BUILT_IN.map(localTopic);

export function parseTags(value) {
  return [...new Set(value.split(",").map((tag) => tag.trim()).filter(Boolean))];
}

export function topicTags(topics) {
  return [...new Set(topics.flatMap((topic) => topic.tags))].sort((a, b) => a.localeCompare(b));
}

export function matchesTopic(topic, query, tag, level, extra = "") {
  const text = [topic.title, topic.task, uiIsGerman() ? "" : topic.english, ...topic.tags, extra].join(" ");
  return (!level || topic.level === level) && (!tag || topic.tags.includes(tag))
    && germanTextMatcher(query)(text);
}

// Replaces the options after the first `fixed` ones, keeping the choice if it is still there.
export function fillOptions(select, values, fixed = 1) {
  const current = select.value;
  select.options.length = fixed;
  for (const value of values) select.add(learnerOption(value));
  select.value = current;
  if (select.selectedIndex < 0) select.value = "";
}

export function createTopicPicker(root, api, start, back) {
  const picker = root.getElementById("writingPicker");
  const browse = root.getElementById("writingBrowse");
  const form = root.getElementById("writingTopicForm");
  const fields = form.elements;
  const generate = root.getElementById("generateTopic");
  const exercise = form.querySelector("fieldset");
  const cancelEdit = root.getElementById("cancelTopicEdit");
  const save = form.querySelector('button[value="save"]');
  const error = root.getElementById("writingTopicError");
  const search = root.getElementById("topicSearch");
  const tag = root.getElementById("topicTag");
  const level = root.getElementById("topicLevel");
  const list = root.getElementById("topicList");
  const modes = picker.querySelectorAll("[data-mode]");
  let saved = [];
  let editing = null;
  let mode = "browse";
  let busy = false;
  let deleting = null;
  const deleteDialog = root.getElementById("deleteTopicDialog");
  const previewDialog = root.getElementById("topicPreviewDialog");
  let previewing = null;

  // Generate exercise is the orange button only until an exercise is shown.
  function showExercise(show) {
    exercise.hidden = !show;
    generate.classList.toggle("primary", !show);
  }

  function showError(message = "") {
    error.textContent = message;
    error.hidden = !message;
  }

  function card(topic) {
    const button = root.createElement("button");
    button.type = "button";
    button.className = "writing-topic";
    const meta = root.createElement("span");
    meta.textContent = topicLabels(topic).join(" · ");
    const title = root.createElement("strong");
    title.textContent = topic.title;
    const task = root.createElement("span");
    task.lang = "de";
    task.textContent = topic.task;
    button.append(meta, title, task);
    button.addEventListener("click", () => showPreview(topic));
    if (mode !== "saved") return button;

    const wrapper = root.createElement("div");
    wrapper.className = "writing-saved-topic";
    const actions = root.createElement("div");
    actions.className = "writing-topic-actions";
    const edit = iconButton("writing-edit-topic", `Edit ${topic.title}`, EDIT_ICON);
    edit.addEventListener("click", () => {
      showMode("edit", topic);
      fields.title.focus();
    });
    const remove = iconButton("writing-delete-topic", `Delete ${topic.title}`, DELETE_ICON);
    remove.addEventListener("click", () => askDelete(topic));
    actions.append(edit, remove);
    wrapper.append(button, actions);
    return wrapper;
  }

  function topicLabels(topic) {
    const labels = [topic.level, ...topic.tags.filter((tag) => tag !== topic.title)].filter(Boolean);
    return labels.length ? labels : [uiText("Free writing")];
  }

  // Cards show a fixed-size excerpt; the full topic opens here before writing starts.
  function showPreview(topic) {
    previewing = topic;
    root.getElementById("topicPreviewMeta").replaceChildren(...topicLabels(topic).map((text) => {
      const pill = root.createElement("span");
      pill.textContent = text;
      return pill;
    }));
    root.getElementById("topicPreviewTitle").textContent = topic.title;
    const task = root.getElementById("topicPreviewTask");
    task.textContent = topic.task;
    // My topics may have no task; an empty Deutsch box looks broken.
    task.parentElement.hidden = !topic.task;
    const englishPane = root.getElementById("topicPreviewEnglish");
    englishPane.hidden = !topic.english;
    englishPane.querySelector("p").textContent = topic.english || "";
    previewDialog.showModal();
  }

  function iconButton(className, label, paths) {
    const button = root.createElement("button");
    button.type = "button";
    button.className = `writing-topic-icon ${className}`;
    button.setAttribute("aria-label", label);
    button.title = label;
    // Fixed icon markup, no user text.
    button.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">${paths.map((d) => (
      `<path d="${d}" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"
        stroke-width="1.8"></path>`)).join("")}</svg>`;
    return button;
  }

  function askDelete(topic) {
    deleting = topic;
    deleteDialog.querySelector("p").textContent =
      `“${topic.title}” will be removed from My topics. Writing you already did on it stays saved.`;
    deleteDialog.showModal();
  }

  function renderTopics() {
    const topics = mode === "saved" ? saved : TOPICS;
    const filtered = topics.filter((topic) => matchesTopic(topic, search.value, tag.value, level.value));
    list.replaceChildren(...filtered.map(card));
    list.hidden = !filtered.length;
    root.getElementById("topicListEmpty").hidden = Boolean(filtered.length);
    root.getElementById("topicEmptyHeading").textContent = topics.length ? "No matching topics" : "No saved topics yet";
    root.getElementById("topicEmptyText").textContent = topics.length
      ? noMatchesText("topics match", search.value, tag.value || level.value)
      : "Save a topic to use it again here.";
    root.getElementById("topicClearFilters").hidden = !topics.length;
  }

  function clearFilters() {
    search.value = "";
    level.value = "";
    tag.value = "";
    menus.sync();
    renderTopics();
  }

  function fillTopic(topic) {
    for (const name of ["title", "task", "english", "level"]) fields[name].value = topic[name];
    fields.tags.value = topic.tags.join(", ");
  }

  function showMode(next, original = null) {
    mode = next;
    editing = original;
    showError();
    const activeMode = editing ? "saved" : mode;
    for (const button of modes) button.setAttribute("aria-pressed", String(button.dataset.mode === activeMode));
    browse.hidden = mode !== "browse" && mode !== "saved";
    form.hidden = !browse.hidden;
    generate.hidden = mode !== "ai";
    root.getElementById("writingCategory").hidden = generate.hidden;
    showExercise(mode !== "ai");
    fields.level.options[0].hidden = mode === "ai";
    form.reset();
    root.getElementById("writingEditTitle").hidden = !editing;
    cancelEdit.hidden = !editing;
    save.textContent = editing ? "Save changes" : "Save topic";
    save.classList.toggle("primary", Boolean(editing));
    form.querySelector('button[value="start"]').hidden = Boolean(editing);
    if (editing) fillTopic(editing);
    if (mode === "ai") fields.level.value = "B1";
    menus.sync();
    if (browse.hidden) return;
    fillOptions(tag, topicTags(mode === "saved" ? saved : TOPICS));
    clearFilters();
  }

  async function run(action) {
    if (busy) return;
    busy = true;
    showError();
    for (const button of picker.querySelectorAll("button, input, select, textarea")) button.disabled = true;
    try {
      await action();
    } catch (reason) {
      showError(reason.message || "Could not load the writing topic.");
    } finally {
      busy = false;
      for (const button of picker.querySelectorAll("button, input, select, textarea")) button.disabled = false;
    }
  }

  async function loadSaved() {
    saved = (await api.listWritingTopics()).topics.map(localTopic);
    showMode("saved");
  }

  for (const button of modes) {
    button.addEventListener("click", () => {
      if (button.dataset.mode === "saved") void run(loadSaved);
      else if (button.dataset.mode !== mode) showMode(button.dataset.mode);
    });
  }
  search.addEventListener("input", renderTopics);
  root.getElementById("topicClearFilters").addEventListener("click", () => {
    clearFilters();
    search.focus();
  });
  for (const field of [tag, level]) field.addEventListener("change", renderTopics);
  root.getElementById("writingCancel").addEventListener("click", back);
  cancelEdit.addEventListener("click", () => showMode("saved"));
  root.getElementById("closeTopicPreviewButton").addEventListener("click", () => previewDialog.close());
  // The card fills the dialog, so only a backdrop click lands on the dialog itself.
  previewDialog.addEventListener("click", (event) => {
    if (event.target === previewDialog) previewDialog.close();
  });
  root.getElementById("startTopicPreviewButton").addEventListener("click", () => {
    previewDialog.close();
    void start(previewing);
  });
  root.getElementById("cancelDeleteTopicButton").addEventListener("click", () => deleteDialog.close());
  root.getElementById("confirmDeleteTopicButton").addEventListener("click", () => {
    const topic = deleting;
    deleteDialog.close();
    void run(async () => {
      saved = (await api.deleteWritingTopic(storedTopic(topic))).topics.map(localTopic);
      showMode("saved");
    });
  });
  const menus = enhanceSelects(root, [tag, level, fields.category, fields.level]);
  for (const category of topicTags(TOPICS)) fields.category.add(learnerOption(category));
  fields.level.add(new Option("Any level", ""));
  fillOptions(fields.level, LEVELS);
  fillOptions(level, LEVELS);

  for (const field of [fields.category, fields.level]) {
    field.addEventListener("change", () => {
      if (mode === "ai") showExercise(false);
    });
  }

  generate.addEventListener("click", () => run(async () => {
    generate.textContent = "Generating…";
    try {
      const { topic } = await api.generateWritingTopic(fields.category.value, fields.level.value);
      fillTopic(topic);
      menus.sync();
      showExercise(true);
    } finally {
      generate.textContent = "Generate exercise";
    }
  }));

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (exercise.hidden) return;
    const topic = {
      title: fields.title.value.trim(), task: fields.task.value.trim(), english: fields.english.value.trim(),
      level: fields.level.value, tags: parseTags(fields.tags.value),
    };
    void run(async () => {
      const changed = storedTopic(topic);
      saved = (await api.saveWritingTopic(editing ? { ...changed, previous: storedTopic(editing) } : changed))
        .topics.map(localTopic);
      if (event.submitter?.value === "start") await start(topic);
      else showMode("saved");
    });
  });

  root.querySelector("#writingSuggestions .writing-topics").replaceChildren(
    ...TOPICS.slice(0, 3).map(card),
  );

  return {
    open() {
      showMode("browse");
      search.focus();
    },
    setAiReady(ready, usage) {
      generate.title = usage;
      picker.querySelector('[data-mode="ai"]').hidden = !ready;
      if (!ready && mode === "ai") showMode("browse");
    },
  };
}
