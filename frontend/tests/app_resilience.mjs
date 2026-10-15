import './artifacts.mjs';
import assert from 'node:assert/strict';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';

const url = process.env.TEST_URL || 'http://127.0.0.1:8000';
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox'] });
const errors = [];
const ordinaryPgn = '[White "White fixture"]\n[Black "Black fixture"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *';
const startFen = '8/3pk3/8/8/8/8/3PK3/8 b - - 0 42';
const setupPgn = `[SetUp "1"]\n[FEN "${startFen}"]\n[White "White fixture"]\n[Black "Black fixture"]\n\n42... d5 43. d4 *`;
const aiText = '<script>window.aiInjected = true</script> Keep the knight guarding d5.';

function positionFor(fen, uci, text = 'Current position coaching.') {
  const board = new Chess(fen);
  const moveNumber = board.moveNumber();
  const move = board.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] });
  return { is_legal: true, ply: (moveNumber - 1) * 2 + (move.color === 'w' ? 1 : 2), move_number: moveNumber,
    color: move.color === 'w' ? 'white' : 'black', san: move.san, uci, fen_before: fen, fen_after: board.fen(),
    classification: { classification: 'excellent', name: 'Excellent', symbol: '✓', color: '#96bc4b' },
    eval: { cp: 20, white_cp: 20, white_win_percent: 51 }, best_move: { uci, san: move.san },
    explanation: { why_played: text, ai_coach_commentary: aiText }, opening: { name: 'Branch opening', eco: 'A00' } };
}

function reviewFor(pgn) {
  const board = new Chess();
  board.loadPgn(pgn);
  const positions = board.history({ verbose: true }).map(move => positionFor(move.before, `${move.from}${move.to}${move.promotion || ''}`, 'Verified explanation stays visible.'));
  if (board.header().Event === 'Promotion fixture') {
    positions[0].classification = { classification: 'mistake', name: 'Mistake', symbol: '?', color: '#e58f2a' };
    positions[0].best_move = { uci: 'a7a8n', san: 'a8=N' };
    positions[0].explanation.why_best = 'Promote to a knight in this practice fixture.';
  }
  return { headers: board.header(), positions, total_plies: positions.length,
    counts: { white: { excellent: positions.filter(p => p.color === 'white').length }, black: { excellent: positions.filter(p => p.color === 'black').length } },
    accuracy: { white: 99, black: 99, white_performance: 1800, black_performance: 1800 }, opening: { name: 'Recorded opening', eco: 'C00' } };
}

const clickText = (page, text) => page.evaluate(label => {
  const button = [...document.querySelectorAll('button')].find(node => node.textContent.trim() === label);
  if (!button || button.disabled) throw new Error(`Unavailable button: ${label}`);
  button.click();
}, text);
const move = async (page, from, to) => { await page.click(`[data-square="${from}"]`); await page.click(`[data-square="${to}"]`); };
const importGame = async (page, pgn) => {
  await page.$eval('[aria-label="ChessTutor home"]', button => button.click());
  await page.waitForSelector('[data-testid="import-entry"]');
  await page.click('[data-testid="import-entry"]');
  await clickText(page, 'Paste or Upload PGN');
  await page.waitForSelector('#import-pgn');
  await page.focus('#import-pgn');
  await page.keyboard.down('Control'); await page.keyboard.press('a'); await page.keyboard.up('Control');
  await page.type('#import-pgn', pgn);
  await clickText(page, 'Analyze Game');
  await page.waitForFunction(() => !document.querySelector('[data-testid="analysis-loading"]') && !!document.querySelector('[data-testid="chess-board"]'));
  if (await page.$('[data-testid="start-mobile-review"]')) await page.click('[data-testid="start-mobile-review"]');
  else await clickText(page, 'Start Move-by-Move Review');
  await page.waitForSelector('[data-testid="coach-panel"]');
};

try {
  for (const [width, height] of [[1440, 1000], [390, 844], [667, 375]]) {
    const page = await browser.newPage();
    await page.setViewport({ width, height });
    page.on('pageerror', error => errors.push(error.message));
    await page.evaluateOnNewDocument(() => {
      localStorage.setItem('chesstutor_settings', JSON.stringify({ depth: 8, soundEnabled: false, useAi: true, aiProvider: 'gemini', ollamaUrl: 'http://unused.invalid', geminiApiKey: 'fixture-key' }));
      Object.defineProperty(navigator, 'clipboard', { value: { writeText: async text => { window.copiedPgn = text; } } });
      window.audioTones = [];
      window.AudioContext = class {
        state = 'running'; currentTime = 0; destination = {};
        createOscillator() { return { frequency: { setValueAtTime: value => window.audioTones.push(value), exponentialRampToValueAtTime() {} }, connect() {}, start() {}, stop() {} }; }
        createGain() { return { gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} }, connect() {} }; }
      };
    });
    let mode = 'success';
    let classification = 'excellent';
    const analyses = [];
    const evaluations = [];
    const delayed = [];
    const solutions = [];
    await page.setRequestInterception(true);
    page.on('request', request => {
      if (request.url().endsWith('/api/analyze')) {
        const payload = JSON.parse(request.postData()); analyses.push(payload);
        request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(reviewFor(payload.pgn)) });
      } else if (request.url().endsWith('/api/evaluate-move')) {
        const payload = JSON.parse(request.postData()); evaluations.push(payload);
        if (mode === 'network') request.abort('failed');
        else if (mode === 'fail') request.respond({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Engine temporarily unavailable.' }) });
        else if (mode === 'delay') delayed.push({ request, payload });
        else {
          const result = positionFor(payload.fen_before, payload.move_uci);
          if (classification === 'brilliant') result.classification = { classification, name: 'Brilliant', symbol: '!!', color: '#1baca6' };
          request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(result) });
        }
      } else if (request.url().endsWith('/api/check-solution')) {
        const payload = JSON.parse(request.postData()); solutions.push(payload);
        request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify({ is_legal: payload.move_uci.length === 5, is_best: payload.move_uci === payload.best_move_uci, message: 'Recommended promotion accepted.' }) });
      } else request.continue();
    });
    await page.goto(url, { waitUntil: 'networkidle0' });

    await importGame(page, setupPgn);
    assert.equal(analyses.at(-1).depth, 10, 'Legacy depth 8 migrates to supported minimum');
    assert.equal(analyses.at(-1).ollama_url, null, 'Gemini selection skips Ollama');
    assert.equal(analyses.at(-1).gemini_api_key, 'fixture-key');
    await page.keyboard.press('ArrowUp');
    await page.waitForFunction(() => !document.querySelector('[data-square="d5"] img'));
    assert.equal(await page.$eval('[data-square="e7"] img', img => img.alt), 'Black k');
    assert.equal(await page.$eval('[data-square="e2"] img', img => img.alt), 'White k');
    assert.equal(await page.$('[data-square="e1"] img'), null, 'Initial custom board survives First/Up');
    assert.ok(await page.$eval('.board-player-row > div', node => node.classList.contains('ring-1')), 'Black is to move in custom initial position');

    await page.click('[title="Engine Settings"]');
    const range = await page.$eval('input[type="range"]', input => ({ min: input.min, max: input.max, value: input.value }));
    assert.deepEqual(range, { min: '10', max: '22', value: '10' });
    await page.evaluate(() => document.querySelectorAll('input[name="aiProvider"]')[0].click());
    await clickText(page, 'Save & Done');
    await importGame(page, ordinaryPgn);
    assert.equal(analyses.at(-1).ollama_url, 'http://unused.invalid');
    assert.equal(analyses.at(-1).gemini_api_key, null, 'Ollama selection excludes Gemini key');
    const commentary = await page.$eval('[data-testid="ai-coach-commentary"]', node => node.textContent);
    assert.match(commentary, /Optional AI comment/);
    assert.match(commentary, /<script>/);
    assert.equal(await page.evaluate(() => window.aiInjected), undefined, 'AI output remains plaintext');
    assert.match(await page.$eval('[data-testid="played-summary"]', node => node.textContent), /Verified explanation stays visible/);

    // Failure, retry, and legal notation survive in both desktop and phone review branches.
    mode = 'fail';
    await page.keyboard.press('ArrowUp');
    await move(page, 'd2', 'd4');
    await page.waitForSelector('[data-testid="interactive-analysis-error"]');
    assert.match(await page.$eval('[data-testid="coach-panel"]', node => node.textContent), /Analysis unavailable/);
    assert.doesNotMatch(await page.$eval('[data-testid="coach-panel"]', node => node.textContent), /Evaluating\.\.\.|Best Move/);
    assert.equal(await page.$eval('[data-square="d4"] img', img => img.alt), 'White p');
    const retryButton = await page.$eval('[data-testid="interactive-analysis-error"] button', node => ({ top: node.getBoundingClientRect().top, bottom: node.getBoundingClientRect().bottom }));
    assert.ok(retryButton.top >= 0 && retryButton.bottom <= height, 'Retry remains inside viewport');
    mode = 'success';
    await clickText(page, 'Retry analysis');
    await page.waitForFunction(() => !document.querySelector('[data-testid="interactive-analysis-error"]'));
    assert.match(await page.$eval('[data-testid="played-summary"]', node => node.textContent), /Current position coaching/);
    const previous = evaluations.at(-2); const retried = evaluations.at(-1);
    assert.deepEqual(retried, previous, 'Retry preserves original FEN, move, history, depth and rating');

    // A network error must also stop pending state.
    mode = 'network';
    await move(page, 'd7', 'd5');
    await page.waitForSelector('[data-testid="interactive-analysis-error"]');
    assert.match(await page.$eval('[data-testid="coach-panel"]', node => node.textContent), /Analysis unavailable/);
    assert.equal(await page.$eval('[data-square="d5"] img', img => img.alt), 'Black p');
    await page.keyboard.press('Escape');
    assert.match(await page.$eval('.board-opening-label', node => node.textContent), /Recorded opening/, 'Variation cannot rename imported opening');

    if (width === 1440) {
      // Imported app metadata cannot switch a recorded review into mutable free play.
      mode = 'success';
      await importGame(page, `[Event "Live Analysis"]\n${ordinaryPgn}`);
      await page.keyboard.press('ArrowUp');
      const line = new Chess();
      for (const [index, san] of ['d4', 'd5', 'c4', 'e6', 'Nc3', 'Nf6', 'Bg5', 'Be7'].entries()) {
        const step = line.move(san); await move(page, step.from, step.to);
        await page.waitForFunction(ply => Number(document.querySelector('[data-testid="coach-panel"]')?.dataset.ply) === ply, {}, index + 1);
      }
      assert.ok(await page.$('.variation-banner'), 'Imported Live Analysis Event creates a branch');
      await page.keyboard.press('ArrowDown');
      await page.waitForFunction(() => !document.querySelector('.variation-banner') && document.querySelector('[data-testid="coach-panel"]')?.dataset.ply === '6');
      await page.click('[aria-label="Copy PGN"]');
      const recorded = new Chess(); recorded.loadPgn(await page.evaluate(() => window.copiedPgn));
      assert.deepEqual(recorded.history(), ['e4', 'e5', 'Nf3', 'Nc6', 'Bc4', 'Bc5']);

      // Same UCI and branch slot, different FEN: old result must not corrupt newer branch.
      await page.click('[title="Toggle Sound"]');
      mode = 'delay';
      await page.keyboard.press('ArrowUp');
      await move(page, 'd2', 'd4');
      await page.waitForFunction(() => document.querySelector('.variation-banner'));
      for (let attempt = 0; !delayed.length && attempt < 100; attempt++) await new Promise(resolve => setTimeout(resolve, 10));
      assert.equal(delayed.length, 1);
      await page.keyboard.press('Escape');
      await page.click('[data-testid="move-list"] [data-index="1"]');
      mode = 'success';
      await move(page, 'd2', 'd4');
      await page.waitForFunction(() => document.querySelector('[data-testid="played-summary"]')?.textContent.includes('Current position coaching'));
      const old = delayed.shift();
      assert.notEqual(old.payload.fen_before, evaluations.at(-1).fen_before);
      const stale = positionFor(old.payload.fen_before, old.payload.move_uci, 'Stale wrong-board coaching.');
      stale.classification = { classification: 'brilliant', name: 'Brilliant', symbol: '!!', color: '#1baca6' };
      await old.request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(stale) });
      await new Promise(resolve => setTimeout(resolve, 100));
      assert.doesNotMatch(await page.$eval('[data-testid="played-summary"]', node => node.textContent), /Stale wrong-board/);
      assert.equal(await page.$eval('[data-square="e4"] img', img => img.alt), 'White p');
      assert.equal(await page.evaluate(() => window.audioTones.filter(value => value === 523.25).length), 0, 'Stale response cannot play classification sound');
      await page.click('[aria-label="Copy variation PGN"]');
      const exported = new Chess(); exported.loadPgn(await page.evaluate(() => window.copiedPgn));
      assert.deepEqual(exported.history(), ['e4', 'e5', 'd4']);

      // Free-board errors preserve played moves and also expose the common retry.
      await clickText(page, 'Live Board');
      mode = 'fail'; await move(page, 'e2', 'e4');
      await page.waitForSelector('[data-testid="interactive-analysis-error"]');
      mode = 'success'; await clickText(page, 'Retry analysis');
      await page.waitForFunction(() => !document.querySelector('[data-testid="interactive-analysis-error"]'));
      await page.click('[aria-label="Copy PGN"]');
      exported.loadPgn(await page.evaluate(() => window.copiedPgn));
      assert.deepEqual(exported.history(), ['e4']);
      classification = 'brilliant';
      // Settings can mute, and the header can re-enable, the same shared audio source.
      await page.click('[title="Engine Settings"]');
      await page.evaluate(() => [...document.querySelectorAll('input[type="checkbox"]')].find(input => input.checked && input.closest('.flex.items-center.justify-between')?.textContent.includes('Chess Sound Effects')).click());
      await clickText(page, 'Save & Done');
      const mutedTones = await page.evaluate(() => window.audioTones.length);
      await move(page, 'e7', 'e5');
      await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]')?.textContent.includes('Brilliant'));
      assert.equal(await page.evaluate(() => window.audioTones.length), mutedTones, 'Disabled sound produces no audio');
      await page.click('[title="Toggle Sound"]');
      await move(page, 'g1', 'f3');
      await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]')?.textContent.includes('Brilliant') && document.querySelector('[data-testid="coach-panel"]')?.dataset.ply === '3');
      assert.equal(await page.evaluate(() => window.audioTones.filter(value => value === 523.25).length), 1, 'Accepted current response plays configured classification sound once');
    }

    await importGame(page, '[Event "Promotion fixture"]\n[SetUp "1"]\n[FEN "7k/P7/8/8/8/8/8/7K w - - 0 1"]\n\n1. a8=Q+ *');
    if (width <= 700) await page.$eval('[aria-label="Try the better move"]', button => button.click());
    else await clickText(page, 'Try the better move');
    await move(page, 'a7', 'a8');
    await page.waitForFunction(() => document.querySelector('[data-testid="coach-panel"]')?.textContent.includes('Recommended promotion accepted'));
    assert.equal(solutions.at(-1).move_uci, 'a7a8n', 'Practice sends recommended underpromotion suffix');
    await page.close();
  }
  assert.deepEqual(errors, []);
  console.log('PASS: custom-FEN board/turn, depth migration, provider routing, plaintext optional coaching, failed live/variation search, retry, network errors, stale response/sound, configured sound, Event routing, long-branch Last, practice promotion and PGN preservation; desktop, phone and landscape.');
} finally { await browser.close(); }
