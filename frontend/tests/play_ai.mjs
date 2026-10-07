import './artifacts.mjs';
// Run against the rebuilt backend: AI_TEST_URL=http://127.0.0.1:8001 node tests/play_ai.mjs
import assert from 'node:assert/strict';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';

const url = process.env.AI_TEST_URL || 'http://127.0.0.1:8000';
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true, args: ['--no-sandbox'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 1050 });
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const click = async text => {
  await page.evaluate(label => {
    const button = [...document.querySelectorAll('button')].find(el => el.textContent.trim() === label);
    if (!button || button.disabled) throw new Error(`Button unavailable: ${label}`);
    button.click();
  }, text);
};
const move = async (from, to) => {
  await page.click(`[data-square="${from}"]`);
  await page.click(`[data-square="${to}"]`);
};
const status = text => page.waitForFunction(value => document.querySelector('[data-testid="ai-status"]')?.textContent.includes(value), {}, text);
const moveCount = async () => page.$$eval('[data-testid="ai-moves"] div span:not(:first-child)', spans => spans.filter(span => span.textContent).length);

try {
  await page.goto(url, { waitUntil: 'networkidle0' });
  await page.click('[data-testid="ai-entry"]');
  await page.waitForSelector('[data-testid="ai-play"]');
  assert.equal(await page.$$eval('select[aria-label="Opponent strength"] option', options => options.length), 5);
  await page.select('select[aria-label="Think time per move"]', '1');
  await click('Start game');
  await move('e2', 'e5');
  assert.equal(await moveCount(), 0, 'Illegal human move rejected');
  await move('e2', 'e4');
  await status('Stockfish is thinking');
  await move('d7', 'd5');
  await page.click('[aria-label="Go back"]');
  await page.waitForSelector('.welcome-panel');
  await page.waitForFunction(() => document.querySelector('[data-testid="ai-status"]')?.textContent.includes('Your move'));
  await page.click('[aria-label="Go forward"]');
  await status('Your move');
  assert.equal(await moveCount(), 2, 'Pending Stockfish reply survives Back/Forward without losing the game');
  await click('Undo turn');
  assert.equal(await moveCount(), 0);
  await page.select('select[aria-label="Play as"]', 'black');
  await page.select('select[aria-label="Opponent strength"]', 'max');
  await click('Start new game');
  await status('Your move');
  assert.equal(await moveCount(), 1, 'AI opens when player chooses Black');
  assert.match(await page.$eval('[data-testid="ai-play"]', el => el.textContent), /Rank #1/);
  await new Promise(resolve => setTimeout(resolve, 300));
  await page.screenshot({ path: '../artifacts/ai-play.png', fullPage: true });
  await click('Resign');
  await status('You resigned. 1-0');

  // Delay replies to exercise undo/new-game races without relying on engine timing.
  await page.setRequestInterception(true);
  let mode = 'delay';
  let scripted = ['a7a5', 'a5a4', 'a4a3', 'a3b2', 'b2a1q'];
  page.on('request', async request => {
    if (!request.url().endsWith('/api/play/move')) return request.continue();
    const data = JSON.parse(request.postData());
    if (mode === 'error') return request.respond({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Test engine unavailable' }) });
    const game = new Chess();
    data.moves.forEach(uci => game.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] }));
    const before = game.fen();
    const uci = mode === 'promotion' ? scripted[Math.floor(data.moves.length / 2)] : game.moves({ verbose: true }).map(m => `${m.from}${m.to}${m.promotion || ''}`)[0];
    const played = game.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] });
    if (mode === 'delay') await new Promise(resolve => setTimeout(resolve, 700));
    try {
      await request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify({ move_uci: uci, san: played.san, fen_before: before, fen_after: game.fen() }) });
    } catch { /* Aborted requests are expected in race tests. */ }
  });
  await page.select('select[aria-label="Play as"]', 'white');
  await click('Start new game');
  await move('e2', 'e4');
  await status('Stockfish is thinking');
  await click('Undo turn');
  await new Promise(resolve => setTimeout(resolve, 900));
  assert.equal(await moveCount(), 0, 'Old reply ignored after undo');
  await move('e2', 'e4');
  await status('Stockfish is thinking');
  await click('Start new game');
  await new Promise(resolve => setTimeout(resolve, 900));
  assert.equal(await moveCount(), 0, 'Old reply ignored after restart');

  mode = 'error';
  await move('e2', 'e4');
  await page.waitForSelector('[role="alert"]');
  mode = 'reply';
  await click('Retry engine');
  await status('Your move');
  assert.equal(await moveCount(), 2, 'Engine retry preserves position');

  mode = 'promotion';
  await click('Start new game');
  for (const [from, to] of [['h2', 'h4'], ['h4', 'h5'], ['h5', 'h6'], ['h6', 'g7']]) {
    await move(from, to);
    await status('Your move');
  }
  await move('g7', 'h8');
  await page.waitForSelector('[aria-label="Choose promotion"]');
  assert.equal(await page.$$eval('[aria-label="Choose promotion"] button', buttons => buttons.length), 5);
  await click('Knight');
  await status('Your move');
  assert.match(await page.$eval('[data-testid="ai-moves"]', el => el.textContent), /gxh8=N/);
  await click('Resign');
  const reviewRequest = page.waitForRequest(request => request.url().endsWith('/api/analyze'));
  await click('Review game');
  const exported = JSON.parse((await reviewRequest).postData()).pgn;
  assert.match(exported, /gxh8=N/);
  assert.match(exported, /\[Result "0-1"\]/);
  await page.waitForFunction(() => document.querySelector('.ai-workspace')?.hidden);
  assert.deepEqual(errors, []);
  console.log('PASS: live replies, five levels, Black opening, maximum rank, illegal moves, undo/restart races, retry, underpromotion, PGN review.');
} finally {
  await browser.close();
}
