// Checks the words that turn into cards. Usage: node check-make.mjs <folder> <width> <height>
import { createRequire } from "module"; import assert from "assert";
const puppeteer = createRequire(process.env.HOME + "/.local/share/hyperframes-node/lib/node_modules/hyperframes/package.json")("puppeteer-core"), [dir, w, h] = process.argv.slice(2);
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: true }), p = await b.newPage(), errors = []; p.on("pageerror", e => errors.push(e.message));
const wait = ms => new Promise(r => setTimeout(r, ms)), shot = n => p.screenshot({ path: `${dir}/${w}-make-${n}.png` });
await p.setViewport({ width: +w, height: +h }); await p.goto(new URL("../../website/index.html", import.meta.url).href); await wait(700);
await p.evaluate(() => document.querySelector("#make-de").scrollIntoView({ block: "center", behavior: "instant" })); await wait(300);
const size = () => p.$$eval(".make", l => [...l.map(e => [e.offsetTop, e.offsetHeight]), document.documentElement.scrollWidth <= innerWidth]), seen = id => p.$$eval(`#${id}>*`, l => l.filter(e => getComputedStyle(e).visibility === "visible" && e.tagName !== "TEMPLATE").map(e => e.classList[0] === "btn" ? "undo" : e.classList[0]));
const first = await size(); assert(first[2]); assert.equal(first[0][0], first[1][0], "side by side at the same height"); await shot("word");
assert.deepEqual(await p.$$eval(".make>.ask-card, .make .front>div", l => l.filter(e => e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1).length), 0, "everything fits");
for (const [id, word, says] of [["make-de", "die Besonnenheit", /level-headedness[^]*Mit Besonnenheit lassen/], ["make-en", "verschlafen", /I overslept again[^]*am Sonntag/]]) {
  const click = s => p.click(`#${id} ${s}`);
  assert.deepEqual(await seen(id), ["ask-card"]); await click(".go"); await click(".go"); assert.match(await p.$eval(`#${id} .go`, e => e.textContent), /Making/); await wait(1300);
  assert.deepEqual(await seen(id), ["front", "undo"]); assert.equal(await p.$eval(`#${id} .front b`, e => e.textContent), word); if (id === "make-en") await shot("front");
  await click(".show"); await wait(500); assert.deepEqual(await seen(id), ["behind", "undo"]); const text = await p.$eval(`#${id} .answer`, e => e.innerText); assert.match(text, says); assert(!/[*#]{2}/.test(text), "no Markdown left");
  assert.equal(await p.$$eval(`#${id} .answer ol li`, l => l.length), 5); await p.$eval(`#${id} .answer`, e => { e.scrollTop = 1e6; }); assert(await p.$eval(`#${id} .answer`, e => e.lastElementChild.getBoundingClientRect().bottom <= e.getBoundingClientRect().bottom + 1), "the last example can be reached"); await p.$eval(`#${id} .answer`, e => { e.scrollTop = 0; });
}
await shot("back"); assert.deepEqual(await size(), first, "nothing moves");
await p.click("#make-de .hide"); assert.deepEqual(await seen("make-de"), ["front", "undo"]); await p.click("#make-de .undo"); assert.deepEqual(await seen("make-de"), ["ask-card"]); assert.equal(await p.$eval("#make-de .go", e => e.textContent), "Make the card"); await p.click("#make-de .go"); await wait(1300); assert.deepEqual(await seen("make-de"), ["front", "undo"]);
assert.deepEqual(errors, []); await b.close(); console.log("ok");
