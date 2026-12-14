// Captures the live site for the film about the answer above the search results, into public/ask/
// with manifest.json:
//   1. the English start page while the question is typed into "Search or ask", one still per letter;
//   2. the search page from Enter on: a still whenever the answer box changes (preparing, each step,
//      the text), with the time since Enter;
//   3. the finished page, tall enough for the whole answer and the first results.
// One real question to the live chatbot: it counts against the limits and is logged like any other.
// Check the answer against its pages before using it.
//
// The chatbot answers no headless browser. This opens a visible window, under its own name, so it
// needs a screen and the full browser (npx playwright-core install chromium).
// Every request of the browser waits its turn: one at a time, at least 300 ms apart.
import {chromium} from 'playwright-core';
import {mkdirSync, writeFileSync} from 'node:fs';

const SITE = process.env.SITE ?? 'https://www.tractanda.ch';
const QUESTION = process.env.QUESTION ?? 'Which municipalities plan to raise their tax rate for 2027?';
const VIEW = {width: 1280, height: 640};
const OUT = 'public/ask';

mkdirSync(OUT, {recursive: true});

const browser = await chromium.launch({headless: false});
const page = await browser.newPage({viewport: VIEW, deviceScaleFactor: 2});

let last = 0;
let queue = Promise.resolve();
let requests = 0;
await page.route('**/*', (route) => {
  queue = queue.then(async () => {
    const wait = last + 300 - Date.now();
    if (wait > 0) await new Promise((r) => setTimeout(r, wait));
    last = Date.now();
    requests++;
    await route.continue();
  });
  return queue;
});

const manifest = {view: VIEW, scale: 2, question: QUESTION};
const box = (selector) =>
  page.evaluate((s) => {
    const el = document.querySelector(s);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height};
  }, selector);
const settle = async () => {
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(800);
};

// 1. the start page, the question typed
await page.goto(`${SITE}/en`, {waitUntil: 'networkidle'});
await settle();
// the film beside the search box stands still on its poster
await page.evaluate(() => {
  const v = document.querySelector('video');
  if (v) {
    v.pause();
    v.removeAttribute('src');
    v.load();
  }
});
await page.waitForTimeout(300);
const input = page.locator('#start-q');
await input.click();
manifest.startUrl = page.url();
manifest.input = await box('#start-q');
manifest.form = await box('form[role="search"]');
manifest.typing = [];
for (let i = 0; i <= QUESTION.length; i++) {
  await input.fill(QUESTION.slice(0, i));
  const caret = await page.evaluate(() => {
    const el = document.querySelector('#start-q');
    const cs = getComputedStyle(el);
    const c = document.createElement('canvas').getContext('2d');
    c.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const r = el.getBoundingClientRect();
    return r.x + parseFloat(cs.paddingLeft) + c.measureText(el.value).width;
  });
  const file = `ask/type-${String(i).padStart(2, '0')}.jpg`;
  await page.screenshot({path: `public/${file}`, type: 'jpeg', quality: 90});
  manifest.typing.push({file, caret});
}

// 2. Enter, and the answer as it comes
const t0 = Date.now();
await Promise.all([page.waitForURL(/suche/), input.press('Enter')]);
manifest.searchUrl = page.url();
const state = () =>
  page.evaluate(() => {
    const s = document.querySelector('section.ask-answer');
    return {
      present: !!s,
      busy: s?.getAttribute('aria-busy'),
      steps: [...(s?.querySelectorAll('.steps li') ?? [])].map((l) => l.textContent.trim()),
      text: !!s?.querySelector('.answer-text'),
      problem: s?.querySelector('.answer-problem')?.textContent.trim() ?? null,
      label: s?.querySelector('div > span.ml-auto')?.textContent.trim() ?? null,
    };
  });
manifest.progress = [];
let sig = '';
let n = 0;
while (Date.now() - t0 < 150_000) {
  const st = await state();
  const s = JSON.stringify([st.present, st.busy, st.steps.length, st.text, st.problem, st.label]);
  if (s !== sig) {
    sig = s;
    await page.evaluate(() => document.activeElement?.blur());
    const file = `ask/answer-${String(n++).padStart(2, '0')}.jpg`;
    await page.screenshot({path: `public/${file}`, type: 'jpeg', quality: 90});
    manifest.progress.push({file, t: Date.now() - t0, ...st, box: await box('section.ask-answer')});
    console.log(((Date.now() - t0) / 1000).toFixed(1), s);
  }
  if (st.text || st.problem) break;
  await page.waitForTimeout(120);
}

// 3. the finished page
await settle();
await page.evaluate(() => document.activeElement?.blur());
manifest.answer = await page.evaluate(() => {
  const s = document.querySelector('section.ask-answer');
  const abs = (el) => {
    const r = el.getBoundingClientRect();
    return {x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height};
  };
  return {
    box: abs(s),
    text: s.querySelector('.answer-text')?.innerText ?? null,
    textBox: s.querySelector('.answer-text') ? abs(s.querySelector('.answer-text')) : null,
    steps: s.querySelector('.steps') ? abs(s.querySelector('.steps')) : null,
    continue: s.querySelector('.ask-continue') ? abs(s.querySelector('.ask-continue')) : null,
    links: [...s.querySelectorAll('.answer-text a')].map((a) => ({text: a.textContent, href: a.getAttribute('href'), ...abs(a)})),
    paragraphs: [...s.querySelectorAll('.answer-text > *')].map(abs),
    items: [...s.querySelectorAll('.answer-text li, .answer-text p')].map((e) => ({text: e.innerText, ...abs(e)})),
  };
});
manifest.results = {first: await box('article.document-row'), heading: await box('.result-count')};
const height = Math.ceil(manifest.answer.box.y + manifest.answer.box.h + 700);
manifest.final = {file: 'ask/final.jpg', height};
await page.screenshot({
  path: `public/${manifest.final.file}`,
  type: 'jpeg',
  quality: 90,
  fullPage: true,
  clip: {x: 0, y: 0, width: VIEW.width, height},
});
await browser.close();

writeFileSync(`${OUT}/manifest.json`, JSON.stringify(manifest, null, 1));
console.log(`${requests} requests`);
console.log(manifest.answer.text);
console.log(JSON.stringify(manifest.answer.links, null, 1));
