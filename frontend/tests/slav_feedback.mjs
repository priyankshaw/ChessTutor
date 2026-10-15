import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { explanationForSide, explanationInWords } from '../src/utils/explanationText.js';

// Generate the response with tools.audit_game_feedback before running this test.
const pgn = fs.readFileSync('../backend/tests/data/slav_time_win_review.pgn', 'utf8');
const response = fs.readFileSync('../artifacts/slav_verified.json', 'utf8');
const game = JSON.parse(response);
assert.equal(game.positions.length, 63);
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true, args: ['--no-sandbox', '--disable-extensions'],
});
const clickText = (page, text) => page.evaluate(label => [...document.querySelectorAll('button')]
  .find(button => button.textContent.trim() === label).click(), text);
const errors = [];
let activePage;
try {
  for (const [width, complete] of [[320, false], [390, true], [1440, true]]) {
    const mobile = width <= 700;
    const page = await browser.newPage();
    activePage = page;
    page.on('pageerror', error => errors.push(error.message));
    await page.setViewport({ width, height: mobile ? 844 : 1000 });
    await page.evaluateOnNewDocument(full => localStorage.setItem('chesstutor_settings', JSON.stringify({
      depth: 16, soundEnabled: false, completeExplanation: full, usePieceNames: full,
    })), complete);
    await page.setRequestInterception(true);
    page.on('request', request => request.url().endsWith('/api/analyze')
      ? request.respond({ status: 200, contentType: 'application/json', body: response }) : request.continue());
    await page.goto(process.env.TEST_URL || 'http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
    if (mobile) await page.click('[aria-label="More options"]');
    await page.click('[title="Import game"]');
    await page.waitForSelector('textarea');
    await page.focus('textarea');
    await page.keyboard.sendCharacter(pgn);
    await page.waitForFunction(() => [...document.querySelectorAll('button')]
      .some(button => button.textContent.trim() === 'Analyze Game' && !button.disabled));
    await clickText(page, 'Analyze Game');
    if (mobile) {
      await page.waitForSelector('[data-testid="start-mobile-review"]');
      await page.click('[data-testid="start-mobile-review"]');
    } else {
      await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
      await clickText(page, 'Coach');
    }
    await page.waitForFunction(() => document.querySelector('.workspace-layout').getAnimations()
      .every(animation => animation.playState !== 'running'));
    let anchor;
    for (const [index, position] of game.positions.entries()) {
      await page.$eval(`[data-testid="move-list"] [data-index="${index}"]`, button => button.click());
      await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, position.ply);
      const field = complete ? 'complete_why_played' : 'why_played';
      const expected = explanationForSide(explanationInWords(position.explanation[field], complete), position.color);
      const text = await page.$eval('[data-testid="played-summary"] p', element => element.textContent);
      assert.equal(text, expected, `${position.ply}: move feedback lost its context`);
      assert.ok(!/\byour\b|Engine reply:|discourage.*would capture/i.test(text), text);
      if (position.ply === 51) {
        assert.ok(text.includes('passed a-pawn') && text.includes('promotion on a8'));
        assert.ok(!text.includes('bishop'));
      }
      if (position.ply === 10) {
        assert.ok(text.includes('doubled pawns on f6 and f7'));
        assert.ok(!text.includes('instead:') && !text.includes('Adds a defender'), 'Alternative repeated in the played card');
      }
      if (position.ply === 17) {
        assert.ok(text.includes('blocking') && text.includes('d5') && text.includes('equal trade'));
        assert.ok(!text.includes('under attack'), 'Safe pawn exchange presented as a safety problem');
      }
      const best = await page.$('[data-testid="best-summary"] p');
      if (best) assert.equal(await best.evaluate(element => element.textContent), explanationForSide(
        explanationInWords(position.explanation[complete ? 'complete_why_best' : 'why_best'], complete), position.color));
      const geometry = await page.evaluate(phone => {
        const coach = document.querySelector('[data-testid="coach-panel"]').getBoundingClientRect();
        const controls = document.querySelector(phone ? '.mobile-review-controls' : '[data-testid="move-controls"]').getBoundingClientRect();
        return { height: coach.height, controlsTop: controls.top + scrollY, overflow: document.documentElement.scrollWidth > innerWidth + 1 };
      }, mobile);
      anchor ??= geometry;
      assert.equal(geometry.height, anchor.height, `${position.ply}: feedback card changed height`);
      assert.ok(Math.abs(geometry.controlsTop - anchor.controlsTop) < 1, `${position.ply}: navigation shifted`);
      assert.equal(geometry.overflow, false);
    }
    await page.close();
    console.log(`PASS: all 63 plies and alternatives, ${width}px, ${complete ? 'complete / piece names' : 'short / SAN'}; stable card and navigation.`);
  }
  assert.deepEqual(errors, []);
} catch (error) {
  if (activePage && !activePage.isClosed()) await activePage.screenshot({ path: '../artifacts/slav-feedback-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
