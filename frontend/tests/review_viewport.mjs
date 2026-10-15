import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';

const games = JSON.parse(fs.readFileSync('../artifacts/learner_profile_audit.json', 'utf8')).games;
let current;
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox', '--disable-extensions'] });
const page = await browser.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.evaluateOnNewDocument(() => localStorage.setItem('chesstutor_settings', JSON.stringify({ depth: 16, soundEnabled: false, completeExplanation: true, usePieceNames: true })));
await page.setRequestInterception(true);
page.on('request', request => {
  if (request.url().endsWith('/api/analyze')) request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(current) });
  else if (request.url().endsWith('/api/games/chesscom/PriyankShaw8')) request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify({ games }) });
  else request.continue();
});
const load = async index => {
  const metadata = games[index];
  current = JSON.parse(fs.readFileSync(`../artifacts/calibration_${metadata.id}.json`, 'utf8'));
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await frame('home before import');
  await page.click('[data-testid="import-entry"]');
  await page.waitForSelector('.import-online-form');
  await page.type('[aria-label="Player username"]', 'PriyankShaw8');
  await page.keyboard.press('Enter');
  await page.waitForSelector('.import-game button');
  await page.$$eval('.import-game button', (buttons, selected) => buttons[selected].click(), index);
  await page.waitForSelector('[data-testid="start-mobile-review"]');
};
const frame = async (label, summary = false) => {
  const layout = await page.evaluate(summary => {
    const root = document.documentElement;
    const boxes = [...document.querySelectorAll(summary ? '.mobile-summary-counts tr, .mobile-summary-start, .mobile-summary-rating' : '.workspace-card, .workspace-card-copy strong, [data-testid="chess-board"], .board-player-row, .mobile-coach, .mobile-review-controls')].map(element => {
      const box = element.getBoundingClientRect();
      return { top: box.top, bottom: box.bottom, left: box.left, right: box.right };
    });
    return { width: innerWidth, height: innerHeight, scrollWidth: root.scrollWidth, scrollHeight: root.scrollHeight, scrollX, scrollY, boxes };
  }, summary);
  assert.ok(layout.scrollWidth <= layout.width + 1 && layout.scrollHeight <= layout.height + 1, `${label}: page overflow ${JSON.stringify(layout)}`);
  assert.equal(layout.scrollX, 0); assert.equal(layout.scrollY, 0);
  for (const box of layout.boxes) assert.ok(box.top >= -1 && box.bottom <= layout.height + 1 && box.left >= -1 && box.right <= layout.width + 1, `${label}: clipped content ${JSON.stringify(box)}`);
};
const select = async index => {
  await page.$eval(`[data-testid="move-list"] [data-index="${index}"]`, button => button.click());
  await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]')?.dataset.ply === String(ply), {}, current.positions[index].ply);
};
const textFits = async label => {
  const clipped = await page.$$eval('.mobile-coach-slide', slides => slides.filter(slide => slide.scrollHeight > slide.clientHeight + 1).map(slide => ({ text: slide.textContent, height: slide.clientHeight, content: slide.scrollHeight })));
  assert.deepEqual(clipped, [], `${label}: explanation needs scrolling`);
};
try {
  await page.setViewport({ width: 390, height: 704 });
  for (let gameIndex = 0; gameIndex < (process.argv.includes('--layout-only') ? 1 : 6); gameIndex++) {
    await load(gameIndex);
    await frame(`summary ${games[gameIndex].id}`, true);
    await page.click('[data-testid="start-mobile-review"]');
    await page.waitForSelector('.mobile-review-next');
    for (let index = 0; index < current.positions.length; index++) {
      await select(index);
      await frame(`${games[gameIndex].id} ply ${index + 1}`);
      await textFits(`${games[gameIndex].id} ply ${index + 1}`);
    }
    console.log(`PASS: ${games[gameIndex].id}, ${current.positions.length} positions displayed with complete piece-name explanations.`);
  }
  if (!process.argv.includes('--layout-only')) {
    await page.setViewport({ width: 280, height: 500 });
    for (let gameIndex = 0; gameIndex < 6; gameIndex++) {
      await load(gameIndex);
      await page.click('[data-testid="start-mobile-review"]');
      for (let index = 0; index < current.positions.length; index++) {
        await select(index);
        await frame(`small phone ${games[gameIndex].id} ply ${index + 1}`);
        await textFits(`small phone ${games[gameIndex].id} ply ${index + 1}`);
      }
    }
    console.log(`PASS: all ${games.reduce((total, metadata) => total + JSON.parse(fs.readFileSync(`../artifacts/calibration_${metadata.id}.json`, 'utf8')).positions.length, 0)} complete explanations also fit the 280x500 viewport.`);
  }
  for (const [width, height] of [[280, 500], [320, 568], [360, 640], [390, 704], [390, 844], [430, 932], [700, 900], [680, 390]]) {
    await page.setViewport({ width, height });
    await load(0);
    await frame(`summary ${width}x${height}`, true);
    await page.click('[data-testid="start-mobile-review"]');
    await page.waitForSelector('.mobile-review-next');
    await page.waitForFunction(() => document.querySelector('[data-testid="chess-board"]').getBoundingClientRect().bottom <= document.querySelector('.mobile-review-controls').getBoundingClientRect().top);
    for (const index of [0, 5, 9, 11, 16, 26, current.positions.length - 1]) {
      await select(index);
      await frame(`${width}x${height} ply ${index + 1}`);
      await textFits(`${width}x${height} ply ${index + 1}`);
    }
    await select(5);
    if (width === 390 && height === 704) await page.screenshot({ path: '../artifacts/mobile-review-fitted.png', fullPage: false });
    await page.evaluate(() => scrollTo(1000, 1000));
    await page.mouse.wheel({ deltaY: 800, deltaX: 800 });
    await frame(`scroll attempt ${width}x${height}`);
    console.log(`PASS: ${width}x${height}, summary and board fit; scrolling stays disabled.`);
  }
  assert.deepEqual(errors, []);
} catch (error) {
  await page.screenshot({ path: '../artifacts/review-viewport-debug.png', fullPage: false }).catch(() => {});
  throw error;
} finally { await browser.close(); }
