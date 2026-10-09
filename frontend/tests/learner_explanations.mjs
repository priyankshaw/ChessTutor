import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';
import { explanationForSide, explanationInWords } from '../src/utils/explanationText.js';

const profile = JSON.parse(fs.readFileSync('../artifacts/learner_profile_audit.json', 'utf8').replace(/^\uFEFF/, '')).games;
const fixtures = [{ id: 'supplied', pgn: fs.readFileSync('../backend/tests/data/stockfish_1800_long_review.pgn', 'utf8') }, ...profile];
assert.equal(fixtures.length, 7);
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox'] });
const errors = [];
let activePage;

async function openReview(fixture, width, complete) {
  const verified = fs.readFileSync(`../artifacts/learner_${fixture.id}_verified.json`, 'utf8');
  const page = await browser.newPage();
  activePage = page;
  page.on('pageerror', error => errors.push(error.message));
  await page.setViewport({ width, height: 1000 });
  await page.evaluateOnNewDocument(full => {
    localStorage.setItem('chesstutor_settings', JSON.stringify({ depth: 16, soundEnabled: false, completeExplanation: full, usePieceNames: full }));
    window.copiedPgn = '';
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: async text => { window.copiedPgn = text; } } });
  }, complete);
  await page.setRequestInterception(true);
  page.on('request', request => request.url().endsWith('/api/analyze')
    ? request.respond({ status: 200, contentType: 'application/json', body: verified }) : request.continue());
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  if (width <= 700) await page.click('[aria-label="More options"]');
  await page.click('[title="Import game"]');
  await page.waitForSelector('textarea');
  await page.focus('textarea');
  await page.keyboard.sendCharacter(fixture.pgn);
  await page.waitForFunction(() => [...document.querySelectorAll('button')].some(button => button.textContent.trim() === 'Analyze Game' && !button.disabled));
  await clickLabel(page, 'Analyze Game');
  if (width <= 700) {
    await page.waitForSelector('[data-testid="start-mobile-review"]');
    await page.click('[data-testid="start-mobile-review"]');
    await page.click('[aria-label="More options"]');
  } else {
    await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
    await clickLabel(page, 'Coach');
  }
  await page.$eval('[title="First Move (Up Arrow)"]', button => button.click());
  await page.waitForFunction(() => !document.querySelector('[data-testid="coach-panel"]').dataset.ply);
  await page.waitForFunction(() => document.querySelector('.workspace-layout').getAnimations().every(animation => animation.playState !== 'running'));
  return { page, game: JSON.parse(verified) };
}

const clickLabel = (page, label) => page.evaluate(text => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === text).click(), label);
const waitPly = (page, ply) => page.waitForFunction(expected => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(expected), {}, ply);
async function selectPly(page, ply) {
  if (await page.$('.mobile-app-header')) await page.click('[aria-label="More options"]');
  await page.$eval('[title="First Move (Up Arrow)"]', button => button.click());
  for (let index = 0; index < ply; index++) await page.$eval('[title="Next Move (Right Arrow)"]', button => button.click());
  await waitPly(page, ply);
}

try {
  let visits = 0;
  for (const width of [1440, 390]) {
    const complete = width === 1440;
    for (const fixture of fixtures) {
      const { page, game } = await openReview(fixture, width, complete);
      let geometry;
      for (const position of game.positions) {
        await page.$eval('[title="Next Move (Right Arrow)"]', button => button.click());
        await waitPly(page, position.ply);
        const side = position.color === 'white' ? 'White' : 'Black';
        const summary = await page.$eval('[data-testid="played-summary"]', element => element.textContent);
        if (width <= 700) assert.equal(await page.$eval('[data-testid="coach-panel"]', element => element.getAttribute('aria-label')), `${side}'s move coach`);
        else assert.ok(summary.startsWith(`${side}'s move`));
        assert.ok(!/\byour\b|Engine reply:/i.test(summary), summary);
        const field = complete ? 'complete_why_played' : 'why_played';
        assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(explanationInWords(position.explanation[field], complete), position.color));
        const current = await page.evaluate(() => {
          const card = document.querySelector('[data-testid="coach-panel"]').getBoundingClientRect();
          const next = document.querySelector('[title="Next Move (Right Arrow)"]').getBoundingClientRect();
          return { height: card.height, nextX: next.x, nextY: next.y + scrollY, overflow: document.documentElement.scrollWidth > innerWidth + 1 };
        });
        geometry ??= current;
        assert.equal(current.height, geometry.height, `${fixture.id} ${position.ply}: card height changed`);
        assert.ok(Math.abs(current.nextY - geometry.nextY) < 1, `${fixture.id} ${position.ply}: next button shifted`);
        assert.equal(current.nextX, geometry.nextX);
        assert.ok(!current.overflow);
        if (position.best_move.san !== position.san) {
          const best = await page.$eval('[data-testid="best-summary"]', element => element.textContent);
          assert.ok(best.includes(`Better for ${side}:`) && best.includes('From the position before'));
        }
        visits++;
      }
      await page.close();
      console.log(`PASS: ${fixture.id}, ${game.positions.length} plies, ${width}px, ${complete ? 'complete / piece names' : 'short / SAN'}.`);
    }
  }

  const { page, game } = await openReview(fixtures[0], 1440, true);
  await selectPly(page, 18);
  const castle = await page.$eval('[data-testid="played-summary"] p', element => element.textContent);
  assert.ok(castle.includes('Castles') && !/blocked|undeveloped/.test(castle));
  if (game.positions[17].best_move.san === 'Bxc3+') {
    assert.ok(await page.$eval('[data-testid="best-summary"] p', element => element.textContent.includes('doubled pawns on c3 and c4')));
  } else if (game.positions[17].best_move.san === 'Bg4') {
    assert.ok(await page.$eval('[data-testid="best-summary"] p', element => element.textContent.includes('Pins the knight on f3 to the queen on d1')));
  }
  await new Promise(resolve => setTimeout(resolve, 400));
  await page.screenshot({ path: '../artifacts/learner-castling-fixed.png', fullPage: true });
  await selectPly(page, 33);
  assert.ok(await page.$eval('[data-testid="played-summary"] p', element => element.textContent.includes('pawn on c4') && element.textContent.includes('knight on b6')));
  const queenChoice = game.positions[32].best_move.san;
  if (['Qb2', 'Qb3'].includes(queenChoice)) {
    const better = await page.$eval('[data-testid="best-summary"] p', element => element.textContent);
    assert.ok(better.includes('recovers a pawn') && better.includes('rook on a8'));
    assert.equal(better.includes('hits the queen'), queenChoice === 'Qb2');
    assert.ok(better.includes('knight takes c4') && better.includes('capturing on b7 with the queen'));
    await page.click('.coach-details summary');
    await clickLabel(page, 'Test the pawn trade');
    await page.waitForFunction(() => document.body.textContent.includes('Variation Line'));
    await page.click('[aria-label="Copy variation PGN"]');
    const variation = new Chess();
    variation.loadPgn(await page.evaluate(() => window.copiedPgn));
    const original = new Chess();
    original.loadPgn(fixtures[0].pgn);
    assert.deepEqual(variation.history().slice(0, 32), original.history().slice(0, 32));
    assert.deepEqual(variation.history().slice(-3), [queenChoice, 'Nxc4', 'Qxb7']);
    assert.equal(variation.get('b7').type, 'q');
    assert.equal(variation.get('c4').type, 'n');
    await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.includes('Return to Game')).click());
    await waitPly(page, 33);
  }
  await new Promise(resolve => setTimeout(resolve, 400));
  await page.screenshot({ path: '../artifacts/learner-queen-trade-fixed.png', fullPage: true });
  await page.setViewport({ width: 320, height: 844 });
  await selectPly(page, 33);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  await new Promise(resolve => setTimeout(resolve, 400));
  await page.screenshot({ path: '../artifacts/learner-mobile-fixed.png', fullPage: true });
  await page.click('[aria-label="More options"]');
  await page.click('[role="dialog"] [aria-label="Copy PGN"]');
  const copied = new Chess();
  copied.loadPgn(await page.evaluate(() => window.copiedPgn));
  const original = new Chess();
  original.loadPgn(fixtures[0].pgn);
  assert.deepEqual(copied.history(), original.history());
  assert.ok(copied.isCheckmate());
  assert.deepEqual(errors, []);
  console.log(`PASS: ${visits} move visits; correct actors, fixed panels/buttons, desktop/mobile, legal pawn-trade variation, original PGN preserved.`);
} catch (error) {
  if (activePage && !activePage.isClosed()) await activePage.screenshot({ path: '../artifacts/learner-explanations-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
