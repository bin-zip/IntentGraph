// Renders the poster to PNG + PDF (2560x1600).
// Usage: node docs/poster/src/render.js zh|en
// Needs Node and Playwright with Chromium (npm i playwright && npx playwright install chromium).
// Fonts load from Google Fonts, so the machine needs network access (HTTPS_PROXY is used if set).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
(async () => {
  const lang = process.argv[2] === 'en' ? 'en' : 'zh';
  const dir = __dirname;
  const outBase = path.join(dir, '..', `IntentGraph-poster-${lang}`);
  const build = path.join(dir, '.build.html');
  fs.writeFileSync(build, fs.readFileSync(path.join(dir, 'poster.html'), 'utf8')
    .replace('__FLOW__', fs.readFileSync(path.join(dir, 'flow.json'), 'utf8')));
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch(proxy ? { proxy: { server: proxy } } : {});
  const ctx = await browser.newContext({ ignoreHTTPSErrors: !!proxy, viewport: { width: 2560, height: 1600 } });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.log('page error:', e.message));
  await page.goto('file://' + build + (lang === 'en' ? '?lang=en' : ''));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1200);
  const overflow = await page.evaluate(() => [...document.querySelectorAll('.card, .kpi, .opt, .cols > div, header > *')]
    .filter(e => e.scrollHeight > e.clientHeight + 2 || e.scrollWidth > e.clientWidth + 2)
    .map(e => e.className || e.tagName));
  if (overflow.length) console.log('warning: content overflows in', overflow);
  await page.screenshot({ path: outBase + '.png' });
  await page.pdf({ path: outBase + '.pdf', width: '2560px', height: '1600px', printBackground: true, pageRanges: '1' });
  await browser.close();
  fs.unlinkSync(build);
  console.log('wrote', outBase + '.png', 'and .pdf');
})();
