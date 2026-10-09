import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';
import { explanationForSide, explanationInWords, moveInWords } from '../src/utils/explanationText.js';

const pgn = fs.readFileSync('../backend/tests/data/ragozin_beginner_review.pgn', 'utf8');
const verified = fs.readFileSync('../artifacts/ragozin_verified.json', 'utf8');
const game = JSON.parse(verified);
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
const click = text => page.evaluate(label => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === label).click(), text);
const settings = async (complete, names) => {
  await page.click('[title="Engine Settings"]');
  await page.waitForSelector('[aria-label="Use piece names"]');
  for (const [label, checked] of [['Complete explanation', complete], ['Use piece names', names]]) {
    const selector = `[aria-label="${label}"]`;
    if (await page.$eval(selector, input => input.checked) !== checked) await page.click(selector);
    assert.equal(await page.$eval(selector, input => input.checked), checked);
  }
  await click('Save & Done');
};
const geometry = () => page.evaluate(() => {
  const panel = document.querySelector('[data-testid="coach-panel"]').getBoundingClientRect();
  const button = document.querySelector('[title="Next Move (Right Arrow)"]').getBoundingClientRect();
  return { height: panel.height, top: panel.top, x: button.x + button.width / 2, y: button.y + button.height / 2, scrollY };
});
try {
  await page.setViewport({ width: 1440, height: 1000 });
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await page.click('[title="Engine Settings"]');
  await page.waitForSelector('[aria-label="Use piece names"]');
  assert.equal(await page.$eval('[aria-label="Use piece names"]', input => input.checked), false, 'Old saved preferences must default to notation');
  await click('Save & Done');
  await page.click('[title="Import game"]');
  await page.waitForSelector('textarea');
  await page.focus('textarea');
  await page.keyboard.sendCharacter(pgn);
  await page.waitForFunction(() => [...document.querySelectorAll('button')].some(button => button.textContent.trim() === 'Analyze Game' && !button.disabled));
  await click('Analyze Game');
  await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
  await click('Coach');
  for (const complete of [false, true]) for (const names of [false, true]) {
    await settings(complete, names);
    for (const [width, height] of [[1440, 1000], [390, 844], [320, 740]]) {
      await page.setViewport({ width, height });
      if (width <= 700) await page.click('[aria-label="More options"]');
      await page.$eval('[title="First Move (Up Arrow)"]', button => button.click());
      await page.waitForFunction(() => !document.querySelector('[data-testid="coach-panel"]').dataset.ply);
      await page.$eval('[title="Next Move (Right Arrow)"]', button => button.scrollIntoView({ block: 'center' }));
      await page.waitForFunction(() => document.querySelector('.workspace-layout').getAnimations().every(animation => animation.playState !== 'running'));
      const anchor = await geometry();
      for (const position of game.positions) {
        await page.mouse.click(anchor.x, anchor.y);
        await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, position.ply);
        assert.deepEqual(await geometry(), anchor, `Layout moved at ${position.san}, ${width}, names ${names}`);
        assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(explanationInWords(position.explanation[complete ? 'complete_why_played' : 'why_played'], names), position.color));
        if (position.best_move.san !== position.san) {
          assert.equal(await page.$eval('[data-testid="best-summary"] p', element => element.textContent), explanationForSide(explanationInWords(position.explanation[complete ? 'complete_why_best' : 'why_best'], names), position.color));
          assert.equal(await page.$eval('[data-testid="best-summary"] strong', element => element.textContent), `${width <= 700 ? 'Best: ' : ''}${names ? moveInWords(position.best_move.san) : position.best_move.san}`);
        }
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      }
    }
  }
  assert.equal(analysisCalls, 1, 'Wording changes must not repeat engine analysis');
  assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem('chesstutor_settings')).usePieceNames), true);
  await page.setViewport({ width: 1440, height: 1000 });
  await page.click('[aria-label="Copy PGN"]');
  const copied = new Chess();
  copied.loadPgn(await page.evaluate(() => window.copiedPgn));
  const original = new Chess();
  original.loadPgn(pgn);
  assert.deepEqual(copied.history(), original.history());
  assert.equal(copied.getHeaders().Result, '0-1');
  assert.ok(copied.isCheckmate());
  await page.setViewport({ width: 1440, height: 1000 });
  await page.evaluate(() => {
    const row = [...document.querySelectorAll('[data-testid="move-list"] .grid')].find(item => item.querySelector('span')?.textContent.trim() === '7.');
    row.querySelectorAll('button')[1].click();
  });
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '14');
  const recapture = await page.$eval('[data-testid="played-summary"]', element => element.textContent);
  assert.ok(recapture.includes("Black's move") && recapture.includes('White can chase') && !recapture.includes('Engine reply') && !recapture.includes('bishop to d2'));
  const better = await page.$eval('[data-testid="best-summary"]', element => element.textContent);
  assert.ok(better.includes('Better for Black:') && better.includes('before 7…Nxd5') && better.includes('c4 and e4') && better.includes("Black's knight stays on f6 to defend h7"));
  await page.click('.coach-details summary');
  assert.equal(await page.$eval('[data-testid="recorded-reply"]', element => element.textContent), 'In the game, White played Bishop to d3.');
  assert.match(await page.$eval('[data-testid="suggested-reply"]', element => element.textContent), /^Possible White reply/);
  await page.screenshot({ path: '../artifacts/black-recapture-viewpoint.png', fullPage: true });
  await click('Explore this line');
  await page.waitForFunction(() => document.body.textContent.includes('Variation Line'));
  await page.click('[aria-label="Copy variation PGN"]');
  const alternative = new Chess();
  alternative.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(alternative.history().slice(0, 13), original.history().slice(0, 13));
  assert.equal(alternative.history()[13], 'exd5', 'Alternative must replace Black 7, not follow the played Nxd5');
  await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.includes('Return to Game')).click());
  await page.$eval('[title="Last Move (Down Arrow)"]', button => button.click());
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '32');
  await page.click('[title="Previous Move (Left Arrow)"]');
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '31');
  assert.ok(await page.$eval('[data-testid="best-summary"] p', element => element.textContent.includes('rook on a1') && !element.textContent.includes('Qe1') && !element.textContent.includes('Rxe1')));
  await page.screenshot({ path: '../artifacts/beginner-mate-defence.png', fullPage: true });
  await page.click('.coach-details summary');
  await click('Test the countercapture');
  await page.waitForFunction(() => document.body.textContent.includes('Variation Line'));
  await page.click('[aria-label="Copy variation PGN"]');
  const branch = new Chess();
  branch.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(branch.history().slice(-3), game.positions[30].explanation.teaching.comparison_line);
  assert.equal(branch.get('e1').type, 'r');
  await page.reload({ waitUntil: 'networkidle0' });
  await page.click('[title="Engine Settings"]');
  await page.waitForSelector('[aria-label="Use piece names"]');
  assert.equal(await page.$eval('[aria-label="Use piece names"]', input => input.checked), true);
  await page.screenshot({ path: '../artifacts/beginner-settings.png', fullPage: true });
  assert.deepEqual(errors, []);
  console.log('PASS: all 32 plies in four wording modes at desktop and two mobile sizes; saved piece-name preference, instant switching, fixed controls, mate defence, SAN PGN and legal variation preserved.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/beginner-explanations-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
