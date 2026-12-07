"use strict";
/* Director. 136 BPM, 4 beats a bar, 48 bars = 192 beats = the whole track. Every entrance is placed on a beat number. */
const CHAPTERS = [["I", "The Map of Games", 12], ["II", "Solution Concepts", 14], ["III", "The Classic Games", 21], ["IV", "Time, Repetition and Evolution", 9], ["V", "Information and Mechanisms", 11],
  ["VI", "Coalitions and Bargaining", 7], ["VII", "The Human Mind", 14], ["VIII", "Frames and Infinite Play", 8], ["IX", "Algorithms", 11], ["X", "Design in Practice", 9]];
const CHAP_BY_ID = { map: 0, solutions: 1, classics: 2, time: 3, information: 4, coalitions: 5, mind: 6, frames: 7, algorithms: 8, craft: 9 };
const LEVEL = { 1: "INTRO", 2: "CORE", 3: "ADVANCED" };
const ent = slug => TG.D.entries.find(e => e.slug === slug);
const sc = document.createElement("canvas"); sc.width = W; sc.height = H; const scx = sc.getContext("2d");
const gh = document.createElement("canvas"); gh.width = W; gh.height = H; const ghx = gh.getContext("2d");
const cv = document.getElementById("cv"), cx = cv.getContext("2d");

/* ---------- shared blocks ---------- */
function nameBlock(ctx, s, tx, y, b, b0, size, maxW, o = {}) {       // wrapped display name, each line slams in on its own sub-beat
  const lines = wrapLines(ctx, { s, size, f: "di", w: 300 }, maxW), lh = size * .93;
  lines.forEach((ln, k) => T(ctx, { s: ln, x: tx.x0, y: y + k * lh, size, f: "di", w: o.w || 300, col: o.col || C.BONE, p: seg(b, b0 + k * .3, .6), q: o.q || 0, fx: o.fx || "slam", out: o.out || "up", seed: 3 + k, id: "nm" + k, chroma: o.chroma || 0 }));
  return { bottom: y + (lines.length - 1) * lh, n: lines.length, lh };
}
function pips(ctx, x, y, lvl, p) {
  for (let k = 0; k < 3; k++) { const a = clamp(p * 3 - k * .5); if (a <= 0) continue; ring(ctx, x + 6 + k * 18, y - 4, 5, C.CHAMP, a, 1); if (k < lvl) disc(ctx, x + 6 + k * 18, y - 4, 5, C.CHAMP, a) }
  TG.TXT.push({ x: x, y: y - 10, w: 54, h: 12, id: "pips", solid: true });
}
function tag(ctx, s, tx, y, p, col, q = 0, size = 12) { return T(ctx, { s, x: tx.x0, y, size, f: "s", w: 400, ls: 5, col: col || C.FOG, p, q, fx: "fade", id: "tag" + y }) }
function rule(ctx, tx, y, p, col = C.BONE, a = .3) { const w = (tx.x1 - tx.x0) * E.o5(p); line(ctx, tx.x0, y, tx.x0 + w, y, col, a) }

/* ---------- scenes ---------- */
// S1 cold open: one word per beat, alternating a big italic with a tracked sans, nothing else competes
function S1(ctx, b) {
  const words = [["Every", 1], ["move", 1], ["IS A", 0], ["reply", 1], ["TO A", 0], ["mind", 1], ["YOU CAN'T", 0], ["see.", 1]];
  const f = seg(b, 0, 1.4); frame(ctx, M, TOP, W - 2 * M, BOT - TOP, C.BONE, .35 * f, 14);
  line(ctx, 640 - 520 * E.o5(f), TOP, 640 + 520 * E.o5(f), TOP, C.BONE, .12); line(ctx, 640 - 520 * E.o5(f), BOT, 640 + 520 * E.o5(f), BOT, C.BONE, .12);
  words.forEach(([w, big], k) => {
    const lb = b - k; if (lb < 0 || lb >= 1.02) return;
    const p = clamp(lb / .55), q = k < 7 ? clamp((lb - .76) / .24) : 0;
    if (big) T(ctx, { s: w, x: 640, y: 412, size: 200, f: "di", w: 300, al: "c", p, q, fx: k % 4 === 1 ? "scatter" : "slam", out: "shatter", seed: k + 1, maxW: 1060, chroma: 7 * F.kick, id: "w" });
    else T(ctx, { s: w, x: 640, y: 392, size: 60, f: "s", w: 300, ls: 27, col: C.CHAMP, al: "c", p, q, fx: "track", out: "up", seed: k + 1, chroma: 5 * F.kick, id: "w" });
  });
  T(ctx, { s: "A game is any situation where your best move depends on what others do.", x: 640, y: 548, size: 19, f: "s", w: 300, ls: 1.2, col: C.FOG, al: "c", p: seg(b, 6.2, 1.2), fx: "fade", id: "cap" });
}

// S2 hero: portrait left, the exact mark, the name, Feel / See / Prove
function heroScene(ctx, b, o) {
  art(0, 0, 640, 720, "portrait");
  const rv = E.o5(seg(b, 0, 1.3)), g = Math.max(.55 * Math.exp(-b * 2.2), .18 * F.kick * (b > 1 ? 1 : 0));
  drawP(ctx, o.key, 0, 0, { reveal: rv, g, rgb: 2 + 7 * F.kick + 10 * (1 - rv), seed: 3 });
  mesh(ctx, 0, 0, 640, 720, { a: .2 * seg(b, .3, 1), k: F.kick, cell: 30, amp: 6 });
  const a = seg(b, o.lb, .9), lc = 9 * (1 - seg(b, o.lb, 1.4)) + 3 * F.kick;
  glow(ctx, 938, 238, 220, C.ROSE, .08 + .1 * F.pulse * a);
  art(788, 96, 300, 300, "logo"); logo(ctx, 938, 246, 300, a, { chroma: lc, sc: 1 + .015 * F.kick });
  const q = o.q ? seg(b, o.q, .9) : 0;
  T(ctx, { s: "THEORY GAMBIT", x: 938, y: 466, size: 60, f: "d", w: 500, ls: 8, al: "c", maxW: 552, p: seg(b, o.tb, 1.3), q, fx: "track", out: "up", chroma: 4 * F.kick, id: "title" });
  const sub = "FEEL · SEE · PROVE", wb = i => i < 4 ? o.sb : i < 11 ? o.sb + 1 : o.sb + 2;
  T(ctx, { s: sub, x: 938, y: 512, size: 15, f: "s", w: 400, ls: 9, col: C.CHAMP, al: "c", gp: i => i < 4 ? seg(b, o.sb, .5) : i < 5 ? seg(b, o.sb + .5, .3) : i < 8 ? seg(b, o.sb + 1, .5) : i < 9 ? seg(b, o.sb + 1.5, .3) : seg(b, o.sb + 2, .5), q, out: "up", fx: "glitch", id: "sub" });
  const n = Math.round(118 * E.o5(seg(b, o.cb, 2.4)));
  T(ctx, { s: o.stat(n), x: 938, y: 560, size: 13, f: "m", w: 400, ls: 3, col: C.FOG, al: "c", p: seg(b, o.cb, .5), q, fx: "fade", out: "up", id: "stat" });
  if (o.cta) T(ctx, { s: "THEORYGAMBIT.GITHUB.IO", x: 938, y: 604, size: 14, f: "s", w: 500, ls: 7, col: C.BONE, al: "c", p: seg(b, o.cta, .8), fx: "track", id: "cta" });
  line(ctx, 938 - 120 * E.o5(seg(b, o.cb, 1.2)), 532, 938 + 120 * E.o5(seg(b, o.cb, 1.2)), 532, C.ROSE2, .5 * (1 - q));
}
const S2 = (ctx, b) => heroScene(ctx, b, { key: "A", lb: 1, tb: 4, sb: 6.5, cb: 10, q: 14.9, stat: n => `${String(n).padStart(3, "0")} THEORIES · 10 CHAPTERS` });

// S3 the number: 118 counts up, nodes light with it, then ten chapters on ten beats
function S3(ctx, b) {
  const n = Math.round(118 * E.o5(seg(b, 0, 4))), q = seg(b, 15.1, .9), act = b >= 4 ? Math.min(9, Math.floor(b - 4)) : -1, tx = LT;
  T(ctx, { s: String(n), x: M, y: 318, size: 250, f: "di", w: 300, col: C.BONE, p: 1, q, out: "up", chroma: 6 * F.kick * (b < 4.2 ? 1 : 0), id: "num" });
  T(ctx, { s: "THEORIES", x: M, y: 358, size: 14, f: "s", w: 400, ls: 10, col: C.CHAMP, p: seg(b, .2, .8), q, fx: "track", id: "th" });
  CHAPTERS.forEach(([rm, nm, ct], k) => {
    const p = seg(b, 4 + k, .55), on = k === act && b < 14.4, y = 400 + k * 20, qq = q;
    if (p <= 0) return;
    T(ctx, { s: rm, x: tx.x0, y, size: 11, f: "m", w: 400, col: on ? C.ROSE2 : C.ASH, p, q: qq, fx: "fade", id: "rm" + k });
    const r = T(ctx, { s: nm, x: tx.x0 + 44, y, size: 15, f: "s", w: on ? 500 : 300, ls: .4, col: on ? C.BONE : C.FOG, p, q: qq, fx: "rise", id: "nm" + k });
    T(ctx, { s: String(ct).padStart(2, "0"), x: tx.x1, y, size: 12, f: "m", w: 400, al: "r", col: on ? C.ROSE2 : C.ASH, p, q: qq, fx: "fade", id: "ct" + k });
    if (qq < .5) line(ctx, tx.x0 + 44 + r.w + 12, y - 4, tx.x1 - 30, y - 4, C.BONE, .1 * p);
  });
  const sp = seg(b, 14, .6);
  if (sp > 0) { T(ctx, { s: "+", x: tx.x0, y: 600, size: 11, f: "m", col: C.ROSE2, p: sp, q, fx: "fade", id: "rm10" }); T(ctx, { s: "Synthesis Games", x: tx.x0 + 44, y: 600, size: 15, f: "s", w: 500, col: C.ROSE2, p: sp, q, fx: "rise", ls: .4, id: "nm10" }); T(ctx, { s: "02", x: tx.x1, y: 600, size: 12, f: "m", al: "r", col: C.ROSE2, p: sp, q, fx: "fade", id: "ct10" }) }
  artConstellation(ctx, ARTR, b, n, act); if (q > 0) { ctx.fillStyle = rgba(C.VOID, .7 * q); ctx.fillRect(ARTR.x, ARTR.y, ARTR.w, ARTR.h) }
}

// S4 six featured theories, eight beats each, alternating sides
const FEAT = [
  { slug: "prisoners-dilemma", key: "T > R > P > S", art: artPD }, { slug: "nash-equilibrium", key: "u(s*) ≥ u(sᵢ, s*₋ᵢ)", art: artNash },
  { slug: "cournot", key: "q* = (a − c) / 3  per firm", art: artCournot }, { slug: "subgame-perfect", key: "solve the last move first", art: artTree },
  { slug: "replicator-dynamics", key: "ẋᵢ = xᵢ ( fᵢ − f̄ )", art: artSimplex }, { slug: "shapley-value", key: "φᵢ = avg marginal contribution", art: artShapley }];
function featTx(f) { return f % 2 === 0 ? LT : RT }
function S4(ctx, b) {
  const f = Math.min(5, Math.floor(b / 8)), lb = b - f * 8, F4 = FEAT[f], e = ent(F4.slug), tx = featTx(f), B = f % 2 === 0 ? ARTR : ARTL, q = seg(lb, 7.3, .7);
  const ci = CHAP_BY_ID[e.chapter];
  tag(ctx, `${CHAPTERS[ci][0]} · ${CHAPTERS[ci][1].toUpperCase()}`, tx, 134, seg(lb, 0, .6), C.FOG, q);
  if (q < 1) { pips(ctx, tx.x0, 168, e.level, seg(lb, .3, .6) * (1 - q)); T(ctx, { s: `${LEVEL[e.level]}  ·  ${String(f + 1).padStart(2, "0")} / 06`, x: tx.x0 + 66, y: 168, size: 11, f: "s", w: 400, ls: 4, col: e.level === 3 ? C.ROSE2 : C.CHAMP, p: seg(lb, .4, .6), q, fx: "fade", id: "lv" }) }
  const nb = nameBlock(ctx, e.name, tx, 246, lb, .5, 76, tx.x1 - tx.x0 - 8, { q, chroma: 5 * F.kick * (lb < 2 ? 1 : 0), fx: f % 2 ? "scatter" : "slam" });
  const ry = nb.bottom + 30; rule(ctx, tx, ry, seg(lb, 2.2, 1) * (1 - q));
  P(ctx, { s: e.idea, x: tx.x0, y: ry + 46, size: 21, f: "s", w: 300, col: C.BONE, ls: .2, alpha: .94, q, out: "up", id: "idea" }, 540, 32, lb, 3, .5, .7);
  rule(ctx, tx, 536, seg(lb, 5.2, 1) * (1 - q), C.ROSE2, .5);
  T(ctx, { s: F4.key, x: tx.x0, y: 570, size: 15, f: "m", w: 400, ls: .5, col: C.ROSE2, p: seg(lb, 5.6, 1.3), q, fx: "type", id: "key" });
  ctx.save(); ctx.globalAlpha = 1 - E.io(seg(lb, 7.35, .6)); F4.art(ctx, B, lb); ctx.restore();
}

// S5 the wall: one theory per beat, a different crop of the portrait each bar
const PANEL = [[250, 40, 230, 361], [270, 70, 170, 267], [200, 250, 300, 471], [140, 200, 280, 440], [0, 300, 300, 472], [60, 0, 458, 720]];
function S5(ctx, b) {
  const E5 = TG.D.entries, k = Math.min(31, Math.floor(b)), idx = Math.floor(k * 116 / 32), e = E5[idx], fb = frac(b), tx = { x0: 440, x1: 1224 };
  const bar = Math.floor(b / 4) % 6;
  art(M, TOP, 336, 528, "panel");
  ctx.save(); ctx.beginPath(); ctx.rect(M, TOP, 336, 528); ctx.clip();
  drawP(ctx, "p" + bar, M, TOP, { reveal: 1, g: .22 * F.kick + (fb < .1 ? .12 : 0), rgb: 2 + 7 * F.kick, sc: 1 + .04 * F.kick, seed: k + 5 });
  mesh(ctx, M, TOP, 336, 528, { a: .22, k: F.kick, cell: 26, amp: 5 }); ctx.restore(); frame(ctx, M, TOP, 336, 528, C.BONE, .5, 12);
  // tick ruler: one tick per theory shown
  for (let i = 0; i < 32; i++) line(ctx, tx.x0 + i * ((tx.x1 - tx.x0) / 31), 112, tx.x0 + i * ((tx.x1 - tx.x0) / 31), i === k ? 124 : 118, i === k ? C.ROSE2 : C.BONE, i <= k ? (i === k ? 1 : .5) : .15);
  const p = clamp(fb / .5), q = clamp((fb - .78) / .22), kind = ["slam", "track", "rise", "scatter"][k % 4];
  T(ctx, { s: `THEORY ${String(idx + 1).padStart(3, "0")} / 118`, x: tx.x0, y: 152, size: 12, f: "s", w: 400, ls: 5, col: C.FOG, p: clamp(fb / .25), q, fx: "glitch", out: "up", id: "idx" });
  T(ctx, { s: LEVEL[e.level], x: tx.x1, y: 152, size: 12, f: "s", w: 400, ls: 5, col: e.level === 3 ? C.ROSE2 : C.CHAMP, al: "r", p: clamp(fb / .25), q, fx: "glitch", out: "up", id: "lvl" });
  const nm = e.name, size = nm.length <= 18 ? 112 : nm.length <= 30 ? 92 : 68, lines = wrapLines(scx, { s: nm, size, f: "di", w: 300 }, tx.x1 - tx.x0), lh = size * .92, y0 = 330 - (lines.length - 1) * lh * .5;
  lines.forEach((ln, j) => T(ctx, { s: ln, x: tx.x0, y: y0 + j * lh, size, f: "di", w: 300, p, q, fx: kind, out: "up", seed: k * 3 + j + 1, chroma: 6 * F.kick, id: "nm" + j }));
  const ci = CHAP_BY_ID[e.chapter];
  T(ctx, { s: `${CHAPTERS[ci][0]} · ${CHAPTERS[ci][1].toUpperCase()}`, x: tx.x0, y: 520, size: 13, f: "s", w: 400, ls: 5, col: C.CHAMP, p: clamp((fb - .1) / .3), q, fx: "fade", out: "up", id: "chap" });
  for (let j = 1; j <= 3; j++) if (k - j >= 0) T(ctx, { s: E5[Math.floor((k - j) * 116 / 32)].name, x: tx.x0, y: 556 + j * 22 - 22 + 22 * 0, size: 14, f: "s", w: 300, ls: .8, col: C.ASH, alpha: .75 - j * .2, p: 1, id: "prev" + j });
}

// S6 the hyper finale: hypergames, levels, metagames, synthetic theories
function S6(ctx, b) {
  const part = Math.min(3, Math.floor(b / 8)), lb = b - part * 8, q = seg(lb, 7.3, .7), e = ent(["hypergame-theory", "hypergame-levels", "metagame-howard"][Math.min(part, 2)]);
  const tx = part === 1 ? RT : LT, B = part === 1 ? ARTL : ARTR; ctx.save(); ctx.globalAlpha = 1 - E.io(seg(lb, 7.35, .6));
  [artTriNest, artLevels, artMetaMatrix, artFusion][part](ctx, B, lb); ctx.restore();
  if (part === 0) {
    tag(ctx, "FINALE · HYPERGAME THEORY", tx, 134, seg(lb, 0, .6), C.ROSE2, q);
    T(ctx, { s: "Hyper", x: tx.x0, y: 282, size: 150, f: "di", w: 300, col: C.BONE, stroke: 1.2, p: seg(lb, .5, .8), q, fx: "scatter", out: "shatter", seed: 4, maxW: 560, chroma: 6 * F.kick, id: "h1" });
    T(ctx, { s: "games", x: tx.x0, y: 426, size: 150, f: "di", w: 300, col: C.BONE, p: seg(lb, 2, .8), q, fx: "slam", out: "shatter", seed: 9, maxW: 560, chroma: 6 * F.kick, id: "h2" });
    P(ctx, { s: e.idea, x: tx.x0, y: 488, size: 17, f: "s", w: 300, col: C.BONE, ls: .2, alpha: .9, q, out: "up", id: "idea" }, 540, 26, lb, 4, .5, .7);
  } else if (part === 1) {
    tag(ctx, "FINALE · THE LEVELS", tx, 134, seg(lb, 0, .6), C.ROSE2, q);
    nameBlock(ctx, e.name, tx, 224, lb, .4, 78, tx.x1 - tx.x0 - 8, { q, chroma: 5 * F.kick * (lb < 2 ? 1 : 0) });
    const rows = [["L0", "Shared reality"], ["L1", "Unaware misperception"], ["L2", "Knowing that others misperceive"], ["L3+", "...and knowing that they know"]], act = lb > 3.2 ? Math.min(3, Math.floor((lb - 3.2) / 1.2)) : -1;
    rows.forEach(([a, s], k) => { const y = 420 + k * 40, p = seg(lb, 2 + k * .9, .6), on = k === act; rule(ctx, tx, y - 26, p * (1 - q), C.BONE, .12); T(ctx, { s: a, x: tx.x0, y, size: 14, f: "m", col: on ? C.ROSE2 : C.ASH, p, q, fx: "type", id: "l" + k }); T(ctx, { s, x: tx.x0 + 56, y, size: 20, f: "s", w: on ? 500 : 300, col: on ? C.BONE : C.FOG, p, q, fx: "rise", id: "ls" + k }) });
  } else if (part === 2) {
    tag(ctx, "FINALE · METAGAME THEORY", tx, 134, seg(lb, 0, .6), C.ROSE2, q);
    T(ctx, { s: "Metagames", x: tx.x0, y: 268, size: 150, f: "di", w: 300, p: seg(lb, .5, .9), q, fx: "scatter", out: "shatter", seed: 12, maxW: 560, chroma: 6 * F.kick, id: "m1" });
    T(ctx, { s: "and the Metagame Theory", x: tx.x0, y: 318, size: 24, f: "d", w: 400, col: C.CHAMP, p: seg(lb, 1.8, .8), q, fx: "rise", id: "m2" });
    P(ctx, { s: e.idea, x: tx.x0, y: 380, size: 18, f: "s", w: 300, col: C.BONE, ls: .2, alpha: .92, q, out: "up", id: "idea" }, 520, 28, lb, 3, .5, .7);
    [["if you play X", "I play Y"], ["if you play Y", "I play X"], ["if you play Z", "I play Y"]].forEach(([a, c], k) => T(ctx, { s: `${a}  →  ${c}`, x: tx.x0, y: 500 + k * 28, size: 15, f: "m", w: 400, col: k === Math.floor(Math.max(0, lb - 5)) % 3 && lb > 5 ? C.ROSE2 : C.FOG, p: seg(lb, 4.8 + k * .5, 1), q, fx: "type", id: "pol" + k }));
  } else {
    tag(ctx, "SYNTHETIC THEORIES", tx, 134, seg(lb, 0, .6), C.ROSE2, q);
    T(ctx, { s: "Synthetic", x: tx.x0, y: 262, size: 140, f: "di", w: 300, p: seg(lb, .5, .9), q, fx: "slam", out: "shatter", seed: 21, maxW: 560, chroma: 6 * F.kick, id: "s1" });
    T(ctx, { s: "theories", x: tx.x0, y: 394, size: 140, f: "di", w: 300, col: C.CHAMP, p: seg(lb, 1.8, .9), q, fx: "scatter", out: "shatter", seed: 23, maxW: 560, chroma: 6 * F.kick, id: "s2" });
    [["FRAMES", "hypergame · level-k · signaling · bayesian games", 3.4], ["BOARD", "dominant strategy · matching pennies · stag hunt · ultimatum · hypergame levels · metagame", 4.6]].forEach(([a, s, b0], k) => {
      const y = 440 + k * 82; rule(ctx, tx, y - 22, seg(lb, b0, .8) * (1 - q), C.ROSE2, .4);
      T(ctx, { s: a, x: tx.x0, y, size: 12, f: "m", w: 500, ls: 3, col: C.ROSE2, p: seg(lb, b0, .5), q, fx: "type", id: "c" + k }); P(ctx, { s, x: tx.x0, y: y + 26, size: 15, f: "s", w: 300, col: C.BONE, ls: .3, q, out: "up", id: "cs" + k }, 540, 22, lb, b0 + .3, .4, .6);
    });
  }
}

// S7 Feel / See / Prove, the site's own three beats
function S7(ctx, b) {
  const part = Math.min(2, Math.floor(b / 8)), lb = b - part * 8, q = seg(lb, 7.3, .7), tx = part === 1 ? LT : RT;
  const heads = ["Feel", "See", "Prove"], subs = ["A seller says Premium. Buy or pass, knowing how many sellers are strong and how this one behaves.", "Tap each kind of seller. The same word is worth different amounts at different levels.", "From a prior and a bluff rate, find how likely a Premium seller is strong."];
  tag(ctx, `0${part + 1} · ${heads[part].toUpperCase()}`, tx, 134, seg(lb, 0, .6), C.ROSE2, q);
  T(ctx, { s: heads[part], x: tx.x0, y: 318, size: 190, f: "di", w: 300, p: seg(lb, .5, .9), q, fx: part === 1 ? "scatter" : "slam", out: "shatter", seed: 31 + part, chroma: 7 * F.kick, id: "hd" });
  rule(ctx, tx, 352, seg(lb, 1.6, 1) * (1 - q), C.BONE, .3);
  const y2 = P(ctx, { s: subs[part], x: tx.x0, y: 396, size: 19, f: "s", w: 300, col: C.BONE, ls: .2, alpha: .92, q, out: "up", id: "sub" }, 520, 30, lb, 2.2, .5, .7);
  ctx.save(); ctx.globalAlpha = 1 - E.io(seg(lb, 7.35, .6));
  if (part === 0) {
    art(0, 0, 640, 720, "halftone"); const rv = E.o5(seg(lb, 0, 1.5)); drawP(ctx, "H", 0, 0, { reveal: rv, g: .25 * F.kick + .5 * Math.exp(-lb * 2), rgb: 2 + 8 * F.kick, sc: 1 + .02 * F.kick, seed: 8 });
    mesh(ctx, 0, 0, 640, 720, { a: .14 * rv, k: F.kick, cell: 40, amp: 8 });
    T(ctx, { s: "TAP · SENSE · DECIDE", x: tx.x0, y: 570, size: 12, f: "s", w: 400, ls: 6, col: C.CHAMP, p: seg(lb, 4.5, 1), q, fx: "glitch", id: "tap" });
  } else if (part === 1) {
    artSaddle(ctx, ARTR, lb);
    T(ctx, { s: "z = x² − y²", x: tx.x0, y: 570, size: 15, f: "m", w: 400, col: C.ROSE2, p: seg(lb, 4.5, 1), q, fx: "type", id: "zz" });
  } else {
    artCurve(ctx, ARTL, lb);
    T(ctx, { s: "P(strong | Premium) = p / (p + (1 − p) b)", x: tx.x0, y: 480, size: 20, f: "m", w: 400, col: C.ROSE2, p: seg(lb, 3, 2.2), q, fx: "type", id: "frm", maxW: 572 });
    [["Honest seller, b = 0:", "the message is proof, P = 1"], ["Naive seller, b = 1:", "the message says nothing, P = p"]].forEach(([a, s], k) => { T(ctx, { s: a, x: tx.x0, y: 530 + k * 30, size: 16, f: "s", w: 500, col: C.CHAMP, p: seg(lb, 5.2 + k * .7, .6), q, fx: "rise", id: "pa" + k }); T(ctx, { s, x: tx.x0 + 178, y: 530 + k * 30, size: 16, f: "s", w: 300, col: C.BONE, p: seg(lb, 5.4 + k * .7, .6), q, fx: "rise", id: "pb" + k, ls: .2 }) });
  }
  ctx.restore();
}

// S8 resolve: the mark and the name, then black
const S8 = (ctx, b) => { heroScene(ctx, b, { key: "A2", lb: .5, tb: 2, sb: 4.5, cb: 7, cta: 10, stat: n => `${String(n).padStart(3, "0")} THEORIES · 10 CHAPTERS` }); const f = seg(b, 14.4, 1.6); if (f > 0) { ctx.fillStyle = rgba("#000000", E.io(f)); ctx.fillRect(0, 0, W, H) } };

const SCENES = [
  { b0: 0, b1: 8, tx: FT, label: "PREMISE", mood: 0, fn: S1 }, { b0: 8, b1: 24, tx: RT, label: "THE ENTRANCE", mood: .5, fn: S2 },
  { b0: 24, b1: 40, tx: LT, label: "THE CATALOG", mood: .3, fn: S3 }, { b0: 40, b1: 88, tx: null, label: "FEATURED THEORIES", mood: .4, fn: S4 },
  { b0: 88, b1: 120, tx: { x0: 440, x1: 1224 }, label: "THE WALL", mood: .5, fn: S5 }, { b0: 120, b1: 152, tx: null, label: "HYPERGAMES AND SYNTHETIC THEORIES", mood: 1, fn: S6 },
  { b0: 152, b1: 176, tx: null, label: "FEEL · SEE · PROVE", mood: .6, fn: S7 }, { b0: 176, b1: 192.5, tx: RT, label: "PLAY THE THEORY", mood: .7, fn: S8 }];
function sceneTx(s, b) {
  if (s.tx) return s.tx;
  if (s.fn === S4) return featTx(Math.min(5, Math.floor(b / 8)));
  if (s.fn === S6) return Math.floor(b / 8) === 1 ? RT : LT;
  if (s.fn === S7) return Math.floor(b / 8) === 1 ? LT : RT;
}

/* ---------- ground, HUD, post ---------- */
let VIG = null, GRAIN = null;
function bg(ctx, mood, s) {
  ctx.globalCompositeOperation = "source-over"; ctx.fillStyle = C.VOID; ctx.fillRect(0, 0, W, H);
  const gr = ctx.createRadialGradient(640, -70, 0, 640, -70, 760); gr.addColorStop(0, "rgba(124,136,145,.13)"); gr.addColorStop(1, "rgba(124,136,145,0)"); ctx.fillStyle = gr; ctx.fillRect(0, 0, W, H);
  const rx = 640 + Math.sin(F.t * .21) * 380, ry = 700 + Math.cos(F.t * .17) * 40; glow(ctx, rx, ry, 620, C.ROSE, (.06 + .13 * mood) + .06 * F.pulse * mood);
  if (mood >= 1) glow(ctx, 1100, 120, 420, C.ROSE, .08 + .08 * F.kick);
}
function hud(ctx, s, b) {
  const tx = sceneTx(s, b); if (!tx) return; const { x0, x1 } = tx, bar = Math.floor(Math.max(F.gb, 0) / 4) + 1, bi = F.beat % 4;
  T(ctx, { s: "THEORY GAMBIT", x: x0, y: 52, size: 11, f: "s", w: 400, ls: 4.5, col: C.BONE, alpha: .85, id: "hud-brand" });
  for (let k = 0; k < 4; k++) { const x = x1 - 4 * 8 - 3 * 7 + k * 15, on = k === bi; ctx.fillStyle = on ? C.ROSE2 : "rgba(230,227,218,.25)"; ctx.globalAlpha = on ? .6 + .4 * F.kick : 1; ctx.fillRect(x, 44, 8, 8); ctx.globalAlpha = 1 }
  TG.TXT.push({ x: x1 - 53, y: 44, w: 53, h: 8, id: "hud-beat", solid: true });
  T(ctx, { s: "BAR " + String(Math.min(bar, 48)).padStart(2, "0"), x: x1 - 53 - 14, y: 52, size: 11, f: "m", w: 400, ls: 1.5, col: C.FOG, al: "r", id: "hud-bar" });
  T(ctx, { s: s.label, x: x0, y: 684, size: 11, f: "s", w: 400, ls: 4.5, col: C.FOG, id: "hud-sec" });
  const tc = Math.min(F.t, TG.D.duration), m = Math.floor(tc / 60), sec = (tc % 60).toFixed(1).padStart(4, "0");
  T(ctx, { s: `0${m}:${sec} · 136 BPM`, x: x1, y: 684, size: 11, f: "m", w: 400, ls: 1.5, col: C.FOG, al: "r", id: "hud-tc" });
  line(ctx, x0, 698, x1, 698, C.BONE, .14); line(ctx, x0, 698, x0 + (x1 - x0) * clamp(F.t / TG.D.duration), 698, C.ROSE2, .9);
}
function post(tear, s) {
  cx.globalCompositeOperation = "source-over"; cx.globalAlpha = 1; cx.drawImage(sc, 0, 0);
  const qt = Math.floor(F.t * 15), g = tear;
  if (g > .04) {
    let y = 0, k = 0; while (y < H) { const h = 6 + Math.floor(rnd(k * 5.1 + qt) * 70); if (rnd(k * 9.7 + qt * 3) < g * 1.2) { const dx = (rnd(k * 2.3 + qt * 7) - .5) * g * 260; cx.drawImage(sc, 0, y, W, h, dx, y, W, h) } y += h; k++ }
    ghx.globalCompositeOperation = "source-over"; ghx.clearRect(0, 0, W, H); ghx.drawImage(sc, 0, 0); ghx.globalCompositeOperation = "multiply"; ghx.fillStyle = C.ROSE; ghx.fillRect(0, 0, W, H);
    cx.globalCompositeOperation = "lighter"; cx.globalAlpha = g * .4; cx.drawImage(gh, 12 * g, 0); cx.globalAlpha = 1; cx.globalCompositeOperation = "source-over";
  }
  const fl = tear * .2 + F.bar * .045 + (F.gb < 0 ? 0 : 0); if (fl > .004) { cx.fillStyle = rgba(C.BONE, fl); cx.fillRect(0, 0, W, H) }
  if (!VIG) { VIG = document.createElement("canvas"); VIG.width = W; VIG.height = H; const v = VIG.getContext("2d"), r = v.createRadialGradient(640, 350, 380, 640, 360, 800); r.addColorStop(0, "rgba(0,0,0,0)"); r.addColorStop(1, "rgba(0,0,0,.62)"); v.fillStyle = r; v.fillRect(0, 0, W, H); v.fillStyle = "rgba(0,0,0,.10)"; for (let y = 0; y < H; y += 3) v.fillRect(0, y, W, 1) }
  cx.drawImage(VIG, 0, 0);
  if (!GRAIN) { GRAIN = document.createElement("canvas"); GRAIN.width = 256; GRAIN.height = 256; const g2 = GRAIN.getContext("2d"), im = g2.createImageData(256, 256); for (let i = 0; i < im.data.length; i += 4) { const v = rnd(i * .37) * 255; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255 } g2.putImageData(im, 0, 0) }
  cx.globalCompositeOperation = "overlay"; cx.globalAlpha = .1; const ox = Math.floor(rnd(F.i * 1.3) * 256), oy = Math.floor(rnd(F.i * 2.9) * 256);
  for (let y = -oy; y < H; y += 256) for (let x = -ox; x < W; x += 256) cx.drawImage(GRAIN, x, y);
  cx.globalAlpha = 1; cx.globalCompositeOperation = "source-over";
}
function sceneAt(gb) { for (const s of SCENES) if (gb < s.b1) return s; return SCENES[SCENES.length - 1] }
function render(i) {
  F = clock(i); TG.TXT.length = 0; TG.ART.length = 0;
  const gbc = Math.max(F.gb, 0), s = sceneAt(gbc), b = gbc - s.b0;
  bg(scx, s.mood, s); scx.save(); s.fn(scx, b); scx.restore(); hud(scx, s, b);
  let tear = 0; SCENES.forEach(sc2 => { if (sc2.b0 > 0) tear = Math.max(tear, Math.exp(-Math.abs(gbc - sc2.b0) * 6.5)) });
  tear = Math.max(tear, F.bar * .1 * (F.beat > 0 ? 1 : 0));
  post(tear, s);
  if (F.gb < 0) { cx.fillStyle = "#000"; cx.fillRect(0, 0, W, H) }
}
/* safe-space audit: text vs text, text vs art, text vs margins, sampled at every half beat */
function audit() {
  const res = { overlap: [], outside: [], samples: 0 }, BEAT = 60 / TG.D.bpm, pad = 3;
  const hit = (a, c) => a.x < c.x + c.w - pad && a.x + a.w > c.x + pad && a.y < c.y + c.h - pad && a.y + a.h > c.y + pad;
  for (const s of SCENES) for (let bt = s.b0 + .25; bt < Math.min(s.b1, 192); bt += .5) {
    const i = Math.round((bt * BEAT + TG.D.offset) * FPS); render(i); res.samples++;
    const T2 = TG.TXT, A2 = TG.ART, tag = `${s.label} @beat ${bt.toFixed(2)}`;
    for (let a = 0; a < T2.length; a++) {
      const t = T2[a];
      if (t.x < M - 2 || t.x + t.w > W - M + 2 || t.y < 40 || t.y + t.h > 706) res.outside.push(`${tag}: "${t.id}" ${Math.round(t.x)},${Math.round(t.y)} w${Math.round(t.w)} h${Math.round(t.h)}`);
      for (let c = a + 1; c < T2.length; c++) if (T2[c].id !== t.id && hit(t, T2[c])) res.overlap.push(`${tag}: text "${t.id}" x "${T2[c].id}"`);
      for (const r of A2) if (hit(t, r)) res.overlap.push(`${tag}: text "${t.id}" x art "${r.n}"`);
    }
  }
  res.overlap = [...new Set(res.overlap)]; res.outside = [...new Set(res.outside)]; return res;
}
/* ---------- boot ---------- */
(async () => {
  const load = src => new Promise(r => { const im = new Image(); im.onload = () => r(im); im.src = src });
  TG.D = await (await fetch("assets/data.json")).json();
  [TG.IMG.thumb, TG.IMG.logo] = await Promise.all([load("assets/thumbnail.jpg"), load("assets/logo.png")]);
  await Promise.all(["italic 300 100px 'Cormorant Garamond'", "500 100px 'Cormorant Garamond'", "400 100px 'Cormorant Garamond'", "300 100px 'Jost'", "400 100px 'Jost'", "500 100px 'Jost'", "400 100px 'JetBrains Mono'"].map(f => document.fonts.load(f)));
  mkPortrait("A", 60, 0, 640, 720, 640, 720, { fadeR: 250, fadeB: 60 }); mkPortrait("A2", 150, 0, 512, 576, 640, 720, { fadeR: 250, fadeB: 60 });
  PANEL.forEach((p, k) => mkPortrait("p" + k, p[0], p[1], p[2], p[3], 336, 528, {}));
  mkHalftone("H", 225, 10, 284, 320, 640, 720, 8);
  window.READY = true;
})();
