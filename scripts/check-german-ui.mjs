// Opens every view in German and fails when English text is left.
// Run like scripts/check-app.mjs: project venv active, puppeteer-core on NODE_PATH.
// Names of parts as arguments run only those: node scripts/check-german-ui.mjs vocab
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir, mkdtemp, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { setTimeout as delay } from "node:timers/promises";
import { LEARNER_TEXT } from "../static/js/i18n/learner-text.js";
import { TOPICS } from "../static/js/tagebuch/topics.js";

const puppeteer = createRequire(import.meta.url)("puppeteer-core");
const dictionaries = new URL("../static/js/i18n/german/", import.meta.url);
const samples = new URL("../assets/library-samples/", import.meta.url);
const words = text => String(text).toLowerCase().match(/\p{L}+(?:['’]\p{L}+)*/gu) || [];

const dictionary = {};
for (const name of await readdir(dictionaries)) {
  Object.assign(dictionary, (await import(new URL(name, dictionaries))).default);
}

// What the learner wrote or said. None of it may change.
const MEANING = `**Dictionary form:** der Regenschirm

## Sentence translation
I forgot my umbrella.

## Meaning in this sentence
Man hält ihn über den Kopf, wenn es regnet.

## Word details
- Mehrzahl: die Regenschirme

## Examples
1. **Der Regenschirm steht neben der Tür.**
   *(Gegenwart)*`;
const TEXT = { title: "Ein Regentag im Park", text: "Der Weg ist nass.\nDie Enten freuen sich.", tags: ["Wetterbericht"] };
const TALK = {
  mode: "talk", title: "Mein kleiner Balkon", points: ["Tomaten und Kräuter", "wenig Platz"], minutes: 4,
};
const DEBATE = {
  mode: "discussion", title: "Soll man jeden Tag kochen?", points: ["Am Abend sind viele müde."], minutes: 5,
};
const SPOKEN = ("Guten Tag. Ich spreche heute über meinen kleinen Balkon. Man kann dort Tomaten und Kräuter pflanzen "
  + "oder einfach lesen. Ein Vorteil ist die frische Luft. Ein Nachteil ist der wenige Platz. Im Vergleich zu einem "
  + "Garten ist ein Balkon klein. Zum Beispiel habe ich nur vier Töpfe. Meiner Meinung nach reicht das. "
  + "Zum Schluss möchte ich sagen dass ich meinen Balkon sehr mag. Vielen Dank.").split(" ");
const WRITING = {
  entry_text: "Gestern ich habe einen Regenschirm gekauft.",
  corrected_text: "Gestern habe ich einen Regenschirm gekauft.",
  better_text: "Gestern habe ich mir endlich einen Regenschirm gekauft.",
  notes_markdown: "- „Gestern ich habe“ → „Gestern habe ich“: Das Verb steht an der zweiten Stelle.",
  topic: { title: "Ein nasser Tag", task: "Erzähl von einem Tag im Regen.", english: "", level: "A2", tags: ["Wetter"] },
};
const DIARY = { entry_text: "Heute scheint die Sonne." };
const CARDS = [
  { word: "der Regenschirm", context: "Ich habe meinen Regenschirm vergessen.", meaning_markdown: MEANING },
  { word: "nass", context: "Meine Schuhe sind nass.", meaning_markdown: "Voll Wasser." },
];
const BASKET = { words: ["die Pfütze"], sentence: "Das Kind springt in die Pfütze." };
const HINT = { german: "nass werden", note: "Wasser abbekommen" };
const HINTS = { words: [HINT], connectors: [HINT], phrases: [HINT], grammar: [HINT] };
const learnerWords = new Set(words(JSON.stringify([
  TEXT, TALK, DEBATE, SPOKEN, WRITING, DIARY, BASKET, HINTS, TOPICS.map(topic => topic.task),
  CARDS.map(card => [card.word, card.context]), MEANING.replace(/^(##|I forgot).*/gm, "").replace("**Dictionary form:**", ""),
])));
for (const slug of await readdir(samples)) {
  const item = JSON.parse(await readFile(new URL(`${slug}/item.json`, samples), "utf8"));
  const source = dictionary[item.source] ? "" : item.source;
  for (const word of words([item.title, source, ...item.lines.map(line => `${line.german} ${line.speaker_name}`)].join(" "))) {
    learnerWords.add(word);
  }
}
const germanWords = new Set(words(Object.values(dictionary).join(" ")));
const english = new Set(words(Object.keys(dictionary).join(" ")).filter(word =>
  word.length > 1 && !germanWords.has(word) && !learnerWords.has(word)));

const found = new Map();
const unprotected = new Map();
const errors = [];

async function startServer(data) {
  const server = spawn("python", ["-u", "server.py", "--no-browser", "--host", "127.0.0.1", "--port", "0"], {
    env: { ...process.env, SPRECHLY_DATA_DIR: data, OPENAI_API_KEY: "", ANTHROPIC_API_KEY: "", SPRECHLY_PHONE_HOST: "127.0.0.1" },
    stdio: ["ignore", "pipe", "ignore"],
  });
  for await (const line of createInterface({ input: server.stdout })) {
    if (line.startsWith("Serving Sprechly on ")) return { server, url: new URL(line.split(" ").at(-1)) };
  }
  throw Error("Server failed to start");
}

async function addRecording(data, topic, id, turns) {
  const folder = join(data, "speaking", id);
  const recording = "20260301-180000-ab12";
  await mkdir(folder, { recursive: true });
  const saved = { ...topic, created_at: "2026-03-01T18:00:00+00:00", updated_at: "2026-03-01T18:00:00+00:00" };
  await writeFile(join(folder, "topic.json"), JSON.stringify(saved));
  await writeFile(join(folder, `${recording}.webm`), "");
  await writeFile(join(folder, `${recording}.json`), JSON.stringify({
    ...topic, id: recording, created_at: saved.created_at, file: `${recording}.webm`, duration_seconds: 62, turns,
    words: SPOKEN.map((word, index) => ({ word, start: index, end: index + 0.5 })), model: "parakeet-v3", feedback: "",
  }));
}

async function addLearnerData(data, url) {
  async function api(path, payload) {
    const response = await fetch(new URL(path, url), {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    assert.ok(response.ok, `${path}: ${response.status}`);
  }
  await api("/api/library/add-samples", {});
  await api("/api/library/speech-text", TEXT);
  await addRecording(data, TALK, "aaaa", []);
  await addRecording(data, DEBATE, "bbbb", [{ prompt: DEBATE.title, start: 0 }, { prompt: DEBATE.points[0], start: 30 }]);
  for (const card of CARDS) await api("/api/vocab/save", card);
  await api("/api/vocab/basket/add", BASKET);
  await api("/api/tagebuch/topics", WRITING.topic);
  await api("/api/tagebuch/save", { id: "2026-03-01-0123456789abcdef", date: "2026-03-01", ...WRITING });
  await api("/api/tagebuch/save", { id: "2026-03-02-0123456789abcdef", date: "2026-03-02", ...DIARY });
  const today = new Date().toISOString().slice(0, 10);
  for (const [log_id, date] of [["one", today], ["two", "2026-03-01"]]) {
    await api("/api/stats/log", { log_id, date, speaking_seconds: 700 });
  }
}

function readPage(learnerText) {
  const attributes = ["aria-label", "title", "placeholder", "alt", "aria-valuetext", "aria-description"];
  const texts = [];
  const place = element => {
    const named = element.closest("[id]");
    return `${named ? `#${named.id} ` : ""}${element.tagName.toLowerCase()}.${element.className?.baseVal ?? element.className}`;
  };
  for (const element of document.querySelectorAll("title, body, body *")) {
    if (element.matches("script, style, code, [lang=en], [lang=en] *, [data-english-only], [data-english-only] *")) continue;
    if (element.tagName !== "TITLE" && !element.checkVisibility()) continue;
    for (const name of attributes) if (element.getAttribute(name)) texts.push([element.getAttribute(name), `${place(element)}[${name}]`]);
    if (element.matches("textarea, input:not([type=checkbox], [type=radio], [type=range])")) {
      if (element.value) texts.push([element.value, place(element)]);
      continue;
    }
    for (const node of element.childNodes) if (node.nodeType === 3 && node.data.trim()) {
      texts.push([node.data, place(element), !element.closest(learnerText)]);
    }
  }
  return texts;
}

// Opens every list in the view and names those that are cut off or push their own button away.
async function openLists() {
  const inView = node => {
    const { left, top, width, height } = node.getBoundingClientRect();
    return [0.15, 0.5, 0.85].every(part => node.contains(document.elementFromPoint(left + width / 2, top + height * part)));
  };
  const cutOff = [];
  for (const button of document.querySelectorAll(".saved-library-menu-button:enabled")) {
    button.scrollIntoView({ block: "center" });
    if (!inView(button)) continue;
    button.click();
    await new Promise(done => setTimeout(done, 100));
    const list = document.getElementById(button.getAttribute("aria-controls"));
    if (!inView(button) || !inView(list)) cutOff.push(list.id);
    button.click();
  }
  return cutOff;
}

function createTester(page) {
  const mocks = new Map();
  const visible = selector => page.waitForSelector(selector, { visible: true });

  async function scan(step) {
    for (const [text, place, open] of await page.evaluate(readPage, LEARNER_TEXT)) {
      const parts = words(text.replace(/\S+@\S+/g, ""));
      if (parts.some(word => english.has(word))) found.set(text.replace(/\s+/g, " ").trim(), `${step}, ${place}`);
      const learners = parts.length > 0 && parts.every(word => learnerWords.has(word)) && parts.some(word => !germanWords.has(word));
      if (open && learners) unprotected.set(place, `${step}: ${text.trim().slice(0, 60)}`);
    }
  }

  return {
    page, scan, visible,
    // Answers of services that this check does not run.
    mock: (path, body, status = 200) => mocks.set(path, { status, contentType: "application/json", body: JSON.stringify(body) }),
    answer(request) {
      const mock = mocks.get(new URL(request.url()).pathname);
      return mock ? request.respond(mock) : request.continue();
    },
    async click(selector) {
      await (await visible(selector)).evaluate(node => node.click());
    },
    fill: (selector, text) => page.$eval(selector, (node, value) => {
      node.focus();
      node.value = value;
      node.dispatchEvent(new Event("input", { bubbles: true }));
      node.dispatchEvent(new Event("change", { bubbles: true }));
    }, text),
    async lists(name) {
      for (const list of await page.evaluate(openLists)) errors.push(`${name}: the list ${list} is cut off`);
    },
    closeDialogs: () => page.evaluate(() => document.querySelectorAll("dialog[open]").forEach(dialog => dialog.close())),
    async step(name, action) {
      const begun = Date.now();
      try {
        await action();
        await delay(60);
      } catch (error) {
        errors.push(`${name}: ${error.message}`);
        console.log(`FAILED ${name}: ${error.message}`);
        if (process.env.DEBUG) console.log(await page.evaluate(() => document.body.innerText.replace(/\s+/g, " ").slice(0, 1500)));
      }
      await scan(name);
      if (process.env.DEBUG && Date.now() - begun > 1500) console.log(`SLOW ${name}: ${Date.now() - begun} ms`);
    },
  };
}

async function settings({ page, step, click, fill, visible, scan, mock, lists, closeDialogs }) {
  await step("Settings", () => click("#appBrandButton"));
  for (const tab of ["general", "background", "ai", "downloads", "shortcuts", "guide"]) {
    await step(`Settings, ${tab}`, async () => {
      await click(`[data-settings-tab="${tab}"]`);
      await page.$$eval(".app-info-panel details, #appInfoPanelGuide details", all => all.forEach(node => { node.open = true; }));
    });
    await lists(`Settings, ${tab}`);
  }
  for (const tab of ["chatgpt", "openai", "anthropic"]) {
    await step(`Settings, AI, ${tab}`, async () => {
      await click('[data-settings-tab="ai"]');
      await click(`[data-ai-tab="${tab}"]`);
    });
    await lists(`Settings, AI, ${tab}`);
  }
  await step("Noun colours", async () => {
    await click('[data-settings-tab="general"]');
    await click("#grammarLegendButton");
  });
  await closeDialogs();
}

async function emptyViews({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Library, empty", () => visible("#savedPreviewEmpty"));
  for (const tab of ["practice", "speaking", "vocab", "stats", "tagebuch"]) {
    await step(`${tab}, empty`, () => click(`#${tab}TabButton`));
  }
  await step("Library, samples", async () => {
    await click("#setupTabButton");
    await click("#savedPreviewAddSamplesButton:enabled");
    await visible('[data-saved-slug="im-cafe"]');
  });
}

async function library({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Library, search without a match", async () => {
    await click("#setupTabButton");
    await fill("#savedSearchInput", "xyz");
  });
  await step("Library, sort menu", async () => {
    await click("#savedSearchClearButton");
    await click("#savedSortSelectButton");
  });
  await step("Library, tag menu", () => click("#savedTagPickerButton"));
  for (const slug of ["ein-morgen-in-berlin", "im-cafe", "fuenf-fakten-ueber-hamburg", "ein-regentag-im-park"]) {
    await step(`Library, ${slug}`, () => click(`[data-saved-slug="${slug}"]`));
  }
  await step("Library, edit", () => click("#editSavedButton"));
  await step("Library, leave the edit", async () => {
    await fill("#savedPreviewTitleInput", "Fünf Fakten");
    await click("#backSavedPreviewButton");
  });
  await closeDialogs();
  await step("Library, delete", async () => {
    await click("#backSavedPreviewButton");
    await click("#confirmDiscardSavedPreviewButton");
    await click("#deleteSavedButton");
  });
  await closeDialogs();
  const views = {
    chooseThorstenLibreButton: "showLibraryButton", chooseAudioTextButton: "showLibraryButton",
    chooseSpeechTextButton: "showLibraryFromSpeechButton", chooseYoutubeButton: "showLibraryFromYoutubeButton",
    chooseEasyGermanButton: "showLibraryFromEasyGermanButton", chooseAiTextButton: "showLibraryFromAiButton",
  };
  await page.reload();
  for (const [choice, back] of Object.entries(views)) {
    await step(`Create, ${choice}`, async () => {
      await click("#showCreateTextButton");
      await scan("Create, choice");
      await page.$eval(`#${choice}`, button => button.click());
    });
    await step(`Create, ${choice}, sent empty`, () => page.evaluate(() => {
      const view = [...document.querySelectorAll("#setupTabPanel section")].find(node =>
        /View$/.test(node.id) && node.id !== "savedLibraryBrowserView" && node.checkVisibility());
      view?.querySelectorAll(".primary").forEach(button => button.click());
    }));
    if (choice === "chooseThorstenLibreButton") {
      await step("Create, preview", async () => {
        await fill("#titleInput", "Ein Regentag");
        await fill("#textInput", "Anna: Es regnet.\nBen: Ich bleibe zu Hause.");
        await click("#previewLinesButton:enabled");
        await visible("#createPreviewPanel li, #createPreviewPanel .create-preview-line");
      });
    }
    await step("Create, back", () => page.$eval(`#${back}`, button => button.click()));
    await closeDialogs();
  }
}

async function speechMode({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Speech mode", async () => {
    await click("#setupTabButton");
    await click('[data-saved-slug="im-cafe"]');
    await click("#openSavedSpeechButton:enabled");
    await visible('.sentence-word[data-token-index="0"]');
  });
  await step("Speech mode, role", () => page.select("#speechRoleSelect", "Mia").catch(() => {}));
  await step("Speech mode, word", async () => {
    await click('.sentence-word[data-token-index="1"]');
    await visible("textarea.speech-meaning-input");
  });
  await step("Speech mode, saved meaning", async () => {
    await fill("textarea.speech-meaning-input", MEANING);
    await click('[data-action="save-speech-meaning"]:enabled');
    await visible(".speech-meaning-preview");
  });
  await step("Speech mode, checkpoint", async () => {
    await page.keyboard.press("Escape");
    await click("#speechCheckpointButton");
  });
  await step("Speech mode, playing", () => click("#speechPlayPauseButton:enabled"));
  await step("Speech mode, paused", () => click("#speechPlayPauseButton:enabled"));
  for (const mode of ["audio", "video"]) {
    await step(`Speech mode, ${mode} recording`, async () => {
      await click("#speechRecordingToggleButton:enabled");
      await visible(`#speechRecordingToggleButton[data-recording-mode="${mode}"]`);
    });
  }
  await step("Speech mode, recording", async () => {
    await click("#speechPlayPauseButton:enabled");
    await visible("#recordingIndicator.active");
    // The app drops a recording that ends before the first sound.
    await delay(700);
    await click("#endSpeechButton:enabled");
    await visible("#saveSessionRecordingButton:enabled");
  });
  await step("Speech mode, leave a recording", () => click("#speechRecordingToggleButton"));
  await closeDialogs();
}

async function repeatMode({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Repeat mode", async () => {
    await page.reload();
    await click('[data-saved-slug="ein-morgen-in-berlin"]');
    await click("#loadSavedButton:enabled");
    await visible("#playPauseButton:enabled");
  });
  await step("Repeat mode, switches", async () => {
    for (const id of ["repeatToggleButton", "highlightToggleButton", "autoplayToggleButton", "wordCheckToggleButton",
      "appInfoListeningModeToggle"]) {
      await click(`#${id}`);
      await scan(`Repeat mode, ${id}`);
      await click(`#${id}`);
    }
  });
  await step("Repeat mode, playing", () => click("#playPauseButton"));
  await step("Repeat mode, paused", () => click("#playPauseButton"));
  await step("Repeat mode, notes", async () => {
    await click("#openNotesButton");
    await fill("#notesTextarea", "Lena wohnt in Berlin.");
    await click("#saveNoteButton");
  });
  await step("Repeat mode, notes preview", () => click("#notesPreviewModeButton"));
  await step("Repeat mode, clear the note", async () => {
    await click("#notesEditModeButton");
    await click("#clearNoteButton");
  });
  await closeDialogs();
  await step("Repeat mode, recording", async () => {
    await click("#backToControlsButton");
    await click("#recordingToggleButton");
    await click("#playPauseButton");
    await visible("#recordingIndicator.active");
  });
  await step("Repeat mode, end", () => click("#endSessionButton"));
}

// AI, the voice and speech recognition as if they were set up. Their answers are made up.
async function connect({ page, mock }) {
  const real = path => page.evaluate(async address => (await fetch(address)).json(), path);
  const status = {
    ...await real("/api/status"), ai_ready: true, chatgpt_connected: true, vocab_review_audio_ready: true, warning: "",
  };
  const chatgpt = {
    connected: true, plan_enabled: true, ready: true, active_account_id: "one", model: "gpt-x", pending: false, error: "",
    accounts: [{ id: "one", label: "lea@example.com", connected: true }], models: [{ slug: "gpt-x", display_name: "GPT X" }],
  };
  mock("/api/status", status);
  mock("/api/chatgpt/status", chatgpt);
  mock("/api/chatgpt/models", { models: chatgpt.models, model: "gpt-x" });
  mock("/api/local-provider/status", {
    ...await real("/api/local-provider/status"), ready: true, downloads: { voice: true, translation: true },
    recognition: { installed: ["parakeet-v3"], model: "parakeet-v3" },
  });
  await page.reload();
  return status;
}

const LIMIT = { error: "Your ChatGPT usage limit was reached. Review your allowance in ChatGPT Settings > Usage." };

async function connectedSettings(tester) {
  const { page, step, click, mock } = tester;
  const status = await connect(tester);
  await settings(tester);
  const key = (name, source, rejected) => ({
    [`${name}_present`]: true, [`${name}_source`]: source, [`${name}_rejected`]: rejected, [`${name}_text_enabled`]: true, [`${name}_hint`]: "x7Qa",
  });
  for (const [name, source, rejected] of [["saved key", "saved", false], ["rejected key", "saved", true], ["key of the terminal", "environment", false]]) {
    mock("/api/status", { ...status, ...key("api_key", source, rejected), ...key("anthropic_key", source, rejected) });
    await step(`Settings, ${name}`, async () => {
      await page.reload();
      await click("#appBrandButton");
      await click('[data-settings-tab="ai"]');
    });
    for (const tab of ["openai", "anthropic"]) await step(`Settings, ${name}, ${tab}`, () => click(`[data-ai-tab="${tab}"]`));
  }
}

async function askAi(tester) {
  const { page, step, click, fill, visible, mock, closeDialogs } = tester;
  await connect(tester);
  await step("AI, word", async () => {
    await click('[data-saved-slug="im-cafe"]');
    await click("#openSavedSpeechButton:enabled");
    await click('.sentence-word[data-token-index="1"]');
    mock("/api/vocab/meaning", LIMIT, 502);
    await click('[data-action="ask-speech-meaning"]:enabled');
  });
  await step("AI, word, answer", async () => {
    mock("/api/vocab/meaning", { word: "der Regenschirm", surface_word: "Regenschirm", context: "", lemma: "der Regenschirm", meaning_markdown: MEANING });
    await click('[data-action="ask-speech-meaning"]:enabled');
    await visible(".speech-meaning-preview");
  });

  await step("AI, new card", async () => {
    await click("#vocabTabButton");
    await click("#vocabAddButton");
    await click("#addVocabModeAiButton");
    await fill("#addVocabWordInput", "das Gewitter");
    mock("/api/vocab/meaning", LIMIT, 502);
    await click("#addVocabAskAiButton:enabled");
  });
  await step("AI, new card, answer", async () => {
    mock("/api/vocab/meaning", { word: "das Gewitter", surface_word: "das Gewitter", context: "", lemma: "", meaning_markdown: MEANING });
    await click("#addVocabAskAiButton:enabled");
  });
  await closeDialogs();

  await step("AI, writing topic", async () => {
    await click("#tagebuchTabButton");
    await click("#tagebuchNewEntryButton");
    await click('#writingPicker [data-mode="ai"]');
    mock("/api/tagebuch/generate-topic", { error: "The generated exercise was incomplete. Try generating another." }, 502);
    await click("#generateTopic:enabled");
  });
  await step("AI, writing topic, answer", async () => {
    mock("/api/tagebuch/generate-topic", { topic: WRITING.topic });
    await click("#generateTopic:enabled");
    await page.$eval('#writingTopicForm [value="start"]', button => button.click());
    await visible("#tagebuchEntryInput");
  });
  await step("AI, hints", async () => {
    mock("/api/tagebuch/hints", { error: "The reply had no usable hints. Try again." }, 502);
    await click("#writingHintsButton:enabled");
  });
  await step("AI, hints, answer", async () => {
    mock("/api/tagebuch/hints", { hints: HINTS });
    await click("#writingHints button");
  });
  await step("AI, feedback", async () => {
    await fill("#tagebuchEntryInput", "Ich war im Regen.");
    mock("/api/tagebuch/feedback", { error: "OpenAI did not accept your API key. Replace it in Sprechly settings under AI & voice, or choose Local TTS." }, 502);
    await click("#tagebuchAskChatgptButton:enabled");
  });
  // No dictionary knows this text, so the page has to use its own words.
  await step("AI, unknown error", async () => {
    mock("/api/tagebuch/feedback", { error: "Unexpected trouble with the prompt." }, 502);
    await click("#tagebuchAskChatgptButton:enabled");
  });

  await step("AI, speaking", async () => {
    await click("#speakingTabButton");
    await visible('[data-topic="aaaa"]');
    await page.$eval('[data-topic="aaaa"] details button', button => button.click());
    mock("/api/speaking/feedback", LIMIT, 502);
    await click("#speakingAskAi:enabled");
  });
  await step("AI, speaking, answer", async () => {
    mock("/api/speaking/feedback", { feedback: "## Korrigierter Text\nIch spreche heute über meinen Balkon." });
    await click("#speakingAskAi:enabled");
  });
}

async function wordCheck(tester) {
  const { page, step, click, mock } = tester;
  await connect(tester);
  const answer = (text, understood) => mock("/api/speech/recognize", {
    text, duration_seconds: 3, words: text ? [{ word: "Heute", start: 0, end: 2.95 }] : [],
    expected_words: [{ text: "Heute", understood: true }, { text: "regnet", understood }],
  });
  // The learner's turn comes after the sentence, so a result takes a few seconds.
  const checked = title => page.waitForFunction(
    texts => texts.includes(document.querySelector("#wordCheckTitle").textContent) && !document.querySelector("#wordCheckAgainButton").hidden,
    { timeout: 12000 }, [title, dictionary[title]],
  );
  await step("Word check, some words", async () => {
    answer("Heute regnet es", false);
    await click('[data-saved-slug="im-cafe"]');
    await click("#loadSavedButton:enabled");
    await click("#recordingToggleButton:enabled");
    await click("#playPauseButton:enabled");
    await checked("The app did not understand these words:");
  });
  await step("Word check, nothing", async () => {
    answer("", false);
    await click("#wordCheckAgainButton");
    await checked("The app heard nothing. Check your microphone.");
  });
  await step("Word check, every word", async () => {
    answer("Heute regnet es", true);
    await click("#wordCheckAgainButton");
    await checked("The app understood every word.");
  });
}

async function vocab({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Vocab", () => click("#vocabTabButton"));
  for (const bucket of ["due", "new", "learning", "review", "all"]) {
    await step(`Vocab, ${bucket}`, () => click(`[data-vocab-bucket="${bucket}"]`));
  }
  await step("Vocab, search without a match", () => fill("#vocabSearchInput", "xyz"));
  await step("Vocab, card", async () => {
    await click("#vocabSearchClearButton");
    await click(".vocab-card-item, .vocab-card-item button");
  });
  await closeDialogs();
  await step("Vocab, basket", () => click("#vocabBasketButton"));
  await step("Vocab, basket, selected", () => click("#vocabBasketSelectAll"));
  await closeDialogs();
  await step("Vocab, new card", () => click("#vocabAddButton"));
  await step("Vocab, new card with AI", () => click("#addVocabModeAiButton"));
  await step("Vocab, new card, sent empty", async () => {
    await click("#addVocabModeWriteButton");
    await page.$eval("#confirmAddVocabButton", button => button.click());
  });
  await step("Vocab, new card, preview", async () => {
    await fill("#addVocabWordInput", "das Gewitter");
    await fill("#addVocabMeaningInput", MEANING);
    await click("#addVocabPreviewButton");
  });
  await closeDialogs();
  await step("Vocab, review", () => click("#vocabStartReviewButton:enabled"));
  await step("Vocab, answer", () => click("#vocabRevealButton:enabled"));
  await step("Vocab, rated", async () => {
    await click('[data-vocab-rating="good"]:enabled');
    await visible("#vocabUndoButton");
  });
  await step("Vocab, last card", async () => {
    await click("#vocabRevealButton:enabled");
    await click('[data-vocab-rating="easy"]:enabled');
    await visible(".is-review-complete");
  });
}

async function speaking({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Speaking", () => click("#speakingTabButton"));
  for (const mode of ["talk", "discussion"]) {
    await step(`Speaking, new ${mode}`, async () => {
      await click(`[data-speaking-new="${mode}"]`);
      await visible("#speakingEditor");
      await scan(`Speaking, new ${mode}`);
      await page.$eval("#speakingEditor", form => form.requestSubmit());
    });
    await step("Speaking, back", () => click("#speakingEditor [data-speaking-back]"));
  }
  for (const topic of ["aaaa", "bbbb"]) {
    await step(`Speaking, session of ${topic}`, () => click(`[data-topic="${topic}"] .speaking-actions button`));
    await step(`Speaking, recording of ${topic}`, async () => {
      await click("#speakingStart:enabled");
      await visible("#speakingFinish");
      if (topic === "aaaa") await click("#speakingPointsToggle");
      else await click("#speakingNext:enabled");
      await scan("Speaking, recording");
      await click("#speakingFinish");
      await visible("#speakingResult");
    });
    await step("Speaking, back", () => click("#speakingResult [data-speaking-back]"));
    await step(`Speaking, result of ${topic}`, async () => {
      await click("#speakingTabButton");
      await page.$eval(`[data-topic="${topic}"] details button`, button => button.click());
      await visible("#speakingResult");
    });
    await step("Speaking, delete a recording", () => click("#speakingDeleteRecording"));
    await closeDialogs();
    await step("Speaking, back", () => click("#speakingResult [data-speaking-back]"));
  }
}

async function writing({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Writing", async () => {
    await click("#tagebuchTabButton");
    await visible(".tagebuch-entry-button");
  });
  await step("Writing, search without a match", () => fill("#tagebuchSearchInput", "xyz"));
  await step("Writing, topics", async () => {
    await click("#writingClearFilters");
    await click("#tagebuchNewEntryButton");
    await visible("#topicList .writing-topic");
  });
  await step("Writing, topic", () => click("#topicList .writing-topic:nth-child(2)"));
  await closeDialogs();
  await step("Writing, topics without a match", () => fill("#topicSearch", "xyz"));
  await step("Writing, my topics", async () => {
    await click('#writingPicker [data-mode="saved"]');
    await visible(".writing-saved-topic");
  });
  await step("Writing, delete a topic", () => click(".writing-delete-topic"));
  await closeDialogs();
  await step("Writing, edit a topic", () => click(".writing-edit-topic"));
  await step("Writing, create a topic", () => click('#writingPicker [data-mode="custom"]'));
  await step("Writing, start", async () => {
    await click('#writingPicker [data-mode="browse"]');
    await click("#topicList .writing-topic");
    await click("#startTopicPreviewButton");
    await visible("#tagebuchEntryInput");
  });
  await step("Writing, saved draft", async () => {
    await fill("#tagebuchEntryInput", "Ich war im Regen.");
    await page.waitForResponse(response => response.url().endsWith("/api/tagebuch/save"));
  });
  await step("Writing, delete", () => click("#tagebuchDeleteButton"));
  await closeDialogs();
  await step("Writing, list", () => click("#tagebuchToggleEntriesButton"));
  await step("Writing, feedback", async () => {
    await click('[data-tagebuch-date="2026-03-01-0123456789abcdef"]');
    await visible("#tagebuchCorrectedTab");
  });
  await step("Writing, better version", () => click("#tagebuchBetterTab"));
}

async function stats({ page, step, click, fill, visible, scan, mock, closeDialogs }) {
  await step("Stats", async () => {
    await click("#statsTabButton");
    await visible("#statsPreviousMonthButton");
  });
  await step("Stats, month before", () => click("#statsPreviousMonthButton:enabled"));
}

// Signs a phone in. It asks for English, but the language of the computer counts.
async function openPhone({ page, step, click, visible, closeDialogs }) {
  await step("Settings, phone access", async () => {
    await click("#appBrandButton");
    await click('[data-settings-tab="general"]');
    await click("#phoneAccessToggle");
    await visible("#phoneAccessDetails");
    await page.$$eval("[data-phone-access] details, #phoneAccessOtherAddress", all => all.forEach(node => {
      node.open = true;
      node.hidden = false;
    }));
  });
  const [address, code] = await page.$$eval("#phoneAccessAddress, #phoneAccessCode", parts => parts.map(part => part.textContent));
  await closeDialogs();
  const screen = await (await page.browser().createBrowserContext()).newPage();
  screen.setDefaultTimeout(3000);
  await screen.setViewport({ width: 360, height: 640, isMobile: true, hasTouch: true });
  screen.on("pageerror", error => errors.push(`phone: ${error.message}`));
  await screen.evaluateOnNewDocument(() => localStorage.setItem("sprechly-ui-language", "en"));
  // The app made the certificate itself.
  await (await screen.createCDPSession()).send("Security.setIgnoreCertificateErrors", { ignore: true });
  const phone = createTester(screen);
  await phone.step("Phone, sign in", () => screen.goto(`${address}/login`));
  await phone.step("Phone, wrong code", async () => {
    await phone.fill("#code", "1");
    await phone.click("button");
    await screen.waitForFunction(() => !document.querySelector("button").disabled);
  });
  await phone.step("Phone, library", async () => {
    await screen.goto(`${address}/login#code=${code.replace(" ", "")}`);
    await screen.waitForSelector("html[data-translated] #savedLibraryList > *");
    await screen.$$eval(".phone-notice", all => all.forEach(node => { node.hidden = false; }));
  });
  return phone;
}

async function emptyPhone(tester) {
  const { step, click } = await openPhone(tester);
  for (const tab of ["practice", "speaking", "vocab"]) await step(`Phone, ${tab}, empty`, () => click(`#${tab}TabButton`));
}

async function phone(tester) {
  const { step, click, visible } = await openPhone(tester);
  await step("Phone, text", () => click('[data-saved-slug="im-cafe"]'));
  await step("Phone, Repeat mode", async () => {
    await click("#loadSavedButton:enabled");
    await visible("#playPauseButton");
  });
  await step("Phone, Speech mode", async () => {
    await click("#setupTabButton");
    await click("#openSavedSpeechButton:enabled");
    await visible('.sentence-word[data-token-index="0"]');
  });
  await step("Phone, speaking", async () => {
    await click("#speakingTabButton");
    await visible("#speakingTopics h3");
  });
  await step("Phone, new talk", () => click('[data-speaking-new="talk"]'));
  await step("Phone, cards", () => click("#vocabTabButton"));
  await step("Phone, review", async () => {
    await click("#vocabStartReviewButton:enabled");
    await click("#vocabRevealButton:enabled");
  });
}

const PARTS = {
  words: [wordCheck], ai: [askAi], connected: [connectedSettings], practice: [speechMode, repeatMode],
  library: [library], writing: [writing, speaking], vocab: [vocab, stats], start: [emptyPhone, emptyViews, settings],
  phone: [phone],
};

async function run(browser, name) {
  const data = await mkdtemp(join(tmpdir(), "sprechly-german-"));
  let server;
  try {
    let url;
    ({ server, url } = await startServer(data));
    if (name !== "start") await addLearnerData(data, url);
    const page = await (await browser.createBrowserContext()).newPage();
    page.setDefaultTimeout(3000);
    page.on("pageerror", error => errors.push(`${name}: ${error.message}`));
    const tester = createTester(page);
    await page.evaluateOnNewDocument(() => localStorage.setItem("sprechly-ui-language", "de"));
    await page.setRequestInterception(true);
    page.on("request", tester.answer);
    page.on("dialog", dialog => dialog.accept());
    await page.goto(url.href);
    for (const area of PARTS[name]) await area(tester);
    const missing = await page.evaluate(async () => [...(await import("/static/js/i18n/text.js")).translator.missing]);
    for (const text of missing) {
      if (words(text.slice(text.indexOf(": "))).some(word => english.has(word))) found.set(text, `translator, ${name}`);
      else if (process.env.DEBUG) console.log(`UNKNOWN ${name}, ${text}`);
    }
  } finally {
    if (server?.kill()) await once(server, "exit");
    await rm(data, { recursive: true, force: true });
  }
}

const started = Date.now();
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
  args: ["--mute-audio", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", "--lang=de-CH",
    "--disable-renderer-backgrounding", "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows"],
  defaultViewport: { width: 1440, height: 900 },
});
try {
  const waiting = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(PARTS);
  // Three windows at a time keep the computer usable.
  await Promise.all([1, 2, 3].map(async () => {
    while (waiting.length) await run(browser, waiting.shift());
  }));
} finally {
  await browser.close();
}
for (const [text, place] of found) console.log(`${text}\n    ${place}`);
for (const [place, text] of unprotected) console.log(`NOT PROTECTED ${place}\n    ${text}`);
console.log(`${found.size} English texts, ${unprotected.size} open learner texts, ${errors.length} errors, ${Math.round((Date.now() - started) / 1000)} s`);
assert.deepEqual(errors, []);
assert.equal(found.size + unprotected.size, 0);
