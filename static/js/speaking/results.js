import { uiLocale, uiSpelling } from "../i18n/language.js";
import { uiText } from "../i18n/text.js";
import { clockText } from "./session.js";

const PART_NAMES = {
  introduction: "Introduction",
  options: "Several options",
  advantage: "Advantage",
  disadvantage: "Disadvantage",
  comparison: "Comparison",
  example: "Example",
  opinion: "Your opinion",
  conclusion: "Conclusion",
  reason: "Reason",
  agreement: "Agreeing",
  disagreement: "Disagreeing",
};

export function recordingDate(recording) {
  return new Intl.DateTimeFormat(uiLocale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(recording.created_at));
}

// Shows one recording: the text to read and hear, and what the word lists found in it.
export function createSpeakingResults({ root, api, toWav, callbacks }) {
  const { aiReady, audioUrl = (url) => url, copyText, onEvaluated, recognitionReady, renderMarkdown } = callbacks;
  const element = (id) => root.getElementById(id);
  const title = element("speakingResultTitle");
  const date = element("speakingResultDate");
  const audio = element("speakingAudio");
  const status = element("speakingResultStatus");
  const evaluateButton = element("speakingEvaluate");
  const downloadNote = element("speakingDownloadNote");
  const evaluation = element("speakingEvaluation");
  const course = element("speakingCourse");
  const gaps = element("speakingGaps");
  const pointSection = element("speakingPointSection");
  const repeated = element("speakingRepeated");
  const text = element("speakingText");
  const copyButton = element("speakingCopyPrompt");
  const askButton = element("speakingAskAi");
  const feedbackStatus = element("speakingFeedbackStatus");
  const feedback = element("speakingFeedback");

  let shown = null;
  let evaluating = null;
  let asking = null;
  let sentences = [];

  const sameRecording = (recording) => shown?.recording.id === recording.id;
  const make = (tag, className = "", content = "") => {
    const node = root.createElement(tag);
    if (className) node.className = className;
    node.textContent = content;
    return node;
  };

  function playFrom(seconds) {
    audio.currentTime = seconds;
    void audio.play().catch(() => {});
  }

  function timeButton(seconds) {
    const button = make("button", "speaking-time", clockText(seconds));
    button.type = "button";
    button.setAttribute("aria-label", `Play from ${clockText(seconds)}`);
    button.addEventListener("click", () => playFrom(seconds));
    return button;
  }

  function sentenceButtons(list) {
    return list.flatMap((sentence) => {
      const button = make("button", "speaking-sentence", uiSpelling(sentence.text));
      button.type = "button";
      button.addEventListener("click", () => playFrom(sentence.start));
      sentences.push({ ...sentence, button });
      return [button, " "];
    });
  }

  function renderCourse({ checked, hits, gaps: stretches }, seconds) {
    course.hidden = !checked;
    element("speakingCourseNote").hidden = !checked;
    const share = (value) => `${Math.min(100, (value / seconds) * 100)}%`;
    course.replaceChildren(
      ...stretches.map(({ start, end }) => {
        const gap = make("span", "speaking-course-gap");
        gap.style.left = share(start);
        gap.style.width = share(end - start);
        return gap;
      }),
      ...hits.map((time) => {
        const hit = make("span", "speaking-course-hit");
        hit.style.left = share(time);
        return hit;
      }),
    );
  }

  function renderTopic(topic, seconds) {
    renderCourse(topic, seconds);
    if (!topic.checked) {
      gaps.replaceChildren(make("p", "", "Add a few points to your topic. Then the app can check whether you stay on it."));
      return;
    }
    if (!topic.gaps.length) {
      gaps.replaceChildren(make("p", "speaking-good", "Words from your topic came up all the way through."));
      return;
    }
    gaps.replaceChildren(...topic.gaps.map((gap) => {
      const box = make("div", "speaking-gap");
      const line = make("p");
      line.append(
        make("strong", "", `From ${clockText(gap.start)} to ${clockText(gap.end)} no word from your topic came up.`), " ",
        make("span", "", "Does this part belong to your topic?"), " ", timeButton(gap.start),
      );
      const quote = make("blockquote", "", uiSpelling(gap.text));
      quote.lang = "de";
      box.append(line, quote);
      return box;
    }));
  }

  function resultItem(found, name, details) {
    const item = make("li", found ? "speaking-found" : "speaking-missing");
    item.append(name, ...details);
    return item;
  }

  function german(content, tag = "span") {
    const node = make(tag, "", content);
    node.lang = "de";
    return node;
  }

  function renderPoints(points) {
    pointSection.hidden = !points.length;
    element("speakingPointResults").replaceChildren(...points.map((point) => resultItem(
      point.found, german(point.text), point.found ? [timeButton(point.start)] : [make("small", "", "not found")],
    )));
  }

  function renderStructure(parts) {
    element("speakingStructure").replaceChildren(...parts.map((part) => resultItem(
      part.found, make("span", "", PART_NAMES[part.part]),
      part.found
        ? [german(`«${uiSpelling(part.phrase)}»`, "small"), timeButton(part.start)]
        : [make("small", "", "For example:"), german(`«${part.example}»`, "small")],
    )));
  }

  function renderText({ answers, sentences: all }) {
    sentences = [];
    if (!answers.length) {
      const paragraph = make("p");
      paragraph.append(...sentenceButtons(all));
      text.replaceChildren(paragraph);
      return;
    }
    text.replaceChildren(...answers.flatMap((answer) => {
      const paragraph = make("p");
      if (answer.words) paragraph.append(...sentenceButtons(answer.sentences));
      if (answer.short) paragraph.append(make("small", "speaking-short", uiText(answer.words ? "Short answer" : "No answer")));
      return [german(answer.prompt, "h4"), paragraph];
    }));
  }

  function renderFeedback() {
    const { feedback: reply } = shown.recording;
    const ready = aiReady();
    askButton.hidden = !ready || !shown.prompt;
    askButton.disabled = asking === shown.recording.id;
    askButton.textContent = reply ? "Ask AI again" : "Ask AI";
    feedback.hidden = !reply;
    if (reply) renderMarkdown(feedback, reply);
  }

  // What the page can offer changes with the downloads and the connected AI.
  function renderOffers() {
    const { recording, evaluation: result } = shown;
    const busy = evaluating === recording.id;
    element("speakingResult").toggleAttribute("data-working", busy);
    evaluateButton.hidden = Boolean(result) || busy || !recognitionReady();
    downloadNote.hidden = Boolean(result) || busy || recognitionReady();
    if (result) renderFeedback();
  }

  function render() {
    const { recording, evaluation: result } = shown;
    title.textContent = recording.title;
    date.textContent = recordingDate(recording);
    evaluation.hidden = !result;
    renderOffers();
    if (!result) return;
    element("speakingDuration").textContent = clockText(result.duration_seconds);
    element("speakingPlanned").textContent = `${recording.minutes}:00`;
    element("speakingPace").textContent = result.words_per_minute;
    element("speakingWordCount").textContent = result.word_count;
    element("speakingNoWords").hidden = result.word_count > 0;
    element("speakingChecks").hidden = !result.word_count;
    renderTopic(result.topic, result.duration_seconds);
    renderPoints(result.points);
    renderStructure(result.structure);
    element("speakingRepeatedNone").hidden = result.repeated.length > 0;
    repeated.replaceChildren(...result.repeated.map(({ word, count }) => {
      const item = german(uiSpelling(word), "li");
      item.append(" ", make("small", "", `${count}×`));
      return item;
    }));
    renderText(result);
  }

  async function evaluate(blob = null) {
    const { recording } = shown;
    evaluating = recording.id;
    status.textContent = "The app listens to your recording. This can take a minute.";
    render();
    let result = null;
    let message = "";
    try {
      const wav = await toWav(blob || await api.fetchSpeakingAudio(recording));
      result = await api.evaluateSpeakingRecording(recording, wav);
    } catch (error) {
      message = error?.message || "Your recording could not be checked. Try again.";
    }
    evaluating = null;
    if (result) onEvaluated(result.recording);
    if (!sameRecording(recording)) return;
    if (result) shown = result;
    status.textContent = message;
    render();
  }

  // A fresh recording comes with its sound, so it does not have to be loaded again.
  async function open(topicId, id, { blob = null } = {}) {
    const result = await api.getSpeakingRecording(topicId, id);
    shown = result;
    status.textContent = "";
    feedbackStatus.textContent = "";
    void loadAudio(result.recording, `/speaking/${encodeURIComponent(topicId)}/${encodeURIComponent(result.recording.file)}`);
    render();
    if (!result.evaluation && blob && recognitionReady()) void evaluate(blob);
  }

  async function loadAudio(recording, url) {
    audio.removeAttribute("src");
    const address = await audioUrl(url);
    if (sameRecording(recording)) audio.src = address;
  }

  function close() {
    shown = null;
    audio.pause();
    audio.removeAttribute("src");
  }

  async function playAsWav() {
    const { recording } = shown;
    try {
      const wav = await toWav(await api.fetchSpeakingAudio(recording));
      if (!sameRecording(recording)) return;
      const { currentTime, paused } = audio;
      audio.src = URL.createObjectURL(wav);
      audio.currentTime = currentTime;
      if (!paused) await audio.play();
    } catch { /* It still plays from the start. */ }
  }

  // Browsers save recordings without their length, and then the player can't jump to a sentence.
  audio.addEventListener("loadedmetadata", () => {
    if (audio.duration === Infinity) void playAsWav();
  });
  audio.addEventListener("timeupdate", () => {
    const time = audio.currentTime;
    for (const { start, end, button } of sentences) {
      button.classList.toggle("is-playing", !audio.paused && time >= start && time < end + 0.3);
    }
  });
  evaluateButton.addEventListener("click", () => evaluate());
  copyButton.addEventListener("click", async () => {
    try {
      await copyText(shown.prompt);
      feedbackStatus.textContent = "Copied. Paste it into any AI chat.";
    } catch {
      feedbackStatus.textContent = "Could not copy the request.";
    }
  });
  askButton.addEventListener("click", async () => {
    const { recording } = shown;
    asking = recording.id;
    feedbackStatus.textContent = "The AI reads your text…";
    renderFeedback();
    let message = "";
    let reply = "";
    try {
      ({ feedback: reply } = await api.getSpeakingFeedback(recording));
    } catch (error) {
      message = error?.message || "The AI did not answer. Try again.";
    }
    asking = null;
    if (!sameRecording(recording)) return;
    if (reply) shown.recording.feedback = reply;
    feedbackStatus.textContent = message;
    renderFeedback();
  });

  return { close, open, refresh: () => shown && renderOffers(), shown: () => shown?.recording };
}
