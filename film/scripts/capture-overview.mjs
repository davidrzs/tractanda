// Captures the live site for the overview film, in one language, into public/overview/<lang>/:
//   1. the search page while "Tempo 30" is typed, one still per letter, then the results;
//   2. the page of one commune (Neuhausen am Rheinfall) with its decisions;
//   3. its finances;
//   4. the answer of the MCP server to the call the film shows;
// with manifest.json, where things stand on the stills. The list of communes that the pages load
// anyway (communes.json) gives the map its shading.
//
// A plain headless browser, one request at a time, at least 300 ms apart. The film shows no
// document counts, which are out of date within weeks: the capture takes the count lines off the
// pages before each still. Nothing else is changed.
//
// Usage: node scripts/capture-overview.mjs <de|fr|it|en>     (SITE=http://127.0.0.1:… for another server)
import {chromium} from 'playwright-core';
import {mkdirSync, rmSync, writeFileSync} from 'node:fs';

const LANG = process.argv[2];
if (!['de', 'fr', 'it', 'en'].includes(LANG)) throw new Error('usage: capture-overview.mjs <de|fr|it|en>');
const SITE = process.env.SITE ?? 'https://www.tractanda.ch';
const QUERY = 'Tempo 30';
const COMMUNE = 2937; // Neuhausen am Rheinfall SH
const CARD = 'Mehr Bus für Neuhausen'; // the decision whose source the film opens
const CALL = {q: 'NEAR(Photovoltaikanlage Kredit, 12) Beschluss', year: 2026, section: 'minutes'};
const VIEW = {width: 1280, height: 640};
const OUT = `public/overview/${LANG}`;

rmSync(OUT, {recursive: true, force: true});
mkdirSync(OUT, {recursive: true});

const browser = await chromium.launch();
const page = await browser.newPage({viewport: VIEW, deviceScaleFactor: 2});
page.setDefaultTimeout(120_000);

let last = 0;
let queue = Promise.resolve();
await page.route('**/*', (route) => {
  queue = queue.then(async () => {
    const wait = last + 300 - Date.now();
    if (wait > 0) await new Promise((r) => setTimeout(r, wait));
    last = Date.now();
    await route.continue();
  });
  return queue;
});
page.on('response', async (r) => {
  if (new URL(r.url()).pathname === '/api/communes' && r.ok()) writeFileSync(`${OUT}/communes.json`, await r.body());
});

const open = async (path) => {
  await page.goto(`${SITE}/${LANG}${path}`, {waitUntil: 'networkidle'});
  await page.waitForTimeout(800);
};
// where an element stands on the page, in CSS pixels
const boxOf = (locator) =>
  locator.evaluate((el) => {
    const r = el.getBoundingClientRect();
    return {x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height};
  });
const still = async (name, height) => {
  const file = `overview/${LANG}/${name}.jpg`;
  await page.screenshot({
    path: `public/${file}`,
    type: 'jpeg',
    quality: 90,
    ...(height ? {fullPage: true, clip: {x: 0, y: 0, width: VIEW.width, height}} : {}),
  });
  return {file, height: height ?? VIEW.height};
};
// the number of documents in the head of a commune's page: "409 Dokumente · Deutsch" keeps "Deutsch"
const withoutCommuneCount = () =>
  page.evaluate(() => {
    const line = document.querySelector('h1').parentElement.nextElementSibling;
    const texts = [...line.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim());
    const first = texts.find((n) => /^\s*[\d'’]+ /.test(n.textContent));
    if (!first) return;
    first.textContent = first.textContent.replace(/^\s*[\d'’]+ [^·]+/, '');
    const next = texts.find((n) => n.textContent.trim());
    next.textContent = next.textContent.replace(/^\s*·\s*/, '');
  });

const manifest = {};

// 1. the search
await open('/suche');
await page.evaluate(() => {
  // the empty page counts the whole archive
  document.querySelector('.result-count').parentElement.style.visibility = 'hidden';
});
const input = page.locator('input[name="q"]');
await input.click();
manifest.input = await boxOf(input);
manifest.typing = [];
for (let i = 0; i <= QUERY.length; i++) {
  await input.fill(QUERY.slice(0, i));
  // where the caret stands: the end of the typed text
  const caret = await input.evaluate((el) => {
    const cs = getComputedStyle(el);
    const c = document.createElement('canvas').getContext('2d');
    c.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    return el.getBoundingClientRect().x + parseFloat(cs.paddingLeft) + c.measureText(el.value).width;
  });
  manifest.typing.push({...(await still(`type-${i}`)), caret});
}
await Promise.all([page.waitForURL(/q=/), input.press('Enter')]);
await page.waitForLoadState('networkidle');
await page.waitForTimeout(800);
await page.evaluate(() => {
  document.activeElement?.blur();
  const heading = document.querySelector('.result-count');
  const count = heading.querySelector('span');
  const word = count.textContent.replace(/^[\d'’\s]+/, '');
  count.textContent = word[0].toUpperCase() + word.slice(1);
  heading.parentElement.style.visibility = '';
  document.querySelector('.capped')?.remove(); // "The search matches 20'000 pages or more …"
});
manifest.results = {
  ...(await still('results', 1400)),
  first: await boxOf(page.locator('article.document-row').first()),
};

// 2. the commune and its decisions
await open(`/gemeinden/${COMMUNE}`);
await withoutCommuneCount();
await page.locator('.latest-documents a[href$="/dokumente"]').evaluate((a) => (a.style.visibility = 'hidden'));
const card = page.locator('.commune-brief article', {hasText: CARD});
const source = card.locator('a');
manifest.commune = {
  ...(await still('commune', 1400)),
  brief: await boxOf(page.locator('.commune-brief')),
  card: await boxOf(card),
  link: await boxOf(source),
  source: new URL(await source.getAttribute('href'), SITE).search,
  tab: await boxOf(page.locator('.commune-tabs a[href$="/finanzen"]')),
};

// 3. its finances
await open(`/gemeinden/${COMMUNE}/finanzen`);
await withoutCommuneCount();
const table = page.locator('.finances h3').first().locator('..');
manifest.finances = {
  ...(await still('finances', 1500)),
  tab: await boxOf(page.locator('.commune-tabs a[href$="/finanzen"]')),
  table: await boxOf(table),
  result: await boxOf(table.locator('tbody tr').last()),
};
await browser.close();

// 4. the MCP call
const response = await fetch(`${SITE}/mcp`, {
  method: 'POST',
  headers: {'content-type': 'application/json', accept: 'application/json, text/event-stream'},
  body: JSON.stringify({jsonrpc: '2.0', id: 1, method: 'tools/call', params: {name: 'search_text', arguments: CALL}}),
});
const text = await response.text();
manifest.mcp = {
  arguments: CALL,
  communes: JSON.parse(text.slice(text.indexOf('{'))).result.structuredContent.items.flatMap((d) =>
    d.communes.map((c) => c.name),
  ),
};

writeFileSync(`${OUT}/manifest.json`, JSON.stringify(manifest, null, 1));
console.log(JSON.stringify(manifest, null, 1));
