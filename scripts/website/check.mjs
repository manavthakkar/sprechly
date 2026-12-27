// Opens the site in Chrome, tries every control, checks for errors and sideways scrolling, and takes screenshots. Usage: ~/.local/share/hyperframes-node/bin/node check.mjs <folder> <width> <height>
import { createRequire } from "module"; import assert from "assert";
const puppeteer = createRequire(process.env.HOME + "/.local/share/hyperframes-node/lib/node_modules/hyperframes/package.json")("puppeteer-core");
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: true, args: ["--mute-audio"] }), p = await b.newPage(), errors = [];
p.on("pageerror", e => errors.push(e.message)); // Chrome cancels its first request for a video or audio file and continues with byte ranges.
p.on("requestfailed", r => r.url().match(/\.mp[34]$/) && r.failure().errorText === "net::ERR_ABORTED" || errors.push(r.url() + " " + r.failure().errorText));
const wait = ms => new Promise(r => setTimeout(r, ms));
for (const [w, h] of [process.argv.slice(3).map(Number)]) {
  await p.setViewport({ width: w, height: h }); await p.goto(new URL("../../website/index.html", import.meta.url).href); await wait(2200);
  assert(await p.$$eval("h1 > span", s => s.every(e => e.offsetHeight < 1.5 * parseFloat(getComputedStyle(e).fontSize))), "each hero line stays on one line");
  await p.screenshot({ path: `${process.argv[2]}/${w}-top.png` });
  const places = () => p.evaluate(() => ["#lari", "#cafe", "#ways"].map(s => document.querySelector(s)).map(e => { const r = e.getBoundingClientRect(); return [r.top + scrollY, r.height]; })), first = await places();
  for (const [id, clip] of [["lari", "Lari"], ["cafe", "café"]]) {
    await p.evaluate(id => document.getElementById(id).scrollIntoView({ block: "center", behavior: "instant" }), id);
    for (const c of [".play", ".en", ".gender"]) await p.click(`#${id} ${c}`);
    await wait(6000); await p.screenshot({ path: `${process.argv[2]}/${w}-${id}.png` });
    const s = await p.evaluate(id => { const r = document.getElementById(id), m = r.querySelector("video, audio"), now = r.querySelector(".now"), a = now?.getBoundingClientRect(), b = r.querySelector(".words").getBoundingClientRect();
      return { now: now?.textContent, t: m.currentTime, en: r.querySelector(".english").textContent, seen: !!a && a.top >= b.top && a.bottom <= b.bottom, playing: [...document.querySelectorAll("video, audio")].filter(m => !m.paused).length, over: document.documentElement.scrollWidth - innerWidth }; }, id);
    console.log(w, clip, s); assert(s.now && s.t > 3 && s.en && s.seen && s.playing === 1 && s.over <= 0);
  }
  // without its picture, Lari's sound and text go on
  assert.deepEqual(await places(), first, "English and noun colours move nothing");
  const shown = await places(), bar = () => p.$eval("#lari .bar", e => e.getBoundingClientRect().top + scrollY), low = await bar(); await p.click("#lari .see"); assert.deepEqual(await places(), shown); assert(await bar() < low - 150); await p.click("#lari .play"); const before = await p.$eval("#lari video", v => v.currentTime); await wait(1500);
  assert(await p.$eval("#lari video", (v, t) => getComputedStyle(v).visibility === "hidden" && !v.paused && v.currentTime > t + .8, before)); assert(await p.$("#lari .now"));
  await p.evaluate(() => document.querySelector("#lari").scrollIntoView({ block: "center", behavior: "instant" })); await p.screenshot({ path: `${process.argv[2]}/${w}-hidden.png` });
  await p.click("#lari .see"); assert(await p.$eval("#lari video", v => getComputedStyle(v).visibility === "visible")); assert.deepEqual(await places(), shown); await p.click("#cafe .play"); await wait(300);
  // a clicked word pauses, shows its meaning and moves nothing; closing plays on, but only if it was playing
  const paused = () => p.$eval("#lari video", v => v.paused), closed = () => p.$eval("#lari .meaning", e => e.hidden), meaning = () => p.$eval("#lari .meaning", e => e.innerText);
  await p.evaluate(() => { document.querySelector("#lari").scrollIntoView({ block: "center", behavior: "instant" }); document.querySelector("#lari video").currentTime = 34.4; }); await p.click("#lari .play"); await wait(1200);
  const words = await p.$$("#lari .words button"); assert.deepEqual(await p.$$eval("#lari .words button", l => l.map(e => e.textContent)), ["Wäschekorb", "Kleidung", "Kleidung"]);
  const still = await places(); await words[0].click(); await wait(300); assert(await paused()); assert.deepEqual(await places(), still); assert.match(await meaning(), /der Wäschekorb[^]*The laundry basket/); await p.screenshot({ path: `${process.argv[2]}/${w}-meaning.png` });
  await p.click("#lari .save"); await wait(400); assert.match(await meaning(), /Added to your deck/); assert.deepEqual(await places(), still); await p.screenshot({ path: `${process.argv[2]}/${w}-saved.png` });
  await words[1].click(); assert.match(await meaning(), /Selected word/); await words[0].click(); assert.match(await meaning(), /Added to your deck/); await p.click("#lari .save"); assert.match(await meaning(), /Selected word/); // each word keeps its own mark
  await words[1].click(); assert.match(await meaning(), /die Kleidung/); assert.equal((await p.$$("#lari .picked")).length, 1);
  await p.click("#lari .close"); await wait(300); assert(await closed() && !await paused());
  await p.click("#lari .play"); await words[2].click(); assert(!await closed()); await p.keyboard.press("Escape"); await wait(300); assert(await closed() && await paused());
  await p.click("#cafe .play"); await wait(300);
  await p.click("#cafe .who"); assert.equal(await p.$eval("#cafe small", e => getComputedStyle(e).display), "none"); await p.click("#cafe .who");
  // the chosen speaker's lines are silent, the other's are not, and Off gives them back
  const silent = async t => { await p.evaluate(t => new Promise(r => { const a = document.querySelector("#cafe audio"); a.addEventListener("seeked", r, { once: true }); a.currentTime = t; }), t); await wait(100); return p.$eval("#cafe audio", a => a.muted); };
  assert.deepEqual(await p.$$eval("#cafe .role option", l => l.map(e => e.textContent)), ["Off", "Ben", "Lena"]); assert.equal(await silent(7), false);
  await p.select("#cafe .role", "Lena"); assert.deepEqual([await silent(1), await silent(7), await silent(12.5)], [false, true, false]); await silent(7); await p.screenshot({ path: `${process.argv[2]}/${w}-role.png` });
  await p.select("#cafe .role", "Ben"); assert.deepEqual([await silent(0), await silent(7)], [true, false]); await silent(1); await p.select("#cafe .role", ""); assert.equal(await p.$eval("#cafe audio", a => a.muted), false); assert(!await p.$("#hamburg .part"));
  await p.evaluate(() => { document.querySelector("#cafe audio").currentTime = CAFE.english.find(e => /cash/.test(e[2]))[0]; }); await wait(1200); assert.match(await p.$eval("#cafe .english", e => e.textContent), /cash/);
  // the arrows swap request and player, stop the sound and move nothing
  const spot = await places(), arrow = n => p.click(`.turner button:nth-of-type(${n})`), on = () => p.$eval(".talk.on .player", e => e.id), quiet = () => p.$$eval("audio", l => l.every(a => a.paused));
  await arrow(2); await arrow(2); assert.equal(await on(), "doctor"); for (const side of ["top", "bottom"]) assert.equal(new Set(await p.$$eval(".talk .player", (l, side) => l.map(e => Math.round(e.getBoundingClientRect()[side])), side)).size, 1); assert(await quiet()); assert.deepEqual(await places(), spot); assert.equal(await p.$eval(".turner span", e => e.textContent), "3 / 9"); assert.match(await p.$eval(".talk.on .ask", e => e.textContent), /doctor/);
  for (const c of [".play", ".en", ".gender"]) await p.click(`#doctor ${c}`);
  await wait(4500); await p.evaluate(() => document.querySelector("#talks").scrollIntoView({ block: "center", behavior: "instant" })); await p.screenshot({ path: `${process.argv[2]}/${w}-doctor.png` });
  assert(await p.$("#doctor .now") && await p.$eval("#doctor audio", a => a.currentTime > 3)); assert.deepEqual(await places(), spot); assert.match(await p.$eval("#doctor .english", e => e.textContent), /Good morning/);
  assert(await p.$eval("#doctor audio", a => Math.abs(a.duration - DOCTOR.words.at(-1)[3]) < 2)); 
  for (const [id, word, says] of [["doctor", "Erkältung", /die Erkältung[^]*bad cold/], ["cafe", "Kuchen", /der Kuchen[^]*piece of cake/]]) { // one word with a meaning in each conversation
    if (id === "cafe") { await arrow(1); await arrow(1); assert.equal(await on(), "cafe"); assert(await quiet()); }
    await p.evaluate(id => { const a = document.querySelector(`#${id} audio`); a.pause(); a.currentTime = 5; }, id); await wait(900);
    assert.deepEqual(await p.$$eval(`#${id} .words button`, l => l.map(e => e.textContent)), [word]); await p.click(`#${id} .words button`); await p.click(`#${id} .save`); await wait(400);
    assert.match(await p.$eval(`#${id} .meaning`, e => e.innerText), says); assert.match(await p.$eval(`#${id} .meaning`, e => e.innerText), /Added to your deck/); assert.deepEqual(await places(), spot);
    await p.screenshot({ path: `${process.argv[2]}/${w}-${id}-meaning.png` }); await p.click(`#${id} .close`); assert(await p.$eval(`#${id} .meaning`, e => e.hidden)); assert(await quiet());
  }
  // six more requests follow, above the logo; the arrows go round
  const asks = []; await arrow(2); assert.equal(await on(), "hamburg"); assert(await quiet()); assert.deepEqual(await places(), spot);
  for (const c of [".play", ".en", ".gender"]) await p.click(`#hamburg ${c}`);
  await wait(4500); await p.screenshot({ path: `${process.argv[2]}/${w}-hamburg.png` }); assert(await p.$("#hamburg .now")); assert.match(await p.$eval("#hamburg .english", e => e.textContent), /Hamburg|train/); assert.deepEqual(await places(), spot);
  assert.deepEqual(await p.$$eval("#hamburg .words small, #hamburg .who", l => l.length), 0); assert.equal((await p.$$("#hamburg .para")).length, 3); assert.deepEqual(await p.$$eval("#hamburg .words button", l => l.map(e => e.textContent)), ["verbracht"]); assert.equal((await p.$$("#hamburg .turn")).length, 0); assert(await p.$eval("#hamburg audio", a => Math.abs(a.duration - HAMBURG.words.at(-1)[3]) < 2));
  await arrow(2); assert.equal(await on(), "doctor"); assert(await quiet());
  for (let i = 4; i <= 9; i++) { await arrow(2); assert.equal(await p.$eval(".turner span", e => e.textContent), `${i} / 9`); assert(await p.$eval(".talk.on img", e => e.naturalWidth > 0)); asks.push(await p.$eval(".talk.on .ask", e => e.textContent)); assert.deepEqual(await places(), spot);
    if (i === 6) await p.screenshot({ path: `${process.argv[2]}/${w}-idea.png` }); }
  assert.equal(new Set(asks).size, 6); await arrow(2); assert.equal(await on(), "cafe"); await arrow(1); assert.match(await p.$eval(".talk.on .ask", e => e.textContent), /neighbours/); await arrow(2);
  await p.evaluate(() => document.querySelector(".hint").scrollIntoView({ block: "end", behavior: "instant" })); await p.evaluate(() => scrollBy({ top: 60, behavior: "instant" })); await p.screenshot({ path: `${process.argv[2]}/${w}-hint.png` });
  // each card shows only its own description, inside the window, and moves nothing
  await p.evaluate(() => document.querySelector("#ways").scrollIntoView({ block: "center", behavior: "instant" })); await wait(500); const ways = await p.$$("#ways button"), rest = await places(); assert.equal(ways.length, 6);
  for (const [i, way] of ways.entries()) { await way.hover(); await wait(100); assert.deepEqual(await p.$$eval("#ways span", l => l.flatMap((e, k) => getComputedStyle(e).visibility === "visible" ? [k] : [])), [i]);
    assert(await way.$eval("span", e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight; })); if (i === 2 || i === 4) await p.screenshot({ path: `${process.argv[2]}/${w}-way${i + 1}.png` }); }
  await p.mouse.move(2, 2); assert.equal(await p.$$eval("#ways span", l => l.filter(e => getComputedStyle(e).visibility === "visible").length), 0); assert.deepEqual(await places(), rest); await ways[2].focus(); assert.equal(await ways[2].$eval("span", e => getComputedStyle(e).visibility), "visible"); await ways[2].evaluate(e => e.blur());
  // the Stats picture scrolls down to the squares with the wheel, and moves nothing
  await p.evaluate(() => document.querySelector("#stats").scrollIntoView({ block: "center", behavior: "instant" })); await wait(500); assert(await p.$eval("#stats", e => e.scrollHeight > e.clientHeight + 100 && e.scrollWidth <= e.clientWidth && e.querySelector("img").naturalWidth > 0)); await p.screenshot({ path: `${process.argv[2]}/${w}-stats.png` });
  const above = await p.evaluate(() => scrollY); await p.hover("#stats"); for (let i = 0; i < 8 && !await p.$eval("#stats", e => e.scrollTop + e.clientHeight >= e.scrollHeight - 2); i++) { await p.mouse.wheel({ deltaY: 60 }); await wait(120); } assert(await p.$eval("#stats", e => e.scrollTop + e.clientHeight >= e.scrollHeight - 2)); assert.equal(await p.evaluate(() => scrollY), above); await p.screenshot({ path: `${process.argv[2]}/${w}-squares.png` });
  // one way at a time, starting with the visitor's own system, and switching moves nothing
  const system = () => p.evaluate(() => [document.querySelector("#system [aria-pressed=true]").dataset.k, ...[".windows", ".source"].map(c => getComputedStyle(document.querySelector(".ways-in " + c)).visibility), document.querySelector("#install").offsetHeight]), [own, , , height] = await system(); assert.equal(own, "source");
  await p.click('#system [data-k="windows"]'); assert.deepEqual(await system(), ["windows", "visible", "hidden", height]); await p.click('#system [data-k="source"]'); assert.deepEqual(await system(), ["source", "hidden", "visible", height]); await (await p.$("#install")).screenshot({ path: `${process.argv[2]}/${w}-install.png` });
  // the library grows on the same screen, every card opens its own text, and nothing moves
  await p.evaluate(() => document.querySelector("#library").scrollIntoView({ block: "center", behavior: "instant" })); await wait(500);
  const shelf = () => p.evaluate(() => { const e = document.querySelector("#library"), l = e.querySelectorAll(".list.on"), i = e.querySelectorAll(":scope > img.on"); return { lists: l.length, screens: i.length, loaded: [l[0].querySelector("img"), i[0]].every(x => x.naturalWidth), cards: l[0].querySelectorAll("button").length, screen: i[0].dataset.kind, size: [e.offsetHeight, document.documentElement.scrollHeight, scrollY], title: e.querySelector("h3").textContent, chosen: [...l[0].querySelectorAll("[aria-pressed=true]")].map(b => b.title), lines: [...e.querySelectorAll(".text p")].map(p => p.textContent), clear: [...e.querySelectorAll('.text p, h3')].every(x => x.offsetHeight > 10 && x.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) && getComputedStyle(l[0].querySelector('[aria-pressed=true]')).backgroundColor === 'rgba(0, 0, 0, 0)', fits: e.querySelector(".text").scrollWidth <= e.querySelector(".text").clientWidth + 1 }; }), opened = await shelf();
  for (const [k, n, title] of [["Day 1", 1, "Kuchen im Café bestellen"], ["Month 1", 9, "Kuchen im Café bestellen"], ["Month 6", 40, "Ein Tag in Hamburg"]]) { await p.click(`#shelves [data-k="${k}"]`); await wait(200); const s = await shelf(); assert.deepEqual([s.lists, s.screens, s.loaded, s.cards, s.title, s.chosen, s.size], [1, 1, true, n, title, [title], opened.size]); await p.screenshot({ path: `${process.argv[2]}/${w}-shelf-${k.replace(" ", "")}.png` }); }
  const texts = await p.evaluate(() => LIBRARY.texts); assert.equal(Object.keys(texts).length, 40);
  for (const [title, [kind, ...lines]] of Object.entries(texts)) { await p.evaluate(t => document.querySelector(`#library .list.on button[title="${t}"]`).click(), title); const s = await shelf(); assert.deepEqual([s.title, s.chosen, s.lines, s.screen, s.size, s.fits, s.clear], [title, [title], lines, { a: "audio", c: "audio" }[kind] || kind, opened.size, true, true]); }
  await p.hover("#library .list.on"); await p.mouse.wheel({ deltaY: 520 }); await wait(400); assert(await p.$eval("#library .list.on", e => e.scrollTop > 400)); assert.equal(await p.evaluate(() => scrollY), opened.size[2]);
  const middle = await p.$eval("#library .list.on", e => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }); await p.mouse.click(...middle); await wait(300); const picked = await shelf(); assert.equal(picked.title, picked.chosen[0]); await p.screenshot({ path: `${process.argv[2]}/${w}-shelf-picked.png` });
  // no hole in the grid, and nothing sticks out of a tile
  assert.deepEqual(await p.$$eval("#tiles li", l => l.map(e => [...e.children].map(c => c.tagName).join() + (e.querySelector("h3")?.offsetHeight > 0 && e.querySelector(":scope > p")?.offsetHeight > 0))), Array(9).fill("DIV,H3,Ptrue"));
  assert.equal(await p.$$eval("#tiles li", l => l.reduce((n, e) => n + (e.className === "w" ? 2 : 1), 0) % 4), 0); assert.deepEqual(await p.$$eval("#tiles li, #tiles .pic", l => l.filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.textContent)), []);
  await p.evaluate(() => document.querySelector("#tiles").scrollIntoView({ block: "center", behavior: "instant" })); await wait(300); await (await p.$("#tiles")).screenshot({ path: `${process.argv[2]}/${w}-tiles.png` });
  await p.click("#card .reveal"); await wait(300); await p.screenshot({ path: `${process.argv[2]}/${w}-back.png` });
  assert.deepEqual(await p.$$eval("#card img", l => l.map(i => getComputedStyle(i).visibility)), ["hidden", "visible"]);
  for (const a of ["#card .answer", ".panel .answer"]) { // the last example can be reached with the wheel
    await p.evaluate(a => document.querySelector(a).scrollIntoView({ block: "center", behavior: "instant" }), a); await p.hover(a);
    for (let i = 0; i < 12 && !await p.$eval(a, e => e.scrollTop + e.clientHeight >= e.scrollHeight - 2); i++) { await p.mouse.wheel({ deltaY: 150 }); await wait(80); }
    assert(await p.$eval(a, e => { const l = e.querySelector("ol li:last-child").getBoundingClientRect(), b = e.getBoundingClientRect(); return e.scrollHeight > e.clientHeight && l.bottom <= b.bottom; }), a);
    await p.screenshot({ path: `${process.argv[2]}/${w}-end-${a[0] === "#" ? "card" : "panel"}.png` });
  }
  await p.click("#card .rate"); assert.equal(await p.$eval("#card", e => e.classList.contains("back")), false); await p.click("#card .reveal");
  const view = () => p.evaluate(() => [document.querySelector("#views [aria-pressed=true]").dataset.k, getComputedStyle(document.querySelector("#view"), "::before").backgroundImage.match(/(\w+)\.svg/)[1]]);
  assert.deepEqual(await view(), ["forest", "forest"]); await p.click('#views [data-k="berlin"]'); assert.deepEqual(await view(), ["berlin", "berlin"]);
  const count = () => p.$$eval("#cards div", l => l.length);
  await p.evaluate(() => document.querySelector("#deck").scrollIntoView({ block: "center", behavior: "instant" })); assert.equal(await count(), 360); // nothing sticks out of its card or button
  assert.deepEqual(await p.$$eval("#cards div, #filter button", l => l.filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.textContent)), []); await p.screenshot({ path: `${process.argv[2]}/${w}-deck.png` });
  await p.click('#filter [data-k="due"]'); const due = await count(); assert(due > 0 && due < 360 && await p.$eval('#filter [data-k="due"] small', e => +e.textContent) === due); await p.click('#filter [data-k="all"]');
  await p.type("#find", "hemm"); assert.equal(await count(), 1); await p.$eval("#find", e => { e.value = ""; e.dispatchEvent(new Event("input")); });
  await p.click('#stages [data-k="Week 1"]'); assert.equal(await count(), 14); await p.evaluate(() => document.querySelector("#stages").scrollIntoView({ behavior: "instant" })); await p.screenshot({ path: `${process.argv[2]}/${w}-week.png` });
  const total = await p.evaluate(() => document.documentElement.scrollHeight); let n = 0;
  for (let y = 0; y < total; y += h) { await p.evaluate(y => scrollTo({ top: y, behavior: "instant" }), y); await wait(250); await p.screenshot({ path: `${process.argv[2]}/${w}-p${String(n++).padStart(2, "0")}.png` }); }
}
assert.deepEqual(errors, []); await b.close(); console.log("ok");
