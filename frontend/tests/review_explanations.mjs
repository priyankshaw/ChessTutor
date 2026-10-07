import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';

const verified = fs.readFileSync('../artifacts/review_verified.json', 'utf8');
const pgn = fs.readFileSync('../backend/tests/data/ai_review.pgn', 'utf8');
const original = new Chess();
original.loadPgn(pgn);
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true, args: ['--no-sandbox'],
});
const page = await browser.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.setViewport({ width: 1440, height: 1000 });
await page.evaluateOnNewDocument(() => {
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: async text => { window.copiedPgn = text; } }, configurable: true });
});
await page.setRequestInterception(true);
page.on('request', request => {
  if (request.url().endsWith('/api/analyze')) {
    assert.equal(JSON.parse(request.postData()).pgn, pgn);
    // This is the real response saved by tools/verify_review.py, avoiding a second full search.
    return request.respond({ status: 200, contentType: 'application/json', body: verified });
  }
  return request.continue();
});
const click = async text => page.evaluate(label => {
  const button = [...document.querySelectorAll('button')].find(item => item.textContent.trim() === label);
  if (!button || button.disabled) throw new Error(`Missing button: ${label}`);
  button.click();
}, text);
try {
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await page.click('[title="Import game"]');
  await page.waitForSelector('textarea');
  await page.focus('textarea');
  await page.keyboard.sendCharacter(pgn);
  await page.waitForFunction(() => [...document.querySelectorAll('button')].some(button => button.textContent.trim() === 'Analyze Game' && !button.disabled));
  await click('Analyze Game');
  await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review') && !document.body.textContent.includes('Stockfish 19 NNUE Deep Review'));
  await click('Coach');
  await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.trim().startsWith('Nc3')).click());
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('pressures d5'));
  assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), 'Develops the knight and pressures d5.');
  assert.ok(!(await page.$eval('[data-testid="coach-panel"]', element => element.innerText)).includes('queen on d1'));
  await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.trim().startsWith('Nd2')).click());
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('defence of d4'));
  const explanation = await page.$eval('[data-testid="coach-panel"]', element => element.innerText.replace(/\s+/g, ' '));
  for (const phrase of ['defence of d4', 'Qxd4 captures that pawn', 'queen on c2', 'Better: Rc1']) assert.ok(explanation.includes(phrase), phrase);
  assert.equal(await page.$eval('.coach-details', element => element.open), false, 'Long evidence hidden by default');
  assert.ok(await page.$eval('[data-testid="played-summary"] p', element => element.textContent.split(/\s+/).length <= 20));

  // Switching workspaces preserves the review cursor and live moves independently.
  await page.click('[title="Start Live Board & Free Play"]');
  await page.waitForFunction(() => document.querySelector('[data-testid="workspace-title"]')?.textContent === 'Live analysis');
  await page.click('[data-square="e2"]');
  await page.click('[data-square="e4"]');
  await page.waitForFunction(() => document.body.textContent.includes('Moves & Review (1 plies)'));
  await page.focus('[aria-label="Go back"]');
  await page.keyboard.press('Space');
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('defence of d4'));
  await page.click('[aria-label="Go forward"]');
  await page.waitForFunction(() => document.body.textContent.includes('Moves & Review (1 plies)'));
  await page.evaluate(() => window.history.back());
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('defence of d4'));

  // Engine lines really open on the board; move buttons traverse them.
  await page.click('.coach-details summary');
  await click('Explore this line');
  await page.waitForFunction(() => document.body.textContent.includes('Variation Line') && document.querySelector('[data-testid="coach-panel"]')?.textContent.includes('Rc1'));
  await page.click('[title="Next Move (Right Arrow)"]');
  assert.ok(await page.$eval('[data-testid="coach-panel"]', element => element.textContent.includes('Bb5') || element.textContent.includes('Engine line')));
  await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.includes('Return to Game')).click());
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('defence of d4'));
  await page.click('[aria-label="Copy PGN"]');
  await page.waitForFunction(() => window.copiedPgn);
  const copied = new Chess();
  copied.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(copied.history(), original.history());
  assert.equal(copied.header().Result, '0-1');
  for (const [width, height] of [[320, 740], [390, 844], [768, 900], [1024, 768], [1440, 1000]]) {
    await page.setViewport({ width, height });
    await page.waitForFunction(() => document.querySelector('[data-testid="chess-board"]').getBoundingClientRect().right <= innerWidth + 1);
    const layout = await page.evaluate(() => {
      const board = document.querySelector('[data-testid="chess-board"]').getBoundingClientRect();
      const coach = document.querySelector('[data-testid="coach-panel"]').getBoundingClientRect();
      return { board: { width: board.width, height: board.height }, coachRight: coach.right, scrollWidth: document.documentElement.scrollWidth };
    });
    assert.ok(Math.abs(layout.board.width - layout.board.height) < 1);
    assert.ok(layout.coachRight <= width + 1 && layout.scrollWidth <= width + 1, `Review fits ${width}px`);
  }
  await page.screenshot({ path: '../artifacts/review-specific.png', fullPage: true });

  // Create an alternative 28...Qxd4 and export it without replacing the game PGN.
  await page.click('[data-square="d5"]');
  await page.click('[data-square="d4"]');
  await page.waitForFunction(() => document.body.textContent.includes('Copy variation PGN'));
  await click('Copy variation PGN');
  const variation = new Chess();
  variation.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.equal(variation.history().length, 56);
  assert.equal(variation.history().at(-1), 'Qxd4');
  assert.equal(variation.header().Result, '*');
  await page.evaluate(() => { navigator.clipboard.writeText = async () => { throw new Error('Permission denied'); }; });
  await page.click('[aria-label="Copy PGN"]');
  await page.waitForSelector('[aria-label="PGN notation"]');
  const manual = new Chess();
  manual.loadPgn(await page.$eval('[aria-label="PGN notation"]', element => element.value));
  assert.deepEqual(manual.history(), original.history());
  assert.deepEqual(errors, []);
  console.log('PASS: short Nc3/Nd2/Rc1 coaching, collapsed details, persistent review/live history, engine-line stepping, full-game copy, variation copy, clipboard fallback.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/review-debug.png', fullPage: true });
  console.log(await page.evaluate(() => document.body.textContent.slice(-1600)));
  throw error;
} finally { await browser.close(); }
