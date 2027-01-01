// Run from the checkout with the project venv active and puppeteer-core on NODE_PATH.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, readdir, rm } from "node:fs/promises";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { setTimeout as delay } from "node:timers/promises";

const puppeteer = createRequire(import.meta.url)("puppeteer-core");
const data = await mkdtemp(join(tmpdir(), "sprechly-browser-"));
const errors = [];
let server, browser;

async function start(port = 0) {
  server = spawn("python", ["-u", "server.py", "--no-browser", "--host", "127.0.0.1", "--port", String(port)], {
    env: { ...process.env, SPRECHLY_DATA_DIR: data, OPENAI_API_KEY: "", ANTHROPIC_API_KEY: "", SPRECHLY_PHONE_HOST: "127.0.0.1" },
    stdio: ["ignore", "pipe", "pipe"],
  });
  server.stderr.on("data", bytes => { if (!bytes.toString().startsWith("127.0.0.1 ")) process.stderr.write(bytes); });
  const lines = createInterface({ input: server.stdout });
  for await (const line of lines) {
    if (line.startsWith("Serving Sprechly on ")) return new URL(line.split(" ").at(-1));
  }
  throw Error("Server failed to start");
}

async function stop() {
  if (server?.kill()) await once(server, "exit");
}

try {
  const url = await start();
  browser = await puppeteer.launch({
    executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
    args: ["--mute-audio", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
    defaultViewport: { width: 1440, height: 900 },
  });
  const context = await browser.createBrowserContext({ downloadBehavior: { policy: "allow", downloadPath: data } });
  const page = await context.newPage();
  page.setDefaultTimeout(12000);
  page.on("pageerror", error => errors.push(error.message));
  await page.evaluateOnNewDocument(() => {
    if (location.protocol === "http:") localStorage.setItem("sprechly-ui-language", "en");
  });
  const visible = selector => page.waitForSelector(selector, { visible: true });
  async function click(selector) {
    await page.locator(selector).click();
  }
  async function cancelReload() {
    const warning = new Promise(resolve => page.once("dialog", resolve));
    await page.evaluate(() => setTimeout(() => location.reload(), 0));
    const prompt = await Promise.race([warning, delay(3000)]);
    assert.equal(prompt?.type(), "beforeunload");
    await prompt.dismiss();
  }
  await page.goto(url.href);
  console.log("Empty Library and downloads completed in another tab");
  await visible("#savedPreviewDownloadsButton");
  await page.setViewport({ width: 320, height: 820 });
  assert.ok(await page.evaluate(() => savedPreviewEmpty.scrollWidth <= savedPreviewEmpty.clientWidth));
  await page.setViewport({ width: 1440, height: 900 });
  let statusReads = 0;
  const installed = request => {
    if (!request.url().endsWith("/api/local-provider/status")) return request.continue();
    statusReads++;
    return request.respond({ contentType: "application/json", body: JSON.stringify({
      ready: true, downloads: { voice: true, translation: true },
    }) });
  };
  await page.setRequestInterception(true);
  page.on("request", installed);
  await click("#savedPreviewDownloadsButton");
  await visible('[data-download="translation"] [data-download-installed]');
  await page.keyboard.press("Escape");
  await visible("#savedPreviewAddSamplesButton.primary");
  assert.equal(statusReads, 1);
  await page.setRequestInterception(false);
  page.off("request", installed);

  console.log("Closed meaning drafts and reload");
  await click("#savedPreviewAddSamplesButton:enabled");
  await click('[data-saved-slug="im-cafe"]');
  await click("#openSavedSpeechButton:enabled");
  const word = '.sentence-word[data-token-index="0"]';
  await click(word);
  await visible("textarea.speech-meaning-input");
  await page.type("textarea.speech-meaning-input", "My draft");
  await page.keyboard.press("Escape");
  await cancelReload();
  await click(word);
  await click("#notesEditModeButton");
  assert.equal(await page.$eval("textarea.speech-meaning-input", el => el.value), "My draft");
  await click('[data-action="save-speech-meaning"]:enabled');
  await visible(".speech-meaning-preview");
  await page.keyboard.press("Escape");
  assert.ok(await page.evaluate(() => window.dispatchEvent(new Event("beforeunload", { cancelable: true }))));

  console.log("Recording and offline practice logs");
  await click("#speechRecordingToggleButton:enabled");
  await visible('#speechRecordingToggleButton[data-recording-mode="audio"]');
  await click("#speechPlayPauseButton:enabled");
  await visible("#recordingIndicator.active");
  await delay(1200);
  await page.setOfflineMode(true);
  await page.keyboard.press("Space");
  await page.waitForSelector('#recordingIndicator[aria-hidden="true"]');
  await visible("#serverOfflineIndicator");
  const pendingLog = await page.evaluate(() => {
    const key = Object.keys(localStorage).find(key => key.startsWith("sprechly-stats-log-"));
    return JSON.parse(localStorage.getItem(key));
  });
  assert.ok(pendingLog.speaking_seconds > 0);
  await page.setOfflineMode(false);
  await page.waitForFunction(() => !Object.keys(localStorage).some(key => key.startsWith("sprechly-stats-log-")));
  const stats = await (await fetch(new URL("/api/stats/summary", url))).json();
  const library = await (await fetch(new URL("/api/library/list", url))).json();
  assert.equal(stats.total_speaking_seconds, pendingLog.speaking_seconds);
  assert.equal(library.items.find(item => item.slug === "im-cafe").practice_seconds, pendingLog.speaking_seconds);

  console.log("Recording and draft protection");
  await click("#speechRecordingToggleButton");
  await click("#cancelPracticeModeSwitchButton");
  await visible('#speechRecordingToggleButton[data-recording-mode="audio"]');
  await click("#endSpeechButton:enabled");
  await visible("#saveSessionRecordingButton:enabled");
  await click("#endSpeechButton[data-action=reset]");
  await click("#cancelPracticeModeSwitchButton");
  await click("#speechRecordingToggleButton");
  await visible('#speechRecordingToggleButton[data-recording-mode="video"]');
  await click("#speechRecordingToggleButton");
  await visible('#speechRecordingToggleButton[data-recording-mode="off"]');
  await click("#speechPlayPauseButton:enabled");
  await page.waitForFunction(() => speechPlayPauseButton.title.includes("Pause"));
  await page.keyboard.press("?");
  await visible("#appInfoPanelShortcuts");
  await page.waitForFunction(() => !speechPlayPauseButton.title.includes("Pause"));
  await page.keyboard.press("Escape");
  await click("#speechPlayPauseButton:enabled");
  await page.waitForFunction(() => speechPlayPauseButton.title.includes("Pause"));
  await click("#speechRecordingToggleButton");
  await click("#cancelPracticeModeSwitchButton");
  await visible('#speechRecordingToggleButton[data-recording-mode="off"]');
  await visible("#saveSessionRecordingButton:enabled");

  console.log("Mid-play retake and background pause");
  await click("#speechRecordingToggleButton");
  await click("#confirmPracticeModeSwitchButton");
  await visible('#speechRecordingToggleButton[data-recording-mode="audio"]');
  await visible("#recordingIndicator.active");
  const spoken = await page.$$eval(".sentence-word.spoken", words => words.length);
  await page.waitForFunction(count =>
    document.querySelectorAll(".sentence-word.spoken").length >= count + 3, {}, spoken);
  const blank = await context.newPage();
  await page.waitForSelector('#recordingIndicator[aria-hidden="true"]');
  await blank.close();
  await page.bringToFront();
  await click("#endSpeechButton:enabled");
  await visible("#saveSessionRecordingButton:enabled");
  await click('.sentence-word[data-token-index="2"]');
  await visible("textarea.speech-meaning-input");
  await page.type("textarea.speech-meaning-input", "Discard this meaning");
  await page.keyboard.press("Escape");
  await click("#speechPlayPauseButton:enabled");
  await click("#confirmPracticeModeSwitchButton");
  await visible("#recordingIndicator.active");
  await visible("#endSpeechButton[data-action=end]");
  assert.ok(await page.$eval("#saveSessionRecordingButton", el => el.disabled));
  await delay(700);
  await click("#endSpeechButton:enabled");
  await visible("#saveSessionRecordingButton:enabled");
  await click("#setupTabButton");
  await click('[data-saved-slug="ein-morgen-in-berlin"]');
  await click("#loadSavedButton:enabled");
  await visible("#practiceModeSwitchDialog[open]");
  assert.match(await page.$eval("#practiceModeSwitchDialogText", el => el.textContent), /unsaved meaning/);
  await click("#cancelPracticeModeSwitchButton");
  await click("#practiceTabButton");
  await visible("#saveSessionRecordingButton:enabled");
  await cancelReload();
  await click("#playSessionRecordingButton:enabled");
  await page.waitForFunction(() => playSessionRecordingButton.textContent.startsWith("Playing"));
  await click("#setupTabButton");
  await click("#loadSavedButton:enabled");
  await click("#confirmPracticeModeSwitchButton");
  await visible("#playPauseButton:enabled");
  assert.ok(await page.evaluate(() => window.dispatchEvent(new Event("beforeunload", { cancelable: true }))));
  await page.keyboard.press("Space");
  await page.waitForFunction(() => playPauseButton.title.includes("Pause"));
  await page.keyboard.press("Space");
  await page.waitForFunction(() => !playPauseButton.title.includes("Pause"));
  await click("#openNotesButton");
  await page.type("#notesTextarea", "Mein Entwurf");
  await click("#backToControlsButton");
  await click("#recordingToggleButton");
  await click("#playPauseButton");
  await visible("#recordingIndicator.active");
  await delay(700);
  await click("#endSessionButton");
  await click("#discardSessionRecordingButton:enabled");
  await click("#openNotesButton");
  assert.equal(await page.$eval("#notesTextarea", el => el.value), "Mein Entwurf");

  await click("#setupTabButton");
  await click('[data-saved-slug="fuenf-fakten-ueber-hamburg"]');
  await click("#openSavedSpeechButton:enabled");
  await visible("#practiceModeSwitchDialog[open]");
  assert.match(await page.$eval("#practiceModeSwitchDialogText", el => el.textContent), /unsaved notes/);
  await click("#confirmPracticeModeSwitchButton");
  console.log("Local video playback and keyboard controls");
  await visible("#youtubeVideoToggleButton");
  if (await page.$eval("#youtubeVideoPanel", el => el.hidden)) await click("#youtubeVideoToggleButton");
  await click("#speechPlayPauseButton:enabled");
  await page.waitForFunction(() => {
    const video = document.querySelector("#youtubeVideoHost video");
    return video?.muted && !video.paused && video.currentTime > 1;
  });
  await page.keyboard.press("Space");
  await page.waitForFunction(() => document.querySelector("#youtubeVideoHost video").paused);

  console.log("Meaning drafts across transcript corrections");
  const secondWord = '.sentence-word[data-token-index="1"]';
  const meaning = "textarea.speech-meaning-input";
  const correct = '[data-action="correct-transcript-word"]';
  const correction = ".speech-transcript-correction-input";
  await click(secondWord);
  await visible(meaning);
  await page.type(meaning, "Later draft");
  await page.keyboard.press("Escape");
  await click(word);
  await visible(meaning);
  await page.type(meaning, "First draft");
  await click(correct);
  await page.locator(correction).fill("Grüße");
  await click(correct);
  await page.waitForFunction(selector => document.querySelector(selector).textContent === "Grüße", {}, word);
  assert.equal(await page.$eval(meaning, el => el.value), "First draft");
  await click(correct);
  await page.$eval(correction, el => el.select());
  await page.keyboard.press("Backspace");
  await click(correct);
  await visible("#practiceModeSwitchDialog[open]");
  await page.keyboard.press("Escape");
  assert.equal(await page.$eval(meaning, el => el.value), "First draft");
  await click(correct);
  // Keep the correction pending while the learner starts editing the next word.
  await page.setRequestInterception(true);
  const isCorrection = request => request.url().endsWith("/api/library/transcript-word");
  const passThrough = request => { if (!isCorrection(request)) void request.continue(); };
  page.on("request", passThrough);
  const pendingCorrection = page.waitForRequest(isCorrection);
  await click("#confirmPracticeModeSwitchButton");
  const request = await pendingCorrection;
  await click(secondWord);
  await click("#notesEditModeButton");
  await page.type(meaning, " before");
  await request.continue();
  await page.setRequestInterception(false);
  page.off("request", passThrough);
  await page.waitForFunction(selector => document.querySelector(selector).textContent === "ich", {}, word);
  await visible(word + ".selected");
  await page.keyboard.type(" after");
  await page.keyboard.press("Escape");
  await click(word);
  await click("#notesEditModeButton");
  assert.equal(await page.$eval(meaning, el => el.value), "Later draft before after");
  await click('[data-action="save-speech-meaning"]:enabled');
  await visible(".speech-meaning-preview");
  await page.keyboard.press("Escape");
  assert.ok(await page.evaluate(() => window.dispatchEvent(new Event("beforeunload", { cancelable: true }))));

  console.log("Concurrent reviews and undo");
  await click("#vocabTabButton");
  await click("#vocabEmptyAddButton");
  await page.type("#addVocabWordInput", "Haus");
  await page.locator("#addVocabMeaningInput").fill(
    "house\nHier ist ein hohes Gebäude. Dort steht *z. B.* ein **hohes Gebäude**. Es ist neu.\n\n- das hohe Gebäude\n- nicht nur, sondern auch\n- (sich) freuen",
  );
  await click("#confirmAddVocabButton:enabled");
  await visible(".vocab-card-item");
  await click('[data-vocab-bucket="learning"]');
  await page.type("#vocabSearchInput", "xyz");
  await page.waitForFunction(() => vocabEmptyText.textContent.includes("xyz"));
  await click("#vocabClearFiltersButton");
  await visible(".vocab-card-item");
  assert.ok(await page.evaluate(() => document.activeElement === vocabSearchInput && !vocabSearchInput.value
    && Boolean(document.querySelector('[data-vocab-bucket="all"].active'))));
  await click("#vocabStartReviewButton:enabled");
  await click("#vocabRevealButton:enabled");
  const phrase = "#vocabReviewCardContent .vocab-review-markdown strong";
  const hint = "#vocabReviewBasketHint";
  const hintGone = () => page.waitForSelector(hint, { hidden: true });
  async function shiftB() {
    await page.keyboard.down("Shift");
    await page.keyboard.press("B");
    await page.keyboard.up("Shift");
  }
  await hintGone();
  await page.$eval(phrase, el => window.getSelection().selectAllChildren(el));
  await visible(hint);
  await page.$eval("#vocabReviewHeading", el => window.getSelection().selectAllChildren(el));
  await hintGone();
  await page.keyboard.press("b");
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent.startsWith("Select"));
  const listItem = "#vocabReviewCardContent .vocab-review-markdown li";
  await page.$eval(listItem, el => window.getSelection().selectAllChildren(el.nextElementSibling));
  await page.keyboard.press("b");
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent.includes("comma"));
  await page.$eval(phrase, el => window.getSelection().selectAllChildren(el));
  await page.keyboard.press("b");
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent.includes("Saved"));
  await visible("#vocabReviewBasketStatus");
  await hintGone();
  async function basketEntries() {
    const response = await fetch(new URL("/api/vocab/basket", url));
    return (await response.json()).items.map(item => [item.word, item.sentence]);
  }
  assert.deepEqual(await basketEntries(), [["hohes Gebäude", ""]]);
  await shiftB();
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent.startsWith("Saved with sentence"));
  const withSentence = [["hohes Gebäude", "Dort steht z. B. ein hohes Gebäude."]];
  assert.deepEqual(await basketEntries(), withSentence);
  await page.keyboard.press("b");
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent.startsWith("Already"));
  assert.deepEqual(await basketEntries(), withSentence);
  // Chrome's triple-click can include the line break before the next item.
  await page.$eval(listItem, el => window.getSelection().setBaseAndExtent(el.firstChild, 0, el.nextElementSibling.firstChild, 0));
  await shiftB();
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent.includes("das hohe Gebäude"));
  assert.deepEqual(await basketEntries(), [["das hohe Gebäude", "das hohe Gebäude"], ...withSentence]);
  // A real triple-click on the last item ends outside the explanation.
  await page.click(`${listItem}:last-child`, { count: 3 });
  await visible(hint);
  await page.keyboard.press("b");
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent === "Saved to basket · (sich) freuen");
  assert.deepEqual((await basketEntries())[0], ["(sich) freuen", ""]);
  await page.$eval("#vocabReviewCardContent .vocab-review-markdown em", el => window.getSelection().selectAllChildren(el));
  await shiftB();
  await page.waitForFunction(() => vocabReviewBasketStatus.textContent.startsWith("Saved with sentence"));
  assert.deepEqual((await basketEntries())[0], ["z. B.", "Dort steht z. B. ein hohes Gebäude."]);
  assert.equal(await page.$eval(phrase, el => el.textContent), "hohes Gebäude");
  await visible("#vocabRatingButtons");
  assert.equal(await page.$eval("#vocabBasketCount", el => el.textContent), "4");
  assert.equal(await page.$$eval("#vocabBasketList li", rows => rows.length), 0);

  // Exit before a failed save returns. Its error must be visible outside review.
  await page.setRequestInterception(true);
  const isSave = request => request.url().endsWith("/api/vocab/basket/add");
  const holdSave = request => { if (!isSave(request)) return request.continue(); };
  page.on("request", holdSave);
  const [save] = await Promise.all([page.waitForRequest(isSave), page.keyboard.press("b")]);
  await page.keyboard.press("x");
  await visible("#vocabStartReviewButton:enabled");
  await save.respond({ status: 503, contentType: "application/json", body: JSON.stringify({ error: "Disk full" }) });
  await page.waitForFunction(() => vocabDeckStatus.checkVisibility() && vocabDeckStatus.textContent.includes("Disk full"));
  await page.setRequestInterception(false);
  page.off("request", holdSave);
  await click("#vocabBasketButton");
  await visible("#vocabBasketList li");
  assert.equal(await page.$$eval("#vocabBasketList li", rows => rows.length), 4);
  await page.keyboard.press("Escape");
  await page.keyboard.press("r");
  await click("#vocabRevealButton:enabled");
  assert.equal(await page.$eval("#vocabReviewBasketStatus", el => el.textContent), "");
  const second = await context.newPage();
  second.setDefaultTimeout(8000);
  second.on("pageerror", error => errors.push(error.message));
  await second.goto(url.href);
  await second.locator("#vocabTabButton").click();
  await second.waitForSelector("#vocabStartReviewButton:enabled", { visible: true });
  await second.keyboard.press("r");
  await second.locator("#vocabRevealButton:enabled").click();
  const rate = '[data-vocab-rating="good"]:enabled';
  await second.$eval(phrase, el => window.getSelection().selectAllChildren(el));
  await second.waitForSelector(hint, { visible: true });
  await second.locator(rate).click();
  await second.waitForSelector(".is-review-complete");
  await second.waitForSelector(hint, { hidden: true });
  await page.bringToFront();
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith("/api/vocab/review")), click(rate),
  ]);
  assert.equal(response.status(), 409);
  await visible("#vocabDeckStatus");
  const deck = await (await fetch(new URL("/api/vocab/deck", url))).json();
  assert.equal(deck.cards[0].srs.review_count, 1);
  await second.bringToFront();
  await second.keyboard.press("z");
  await second.waitForSelector(rate, { visible: true });
  await second.keyboard.press("z");
  await second.waitForSelector("#vocabRevealButton:enabled", { visible: true });
  await second.close();
  await page.bringToFront();
  console.log("Stats and writing across a server restart");
  await click("#statsTabButton");
  await visible("#statsTabPanel");
  await click("#tagebuchTabButton");
  await click("#writingSuggestions .writing-topic");
  await click("#startTopicPreviewButton");
  await visible("#tagebuchEntryInput");
  await stop();
  await page.type("#tagebuchEntryInput", "Ich lerne");
  await visible("#serverOfflineIndicator");
  await start(url.port);
  await page.waitForSelector("#serverOfflineIndicator", { hidden: true });
  assert.equal(await page.$eval("#tagebuchEntryInput", el => el.value), "Ich lerne");
  await page.type("#tagebuchEntryInput", " Deutsch.");
  await page.waitForFunction(() => tagebuchSaveState.textContent === "Saved");

  await click("#appBrandButton");
  console.log("Backup, restore and reload");
  await click('[data-settings-tab="general"]');
  await click("[data-backup-download]");
  let archive;
  for (let i = 0; i < 150 && !archive; i++) {
    await delay(100);
    archive = (await readdir(data)).find(name => name.endsWith(".zip"));
  }
  assert.ok(archive, await page.$eval("[data-backup-status]", el => el.textContent));
  await click("#appInfoDialogCloseButton");
  const [saved] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith("/api/tagebuch/save")),
    page.type("#tagebuchEntryInput", " Noch ein Satz."),
  ]);
  assert.ok(saved.ok());
  await page.waitForFunction(() => tagebuchSaveState.textContent === "Saved");
  await click("#appBrandButton");
  const input = await page.$("[data-backup-file]");
  await input.uploadFile(join(data, archive));
  await click("[data-restore-confirm]");
  await visible("[data-restore-confirm]:enabled:not(.danger)");
  await Promise.all([page.waitForNavigation(), click("[data-restore-confirm]")]);
  await click("#tagebuchTabButton");
  await visible(".tagebuch-entry-button");
  await click('[data-writing-feedback="yes"]');
  await page.select("#writingTag", ",audio");
  await page.type("#tagebuchSearchInput", "xyz");
  await click("#writingClearFilters");
  await visible(".tagebuch-entry-button");
  assert.ok(await page.evaluate(() => document.activeElement === tagebuchSearchInput && !tagebuchSearchInput.value
    && writingTag.nextElementSibling.textContent === "All tags" && Boolean(document.querySelector('[data-writing-feedback=""].active'))));
  await click("#tagebuchNewEntryButton");
  await page.select("#topicLevel", "B1");
  await page.type("#topicSearch", "xyz");
  await click("#topicClearFilters");
  await visible("#topicList .writing-topic");
  assert.ok(await page.evaluate(() => document.activeElement === topicSearch && !topicSearch.value
    && topicLevel.nextElementSibling.textContent === "All levels"));
  await click("#writingCancel");
  await click(".tagebuch-entry-button");
  await visible("#tagebuchEntryInput");
  assert.equal(await page.$eval("#tagebuchEntryInput", el => el.value), "Ich lerne Deutsch.");

  console.log("Exercises on a phone");
  await click("#appBrandButton");
  await click('[data-settings-tab="general"]');
  await click("#phoneAccessToggle");
  await visible("#phoneAccessDetails");
  const [address, code] = await page.$$eval("#phoneAccessAddress, #phoneAccessCode", parts => parts.map(el => el.textContent));
  const phone = await (await browser.createBrowserContext()).newPage();
  phone.setDefaultTimeout(12000);
  phone.on("pageerror", error => errors.push(error.message));
  phone.on("response", response => { if (response.status() > 399) errors.push(`${response.status()} ${response.url()}`); });
  // The app made the certificate itself.
  await (await phone.createCDPSession()).send("Security.setIgnoreCertificateErrors", { ignore: true });
  await phone.setViewport({ width: 360, height: 640, isMobile: true, hasTouch: true });
  const tap = selector => phone.locator(selector).click();
  // Nothing sticks out sideways, and each button is on the screen and large enough for a finger.
  async function fits(...selectors) {
    for (const selector of selectors) {
      const box = await (await phone.waitForSelector(selector, { visible: true })).boundingBox();
      assert.ok(box.height >= 44 && box.x >= 0 && box.x + box.width <= 360 && box.y + box.height <= 640, `${selector} ${JSON.stringify(box)}`);
    }
    assert.ok(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth), selectors[0]);
  }
  await phone.goto(`${address}/login#code=${code.replace(" ", "")}`);
  await phone.waitForSelector('[data-saved-slug="im-cafe"]', { visible: true });
  await fits("#setupTabButton", "#practiceTabButton", "#speakingTabButton", "#vocabTabButton");
  assert.ok(await phone.evaluate(() => appBrandButton.inert
    && [statsTabButton, tagebuchTabButton, document.querySelector(".saved-library-toolbar-action")].every(el => !el.checkVisibility())));
  // The preview at the bottom covers the end of the list until it is scrolled.
  await phone.$eval('[data-saved-slug="im-cafe"]', el => el.scrollIntoView({ block: "center" }));
  await tap('[data-saved-slug="im-cafe"]');
  await fits("#loadSavedButton:enabled", "#openSavedSpeechButton");
  await tap("#loadSavedButton");
  await tap("#recordingToggleButton");
  await tap("#playPauseButton");
  await phone.waitForSelector("#recordingIndicator.active", { visible: true });
  await fits("#playPauseButton", "#endSessionButton");
  await tap("#endSessionButton");
  await tap("#speakingTabButton");
  await fits('[data-speaking-new="talk"]');
  await tap("#vocabTabButton");
  await tap("#vocabStartReviewButton:enabled");
  await tap("#vocabRevealButton:enabled");
  await fits(rate);
  await page.bringToFront();
  await click("#phoneAccessToggle");
  await page.waitForSelector("#phoneAccessDetails", { hidden: true });
  assert.ok(await phone.evaluate(() => fetch("/api/status").then(() => false, () => true)));
  assert.deepEqual(errors, []);
} catch (error) {
  console.error(errors);
  throw error;
} finally {
  await browser?.close();
  await stop();
  await rm(data, { recursive: true, force: true });
}
