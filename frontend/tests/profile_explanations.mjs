import './artifacts.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import puppeteer from 'puppeteer-core';
import { explanationForSide, explanationInWords } from '../src/utils/explanationText.js';

const selections = JSON.parse(fs.readFileSync('../artifacts/profile_audit_selection.json', 'utf8'));
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox'] });
const errors = [];
let activePage;
try {
  for (const [index, selection] of selections.entries()) {
    const verified = fs.readFileSync(`../artifacts/profile_game_${index + 1}_verified.json`, 'utf8');
    const game = JSON.parse(verified);
    const page = await browser.newPage();
    activePage = page;
    page.on('pageerror', error => errors.push(error.message));
    await page.setViewport({ width: index ? 390 : 1440, height: index ? 844 : 1000 });
    await page.evaluateOnNewDocument(() => localStorage.setItem('chesstutor_settings', JSON.stringify({ depth: 16, soundEnabled: false, completeExplanation: true, usePieceNames: true })));
    await page.setRequestInterception(true);
    page.on('request', request => request.url().endsWith('/api/analyze')
      ? request.respond({ status: 200, contentType: 'application/json', body: verified }) : request.continue());
    const click = label => page.evaluate(text => [...document.querySelectorAll('button')].find(button => button.textContent.trim() === text).click(), label);
    await page.goto('http://127.0.0.1:8000', { waitUntil: 'networkidle0' });
    if (index) await page.click('[aria-label="More options"]');
    await page.click('[title="Import game"]');
    await page.waitForSelector('textarea');
    await page.focus('textarea');
    await page.keyboard.sendCharacter(selection.pgn);
    await page.waitForFunction(() => [...document.querySelectorAll('button')].some(button => button.textContent.trim() === 'Analyze Game' && !button.disabled));
    await click('Analyze Game');
    if (index) {
      await page.waitForSelector('[data-testid="start-mobile-review"]');
      await page.click('[data-testid="start-mobile-review"]');
      await page.click('[aria-label="More options"]');
    } else {
      await page.waitForFunction(() => document.body.textContent.includes('Start Move-by-Move Review'));
      await click('Coach');
    }
    await page.$eval('[title="First Move (Up Arrow)"]', button => button.click());
    await page.waitForFunction(() => !document.querySelector('[data-testid="coach-panel"]').dataset.ply);
    await page.waitForFunction(() => document.querySelector('.workspace-layout').getAnimations().every(animation => animation.playState !== 'running'));
    let cardHeight;
    for (const position of game.positions) {
      await page.$eval('[title="Next Move (Right Arrow)"]', button => button.click());
      await page.waitForFunction(ply => document.querySelector('[data-testid="coach-panel"]').dataset.ply === String(ply), {}, position.ply);
      const side = position.color === 'white' ? 'White' : 'Black';
      const text = await page.$eval('[data-testid="played-summary"]', element => element.textContent);
      if (index) assert.equal(await page.$eval('[data-testid="coach-panel"]', element => element.getAttribute('aria-label')), `${side}'s move coach`);
      else assert.ok(text.startsWith(`${side}'s move`), `${selection.id}, ${position.san}: wrong side`);
      assert.ok(!/\byour\b|Engine reply:/i.test(text), text);
      assert.equal(await page.$eval('[data-testid="played-summary"] p', element => element.textContent), explanationForSide(explanationInWords(position.explanation.complete_why_played, true), position.color));
      const height = await page.$eval('[data-testid="coach-panel"]', element => element.getBoundingClientRect().height);
      cardHeight ??= height;
      assert.equal(height, cardHeight);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (position.best_move.san !== position.san) {
        assert.ok(await page.$eval('[data-testid="best-summary"]', (element, prefix) => element.textContent.includes(prefix) && element.textContent.includes('From the position before'), index ? 'Best:' : `Better for ${side}:`));
      }
    }
    await page.close();
    console.log(`PASS: ${selection.id}, all ${game.positions.length} plies: correct actor, complete piece-name feedback, fixed card, no overflow.`);
  }
  assert.deepEqual(errors, []);
} catch (error) {
  if (activePage && !activePage.isClosed()) {
    await activePage.screenshot({ path: '../artifacts/profile-explanations-debug.png', fullPage: true });
    console.log((await activePage.$eval('body', element => element.innerText)).slice(-1800));
  }
  throw error;
} finally { await browser.close(); }
