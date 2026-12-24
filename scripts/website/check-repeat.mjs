// Checks the Repeat player with Chrome's simulated microphone. Usage: node check-repeat.mjs <folder> <width> <height>
import { createRequire } from "module"; import assert from "assert";
const puppeteer = createRequire(process.env.HOME + "/.local/share/hyperframes-node/lib/node_modules/hyperframes/package.json")("puppeteer-core"), [dir, w, h] = process.argv.slice(2);
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: true, args: ["--mute-audio", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] }), p = await b.newPage(), errors = [];
p.on("pageerror", e => errors.push(e.message));
const wait = ms => new Promise(r => setTimeout(r, ms)), shot = n => p.screenshot({ path: `${dir}/${w}-repeat-${n}.png` }), status = () => p.$eval("#repeat .line small", e => e.textContent), line = () => p.$eval("#repeat [aria-current=true] b", e => +e.textContent);
const says = (text, ms = 9000) => p.waitForFunction(t => document.querySelector("#repeat .line small").textContent === t, { timeout: ms }, text), click = s => p.click(`#repeat ${s}`), quiet = () => p.$eval("#repeat audio", a => a.paused);
await p.setViewport({ width: +w, height: +h }); await p.goto(new URL("../../website/index.html", import.meta.url).href); await wait(800);
const size = () => p.$eval("#repeat", e => [e.offsetTop, e.offsetHeight, document.documentElement.scrollWidth <= innerWidth]), row = n => p.click(`#repeat .lines li:nth-child(${n}) button:not(.speaker)`);
await p.evaluate(() => { window.asked = 0; const m = navigator.mediaDevices, real = m.getUserMedia.bind(m); m.getUserMedia = c => { asked++; return window.refuse ? Promise.reject(new DOMException("", "NotAllowedError")) : real(c).then(s => window.stream = s); }; document.querySelector("#repeat").scrollIntoView({ block: "center", behavior: "instant" }); }); await wait(300);
const first = await size(); assert(first[2]); assert(await quiet()); await shot("start"); await click(".en");
assert.deepEqual(await p.$$eval("#repeat .lines button:not(.speaker), #repeat .line", l => l.filter(e => e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)), [], "every sentence fits"); assert.deepEqual(await size(), first);
// "verbracht" stops the exercise and shows its meaning; closing starts the line again, and another line closes it
const word = "#repeat .line button", panel = () => p.$eval("#repeat .meaning", e => !e.hidden), running = () => p.$eval("#repeat", e => e.classList.contains("playing"));
assert.equal(await p.$eval(word, e => e.textContent), "verbracht"); await p.click(word); assert(await panel()); assert.match(await p.$eval("#repeat .meaning", e => e.innerText), /verbringen[^]*spent/); assert.deepEqual(await size(), first); await shot("meaning");
await click(".close"); assert(!await panel() && !await running(), "stays quiet");
await click(".play"); await wait(700); await p.click(word); await wait(200); assert(await panel() && await quiet() && !await running());
await click(".close"); await wait(600); assert(!await panel() && await running() && await line() === 1 && await status() === "Listen");
await p.click(word); await row(2); await wait(300); assert(!await panel() && await line() === 2); await click(".play"); assert(!await running());
// hear line 4, then it is your turn, without any microphone
await row(4); await wait(900); assert.equal(await status(), "Listen"); assert(await p.$("#repeat .now")); assert.equal(await line(), 4); await says("Your turn"); assert(await quiet()); await wait(900); assert(await p.$eval("#repeat .turnbar i", e => parseFloat(e.style.width) > 10)); await shot("turn");
assert.equal(await p.evaluate(() => asked), 0, "no question about the microphone before the button"); await click(".play"); await wait(3500); assert(await quiet() && await status() === "" && await line() === 4, "Pause stops the turn");
// refused, then allowed
await p.evaluate(() => { window.refuse = true; }); await click(".rec"); await wait(200); assert.match(await p.$eval("#repeat .hint", e => e.textContent), /No microphone/); assert.equal(await p.$eval("#repeat .rec", e => e.getAttribute("aria-pressed")), "false");
await p.evaluate(() => { window.refuse = false; }); await click(".rec"); await wait(500); assert.equal(await p.$eval("#repeat .rec", e => e.getAttribute("aria-pressed")), "true");
// a take cut off by Pause is not kept; two whole ones are, and the microphone goes off at the end
await row(4); await says("Your turn"); await wait(500); await click(".play"); await wait(300); assert.equal((await p.$$("#repeat .taken")).length, 0);
await row(4); await says("Your turn"); assert(await p.$("#repeat.recording")); await wait(600); await shot("recording"); await p.waitForFunction(() => /^Done/.test(document.querySelector("#repeat .line small").textContent), { timeout: 20000 });
assert.equal((await p.$$("#repeat .taken")).length, 2); assert(await p.evaluate(() => stream.getTracks().every(t => t.readyState === "ended")), "microphone released"); assert.deepEqual(await size(), first); await shot("done");
const speaker = n => p.click(`#repeat .lines li:nth-child(${n}) .speaker`); await speaker(5); await says("You"); assert.equal(await line(), 5); assert(await quiet()); await wait(400); await shot("replay"); await speaker(5); await wait(200); assert.equal(await status(), "", "a second click stops it"); await speaker(4); await says("You"); await says("", 6000);
// another player stops this one and turns the microphone off, also during your turn
await click(".rec"); await wait(500); assert(await p.evaluate(() => stream.getTracks().every(t => t.readyState === "live")));
await row(4); await says("Your turn"); await p.click("#cafe .play"); await wait(4000); assert(await p.evaluate(() => stream.getTracks().every(t => t.readyState === "ended")), "microphone off");
// closing a meaning does not play over another player
await row(1); await wait(400); await p.click(word); assert(await panel()); await p.click("#cafe .play"); await wait(400); await click(".close"); await wait(400); assert(!await running() && !await p.$eval("#cafe audio", a => a.paused), "the café plays on");
assert(await quiet() && await status() === ""); assert(!await p.$eval("#cafe audio", a => a.paused)); await row(4); await wait(300); assert(await p.$eval("#cafe audio", a => a.paused));
assert.deepEqual(errors, []); await b.close(); console.log("ok");
