import puppeteer from 'puppeteer-core';
import path from 'path';

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

async function delay(ms) {
  return new Promise(r => setTimeout(r, ms));
}

async function run() {
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: 'new',
    defaultViewport: { width: 1400, height: 950 },
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });

  const page = await browser.newPage();
  await page.goto('http://localhost:5173/', { waitUntil: 'networkidle0' });

  // Click Opera Game to load it
  const operaBtn = await page.evaluateHandle(() => {
    const btns = Array.from(document.querySelectorAll('button'));
    return btns.find(el => el.innerText.includes('Opera Game'));
  });
  if (operaBtn) await operaBtn.asElement().click();

  console.log('Waiting for deep Stockfish review to complete (~35s)...');
  // Wait until analysis progress banner disappears
  await page.waitForFunction(() => {
    return !document.querySelector('.h-full.bg-gradient-to-r');
  }, { timeout: 60000 });
  await delay(1200);

  const artifactDir = 'C:\\Users\\user\\.gemini\\antigravity\\brain\\f3dba7e3-3852-40db-acba-58c39fe2feeb';
  const screenshotPath = path.join(artifactDir, 'opera_game_review_final.png');
  await page.screenshot({ path: screenshotPath, fullPage: false });
  console.log('Saved final review screenshot to:', screenshotPath);

  // Click 'Start Move-by-Move Review'
  await page.evaluate(() => {
    const btns = Array.from(document.querySelectorAll('button'));
    const startBtn = btns.find(b => b.innerText.includes('START MOVE-BY-MOVE REVIEW') || b.innerText.includes('Start Move-by-Move Review'));
    if (startBtn) startBtn.click();
  });
  await delay(1000);

  // Navigate to move 10 (10. Nxb5 Brilliant sacrifice!)
  await page.evaluate(() => {
    const btns = Array.from(document.querySelectorAll('button'));
    const nxb5 = btns.find(b => b.innerText.includes('Nxb5'));
    if (nxb5) nxb5.click();
  });
  await delay(1000);

  const brilliantScreenshotPath = path.join(artifactDir, 'opera_game_brilliant_nxb5.png');
  await page.screenshot({ path: brilliantScreenshotPath, fullPage: false });
  console.log('Saved Brilliant Nxb5 screenshot to:', brilliantScreenshotPath);

  await browser.close();
}

run();
