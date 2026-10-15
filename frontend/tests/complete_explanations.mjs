import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';
import { explanationForSide } from '../src/utils/explanationText.js';

const pgn = fs.readFileSync('../backend/tests/data/stockfish_1800_review.pgn', 'utf8');
const verified = fs.readFileSync('../artifacts/teaching_verified.json', 'utf8');
const game = JSON.parse(verified);
// Ranking among close alternatives can vary; use a real h3 recommendation.
// Backend tests independently cover this exact purpose before move 12.O-O.
const teachingPosition = game.positions.find(position => position.best_move.san === 'h3'
  && position.explanation.complete_why_best.includes('Guards g4')
  && position.explanation.complete_evidence.some(idea => idea.label === 'h3 idea')
  && position.explanation.best_steps.length > 1);
assert.ok(teachingPosition, 'The real review must include a verified h3 purpose.');
const original = new Chess();
original.loadPgn(pgn);
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox'] });
const page = await browser.newPage();
const errors = [];
let analysisCalls = 0;
page.on('pageerror', error => errors.push(error.message));
await page.evaluateOnNewDocument(() => {
  if (!localStorage.getItem('chesstutor_settings')) localStorage.setItem('chesstutor_settings', JSON.stringify({ depth: 16, soundEnabled: false }));
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: async text => { window.copiedPgn = text; } }, configurable: true });
});
await page.setRequestInterception(true);
page.on('request', request => {
  if (request.url().endsWith('/api/analyze')) {
    analysisCalls++;
    request.respond({ status: 200, contentType: 'application/json', body: verified });
  } else request.continue();
});
const click = async text => page.evaluate(label => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === label).click(), text);
const mode = async checked => {
  await page.click('[title="Engine Settings"]');
  await page.waitForSelector('[aria-label="Complete explanation"]');
  if (await page.$eval('[aria-label="Complete explanation"]', input => input.checked) !== checked) await page.click('[aria-label="Complete explanation"]');
  assert.equal(await page.$eval('[aria-label="Complete explanation"]', input => input.checked), checked);
  await click('Save & Done');
};
const geometry = () => page.evaluate(() => {
  const panel = document.querySelector('[data-testid="coach-panel"]').getBoundingClientRect();
  const controls = document.querySelector('[data-testid="move-controls"]').getBoundingClientRect();
  return { height: panel.height, controlsTop: controls.top + scrollY };
});
try {
  await page.setViewport({ width: 1440, height: 1000 });
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await page.click('[title="Import game"]');
  await page.waitForSelector('textarea');
  await page.focus('textarea');
  await page.keyboard.sendCharacter(pgn);
  await page.waitForFunction(() => [...document.querySelectorAll('button')].some(button => button.textContent.trim() === 'Analyze Game' && !button.disabled));
  await click('Analyze Game');
  await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
  await click('Coach');
  await page.evaluate(position => {
    const row = [...document.querySelectorAll('[data-testid="move-list"] .grid')].find(item => item.querySelector('span')?.textContent.trim() === `${position.move_number}.`);
    row.querySelectorAll('button')[position.color === 'white' ? 0 : 1].click();
  }, teachingPosition);
  await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, teachingPosition.ply);
  assert.equal(await page.$eval('[data-testid="best-summary"] p', element => element.textContent), explanationForSide(teachingPosition.explanation.why_best, teachingPosition.color));
  const anchor = await geometry();
  await mode(true);
  await page.waitForFunction(text => document.querySelector('[data-testid="best-summary"] p').textContent === text, {}, explanationForSide(teachingPosition.explanation.complete_why_best, teachingPosition.color));
  assert.deepEqual(await geometry(), anchor, 'Complete mode moved the navigation');
  assert.equal(analysisCalls, 1, 'Switching explanation modes should not search the engine again');
  assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem('chesstutor_settings')).completeExplanation), true);
  // Stockfish may recommend h3 later, when Bg4 is already legal. Check the
  // real purpose; the backend regression separately proves move 12's future plan.
  assert.ok(await page.$eval('[data-testid="best-summary"] p', element => element.textContent.includes('Guards g4') && element.textContent.includes('knight on f3')));
  await page.click('.coach-details summary');
  const idea = teachingPosition.explanation.complete_evidence.find(item => item.label === 'h3 idea');
  assert.ok(idea);
  await click('Test h3 idea');
  await page.waitForFunction(() => document.body.textContent.includes('Variation Line'));
  assert.ok(await page.$eval('[data-testid="coach-panel"]', element => element.textContent.includes('Illustration') && element.textContent.includes('replies may vary')));
  assert.ok(await page.$eval('[data-testid="played-summary"] p', element => element.textContent.includes('Guards g4')));
  await page.click('[aria-label="Copy variation PGN"]');
  const branch = new Chess();
  branch.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(branch.history(), [...original.history().slice(0, teachingPosition.ply - 1), ...idea.line]);
  await mode(false);
  assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), 'Controls g4.');
  await mode(true);
  assert.ok(await page.$eval('[data-testid="played-summary"] p', element => element.textContent.includes('Guards g4')));
  await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.includes('Return to Game')).click());
  await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, teachingPosition.ply);
  await page.click('.coach-details summary');
  await click('Explore this line');
  await page.waitForFunction(() => document.body.textContent.includes('Variation Line'));
  assert.ok(await page.$eval('[data-testid="played-summary"] p', element => element.textContent.includes('Guards g4')));
  await page.click('[title="Next Move (Right Arrow)"]');
  assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(teachingPosition.explanation.best_steps[1].complete_text, teachingPosition.color === 'white' ? 'black' : 'white'));
  await page.reload({ waitUntil: 'networkidle0' });
  await page.click('[title="Engine Settings"]');
  await page.waitForSelector('[aria-label="Complete explanation"]');
  assert.equal(await page.$eval('[aria-label="Complete explanation"]', input => input.checked), true);
  assert.deepEqual(errors, []);
  console.log('PASS: default short mode, persistent checkbox, instant switching without analysis calls, verified Bg4 purpose, legal illustration PGN, complete engine-line steps, fixed controls.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/complete-explanation-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
