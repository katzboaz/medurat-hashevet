#!/usr/bin/env node
// Films the deterministic lesson page made by build_video.py. Not meant to be run by hand.
//   node video_frames.js page.html frames FIRST LAST   -> concatenated JPEGs on stdout
//   node video_frames.js page.html still SECONDS OUT.jpg
const { chromium } = require('playwright');
const fs = require('fs');
const { pathToFileURL } = require('url');

(async () => {
  const [html, mode, a, b] = process.argv.slice(2);
  const browser = await chromium.launch({ args: ['--force-color-profile=srgb', '--font-render-hinting=none'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    await page.goto(pathToFileURL(html).href);
    await page.waitForFunction('window.ready === true', null, { timeout: 30000 });
    const cdp = await page.context().newCDPSession(page);
    const shot = async (quality) => Buffer.from((await cdp.send('Page.captureScreenshot',
      { format: 'jpeg', quality, optimizeForSpeed: true })).data, 'base64');

    if (mode === 'still') {
      await page.evaluate((t) => window.setTime(t), Number(a));
      // report which fonts Chromium really used for the text on screen
      await cdp.send('DOM.enable');
      await cdp.send('CSS.enable');
      const { root } = await cdp.send('DOM.getDocument', { depth: -1 });
      const { nodeIds } = await cdp.send('DOM.querySelectorAll', { nodeId: root.nodeId, selector: '.fit, .series, .fit span' });
      const fonts = new Set();
      for (const nodeId of nodeIds) {
        const r = await cdp.send('CSS.getPlatformFontsForNode', { nodeId });
        for (const f of r.fonts) fonts.add(`${f.familyName}${f.isCustomFont ? '' : ' (SYSTEM FALLBACK)'}`);
      }
      console.error('fonts used: ' + [...fonts].sort().join(', '));
      fs.writeFileSync(b, await shot(88));
    } else {
      let last = null, key = null, filmed = 0;
      for (let f = Number(a); f < Number(b); f++) {
        const k = await page.evaluate((t) => window.setTime(t), f / 25);
        if (k !== key || !last) { last = await shot(92); key = k; filmed++; }
        if (!process.stdout.write(last)) await new Promise((res) => process.stdout.once('drain', res));
      }
      console.error(`filmed ${filmed} of ${Number(b) - Number(a)}`);
    }
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
