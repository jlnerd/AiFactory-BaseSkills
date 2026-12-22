// node record_demo.cjs <steps.cjs> <out.mp4> [--size 1280x720] [--light] [--trim seconds]
// steps.cjs: module.exports = async page => { await page.goto(...); ... };
const { chromium } = require('playwright');
const fs = require('fs'), os = require('os'), path = require('path');
const { execFileSync } = require('child_process');

(async () => {
  const args = process.argv.slice(2);
  const [steps, out] = args;
  if (!out) throw new Error('usage: node record_demo.cjs <steps.cjs> <out.mp4>');
  const value = (flag, fallback) => args.includes(flag) ? args[args.indexOf(flag) + 1] : fallback;
  const [width, height] = value('--size', '1280x720').split('x').map(Number);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rec-'));
  const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: 'localhost,127.0.0.1' } : undefined;
  const browser = await chromium.launch({ proxy });
  const context = await browser.newContext({
    viewport: { width, height }, colorScheme: args.includes('--light') ? 'light' : 'dark',
    recordVideo: { dir, size: { width, height } },
  });
  await require(path.resolve(steps))(await context.newPage());
  await context.close();
  await browser.close();
  const webm = path.join(dir, fs.readdirSync(dir)[0]);
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-ss', value('--trim', '0'), '-i', webm, '-an',
    '-c:v', 'libx264', '-crf', '28', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]);
  fs.rmSync(dir, { recursive: true, force: true });
  console.log(`${out}: ${(fs.statSync(out).size / 1e6).toFixed(1)} MB`);
})().catch(e => { console.error('error:', e.message); process.exit(1); });
