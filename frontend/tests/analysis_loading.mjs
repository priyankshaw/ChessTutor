import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';

const pgn = fs.readFileSync('../backend/tests/data/ragozin_beginner_review.pgn', 'utf8');
const review = fs.readFileSync('../artifacts/ragozin_verified.json', 'utf8');
const game = JSON.parse(review);
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox', '--disable-extensions'] });
const page = await browser.newPage();
const pending = [];
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.setRequestInterception(true);
page.on('request', request => {
  if (request.url().endsWith('/api/analyze')) pending.push(request);
  else if (request.url().endsWith('/api/games/chesscom/PriyankShaw8')) request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify({ games: [{ white: game.headers.White, black: game.headers.Black, time_class: 'rapid', result: game.headers.Result, pgn }] }) });
  else request.continue();
});
const clickText = text => page.evaluate(label => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === label)?.click(), text);
const importGame = async () => {
  await page.click('[data-testid="import-entry"]');
  await page.waitForSelector('.import-online-form');
  await page.focus('[aria-label="Player username"]');
  await page.keyboard.down('Control');
  await page.keyboard.press('a');
  await page.keyboard.up('Control');
  await page.keyboard.press('Backspace');
  await page.type('[aria-label="Player username"]', 'PriyankShaw8');
  await page.keyboard.press('Enter');
  await page.waitForSelector('.import-game button');
  await page.click('.import-game button');
  await page.waitForSelector('[data-testid="analysis-loading"]');
};
const verifyPending = async () => {
  await page.waitForSelector('[role="progressbar"]');
  assert.equal(await page.$('[data-testid="mobile-review-summary"]'), null, 'No temporary zero scores during analysis');
  assert.equal(await page.$('[data-testid="start-mobile-review"]'), null, 'Review cannot start until its data arrives');
  assert.equal(await page.$('[data-testid="chess-board"]'), null, 'No placeholder board or coach while analysing');
  assert.equal(await page.$('.mobile-review-controls'), null);
  assert.equal(await page.$eval('[role="progressbar"]', bar => bar.hasAttribute('aria-valuenow')), false, 'Do not invent engine progress percentages');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
};
try {
  for (const [width, height] of [[320, 568], [390, 844], [1440, 900]]) {
    await page.setViewport({ width, height });
    await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
    await importGame();
    await verifyPending();
    await page.keyboard.press('ArrowRight');
    await verifyPending();
    if (width === 390) await page.screenshot({ path: '../artifacts/mobile-analysis-loading.png', fullPage: false });
    await pending.shift().respond({ status: 200, contentType: 'application/json', body: review });
    await page.waitForFunction(() => !document.querySelector('[data-testid="analysis-loading"]'));
    if (width <= 700) {
      await page.waitForSelector('[data-testid="mobile-review-summary"]');
      assert.equal(await page.$eval('.mobile-summary-accuracy b', score => score.textContent), `${game.accuracy.white}%`);
      await page.click('[data-testid="start-mobile-review"]');
      await page.waitForSelector('[data-testid="coach-panel"]');
      assert.equal(await page.$eval('[data-testid="coach-panel"]', coach => coach.dataset.ply), '1');
    } else assert.ok(await page.evaluate(() => document.body.textContent.includes('Start Move-by-Move Review')));
  }

  // Failure must preserve a retry route and keep unfinished scores hidden.
  await page.setViewport({ width: 390, height: 844 });
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await importGame();
  await pending.shift().respond({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Engine temporarily unavailable.' }) });
  await page.waitForSelector('[role="alert"]');
  assert.equal(await page.$('[role="progressbar"]'), null);
  assert.equal(await page.$('[data-testid="mobile-review-summary"]'), null);
  assert.match(await page.$eval('[role="alert"]', alert => alert.textContent), /Engine temporarily unavailable/);
  await clickText('Try again');
  await verifyPending();
  await pending.shift().respond({ status: 200, contentType: 'application/json', body: review });
  await page.waitForSelector('[data-testid="start-mobile-review"]');

  // Cancelling an import must not later replace the current workspace.
  await page.click('[aria-label="ChessTutor home"]');
  await importGame();
  await clickText('Cancel');
  await page.waitForSelector('[data-testid="import-entry"]');
  assert.equal(await page.$('[data-testid="analysis-loading"]'), null);
  await pending.shift().respond({ status: 200, contentType: 'application/json', body: review }).catch(() => {});
  await page.click('[aria-label="Go back"]');
  await page.waitForSelector('[data-testid="mobile-review-summary"]');
  assert.equal(await page.$eval('.mobile-summary-accuracy b', score => score.textContent), `${game.accuracy.white}%`, 'Cancellation preserves the last completed review');
  assert.deepEqual(errors, []);
  console.log('PASS: pending review screen across phone and desktop, no unfinished scores, completed review opens automatically, first move ready, failure retry, and cancellation.');
} finally { await browser.close(); }
