import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';
import { explanationForSide, explanationInWords } from '../src/utils/explanationText.js';

const pgn = fs.readFileSync('../backend/tests/data/ragozin_beginner_review.pgn', 'utf8');
const response = fs.readFileSync('../artifacts/ragozin_verified.json', 'utf8');
let reviewResponse = response;
const game = JSON.parse(response);
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox', '--disable-extensions'] });
const page = await browser.newPage();
const errors = [];
let calls = 0;
page.on('pageerror', error => errors.push(error.message));
await page.evaluateOnNewDocument(() => {
  if (location.hostname !== '127.0.0.1') return;
  localStorage.setItem('chesstutor_settings', JSON.stringify({ depth: 16, soundEnabled: false }));
  localStorage.setItem('chesstutor_board_size', '380');
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: async text => { window.copiedPgn = text; } } });
});
await page.setRequestInterception(true);
page.on('request', request => {
  if (request.url().endsWith('/api/analyze')) { calls++; request.respond({ status: 200, contentType: 'application/json', body: reviewResponse }); }
  else if (request.url().endsWith('/api/games/chesscom/PriyankShaw8')) request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify({ games: [{ white: game.headers.White, black: game.headers.Black, time_class: 'rapid', result: game.headers.Result, pgn }] }) });
  else request.continue();
});
const clickText = text => page.evaluate(label => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === label)?.click(), text);
const options = () => page.click('[aria-label="More options"]');
// Keep delivered previews at phone dimensions while testing Retina viewports too.
const capturePreview = async path => {
  const viewport = page.viewport();
  await page.setViewport({ ...viewport, deviceScaleFactor: 1 });
  await page.screenshot({ path, fullPage: false });
  await page.setViewport(viewport);
};
const select = async index => {
  await page.$eval(`[data-testid="move-list"] [data-index="${index}"]`, button => button.click());
  await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, game.positions[index].ply);
};
const geometry = () => page.evaluate(() => {
  const board = document.querySelector('[data-testid="chess-board"]').getBoundingClientRect();
  const coach = document.querySelector('.mobile-coach').getBoundingClientRect();
  const footer = document.querySelector('.mobile-review-controls').getBoundingClientRect();
  const next = document.querySelector('.mobile-review-next').getBoundingClientRect();
  return { boardTop: board.top, boardWidth: board.width, coachHeight: coach.height, footerTop: footer.top, nextX: next.x, nextY: next.y, scrollY };
});
const arrows = () => page.$$eval('[data-testid="chess-board"] [data-arrow-kind]', groups => Object.fromEntries(groups.map(group => [group.dataset.arrowKind, {
  from: group.dataset.from, to: group.dataset.to,
  color: group.querySelector('line').getAttribute('stroke'),
  head: group.querySelector('polygon').getAttribute('fill'),
  dashed: group.querySelector('line').getAttribute('stroke-dasharray'),
  x: Number(group.querySelector('line').getAttribute('x1')),
  y: Number(group.querySelector('line').getAttribute('y1')),
}])));
try {
  await page.setViewport({ width: 1440, height: 1000, isMobile: true, hasTouch: true });
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await page.click('[title="Import game"]');
  await page.waitForSelector('.import-tabs');
  await page.evaluate(() => [...document.querySelectorAll('.import-tabs button')].find(button => button.textContent.includes('Chess.com')).click());
  await page.type('[aria-label="Player username"]', 'PriyankShaw8');
  await page.keyboard.press('Enter');
  await page.waitForSelector('.import-game button');
  await page.click('.import-game button');
  await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
  await clickText('Coach');
  await page.click('[title="First Move (Up Arrow)"]');
  await page.click('[title="Next Move (Right Arrow)"]');
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '1');
  await page.waitForFunction(() => {
    const pieces = [...document.querySelectorAll('[data-testid="chess-board"] .board-piece img')];
    return pieces.length > 0 && pieces.every(piece => piece.complete && piece.naturalWidth > 0);
  });
  const desktopGeometry = await page.$eval('.coach-card', card => ({ height: Math.round(card.getBoundingClientRect().height * 100) / 100, width: Math.round(card.getBoundingClientRect().width * 100) / 100 }));
  assert.equal(await page.$('[title="Auto Play / Pause (Space)"]'), null);
  await page.click('[aria-label="Next move"]');
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '2');
  await new Promise(resolve => setTimeout(resolve, 1800));
  assert.equal(await page.$eval('[data-testid="coach-panel"]', coach => coach.dataset.ply), '2', 'Chevron advances exactly one move without starting playback');
  await page.evaluate(() => document.activeElement.blur());
  await page.keyboard.press('Space');
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '3');

  for (const theme of ['green', 'wood', 'ocean']) {
    await select(0);
    const top = await arrows();
    assert.deepEqual(top, {}, 'Book moves show no arrows');
    await select(24);
    const samePiece = await arrows();
    assert.equal(samePiece.played.from, samePiece.best.from, 'Both queen moves start on the same square');
    assert.notEqual(samePiece.played.to, samePiece.best.to);
    assert.equal(samePiece.played.color, '#3b82f6', 'Played arrow stays blue even when the badge is red');
    await select(13);
    assert.equal((await arrows()).threat, undefined, 'A quiet defensive engine reply is not a threat');
    await select(25);
    const tactical = await arrows();
    assert.deepEqual(Object.keys(tactical), ['played', 'best', 'threat']);
    assert.deepEqual(Object.values(tactical).map(arrow => arrow.color), ['#3b82f6', '#81b64c', '#ef4444'], `Distinct role colors on ${theme}`);
    assert.ok(Object.values(tactical).every(arrow => arrow.head === arrow.color));
    assert.equal(tactical.threat.dashed, '8 6');
    const replyBoard = new Chess(game.positions[25].fen_after);
    assert.equal(replyBoard.move({ from: tactical.threat.from, to: tactical.threat.to }).san, 'Bxh7+', 'Red arrow is a legal tactical reply after the played move');
    await page.keyboard.press('f');
    const flipped = await arrows();
    assert.equal(flipped.threat.x, 800 - tactical.threat.x);
    assert.equal(flipped.threat.y, 800 - tactical.threat.y);
    assert.equal(flipped.threat.color, tactical.threat.color);
    await page.keyboard.press('f');
    await page.click(`[title="Board Colors: ${theme}"]`);
  }

  for (const [width, height] of [[320, 568], [320, 740], [360, 640], [390, 704], [390, 844], [430, 932], [700, 900]]) {
    await page.setViewport({ width, height, deviceScaleFactor: width === 390 ? 3 : 1, isMobile: true, hasTouch: true });
    await page.waitForSelector('.mobile-review-next');
    await page.waitForFunction(() => {
      const board = document.querySelector('[data-testid="chess-board"]').getBoundingClientRect();
      const column = document.querySelector('.board-column').getBoundingClientRect();
      const occupied = [...document.querySelectorAll('.board-column .mobile-coach, .board-column .board-player-row')].reduce((sum, element) => sum + element.getBoundingClientRect().height, 0);
      return Math.abs(board.width - Math.min(innerWidth - 12, column.height - occupied)) <= 1;
    });
    await page.evaluate(() => scrollTo(0, 0));
    await select(0);
    await page.waitForFunction(() => document.querySelector('.mobile-coach-portrait').complete && document.querySelector('.mobile-coach-portrait').naturalWidth > 0);
    assert.equal(await page.$('[aria-label="Play review"]'), null);
    await page.click('.mobile-move-strip [aria-label="Next move"]');
    await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '2');
    const anchor = await geometry();
    for (const index of [0, 11, 13, 26, 29, 30, 31]) {
      await select(index);
      assert.deepEqual(await geometry(), anchor, `Fixed controls and board at ${width}px, ${game.positions[index].san}`);
      assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(game.positions[index].explanation.why_played, game.positions[index].color));
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      const board = await page.$eval('[data-testid="chess-board"]', element => { const box = element.getBoundingClientRect(); return { width: box.width, height: box.height, left: box.left, right: box.right }; });
      assert.ok(Math.abs(board.width - board.height) < 1);
      assert.ok(board.left >= 0 && board.right <= width + 1);
      assert.ok(board.width <= width - 12 + 1, 'Phone board fits the available width and height');
      if (width <= 430 && height >= 700) assert.ok(await page.evaluate(() => {
        const rows = document.querySelectorAll('.board-player-row');
        return rows[rows.length - 1].getBoundingClientRect().bottom <= document.querySelector('.mobile-review-controls').getBoundingClientRect().top;
      }), 'Phone board and both player rows stay above the fixed controls');
      assert.ok(await page.$eval('.mobile-coach-paper', paper => paper.getBoundingClientRect().height <= 132), 'Coach card reserves a compact, stable area');
      assert.ok(await page.$eval('[data-testid="board-move-badge"]', badge => {
        const box = badge.getBoundingClientRect();
        const square = badge.parentElement.getBoundingClientRect();
        const centerX = square.left + square.width / 2;
        const centerY = square.top + square.height / 2;
        return box.width <= square.width * .4 && !(centerX >= box.left && centerX <= box.right && centerY >= box.top && centerY <= box.bottom);
      }), 'Move rating stays small in the square corner and leaves the piece center clear');
      assert.ok(await page.evaluate(() => Number(getComputedStyle(document.querySelector('.board-arrows')).zIndex) > Number(getComputedStyle(document.querySelector('.board-piece')).zIndex)), 'Arrowheads stay visible above pieces');
      if (['book', 'best', 'great', 'brilliant'].includes(game.positions[index].classification.classification)) assert.deepEqual(await arrows(), {}, 'Top-rated move shows no automatic arrows');
      else assert.equal((await arrows()).best.color, '#81b64c', 'Other moves show the best alternative in light green');
      const alternative = game.positions[index].uci !== game.positions[index].best_move.uci;
      assert.equal(await page.$$eval('[data-testid="coach-swipe-track"] article', slides => slides.length), alternative ? 2 : 1);
      assert.equal(!!await page.$('[aria-label="Show best move"]'), alternative);
      if (alternative) {
        await page.click('[aria-label="Show best move"]');
        await page.waitForFunction(() => document.querySelector('[aria-label="Show best move explanation"]').getAttribute('aria-pressed') === 'true');
        assert.equal(await page.$eval('[data-testid="best-summary"] p', element => element.textContent), explanationForSide(game.positions[index].explanation.why_best, game.positions[index].color));
      } else {
        assert.equal(await page.$('.mobile-coach-pagination'), null, 'No swipe hint or duplicate recommendation for the top move');
        assert.ok(await page.$eval('[data-testid="coach-swipe-track"]', track => track.scrollWidth <= track.clientWidth + 1 && track.scrollLeft === 0));
      }
      assert.deepEqual(await geometry(), anchor, 'Changing explanation does not move board or controls');
    }
    if (height < 700) {
      await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
      assert.ok(await page.evaluate(() => scrollY === 0 && document.querySelector('[data-testid="chess-board"]').getBoundingClientRect().bottom <= document.querySelector('.mobile-review-controls').getBoundingClientRect().top), 'Short screens fit the whole board without scrolling');
      await page.evaluate(() => scrollTo(0, 0));
    }
    await page.click('[aria-label="Game review summary"]');
    await page.waitForSelector('[data-testid="mobile-review-summary"]');
    assert.equal(await page.$eval('[data-testid="chess-board"]', board => board.getBoundingClientRect().width), 0, 'Summary hides the board');
    assert.equal(await page.$$eval('.mobile-summary-counts tbody tr', rows => rows.length), 11);
    assert.equal(await page.$eval('.mobile-summary-accuracy b', element => element.textContent), `${game.accuracy.white}%`);
    assert.equal(await page.$('.mobile-summary-opening'), null, 'Phone summary omits opening details');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    const start = await page.$eval('[data-testid="start-mobile-review"]', button => { const box = button.getBoundingClientRect(); return { bottom: box.bottom, right: box.right, height: box.height }; });
    assert.ok(start.bottom <= height && start.right <= width && start.height >= 44);
    assert.ok(await page.$eval('[data-testid="start-mobile-review"]', button => {
      const icon = button.querySelector('svg').getBoundingClientRect();
      const label = button.querySelector('span').getBoundingClientRect();
      const box = button.getBoundingClientRect();
      return Math.abs(icon.y + icon.height / 2 - label.y - label.height / 2) < 1 &&
        Math.abs((icon.left + label.right) / 2 - (box.left + box.right) / 2) < 1;
    }), 'Start Review icon and text are centered together');
    if (width === 390) await capturePreview('../artifacts/mobile-review-summary.png');
    await page.click('[data-testid="start-mobile-review"]');
    await page.waitForSelector('.mobile-review-next');
    await select(0);
    if (width === 390 && height === 704) await capturePreview('../artifacts/mobile-review-width.png');
  }

  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await select(25);
  assert.equal((await arrows()).threat.color, '#ef4444');
  await page.click('[aria-label="Show move arrows"]');
  assert.deepEqual(await arrows(), {}, 'Show hides played, best, and threat arrows together');
  await page.click('[aria-label="Show move arrows"]');
  assert.equal((await arrows()).threat.color, '#ef4444');
  await page.screenshot({ path: '../artifacts/mobile-review-arrows.png', fullPage: false });
  await select(31);
  assert.equal(await page.$eval('.mobile-move-strip [aria-label="Next move"]', button => button.disabled), true);
  assert.equal(await page.$eval('.mobile-review-next', button => button.disabled), true);
  await select(13);
  await page.click('[aria-label="Show played move explanation"]');
  const track = await page.$('[data-testid="coach-swipe-track"]');
  const bounds = await track.boundingBox();
  const session = await page.createCDPSession();
  const y = bounds.y + bounds.height - 20;
  await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: bounds.x + bounds.width - 20, y }] });
  for (let step = 1; step <= 8; step++) {
    await session.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: bounds.x + bounds.width - 20 - (bounds.width - 40) * step / 8, y }] });
    await new Promise(resolve => setTimeout(resolve, 20));
  }
  await session.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await page.waitForFunction(() => document.querySelector('[aria-label="Show best move explanation"]').getAttribute('aria-pressed') === 'true');
  await page.screenshot({ path: '../artifacts/mobile-review-best.png', fullPage: false });
  await page.click('.mobile-review-next');
  await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]').dataset.ply === '15');
  await page.waitForFunction(() => document.querySelector('[aria-label="Show played move explanation"]').getAttribute('aria-pressed') === 'true');
  await page.screenshot({ path: '../artifacts/mobile-review-coach.png', fullPage: false });

  await options();
  await page.click('[role="dialog"] [aria-label="Copy PGN"]');
  const exported = new Chess(); exported.loadPgn(await page.evaluate(() => window.copiedPgn));
  const original = new Chess(); original.loadPgn(pgn);
  assert.deepEqual(exported.history(), original.history());
  await page.click('[aria-label="Close options"]');
  await page.click('[title="Engine Settings"]');
  await page.waitForSelector('[aria-label="Complete explanation"]');
  await page.click('[aria-label="Complete explanation"]');
  await page.click('[aria-label="Use piece names"]');
  await clickText('Save & Done');
  assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(explanationInWords(game.positions[14].explanation.complete_why_played, true), game.positions[14].color));
  await select(13);
  await page.click('[aria-label="Show best move"]');
  await page.click('.mobile-coach-try');
  await page.waitForSelector('[aria-label="Move practice"]');
  await clickText('Show solution');
  assert.match(await page.$eval('.mobile-coach-practice p', element => element.textContent), /Solution:/);
  assert.deepEqual(Object.keys(await arrows()), ['best']);
  assert.equal((await arrows()).best.color, '#81b64c', 'Practice solution uses the same light green');
  await clickText('Exit practice');
  await page.waitForSelector('[data-testid="coach-swipe-track"]');
  await options();
  await clickText('Why & compare lines');
  await page.waitForSelector('[role="dialog"] .coach-card');
  await page.click('[role="dialog"] .coach-details summary');
  assert.ok(await page.$('[role="dialog"] .coach-line-move'));
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('[role="dialog"][aria-label="Game options"]'));
  await options();
  await clickText('Why & compare lines');
  await page.click('[role="dialog"] .coach-details summary');
  await clickText('Explore this line');
  await page.waitForSelector('.variation-banner');
  assert.equal(await page.$eval('.mobile-coach .mobile-move-badge', badge => badge.textContent), '•', 'Analysis lines must not inherit a book-move badge');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  await options();
  await page.click('[role="dialog"] [aria-label="Copy variation PGN"]');
  const variation = new Chess(); variation.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(variation.history(), [...original.history().slice(0, 13), ...game.positions[13].explanation.best_steps.map(step => step.san)]);
  await page.click('[role="dialog"] [aria-label="Copy PGN"]');
  exported.loadPgn(await page.evaluate(() => window.copiedPgn));
  assert.deepEqual(exported.history(), original.history());
  await page.click('[aria-label="Close options"]');
  await page.evaluate(() => [...document.querySelectorAll('.variation-banner button')].find(button => button.textContent.includes('Return to Game')).click());
  await page.waitForFunction(() => !document.querySelector('.variation-banner'));
  assert.equal(calls, 1, 'Layout, slides and settings do not repeat engine analysis');

  await page.setViewport({ width: 1440, height: 1000, isMobile: true, hasTouch: true });
  await page.waitForSelector('.coach-card');
  assert.equal(await page.$('.mobile-review-controls'), null);
  assert.deepEqual(await page.$eval('.coach-card', card => ({ height: Math.round(card.getBoundingClientRect().height * 100) / 100, width: Math.round(card.getBoundingClientRect().width * 100) / 100 })), desktopGeometry);

  // Exercise presentation categories absent from the recorded analysis; engine moves remain unchanged.
  const categories = structuredClone(game);
  categories.positions[26].classification = { classification: 'brilliant', name: 'Brilliant', symbol: '!!', color: '#1baca6' };
  categories.positions[10].classification = { classification: 'book', name: 'Book Move', symbol: '📖', color: '#d5a47e' };
  categories.positions[24].classification = { classification: 'great', name: 'Great', symbol: '!', color: '#5c8bb0' };
  categories.positions[25].classification = { classification: 'best', name: 'Best', symbol: '★', color: '#81b64c' };
  reviewResponse = JSON.stringify(categories);
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.reload({ waitUntil: 'networkidle0' });
  await page.click('[data-testid="import-entry"]');
  await page.waitForSelector('.import-online-form');
  await page.type('[aria-label="Player username"]', 'PriyankShaw8');
  await page.keyboard.press('Enter');
  await page.waitForSelector('.import-game button');
  await page.click('.import-game button');
  await page.waitForSelector('[data-testid="start-mobile-review"]');
  await page.click('[data-testid="start-mobile-review"]');
  for (const width of [390, 1440]) {
    await page.setViewport({ width, height: 844, isMobile: true, hasTouch: true });
    await page.waitForSelector(width === 390 ? '.mobile-review-next' : '.coach-card');
    for (const index of [10, 24, 25, 26]) {
      await select(index);
      assert.deepEqual(await arrows(), {}, `${categories.positions[index].classification.classification} hides played, best and threat arrows at ${width}px`);
    }
  }
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.waitForSelector('.mobile-review-next');
  await select(26);
  assert.match(await page.$eval('.mobile-coach-title strong', title => title.textContent), /brilliant/i);
  assert.equal(await page.$('[data-testid="best-summary"]'), null, 'Matching brilliant move has no duplicate slide');
  assert.equal(await page.$('[aria-label="Show best move"]'), null);
  await select(10);
  assert.ok(await page.$('[data-testid="best-summary"]'), 'Book classification alone must not hide a different engine move');
  await page.click('[aria-label="Show best move"]');
  await select(26);
  assert.ok(await page.$eval('[data-testid="coach-swipe-track"]', track => track.scrollLeft === 0), 'Moving from an alternative back to a matching top move resets the page');
  assert.deepEqual(errors, []);
  console.log('PASS: no arrows for book/best/great/brilliant on phone and desktop, light green alternatives, visible arrowheads, viewport-fitted boards at seven phone sizes, compact coach cards, corner badges, next controls, touch swipe, practice, import, PGN, settings, and desktop geometry.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/mobile-review-debug.png', fullPage: true }).catch(() => {});
  throw error;
} finally { await browser.close(); }
