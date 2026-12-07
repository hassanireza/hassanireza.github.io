"use strict";
/* Theory Gambit promo - core: clock, design system, per-glyph kinetic type, portrait/glitch/mesh toolkit.
   Everything is a pure function of the frame number, so renders are deterministic and can be chunked. */
const W = 1280, H = 720, FPS = 30;
const TG = { D: null, IMG: {}, TXT: [], ART: [], P: {} };

/* ---- design system (site tokens: Abyssal Liturgy + champagne rose; rose glow from the key art) ---- */
const C = { VOID: "#08090b", BONE: "#e6e3da", FOG: "#9aa3a8", ASH: "#7f8589", CHAMP: "#d9bfa8", ROSE: "#c4527f", ROSE2: "#e58aa9", ICE: "#9fb4c0" };
const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
const M = 56, TOP = 96, BOT = 624;                         // outer margin and content frame (HUD lives outside 96..624)
const COLW = (W - 2 * M - 11 * 24) / 12, COL = i => M + i * (COLW + 24);   // 12 col grid, 24 gutter
const LT = { x0: M, x1: 628 }, RT = { x0: 652, x1: 1224 }, FT = { x0: M, x1: 1224 };   // text columns
const ARTR = { x: 668, y: 92, w: 556, h: 536 }, ARTL = { x: M, y: 92, w: 564, h: 536 };

const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, t) => a + (b - a) * t;
const E = {
  o3: t => 1 - Math.pow(1 - t, 3), o5: t => 1 - Math.pow(1 - t, 5), io: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
  back: (t, s = 1.7) => { t -= 1; return t * t * ((s + 1) * t + s) + 1 }, expo: t => t >= 1 ? 1 : 1 - Math.pow(2, -10 * t),
};
const rnd = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x) };
const frac = x => x - Math.floor(x);
const seg = (b, a, d) => clamp((b - a) / d);                 // progress of a segment starting at beat a lasting d beats

/* ---- clock ---- */
let F = null;
function clock(i) {
  const t = i / FPS, BEAT = 60 / TG.D.bpm, gb = (t - TG.D.offset) / BEAT;
  const ph = frac(Math.max(gb, 0)), kick = gb < 0 ? 0 : Math.exp(-ph * 4.6), bar = Math.floor(Math.max(gb, 0)) % 4 === 0 ? kick : 0;
  const bass = TG.D.bass[Math.min(i, TG.D.frames - 1)] || 0, hats = TG.D.hats[Math.min(i, TG.D.frames - 1)] || 0;
  return { i, t, gb, beat: Math.floor(Math.max(gb, 0)), ph, kick, bar, bass, hats, pulse: Math.max(kick * .85, bass * .9) };
}

/* ---- per-glyph kinetic type ---- */
const FONTS = { d: "'Cormorant Garamond'", di: "'Cormorant Garamond'", s: "'Jost'", m: "'JetBrains Mono'" };
const fontStr = o => `${o.f === 'di' ? 'italic ' : ''}${o.w || 400} ${o.size}px ${FONTS[o.f || 's']}`;
const MC = new Map();
function glyphX(ctx, o) {
  const key = fontStr(o) + "|" + o.s + "|" + (o.ls || 0);
  let r = MC.get(key); if (r) return r;
  ctx.font = fontStr(o); ctx.letterSpacing = "0px";
  const ls = o.ls || 0, xs = [0];
  for (let i = 1; i <= o.s.length; i++) xs.push(ctx.measureText(o.s.slice(0, i)).width + ls * i);
  r = { xs, w: xs[xs.length - 1] - ls }; MC.set(key, r); return r;
}
function fxIn(k, i, n, p, seed) {
  const st = Math.min(.07, .7 / Math.max(n, 1)), u = clamp((p - i * st) / (1 - st * (n - 1) || 1));
  const R1 = rnd(seed * 13 + i * 7 + 1), R2 = rnd(seed * 17 + i * 3 + 2), R3 = rnd(seed * 5 + i * 11 + 3), mid = (n - 1) / 2;
  switch (k) {
    case "slam": { const e = E.back(u, 2); return { a: clamp(u * 6), dy: lerp(-.35, 0, e), sc: lerp(2.1, 1, e), rot: (R1 - .5) * .35 * (1 - e), dx: 0 } }
    case "rise": { const e = E.o5(u); return { a: 1, dy: lerp(1.1, 0, e), sc: 1, rot: (R1 - .5) * .12 * (1 - e), dx: 0 } }
    case "track": { const e = E.o5(clamp(p / .75)); return { a: clamp(p * 3), dx: (i - mid) * .5 * (1 - e), dy: 0, sc: lerp(1.25, 1, e), rot: 0 } }
    case "scatter": { const u2 = clamp((p - R1 * .18) / (.38 + R2 * .25)), e = E.o5(u2); return { a: clamp(u2 * 4), dx: (R3 - .5) * 3 * (1 - e), dy: (R1 - .5) * 2 * (1 - e), rot: (R2 - .5) * 2.4 * (1 - e), sc: lerp(.5 + R1 * 1.2, 1, e) } }
    case "glitch": { const tt = p - R1 * .25, on = tt > 0, j = on && tt < .12; return { a: on ? (j ? (R2 > .5 ? 1 : .4) : 1) : 0, dx: j ? (R3 - .5) * .4 : 0, dy: j ? (R2 - .5) * .15 : 0, sc: 1, rot: 0 } }
    case "type": return { a: p - (i / n) * .9 >= 0 ? 1 : 0, dx: 0, dy: 0, sc: 1, rot: 0 };
    case "fade": return { a: u, dx: 0, dy: 0, sc: 1, rot: 0 };
    default: return { a: p > 0 ? 1 : 0, dx: 0, dy: 0, sc: 1, rot: 0 };
  }
}
function fxOut(k, i, n, q, seed) {
  const R1 = rnd(seed * 13 + i * 7 + 5), R2 = rnd(seed * 17 + i * 3 + 6), R3 = rnd(seed * 5 + i * 11 + 7), mid = (n - 1) / 2;
  switch (k) {
    case "shatter": { const u = clamp((q - R1 * .08) / .5); return { a: 1 - u * u, dx: (R3 - .5) * 2.6 * u, dy: (R2 - .3) * 1.6 * u + 1.6 * u * u, rot: (R1 - .5) * 3.5 * u, sc: 1 } }
    case "up": { const u = clamp((q - i * .015) / .4); return { a: 1 - u, dx: 0, dy: -1.1 * E.o3(u), rot: 0, sc: 1 } }
    case "blur": { const u = clamp(q / .5); return { a: 1 - u, dx: (i - mid) * .3 * u, dy: 0, rot: 0, sc: 1 + .5 * u } }
    default: return { a: q > 0 ? 0 : 1, dx: 0, dy: 0, rot: 0, sc: 1 };
  }
}
/* T: one line of type. o = {s,x,y(baseline),size,f,w,ls,col,al,p(in 0..1),q(out 0..1),fx,out,seed,maxW,alpha,chroma,gp,ghost,id} */
function T(ctx, o) {
  o = Object.assign({ size: 24, f: "s", w: 400, ls: 0, col: C.BONE, al: "l", p: 1, q: 0, fx: "fade", out: "up", seed: 1, alpha: 1 }, o);
  let g = glyphX(ctx, o);
  if (o.maxW && g.w > o.maxW) { o.size = o.size * o.maxW / g.w; g = glyphX(ctx, o) }
  const n = o.s.length, w = g.w, x0 = o.al === "c" ? o.x - w / 2 : o.al === "r" ? o.x - w : o.x;
  if (o.p <= 0 || o.q >= 1) return { w, x0, size: o.size };
  if (o.q === 0 && !o.ghost) { const dsc = /[gjpqy,;()|\/]/.test(o.s) ? .22 : .02, top = o.f === "m" ? .74 : .70; TG.TXT.push({ x: x0, y: o.y - o.size * top, w, h: o.size * (top + dsc), id: o.id || o.s, solid: o.p >= 1 }) }
  ctx.save(); ctx.font = fontStr(o); ctx.letterSpacing = "0px"; ctx.textBaseline = "alphabetic";
  if (o.fx === "rise") { ctx.beginPath(); ctx.rect(x0 - 12, o.y - o.size * 1.0, w + 24, o.size * 1.38); ctx.clip() }
  for (let i = 0; i < n; i++) {
    const ch = o.s[i]; if (ch === " ") continue;
    const pp = o.gp ? o.gp(i) : o.p;
    const r = o.q > 0 ? fxOut(o.out, i, n, o.q, o.seed) : fxIn(o.fx, i, n, pp, o.seed);
    if (r.a <= .003) continue;
    const gw = g.xs[i + 1] - g.xs[i] - o.ls, cx = x0 + g.xs[i] + gw / 2, cy = o.y - o.size * .3;
    const draw = (dx, col, al) => {
      ctx.save(); ctx.globalAlpha = o.alpha * r.a * al; ctx.fillStyle = col;
      ctx.translate(cx + r.dx * o.size + dx, cy + r.dy * o.size); ctx.rotate(r.rot); ctx.scale(r.sc, r.sc);
      if (o.stroke) { ctx.strokeStyle = col; ctx.lineWidth = o.stroke; ctx.strokeText(ch, -gw / 2, o.size * .3) } else ctx.fillText(ch, -gw / 2, o.size * .3); ctx.restore();
    };
    if (o.chroma > 0.5) { draw(-o.chroma, C.ICE, .55); draw(o.chroma, C.ROSE, .6) }
    draw(0, o.col, 1);
  }
  ctx.restore();
  return { w, x0, size: o.size };
}
/* wrapped paragraph; each line rises on its own beat. returns bottom baseline */
function wrapLines(ctx, o, maxW) {
  ctx.font = fontStr(o); ctx.letterSpacing = (o.ls || 0) + "px";
  const words = o.s.split(" "), lines = []; let cur = "";
  for (const wd of words) { const t = cur ? cur + " " + wd : wd; if (ctx.measureText(t).width > maxW && cur) { lines.push(cur); cur = wd } else cur = t }
  if (cur) lines.push(cur); ctx.letterSpacing = "0px"; return lines;
}
function P(ctx, o, maxW, lh, b, b0, per, dur) {
  const lines = wrapLines(ctx, o, maxW);
  lines.forEach((ln, k) => T(ctx, Object.assign({}, o, { s: ln, y: o.y + k * lh, p: seg(b, b0 + k * per, dur || .6), fx: o.fx || "rise", seed: (o.seed || 1) + k, id: (o.id || "p") + k })));
  return o.y + (lines.length - 1) * lh;
}
const art = (x, y, w, h, n) => TG.ART.push({ x, y, w, h, n });
const line = (ctx, x1, y1, x2, y2, col, a = 1, lw = 1) => { ctx.save(); ctx.globalAlpha = a; ctx.strokeStyle = col; ctx.lineWidth = lw; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.restore() };
const disc = (ctx, x, y, r, col, a = 1) => { ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.2832); ctx.fill(); ctx.restore() };
const ring = (ctx, x, y, r, col, a = 1, lw = 1) => { ctx.save(); ctx.globalAlpha = a; ctx.strokeStyle = col; ctx.lineWidth = lw; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.2832); ctx.stroke(); ctx.restore() };
const glow = (ctx, x, y, r, col, a) => { const g = ctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, rgba(col, a)); g.addColorStop(1, rgba(col, 0)); ctx.fillStyle = g; ctx.fillRect(x - r, y - r, 2 * r, 2 * r) };
const small = (ctx, s, x, y, o = {}) => T(ctx, Object.assign({ s, x, y, size: 11, f: "s", w: 400, ls: 3.2, col: C.FOG, ghost: true }, o));   // art-internal label (not audited as text)

/* ---- portrait toolkit: crops of the key-art, colour-channel split for chromatic aberration ---- */
function mkPortrait(key, sx, sy, sw, sh, dw, dh, o = {}) {
  const cv = document.createElement("canvas"); cv.width = dw; cv.height = dh; const c = cv.getContext("2d");
  c.save(); if (o.flip) { c.translate(dw, 0); c.scale(-1, 1) }
  c.drawImage(TG.IMG.thumb, sx, sy, sw, sh, 0, 0, dw, dh); c.restore();
  if (o.grade) { c.globalCompositeOperation = "multiply"; c.fillStyle = o.grade; c.fillRect(0, 0, dw, dh); c.globalCompositeOperation = "source-over" }
  const fade = (x0, y0, x1, y1, stops) => {
    c.globalCompositeOperation = "destination-in"; const g = c.createLinearGradient(x0, y0, x1, y1);
    stops.forEach(s => g.addColorStop(s[0], `rgba(0,0,0,${s[1]})`)); c.fillStyle = g; c.fillRect(0, 0, dw, dh); c.globalCompositeOperation = "source-over";
  };
  if (o.fadeR) fade(dw - o.fadeR, 0, dw, 0, [[0, 1], [1, 0]]);
  if (o.fadeL) fade(0, 0, o.fadeL, 0, [[0, 0], [1, 1]]);
  if (o.fadeB) fade(0, dh - o.fadeB, 0, dh, [[0, 1], [1, 0]]);
  TG.P[key] = { cv, ch: channels(cv, dw, dh), w: dw, h: dh };
}
function channels(cv, dw, dh) {
  const ch = {};
  [["r", "#ff0000"], ["g", "#00ff00"], ["b", "#0000ff"]].forEach(([k, col]) => {
    const cc = document.createElement("canvas"); cc.width = dw; cc.height = dh; const x = cc.getContext("2d");
    x.drawImage(cv, 0, 0); x.globalCompositeOperation = "multiply"; x.fillStyle = col; x.fillRect(0, 0, dw, dh);
    x.globalCompositeOperation = "destination-in"; x.drawImage(cv, 0, 0); ch[k] = cc;
  });
  return ch;
}
/* o: reveal 0..1 (slice wipe), g glitch 0..1 (band displacement), rgb px split, alpha, seed, sc zoom, ox/oy offset */
function drawP(ctx, key, x, y, o = {}) {
  const Pk = TG.P[key], { reveal = 1, g = 0, rgb = 0, alpha = 1, seed = 1, sc = 1, bands = 24 } = o;
  if (reveal <= 0) return;
  const bh = Pk.h / bands, qt = Math.floor(F.t * 12);
  ctx.save(); ctx.globalAlpha = alpha;
  ctx.beginPath(); ctx.rect(x, y, Pk.w, Pk.h); ctx.clip();
  const cx = x + Pk.w / 2, cy = y + Pk.h / 2; ctx.translate(cx, cy); ctx.scale(sc, sc); ctx.translate(-cx, -cy);
  const layers = rgb > .3 ? [["r", -rgb], ["g", 0], ["b", rgb]] : [[null, 0]];
  for (let k = 0; k < bands; k++) {
    const fr = clamp(reveal * 1.7 - (k / bands) * .7), dir = rnd(k * 3.1 + seed) > .5 ? 1 : -1;
    if (fr <= 0) continue;
    const jit = (g > 0 && rnd(seed * 7 + k * 13 + qt * 31) > 1 - g * 1.3) ? (rnd(seed + k + qt * 17) - .5) * g * 140 : 0;
    const vw = Pk.w * E.o5(fr), sx = dir > 0 ? 0 : Pk.w - vw, sy = k * bh;
    for (const [c, dx] of layers) {
      if (c) ctx.globalCompositeOperation = "lighter";
      ctx.drawImage(c ? Pk.ch[c] : Pk.cv, sx, sy, vw, bh + .6, x + sx + jit + dx, y + sy, vw, bh + .6);
    }
  }
  ctx.restore();
}
/* diamond fishnet mesh (the dress, but alive): nodes drift and bulge on the kick */
function mesh(ctx, bx, by, bw, bh, o = {}) {
  const { cell = 34, amp = 7, a = .2, col = C.CHAMP, k = 0, dots = true, t = F.t, rot = Math.PI / 4, lw = 1 } = o;
  const cx = bx + bw / 2, cy = by + bh / 2, n = Math.ceil(Math.hypot(bw, bh) / cell / 2) + 1, cr = Math.cos(rot), sr = Math.sin(rot);
  const node = (i, j) => {
    const u = i * cell, v = j * cell; let x = u * cr - v * sr, y = u * sr + v * cr;
    const d = Math.hypot(x, y) + 1, wave = Math.sin(d * .02 - t * 2.2) * k * 16;
    x += Math.sin(i * .9 + t * 1.3 + j * .6) * amp + x / d * wave; y += Math.cos(j * .8 + t * 1.1 + i * .5) * amp + y / d * wave;
    return [cx + x, cy + y];
  };
  ctx.save(); ctx.beginPath(); ctx.rect(bx, by, bw, bh); ctx.clip(); ctx.strokeStyle = col; ctx.globalAlpha = a; ctx.lineWidth = lw;
  ctx.beginPath();
  for (let i = -n; i <= n; i++) { for (let j = -n; j <= n; j++) { const p = node(i, j); j === -n ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1]) } }
  for (let j = -n; j <= n; j++) { for (let i = -n; i <= n; i++) { const p = node(i, j); i === -n ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1]) } }
  ctx.stroke();
  if (dots) { ctx.fillStyle = col; ctx.globalAlpha = a * 1.6; for (let i = -n; i <= n; i++) for (let j = -n; j <= n; j++) { const p = node(i, j); ctx.fillRect(p[0] - 1, p[1] - 1, 2, 2) } }
  ctx.restore();
}
/* hairline frame with corner ticks (editorial crop marks) */
function frame(ctx, x, y, w, h, col = C.BONE, a = .35, t = 10) {
  ctx.save(); ctx.strokeStyle = col; ctx.globalAlpha = a; ctx.lineWidth = 1; ctx.beginPath();
  [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]].forEach(([px, py, sx, sy]) => { ctx.moveTo(px + sx * t, py); ctx.lineTo(px, py); ctx.lineTo(px, py + sy * t) });
  ctx.stroke(); ctx.restore();
}
/* four point star, as in the mark */
function star(ctx, x, y, r, col, a = 1, k = .13) {
  ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = col; ctx.beginPath();
  ctx.moveTo(x, y - r); ctx.quadraticCurveTo(x + r * k, y - r * k, x + r, y); ctx.quadraticCurveTo(x + r * k, y + r * k, x, y + r);
  ctx.quadraticCurveTo(x - r * k, y + r * k, x - r, y); ctx.quadraticCurveTo(x - r * k, y - r * k, x, y - r); ctx.fill(); ctx.restore();
}
function tri(ctx, x, y, r, rot = 0, up = true) { const pts = []; for (let k = 0; k < 3; k++) { const a = rot + (up ? -Math.PI / 2 : Math.PI / 2) + k * 2.0944; pts.push([x + r * Math.cos(a), y + r * Math.sin(a)]) } ctx.beginPath(); pts.forEach((p, k) => k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.closePath(); return pts }
/* the exact master logo, composited with screen so its black ground vanishes. box = side in px of the full 1254 square */
function logo(ctx, cx, cy, side, a = 1, o = {}) {
  ctx.save(); ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = a;
  const s = o.sc || 1; ctx.translate(cx, cy); ctx.scale(s, s);
  if (o.chroma > .3) { ctx.globalAlpha = a * .45; ctx.drawImage(TG.IMG.logo, -side / 2 - o.chroma, -side / 2, side, side); ctx.drawImage(TG.IMG.logo, -side / 2 + o.chroma, -side / 2, side, side); ctx.globalAlpha = a }
  ctx.drawImage(TG.IMG.logo, -side / 2, -side / 2, side, side); ctx.restore();
}
