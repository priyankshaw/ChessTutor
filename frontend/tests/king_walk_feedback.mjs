import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';

const game = new Chess();
game.loadPgn(fs.readFileSync('../backend/tests/data/king_walk_review.pgn', 'utf8'));
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true, args: ['--no-sandbox', '--disable-extensions'],
});
const responses = [];
const errors = [];
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(30000);
  page.on('pageerror', error => errors.push(error.message));
  await page.setViewport({ width: 1440, height: 1000 });
  await page.evaluateOnNewDocument(() => localStorage.setItem('chesstutor_settings', JSON.stringify({
    depth: 18, soundEnabled: false, completeExplanation: true,
  })));
  await page.goto(process.env.TEST_URL || 'http://127.0.0.1:8002', { waitUntil: 'networkidle0' });
  await page.click('[title="Start Live Board & Free Play"]');
  for (const [index, move] of game.history({ verbose: true }).entries()) {
    const response = page.waitForResponse(reply => reply.url().endsWith('/api/evaluate-move'));
    await page.$eval(`[data-square="${move.from}"]`, square => square.click());
    await page.$eval(`[data-square="${move.to}"]`, square => square.click());
    const reply = await response;
    assert.equal(reply.status(), 200);
    const data = await reply.json();
    assert.equal(data.san, move.san);
    const payload = JSON.parse(reply.request().postData());
    assert.equal(payload.history_san.length, index);
    responses.push(data);
    await page.waitForFunction(name => document.querySelector('.coach-badge')?.textContent.includes(name), {}, data.classification.name.replace(' Move', ''));
  }
  assert.equal(responses[13].classification.classification, 'blunder');
  assert.equal(responses[16].classification.classification, 'mistake');
  assert.equal(responses[19].classification.classification, 'blunder');
  assert.equal(responses[20].classification.classification, 'best');
  assert.deepEqual(responses.filter(position => position.classification.classification === 'blunder').map(position => position.san), ['Ke7', 'Kd6']);
  assert.match(responses[13].explanation.why_played, /Qe2\+.*castling rights/);
  assert.match(responses[19].explanation.why_played, /Bf4#.*checkmate/);
  await page.screenshot({ path: '../artifacts/king_walk_live_final.png' });
  await page.$eval('[data-testid="move-list"] [data-index="13"]', button => button.click());
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]')?.dataset.ply === '14');
  assert.match(await page.$eval('[data-testid="played-summary"]', element => element.textContent), /castling rights/);
  await page.screenshot({ path: '../artifacts/king_walk_king_safety.png' });
  fs.writeFileSync('../artifacts/king_walk_live.json', JSON.stringify(responses, null, 2));
  assert.deepEqual(errors, []);
  console.log('PASS: 21 live board moves, exactly two justified Blunders, stable bishop-check Mistake, king-safety feedback, multiple mating moves remain Best.');
} finally {
  await browser.close();
}
