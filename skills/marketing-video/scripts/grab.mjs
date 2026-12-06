// Usage: node scripts/grab.mjs <url> <outBase> [width] [height] [evalFile]
// Opens the URL in Remotion's headless Chrome (works inside the sandbox), saves a full-page PNG
// and, with evalFile, the JSON that the script returns.
import {openBrowser} from '@remotion/renderer';
import {writeFileSync, readFileSync} from 'node:fs';
const [url, out, w = '1440', h = '900', evalFile] = process.argv.slice(2);
const browser = await openBrowser('chrome', {chromiumOptions: {gl: 'swangle'}});
const page = await browser.newPage({context: () => null, logLevel: 'error', indent: false, pageIndex: 0, onBrowserLog: null, onLog: () => {}});
await page.setViewport({width: +w, height: +h, deviceScaleFactor: 2});
await page.goto({url, timeout: 45000, options: {waitUntil: 'load'}}).catch((e) => console.error('goto', e.message));
await new Promise((r) => setTimeout(r, 2500));
const cdp = page._client();
await cdp.send('Target.activateTarget', {targetId: page.target()._targetId});
const total = await page.evaluate('document.documentElement.scrollHeight');
const n = Math.min(10, Math.ceil(total / +h));
for (let i = 0; i < n; i++) {
  await page.evaluate(`window.scrollTo(0, ${i * +h})`);
  await new Promise((r) => setTimeout(r, 900));
  try {
    const shot = (await cdp.send('Page.captureScreenshot', {format: 'png'})).value;
    writeFileSync(`${out}-${String(i).padStart(2, '0')}.png`, Buffer.from(shot.data, 'base64'));
  } catch (e) { console.error('shot', i, e.message); }
}
if (evalFile) {
  const r = await page.evaluate(readFileSync(evalFile, 'utf8'));
  writeFileSync(out + '.json', JSON.stringify(r, null, 1));
}
console.log('ok', out, total);
await browser.close({silent: true});
