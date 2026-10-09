import './artifacts.mjs';
import assert from 'node:assert/strict';
import puppeteer from 'puppeteer-core';

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true, args: ['--no-sandbox'],
});
const page = await browser.newPage();
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const scripts = [];
page.on('request', request => {
  if (request.resourceType() === 'script') scripts.push(request.url());
});
const loadedWorkspace = name => scripts.some(url => new URL(url).pathname.includes(`/assets/${name}-`));
const sizes = [[320, 740], [375, 812], [390, 844], [768, 900], [1024, 768], [1280, 720], [1440, 900], [1920, 1080], [1100, 480]];
async function check(mode) {
  for (const [width, height] of sizes) {
    await page.setViewport({ width, height });
    await page.waitForFunction(phone => !!document.querySelector(phone ? '.mobile-app-header' : '.app-header'), {}, width <= 700);
    await page.waitForFunction(() => {
      const board = document.querySelector('[data-testid="chess-board"]');
      return board && board.getBoundingClientRect().right <= innerWidth;
    });
    const layout = await page.evaluate(() => {
      const board = document.querySelector('[data-testid="chess-board"]');
      const rect = board.getBoundingClientRect();
      const header = document.querySelector('header').getBoundingClientRect();
      const panel = document.querySelector('.workspace-panel').getBoundingClientRect();
      const evalBar = document.querySelector('[data-testid="evaluation-bar"]');
      return {
        width: rect.width, height: rect.height, right: rect.right, left: rect.left,
        scrollWidth: document.documentElement.scrollWidth,
        panelRight: panel.right, headerRight: header.right,
        evalHeight: evalBar?.getBoundingClientRect().height,
        headerButtons: [...document.querySelectorAll('header button')].map(button => {
          const box = button.getBoundingClientRect();
          return { left: box.left, right: box.right, top: box.top, bottom: box.bottom };
        }),
      };
    });
    assert.ok(Math.abs(layout.width - layout.height) < 1, `${mode} ${width}: square board`);
    assert.ok(layout.left >= 0 && layout.right <= width + 1, `${mode} ${width}: board fits`);
    assert.ok(layout.panelRight <= width + 1, `${mode} ${width}: panel fits`);
    assert.ok(layout.scrollWidth <= width + 1, `${mode} ${width}: no horizontal overflow (${layout.scrollWidth})`);
    if (layout.evalHeight) assert.ok(Math.abs(layout.evalHeight - layout.height) < 1, `${mode} ${width}: evaluation bar matches board`);
    assert.ok(layout.headerButtons.every(button => button.left >= 0 && button.right <= width + 1), `${mode} ${width}: all header controls visible`);
  }
}
try {
  await page.goto(process.env.AI_TEST_URL || 'http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  assert.equal(loadedWorkspace('PlayVsAI'), false, 'AI code waits until its workspace opens');
  assert.equal(loadedWorkspace('OpeningExplorer'), false, 'Opening code waits until its workspace opens');
  assert.equal(await page.$('header [title="Play against Stockfish AI"]'), null);
  assert.equal(await page.$$eval('.welcome-actions > button', buttons => buttons.length), 4);
  assert.match(await page.$eval('[data-testid="import-entry"]', button => button.textContent), /Import from Chess.com or Upload PGN/);
  await check('home');
  await page.setViewport({ width: 1440, height: 900 });
  await page.screenshot({ path: '../artifacts/ui-home-desktop.png', fullPage: true });
  await page.setViewport({ width: 390, height: 844 });
  await page.screenshot({ path: '../artifacts/ui-home-mobile.png', fullPage: true });
  await page.click('[data-testid="import-entry"]');
  await page.waitForSelector('.import-tabs');
  assert.equal(await page.$$eval('.import-tabs button', buttons => buttons.length), 2);
  await page.evaluate(() => [...document.querySelectorAll('.import-tabs button')].find(button => button.textContent.includes('Paste')).click());
  await page.waitForSelector('textarea');
  // Close the modal by its header close button.
  await page.evaluate(() => document.querySelector('.import-tabs').previousElementSibling.querySelector('button').click());
  await page.click('[data-testid="ai-entry"]');
  await page.waitForSelector('[data-testid="ai-play"]');
  assert.equal(loadedWorkspace('PlayVsAI'), true);
  await check('AI');
  await page.click('[aria-label="ChessTutor home"]');
  await page.click('[title="Start Live Board & Free Play"]');
  await check('live');
  await page.click('[title="Explore 3,800+ Chess Openings & Variations"]');
  await page.waitForFunction(() => document.body.textContent.includes('Opening Explorer'));
  assert.equal(loadedWorkspace('OpeningExplorer'), true);
  await check('openings');
  assert.deepEqual(errors, []);
  console.log('PASS: workspaces load on demand; home, AI, live, openings across 9 viewport sizes; square boards, aligned evaluation bars, no horizontal overflow, combined import.');
} finally { await browser.close(); }
