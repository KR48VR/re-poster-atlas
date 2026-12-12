// Trial plates, pulled apart, in the real Poster Atlas view. usage: node photo_shots.js <outdir> <id> [<id> ...]
const { chromium } = require('playwright');
(async () => {
  const [out, ...ids] = process.argv.slice(2), B = 'http://127.0.0.1:8773/'; const errs = [];
  const browser = await chromium.launch();
  for (const id of ids) {
    const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1.3334 })).newPage();
    page.on('pageerror', e => errs.push(id + ': ' + e.message));
    await page.goto(B + `posters/${id}/#x`, { waitUntil: 'load' }); await page.waitForTimeout(1800);
    await page.addStyleTag({ content: '.tags .cnt { display: none; } .tags .top { justify-content: center; }' + (process.env.NONUM ? ' .tags .num { display: none; }' : '') });
    await page.locator('.frame .pull input').evaluate(n => { n.value = 100; n.dispatchEvent(new Event('input', { bubbles: true })); }); await page.waitForTimeout(2000);
    await page.mouse.move(1200, 870);
    const top = await page.evaluate(() => Math.round(document.querySelector('.afoot')?.getBoundingClientRect().top || 620));
    await page.screenshot({ path: `${out}/${id}-apart.png`, clip: { x: 0, y: 50, width: 1440, height: Math.min(800, top - 50) } });
    await page.close();
  }
  console.log('errors:', errs.length, errs.slice(0, 3));
  await browser.close();
})();
