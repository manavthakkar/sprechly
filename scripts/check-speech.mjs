// Speaks into Repeat mode with an artificial microphone: a sentence as it is written, then the same
// sentence with another word. The word check has to tell them apart.
// Run like scripts/check-app.mjs. It needs speech recognition and a German voice, so it borrows the
// downloads of the installed app, or of the local-providers folder given as argument.
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, rm, symlink, unlink } from "node:fs/promises";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { createInterface } from "node:readline";

const puppeteer = createRequire(import.meta.url)("puppeteer-core");
const SPOKEN = { right: "Guten Tag! Was möchten Sie trinken?", different: "Guten Tag! Was möchten Sie kaufen?" };
const providers = resolve(process.argv[2] || execFileSync("python", [
  "-c", "from sprechly.config import LOCAL_PROVIDERS_DIR; print(LOCAL_PROVIDERS_DIR)",
], { encoding: "utf8" }).trim());
const data = await mkdtemp(join(tmpdir(), "sprechly-speech-"));
const borrowed = join(data, "local-providers");
const errors = [];
let server, browser;

async function start() {
  server = spawn("python", ["-u", "server.py", "--no-browser", "--host", "127.0.0.1", "--port", "0"], {
    env: { ...process.env, SPRECHLY_DATA_DIR: data, OPENAI_API_KEY: "", ANTHROPIC_API_KEY: "" },
    stdio: ["ignore", "pipe", "pipe"],
  });
  server.stderr.on("data", bytes => { if (!bytes.toString().startsWith("127.0.0.1 ")) process.stderr.write(bytes); });
  for await (const line of createInterface({ input: server.stdout })) {
    if (line.startsWith("Serving Sprechly on ")) return line.split(" ").at(-1);
  }
  throw Error("Server failed to start");
}

// Says window.nextClip as soon as the app records. The room is never fully silent.
function installMicrophone(clips) {
  const context = new AudioContext();
  const microphone = context.createMediaStreamDestination();
  const noise = context.createBuffer(1, context.sampleRate, context.sampleRate);
  noise.getChannelData(0).forEach((_, index, samples) => { samples[index] = (Math.random() - 0.5) * 0.002; });
  const play = (buffer, loop = false) => {
    const source = context.createBufferSource();
    Object.assign(source, { buffer, loop });
    source.connect(microphone);
    source.start();
  };
  play(noise, true);
  navigator.mediaDevices.getUserMedia = async () => {
    await context.resume();
    return microphone.stream.clone();
  };
  const record = MediaRecorder.prototype.start;
  MediaRecorder.prototype.start = function (...options) {
    const bytes = Uint8Array.from(atob(clips[window.nextClip]), character => character.charCodeAt(0));
    void context.decodeAudioData(bytes.buffer).then(buffer => play(buffer));
    return record.apply(this, options);
  };
}

try {
  await symlink(providers, borrowed, "junction");
  const url = await start();
  browser = await puppeteer.launch({
    executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
    args: ["--mute-audio", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
    defaultViewport: { width: 1440, height: 900 },
  });
  const page = await browser.newPage();
  page.setDefaultTimeout(30000);
  page.on("pageerror", error => errors.push(error.message));
  await page.evaluateOnNewDocument(() => localStorage.setItem("sprechly-ui-language", "en"));
  await page.goto(url);
  const post = (path, body) => page.evaluate(async (path, body) => {
    const response = await fetch(path, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (!response.ok) throw Error(`${path}: ${await response.text()}`);
    const bytes = new Uint8Array(await response.arrayBuffer());
    return btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(""));
  }, path, body);

  const status = await page.evaluate(async () => (await fetch("/api/local-provider/status")).json());
  assert.ok(status.recognition?.model, `No speech recognition in ${providers}`);
  assert.ok(status.voices.some(voice => voice.ready), `No German voice in ${providers}`);
  await post("/api/library/add-samples", {});
  const clips = {};
  for (const [name, text] of Object.entries(SPOKEN)) clips[name] = await post("/api/speaking/say", { text });

  await page.reload();
  await page.evaluate(installMicrophone, clips);
  const click = selector => page.locator(selector).click();
  await click('[data-saved-slug="im-cafe"]');
  await click("#loadSavedButton:enabled");
  await page.waitForSelector("#playPauseButton:enabled", { visible: true });
  await click("#wordCheckToggleButton");
  await page.waitForFunction(() => wordCheckToggleButton.textContent === "On");
  async function say(clip, button) {
    await page.evaluate(name => { window.nextClip = name; }, clip);
    await click(button);
    await page.waitForFunction(() => !wordCheckPanel.checkVisibility());
    await page.waitForFunction(() => wordCheckPanel.checkVisibility() && !/^Checking/.test(wordCheckTitle.textContent));
    return page.evaluate(() => ({
      title: wordCheckTitle.textContent,
      missed: [...wordCheckSentence.querySelectorAll("mark")].map(mark => mark.textContent.replace(/\P{L}/gu, "")),
    }));
  }
  console.log("As written");
  assert.deepEqual(await say("right", "#playPauseButton"), { title: "The app understood every word.", missed: [] });
  console.log("With another word");
  assert.deepEqual(await say("different", "#wordCheckAgainButton"), {
    title: "The app did not understand these words:", missed: ["trinken"],
  });
  assert.deepEqual(errors, []);
} finally {
  await browser?.close();
  if (server?.kill()) await once(server, "exit");
  // Only the link goes, never the downloads behind it.
  await unlink(borrowed).catch(() => {});
  await rm(data, { recursive: true, force: true });
}
