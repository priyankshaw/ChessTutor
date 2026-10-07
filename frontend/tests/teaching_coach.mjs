import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';
import { explanationForSide } from '../src/utils/explanationText.js';

const pgn = fs.readFileSync('../backend/tests/data/stockfish_1800_review.pgn', 'utf8');
const verified = fs.readFileSync('../artifacts/teaching_verified.json', 'utf8');
const game = JSON.parse(verified);
const original = new Chess();
original.loadPgn(pgn);
const six = game.positions[10];
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox'] });
const page = await browser.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.setViewport({ width: 1440, height: 1000 });
await page.evaluateOnNewDocument(() => Object.defineProperty(navigator, 'clipboard', { value: { writeText: async text => { window.copiedPgn = text; } }, configurable: true }));
await page.setRequestInterception(true);
page.on('request', request => request.url().endsWith('/api/analyze')
  ? request.respond({ status: 200, contentType: 'application/json', body: verified }) : request.continue());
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
  await page.waitForFunction(() => [...document.querySelectorAll('button')].some(item => item.textContent.trim() === 'Analyze Game' && !item.disabled));
  await click('Analyze Game');
  await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review') && !document.body.textContent.includes('Stockfish 19 NNUE Deep Review'));
  await click('Coach');
  await page.evaluate(() => [...document.querySelectorAll('button')].find(item => item.textContent.trim().startsWith('a4')).click());
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('knight foothold on b4'));
  assert.ok((await page.$eval('[data-testid="best-summary"]', element => element.textContent)).includes('a3'));
  assert.equal(await page.$eval('.coach-details', element => element.open), false);
  assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(six.explanation.why_played, six.color));
  for (const [width, height] of [[320, 740], [390, 844], [768, 900], [1024, 768], [1440, 1000]]) {
    await page.setViewport({ width, height });
    await page.waitForFunction(() => document.querySelector('[data-testid="chess-board"]').getBoundingClientRect().right <= innerWidth + 1);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    assert.ok(await page.$eval('[data-testid="coach-panel"]', element => element.getBoundingClientRect().right <= innerWidth + 1));
  }
  await page.screenshot({ path: '../artifacts/teaching-six.png', fullPage: true });
  await page.click('.coach-details summary');
  assert.match(await page.$eval('[data-testid="coaching-lesson"]', element => element.textContent), /pawn.*enemy knight squares/);
  await click('Compare your line');
  await page.waitForFunction(() => document.body.textContent.includes('Variation Line'));
  await page.click('[aria-label="Copy variation PGN"]');
  const branch = new Chess();
  branch.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(branch.history(), [...original.history().slice(0, 10), ...six.explanation.teaching.played_line]);
  await page.click('[title="Next Move (Right Arrow)"]');
  await page.click('[aria-label="Copy variation PGN"]');
  branch.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(branch.history(), [...original.history().slice(0, 10), ...six.explanation.teaching.played_line]);
  assert.ok(await page.$eval('[data-testid="coach-panel"]', (element, san) => element.textContent.includes(san), six.explanation.refutation_steps[0].san));
  await page.evaluate(() => [...document.querySelectorAll('button')].find(item => item.textContent.includes('Return to Game')).click());
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('knight foothold on b4'));
  await page.click('[aria-label="Copy PGN"]');
  branch.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(branch.history(), original.history());
  assert.equal(branch.header().Result, '0-1');
  // Replay the proven Rc1 Nc7 Rxc5 countercapture from move 40.
  await page.evaluate(() => [...document.querySelectorAll('button')].find(item => item.textContent.trim().startsWith('Rb1')).click());
  await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('rook on a6'));
  await page.click('.coach-details summary');
  await click('Test the countercapture');
  await page.waitForFunction(() => document.body.textContent.includes('Variation Line'));
  await page.click('[title="Next Move (Right Arrow)"]');
  await page.click('[title="Next Move (Right Arrow)"]');
  await page.click('[aria-label="Copy variation PGN"]');
  branch.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(branch.history(), [...original.history().slice(0, 78), 'Rc1', 'Nc7', 'Rxc5']);
  assert.ok(await page.$eval('[data-testid="coach-panel"]', element => element.textContent.includes('Engine line') && element.textContent.includes('Rxc5')));
  assert.deepEqual(errors, []);
  console.log('PASS: move-six cause/alternative, collapsed lesson, five review viewport sizes, played-line comparison, legal countercapture, full-game PGN preserved.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/teaching-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
