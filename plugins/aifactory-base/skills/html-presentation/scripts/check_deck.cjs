// node check_deck.cjs <built deck folder> [--play] [--sheet contact.png]
// Fails on overflow, script errors, missing narration, broken media, sideways scroll or size budgets.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const CLIP_MB = 10, DECK_MB = 25;

(async () => {
  const args = process.argv.slice(2), deck = path.resolve(args[0] || '.');
  const sheet = args.includes('--sheet') ? args[args.indexOf('--sheet') + 1] : null;
  const url = 'file://' + path.join(deck, 'index.html'), problems = [], shots = [];
  const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  const open = async (size, hash = '') => {
    const page = await browser.newPage({ viewport: size });
    page.on('pageerror', e => problems.push('script error: ' + e.message));
    page.on('requestfailed', r => problems.push('failed to load: ' + r.url().slice(0, 120)));
    await page.goto(url + hash);
    await page.evaluate(() => document.fonts.ready);
    return page;
  };
  const page = await open({ width: 1280, height: 720 }, '#export');
  for (let n = 0; n < await page.evaluate(() => deckAPI.count); n++) {
    const slide = await page.evaluate(n => deckAPI.slide(n), n);
    if (!slide.audio) problems.push(`slide ${n + 1}: not narrated`);
    await page.evaluate(c => deckAPI.state(c), slide.say.length);
    await page.waitForTimeout(150);
    const bad = await page.evaluate(() => {
      const s = document.querySelector('.s.on'), frame = s.getBoundingClientRect(), out = [];
      const boxes = [...s.children].map(e => [e, e.getBoundingClientRect()]).filter(([, r]) => r.width && r.height);
      for (const [e, r] of boxes)
        if (r.left < frame.left - 1 || r.top < frame.top - 1 || r.right > frame.right + 1 || r.bottom > frame.bottom + 1)
          out.push(`<${e.tagName.toLowerCase()}> runs off the slide`);
      const flow = boxes.filter(([e]) => getComputedStyle(e).position === 'static');
      for (let a = 1; a < flow.length; a++)
        if (flow[a][1].top < flow[a - 1][1].bottom - 2) out.push('two blocks overlap');
      for (const e of s.querySelectorAll('*'))
        if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible') out.push('clipped text');
      for (const v of s.querySelectorAll('video')) if (v.error) out.push('video does not load: ' + v.getAttribute('src').slice(0, 60));
      for (const i of s.querySelectorAll('img')) if (!i.naturalWidth) out.push('image does not load');
      return out;
    });
    bad.forEach(b => problems.push(`slide ${n + 1}: ${b}`));
    if (sheet) shots.push((await page.screenshot()).toString('base64'));
  }
  const phone = await open({ width: 390, height: 800 });
  if (await phone.evaluate(() => document.documentElement.scrollWidth > innerWidth)) problems.push('sideways scroll at 390px');
  if (args.includes('--play') && !problems.some(p => p.includes('not narrated'))) {
    const run = await open({ width: 1200, height: 900 });
    await run.click('.play');
    await run.waitForFunction(() => document.querySelector('.play').textContent === 'Replay', null, { timeout: 45 * 60e3, polling: 500 })
      .catch(() => problems.push('Play did not reach the last slide'));
  }
  if (sheet) {
    const grid = await browser.newPage({ viewport: { width: 1320, height: 400 } });
    await grid.setContent('<body style="margin:0;background:#888;display:grid;grid-template-columns:repeat(3,436px);gap:6px">' +
      shots.map(s => `<img width=436 src="data:image/png;base64,${s}">`).join(''));
    await grid.screenshot({ path: sheet, fullPage: true });
  }
  await browser.close();
  let total = 0;
  for (const name of fs.readdirSync(deck, { recursive: true })) {
    const stat = fs.statSync(path.join(deck, name));
    if (!stat.isFile()) continue;
    total += stat.size;
    if (/\.(mp4|webm)$/.test(name) && stat.size > CLIP_MB * 1e6) problems.push(`${name} is over ${CLIP_MB} MB`);
  }
  if (total > DECK_MB * 1e6) problems.push(`deck is ${(total / 1e6).toFixed(1)} MB, over ${DECK_MB} MB`);
  console.log(problems.length ? problems.join('\n') : `ok: ${(total / 1e6).toFixed(1)} MB`);
  process.exit(problems.length ? 1 : 0);
})().catch(e => { console.error('error:', e.message); process.exit(1); });
