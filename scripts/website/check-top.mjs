// Checks the top bar: every tab leads to its part of the page, and the bar scrolls away. Usage: node check-top.mjs <folder> <width> <height>
import { createRequire } from "module"; import assert from "assert";
const puppeteer = createRequire(process.env.HOME + "/.local/share/hyperframes-node/lib/node_modules/hyperframes/package.json")("puppeteer-core");
const [dir, w, h] = process.argv.slice(2), wait = ms => new Promise(r => setTimeout(r, ms));
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: true, args: ["--mute-audio"] }), p = await b.newPage(), errors = [];
p.on("pageerror", e => errors.push(e.message));
await p.setViewport({ width: +w, height: +h }); await p.goto(new URL("../../website/index.html", import.meta.url).href); await wait(1500);
await p.screenshot({ path: `${dir}/${w}-top.png` });

const parts = [["Practice", "Don't just watch."], ["Library", "One text today."], ["Vocab", "Stuck on a word?"], ["Writing", "Put your new words to work."], ["Stats", "Watch your speaking time"]];
assert.deepEqual(await p.$$eval(".top nav a", l => l.map(a => a.textContent)), parts.map(([tab]) => tab));
assert(await p.$eval(".top", e => e.scrollWidth <= e.clientWidth && [...e.querySelectorAll("nav a")].every(a => a.scrollWidth <= a.clientWidth + 1)), "every tab fits");
assert.equal(await p.$eval(".top .git", a => a.href), "https://github.com/manavthakkar/sprechly");

// the button beside GitHub turns full screen on and off, and says which
for (const [on, label] of [[true, "Leave full screen"], [false, "Enter full screen"]]) {
  await p.click(".top .full"); await wait(500);
  assert.deepEqual(await p.evaluate(() => [!!document.fullscreenElement, document.querySelector(".full").ariaLabel, !!document.querySelector(".full .exit").getClientRects().length]), [on, label, on]);
}

for (const [n, [tab, title]] of parts.entries()) {
  await p.evaluate(() => scrollTo({ top: 0, behavior: "instant" })); await wait(150);
  await (await p.$$(".top nav a"))[n].click(); await wait(2000); // the page glides there
  const [top, heading, gone] = await p.evaluate(() => {
    const part = document.querySelector(location.hash);
    return [Math.round(part.getBoundingClientRect().top), part.querySelector("h2").textContent, document.querySelector(".top").getBoundingClientRect().bottom < 0];
  });
  assert(heading.startsWith(title), `${tab} leads to ${heading}`);
  assert.equal(Math.abs(top), n ? 0 : 40, tab); // Practice has no space of its own above its title
  assert(gone, "the bar scrolls away");
}
// every player says its mode in a pill on its top edge, as in the app
assert.deepEqual(await p.$$eval(".player:not(.idea)", l => l.map(e => [e.id, getComputedStyle(e, "::before").content.replaceAll('"', "")])), [["lari", "Speech mode"], ["cafe", "Speech mode"], ["hamburg", "Speech mode"], ["doctor", "Speech mode"], ["note", "Speech mode"], ["repeat", "Repeat mode"], ["better", "Speech mode"], ["better-repeat", "Repeat mode"]]);
// phones, upright or sideways, get a note first, and its button opens the PC layout, also after a reload; tablets get the PC layout at once, and a narrow window on a computer keeps its own width
const page = p.url(), layout = () => p.evaluate(() => [innerWidth, ...[".phone", "main", ".top nav"].map(s => !!document.querySelector(s).offsetHeight), document.documentElement.scrollWidth <= innerWidth]);
for (const [width, height, touch, note] of [[390, 844, true, true], [844, 390, true, true], [820, 1180, true, false], [500, 800, false, false]]) {
  await p.setViewport({ width, height, isMobile: touch, hasTouch: touch }); await p.goto(page.split("#")[0]); await wait(300);
  if (note) {
    assert.deepEqual((await layout()).slice(0, 3), [width, true, false], `note at ${width} x ${height}`); await p.screenshot({ path: `${dir}/note-${width}.png` });
    await Promise.all([p.waitForNavigation(), p.tap(".phone .btn")]); await wait(300);
    assert.deepEqual(await layout(), [1280, false, true, true, true], `continued at ${width} x ${height}`); await p.reload(); await wait(300);
  }
  assert.equal(await p.$eval(".full", e => e.hidden), note, "phones have no full screen button");
  assert.deepEqual(await layout(), [touch ? 1280 : width, false, true, touch, true], `${width} x ${height}`);
}
assert.deepEqual(errors, []); await b.close(); console.log("ok");
