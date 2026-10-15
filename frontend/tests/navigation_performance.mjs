import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';

const label = process.argv[2] || 'current';
const snapshot = process.argv[3];
const reviewPath = process.argv[4] || '../artifacts/supplied_strict_8.json';
const review = JSON.parse(fs.readFileSync(reviewPath, 'utf8'));
const chess = new Chess(review.positions[0].fen_before);
for (const [name, value] of Object.entries(review.headers)) chess.setHeader(name, value);
for (const position of review.positions) chess.move(position.san);
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true, args: ['--no-sandbox', '--disable-extensions'],
});
const results = [];
const errors = [];
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage();
    page.on('pageerror', error => errors.push(error.message));
    await page.setViewport({ width, height: width === 390 ? 844 : 1000 });
    await page.evaluateOnNewDocument(() => localStorage.setItem('chesstutor_settings', JSON.stringify({ soundEnabled: false })));
    await page.setRequestInterception(true);
    page.on('request', request => {
      if (request.url().endsWith('/api/analyze')) {
        return request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(review) });
      }
      const pathname = new URL(request.url()).pathname;
      if (snapshot && (pathname === '/' || pathname.startsWith('/assets/'))) {
        const file = path.join(snapshot, pathname === '/' ? 'index.html' : `assets/${path.basename(pathname)}`);
        if (fs.existsSync(file)) return request.respond({ status: 200,
          contentType: pathname === '/' ? 'text/html' : pathname.endsWith('.css') ? 'text/css' : 'application/javascript', body: fs.readFileSync(file) });
      }
      return request.continue();
    });
    await page.goto(process.env.TEST_URL || 'http://127.0.0.1:8001', { waitUntil: 'networkidle0' });
    if (width === 390) await page.click('[aria-label="More options"]');
    await page.click('[title="Import game"]');
    await page.waitForSelector('textarea');
    await page.type('textarea', chess.pgn());
    await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === 'Analyze Game').click());
    if (width === 390) {
      await page.waitForSelector('[data-testid="start-mobile-review"]');
      await page.click('[data-testid="start-mobile-review"]');
    } else {
      await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
      await page.evaluate(() => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === 'Coach').click());
    }
    await page.evaluate(() => document.fonts.ready);
    const session = await page.createCDPSession();
    await session.send('Emulation.setCPUThrottlingRate', { rate: 4 });
    const timings = await page.evaluate(async length => {
      const samples = [];
      for (let iteration = 0; iteration < 120; iteration++) {
        const index = (iteration * 17 + 1) % length;
        const started = performance.now();
        await new Promise(resolve => {
          const observer = new MutationObserver(() => {
            if (document.querySelector('[data-testid="coach-panel"]')?.dataset.ply === String(index + 1)) {
              observer.disconnect();
              resolve();
            }
          });
          observer.observe(document.querySelector('[data-testid="coach-panel"]'), { attributes: true, subtree: true, childList: true });
          document.querySelector(`[data-testid="move-list"] [data-index="${index}"]`).click();
        });
        const committed = performance.now() - started;
        await new Promise(requestAnimationFrame);
        if (iteration >= 20) samples.push(committed);
      }
      return samples;
    }, review.positions.length);
    assert.equal(timings.length, 100);
    timings.sort((a, b) => a - b);
    await page.$eval(`[data-testid="move-list"] [data-index="${review.positions.length - 1}"]`, button => button.click());
    await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]')?.dataset.ply === String(ply), {}, review.positions.length);
    await page.keyboard.press('ArrowUp');
    await page.waitForFunction(() => !document.querySelector('[data-testid="coach-panel"]')?.dataset.ply);
    const initialEvaluation = await page.$eval('[data-testid="evaluation-bar"]', element => element.textContent.trim()).catch(() => null);
    results.push({ width, cpu_throttle: 4, moves: review.positions.length, samples: timings.length,
      median_ms: Math.round(timings[50] * 100) / 100, p95_ms: Math.round(timings[94] * 100) / 100,
      initial_evaluation_after_mate: initialEvaluation });
    await page.close();
  }
  assert.deepEqual(errors, []);
  fs.writeFileSync(`../artifacts/navigation-${label}.json`, JSON.stringify(results, null, 2));
  console.log(JSON.stringify(results));
} finally { await browser.close(); }
