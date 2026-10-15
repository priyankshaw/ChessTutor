import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';
import { explanationForSide, explanationInWords } from '../src/utils/explanationText.js';

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true, args: ['--no-sandbox', '--disable-extensions'],
});
const clickText = (page, label) => page.evaluate(text => [...document.querySelectorAll('button')]
  .find(button => button.textContent.trim() === text).click(), label);
const errors = [];
let visits = 0;
try {
  for (const [width, complete] of [[1440, false], [390, true]]) {
    for (let number = 1; number <= 11; number++) {
      const response = fs.readFileSync(`../artifacts/${process.env.AUDIT_PREFIX || 'supplied_fixed'}_${number}.json`, 'utf8');
      const game = JSON.parse(response);
      const chess = new Chess(game.positions[0].fen_before);
      for (const [name, value] of Object.entries(game.headers)) chess.setHeader(name, value);
      for (const position of game.positions) chess.move(position.san);
      const page = await browser.newPage();
      page.on('pageerror', error => errors.push(error.message));
      await page.setViewport({ width, height: width <= 700 ? 844 : 1000 });
      await page.evaluateOnNewDocument(full => localStorage.setItem('chesstutor_settings', JSON.stringify({
        depth: 16, soundEnabled: false, completeExplanation: full, usePieceNames: full,
      })), complete);
      await page.setRequestInterception(true);
      const moveRequests = [];
      page.on('request', request => {
        if (request.url().endsWith('/api/analyze')) {
          return request.respond({ status: 200, contentType: 'application/json', body: response });
        }
        if (request.url().endsWith('/api/evaluate-move')) moveRequests.push(JSON.parse(request.postData()));
        return request.continue();
      });
      await page.goto(process.env.TEST_URL || 'http://127.0.0.1:8001', { waitUntil: 'networkidle0' });
      if (width <= 700) await page.click('[aria-label="More options"]');
      await page.click('[title="Import game"]');
      await page.waitForSelector('textarea');
      await page.type('textarea', chess.pgn());
      await clickText(page, 'Analyze Game');
      if (width <= 700) {
        await page.waitForSelector('[data-testid="start-mobile-review"]');
        await page.click('[data-testid="start-mobile-review"]');
      } else {
        await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
        assert.ok(await page.evaluate(() => document.body.textContent.includes('Accuracy estimate')));
        await clickText(page, 'Coach');
      }
      for (const [index, position] of game.positions.entries()) {
        await page.$eval(`[data-testid="move-list"] [data-index="${index}"]`, button => button.click());
        await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, position.ply);
        const expected = explanationForSide(explanationInWords(
          position.explanation[complete ? 'complete_why_played' : 'why_played'], complete), position.color);
        assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), expected);
        const badge = await page.$eval(width <= 700 ? '.mobile-coach-title strong' : '.coach-badge', element => element.textContent);
        const gradeName = position.classification.name.toLowerCase().replace(/ move$/, '');
        assert.ok(badge.toLowerCase().includes(gradeName), `${number}/${position.ply}: missing ${gradeName} badge`);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
        visits++;
        if (game.reference_labels[index] === 'brilliant') {
          assert.equal(position.classification.classification, 'brilliant');
          if (width === 1440) await page.screenshot({ path: `../artifacts/supplied-brilliant-${number}.png` });
        }
        if (number === 2 && position.ply === 41) {
          assert.equal(position.classification.classification, 'blunder');
          assert.ok(expected.includes('rook for a bishop') || expected.includes("forking White's queen"));
          await page.screenshot({ path: `../artifacts/supplied-feedback-${width}.png` });
        }
      }
      if (number === 2 && width === 1440) {
        await page.$eval('[data-testid="move-list"] [data-index="40"]', button => button.click());
        const play = async (from, to) => {
          const result = page.waitForResponse(reply => reply.url().endsWith('/api/evaluate-move'));
          await page.$eval(`[data-square="${from}"]`, square => square.click());
          await page.$eval(`[data-square="${to}"]`, square => square.click());
          const reply = await result;
          assert.equal(reply.status(), 200);
          return reply.json();
        };
        const first = await play('h7', 'h6');
        assert.equal(moveRequests[0].player_elo, 958);
        assert.equal(moveRequests[0].depth, 16);
        assert.equal(moveRequests[0].prev_was_opponent_error, true);
        assert.deepEqual(moveRequests[0].history_san, game.positions.slice(0, 41).map(position => position.san));
        await play('h2', 'h3');
        assert.equal(moveRequests[1].player_elo, 953);
        assert.equal(moveRequests[1].depth, 16);
        assert.equal(moveRequests[1].prev_was_opponent_error, ['mistake', 'miss', 'blunder'].includes(first.classification.classification));
        assert.equal(moveRequests[1].history_san.at(-1), 'h6');
        console.log('PASS: variation requests preserve rating, depth, history and opponent-error context');
      }
      await page.close();
      console.log(`PASS: game ${number}, ${game.positions.length} plies, ${width}px, ${complete ? 'complete' : 'short'}`);
    }
  }
  assert.deepEqual(errors, []);
  console.log(`PASS: ${visits} browser move visits`);
} finally {
  await browser.close();
}
