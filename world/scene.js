// CASE 01, MINIATURE WORLD DRIVEN BY A REAL RUN LOG (2026-12-16).
// The look is the approved miniature (prototypes/case01-miniature). The story is no longer hand-timed:
// every step, count and caption comes from a story module written by scripts/world/log_to_story.py
// from one run log in runs. Display time is reading time (each step is held by the length of its caption);
// real seconds are shown in the caption card.
// Stand-in systems (SAP-shaped, Salesforce-shaped, carrier-shaped), not the real products.
import { defineWorld } from '@diorama/worlds';
import { mountLayer, updateLayer } from './layer.js';
import { mountCall, callTime, updateCall } from './call.js';

export function makeWorld(story, opt = {}) {
// A story with `call` (scenario 3, written by scripts/world/call_to_story.py) replays a recorded phone call:
// the world's time is the audio's position (call.js), the caption box shows subtitles, and the investigation
// steps are already compressed into the played hold by the script.
const call = story.call || null;
// The kit's own checks measure framing against a white background, and they open the page with ?inspect.
const duration = story.loop_seconds, PAPER = typeof location !== 'undefined' && location.search.includes('inspect') && !location.search.includes('paper') ? '#ffffff' : '#e3ded1';
const S = story.steps, END = duration - .55, NONE = { at: -9, len: 0 };
const stepOf = kind => S.find(s => s.kind === kind) || NONE;
const email = stepOf('email'), fin = stepOf('end'), approval = stepOf('approval'), carrier = stepOf('carrier');
// The kit starts playing at the declared still, and our still is the result step: the page would open on the ending.
// So while the world plays, story time is turned back by `still`, and the first thing on screen is the email.
// Paused (?still), under the kit's checks (?inspect) and with reduced motion nothing is turned: the still shows the result.
const STILL = call ? Math.min(call.why_from + 7, END - .25) : Math.min(fin.at + 1.95, END - .25), query = typeof location !== 'undefined' ? location.search : 'inspect';
const fixed = /[?&](inspect|still)\b/.test(query) || query === 'inspect', calm = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : { matches: true };
const plainTool = carrier.tool === 'delivery_status', paid = story.result.refunded > 0 && !story.result.missed;
const who = story.customer.name || 'The customer', sec = n => String(Math.round(n * 10) / 10);
const BEATS = call ? call.captions.map(b => [b.at, b.text, '', b.chapter, b.who || null])
  : S.map(s => [s.at, s.caption, `real time ${sec(s.real_from)}${s.real_to > s.real_from ? ' to ' + sec(s.real_to) : ''} s of ${sec(story.real_seconds)} s`]);
const FOOT = { model: story.model, time: call ? `check ${Math.round(story.real_seconds)} s real` : `real time ${Math.round(story.real_seconds)} s`, cost: `USD ${Number(story.cost_usd).toFixed(3)}`,
  result: story.result.chip, good: story.result.all_correct, from: call ? call.result_at : fin.at, wait: 'running…' };
const CREDIT = "Caller's voice is synthetic (Gemini TTS); the agent's voice is Deepgram. The numbers come from a real run.";

const PARTS = [
  { at: [-3.7, 2.5, 1.05], clear: [-3.7, 2.08, 1.05], name: who, kind: 'Human',
    text: call ? `${who} of ${story.customer.account}, on the phone. The line heard "${call.lookup.heard}", and ${call.lookup.matches.length} customers look alike, so the agent asks him one question. He cannot see inside any of these systems.`
      : `The customer${story.customer.account ? ', ' + story.customer.account : ''}. He wrote one email: "${story.customer.subject}". He can ask. He cannot see inside any of these systems.` },
  { at: [-1.2, 2.0, .9], name: 'The agent', kind: 'Model',
    text: call ? `A voice agent: Deepgram hears and speaks, Claude Haiku talks. During the hold it starts the check (${story.model}, ${story.turns} turns, ${Math.round(story.real_seconds)} s). It may read and propose refunds. It may not pay or skip the gate.`
      : `${story.model}, ${story.turns} turns in this run. It may read the three systems and propose refunds. It may not pay, change an invoice or skip the gate.` },
  { at: [-1.0, 2.45, -2.45], name: 'SAP billing', kind: 'Tool',
    text: `Stand-in for SAP: invoices and agreed prices over SAP-shaped OData calls. ${stepOf('sap').calls || 0} reads in this run. Read only: nothing here can be changed by the agent.` },
  { at: [.6, 1.95, -2.45], name: 'Customer record', kind: 'Tool',
    text: `Stand-in for Salesforce: the contact, the account and the SAP customer number, asked with SOQL-shaped queries. ${call ? `On the call it returned ${call.lookup.matches.length} near matches for the heard name; then ` : ''}${stepOf('crm').calls || 0} lookups in this run. Read only.` },
  { at: [4.1, 1.5, -1.95], name: plainTool ? 'Delivery tool' : 'Carrier API', kind: 'Tool',
    text: plainTool
      ? `One plain tool in front of the carrier: give a delivery number, get one word back. ${carrier.calls} checks in this run. It answers; it decides nothing.`
      : `Stand-in for the carrier's raw tracking API, asked by delivery number. ${carrier.calls || 0} lookups in this run, ${carrier.not_found || 0} deliveries came back "not found". It says where goods are; it cannot say a refund is fine.` },
  { at: [1.2, 1.78, 1.55], name: 'The rule gate', kind: 'Code',
    text: `Plain code, not the model. It recomputes each proposed refund and applies rule R1: no refund while the goods are out for delivery. ${story.gate_attempts} check${story.gate_attempts === 1 ? '' : 's'} in this run. It may stop or send back a proposal. It may not pay.` },
  { at: [3.1, 2.5, .3], clear: [3.1, 2.08, .3], name: 'Service rep', kind: 'Human',
    text: call ? `Gives the final yes before money moves. In this call nobody has approved yet: the agent says the five refunds wait for a person. (The run log marks its own approval as automatic, a demo setting.)`
      : `Gives the final yes on a card of facts, not a chat log. In this recorded run the approval was: ${approval.by || 'not reached'}.` },
];

// ---------- where things are, and the plan of every moving thing, worked out once from the story
const custAt = [-3.38, 1.2, 1.08], windowAt = [-2.12, 1.08, .9], agentAt = [-1.2, 1.62, .9], repAt = [3.0, 1.0, 1.05];
const HUB = [-1.2, .45], SYS = { sap: [-1.0, -2.1], crm: [.6, -2.1], carrier: [2.95, -.52] };
const home = j => [-.4, .27 + .085 * j, .9], wait = j => [.72 - .17 * j, .27 + .03 * j, .9], desk = j => [2.75, .92 + .085 * j, 1.05];
// In the call nobody approves during the story, so the papers the gate passed stay on the floor, spread out so all of them
// can be counted (in front of the gate, where nothing hides them), and the held one waits by the van (its delivery is still on it).
const past = call ? j => [1.6 + .52 * (j % 3), .12, 2.0 + .66 * Math.floor(j / 3)] : j => [2.0, .27 + .085 * j, .9], HOLD_AT = [3.95, .12, -.45];
const askWins = [0, 1, 2, 3, 4].map(() => []), factWins = { sap: [], crm: [], carrier: [] };
for (const r of S.filter(s => SYS[s.kind])) {
  const n = Math.min(5, r.calls), to = SYS[r.kind];
  for (let i = 0; i < n; i++) { const a = r.at + .1 + i * (.45 * r.len / n); askWins[i].push({ a, b: a + .7, from: [HUB[0], 1.26, HUB[1]], to: [to[0], .76, to[1]], lift: 0 }); }
  factWins[r.kind].push({ a: r.at + .62 * r.len, b: r.at + .97 * r.len, from: [to[0], .45, to[1]], to: [HUB[0], 1.26, HUB[1]], lift: .45, spin: 2 });
}
const envWins = [{ a: email.at + .55, b: email.at + 1.25, from: custAt, to: windowAt, lift: .45, spin: .6 }, { a: email.at + 1.25, b: email.at + 1.8, from: windowAt, to: agentAt, lift: .35, spin: 1.2 }];
const replyIn = fin.at + 1.8;
const replyWins = [{ a: fin.at + .15, b: fin.at + .85, from: repAt, to: agentAt, lift: .7, spin: 1.5 }, { a: fin.at + .85, b: fin.at + 1.3, from: agentAt, to: windowAt, lift: .35, spin: .6 }, { a: fin.at + 1.3, b: replyIn, from: windowAt, to: custAt, lift: .4, spin: .6 }];
const gates = S.filter(s => s.kind === 'gate').map(g => ({ ...g, v: g.at + .45 * g.len }));
const closedWins = gates.map((g, i) => [g.at + .1, g.passed ? g.v : (gates[i + 1] ? gates[i + 1].v : END)]);
const shakeWins = gates.filter(g => !g.passed).map(g => [g.v, g.v + .4]);
const proposals = S.filter(s => s.kind === 'proposal');
const INVOICES = story.invoices.slice(0, 8);
const plan = INVOICES.map(doc => ({ doc, moves: [], bands: [], on: 1e9, off: END, pos: null, alive: true }));
let members = [];
for (const s of S) {
  if (s.kind === 'proposal') {
    members = [...s.refunds, ...s.held].map(doc => plan.find(c => c.doc === doc)).filter(c => c && c.alive);
    plan.forEach(c => { if (c.alive && c.pos && !members.includes(c)) { c.off = s.at; c.alive = false; } });
    members.forEach((c, j) => {
      if (!c.pos) { c.on = s.at; c.pos = home(j); }
      const a = s.at + .25 + j * .1; c.moves.push({ a, b: a + .8, from: c.pos, to: wait(j), lift: .18 }); c.pos = wait(j);
      c.bands.push([s.at, s.refunds.includes(c.doc) ? 'over' : 'hold']);
    });
  } else if (s.kind === 'gate') {
    const v = s.at + .45 * s.len;
    if (s.passed) {
      let through = 0, stay = 0;
      members.forEach(c => {
        if (s.approved.includes(c.doc)) { const a = v + .1 + through * .12; c.moves.push({ a, b: a + .7, from: c.pos, to: past(through), lift: .18 }); c.pos = past(through); c.bands.push([a + .45, 'ok']); c.through = true; through++; }
        else if (call) { c.moves.push({ a: v + .5, b: v + 1.5, from: c.pos, to: HOLD_AT, lift: .9 }); c.pos = HOLD_AT; c.bands.push([v, 'hold']); }
        else { const to = wait(stay++); if (to[1] !== c.pos[1]) { c.moves.push({ a: v + .3, b: v + .8, from: c.pos, to, lift: 0 }); c.pos = to; } c.bands.push([v, 'hold']); }
      });
    } else {
      members.forEach((c, j) => {
        const bad = s.rejected.includes(c.doc) || s.missing.includes(c.doc);
        if (bad) c.bands.push([v, 'no']);
        const a = v + .5 + j * .04; c.moves.push({ a, b: a + .7, from: c.pos, to: home(j), lift: .25 }); c.pos = home(j);
        if (bad) { c.off = s.at + s.len; c.alive = false; }
      });
    }
  } else if (s.kind === 'approval' && s.approved) {
    let k = 0; plan.forEach(c => { if (c.alive && c.through) { const a = s.at + .2 + k * .08; c.moves.push({ a, b: a + .9, from: c.pos, to: desk(k), lift: .55 }); c.pos = desk(k); k++; } });
  }
}
// The call: speech merged into turns (short breaths do not make the bubble blink), the lookup cards, the hold.
const turnsOf = list => list.reduce((out, [a, b]) => { const last = out[out.length - 1]; if (last && a - last[1] < 1.2) last[1] = b; else out.push([a, b]); return out; }, []);
const daveTurns = call ? turnsOf(call.speech.caller) : [], agentTurns = call ? turnsOf(call.speech.agent) : [];
const DELIVERIES = story.deliveries.slice(0, 10).map((d, i, list) => ({ ...d, a: carrier.at + carrier.len * (.3 + .55 * i / Math.max(1, list.length)) }));

const C = { grass: '#8aa565', dirt: '#b9a27c', plankA: '#b49370', plankB: '#ab8965', wall: '#ece4d2', wallTrim: '#cdbfa3', fence: '#a8845a',
  wood: '#c79a62', wood2: '#b3854f', woodEnd: '#e4c79a', dark: '#2b3034', steel: '#56616c', steel2: '#3f4952', oak: '#a27a4c', oak2: '#8a6540',
  teal: '#2c7d7a', tealDark: '#205c5a', cream: '#f3ecdb', coral: '#e2553d', sun: '#f2c230', paper: '#fdfaf0', ok: '#4fb86a', ask: '#2a8fd6',
  concrete: '#b5b3aa', rug: '#356f78', rug2: '#4b8b93', skinA: '#b98563', skinB: '#8e624d' };

// ---------- film controls (added 2026-12-16 for close-ups). Nothing here runs unless a page calls it, so the
// explorable world and the kit's checks are unchanged. Under ?inspect the page gets them on window.__world:
//   frontOf('dave'|'agent'|'rep', {dist, height, lift}) -> {pos, target, height}: a frontal shot of that face, as it is posed now
//   setShot({pos, target, height, key}) : the kit's orthographic camera at pos looking at target, `height` world units tall;
//                                          key = light power for a soft key light beside the camera. setShot(null) = the wide.
//   setFace('dave', {shock, relief, blink, tilt, nod, bubble:false}) (0..1; tilt/nod radians) | setFace('agent', {eyes, blink, bubble:false}) | setFace(name, null)
//   boxOf('dave'|'agent'|'rep')        : where that head (or the monitor) is on screen now, 0..1, for the framing check
//   setTalk('agent', 0..1 | null)       : the monitor's waveform follows this level instead of the story.
const ctl = { shot: null, saved: null, face: {}, talk: {}, parts: null };
const restOf = m => { const r = m.userData.rest; m.position.copy(r.p); m.rotation.copy(r.r); m.scale.copy(r.s); };
function faceDave(p, f) {
  const F = p.daveFace, grow = (m, x, y = x, z = x) => { const r = m.userData.rest.s; m.scale.set(r.x * Math.max(.0001, x), r.y * Math.max(.0001, y), r.z * Math.max(.0001, z)); };
  [F.mouth, ...F.brows, ...F.eyes].forEach(restOf); [...F.corners, F.open].forEach(m => grow(m, 0));
  if (!f) return;
  const shock = f.shock || 0, relief = f.relief || 0, blink = f.blink || 0;
  F.brows.forEach((b, i) => { const sx = i ? 1 : -1; b.position.y += .007 * shock; b.rotation.z = sx * (.19 - .45 * shock - .19 * relief); b.scale.x *= 1 + .15 * shock; });
  F.eyes.forEach(e => { e.scale.y *= Math.max(.12, (1 + .7 * shock - .55 * relief) * (1 - blink)); e.scale.x *= 1 + .25 * shock; });
  F.mouth.scale.x *= Math.max(.0001, 1 - shock) * (1 + .2 * relief);
  grow(F.open, shock, 1.35 * shock, .5 * shock);
  F.corners.forEach(c => grow(c, relief));
  p.customer.head.rotation.z += f.tilt || 0; p.customer.head.rotation.x += f.nod || 0;
  if (f.bubble === false) p.bCust.scale.setScalar(.0001);   // a close-up keeps his face clear of the in-world bubble
}
function faceAgent(p, f, t) {
  p.agentEyes.forEach(e => e.scale.set(.0001, .0001, .008));
  if (!f || !f.eyes) return;
  // Deadpan: two flat lines, a slow blink.
  p.agentEyes.forEach(e => e.scale.set(.15 * f.eyes, .026 * f.eyes * (1 - .85 * (f.blink || 0)), .008));
  if (f.bubble === false) p.bAgent.scale.setScalar(.0001);
}
const anchorOf = name => name === 'agent' ? ctl.parts.panel : name === 'rep' ? ctl.parts.rep.head : ctl.parts.customer.head;
function frontOf(name, { dist = 1.4, height = .9, lift = 0, side = 0 } = {}) {
  const THREE = ctl.THREE, a = anchorOf(name); a.updateMatrixWorld(true);
  const target = new THREE.Vector3(); a.getWorldPosition(target);
  const dir = new THREE.Vector3(); a.getWorldDirection(dir);
  if (name !== 'agent') { dir.y = 0; dir.normalize(); }
  const sideV = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), dir).normalize();
  target.y += lift; target.addScaledVector(sideV, side);
  const pos = target.clone().addScaledVector(dir, dist);
  return { pos: pos.toArray(), target: target.toArray(), height };
}
function applyShot(p) {
  const cam = p.view.camera; if (!cam) return;
  if (!ctl.shot) {
    // Wide: give back exactly what the kit had (its frustum follows its own resize).
    if (ctl.saved) { const s = ctl.saved; cam.position.copy(s.pos); cam.quaternion.copy(s.quat); Object.assign(cam, s.f); cam.updateProjectionMatrix(); cam.updateMatrixWorld(); ctl.saved = null; }
    p.keyLight.intensity = 0; return;
  }
  if (!ctl.saved) ctl.saved = { pos: cam.position.clone(), quat: cam.quaternion.clone(), f: { left: cam.left, right: cam.right, top: cam.top, bottom: cam.bottom, near: cam.near, far: cam.far } };
  const s = ctl.saved, aspect = (s.f.right - s.f.left) / (s.f.top - s.f.bottom), h = ctl.shot.height;
  cam.position.set(...ctl.shot.pos); cam.up.set(0, 1, 0); cam.lookAt(...ctl.shot.target);
  Object.assign(cam, { left: -h * aspect / 2, right: h * aspect / 2, top: h / 2, bottom: -h / 2, near: .05, far: 60 });
  cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  // Soft key light up and to the side of the lens, so a face in shade still reads.
  const k = ctl.shot.key ?? .9, d = new ctl.THREE.Vector3().subVectors(cam.position, new ctl.THREE.Vector3(...ctl.shot.target));
  const sideV = new ctl.THREE.Vector3().crossVectors(new ctl.THREE.Vector3(0, 1, 0), d).normalize();
  p.keyLight.position.copy(cam.position).addScaledVector(sideV, .5).add(new ctl.THREE.Vector3(0, .45, 0));
  p.keyLight.intensity = k;
}
// Where a face sits in the picture now: its box in 0..1 screen units (x right, y down), for the face-framing check.
function boxOf(name) {
  const THREE = ctl.THREE, cam = ctl.parts.view.camera, a = anchorOf(name); if (!cam) return null;
  a.updateMatrixWorld(true); const box = new THREE.Box3().setFromObject(a), v = new THREE.Vector3(); let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
    v.set(x, y, z).project(cam); x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); }
  return { left: (x0 + 1) / 2, right: (x1 + 1) / 2, top: (1 - y1) / 2, bottom: (1 - y0) / 2 };
}
const api = { boxOf,
  frontOf, setShot(shot) { ctl.shot = shot || null; }, resetShot() { ctl.shot = null; },
  setFace(name, f) { ctl.face[name] = f || null; }, setTalk(name, k) { ctl.talk[name] = k == null ? null : k; },
};
const expose = () => { if (typeof window !== 'undefined' && window.__world && window.__world.setShot !== api.setShot) Object.assign(window.__world, api); };

return defineWorld({
  name: opt.name || 'case01-world', title: opt.title || 'Replayed from a real run', duration, still: STILL,
  description: call ? `A recorded phone call replayed in a miniature tools and timber wholesaler. Dave calls about his timber bills; a voice agent finds him, puts him on hold while the real check runs (${story.source}), and tells him the result.`
    : `A miniature of a tools and timber wholesaler, replayed from the real run log ${story.source}. A contractor's email reaches an agent (${story.model}); the agent reads a customer record, SAP billing and the carrier; a gate in plain code checks its proposal; a service rep approves.`,
  bounds: [[-5.3, -.4, -3.4], [4.8, 3.35, 3.5]],
  build(W) {
    const { box, cylinder, ball, group } = W, THREE = W.THREE;
    const root = group(0, 0, 0);
    // Low afternoon sun across the yard, with cooler sky fill in the shadows.
    let sceneRoot = root;
    while (sceneRoot.parent) sceneRoot = sceneRoot.parent;
    sceneRoot.children.forEach(l => {
      if (l.isHemisphereLight) { l.color.set('#e2ecff'); l.groundColor.set('#b59b81'); l.intensity = 1.75; }
      if (l.isDirectionalLight) {
        l.position.set(-9, 8, 11); l.color.set('#ffe0b1'); l.shadow.radius = 2.5;
        Object.assign(l.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7 });
        l.shadow.camera.updateProjectionMatrix();
      }
    });
    // Glowing things use their own materials so they can shine a little.
    const gBox = W.own(new THREE.BoxGeometry(1, 1, 1)), gBall = W.own(new THREE.IcosahedronGeometry(1, 2));
    const glowMat = (color, k = .8) => W.own(new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: k, roughness: .55 }));
    const glow = (geo, mat, sx, sy, sz, x, y, z, parent = root) => { const m = new THREE.Mesh(geo, mat); m.scale.set(sx, sy, sz); m.position.set(x, y, z); m.userData.s = m.scale.clone(); parent.add(m); return m; };
    const lamp = (color, power, reach, x, y, z) => { const l = W.own(new THREE.PointLight(color, power, reach, 2)); l.position.set(x, y, z); root.add(l); return l; };

    // ---------- ground: a grassy yard, a wooden office floor, a concrete loading dock
    W.terrain(10.4, 7.2, C.grass, 31); W.grass(10.4, 7.2, 900, 9);
    W.surface(2.5, 4.6, C.dirt, -3.45, .035, .5, 12, .1);
    for (let i = 0; i < 22; i++) { const z = -2.86 + i * .285; box(6.7, .04, .27, i % 2 ? C.plankA : C.plankB, 1.3, .035, z); }
    box(2.7, .045, 1.95, C.concrete, 3.3, .04, -2.02);
    for (let i = 0; i < 9; i++) box(.2, .012, .1, i % 2 ? C.sun : C.dark, 2.1 + i * .3, .07, -1.02);
    box(2.5, .02, 2.1, C.rug, 3.1, .065, .75); box(2.2, .022, 1.8, C.rug2, 3.1, .068, .75);

    // ---------- the back wall, with a window, a clock, a tool shelf and the dock door
    box(6.8, 2.5, .14, C.wall, 1.3, 1.25, -3.07); box(6.8, .16, .16, C.wallTrim, 1.3, .08, -3.05); box(6.9, .1, .2, C.wallTrim, 1.3, 2.52, -3.05);
    box(2.3, 1.95, .05, C.steel2, 3.3, .98, -2.99); for (let i = 0; i < 9; i++) box(2.2, .03, .02, C.steel, 3.3, .2 + i * .2, -2.955);
    box(.9, .9, .05, C.wallTrim, 1.55, 1.7, -2.99); glow(gBox, glowMat('#cfe6ee', .35), .76, .76, .03, 1.55, 1.7, -2.96);
    box(.04, .76, .04, C.wallTrim, 1.55, 1.7, -2.94); box(.76, .04, .04, C.wallTrim, 1.55, 1.7, -2.94);
    const clock = group(-.2, 2.02, -2.98); const face = cylinder(.24, .05, C.paper, 0, 0, 0, clock, 16); face.rotation.x = Math.PI / 2;
    const rim = W.ring(.24, C.dark, 0, 0, .02, clock, .022); rim.rotation.x = 0;
    const hourHand = group(0, 0, .04, clock), minuteHand = group(0, 0, .045, clock);
    box(.03, .12, .012, C.dark, 0, .05, 0, hourHand); box(.022, .18, .012, C.coral, 0, .08, 0, minuteHand);
    box(1.1, .05, .22, C.oak2, .6, 1.95, -2.9);
    const hammer = group(.25, 2.0, -2.9); box(.05, .3, .05, C.wood, 0, .15, 0, hammer); box(.18, .08, .08, C.steel2, 0, .3, 0, hammer);
    box(.34, .16, .03, C.steel, .62, 2.06, -2.9); box(.1, .12, .05, C.coral, .82, 2.04, -2.9);
    const tape = cylinder(.08, .06, C.sun, 1.0, 2.06, -2.9, undefined, 12); tape.rotation.x = Math.PI / 2;

    // ---------- the yard: fence with a service window, timber, a sawhorse, a tree, a dog
    for (let i = 0; i < 9; i++) { const z = -2.9 + i * .75; if (z > .2 && z < 1.6) continue; box(.1, .62, .1, C.fence, -2.12, .31, z); }
    for (const [a, b] of [[-2.9, .2], [1.6, 3.1]]) for (const y of [.25, .5]) box(.05, .07, b - a, C.fence, -2.12, y, (a + b) / 2);
    const windowG = group(-2.12, 0, .9);
    box(.4, .95, 1.25, C.oak, 0, .48, 0, windowG); box(.5, .06, 1.35, C.woodEnd, 0, .98, 0, windowG);
    const bell = group(-2.12, 1.01, 1.3); cylinder(.07, .02, C.dark, 0, .01, 0, bell, 10); const dome = ball(.06, C.sun, 0, .045, 0, bell); dome.scale.y *= .7;

    const stack = group(-4.05, 0, -1.0);
    for (let layer = 0; layer < 4; layer++) for (let k = 0; k < (layer > 2 ? 2 : 3); k++) {
      const x = -.34 + k * .34 + (layer % 2) * .05, y = .11 + layer * .155;
      box(.3, .14, 1.9, (layer + k) % 2 ? C.wood : C.wood2, x, y, 0, stack); box(.26, .1, .02, C.woodEnd, x, y, .955, stack);
    }
    for (const z of [-.6, .6]) box(1.1, .06, .1, C.oak2, 0, .03, z, stack);
    // End grain, mill marks and steel banding on the lumber pack.
    for (const z of [-.64,.61]) {
      box(1.02,.018,.045,C.steel2,0,.67,z,stack);
      for (const x of [-.5,.5]) box(.018,.62,.045,C.steel2,x,.36,z,stack);
    }
    for (let i=0;i<12;i++) box(.08 + .03*(i%3),.005,.006,C.oak,
      -.38 + (i%3)*.34,.09+.155*Math.floor(i/3),.968,stack);
    // A slatted timber windbreak behind the pickup bay.
    for (let i=0;i<19;i++) box(.09,2.38,.205,i%3 ? C.oak : C.oak2,-5,1.19,-1.7+i*.22);
    for (const y of [.35,1.95]) box(.1,.11,4.2,C.wood,-4.92,y,.28);
    const horse = group(-4.25, 0, 2.6); horse.rotation.y = .5;
    box(1.2, .07, .12, C.oak, 0, .66, 0, horse);
    for (const x of [-.48, .48]) for (const z of [-.2, .2]) { const leg = box(.06, .7, .06, C.oak2, x, .33, z, horse); leg.rotation.x = z > 0 ? -.3 : .3; }
    const plank = box(1.7, .05, .26, C.wood, .1, .72, 0, horse); plank.rotation.y = .12;
    box(.3, .02, .12, C.steel, -.3, .76, .02, horse); box(.1, .06, .1, C.coral, -.5, .78, .02, horse);
    W.tree(-4.5, -2.6, .82, 5); W.tree(-4.55, 2.2, .6, 11);
    const dog = group(-3.05, .1, 2.75); dog.rotation.y = .9;
    const dBody = ball(.2, '#d9b382', 0, .14, 0, dog); dBody.scale.z *= 1.6; ball(.14, '#d9b382', 0, .3, .32, dog); box(.1, .08, .12, '#c79a62', 0, .26, .44, dog);
    ball(.025, C.dark, 0, .3, .5, dog); for (const x of [-.09, .09]) { const ear = box(.06, .13, .05, '#b3854f', x, .4, .28, dog); ear.rotation.z = x < 0 ? .35 : -.35; }
    for (const x of [-.1, .1]) for (const z of [-.2, .2]) box(.07, .14, .07, '#c79a62', x, .0, z, dog);
    const tail = group(0, .22, -.32, dog); box(.05, .22, .05, '#b3854f', 0, .1, -.03, tail);

    // Sales counter with a tilt stand, keyboard and an audio level display.
    const agent = group(-1.2, 0, .9);
    box(1.15,.88,1.23,C.tealDark,0,.5,0,agent);
    for(let i=0;i<10;i++) box(.095,.76,.035,C.teal,-.51+i*.113,.52,.62,agent);
    box(1.32,.075,1.35,C.oak,0,.96,0,agent);
    for(let i=0;i<7;i++) box(1.32,.035,.19,i%2?C.wood:C.wood2,0,1.012,-.57+i*.19,agent);
    for(let i=0;i<12;i++) box(.045+.04*(i%4),.002,.006,C.woodEnd,.27*Math.sin(i*5),1.031,.46+i*.015,agent);
    const stand = group(0,1.035,0,agent); stand.rotation.y=.74;
    box(.38,.025,.24,C.steel2,0,.012,0,stand);
    box(.09,.27,.08,C.dark,0,.14,0,stand);
    box(.57,.026,.18,C.dark,0,.02,.34,stand);
    for(let i=0;i<4;i++) box(i===3?.23:.52,.009,.024,C.steel,0,.037,.28+i*.036,stand);
    const panel=group(0,.48,0,stand); panel.rotation.x=-.29;
    box(1.03,.64,.07,C.dark,0,0,0,panel);
    glow(gBox,glowMat('#07585a',.55),.96,.55,.012,0,.012,.038,panel);
    const signal=glowMat('#83ffdb',.95);
    const levels=Array.from({length:17},(_,i)=>glow(gBox,signal,.024,.025,.008,(i-8)*.045,.02,.05,panel));
    // Two flat deadpan eyes on the screen, hidden (scale) unless a film asks for them (setFace('agent', ...)).
    const agentEyes=[-1,1].map(k=>glow(gBox,signal,.0001,.0001,.008,k*.15,.205,.05,panel));
    const screenLight=lamp('#76eada',.22,1.2,-.97,1.37,1.15);
    // A soft key light for close-ups (setShot key): off (0) in the wide default.
    const keyLight=lamp('#fff1dd',0,3.2,0,-5,0);

    // ---------- three systems: invoices, customer record, carrier
    const erp = group(-1.0, 0, -2.5);
    box(1.0, 1.95, .7, C.steel, 0, 1.0, 0, erp); box(1.06, .08, .76, C.steel2, 0, 2.0, 0, erp); box(1.06, .1, .76, C.steel2, 0, .05, 0, erp);
    for (let i = 0; i < 4; i++) { box(.84, .28, .03, C.steel2, 0, .3 + i * .36, .36, erp); box(.26, .05, .03, C.paper, 0, .3 + i * .36, .385, erp); }
    box(.84, .22, .03, C.dark, 0, 1.72, .36, erp);
    const blink = [0, 1, 2, 3].map(i => glow(gBall, glowMat(i === 1 ? '#f2c230' : '#5fd08a', 1), .03, .03, .03, -.27 + i * .18, 1.72, .385, erp));
    const tray = group(-1.62, 0, -2.45); box(.4, .5, .5, C.oak2, 0, .25, 0, tray); for (let i = 0; i < 5; i++) box(.3, .02, .38, C.paper, (i % 2) * .02, .52 + i * .022, 0, tray);
    const crm = group(.6, 0, -2.5);
    box(1.0, 1.5, .7, C.oak, 0, .78, 0, crm); box(1.06, .07, .76, C.oak2, 0, 1.54, 0, crm); box(1.06, .1, .76, C.oak2, 0, .05, 0, crm);
    const drawers = [];
    for (let r = 0; r < 3; r++) for (let c = 0; c < 2; c++) { const d = group(-.23 + c * .46, .36 + r * .42, .36, crm); box(.4, .36, .05, C.wood, 0, 0, 0, d); box(.16, .09, .02, C.paper, 0, .04, .03, d); ball(.03, C.sun, 0, -.09, .04, d); drawers.push(d); }
    const openDrawer = drawers[3]; box(.36, .3, .4, C.wood2, 0, 0, -.22, openDrawer); for (let i = 0; i < 4; i++) box(.3, .26, .015, i % 2 ? C.paper : C.cream, 0, .05, -.08 - i * .08, openDrawer);
    const pot = group(-.2, 0, -2.6); cylinder(.2, .36, '#a86f4e', 0, .2, 0, pot, 10);
    for (let i = 0; i < 9; i++) { const a = i / 9 * Math.PI * 2, leaf = ball(.17, i % 2 ? '#5f8453' : '#739a60', Math.cos(a) * .14, .6 + (i % 3) * .13, Math.sin(a) * .14, pot); leaf.scale.y *= 1.5; }
    const van = group(2.95, 0, -1.95);
    box(1.3, .82, .9, C.teal, -.25, .72, 0, van); box(.56, .6, .9, C.cream, .68, .61, 0, van); box(1.92, .12, .92, C.tealDark, .04, .27, 0, van);
    glow(gBox, glowMat('#bfe3ee', .25), .05, .3, .66, .965, .68, 0, van); box(.3, .26, .03, '#bfe3ee', .62, .7, .455, van);
    box(1.0, .14, .03, C.cream, -.25, .78, .46, van); box(.5, .14, .03, C.coral, -.5, .78, .465, van);
    for (const x of [-.62, .6]) for (const z of [-.46, .46]) { const wheel = cylinder(.2, .13, C.dark, x, .2, z, van, 14); wheel.rotation.x = Math.PI / 2; const hub = cylinder(.08, .14, C.cream, x, .2, z, van, 10); hub.rotation.x = Math.PI / 2; }
    for (let i = 0; i < 3; i++) box(1.15, .09, .2, i % 2 ? C.wood : C.wood2, -.25, 1.19, -.22 + i * .22, van);
    for (const x of [-.6, .1]) box(.04, .13, .7, C.dark, x, 1.2, 0, van);
    const beacon = glow(gBall, glowMat('#ff9d2e', 1.2), .07, .07, .07, .68, .96, 0, van);
    // Dispatch terminal and tracking board attached to the cargo rack.
    const term = group(2.95, 0, -.85); term.rotation.y = .6;
    cylinder(.17, .05, C.steel2, 0, .04, 0, term, 12); cylinder(.045, .5, C.dark, 0, .3, 0, term, 8);
    const termHead = group(0, .68, 0, term); termHead.rotation.x = -.45; box(.52, .38, .06, C.dark, 0, 0, 0, termHead); box(.52, .06, .08, C.coral, 0, -.2, .01, termHead);
    const termScreen = glow(gBox, glowMat('#ffd98a', .7), .44, .28, .02, 0, .01, .035, termHead);
    const mAsk = glowMat('#8d949b', .25), mOk = glowMat(C.ok, .5), mAmber = glowMat('#f2a530', .9);
    const board = group(-.25,.78,.49,van);
    box(1.27,.61,.04,C.dark,0,0,0,board);
    const marks = DELIVERIES.map((d, i) => {
      const g = group((i%5-2)*.245, .14-.28*Math.floor(i/5), .03,board);
      box(.21, .25, .025, C.paper, 0, 0, 0, g);
      let pulse = null;
      if (d.status === 'delivered') { const a = glow(gBox, mOk, .04, .09, .02, -.045, -.035, .02, g); a.rotation.z = .8; const b = glow(gBox, mOk, .04, .17, .02, .03, 0, .02, g); b.rotation.z = -.6; }
      else if (d.status === 'out_for_delivery') pulse = glow(gBall, mAmber, .065, .065, .02, 0, 0, .02, g);
      else { glow(gBox, mAsk, .1, .032, .02, 0, .08, .02, g); glow(gBox, mAsk, .032, .07, .02, .034, .05, .02, g); glow(gBox, mAsk, .032, .06, .02, .0, -.0, .02, g); glow(gBox, mAsk, .07, .032, .02, .017, .028, .02, g); glow(gBall, mAsk, .02, .02, .02, 0, -.075, .02, g); }
      return { g, pulse, a: d.a };
    });

    // Low document conveyor and optical scanner. The feed clears a full stack.
    box(3.08,.08,.86,C.steel2,.79,.103,.9);
    for(let i=0;i<23;i++) {
      const roller=cylinder(.058,.76,i%2?C.steel:'#858e92',-.66+i*.132,.17,.9,root,10);
      roller.rotation.x=Math.PI/2;
    }
    for(const z of [.47,1.33]) {
      box(3.08,.17,.06,C.dark,.79,.16,z);
      box(.24,1.03,.12,C.steel2,1.2,.67,z);
    }
    box(.29,.17,1.01,C.cream,1.2,1.14,.9);
    box(.26,.055,.76,C.dark,1.2,1.04,.9);
    const lightGo = glow(gBox,glowMat('#4fe07a',1),.2,.075,.02,1.2,1.14,1.415);
    const lightStop = glow(gBox,glowMat('#ff4a36',1),.2,.075,.02,1.2,1.14,1.415);

    // ---------- the service rep's desk
    const desk = group(3.1, 0, 1.0);
    box(1.4, .08, .72, C.woodEnd, 0, .86, 0, desk); box(.08, .82, .62, C.oak, -.62, .41, 0, desk); box(.08, .82, .62, C.oak, .62, .41, 0, desk); box(1.2, .5, .04, C.oak2, 0, .55, .28, desk);
    const monitor = group(-.42, .9, -.08, desk); monitor.rotation.y = -.5; box(.1, .04, .16, C.dark, 0, .02, 0, monitor); box(.03, .18, .03, C.dark, 0, .12, 0, monitor); box(.46, .3, .03, C.dark, 0, .34, 0, monitor);
    glow(gBox, glowMat('#d8f0ea', .5), .4, .24, .01, 0, .34, -.02, monitor);
    cylinder(.05, .1, C.coral, .5, .95, .2, desk, 10);
    const dl = group(.48, .9, -.2, desk); cylinder(.07, .02, C.dark, 0, .01, 0, dl, 10); cylinder(.014, .32, C.dark, 0, .17, 0, dl, 6); glow(gBall, glowMat('#ffd98a', .9), .1, .08, .1, 0, .36, 0, dl);
    lamp('#ffcf80', .35, 3.0, 3.55, 1.5, .8);
    const stamp = group(.1, .9, .12, desk); cylinder(.07, .05, C.dark, 0, .025, 0, stamp, 10); cylinder(.03, .14, C.oak2, 0, .1, 0, stamp, 6);
    const pot2 = group(4.25, 0, 2.7); cylinder(.24, .42, '#a86f4e', 0, .22, 0, pot2, 10);
    for (let i = 0; i < 10; i++) { const a = i / 10 * Math.PI * 2, leaf = ball(.2, i % 2 ? '#5f8453' : '#6c8d5a', Math.cos(a) * .17, .72 + (i % 3) * .15, Math.sin(a) * .17, pot2); leaf.scale.y *= 1.5; }

    // ---------- people
    const customer = W.person(-3.7, 1.05, '#d0563f', '#34405a', 1, C.skinA); customer.root.rotation.y = Math.PI / 2 - .4; customer.root.position.y = .04;
    // Work jacket placket, reflective tape, collar and hard-hat ribs.
    for(const x of [-.15,.15]) {
      box(.048,.49,.012,'#e7bf85',x,.31,.124,customer.chest);
      box(.026,.49,.014,C.cream,x,.31,.125,customer.chest);
      box(.083,.017,.012,C.oak2,x*.55,.365,.127,customer.chest);
    }
    box(.016,.52,.014,C.dark,0,.29,.123,customer.chest);
    cylinder(.109,.069,'#76372d',0,.58,0,customer.chest,10);
    // Dave's face: kept as refs so a close-up can give him an expression (setFace). Untouched in the wide default.
    const daveFace = { mouth: box(.054,.009,.012,'#683f33',0,-.055,.106,customer.head), brows: [], eyes: [], corners: [] };
    for(const x of [-.048,.048]) {
      const brow = box(.039,.009,.012,C.dark,x,.041,.109,customer.head); brow.rotation.z=Math.sign(x)*.19; daveFace.brows.push(brow);
      daveFace.eyes.push(box(.016,.019,.014,C.dark,x,.018,.112,customer.head));
      // Smile corners: hidden (scale) until the relieved face lifts them.
      const corner = box(.02,.008,.012,'#683f33',x*.78,-.049,.104,customer.head); corner.rotation.z=Math.sign(x)*.6; daveFace.corners.push(corner);
    }
    // An open mouth for the shocked face: a dark oval, hidden (scale) until then.
    daveFace.open = ball(.022,'#4a2a22',0,-.062,.1,customer.head);
    for (const m of [daveFace.mouth, ...daveFace.brows, ...daveFace.eyes, ...daveFace.corners, daveFace.open]) m.userData.rest = { p: m.position.clone(), r: m.rotation.clone(), s: m.scale.clone() };
    for (const m of [...daveFace.corners, daveFace.open]) m.scale.multiplyScalar(.0001);
    const hat = ball(.15, C.sun, 0, .075, -.01, customer.head); hat.scale.y *= .62; box(.3, .018, .16, C.sun, 0, .071, .091, customer.head);
    box(.041,.026,.16,C.sun,0,.163,-.008,customer.head);
    box(.37, .07, .25, C.oak2, 0, .08, 0, customer.body); box(.08, .14, .05, C.steel2, .15, .0, .1, customer.body);
    const rep = W.person(3.1, .3, C.cream, '#2b3034', 1, C.skinB); rep.root.rotation.y = .12; rep.root.position.y = .07;
    box(.07, .17, .02, C.teal, 0, .4, .135, rep.chest);
    const band = W.ring(.14, C.dark, 0, .06, 0, rep.head, .012, Math.PI); band.rotation.set(0, 0, 0); ball(.035, C.dark, -.135, 0, .01, rep.head); box(.012, .012, .1, C.dark, -.135, -.05, .06, rep.head);

    // ---------- little speech bubbles that face the camera
    const bubble = (x, y, z) => { const g = group(x, y, z); g.rotation.set(-.5, .745, 0, 'YXZ'); box(.5, .38, .03, C.paper, 0, 0, 0, g); const tip = box(.12, .12, .03, C.paper, -.14, -.19, 0, g); tip.rotation.z = Math.PI / 4; return g; };
    const bCust = bubble(-3.32, 2.2, .7);
    const bang = group(0, 0, .03, bCust); glow(gBox, glowMat(C.coral, .4), .07, .17, .02, 0, .04, 0, bang); glow(gBall, glowMat(C.coral, .4), .042, .042, .02, 0, -.11, 0, bang);
    const tick1 = group(0, 0, .03, bCust); const t1a = glow(gBox, glowMat(C.ok, .4), .06, .15, .02, -.07, -.04, 0, tick1); t1a.rotation.z = .8; const t1b = glow(gBox, glowMat(C.ok, .4), .06, .27, .02, .06, .01, 0, tick1); t1b.rotation.z = -.6;
    const bAgent = bubble(-.72, 1.92, .5); const dots3 = [-.13, 0, .13].map(x => glow(gBall, glowMat(C.teal, .3), .04, .04, .02, x, 0, .03, bAgent));
    const bRep = bubble(3.56, 2.1, -.08); const tick2 = group(0, 0, .03, bRep); const t2a = glow(gBox, glowMat(C.ok, .4), .06, .15, .02, -.07, -.04, 0, tick2); t2a.rotation.z = .8; const t2b = glow(gBox, glowMat(C.ok, .4), .06, .27, .02, .06, .01, 0, tick2); t2b.rotation.z = -.6;

    // ---------- the call (scenario 3 only): a phone at Dave's ear, sound bars in his bubble, the lookup cards,
    // music notes for the hold, and two lamps: one in the customer-record cabinet, one at the van.
    const callParts = {};
    if (call) {
      const phone = group(-.154, -.032, .056, customer.head); phone.rotation.set(0, 0, .12);
      box(.035, .19, .084, C.dark, 0, 0, 0, phone); glow(gBox, glowMat('#9fe0ff', .6), .01, .09, .05, -.021, .005, 0, phone);
      const waveC = group(0, 0, .03, bCust); const bars = [-.12, 0, .12].map(x => glow(gBox, glowMat(C.coral, .45), .06, .2, .02, x, 0, 0, waveC));
      const cards = call.lookup.matches.map((m, i) => { const g = group(0, -1, 0); g.rotation.set(-.5, .745, 0, 'YXZ');
        box(.36, .26, .025, C.paper, 0, 0, 0, g); for (let k = 0; k < 2; k++) box(.24 - k * .06, .025, .01, '#b9b3a2', -.03, -.03 - k * .06, .018, g);
        const band = box(.36, .06, .012, m.town === call.lookup.matches[call.lookup.right].town ? C.teal : '#8a6540', 0, .1, .018, g);
        const ok = glow(gBox, glowMat(C.ok, .6), .36, .065, .014, 0, .1, .02, g); return { g, band, ok }; });
      const noteMat = glowMat(C.teal, .5);
      const notes = [0, 1, 2].map(() => { const g = group(0, -1, 0); g.rotation.set(-.5, .745, 0, 'YXZ'); const h = glow(gBall, noteMat, .055, .045, .04, 0, 0, 0, g); h.rotation.z = .4; glow(gBox, noteMat, .018, .17, .018, .045, .08, 0, g); return g; });
      Object.assign(callParts, { phone, bars, cards, notes, crmLamp: lamp('#ffd27a', 0, 2.6, .6, 1.7, -1.75), vanLamp: lamp('#ffb347', 0, 3.2, 2.95, 1.9, -1.2) });
    }

    // ---------- things that travel
    const token = m => { m.userData.s = m.scale.clone(); return m; };
    const env = group(0, -1, 0); box(.34, .035, .23, C.paper, 0, 0, 0, env); box(.34, .012, .05, C.coral, 0, .024, -.06, env);
    const reply = group(0, -1, 0); box(.34, .035, .23, C.paper, 0, 0, 0, reply); box(.34, .012, .05, paid ? C.ok : '#f2a530', 0, .024, -.06, reply);
    const mBlue = glowMat('#3aa0f0', 1.1), mHold = glowMat('#f2a530', .8), mNo = glowMat('#ff4a36', .9);
    const asks = askWins.map(() => glow(gBox, mBlue, .17, .12, .025, 0, -1, 0));
    const facts = { sap: token(box(.2, .26, .03, C.paper)), crm: glow(gBox, glowMat(C.sun, .7), .18, .12, .025, 0, -1, 0), carrier: token(box(.2, .14, .14, C.teal)) };
    const chips = INVOICES.map(() => { const g = group(0, -1, 0); box(.46, .07, .6, C.paper, 0, 0, 0, g); for (let i = 0; i < 3; i++) box(.3 - i * .05, .006, .025, '#b9b3a2', -.02, .039, .06 + i * .09, g);
      return { g, over: token(box(.4, .012, .13, C.steel, 0, .041, -.2, g)), ok: token(box(.4, .014, .13, C.ok, 0, .042, -.2, g)), no: glow(gBox, mNo, .4, .016, .13, 0, .043, -.2, g), hold: glow(gBox, mHold, .4, .015, .13, 0, .0425, -.2, g) }; });

    // ---------- helper: learn which camera is drawing, and tint the empty space like warm paper
    const geo = W.own(new THREE.BufferGeometry()); geo.setAttribute('position', new THREE.Float32BufferAttribute(new Array(9).fill(0), 3));
    const probe = new THREE.Mesh(geo, W.own(new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }))); probe.frustumCulled = false; probe.castShadow = false;
    const view = { camera: null };
    probe.onBeforeRender = (renderer, scene, camera) => { if (!camera.isOrthographicCamera) return; if (!view.camera) { scene.background.set(PAPER); renderer.setClearColor(PAPER); } view.camera = camera; };
    agent.add(probe);

    const out = { daveFace, agentEyes, panel, keyLight, customer, rep, levels, screenLight, blink, openDrawer, beacon, van, lightGo, lightStop, stamp, dome, tail, dog, hourHand, minuteHand,
      bCust, bang, tick1, bAgent, dots3, bRep, env, reply, asks, facts, chips, marks, termScreen, view, v: new THREE.Vector3(), layer: mountLayer(PARTS, call ? call.chapters.length : BEATS.length, PAPER, FOOT), ...callParts };
    if (call) {
      // The call overlay; `sync` lets the HTML follow the audio even when the kit is not drawing (reduced motion, seeking while paused).
      out.call = mountCall(out.layer, call, { credit: CREDIT });
      out.call.sync = () => { const now = callTime(out.call, 0, duration); updateLayer(out.layer, now, BEATS, PARTS, out.view.camera, out.v); updateCall(out.call, out.layer, call, now, null); };
    }
    ctl.parts = out; ctl.THREE = THREE;
    return out;
  },
  tick({ t: clock, parts: p, W }) {
    expose();
    const t = call ? callTime(p.call, clock, duration) : fixed || calm.matches ? clock : (clock - STILL + duration) % duration;
    const s = W.smooth;
    const win = (a, b, e = .35) => s((t - a) / e) * (1 - s((t - b) / e));
    const go = (a, b) => Math.max(0, Math.min(1, (t - a) / (b - a)));
    const pop = (g, k) => g.scale.setScalar(.0001 + k * (1 + .12 * Math.sin(Math.PI * Math.min(1, k))));
    const put = (m, on, x, y, z) => { if (!on) { m.position.set(0, -1, 0); m.scale.setScalar(.0001); return; } m.position.set(x, y, z); if (m.userData.s) m.scale.copy(m.userData.s); else m.scale.setScalar(1); };
    const fly = (m, a, b, from, to, lift = .5, spin = 0) => { const on = t >= a && t < b, k = s(go(a, b)); put(m, on, from[0] + (to[0] - from[0]) * k, from[1] + (to[1] - from[1]) * k + lift * Math.sin(Math.PI * k), from[2] + (to[2] - from[2]) * k); if (spin) m.rotation.y = spin * k; };
    const pose = (a, { raise = 0, lean = 0, turn = 0, other = 0 }) => {
      W.plant(a, { crouch: .02 + .02 * lean, lean: .04 + .1 * lean, twist: .2 * turn }); a.root.updateMatrixWorld(true);
      p.v.set(-.2, 1.0 + .5 * raise, .3 + .1 * raise); a.root.localToWorld(p.v); W.reach(a, -1, p.v.toArray());
      p.v.set(.2, .95 + .45 * other, .18 + .12 * other); a.root.localToWorld(p.v); W.reach(a, 1, p.v.toArray()); a.head.rotation.set(.05 + .2 * lean, .3 * turn, 0);
    };
    const lerp = (a, b, k) => a + (b - a) * k, wins = list => Math.min(1, list.reduce((sum, [a, b]) => sum + win(a, b, .2), 0));
    const flyOne = (m, list) => { const w = list.find(w => t >= w.a && t < w.b); if (!w) { m.rotation.y = 0; return put(m, false); } const k = s(go(w.a, w.b));
      put(m, true, lerp(w.from[0], w.to[0], k), lerp(w.from[1], w.to[1], k) + w.lift * Math.sin(Math.PI * k), lerp(w.from[2], w.to[2], k)); if (w.spin) m.rotation.y = w.spin * k; };

    p.minuteHand.rotation.z = -3.14; p.hourHand.rotation.z = -1.83;

    // The email: the contractor complains, his message goes through the service window to the agent.
    // His bubble keeps the "!" until an answer that pays him arrives. If the run paid nothing, it never changes.
    const daveTalk = call ? wins(daveTurns) : 0, agentTalk = call ? wins(agentTurns) : 0;
    const angry = call ? 0 : win(email.at + .15, email.at + email.len - .1);
    const happy = call ? win(daveTurns[daveTurns.length - 1][1] + .2, END - .1) : paid ? win(replyIn, END - .1) : 0, waiting = call || paid ? 0 : win(replyIn, END - .1);
    if (call) {
      // On the phone the whole call: the left hand holds the phone at his ear (on the side of his head, never in front of
      // the face). The free hand moves only while he speaks, more in his first, angry turn.
      const first = daveTurns.length ? win(daveTurns[0][0], daveTurns[0][1], .3) : 0, gesture = daveTalk * (.35 + .65 * first);
      W.plant(p.customer, { crouch: .02, lean: .05 + .08 * first, twist: 0 }); p.customer.head.rotation.set(.04 + .06 * first, 0, -.06 * daveTalk);
      p.customer.root.updateMatrixWorld(true);
      p.v.set(-.2, -.1, .0); p.customer.head.localToWorld(p.v); W.reach(p.customer, -1, p.v.toArray());
      p.v.set(.22, .95 + .35 * gesture + .075 * gesture * Math.sin(t * 2), .2 + .18 * gesture); p.customer.root.localToWorld(p.v); W.reach(p.customer, 1, p.v.toArray());
      pop(p.bCust, Math.max(daveTalk, happy)); p.bang.scale.setScalar(.0001); p.tick1.scale.setScalar(happy > .01 && daveTalk < .01 ? 1 : .0001);
      p.bars.forEach((b, i) => { const on = daveTalk > .01; b.scale.set(on ? .06 : .0001, on ? .06 + .2 * daveTalk * Math.abs(Math.sin(t * 9 + i * 1.9)) : .0001, .02); });
    } else {
    pose(p.customer, { raise: angry * (.7 + .12 * Math.sin(t * 9)) + happy * (.9 + .1 * Math.sin(t * 12)) + waiting * (.6 + .12 * Math.sin(t * 9)), other: happy * .9, turn: -.3 * happy, lean: .4 * angry + .4 * waiting });
    pop(p.bCust, win(email.at + .15, END, .3)); p.bang.scale.setScalar(happy > .01 ? .0001 : 1); p.tick1.scale.setScalar(happy > .01 ? 1 : .0001);
    }
    p.tail.rotation.z = .5 * Math.sin(t * 16) * happy;
    flyOne(p.env, envWins); flyOne(p.reply, replyWins);
    p.dome.rotation.z = .25 * Math.sin(t * 40) * win(email.at + 1.2, email.at + 1.5, .1);
    // The agent thinks when it reads the email and each time it writes a proposal.
    const writing = Math.min(1, proposals.reduce((sum, q) => sum + win(q.at + .05, q.at + .6 * q.len), 0));
    const think = Math.min(1, writing + (call ? .8 * agentTalk : win(email.at + 1.8, email.at + email.len + .2)));
    p.levels.forEach((bar,i) => {
      const profile = 1 - Math.abs(i-8)/9;
      bar.scale.y = .024 + think * profile * (.19 + .14*Math.sin(i*4+t*5));
    });
    if (ctl.talk.agent != null) { const k = ctl.talk.agent; p.levels.forEach((bar, i) => { const profile = 1 - Math.abs(i - 8) / 9; bar.scale.y = .024 + k * profile * (.2 + .1 * Math.sin(i * 4 + t * 17) * Math.sin(i * 1.3 + t * 7)); }); }
    p.screenLight.intensity = .2 + .16*(ctl.talk.agent != null ? ctl.talk.agent : think);
    pop(p.bAgent, call ? 0 : writing);
    // Reads: one blue token per real call (five at most are drawn), one fact back per system.
    p.asks.forEach((m, i) => flyOne(m, askWins[i])); for (const kind in p.facts) flyOne(p.facts[kind], factWins[kind]);
    const during = kind => { const r = stepOf(kind); return win(r.at + .2, r.at + r.len, .2); };
    const busy = during('sap'); p.blink.forEach(b => b.scale.setScalar(.03 * (1 + busy)));
    const lookupOn = call ? win(call.lookup.at, call.lookup.confirmed_at + 1.4, .65) : 0, why = call ? win(call.why_from, call.why_to + .5, .5) : 0;
    p.openDrawer.position.z = .36 + .3 * Math.max(during('crm'), lookupOn);
    if (call) {
      p.crmLamp.intensity = .55 * lookupOn;
      // The lookup: the cards come out of the drawer one by one, the right one turns green when Dave names his town,
      // the others go back, and the right one travels to the agent: the check starts for that customer only.
      const L0 = call.lookup, c0 = L0.confirmed_at;
      p.cards.forEach((c, i) => {
        const spot = [.6 + (i - 1) * .44, 1.72 + (i === 1 ? .1 : 0), -1.72], from = [.6, .95, -2.0], a = L0.at + .3 + i * .5, right = i === L0.right;
        if (t < a + .8) fly(c.g, a, a + .8, from, spot, .1);
        else if (right && t >= c0 + 1.0) fly(c.g, c0 + 1.0, c0 + 2.2, spot, [HUB[0], 1.5, HUB[1] + .1], .5);
        else put(c.g, t < (right ? c0 + 1.0 : c0 + .9), ...spot);
        if (!right && t >= c0 + .2 && t < c0 + .9) c.g.scale.setScalar(Math.max(.0001, 1 - go(c0 + .2, c0 + .9)));
        put(c.ok, right && t >= c0, 0, .1, .02);
      });
      // Hold music: three small notes rise beside the agent while the music plays.
      const holdOn = win(call.hold.on, call.hold.off, .3);
      p.notes.forEach((n, i) => { const k = (((t - call.hold.on) / 1.9 + i / 3) % 1 + 1) % 1, on = holdOn > .01;
        put(n, on, -.55 + .16 * i, 1.6 + .8 * k, .5 - .2 * i); if (on) n.scale.setScalar(.0001 + 2.3 * holdOn * Math.sin(Math.PI * k)); });
      // "Why not all six": the van lights up while the question is asked and answered.
      p.vanLamp.intensity = why * 2;
    }
    const asked = Math.max(during('carrier'), why); p.beacon.scale.setScalar(.07 * (1 + 1.1 * asked * Math.max(0, Math.sin(t * 11))));
    p.termScreen.scale.set(.44 * (1 + .06 * asked * Math.sin(t * 12)), .28 * (1 + .06 * asked * Math.sin(t * 12)), .02);
    // One mark per delivery, as the carrier really answered: green check, grey question mark, amber dot.
    p.marks.forEach(m => { pop(m.g, win(m.a, END, .3)); if (m.pulse) m.pulse.scale.set(.065 * (1 + .2 * Math.sin(t * 8)), .065 * (1 + .2 * Math.sin(t * 8)), .02); });
    // The gate: closed and red while it checks or after it sends a proposal back, open and green when it passes.
    const closed = wins(closedWins), shake = wins(shakeWins);
    const passed = gates.some(g => g.passed && t >= g.v && t < END);
    p.lightGo.scale.x = passed ? .2 : .0001;
    p.lightStop.scale.x = .0001 + .2 * closed;
    // The invoices in the proposals: grey = proposed refund, amber = held, green = approved by the gate, red = rejected.
    p.chips.forEach((chip, i) => {
      const c = plan[i], on = t >= c.on && t < c.off; let pos = c.moves.length ? c.moves[0].from : [0, -1, 0];
      for (const m of c.moves) { if (t >= m.b) { pos = m.to; continue; } if (t >= m.a) { const k = s(go(m.a, m.b)); pos = [lerp(m.from[0], m.to[0], k), lerp(m.from[1], m.to[1], k) + m.lift * Math.sin(Math.PI * k), lerp(m.from[2], m.to[2], k)]; } break; }
      let band = ''; for (const [at, name] of c.bands) if (t >= at) band = name;
      put(chip.g, on, pos[0] - (pos[0] > -.35 && pos[0] < 1 ? .05 * Math.sin(t * 30) * shake : 0), pos[1] + (band === 'hold' ? .06 * why * (1 + Math.sin(t * 4)) : 0), pos[2]);
      put(chip.over, on && band === 'over', 0, .041, -.2); put(chip.ok, on && band === 'ok', 0, .042, -.2); put(chip.no, on && band === 'no', 0, .043, -.2); put(chip.hold, on && band === 'hold', 0, .0425, -.2);
    });
    // The approval. With refunds on the desk the rep stamps. With none there is nothing to stamp.
    const some = approval.approved && approval.refunds > 0, look = win(approval.at + .2, approval.at + approval.len + .3);
    const press = some ? win(approval.at + 1.15, approval.at + 1.4, .12) : 0, lift = some ? win(approval.at + .7, approval.at + 1.75) : 0, empty = some ? 0 : win(approval.at + .5, approval.at + approval.len);
    pose(p.rep, { raise: .3 * look + .3 * press + .3 * empty, other: .45 * empty, lean: look, turn: -.25 * look + .2 * win(fin.at, fin.at + 1.2) });
    p.stamp.position.set(.1 - .32 * lift, .9 + .16 * lift * (1 - press), .12);
    pop(p.bRep, some ? win(approval.at + 1.4, fin.at + .7) : 0);

    faceDave(p, ctl.face.dave); faceAgent(p, ctl.face.agent, t);
    applyShot(p);
    updateLayer(p.layer, t, BEATS, PARTS, p.view.camera, p.v);
    if (call) updateCall(p.call, p.layer, call, t, null);
  }
});
}
