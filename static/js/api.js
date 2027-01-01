import { requestLanguage, uiIsGerman } from "./i18n/language.js";
import { uiError } from "./i18n/text.js";

// Shown when a request gets no answer at all, usually because the server
// was stopped. A server error with its own message keeps that message.
export const NETWORK_ERROR_MESSAGE = "Could not reach Sprechly. Check that it is still running.";

// Whether the server answered the last request at all; the header's
// Offline pill (server-status.js) follows it.
const reachabilityListeners = new Set();
let serverReachable = true;

function setServerReachable(reachable) {
  if (reachable === serverReachable) {
    return;
  }
  serverReachable = reachable;
  for (const listener of reachabilityListeners) {
    listener(reachable);
  }
}

export function onServerReachabilityChange(listener) {
  reachabilityListeners.add(listener);
}

// A phone has to sign in (sprechly/phone_handler.py). After a while the server no longer knows it.
const signInListeners = new Set();
let signedIn = true;

function setSignedIn(value) {
  if (value === signedIn) {
    return;
  }
  signedIn = value;
  for (const listener of signInListeners) {
    listener(value);
  }
}

export function onSignInChange(listener) {
  signInListeners.add(listener);
}

// Wraps each step that waits on the server (the request and reading its
// reply), so an answer cut off partway reads the same as no answer.
async function fromServer(step) {
  try {
    const result = await step;
    setServerReachable(true);
    return result;
  } catch (error) {
    if (error?.name === "AbortError") {
      throw error;
    }
    setServerReachable(false);
    const networkError = new Error(NETWORK_ERROR_MESSAGE, { cause: error });
    networkError.network = true;
    throw networkError;
  }
}

async function readJsonResponse(response) {
  const rawText = await fromServer(response.text());
  setSignedIn(response.status !== 401);
  let body;
  try {
    body = JSON.parse(rawText);
  } catch {
    // An unreadable reply must not acknowledge a save or discard a draft.
  }
  if (!response.ok) {
    const error = new Error(uiError(body?.error) || `Sprechly ran into a problem (error ${response.status}). Try again.`);
    error.status = response.status;
    throw error;
  }
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new Error("Sprechly returned an unreadable reply. Check whether your changes were saved.");
  }
  return body;
}

export async function fetchJson(path, payload = null, method = "GET", requestOptions = {}) {
  const options = { ...requestOptions, method };
  if (payload) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(payload);
  }

  return readJsonResponse(await fromServer(fetch(path, options)));
}

export async function fetchBlob(path, payload = null, method = "GET") {
  const options = { method };
  if (payload) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(payload);
  }

  const response = await fromServer(fetch(path, options));
  if (!response.ok) return readJsonResponse(response);
  return fromServer(response.blob());
}

export async function fetchFormJson(path, formData) {
  return fetchJson(path, null, "POST", { body: formData });
}

function withQuery(path, params = {}) {
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null) {
      continue;
    }
    searchParams.set(key, String(value));
  }

  const queryString = searchParams.toString();
  return queryString ? `${path}?${queryString}` : path;
}

export function downloadBackup() {
  return fetchBlob("/api/backup");
}

export function restoreBackup(file) {
  return fetchJson("/api/backup/restore", null, "POST", {
    headers: { "Content-Type": "application/zip", "X-Sprechly-Restore": "replace" },
    body: file,
  });
}

export function getSystemStatus() {
  return fetchJson("/api/status");
}

export function getPhoneAccess() {
  return fetchJson("/api/phone-access");
}

export function setPhoneAccess(enabled, language) {
  return fetchJson("/api/phone-access", { enabled, language }, "POST");
}

export function getChatGPTStatus() {
  return fetchJson("/api/chatgpt/status");
}

export function connectChatGPT(accountId = "") {
  return fetchJson("/api/chatgpt/connect", { account_id: accountId }, "POST");
}

export function cancelChatGPTSignIn() {
  return fetchJson("/api/chatgpt/cancel", {}, "POST");
}

export function disconnectChatGPT() {
  return fetchJson("/api/chatgpt/disconnect", {}, "POST");
}

export function getChatGPTModels({ refresh = false } = {}) {
  return fetchJson(refresh ? "/api/chatgpt/models?refresh=1" : "/api/chatgpt/models");
}

export function setChatGPTModel(model) {
  return fetchJson("/api/chatgpt/model", { model }, "POST");
}

export function getVoicePreviews() {
  return fetchJson("/api/voice-previews");
}

// The German interface shows no English, so its audio needs no translation.
function withoutTranslation(status) {
  return uiIsGerman() ? { ...status, translation: { ...status.translation, ready: true, installed: true } } : status;
}

export async function getLocalProviderStatus() {
  return withoutTranslation(await fetchJson("/api/local-provider/status"));
}

export async function installLocalProviderVoice(voice, { part = "" } = {}) {
  return withoutTranslation(await fetchJson("/api/local-provider/install", { voice, part }, "POST"));
}

// A 16 kHz WAV in, the understood text out; it never leaves this computer.
export function recognizeSpeech(recording, { expected = "" } = {}) {
  const form = new FormData();
  form.append("audio", recording, "recording.wav");
  form.append("expected", expected);
  return fetchFormJson("/api/speech/recognize", form);
}

export function listSpeakingTopics() {
  return fetchJson("/api/speaking/topics");
}

export function saveSpeakingTopic(topic) {
  return fetchJson("/api/speaking/topics", topic, "POST");
}

export function deleteSpeakingTopic(id) {
  return fetchJson("/api/speaking/topics/delete", { id }, "POST");
}

export function getSpeakingRecording(topicId, id) {
  return fetchJson(withQuery("/api/speaking/recording", { topic_id: topicId, id }));
}

export function saveSpeakingRecording(topicId, { blob, seconds, turns }) {
  const form = new FormData();
  form.append("audio", blob, "recording");
  form.append("topic_id", topicId);
  form.append("duration_seconds", String(seconds));
  form.append("turns", JSON.stringify(turns));
  return fetchFormJson("/api/speaking/recordings", form);
}

export function fetchSpeakingAudio({ topic_id: topicId, file }) {
  return fetchBlob(`/speaking/${encodeURIComponent(topicId)}/${encodeURIComponent(file)}`);
}

export function evaluateSpeakingRecording({ topic_id: topicId, id }, wav) {
  const form = new FormData();
  form.append("audio", wav, "recording.wav");
  form.append("topic_id", topicId);
  form.append("id", id);
  return fetchFormJson("/api/speaking/evaluate", form);
}

export function deleteSpeakingRecording({ topic_id: topicId, id }) {
  return fetchJson("/api/speaking/recordings/delete", { topic_id: topicId, id }, "POST");
}

export function getSpeakingFeedback({ topic_id: topicId, id }) {
  return fetchJson("/api/speaking/feedback", { topic_id: topicId, id }, "POST");
}

export function saySpeakingPrompt(text) {
  return fetchBlob("/api/speaking/say", { text }, "POST");
}

export function getStatsSummary({ year, month, today } = {}) {
  return fetchJson(withQuery("/api/stats/summary", { year, month, today }));
}

export function logStats(payload) {
  // keepalive lets the log finish even if the page is closing.
  return fetchJson("/api/stats/log", payload, "POST", { keepalive: true });
}

export function updateStatsStreakGoal(goalMinutes) {
  return fetchJson("/api/stats/streak-goal", { goal_minutes: goalMinutes }, "POST");
}

export function listLibraryItems() {
  return fetchJson("/api/library/list");
}

export function previewLibraryLines(payload) {
  return fetchJson("/api/library/preview-lines", payload, "POST");
}

export function createLibraryFromText(payload) {
  return fetchJson("/api/library/from-text", { ...payload, ...requestLanguage() }, "POST");
}

export function getLibraryTextCreateProgress(operationId) {
  return fetchJson(withQuery("/api/library/from-text/progress", { operation_id: operationId }));
}

export function createLibrarySpeechText(payload) {
  return fetchJson("/api/library/speech-text", payload, "POST");
}

export function createLibraryFromDescription(payload) {
  return fetchJson("/api/library/from-description", { ...payload, ...requestLanguage() }, "POST");
}

export function startLibraryYoutubeImport(payload) {
  return fetchJson("/api/library/youtube-import", payload, "POST");
}

export function getLibraryYoutubeImportStatus(operationId) {
  return fetchJson(withQuery("/api/library/youtube-import/status", { operation_id: operationId }));
}

export function createLibraryEasyGermanImport(formData) {
  return fetchFormJson("/api/library/easy-german-import", formData);
}

export function loadLibraryItem(slug) {
  return fetchJson("/api/library/load", { slug }, "POST");
}

export function updateLibraryItem(payload) {
  return fetchJson("/api/library/update", payload, "POST");
}

export function updateLibraryLineNote(payload) {
  return fetchJson("/api/library/line-note", payload, "POST");
}

export function updateLibraryTranscriptWord(payload) {
  return fetchJson("/api/library/transcript-word", payload, "POST");
}

export function getGrammarStatus() {
  return fetchJson("/api/grammar/status");
}

export function downloadGrammarDictionary() {
  return fetchJson("/api/grammar/download", {}, "POST");
}

export function reinstallGrammarDictionary() {
  return fetchJson("/api/grammar/reinstall", {}, "POST");
}

export function lookupGrammarHints(payload) {
  return fetchJson("/api/grammar/lookup", payload, "POST");
}

export function saveLibrarySpeechMeaning(payload) {
  return fetchJson("/api/library/speech-meaning", payload, "POST");
}

export function saveLibrarySpeechMark(payload) {
  return fetchJson("/api/library/speech-mark", payload, "POST");
}

export function translateLibraryItemEnglish(slug, progressId = "", aiProvider = "") {
  return fetchJson("/api/library/english-translation", { slug, progress_id: progressId, ai_provider: aiProvider }, "POST");
}

export function addSampleLibraryItems() {
  return fetchJson("/api/library/add-samples", {}, "POST");
}

export function deleteLibraryItem(slug) {
  return fetchJson("/api/library/delete", { slug }, "POST");
}

export function markLibraryItemPracticed(slug, {
  practiceSeconds = 0, countSession = true, logId, createdAt, practicedAt,
} = {}) {
  return fetchJson(
    "/api/library/practice",
    {
      slug,
      practice_seconds: Math.max(0, Math.round(Number(practiceSeconds) || 0)),
      count_session: Boolean(countSession),
      log_id: logId,
      created_at: createdAt,
      practiced_at: practicedAt,
    },
    "POST",
    { keepalive: true },
  );
}

export function saveLibraryPlaybackProgress(
  slug,
  { createdAt, wordIndex = 0, totalWords = 0, positionVersion = 0, keepalive = false } = {},
) {
  return fetchJson(
    "/api/library/playback-progress",
    {
      slug,
      created_at: createdAt,
      word_index: Math.max(0, Math.trunc(Number(wordIndex) || 0)),
      total_words: Math.max(0, Math.trunc(Number(totalWords) || 0)),
      position_version: Math.max(0, Math.trunc(Number(positionVersion) || 0)),
    },
    "POST",
    { keepalive: Boolean(keepalive) },
  );
}

export function getVocabDeck({ query = "", q = query, bucket = "all", reviewDelays = true, summaryOnly = false } = {}) {
  return fetchJson(withQuery("/api/vocab/deck", {
    q, bucket, review_delays: reviewDelays ? undefined : 0, summary_only: summaryOnly ? 1 : undefined,
  }));
}

export function getVocabReview({ limit = 20 } = {}) {
  return fetchJson(withQuery("/api/vocab/review", { limit }));
}

export function getVocabMeaning(payload) {
  return fetchJson("/api/vocab/meaning", payload, "POST");
}

export function saveVocabCard(payload) {
  return fetchJson("/api/vocab/save", payload, "POST");
}

export function submitVocabReview(payload) {
  return fetchJson("/api/vocab/review", payload, "POST");
}

export function getVocabReviewAudio(payload) {
  return fetchBlob("/api/vocab/review-audio", payload, "POST");
}

export function deleteVocabCard(cardKey) {
  return fetchJson("/api/vocab/delete", { card_key: cardKey }, "POST");
}

export function getVocabBasket() {
  return fetchJson("/api/vocab/basket");
}

// `sentences`, when given, pairs one sentence with each word instead of `sentence`.
export function addVocabBasketItems(words, sentence = "", replaceIds = [], sentences = null) {
  const body = { words, sentence, replace_ids: replaceIds };
  if (Array.isArray(sentences)) {
    body.sentences = sentences;
  }
  return fetchJson("/api/vocab/basket/add", body, "POST");
}

export function deleteVocabBasketItems(ids) {
  return fetchJson("/api/vocab/basket/delete", { ids }, "POST");
}

export function listWritingTopics() {
  return fetchJson("/api/tagebuch/topics");
}

export function saveWritingTopic(topic) {
  return fetchJson("/api/tagebuch/topics", topic, "POST");
}

export function deleteWritingTopic(topic) {
  return fetchJson("/api/tagebuch/topics/delete", topic, "POST");
}

export function generateWritingTopic(category, level) {
  return fetchJson("/api/tagebuch/generate-topic", { category, level, ...requestLanguage() }, "POST");
}

export function generateWritingHints(topic) {
  return fetchJson("/api/tagebuch/hints", { topic, ...requestLanguage() }, "POST");
}

export function listTagebuchEntries() {
  return fetchJson("/api/tagebuch/entries");
}

export function getTagebuchEntry(date) {
  const params = new URLSearchParams({ date: String(date || "") });
  return fetchJson(`/api/tagebuch/entry?${params.toString()}`);
}

export function saveTagebuchEntry(payload, { keepalive = false } = {}) {
  return fetchJson("/api/tagebuch/save", payload, "POST", { keepalive: Boolean(keepalive) });
}

export function deleteTagebuchEntry(date, { keepalive = false, ...version } = {}) {
  return fetchJson("/api/tagebuch/delete", { date, ...version }, "POST", { keepalive: Boolean(keepalive) });
}

// The tutor's reply to the Tagebuch prompt, from the connected ChatGPT plan.
export function getTagebuchFeedback(prompt, version) {
  return fetchJson("/api/tagebuch/feedback", { prompt, ...version }, "POST");
}

export function listTagebuchSpeechVoices() {
  return fetchJson("/api/tagebuch/speech-voices");
}

// The audio already made for this exact text, or a null item. Never creates any.
export function findTagebuchSpeech({ date, text }) {
  return fetchJson("/api/tagebuch/speech", { date, text, existing_only: true }, "POST");
}

export function createTagebuchSpeech({ date, text, voice = "" }) {
  return fetchJson("/api/tagebuch/speech", { date, text, voice }, "POST");
}

export function saveOpenAiKey(apiKey) {
  return fetchJson("/api/openai-key", { api_key: apiKey }, "POST");
}

export function setOpenAiKeyTextEnabled(enabled) {
  return fetchJson("/api/openai-key/text", { enabled }, "POST");
}

export function removeOpenAiKey() {
  return fetchJson("/api/openai-key/delete", {}, "POST");
}

export function getOpenAiKeyStatus() {
  return fetchJson("/api/openai-key");
}

export function saveAnthropicKey(apiKey) {
  return fetchJson("/api/anthropic-key", { api_key: apiKey }, "POST");
}

export function setAnthropicKeyTextEnabled(enabled) {
  return fetchJson("/api/anthropic-key/text", { enabled }, "POST");
}

export function removeAnthropicKey() {
  return fetchJson("/api/anthropic-key/delete", {}, "POST");
}

export function getAnthropicKeyStatus() {
  return fetchJson("/api/anthropic-key");
}

export function getClaudeModels() {
  return fetchJson("/api/anthropic-key/models");
}

export function setClaudeModel(model) {
  return fetchJson("/api/anthropic-key/model", { model }, "POST");
}
