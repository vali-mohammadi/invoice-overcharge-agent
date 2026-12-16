// Our thin layer on top of the Diorama Worlds kit: story caption, numbered dots,
// name chips and a detail card. This copy adds two things for worlds replayed from a run log:
// a small line with the real seconds under the caption, and a fixed chip with model, real time, cost and result.
// The result in that chip stays hidden ("running…") until the story reaches its result step (foot.from, in loop seconds).
// On a phone the stage is made taller than the kit's square, so the caption sits above the scene and the chips below it,
// and a dot whose part has a `clear` point (the top of a head) is kept a few pixels above that point.
// For a recorded call (scenario 3) a beat may also carry a step-bar index and a speaker ("Dave", "Agent"), shown as a
// small label before the subtitle; beats without a speaker are narration, in a muted colour. See call.js.
export function mountLayer(parts, steps = 6, paper = '#f6f1e7', foot = null) {
  if (typeof document === 'undefined') return null;
  const stage = document.querySelector('#stage');
  if (!stage) return null;
  const style = document.createElement('style');
  style.textContent = `
  html,body{background:${paper}!important}#stage{background:${paper}!important}
  .footnote{border-color:#e4dccb!important}
  #stage .wl{position:absolute;inset:0;pointer-events:none;font-family:Inter,-apple-system,"Segoe UI",sans-serif}
  #stage .wl button{min-height:0;border:0;background:none;padding:0;font:inherit;color:#17181c;cursor:pointer;pointer-events:auto}
  #stage .wl .wl-dot{position:absolute;transform:translate(-50%,-50%);width:22px;height:22px;border-radius:50%;background:#fff;border:2px solid #17181c;
    font-size:11px;font-weight:700;line-height:18px;text-align:center;box-shadow:0 1px 4px rgba(0,0,0,.3)}
  #stage .wl .wl-dot::after{content:"";position:absolute;inset:-9px}
  #stage .wl [aria-pressed="true"]{background:#e2553d;border-color:#e2553d;color:#fff}
  #stage .wl button:focus-visible{outline:2px solid #17181c;outline-offset:3px}
  #stage .wl-cap{position:absolute;left:14px;top:12px;max-width:min(600px,calc(100% - 28px));font-size:16px;font-weight:600;color:#17181c;line-height:1.38;
    background:rgba(255,255,255,.9);border:1px solid #e4dccb;border-radius:12px;padding:10px 14px 12px;box-shadow:0 2px 10px rgba(60,45,20,.08)}
  #stage .wl-steps{display:flex;gap:4px;margin-bottom:7px}
  #stage .wl-steps i{flex:1;height:4px;border-radius:2px;background:#e4dccb;max-width:44px}
  #stage .wl-steps i.on{background:#e2553d}
  #stage .wl-steps i.done{background:#17181c}
  #stage .wl-who{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:#fff;border-radius:999px;padding:1px 8px;margin-right:7px;vertical-align:2px;background:#2c7d7a}
  #stage .wl-who.dave{background:#c2452f}
  #stage .wl-cap .wl-said{display:inline}
  #stage .wl-cap .wl-narr{color:#55524a;font-weight:600}
  #stage .wl-real{display:block;margin-top:4px;font-size:11px;font-weight:600;letter-spacing:.02em;color:#8a8478}
  #stage .wl-footrow{flex:0 0 100%;display:flex}
  #stage .wl-foot{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:center;max-width:100%;font-size:11.5px;font-weight:600;color:#55524a;
    background:rgba(255,255,255,.92);border:1px solid #e4dccb;border-radius:9px;padding:5px 10px}
  #stage .wl-foot b{font-weight:700;color:#17181c}
  #stage .wl-foot .wl-res{color:#fff;background:#c2452f;border-radius:999px;padding:2px 9px}
  #stage .wl-foot .wl-res.good{background:#2f8f4e}
  #stage .wl-foot .wl-res.wait{background:#ece6d8;color:#6f6a5f}
  #stage .wl-chips{position:absolute;left:12px;right:12px;bottom:10px;display:flex;flex-wrap:wrap;gap:6px}
  #stage .wl .wl-chip{font-size:12px;font-weight:600;border:1px solid #deded8;border-radius:999px;padding:5px 10px 5px 6px;background:#fff;display:flex;align-items:center;gap:6px}
  #stage .wl .wl-chip[aria-pressed="true"]{background:#e2553d;border-color:#e2553d;color:#fff}
  #stage .wl-chip i{font-style:normal;width:18px;height:18px;border-radius:50%;background:#17181c;color:#fff;font-size:10px;line-height:18px;text-align:center}
  #stage .wl-chip[aria-pressed="true"] i{background:#fff;color:#e2553d}
  #stage .wl-card{position:absolute;right:16px;bottom:52px;width:min(310px,calc(100% - 32px));background:#fff;border:1px solid #e4dccb;border-radius:12px;
    padding:14px 16px;box-shadow:0 6px 24px rgba(0,0,0,.12);pointer-events:auto}
  #stage .wl-card[hidden]{display:none}
  #stage .wl-card b{display:block;font-size:16px;color:#17181c}
  #stage .wl-card em{display:inline-block;font-style:normal;font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#e2553d;margin-bottom:4px}
  #stage .wl-card p{margin:6px 0 0;font-size:14px;line-height:1.5;color:#3d3d39;max-width:none}
  #stage .wl .wl-card .wl-x{position:absolute;right:6px;top:4px;font-size:18px;padding:4px 8px;color:#8a8a84}
  @media(max-width:700px){#stage .wl-cap{font-size:13px}#stage .wl .wl-chip{font-size:10px;padding:3px 7px 3px 4px}#stage .wl-card{bottom:84px}#stage .wl-foot{font-size:10px}#stage .wl .wl-dot{width:17px;height:17px;font-size:9px;line-height:13px}}
  @media(max-width:600px){html:not(.embedded) #stage{aspect-ratio:5/8}#stage .wl-card{bottom:10px;z-index:2}}
  `;
  document.head.append(style);
  const layer = document.createElement('div'); layer.className = 'wl';
  const bar = document.createElement('div'); bar.className = 'wl-steps'; for (let i = 0; i < steps; i++) bar.append(document.createElement('i'));
  const line = document.createElement('div');
  const cap = document.createElement('div'); cap.className = 'wl-cap'; cap.setAttribute('aria-live', 'polite');
  const card = document.createElement('div'); card.className = 'wl-card'; card.hidden = true;
  const chips = document.createElement('div'); chips.className = 'wl-chips';
  const real = document.createElement('span'); real.className = 'wl-real';
  cap.append(bar, line, real); layer.append(cap, card, chips);
  if (foot) {
    const chip = document.createElement('div'); chip.className = 'wl-foot';
    const model = document.createElement('b'); model.textContent = foot.model;
    const time = document.createElement('span'); time.textContent = foot.time;
    const cost = document.createElement('span'); cost.textContent = foot.cost;
    const result = document.createElement('span'); result.className = 'wl-res wait'; result.textContent = foot.wait || 'running…';
    foot.el = result;
    const row = document.createElement('div'); row.className = 'wl-footrow'; chip.append(model, time, cost, result); row.append(chip); chips.append(row);
  }
  let current = -1; const dots = [], tags = [];
  const show = index => {
    current = index === current ? -1 : index;
    [...dots, ...tags].forEach(b => b.setAttribute('aria-pressed', 'false'));
    card.hidden = current < 0; if (current < 0) return;
    dots[current].setAttribute('aria-pressed', 'true'); tags[current].setAttribute('aria-pressed', 'true');
    const part = parts[current], kind = document.createElement('em'), name = document.createElement('b'), text = document.createElement('p'), close = document.createElement('button');
    kind.textContent = part.kind; name.textContent = part.name; text.textContent = part.text;
    close.type = 'button'; close.className = 'wl-x'; close.textContent = '×'; close.setAttribute('aria-label', 'Close'); close.addEventListener('click', () => show(current));
    card.replaceChildren(close, kind, name, text);
  };
  parts.forEach((part, i) => {
    const dot = document.createElement('button'); dot.type = 'button'; dot.className = 'wl-dot'; dot.textContent = String(i + 1);
    dot.setAttribute('aria-label', part.name); dot.setAttribute('aria-pressed', 'false'); dot.addEventListener('click', () => show(i));
    const tag = document.createElement('button'); tag.type = 'button'; tag.className = 'wl-chip'; tag.setAttribute('aria-pressed', 'false');
    const n = document.createElement('i'); n.textContent = String(i + 1); tag.append(n, part.name); tag.addEventListener('click', () => show(i));
    layer.append(dot); chips.append(tag); dots.push(dot); tags.push(tag);
  });
  stage.append(layer);
  return { cap, bar, line, real, dots, stage, foot, done: null, beat: -1 };
}

export function updateLayer(L, t, beats, parts, camera, v) {
  if (!L) return;
  let beat = 0; for (let i = 0; i < beats.length; i++) if (t >= beats[i][0]) beat = i;
  if (beat !== L.beat) {
    // A beat is [at, text, real line, step-bar index (default: the beat itself), speaker (optional, for a call)].
    const [, text, real, chapter = beat, who] = beats[beat];
    L.beat = beat; L.real.textContent = real || '';
    if (beats.some(b => b[4] !== undefined)) {
      const said = document.createElement('span'); said.className = who ? 'wl-said' : 'wl-said wl-narr'; said.textContent = text;
      if (who) { const tag = document.createElement('b'); tag.className = 'wl-who' + (who === 'Dave' ? ' dave' : ''); tag.textContent = who; L.line.replaceChildren(tag, said); }
      else L.line.replaceChildren(said);
    } else L.line.textContent = text;
    [...L.bar.children].forEach((el, i) => { el.className = i < chapter ? 'done' : i === chapter ? 'on' : ''; });
  }
  // The result appears only once the story has reached its result step. Before that the chip gives nothing away.
  const done = !!L.foot && t >= L.foot.from;
  if (L.foot && done !== L.done) {
    L.done = done; L.foot.el.textContent = done ? L.foot.result : (L.foot.wait || 'running…');
    L.foot.el.className = 'wl-res' + (done ? (L.foot.good ? ' good' : '') : ' wait');
  }
  if (!camera) return;
  // Dots follow their part. Over a head the dot keeps a gap in pixels, however small the scene is drawn.
  const h = L.stage.clientHeight || 1, gap = (L.dots[0]?.offsetHeight || 22) / 2 + 9;
  parts.forEach((part, i) => {
    v.set(...part.at).project(camera); const left = (v.x + 1) * 50; let top = (1 - v.y) * 50;
    if (part.clear) { v.set(...part.clear).project(camera); top = Math.min(top, (1 - v.y) * 50 - gap / h * 100); }
    L.dots[i].style.left = `${left}%`; L.dots[i].style.top = `${top}%`;
  });
}
