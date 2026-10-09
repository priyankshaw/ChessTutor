import './artifacts.mjs';
import assert from 'node:assert/strict';
import puppeteer from 'puppeteer-core';

const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox', '--disable-extensions'] });
const page = await browser.newPage();
const errors = [];
const fetches = [];
let sampleRequests = 0;
page.on('pageerror', error => errors.push(error.message));
await page.setRequestInterception(true);
page.on('request', request => {
  if (request.url().includes('/api/sample-games')) sampleRequests++;
  if (request.url().includes('/api/games/')) {
    fetches.push(new URL(request.url()).pathname);
    const missing = request.url().endsWith('/missing');
    request.respond({ status: missing ? 404 : 200, contentType: 'application/json', body: JSON.stringify(missing
      ? { detail: `No games found for ${'long-player-name-'.repeat(12)}` }
      : { games: Array.from({ length: 10 }, (_, index) => ({ white: `PriyankShaw8${'longusername'.repeat(8)}`, white_rating: 950, black: `Opponent${'longusername'.repeat(10)}`, black_rating: 822, time_class: 'rapid', result: index % 2 ? '1-0' : '0-1', pgn: '1. d4 d5 *' })) }) });
  } else request.continue();
});
const layout = () => page.evaluate(() => {
  const dialog = document.querySelector('[aria-labelledby="import-heading"]');
  const box = dialog.getBoundingClientRect();
  const body = dialog.querySelector('.import-body');
  return {
    documentWidth: document.documentElement.scrollWidth,
    left: box.left, right: box.right, top: box.top, bottom: box.bottom,
    bodyOverflow: body.scrollWidth - body.clientWidth,
    formOverflow: dialog.querySelector('.import-online-form')?.scrollWidth - dialog.querySelector('.import-online-form')?.clientWidth || 0,
    gamesOverflow: dialog.querySelector('.import-games')?.scrollWidth - dialog.querySelector('.import-games')?.clientWidth || 0,
    controls: [...dialog.querySelectorAll('select, input:not([type="file"]), textarea, button')].map(element => {
      const rect = element.getBoundingClientRect();
      return { left: rect.left, right: rect.right, width: rect.width };
    }),
  };
});
function assertFits(value, width, height) {
  assert.ok(value.documentWidth <= width + 1, `Page fits ${width}px`);
  assert.ok(value.left >= 0 && value.right <= width + 1 && value.top >= 0 && value.bottom <= height + 1, 'Dialog fits the screen');
  assert.ok(value.bodyOverflow <= 1 && value.formOverflow <= 1 && value.gamesOverflow <= 1, 'Import content needs no horizontal scrolling');
  assert.ok(value.controls.every(control => control.width > 0 && control.left >= value.left && control.right <= value.right + 1), 'Every form control and action fits inside the dialog');
}
try {
  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await page.click('[data-testid="import-entry"]');
  await page.waitForSelector('.import-online-form');
  assert.equal(await page.$$eval('.import-tabs button', buttons => buttons.length), 2);
  assert.ok(!(await page.$eval('.import-modal', modal => modal.textContent)).includes('Master Classics'));
  await page.type('[aria-label="Player username"]', 'PriyankShaw8');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.querySelectorAll('.import-game').length === 10);
  for (const [width, height] of [[280, 653], [320, 460], [360, 800], [390, 844], [430, 932], [520, 740], [700, 900], [768, 900], [1024, 768], [1440, 900], [1920, 1080]]) {
    await page.setViewport({ width, height, isMobile: true, hasTouch: true });
    assertFits(await layout(), width, height);
    await page.evaluate(() => document.querySelector('.import-body').scrollTo({ top: 10000, left: 10000 }));
    assert.equal(await page.$eval('.import-body', body => body.scrollLeft), 0, 'Long player names cannot force sideways scrolling');
    if (width === 390) await page.screenshot({ path: '../artifacts/mobile-import-games.png', fullPage: false });
    await page.evaluate(() => document.querySelector('.import-body').scrollTo({ top: 0, left: 0 }));
    await page.evaluate(() => [...document.querySelectorAll('.import-tabs button')].find(button => button.textContent.includes('Paste')).click());
    await page.waitForSelector('textarea');
    assertFits(await layout(), width, height);
    await page.evaluate(() => [...document.querySelectorAll('.import-tabs button')].find(button => button.textContent.includes('Chess.com')).click());
  }
  await page.setViewport({ width: 320, height: 740, isMobile: true, hasTouch: true });
  await page.select('[aria-label="Chess platform"]', 'lichess');
  await page.click('.import-online-form button');
  await page.waitForFunction(() => document.querySelectorAll('.import-game').length === 10);
  assertFits(await layout(), 320, 740);
  await page.$eval('[aria-label="Player username"]', input => { input.value = ''; });
  await page.type('[aria-label="Player username"]', 'missing');
  await page.keyboard.press('Enter');
  await page.waitForSelector('.import-error');
  assertFits(await layout(), 320, 740);
  assert.deepEqual(fetches, ['/api/games/chesscom/PriyankShaw8', '/api/games/lichess/PriyankShaw8', '/api/games/lichess/missing']);
  assert.equal(sampleRequests, 0, 'No sample-game request on startup or import');
  await page.click('[aria-label="Close import"]');
  assert.equal(await page.$('.import-modal'), null);
  assert.deepEqual(errors, []);
  console.log('PASS: two import tabs, no classics request, 11 screen sizes (280–1920px), both providers, long player names/errors, usable controls, and no horizontal scrolling inside or outside import.');
} catch (error) {
  await page.screenshot({ path: '../artifacts/mobile-import-debug.png', fullPage: true });
  throw error;
} finally { await browser.close(); }
