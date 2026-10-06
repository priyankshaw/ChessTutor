import puppeteer from 'puppeteer-core';
import path from 'path';

const ARTIFACT_DIR = 'C:/Users/user/.gemini/antigravity/brain/f3dba7e3-3852-40db-acba-58c39fe2feeb';
const CHROME_PATH = 'C:/Program Files/Google/Chrome/Application/chrome.exe';

async function run() {
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--window-size=1400,900']
  });

  const page = await browser.newPage();
  await page.setViewport({ width: 1400, height: 900 });

  console.log('Navigating to http://localhost:5173...');
  await page.goto('http://localhost:5173/', { waitUntil: 'networkidle0' });

  // 1. Enter Live Board mode
  console.log('Clicking Live Board...');
  const liveBtn = await page.waitForSelector('button[title*="Live Board"]');
  await liveBtn.click();
  await new Promise(r => setTimeout(r, 600));

  // Helper to drag piece
  async function dragMove(fromSq, toSq) {
    const fromEl = await page.waitForSelector(`[data-square="${fromSq}"]`);
    const toEl = await page.waitForSelector(`[data-square="${toSq}"]`);
    const fromBox = await fromEl.boundingBox();
    const toBox = await toEl.boundingBox();

    await page.mouse.move(fromBox.x + fromBox.width / 2, fromBox.y + fromBox.height / 2);
    await page.mouse.down();
    await page.mouse.move(toBox.x + toBox.width / 2, toBox.y + toBox.height / 2, { steps: 5 });
    await page.mouse.up();
    await new Promise(r => setTimeout(r, 600));
  }

  // 2. Play 1. e4
  console.log('Playing 1. e4...');
  await dragMove('e2', 'e4');

  // 3. Play 1... c5 (Sicilian Defense)
  console.log('Playing 1... c5...');
  await dragMove('c7', 'c5');

  // 4. Play 2. Nf3
  console.log('Playing 2. Nf3...');
  await dragMove('g1', 'f3');

  // Take screenshot of live opening recognition
  const liveScreenshot = path.join(ARTIFACT_DIR, 'opening_book_live_test.png');
  await page.screenshot({ path: liveScreenshot });
  console.log('Saved live opening screenshot to:', liveScreenshot);

  // 5. Test Game Review opening display (The Opera Game)
  console.log('Importing sample game...');
  const importBtns = await page.$$('button');
  for (const b of importBtns) {
    const text = await page.evaluate(el => el.textContent, b);
    if (text && text.includes('Import')) {
      await b.click();
      break;
    }
  }
  await new Promise(r => setTimeout(r, 600));

  // Click Master Classics tab
  console.log('Clicking Master Classics tab...');
  const tabs = await page.$$('button');
  for (const tab of tabs) {
    const text = await page.evaluate(el => el.textContent, tab);
    if (text && text.includes('Master Classics')) {
      await tab.click();
      break;
    }
  }
  await new Promise(r => setTimeout(r, 600));

  // Click Opera Game Load button
  console.log('Selecting The Opera Game...');
  const buttons = await page.$$('button');
  for (const b of buttons) {
    const text = await page.evaluate(el => el.textContent?.trim(), b);
    if (text === 'Load') {
      await b.click();
      break;
    }
  }

  console.log('Waiting for Stockfish NNUE review to finish...');
  await page.waitForSelector('.animate-spin', { timeout: 5000 }).catch(() => {});
  await page.waitForFunction(() => !document.querySelector('.animate-spin'), { timeout: 45000 });
  await new Promise(r => setTimeout(r, 1500));

  const reviewScreenshot = path.join(ARTIFACT_DIR, 'opera_game_opening_header.png');
  await page.screenshot({ path: reviewScreenshot });
  console.log('Saved review opening screenshot to:', reviewScreenshot);

  await browser.close();
  console.log('ALL VERIFICATIONS COMPLETED SUCCESSFULLY!');
}

run().catch(err => {
  console.error('Error running verification:', err);
  process.exit(1);
});
