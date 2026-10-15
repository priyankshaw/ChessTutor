import assert from 'node:assert/strict';
import puppeteer from 'puppeteer-core';
import { Chess } from 'chess.js';

const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox'] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 1000 });
await page.evaluateOnNewDocument(() => localStorage.setItem('chesstutor_settings', JSON.stringify({ soundEnabled: false })));
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const modes = { popular: 'fail', search: 'success', explore: 'success' };
const calls = { popular: 0, search: 0, explore: 0 };
const delayed = [];
const opening = name => ({ id: name, eco: 'C20', name, moves_str: '1. e4 e5', san_list: ['e4', 'e5'] });
function explore(history) {
  const board = new Chess();
  for (const san of history) board.move(san);
  const san = history.length === 0 ? 'e4' : history.length === 1 ? 'e5' : null;
  const candidates = [];
  if (san) {
    const trial = new Chess(board.fen()); const move = trial.move(san);
    candidates.push({ san, from_square: move.from, to_square: move.to, variation_name: 'Fixture continuation', popularity_pct: 100 });
  }
  return { history_san: history, fen: board.fen(), opening: { eco: 'C20', name: 'Fixture opening' }, candidate_moves: candidates };
}
await page.setRequestInterception(true);
page.on('request', request => {
  const match = /\/api\/openings\/(popular|search|explore)/.exec(request.url());
  if (!match) { request.continue(); return; }
  const kind = match[1]; calls[kind]++;
  if (modes[kind] === 'delay') { delayed.push(request); return; }
  if (modes[kind] === 'network') { request.abort('failed'); return; }
  if (modes[kind] === 'fail') { request.respond({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: `${kind} unavailable.` }) }); return; }
  const body = kind === 'explore' ? explore(JSON.parse(request.postData()).history_san) : [opening(kind === 'search' ? 'Search fixture' : 'Popular fixture')];
  request.respond({ status: 200, contentType: 'application/json', body: JSON.stringify(body) });
});
const click = text => page.evaluate(label => {
  const button = [...document.querySelectorAll('button')].find(node => node.textContent.trim() === label);
  if (!button || button.disabled) throw new Error(`Unavailable button: ${label}`);
  button.click();
}, text);
const chooseLine = name => page.evaluate(label => [...document.querySelectorAll('button')].find(node => node.textContent.includes(label)).click(), name);
const waitError = () => page.waitForSelector('[role="alert"]');
const noLoading = async () => {
  await page.waitForFunction(() => !document.querySelector('[role="status"]'));
  assert.equal(await page.$('[role="status"]'), null, 'A failure clears loading');
};
const move = async (from, to) => { await page.click(`[data-square="${from}"]`); await page.click(`[data-square="${to}"]`); };

try {
  await page.goto(process.env.TEST_URL || 'http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
  await page.evaluate(() => [...document.querySelectorAll('.welcome-actions button')].find(node => node.querySelector('strong')?.textContent === 'Opening Explorer').click());
  await waitError(); await noLoading();
  assert.deepEqual(calls, { popular: 1, search: 0, explore: 0 });
  assert.ok(await page.$eval('[role="alert"]', node => node.textContent.includes('popular unavailable')));
  assert.doesNotMatch(await page.$eval('.workspace-panel', node => node.textContent), /No openings found/);
  modes.popular = 'success';
  await click('Retry openings');
  await page.waitForFunction(() => document.querySelector('.workspace-panel')?.textContent.includes('Popular fixture'));
  assert.deepEqual(calls, { popular: 2, search: 0, explore: 0 }, 'Directory retry touches no hidden request');

  modes.search = 'network';
  await page.type('input[placeholder^="Search all openings"]', 'Sicilian');
  await waitError(); await noLoading();
  modes.search = 'success';
  const beforeSearchRetry = { ...calls };
  await click('Retry openings');
  await page.waitForFunction(() => document.querySelector('.workspace-panel')?.textContent.includes('Search fixture'));
  assert.deepEqual(calls, { ...beforeSearchRetry, search: beforeSearchRetry.search + 1 }, 'Search retry does not fetch popular or line data');

  modes.explore = 'fail';
  await chooseLine('Search fixture');
  await waitError(); await noLoading();
  const beforeLineRetry = { ...calls };
  modes.explore = 'success';
  await click('Retry openings');
  await page.waitForFunction(() => document.querySelector('.workspace-panel')?.textContent.includes('Fixture continuation'));
  assert.deepEqual(calls, { ...beforeLineRetry, explore: beforeLineRetry.explore + 1 }, 'Line retry does not restart hidden directory/search work');

  // A delayed line failure cannot replace the directory after navigating away.
  modes.explore = 'delay';
  await move('e2', 'e4');
  for (let attempt = 0; !delayed.length && attempt < 100; attempt++) await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(delayed.length, 1);
  await click('All lines');
  await page.waitForFunction(() => document.querySelector('.workspace-panel')?.textContent.includes('Popular fixture'));
  await delayed.shift().respond({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Old line failed.' }) }).catch(() => {});
  await new Promise(resolve => setTimeout(resolve, 100));
  assert.equal(await page.$('[role="alert"]'), null, 'Aborted hidden request cannot show a stale error');

  // Book progression still answers White's move once, after its current data arrives.
  modes.explore = 'success';
  await click('White');
  await click('Start from scratch');
  await page.waitForFunction(() => document.querySelector('.workspace-panel')?.textContent.includes('Fixture continuation'));
  await move('e2', 'e4');
  await page.waitForSelector('[data-square="e5"] img');
  assert.equal(await page.$eval('[data-square="e5"] img', img => img.alt), 'Black p');
  assert.equal(await page.$eval('[title="Forward (→)"]', button => button.disabled), true, 'Automatic reply reaches the new line end');
  assert.deepEqual(errors, []);
  console.log('PASS: directory/search/line HTTP and network failures, stopped loading, active-only retries, stale aborted errors and automatic book reply.');
} finally { await browser.close(); }
