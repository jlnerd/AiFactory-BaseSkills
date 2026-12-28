// node export_video.cjs <built deck folder> <out.mp4> [--theme light|dark]   (1080p, H.264 + AAC, plus .srt)
// One sharp still per build step, held for its narration; demo clips are laid into place.
const { chromium } = require('playwright');
const fs = require('fs'), os = require('os'), path = require('path');
const { execFileSync } = require('child_process');
const ff = args => execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...args]);
const length = f => +execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f]);
const stamp = t => new Date(Math.round(t * 1000)).toISOString().slice(11, 23).replace('.', ',');

(async () => {
  const args = process.argv.slice(2), at = args.indexOf('--theme');
  const theme = at < 0 ? null : args.splice(at, 2)[1];
  const [deck, out] = args.map(p => path.resolve(p));
  if (!out || ![null, 'light', 'dark'].includes(theme))
    throw new Error('usage: node export_video.cjs <built deck folder> <out.mp4> [--theme light|dark]');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'deck-'));
  const browser = await chromium.launch();
  // The deck starts as its site says; one that follows the system is filmed dark.
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5,
    colorScheme: 'dark' });
  await page.goto('file://' + path.join(deck, 'index.html') + '#export');
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(t => { const root = document.documentElement; if (t && root.dataset.appearance) root.dataset.reportTheme = t; }, theme);
  const parts = [], subs = [];
  let clock = 0;
  for (let n = 0; n < await page.evaluate(() => deckAPI.count); n++) {
    const slide = await page.evaluate(n => deckAPI.slide(n), n);
    if (!slide.audio || slide.audio.startsWith('data:')) throw new Error('export needs a narrated folder build (no --single)');
    const clip = await page.evaluate(() => {
      const v = document.querySelector('.s.on video');
      if (!v) return null;
      const r = v.getBoundingClientRect();
      return { src: v.getAttribute('src'), from: +(v.dataset.from || 0), x: r.x, y: r.y, w: r.width, h: r.height };
    });
    const start = clip ? slide.cue[clip.from] ?? 0 : 0;
    const total = Math.max(slide.dur, clip ? start + length(path.join(deck, clip.src)) : 0) + 0.35 + slide.hold;
    const list = [];
    for (let c = 0; c < slide.cue.length; c++) {
      await page.evaluate(c => deckAPI.state(c), c);
      const png = path.join(tmp, `${n}-${c}.png`);
      await page.screenshot({ path: png });
      const end = c + 1 < slide.cue.length ? slide.cue[c + 1] : total;
      list.push(`file '${png}'`, `duration ${(end - (c ? slide.cue[c] : 0)).toFixed(3)}`);
      const stop = c + 1 < slide.cue.length ? end : slide.dur;
      subs.push(`${subs.length + 1}\n${stamp(clock + slide.cue[c])} --> ${stamp(clock + stop)}\n${slide.say[c]}\n`);
    }
    list.push(list[list.length - 2]);
    fs.writeFileSync(path.join(tmp, `${n}.txt`), list.join('\n'));
    const inputs = ['-f', 'concat', '-safe', '0', '-i', path.join(tmp, `${n}.txt`), '-i', path.join(deck, slide.audio)];
    let video = '[0:v]fps=30,format=yuv420p[v]';
    if (clip) {
      const even = x => 2 * Math.round(x * 1.5 / 2);
      inputs.push('-i', path.join(deck, clip.src));
      video = `[2:v]scale=${even(clip.w)}:${even(clip.h)}:force_original_aspect_ratio=decrease,` +
        `pad=${even(clip.w)}:${even(clip.h)}:(ow-iw)/2:(oh-ih)/2,fps=30,tpad=start_duration=${start}:start_mode=clone[c];` +
        `[0:v]fps=30[s];[s][c]overlay=${even(clip.x)}:${even(clip.y)}:eof_action=repeat,format=yuv420p[v]`;
    }
    const part = path.join(tmp, `${n}.mp4`);
    ff([...inputs, '-filter_complex', `${video};[1:a]apad[a]`, '-map', '[v]', '-map', '[a]', '-t', total.toFixed(3),
      '-c:v', 'libx264', '-crf', '21', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2', part]);
    parts.push(`file '${part}'`);
    clock += length(part);
  }
  await browser.close();
  fs.writeFileSync(path.join(tmp, 'all.txt'), parts.join('\n'));
  ff(['-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'all.txt'), '-c:v', 'copy',
    '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-movflags', '+faststart', out]);
  fs.writeFileSync(out.replace(/\.mp4$/, '') + '.srt', subs.join('\n'));
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`${out}: ${length(out).toFixed(1)} s, ${(fs.statSync(out).size / 1e6).toFixed(1)} MB`);
})().catch(e => { console.error('error:', e.message); process.exit(1); });
