import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { explanationForSide } from '../src/utils/explanationText.js';

const pgn = fs.readFileSync('../backend/tests/data/stockfish_1800_review.pgn', 'utf8');
const verified = fs.readFileSync('../artifacts/teaching_verified.json', 'utf8');
const game = JSON.parse(verified);
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox'] });
const page = await browser.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.setRequestInterception(true);
page.on('request', request => request.url().endsWith('/api/analyze')
  ? request.respond({ status: 200, contentType: 'application/json', body: verified }) : request.continue());
const click = async text => page.evaluate(label => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === label).click(), text);
const measure = () => page.evaluate(() => {
  const panel = document.querySelector('[data-testid="coach-panel"]').getBoundingClientRect();
  const list = document.querySelector('[data-testid="move-list"]').getBoundingClientRect();
  const next = document.querySelector('[title="Next Move (Right Arrow)"]').getBoundingClientRect();
  return { height: panel.height, panelTop: panel.top, listTop: list.top, nextX: next.x + next.width / 2, nextY: next.y + next.height / 2, scrollY };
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
  for (const complete of [false, true]) {
    await page.click('[title="Engine Settings"]');
    await page.waitForSelector('[aria-label="Complete explanation"]');
    if (await page.$eval('[aria-label="Complete explanation"]', input => input.checked) !== complete) await page.click('[aria-label="Complete explanation"]');
    await click('Save & Done');
  for (const [width, height] of [[1440, 1000], [390, 844], [320, 740]]) {
    await page.setViewport({ width, height });
    if (width <= 700) await page.click('[aria-label="More options"]');
    await page.$eval('[title="First Move (Up Arrow)"]', button => button.click());
    await page.waitForFunction(() => !document.querySelector('[data-testid="coach-panel"]').dataset.ply);
    await page.$eval('[title="Next Move (Right Arrow)"]', button => button.scrollIntoView({ block: 'center' }));
    await page.waitForFunction(() => document.querySelector('.workspace-layout').getAnimations().every(animation => animation.playState !== 'running'));
    const anchor = await measure();
    for (const position of game.positions) {
      // Repeated clicks use the SAME pointer coordinates for the entire game.
      await page.mouse.click(anchor.nextX, anchor.nextY);
      await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, position.ply);
      const geometry = await measure();
      assert.deepEqual(geometry, anchor, `Layout moved at ${position.move_number} ${position.san}, width ${width}`);
      assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(complete ? position.explanation.complete_why_played : position.explanation.why_played, position.color));
      if (position.explanation.teaching.evidence.some(fact => fact.startsWith('Stockfish already finds forced mate against you before this move'))) {
        assert.ok(await page.$eval('[data-testid="position-context"]', element => element.textContent.includes('remaining options')));
      }
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    }
  }
  }
  await page.setViewport({ width: 1440, height: 1000 });
  await page.$eval('[title="First Move (Up Arrow)"]', button => button.click());
  await page.waitForFunction(() => !document.querySelector('[data-testid="coach-panel"]').dataset.ply);
  for (let ply = 1; ply <= 20; ply++) {
    await page.$eval('[title="Next Move (Right Arrow)"]', button => button.click());
    await page.waitForFunction(expected => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(expected), {}, ply);
  }
  assert.ok(await page.$eval('[data-testid="coach-panel"]', element => element.textContent.includes('with check') && !element.textContent.includes('Blunder')));
  const anchor = await measure();
  await page.click('.coach-details summary');
  assert.deepEqual(await measure(), anchor, 'Expanded lesson moved controls');
  await page.evaluate(() => {
    document.querySelector('[data-testid="played-summary"] p').textContent += ' Longer explanation with more supporting context.'.repeat(100);
  });
  assert.deepEqual(await measure(), anchor, 'Long explanation moved controls');
  assert.ok(await page.$eval('.coach-body', element => element.scrollHeight > element.clientHeight));
  await page.$eval('.coach-body', element => { element.scrollTop = element.scrollHeight; });
  await page.$eval('[title="Next Move (Right Arrow)"]', button => button.click());
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '21');
  assert.equal(await page.$eval('.coach-body', element => element.scrollTop), 0);
  assert.deepEqual(await measure(), anchor, 'Next move after scrolling moved controls');
  await page.screenshot({ path: '../artifacts/feedback-stable.png', fullPage: true });
  assert.deepEqual(errors, []);
  console.log('PASS: all 96 plies in both modes at desktop and two mobile sizes; same forward-button coordinates, fixed coach height, expanded/long explanations scroll internally.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/feedback-stability-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
