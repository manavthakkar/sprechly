// Checks the note that turns into a player. Usage: node check-note.mjs <folder> <width> <height>
import { createRequire } from "module"; import assert from "assert";
const puppeteer = createRequire(process.env.HOME + "/.local/share/hyperframes-node/lib/node_modules/hyperframes/package.json")("puppeteer-core");
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: true, args: ["--mute-audio"] }), p = await b.newPage(), errors = [], [dir, w, h] = process.argv.slice(2);
p.on("pageerror", e => errors.push(e.message));
const wait = ms => new Promise(r => setTimeout(r, ms)), shot = n => p.screenshot({ path: `${dir}/${w}-note-${n}.png` });
await p.setViewport({ width: +w, height: +h }); await p.goto(new URL("../../website/index.html", import.meta.url).href); await wait(1000);
const size = () => p.$eval("#own", e => [e.offsetTop, e.offsetHeight, document.documentElement.scrollWidth <= innerWidth]), seen = s => p.$eval(s, e => getComputedStyle(e).visibility === "visible"), paused = () => p.$eval("#note audio", a => a.paused);
await p.evaluate(() => document.querySelector("#own").scrollIntoView({ block: "center", behavior: "instant" })); await wait(300);
const first = await size(); assert(first[2]); assert(await seen(".paper") && !await seen("#note")); assert.match(await p.$eval(".paper", e => e.innerText), /Liebe Nachbarn,\s+heute kam ein Paket.*nicht zu Hause\. Der Bote[^]*Vielen Dank!\s+Jana/); await shot("paper");
await p.click("#own .before .btn"); await wait(500); assert(await paused() && await p.$eval("#note audio", a => a.currentTime === 0), "silent until Play"); for (const c of [".play", ".en", ".gender"]) await p.click(`#note ${c}`); await wait(3200);
assert(!await seen(".paper") && await seen("#note") && !await paused()); assert.deepEqual(await size(), first, "nothing moves"); assert(await p.$("#note .now")); assert.match(await p.$eval("#note .english", e => e.textContent), /parcel/); assert.deepEqual(await p.evaluate(() => [document.querySelector("#note audio").playbackRate, document.querySelector("#note .slow").getAttribute("aria-pressed"), document.querySelector("#cafe audio").playbackRate]), [.8, "true", 1]); await shot("player");
assert(await p.$eval("#note audio", a => Math.abs(a.duration - NOTE.words.at(-1)[3]) < 2)); assert.equal((await p.$$("#note .words .para")).length, 4);
// "Bote" pauses and shows its meaning; closing plays on
assert.deepEqual(await p.$$eval("#note .words button", l => l.map(e => e.textContent)), ["Bote"]); assert(!await paused());
await p.click("#note .words button"); await wait(300); assert(await paused()); assert.match(await p.$eval("#note .meaning", e => e.innerText), /der Bote[^]*courier/i); assert.deepEqual(await size(), first); await shot("meaning");
await p.click("#note .close"); await wait(300); assert(await p.$eval("#note .meaning", e => e.hidden) && !await paused(), "plays on");
await p.click("#note .words button"); await p.click("#own .after > .btn"); await wait(300); assert(await p.$eval("#note .meaning", e => e.hidden), "going back closes it"); assert(await paused() && await seen(".paper") && !await seen("#note")); assert.deepEqual(await size(), first);
await p.click("#own .before .btn"); await wait(400); assert(await p.$eval("#note audio", a => a.paused && a.currentTime === 0), "back at the top, silent"); await p.click("#note .play"); await wait(300); assert(!await paused());
await p.click("#cafe .play"); await wait(300); assert(await paused(), "one sound at a time");
assert.deepEqual(errors, []); await b.close(); console.log("ok");
