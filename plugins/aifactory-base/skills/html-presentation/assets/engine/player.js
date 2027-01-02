// Deck player. DATA = {slides:[{say:[sentences], cue:[seconds], dur, hold, audio}]}
const DATA = JSON.parse(document.getElementById('deck-data').textContent);
const $ = s => document.querySelector(s), S = [...document.querySelectorAll('.s')], audio = new Audio();
const segs = [...document.querySelectorAll('.prog button')], narrated = DATA.slides.some(s => s.audio);
let i = 0, playing = false, paused = false, ended = false, token = 0, cueNo = -1, vstate = 'none', vt = 0, quiet = 0;
let speed = 1;
try { const saved = parseFloat(localStorage.getItem('deck-speed')); if (saved > 0) speed = saved; } catch {}
const applySpeed = () => { audio.preservesPitch = true; audio.playbackRate = speed; };
const vid = () => S[i].querySelector('video');
function fit() {
  const w = $('.stagewrap');
  if (w.clientWidth) $('.stage').style.transform = `scale(${Math.min(w.clientWidth / 1280, w.clientHeight / 720)})`;
}
function reveal(c) { S[i].querySelectorAll('.at').forEach(a => a.classList.toggle('in', +a.dataset.at <= c)); }
function mark() {
  [...$('.notes p').children].forEach((x, k) => x.classList.toggle('cur', k === cueNo));
  $('.cc').textContent = DATA.slides[i].say[cueNo] || '';
}
function show() {
  S.forEach((s, k) => { s.classList.toggle('on', k === i); if (k !== i) s.querySelector('video')?.pause(); });
  reveal(-1); cueNo = -1;
  $('.num').textContent = `${i + 1} / ${S.length}`;
  $('.notes p').replaceChildren(...DATA.slides[i].say.map(t => Object.assign(document.createElement('span'), { textContent: t + ' ' })));
  segs.forEach((b, k) => b.firstChild.style.setProperty('--p', k < i ? '100%' : '0%'));
  mark();
}
function label() { $('.play').textContent = playing ? 'Pause' : ended ? 'Replay' : 'Play'; document.body.classList.toggle('playing', playing || paused); }
function go(n) {
  n = Math.max(0, Math.min(S.length - 1, n));
  if (n === i) return;
  token++; audio.pause(); vid()?.pause(); i = n; paused = ended = false; show(); label();
  if (playing) start();
}
function pause() { playing = false; paused = true; token++; audio.pause(); vid()?.pause(); label(); }
function play() {
  if (!narrated) return;
  playing = true;
  if (paused) { paused = false; label(); if (DATA.slides[i].audio) { applySpeed(); audio.play().catch(pause); } if (vstate === 'run') vid().play(); return loop(); }
  if (ended) { ended = false; i = 0; show(); }
  label(); start();
}
function start() {
  const v = vid(), s = DATA.slides[i];
  vstate = v ? 'wait' : 'none'; quiet = 0;
  if (v) { v.currentTime = 0; v.onended = v.onerror = () => vstate = 'done'; }
  if (s.audio) { audio.src = s.audio; applySpeed(); audio.play().catch(pause); }
  else { audio.pause(); audio.removeAttribute('src'); }
  loop();
}
function loop() {
  const tk = ++token; let last = performance.now();
  const step = now => {
    if (tk !== token || !playing) return;
    const dt = now - last; last = now;
    const s = DATA.slides[i], v = vid();
    if (!s.audio) {
      const target = Math.max(1000, 1000 * (s.hold || 8));
      quiet += dt;
      segs[i].firstChild.style.setProperty('--p', Math.min(100, 100 * quiet / target).toFixed(1) + '%');
      if (quiet >= target) {
        if (i < S.length - 1) { i++; show(); return start(); }
        playing = false; ended = true; token++; segs[i].firstChild.style.setProperty('--p', '100%'); return label();
      }
      return requestAnimationFrame(step);
    }
    const t = audio.currentTime;
    let c = -1; s.cue.forEach((x, k) => { if (audio.ended || t >= x - .05) c = k; });
    if (c !== cueNo) {
      cueNo = c; mark(); reveal(c);
      if (vstate === 'wait' && c >= +(v.dataset.from || 0)) { vstate = 'run'; vt = 0; v.play().catch(() => vstate = 'done'); }
    }
    if (vstate === 'run') { vt += dt; if (vt > (v.duration || 30) * 1000 + 3000) vstate = 'done'; }
    segs[i].firstChild.style.setProperty('--p', Math.min(100, 100 * t / s.dur).toFixed(1) + '%');
    if (audio.ended && (vstate === 'none' || vstate === 'done')) {
      quiet += dt;
      if (quiet > 350 + 1000 * s.hold) {
        if (i < S.length - 1) { i++; show(); return start(); }
        playing = false; ended = true; token++; segs[i].firstChild.style.setProperty('--p', '100%'); return label();
      }
    }
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
const toggle = (btn, el) => { const h = $(el).hidden = !$(el).hidden; $(btn).setAttribute('aria-pressed', !h); };
const spd = $('.spd');
if (spd) {
  if ([...spd.options].some(o => +o.value === speed)) spd.value = String(speed);
  else speed = +spd.value || 1;
  spd.disabled = !narrated;
  spd.onchange = () => { speed = +spd.value || 1; applySpeed(); try { localStorage.setItem('deck-speed', String(speed)); } catch {} };
}
$('.play').onclick = () => playing ? pause() : play();
if (!narrated) { $('.play').disabled = true; $('.play').textContent = 'Not narrated'; }
$('.prev').onclick = () => go(i - 1); $('.next').onclick = () => go(i + 1);
segs.forEach((b, k) => b.onclick = () => go(k));
$('.ccb').onclick = () => toggle('.ccb', '.cc'); $('.nb').onclick = () => toggle('.nb', '.notes');
const box = $('.deckbox'), fsBtn = $('.fs');
const nativeFs = () => document.fullscreenElement || document.webkitFullscreenElement;
const syncFs = () => {
  const on = Boolean(nativeFs()) || box.classList.contains('is-fs');
  fsBtn.textContent = on ? 'Exit full screen' : 'Full screen';
  fsBtn.setAttribute('aria-pressed', String(on));
  document.body.classList.toggle('is-fs-open', box.classList.contains('is-fs'));
  requestAnimationFrame(fit);
};
const setPseudoFs = on => { box.classList.toggle('is-fs', on); syncFs(); };
const toggleFs = () => {
  if (box.classList.contains('is-fs')) return setPseudoFs(false);
  if (nativeFs()) {
    const exit = document.exitFullscreen || document.webkitExitFullscreen;
    return exit?.call(document);
  }
  const req = box.requestFullscreen || box.webkitRequestFullscreen;
  if (!req) return setPseudoFs(true);
  try {
    const p = req.call(box);
    if (p && typeof p.catch === 'function') p.catch(() => setPseudoFs(true));
  } catch {
    setPseudoFs(true);
  }
};
fsBtn.onclick = toggleFs;
document.addEventListener('fullscreenchange', syncFs);
document.addEventListener('webkitfullscreenchange', syncFs);
addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === 'Escape' && box.classList.contains('is-fs')) { e.preventDefault(); setPseudoFs(false); }
  else if (e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); go(i + 1); }
  else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); go(i - 1); }
  else if (e.key === ' ' && !e.target.closest('button,a,select')) { e.preventDefault(); $('.play').click(); }
  else if (e.key === 'n') $('.nb').click();
  else if (e.key === 'c') $('.ccb').click();
});
new ResizeObserver(fit).observe($('.stagewrap')); fit(); show();
// Tables that would run off their slide get compact rows (measured once the fonts are in).
document.fonts.ready.then(() => S.forEach(s => {
  if (s.querySelector('table') && [...s.children].some(e => e.offsetTop < 24 || e.offsetTop + e.offsetHeight > 696)) s.classList.add('tight');
}));
// Hooks for export_video.cjs and check_deck.cjs.
window.deckAPI = {
  count: S.length,
  slide(n) { i = n; show(); return DATA.slides[n]; },
  state(c) { cueNo = c; reveal(c); mark(); },
};
if (location.hash === '#export') { document.documentElement.classList.add('export'); fit(); }
