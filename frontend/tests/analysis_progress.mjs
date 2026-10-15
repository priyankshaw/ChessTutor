import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';

const pgn = fs.readFileSync('../backend/tests/data/slav_time_win_review.pgn', 'utf8');
const review = fs.readFileSync('../artifacts/slav_verified.json', 'utf8');
const game = JSON.parse(review);
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox', '--disable-extensions'] });
const page = await browser.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.evaluateOnNewDocument(() => {
  const originalFetch = window.fetch.bind(window);
  window.analysisStreams = [];
  window.fetch = async (url, options) => {
    if (!String(url).endsWith('/api/analyze')) return originalFetch(url, options);
    const record = { controller: null, closed: false, accept: options.headers.Accept };
    window.analysisStreams.push(record);
    const body = new ReadableStream({
      start(controller) { record.controller = controller; },
      cancel() { record.closed = true; },
    });
    options.signal.addEventListener('abort', () => {
      if (!record.closed) { record.closed = true; record.controller.error(new DOMException('Cancelled', 'AbortError')); }
    }, { once: true });
    return new Response(body, { headers: { 'Content-Type': 'application/x-ndjson' } });
  };
});
await page.setRequestInterception(true);
page.on('request', request => request.url().endsWith('/api/games/chesscom/PriyankShaw8')
  ? request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify({ games: [{ white: game.headers.White, black: game.headers.Black, time_class: 'blitz', result: game.headers.Result, pgn }] }) })
  : request.continue());
const clickText = text => page.evaluate(label => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === label).click(), text);
const importGame = async () => {
  await page.click('[data-testid="import-entry"]');
  await page.waitForSelector('.import-online-form');
  await page.focus('[aria-label="Player username"]');
  await page.keyboard.down('Control');
  await page.keyboard.press('a');
  await page.keyboard.up('Control');
  await page.type('[aria-label="Player username"]', 'PriyankShaw8');
  await page.keyboard.press('Enter');
  await page.waitForSelector('.import-game button');
  await page.click('.import-game button');
  await page.waitForSelector('[data-testid="analysis-loading"]');
  await page.waitForFunction(() => window.analysisStreams.length > 0);
};
const feed = event => page.evaluate(packet => {
  const { controller } = window.analysisStreams.at(-1);
  const bytes = new TextEncoder().encode(`${JSON.stringify(packet)}\n`);
  // Real networks can split packets anywhere, including inside JSON/UTF-8.
  for (let i = 0; i < bytes.length; i += 97) controller.enqueue(bytes.slice(i, i + 97));
}, event);
const progress = completed => feed({ type: 'progress', completed_plies: completed, total_plies: 63,
  completed_moves: completed === 63 ? 32 : Math.floor(completed / 2), total_moves: 32 });
const verifyCount = async (completed, percent) => {
  await page.waitForFunction(text => document.querySelector('[data-testid="analysis-progress-count"]')?.textContent === text, {}, `${completed} / 32 moves analysed`);
  await page.waitForFunction(value => document.querySelector('[role="progressbar"]')?.getAttribute('aria-valuenow') === String(value), {}, percent);
  assert.equal(await page.$('[data-testid="mobile-review-summary"]'), null);
  assert.equal(await page.$('[data-testid="start-mobile-review"]'), null);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
};
const verifyFill = percent => page.waitForFunction(value => {
  const bar = document.querySelector('[role="progressbar"]');
  const fill = bar?.querySelector('span');
  return fill && Math.abs(100 * fill.getBoundingClientRect().width / bar.getBoundingClientRect().width - value) < 0.25;
}, {}, percent);
try {
  for (const [width, height] of [[320, 568], [390, 844], [1440, 900]]) {
    await page.setViewport({ width, height });
    await page.goto(process.env.TEST_URL || 'http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
    await importGame();
    assert.equal(await page.evaluate(() => window.analysisStreams.at(-1).accept), 'application/x-ndjson');
    await progress(0);
    await verifyCount(0, 0);
    await progress(5);
    await verifyCount(2, 7);
    await progress(6);
    await verifyCount(3, 9);
    const position = await page.$eval('.analysis-loading-card', card => ({ x: card.offsetLeft, y: card.offsetTop, height: card.offsetHeight }));
    await feed({ type: 'heartbeat' });
    await verifyCount(3, 9);
    await verifyFill(9);
    if (width === 390) await page.screenshot({ path: '../artifacts/mobile-analysis-progress.png', fullPage: false });
    await progress(62);
    await verifyCount(31, 98);
    await progress(63);
    await verifyCount(32, 100);
    await verifyFill(100);
    assert.deepEqual(await page.$eval('.analysis-loading-card', card => ({ x: card.offsetLeft, y: card.offsetTop, height: card.offsetHeight })), position);
    assert.match(await page.$eval('.analysis-loading-hint', hint => hint.textContent), /Finishing/);
    await feed({ type: 'complete', data: game });
    await page.waitForFunction(() => !document.querySelector('[data-testid="analysis-loading"]'));
    if (width <= 700) {
      await page.waitForSelector('[data-testid="start-mobile-review"]');
      assert.equal(await page.$eval('.mobile-summary-accuracy b', score => score.textContent), `${game.accuracy.white}%`);
    } else assert.ok(await page.evaluate(() => document.body.textContent.includes('Start Move-by-Move Review')));
  }

  await page.setViewport({ width: 390, height: 844 });
  await page.click('[aria-label="ChessTutor home"]');
  await importGame();
  await progress(6);
  await verifyCount(3, 9);
  await feed({ type: 'error', detail: 'Engine temporarily unavailable.' });
  await page.waitForSelector('[role="alert"]');
  assert.equal(await page.$('[role="progressbar"]'), null);
  await clickText('Try again');
  await progress(0);
  await verifyCount(0, 0);
  await page.evaluate(() => window.analysisStreams.at(-1).controller.close());
  await page.waitForFunction(() => document.querySelector('[role="alert"]')?.textContent.includes('ended before your review was ready'));
  await clickText('Try again');
  await progress(6);
  await verifyCount(3, 9);
  await clickText('Cancel');
  await page.waitForSelector('[data-testid="import-entry"]');
  assert.equal(await page.evaluate(() => window.analysisStreams.at(-1).closed), true);
  await page.click('[aria-label="Go back"]');
  await page.waitForSelector('[data-testid="mobile-review-summary"]');
  assert.equal(await page.$eval('.mobile-summary-accuracy b', score => score.textContent), `${game.accuracy.white}%`);
  assert.deepEqual(errors, []);
  console.log('PASS: streamed 3 / 32 counts before completion, matching progress fill, odd final move, partial-game safety, stable phone/desktop layout, heartbeat, retry reset, interrupted streams and cancellation.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/analysis-progress-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
