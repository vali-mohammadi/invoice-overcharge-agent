// The audio clock and the call's own overlay, for a world that replays a recorded phone call (scenario 3).
// The world's time IS the audio's currentTime: the scene never keeps a clock of its own, so picture and sound cannot drift.
// Pause, seek and the end all come from the <audio> element. Browsers block sound until a click, so the page opens on the
// opening still (time 0) with one play button over the scene.
//   ?t=42.5   shows that moment, paused, without the big button (for screenshots); play then starts the sound there.
//   ?still    shows the kit's declared still, without the big button, until play is pressed.
//   ?inspect  (the kit's checks and seeking) uses the kit's clock and loads no audio.
// Also here: the panel of look-alike customers the lookup returned, the small honest line under the caption
// (what the line heard, the cut hold), and the credit line (whose voices, where the numbers come from).
export function mountCall(L, call, { credit = '' } = {}) {
  const query = typeof location !== 'undefined' ? location.search : '?inspect';
  const params = new URLSearchParams(query), inspect = params.has('inspect');
  const fixed = params.has('t') && Number.isFinite(Number(params.get('t'))) ? Math.max(0, Number(params.get('t'))) : null;
  const C = { inspect, fixed, still: params.has('still'), started: false, audio: null, end: call.audio_seconds, note: null, matchOn: null, right: null };
  if (!L || typeof document === 'undefined') return C;
  document.documentElement.classList.add('wl-call');
  const style = document.createElement('style');
  style.textContent = `
  @media(max-width:600px){html.wl-call:not(.embedded) #stage{aspect-ratio:9/16}}
  html.wl-call:not(.inspect) .controls #pause,html.wl-call:not(.inspect) .controls #reset,html.wl-call:not(.inspect) .controls #rate,html.wl-call:not(.inspect) .controls label[for=rate]{display:none}
  #stage .wl-player{flex:0 0 100%;display:flex;align-items:center;gap:8px;background:rgba(255,255,255,.92);border:1px solid #e4dccb;border-radius:9px;padding:4px 10px 4px 4px;max-width:520px}
  #stage .wl .wl-pp{width:30px;height:30px;border-radius:50%;background:#17181c;color:#fff;font-size:12px;line-height:30px;text-align:center;flex:none}
  #stage .wl-player input{flex:1;min-width:60px;accent-color:#e2553d;pointer-events:auto;margin:0}
  #stage .wl-player span{font-size:11.5px;font-weight:600;color:#55524a;font-variant-numeric:tabular-nums;flex:none}
  #stage .wl-credit{flex:0 0 100%;font-size:11px;font-weight:600;color:#8a8478;line-height:1.35}
  #stage .wl .wl-big{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);display:flex;flex-direction:column;align-items:center;gap:8px;
    background:rgba(255,255,255,.94);border:1px solid #e4dccb;border-radius:16px;padding:14px 20px;box-shadow:0 6px 24px rgba(0,0,0,.14);z-index:3}
  #stage .wl .wl-big i{width:58px;height:58px;border-radius:50%;background:#e2553d;color:#fff;font-style:normal;font-size:24px;line-height:58px;text-align:center;padding-left:4px}
  #stage .wl .wl-big b{font-size:15px;color:#17181c}
  #stage .wl .wl-big small{font-size:12px;font-weight:600;color:#8a8478}
  #stage .wl-big[hidden],#stage .wl-match[hidden]{display:none}
  #stage .wl-match{position:absolute;width:310px;background:rgba(255,255,255,.95);border:1px solid #e4dccb;border-radius:12px;padding:8px 10px 9px;
    box-shadow:0 2px 10px rgba(60,45,20,.1);font-size:12px;line-height:1.3;transition:opacity .5s;pointer-events:none}
  #stage .wl-match em{display:block;font-style:normal;font-size:11.5px;font-weight:700;color:#8a6540;margin-bottom:5px}
  #stage .wl-match div{display:flex;justify-content:space-between;gap:8px;padding:3px 6px;border-radius:6px;border:1px solid transparent;transition:opacity .6s,background .6s}
  #stage .wl-match div span{color:#8a8478;font-weight:600;white-space:nowrap}
  #stage .wl-match div b{font-weight:700;color:#17181c;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #stage .wl-match div.right{background:#e3f3e7;border-color:#4fb86a}
  #stage .wl-match div.out{opacity:.35}
  @media(max-width:700px){
    #stage .wl .wl-big{top:25%;flex-direction:row;white-space:nowrap;padding:7px 10px}
    #stage .wl .wl-big i{width:34px;height:34px;line-height:34px;font-size:16px}
    #stage .wl-match{width:calc(100% - 28px);font-size:11px;padding:6px 8px 7px}#stage .wl-match em{font-size:10.5px;margin-bottom:3px}#stage .wl-match div{padding:2px 6px}#stage .wl-credit{font-size:9.5px}#stage .wl-player span{font-size:10px}#stage .wl .wl-pp{width:26px;height:26px;line-height:26px}}
  `;
  document.head.append(style);
  if (inspect) document.documentElement.classList.add('inspect');
  const layer = L.cap.parentElement, chips = layer.querySelector('.wl-chips');

  // ---- the panel of look-alike customers, as the lookup returned them
  const match = document.createElement('div'); match.className = 'wl-match'; match.hidden = true;
  const head = document.createElement('em'); head.textContent = `Heard "${call.lookup.heard}": ${call.lookup.matches.length} near matches`;
  match.append(head);
  const rows = call.lookup.matches.map(m => {
    const row = document.createElement('div'), name = document.createElement('b'), town = document.createElement('span');
    name.textContent = m.company; town.textContent = m.town; row.append(name, town); match.append(row); return row;
  });
  layer.append(match); C.match = match; C.rows = rows;

  // ---- credit: whose voices, where the numbers come from
  if (credit) { const c = document.createElement('div'); c.className = 'wl-credit'; c.textContent = credit; chips.append(c); }
  if (inspect) return C;

  // ---- the sound, the big play button, and a small player row (play/pause, seek, time)
  const audio = new Audio(); audio.preload = 'auto'; audio.src = call.audio; C.audio = audio;
  const fmt = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const big = document.createElement('button'); big.type = 'button'; big.className = 'wl-big';
  const icon = document.createElement('i'); icon.textContent = '▶'; const label = document.createElement('b'); label.textContent = 'Play the call';
  const hint = document.createElement('small'); hint.textContent = `${fmt(call.audio_seconds)}, with sound`;
  big.append(icon, label, hint); big.setAttribute('aria-label', 'Play the call with sound'); big.hidden = fixed !== null || C.still; layer.append(big);
  const row = document.createElement('div'); row.className = 'wl-player';
  const pp = document.createElement('button'); pp.type = 'button'; pp.className = 'wl-pp'; pp.textContent = '▶'; pp.setAttribute('aria-label', 'Play');
  const seek = document.createElement('input'); seek.type = 'range'; seek.min = 0; seek.max = call.audio_seconds; seek.step = .1; seek.value = fixed ?? 0; seek.setAttribute('aria-label', 'Position in the call');
  const time = document.createElement('span'); time.textContent = `${fmt(fixed ?? 0)} / ${fmt(call.audio_seconds)}`;
  row.append(pp, seek, time); chips.prepend(row);
  const play = () => { if (!C.started && fixed !== null && audio.currentTime < .01) audio.currentTime = fixed; C.started = true; audio.play().catch(() => {}); };
  big.addEventListener('click', () => { if (audio.ended) audio.currentTime = 0; play(); });
  pp.addEventListener('click', () => (audio.paused ? play() : audio.pause()));
  seek.addEventListener('input', () => { C.started = true; audio.currentTime = Number(seek.value); C.sync(); });
  if (fixed !== null) audio.addEventListener('loadedmetadata', () => { if (!C.started) audio.currentTime = fixed; }, { once: true });
  const state = () => {
    pp.textContent = audio.paused ? '▶' : '❚❚'; pp.setAttribute('aria-label', audio.paused ? 'Play' : 'Pause');
    big.hidden = !(audio.ended || (!C.started && fixed === null && !C.still)); if (audio.ended) { icon.textContent = '↺'; label.textContent = 'Play again'; }
  };
  for (const e of ['play', 'pause', 'ended']) audio.addEventListener(e, state);
  // The HTML follows the audio on its own as well, so captions keep going where the kit does not render (reduced motion).
  const follow = () => { C.sync(); if (!audio.paused) requestAnimationFrame(follow); };
  audio.addEventListener('play', () => requestAnimationFrame(follow)); audio.addEventListener('seeked', () => C.sync());
  C.showTime = t => { if (document.activeElement !== seek) seek.value = t; time.textContent = `${fmt(t)} / ${fmt(call.audio_seconds)}`; };
  addEventListener('pagehide', () => audio.pause());
  window.__worldCall = C; // for scripts/world/call_shots.mjs (click test: the audio and the picture agree)
  return C;
}

// The one clock: the audio's position. Kit clock only under ?inspect; a fixed moment under ?t= until play is pressed.
export function callTime(C, clock, duration) {
  if (C.inspect || !C.audio) return C.fixed ?? clock;
  if (!C.started && C.still) return clock; // ?still: the kit's declared still, as in scenarios 1 and 2
  const t = !C.started && C.fixed !== null ? C.fixed : C.audio.currentTime;
  return Math.min(Math.max(0, t), duration - .02);
}

// Per frame: the honest line under the caption and the look-alike panel. `at` = where the panel points (screen %).
export function updateCall(C, L, call, t, anchor) {
  if (!L || !C.match) return;
  const note = call.notes.find(n => t >= n.at && t < n.to);
  const text = note ? note.text : '';
  if (text !== C.note) { C.note = text; L.real.textContent = text; }
  const on = t >= call.lookup.at && t < call.check.at + 2.5;
  if (on !== C.matchOn) { C.matchOn = on; C.match.hidden = !on; }
  const right = t >= call.lookup.confirmed_at;
  if (right !== C.right) { C.right = right; C.rows.forEach((r, i) => { r.className = !right ? '' : i === call.lookup.right ? 'right' : 'out'; }); }
  if (on) {
    // Beside the caption when there is room (wide), under it when there is not (phone).
    const stage = L.stage, w = stage.clientWidth, cap = L.cap, pw = C.match.offsetWidth || 310;
    if (w - (cap.offsetLeft + cap.offsetWidth) > pw + 28) { C.match.style.left = ''; C.match.style.right = '14px'; C.match.style.top = (anchor ? Math.max(12, anchor[1] * stage.clientHeight / 100 - 150) : 12) + 'px'; }
    else { C.match.style.right = ''; C.match.style.left = Math.max(14, w - pw - 14) + 'px'; C.match.style.top = (cap.offsetTop + cap.offsetHeight + 8) + 'px'; }
  }
  if (C.showTime && C.audio) C.showTime(C.started || C.fixed === null ? C.audio.currentTime : C.fixed);
}
