"use strict";
/* Motion graphics: each function draws one theory as geometry inside its box, driven by local beat b.
   Hairlines, discs, rings, square corners (site art direction). Rose marks the thing that matters. */

function boxC(B) { return [B.x + B.w / 2, B.y + B.h / 2] }

/* 118 nodes: ten chapter clusters on a ring, two synthesis nodes at the core */
function artConstellation(ctx, B, b, count, active) {
  art(B.x, B.y, B.w, B.h, "constellation");
  const [cx, cy] = boxC(B), counts = [12, 14, 21, 9, 11, 7, 14, 8, 11, 9], R = 188; let gi = 0;
  const cen = [];
  counts.forEach((n, c) => { const a = -Math.PI / 2 + c * Math.PI * 2 / 10; cen.push([cx + R * Math.cos(a), cy + R * Math.sin(a)]) });
  ring(ctx, cx, cy, R, C.BONE, .12); ring(ctx, cx, cy, R + 70, C.BONE, .07);
  ctx.save(); ctx.strokeStyle = C.CHAMP; ctx.globalAlpha = .16; ctx.beginPath(); cen.forEach((p, k) => k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.closePath(); ctx.stroke(); ctx.restore();
  ctx.save(); ctx.strokeStyle = C.CHAMP; ctx.globalAlpha = .1; ctx.beginPath(); [0, 3, 7].forEach((k, j) => { const p = cen[k]; j ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]) }); ctx.closePath(); ctx.stroke(); ctx.restore();
  counts.forEach((n, c) => {
    const [px, py] = cen[c], on = c === active, done = c < active;
    if (on) { glow(ctx, px, py, 70, C.ROSE, .22 + .2 * F.kick); ring(ctx, px, py, 46 + 8 * F.kick, C.ROSE2, .6) }
    for (let k = 0; k < n; k++, gi++) {
      const rr = 7.2 * Math.sqrt(k + .5), a = k * 2.39996 + c, x = px + rr * Math.cos(a), y = py + rr * Math.sin(a);
      const vis = clamp((count - gi) / 1.5); if (vis <= 0) continue;
      disc(ctx, x, y, on ? 2.8 : 2.1, on ? C.ROSE2 : done ? C.CHAMP : C.BONE, vis * (on ? 1 : done ? .85 : .5));
    }
  });
  for (let k = 0; k < 2; k++, gi++) { const vis = clamp((count - gi) / 1.5); disc(ctx, cx + (k ? 10 : -10), cy, 3.2, C.ROSE2, vis); if (vis > .5) glow(ctx, cx + (k ? 10 : -10), cy, 40, C.ROSE, .18 * vis) }
  ctx.save(); ctx.globalAlpha = .55 * clamp(count / 118); ctx.strokeStyle = C.ROSE2; tri(ctx, cx, cy + 3, 34, 0, false); ctx.stroke(); ctx.restore();
}

/* Prisoner's Dilemma matrix: the dominant strategy walks the table to the worst equilibrium */
function artPD(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "pd");
  const [cx, cy] = boxC(B), cw = 190, ch = 130, x0 = cx - cw + 30, y0 = cy - ch + 14;
  const cells = [[3, 3], [0, 5], [5, 0], [1, 1]];
  small(ctx, "COOPERATE", x0 + cw / 2, y0 - 18, { al: "c", p: seg(b, .2, .5) }); small(ctx, "DEFECT", x0 + cw * 1.5, y0 - 18, { al: "c", p: seg(b, .35, .5) });
  small(ctx, "COOPERATE", x0 - 14, y0 + ch / 2 + 4, { al: "r", p: seg(b, .5, .5) }); small(ctx, "DEFECT", x0 - 14, y0 + ch * 1.5 + 4, { al: "r", p: seg(b, .65, .5) });
  const g = E.o5(seg(b, 0, 1.2));
  for (let r = 0; r < 2; r++) for (let c = 0; c < 2; c++) {
    const i = r * 2 + c, lit = [1.4 + 0, 3, 4, 5][i], on = b >= lit, k = clamp((b - lit) * 2);
    const x = x0 + c * cw, y = y0 + r * ch;
    ctx.save(); ctx.globalAlpha = .9; ctx.strokeStyle = C.BONE; ctx.globalAlpha = .28 * g; ctx.strokeRect(x + .5, y + .5, cw * g, ch * g); ctx.restore();
    if (on) { ctx.fillStyle = rgba(i === 3 ? C.ROSE : C.CHAMP, (i === 3 ? .22 : .09) * Math.min(1, k + .3)); ctx.fillRect(x + 1, y + 1, cw - 2, ch - 2) }
    const pa = clamp((b - (1.2 + i * .25)) * 3);
    T(ctx, { s: String(cells[i][0]), x: x + cw / 2 - 26, y: y + ch / 2 + 11, size: 34, f: "d", w: 400, col: C.CHAMP, al: "c", p: pa, fx: "fade", ghost: true });
    T(ctx, { s: String(cells[i][1]), x: x + cw / 2 + 26, y: y + ch / 2 + 11, size: 34, f: "d", w: 400, col: C.ROSE2, al: "c", p: pa, fx: "fade", ghost: true });
    T(ctx, { s: ",", x: x + cw / 2, y: y + ch / 2 + 11, size: 28, f: "d", w: 400, col: C.FOG, al: "c", p: pa, fx: "fade", ghost: true });
  }
  if (b > 3) { // best-reply arrows: C,C -> D,C and C,D -> D,D
    const a1 = E.o5(seg(b, 3.2, .8)), a2 = E.o5(seg(b, 4.4, .8));
    ctx.save(); ctx.strokeStyle = C.ROSE2; ctx.fillStyle = C.ROSE2; ctx.lineWidth = 1;
    [[x0 + cw * .5, y0 + ch - 8, x0 + cw * .5, y0 + ch + 20, a1], [x0 + cw * 1.5, y0 + ch - 8, x0 + cw * 1.5, y0 + ch + 20, a2]].forEach(([ax, ay, bx2, by2, a]) => {
      ctx.globalAlpha = a * .9; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(ax, lerp(ay, by2, a)); ctx.stroke();
      if (a > .9) { ctx.beginPath(); ctx.moveTo(ax - 4, by2 - 6); ctx.lineTo(ax, by2); ctx.lineTo(ax + 4, by2 - 6); ctx.stroke() }
    }); ctx.restore();
  }
  if (b > 5.2) { const k = 1 - frac(b - 5.2); ring(ctx, x0 + cw * 1.5, y0 + ch * 1.5, 22 + 60 * (1 - k) , C.ROSE2, .6 * k, 1.2) ; frame(ctx, x0 + cw + 6, y0 + ch + 6, cw - 12, ch - 12, C.ROSE2, .9) }
  small(ctx, "YOU  /  THEM", cx, y0 + ch * 2 + 52, { al: "c", p: seg(b, 1.5, .6), col: C.ASH });
}

/* Nash equilibrium by underlining best replies */
const NASH = [[[2, 2], [0, 3], [1, 0]], [[3, 0], [1, 1], [0, 2]], [[1, 2], [2, 0], [3, 3]]];
function artNash(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "nash");
  const [cx, cy] = boxC(B), cw = 150, ch = 104, x0 = cx - cw * 1.5 + 14, y0 = cy - ch * 1.5;
  const rowBR = [0, 1, 2].map(c => { let m = 0; for (let r = 1; r < 3; r++) if (NASH[r][c][0] > NASH[m][c][0]) m = r; return m });
  const colBR = [0, 1, 2].map(r => { let m = 0; for (let c = 1; c < 3; c++) if (NASH[r][c][1] > NASH[r][m][1]) m = c; return m });
  ["X", "Y", "Z"].forEach((s, c) => small(ctx, s, x0 + c * cw + cw / 2, y0 - 16, { al: "c", p: seg(b, .1 + c * .15, .5), size: 12 }));
  ["A", "B", "C"].forEach((s, r) => small(ctx, s, x0 - 16, y0 + r * ch + ch / 2 + 4, { al: "r", p: seg(b, .1 + r * .15, .5), size: 12 }));
  const g = E.o5(seg(b, 0, 1.1));
  for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) {
    const x = x0 + c * cw, y = y0 + r * ch, pa = clamp((b - (1 + r * .3 + c * .08)) * 3);
    ctx.save(); ctx.strokeStyle = C.BONE; ctx.globalAlpha = .24 * g; ctx.strokeRect(x + .5, y + .5, cw * g, ch * g); ctx.restore();
    T(ctx, { s: String(NASH[r][c][0]), x: x + cw / 2 - 22, y: y + ch / 2 + 9, size: 28, f: "d", w: 400, col: C.CHAMP, al: "c", p: pa, fx: "fade", ghost: true });
    T(ctx, { s: String(NASH[r][c][1]), x: x + cw / 2 + 22, y: y + ch / 2 + 9, size: 28, f: "d", w: 400, col: C.ROSE2, al: "c", p: pa, fx: "fade", ghost: true });
    // underline row-player best replies (champagne), column-player best replies (rose)
    if (rowBR[c] === r) { const u = E.o5(seg(b, 2.4 + c * .35, .5)); line(ctx, x + cw / 2 - 34, y + ch / 2 + 18, x + cw / 2 - 34 + 24 * u, y + ch / 2 + 18, C.CHAMP, .95, 1.5) }
    if (colBR[r] === c) { const u = E.o5(seg(b, 4.2 + r * .35, .5)); line(ctx, x + cw / 2 + 10, y + ch / 2 + 18, x + cw / 2 + 10 + 24 * u, y + ch / 2 + 18, C.ROSE2, .95, 1.5) }
    if (rowBR[c] === r && colBR[r] === c && b > 5.9) {
      const k = 1 - frac(b - 5.9) * (b < 7 ? 1 : 0); ctx.fillStyle = rgba(C.ROSE, .2 * clamp(b - 5.9)); ctx.fillRect(x + 1, y + 1, cw - 2, ch - 2); frame(ctx, x + 4, y + 4, cw - 8, ch - 8, C.ROSE2, .95, 12);
      ring(ctx, x + cw / 2, y + ch / 2, 20 + 70 * (1 - k), C.ROSE2, .5 * k, 1.2);
    }
  }
}

/* Cournot: reaction lines and the cobweb that walks to (4,4) */
function artCournot(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "cournot");
  const px = B.x + 44, py = B.y + B.h - 44, s = (B.w - 90) / 12.5, X = q => px + q * s, Y = q => py - q * s;
  line(ctx, px, py, px + 12.4 * s, py, C.BONE, .45); line(ctx, px, py, px, py - 12.4 * s, C.BONE, .45);
  for (let q = 2; q <= 12; q += 2) { line(ctx, X(q), py, X(q), py + 5, C.BONE, .4); line(ctx, px - 5, Y(q), px, Y(q), C.BONE, .4); small(ctx, String(q), X(q), py + 20, { al: "c", size: 10, f: "m", ls: 0, col: C.ASH, p: seg(b, .3, .6) }); small(ctx, String(q), px - 12, Y(q) + 4, { al: "r", size: 10, f: "m", ls: 0, col: C.ASH, p: seg(b, .3, .6) }) }
  small(ctx, "OUTPUT OF FIRM 1", px + 6 * s, py + 40, { al: "c", p: seg(b, .5, .6), col: C.ASH }); small(ctx, "FIRM 2", px + 8, py - 12.6 * s, { p: seg(b, .5, .6), col: C.ASH });
  const u1 = E.o5(seg(b, .3, 1.2)), u2 = E.o5(seg(b, .6, 1.2));
  line(ctx, X(6), Y(0), X(6 - 6 * u1), Y(12 * u1), C.CHAMP, .95, 1.4);
  line(ctx, X(0), Y(6), X(12 * u2), Y(6 - 6 * u2), C.ROSE2, .95, 1.4);
  // cobweb: q2 -> q1 = (12-q2)/2 ; q1 -> q2 = (12-q1)/2, one step per beat
  const pts = [[.6, 10.6]]; let q1 = .6, q2 = 10.6; for (let k = 0; k < 7; k++) { if (k % 2 === 0) { q1 = (12 - q2) / 2; pts.push([q1, q2]) } else { q2 = (12 - q1) / 2; pts.push([q1, q2]) } }
  ctx.save(); ctx.strokeStyle = C.BONE; ctx.lineWidth = 1.2; ctx.globalAlpha = .9; ctx.beginPath();
  const n = clamp((b - 1.8) / 5.2) * (pts.length - 1), full = Math.floor(n);
  for (let k = 0; k <= full && k < pts.length; k++) { const p = pts[k]; k ? ctx.lineTo(X(p[0]), Y(p[1])) : ctx.moveTo(X(p[0]), Y(p[1])) }
  if (full < pts.length - 1 && b > 1.8) { const a = pts[full], c2 = pts[full + 1], f = n - full; ctx.lineTo(X(lerp(a[0], c2[0], f)), Y(lerp(a[1], c2[1], f))) }
  ctx.stroke(); ctx.restore();
  if (b > 1.8) { const p = pts[Math.min(full, pts.length - 1)]; disc(ctx, X(p[0]), Y(p[1]), 3, C.BONE) }
  if (b > 6.4) { const k = frac(b - 6.4); disc(ctx, X(4), Y(4), 5, C.ROSE2); ring(ctx, X(4), Y(4), 8 + 50 * k, C.ROSE2, .6 * (1 - k), 1.2); small(ctx, "COURNOT POINT  (4, 4)", X(4) + 22, Y(4) - 16, { p: seg(b, 6.4, .5), col: C.ROSE2 }) }
}

/* Subgame perfect equilibrium: backward induction prunes empty threats */
const LEAF = [[4, 2], [1, 1], [3, 0], [2, 3], [0, 2], [5, 1], [1, 4], [2, 2]];
function artTree(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "tree");
  const lx = [B.x + 40, B.x + 40 + (B.w - 150) / 3, B.x + 40 + 2 * (B.w - 150) / 3, B.x + B.w - 110];
  const ys = k => B.y + 32 + (k + .5) * (B.h - 64) / 8;
  // node positions
  const lv3 = [0, 1, 2, 3, 4, 5, 6, 7].map(k => [lx[3], ys(k)]);
  const lv2 = [0, 1, 2, 3].map(k => [lx[2], (lv3[2 * k][1] + lv3[2 * k + 1][1]) / 2]);
  const lv1 = [0, 1].map(k => [lx[1], (lv2[2 * k][1] + lv2[2 * k + 1][1]) / 2]);
  const root = [lx[0], (lv1[0][1] + lv1[1][1]) / 2];
  // backward induction, computed
  const c2 = [0, 1, 2, 3].map(k => LEAF[2 * k][0] >= LEAF[2 * k + 1][0] ? 2 * k : 2 * k + 1);
  const c1 = [0, 1].map(k => LEAF[c2[2 * k]][1] >= LEAF[c2[2 * k + 1]][1] ? 2 * k : 2 * k + 1);
  const c0 = LEAF[c2[c1[0]]][0] >= LEAF[c2[c1[1]]][0] ? 0 : 1;
  const g = E.o5(seg(b, 0, 1.6)); const t2 = seg(b, 2.2, .7), t1 = seg(b, 3.7, .7), t0 = seg(b, 5.0, .7);
  const edge = (a, c, on, k) => {
    const dead = k < 1 ? false : true; ctx.save(); ctx.lineWidth = on ? 1.6 : 1; ctx.strokeStyle = on ? C.ROSE2 : C.BONE; ctx.globalAlpha = (on ? 1 : lerp(.4, .1, k)) * g;
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(a[0] + (c[0] - a[0]) * g, a[1] + (c[1] - a[1]) * g); ctx.stroke(); ctx.restore();
  };
  // level 2 -> leaves
  lv2.forEach((n, k) => [0, 1].forEach(j => { const leaf = 2 * k + j, on = c2[k] === leaf; edge(n, lv3[leaf], on && t2 > 0, on ? 0 : t2) }));
  lv1.forEach((n, k) => [0, 1].forEach(j => { const c = 2 * k + j, on = c1[k] === j + 0 * 0 ? (c1[k] === 2 * k + j) : false; edge(n, lv2[c], c1[k] === c && t1 > 0, c1[k] === c ? 0 : t1) }));
  [0, 1].forEach(j => edge(root, lv1[j], c0 === j && t0 > 0, c0 === j ? 0 : t0));
  // nodes
  [[root, "1"], ...lv1.map(n => [n, "2"]), ...lv2.map(n => [n, "1"])].forEach(([n, who]) => { disc(ctx, n[0], n[1], 5, C.VOID, 1); ring(ctx, n[0], n[1], 5, who === "1" ? C.CHAMP : C.ROSE2, .9, 1.2) });
  // leaves with payoffs, dimmed when pruned
  lv3.forEach((n, k) => {
    const keep = c2.includes(k), pa = clamp((b - 1.4 - k * .08) * 3);
    const chosen = (c2[c1[c0]] === k);
    const dim = (t2 > 0 && !keep) ? lerp(1, .22, t2) : (t1 > 0 && keep && !c1.map((cc, j) => c2[cc]).includes(k)) ? lerp(1, .22, t1) : 1;
    const dim2 = (t0 > 0 && keep && c1.map(cc => c2[cc]).includes(k) && c2[c1[c0]] !== k) ? lerp(1, .22, t0) : 1;
    T(ctx, { s: `${LEAF[k][0]}, ${LEAF[k][1]}`, x: n[0] + 14, y: n[1] + 4, size: 14, f: "m", w: 400, col: chosen && t0 > .5 ? C.ROSE2 : C.BONE, p: pa, fx: "fade", alpha: dim * dim2, ghost: true });
  });
  if (b > 5.7) { const k = frac(b - 5.7), n = lv3[c2[c1[c0]]]; ring(ctx, n[0] + 36, n[1], 10 + 40 * k, C.ROSE2, .6 * (1 - k)); small(ctx, "SUBGAME PERFECT", B.x + B.w / 2, B.y + B.h - 4, { al: "c", col: C.ROSE2, p: seg(b, 5.7, .5) }) }
  small(ctx, "PLAYER 1", lx[0], B.y + 12, { p: seg(b, .3, .5), col: C.CHAMP }); small(ctx, "PLAYER 2", lx[1], B.y + 12, { p: seg(b, .4, .5), col: C.ROSE2 }); small(ctx, "PLAYER 1", lx[2], B.y + 12, { p: seg(b, .5, .5), col: C.CHAMP });
}

/* Replicator dynamics on the strategy simplex: trails spiral to the interior equilibrium */
let SIMP = null;
function artSimplex(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "simplex");
  const [cx, cy0] = boxC(B), side = Math.min(B.w - 60, (B.h - 90) * 1.1547), h = side * .866, cy = cy0 + 8;
  const V = [[cx, cy - h * 2 / 3], [cx + side / 2, cy + h / 3], [cx - side / 2, cy + h / 3]];
  const toXY = x => [x[0] * V[0][0] + x[1] * V[1][0] + x[2] * V[2][0], x[0] * V[0][1] + x[1] * V[1][1] + x[2] * V[2][1]];
  if (!SIMP) {
    const A = [[0, -1.25, 1], [1, 0, -1.25], [-1.25, 1, 0]]; SIMP = [];
    for (let k = 0; k < 16; k++) {
      const a = rnd(k * 3.3 + 1), c = rnd(k * 7.7 + 2); let x = [.04 + a * .9, .04 + (1 - a) * c * .9, 0]; x[2] = Math.max(.02, 1 - x[0] - x[1]); const s0 = x[0] + x[1] + x[2]; x = x.map(v => v / s0);
      const tr = [x.slice()];
      for (let n = 0; n < 700; n++) { const f = A.map(r => r[0] * x[0] + r[1] * x[1] + r[2] * x[2]), av = f[0] * x[0] + f[1] * x[1] + f[2] * x[2]; x = x.map((v, i) => v + .02 * v * (f[i] - av)); const s = x[0] + x[1] + x[2]; x = x.map(v => v / s); tr.push(x.slice()) }
      SIMP.push(tr);
    }
  }
  const g = E.o5(seg(b, 0, 1.2));
  ctx.save(); ctx.strokeStyle = C.BONE; ctx.globalAlpha = .09 * g; ctx.beginPath();
  for (let k = 1; k < 10; k++) { const f = k / 10; [[0, 1, 2], [1, 2, 0], [2, 0, 1]].forEach(([a0, b0, c0]) => { const p = [lerp(V[a0][0], V[b0][0], f), lerp(V[a0][1], V[b0][1], f)], q2 = [lerp(V[a0][0], V[c0][0], f), lerp(V[a0][1], V[c0][1], f)]; ctx.moveTo(p[0], p[1]); ctx.lineTo(q2[0], q2[1]) }) }
  ctx.stroke(); ctx.restore();
  ctx.save(); ctx.strokeStyle = C.BONE; ctx.globalAlpha = .55 * g; ctx.lineWidth = 1; tri(ctx, cx, cy, h * 2 / 3, 0, true); ctx.stroke(); ctx.restore();
  ["A", "B", "C"].forEach((s, k) => small(ctx, s, V[k][0] + (k === 0 ? 0 : k === 1 ? 16 : -16), V[k][1] + (k === 0 ? -14 : 18), { al: "c", p: seg(b, .3 + k * .15, .5), size: 12, col: C.CHAMP }));
  const steps = Math.floor(clamp((b - 1) / 6.5) * 640);
  SIMP.forEach((tr, k) => {
    if (steps < 2) return; ctx.save(); ctx.lineWidth = 1; ctx.strokeStyle = k % 3 === 0 ? C.ROSE2 : C.CHAMP;
    const s0 = Math.max(0, steps - 150); ctx.beginPath(); for (let n = s0; n <= steps; n += 2) { const p = toXY(tr[n]); n === s0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1]) }
    ctx.globalAlpha = .6; ctx.stroke(); ctx.restore(); const p = toXY(tr[steps]); disc(ctx, p[0], p[1], 2.2, k % 3 === 0 ? C.ROSE2 : C.BONE, .95);
  });
  const eq = toXY([1 / 3, 1 / 3, 1 / 3]), k2 = frac(b); disc(ctx, eq[0], eq[1], 3, C.ROSE2, clamp(b - 1)); ring(ctx, eq[0], eq[1], 6 + 30 * k2, C.ROSE2, .4 * (1 - k2) * clamp(b - 1));
}

/* Shapley value: average marginal contribution over all six arrival orders, computed */
const SHV = { A: 10, B: 20, C: 30, AB: 40, AC: 60, BC: 70, ABC: 100 };
function shapley() {
  const perms = [["A", "B", "C"], ["A", "C", "B"], ["B", "A", "C"], ["B", "C", "A"], ["C", "A", "B"], ["C", "B", "A"]], key = s => s.split("").sort().join("");
  const out = perms.map(p => { const m = {}; let cur = ""; p.forEach(pl => { const nxt = key(cur + pl); m[pl] = SHV[nxt] - (cur ? SHV[cur] : 0); cur = nxt }); return m });
  return { perms, out };
}
function artShapley(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "shapley");
  const { perms, out } = shapley(), [cx] = boxC(B), dy = B.y + 130;
  const pos = { A: [cx - 92, dy + 50], B: [cx + 92, dy + 50], C: [cx, dy - 52] }, rad = { A: 74, B: 90, C: 106 };
  const kk = clamp(Math.floor(b - 1.6), 0, 5), sub = frac(b - 1.6), act = b >= 1.6;
  Object.keys(pos).forEach(pl => { const [x, y] = pos[pl], gi = clamp((b - .1 * "ABC".indexOf(pl)) * 1.5); ctx.save(); ctx.globalAlpha = .55 * gi; ctx.strokeStyle = C.BONE; ctx.beginPath(); ctx.arc(x, y, rad[pl] * E.o5(gi), 0, 6.283); ctx.stroke(); ctx.restore();
    if (act) { const order = perms[kk].indexOf(pl) + 1; const fill = order <= 1 + Math.floor(sub * 3) ; if (fill) { ctx.fillStyle = rgba(C.ROSE, .13); ctx.beginPath(); ctx.arc(x, y, rad[pl], 0, 6.283); ctx.fill() } }
    small(ctx, pl, x, y + 6, { al: "c", size: 22, f: "d", w: 400, ls: 0, col: C.CHAMP, p: gi }); });
  if (act) small(ctx, "ORDER " + perms[kk].join(" → "), cx, dy + 150, { al: "c", p: 1, col: C.ROSE2, size: 12 });
  // running averages
  const acc = { A: 0, B: 0, C: 0 }; const upto = act ? kk + clamp(sub * 3) : 0;
  for (let k = 0; k < 6; k++) { const wgt = clamp(upto - k); ["A", "B", "C"].forEach(pl => acc[pl] += out[k][pl] * wgt) }
  const cnt = Math.max(upto, .001), by0 = B.y + 330;
  ["A", "B", "C"].forEach((pl, r) => {
    const y = by0 + r * 50, v = acc[pl] / cnt, fin = { A: 15, B: 25, C: 60 }[pl] || 0, w = (B.w - 150) * clamp(v / 70);
    small(ctx, pl, B.x + 8, y + 5, { size: 14, f: "d", w: 500, ls: 0, col: C.CHAMP, p: seg(b, 1, .5) });
    line(ctx, B.x + 40, y, B.x + B.w - 90, y, C.BONE, .12 * clamp(b - 1));
    ctx.fillStyle = rgba(pl === "C" ? C.ROSE2 : C.CHAMP, .9); ctx.fillRect(B.x + 40, y - 3, w, 6);
    small(ctx, v.toFixed(1), B.x + B.w - 4, y + 5, { al: "r", size: 15, f: "m", ls: 0, col: C.BONE, p: seg(b, 1.4, .5) });
  });
  if (b > 7.4) { const k = frac(b - 7.4); small(ctx, "φ = (15, 25, 60)", cx, by0 + 140, { al: "c", col: C.ROSE2, p: 1, size: 13, f: "m", ls: 0 }) }
  small(ctx, "AVERAGE MARGINAL CONTRIBUTION", B.x + B.w / 2, by0 - 30, { al: "c", col: C.ASH, p: seg(b, 1, .6), size: 10 });
}

/* nested triangles: the mark's own geometry, recursed (a picture inside a picture inside a picture) */
function artTriNest(ctx, B, b, o = {}) {
  art(B.x, B.y, B.w, B.h, "trinest");
  const [cx, cy] = boxC(B), R0 = o.R || 190, t = F.t, n = o.n || 8;
  glow(ctx, cx, cy, 300, C.ROSE, .10 + .12 * F.pulse);
  ring(ctx, cx, cy, R0 * 1.34, C.CHAMP, .5 * seg(b, 0, 1)); star(ctx, cx, cy - R0 * 1.34 - 4, 26, C.BONE, .9 * seg(b, .3, 1)); star(ctx, cx, cy + R0 * 1.34 + 4, 26, C.BONE, .9 * seg(b, .3, 1));
  for (let k = 0; k < n; k++) {
    const u = E.o5(seg(b, .3 + k * .28, .9)), s = Math.pow(.76, k), r = R0 * s * (1 + .05 * F.kick * (1 - k / n)) * u;
    const rot = (k % 2 ? 1 : -1) * (t * .06 * (k + 1) * .6) * 0 + (k % 2 ? .0 : 0) + Math.sin(t * .5 + k) * .05, up = k % 2 === 0;
    ctx.save(); ctx.lineWidth = k === 0 ? 1.6 : 1; ctx.strokeStyle = k === Math.floor(b - .3) % n ? C.ROSE2 : C.CHAMP; ctx.globalAlpha = (k === 0 ? .95 : .85 - k * .07) * (k === Math.floor(b - .3) % n ? 1 : 1);
    tri(ctx, cx, cy + (up ? 0 : 0), r, rot, up); ctx.stroke(); ctx.restore();
  }
  const lv = Math.floor(clamp(b - .3, 0, n - 1)); disc(ctx, cx, cy + 4, 3 + 3 * F.kick, C.ROSE2, clamp(b - 2));
}

/* belief rings: each level orbits and points at the level below it */
function artLevels(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "levels");
  const [cx, cy] = boxC(B), t = F.t, rs = [46, 104, 162, 220], act = Math.floor(b / 1.5);
  const pts = [];
  rs.forEach((r, k) => {
    const u = E.o5(seg(b, k * .5, .9)), on = Math.min(3, Math.floor(clamp(b - 3.2, 0, 99) / 1.2)) === k && b > 3.2;
    ring(ctx, cx, cy, r * u, on ? C.ROSE2 : C.BONE, on ? .8 : .22, on ? 1.4 : 1);
    const a = t * (.55 + k * .22) * (k % 2 ? -1 : 1) + k * 1.7, p = [cx + r * Math.cos(a), cy + r * Math.sin(a)]; pts.push(p);
    if (u > .8) { disc(ctx, p[0], p[1], on ? 5 : 3.4, on ? C.ROSE2 : C.CHAMP, .95); if (on) ring(ctx, p[0], p[1], 8 + 14 * F.kick, C.ROSE2, .5) }
    small(ctx, "L" + k, cx + r * u * .7071 + 6, cy - r * u * .7071 - 6, { size: 10, f: "m", ls: 0, col: on ? C.ROSE2 : C.ASH, p: seg(b, k * .5 + .5, .4) });
  });
  for (let k = 0; k < 3; k++) if (b > k * .5 + 1) line(ctx, pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1], C.CHAMP, .35);
  glow(ctx, cx, cy, 80, C.ROSE, .25); disc(ctx, cx, cy, 3, C.BONE);
}

/* metagame: a game whose cells are themselves games, answered by policy */
function artMetaMatrix(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "meta");
  const [cx, cy] = boxC(B), S = 400, x0 = cx - S / 2, y0 = cy - S / 2, depth = 3;
  const rec = (x, y, s, d, id) => {
    const u = E.o5(seg(b, d * .9 + (id % 4) * .06, .8)); if (u <= 0) return;
    const h = s / 2; ctx.save(); ctx.strokeStyle = C.BONE; ctx.globalAlpha = (.55 - d * .12) * u; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(x + h, y + s * (1 - u) / 2); ctx.lineTo(x + h, y + s - s * (1 - u) / 2); ctx.moveTo(x + s * (1 - u) / 2, y + h); ctx.lineTo(x + s - s * (1 - u) / 2, y + h); ctx.stroke(); ctx.restore();
    if (d < depth - 1) for (let q = 0; q < 4; q++) rec(x + (q % 2) * h, y + Math.floor(q / 2) * h, h, d + 1, id * 4 + q + 1);
  };
  rec(x0, y0, S, 0, 1); frame(ctx, x0, y0, S, S, C.BONE, .5, 14);
  // policy cells flash on each beat (the other player's reply rule)
  const bt = Math.floor(b), cs = S / 8;
  for (let k = 0; k < 6; k++) { const id = bt * 7 + k * 13; const gx = Math.floor(rnd(id) * 8), gy = Math.floor(rnd(id + 3) * 8), on = k === 0 ? 1 : .5 - k * .07; if (b > 2.5) { ctx.fillStyle = rgba(k === 0 ? C.ROSE : C.CHAMP, (k === 0 ? .3 : .12) * on * (.5 + .5 * (1 - frac(b)))); ctx.fillRect(x0 + gx * cs + 1, y0 + gy * cs + 1, cs - 2, cs - 2) } }
  small(ctx, "A GAME ABOUT THE GAME", cx, y0 + S + 30, { al: "c", p: seg(b, 3, .6), col: C.ROSE2 });
}

/* synthesis: six ideas converge into one board */
function artFusion(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "fusion");
  const [cx, cy] = boxC(B), R = 196, t = F.t; glow(ctx, cx, cy, 260, C.ROSE, .10 + .14 * F.pulse);
  ring(ctx, cx, cy, R, C.BONE, .16); ring(ctx, cx, cy, R * .55, C.BONE, .1);
  const conv = E.io(seg(b, 5, 2.5));
  for (let k = 0; k < 6; k++) {
    const a = -Math.PI / 2 + k * Math.PI / 3 + t * .08 * (1 - conv), r = R * (1 - conv * .7), x = cx + r * Math.cos(a), y = cy + r * Math.sin(a), u = E.o5(seg(b, k * .5 + .2, .7));
    const on = Math.floor(b - .2) % 6 === k && b < 5;
    line(ctx, cx, cy, lerp(cx, x, u), lerp(cy, y, u), on ? C.ROSE2 : C.CHAMP, on ? .9 : .3);
    if (u > .6) { disc(ctx, x, y, on ? 6 : 4, on ? C.ROSE2 : C.CHAMP, .95); if (on) ring(ctx, x, y, 9 + 30 * frac(b - .2), C.ROSE2, .5 * (1 - frac(b - .2))) }
  }
  const sc = lerp(.6, 1, conv); ctx.save(); ctx.strokeStyle = C.ROSE2; ctx.lineWidth = 1.4; ctx.globalAlpha = .4 + .6 * conv; tri(ctx, cx, cy + 6, 70 * sc * (1 + .08 * F.kick), 0, true); ctx.stroke(); ctx.restore();
  ctx.save(); ctx.strokeStyle = C.CHAMP; ctx.globalAlpha = conv; tri(ctx, cx, cy + 6, 44 * sc, 0, true); ctx.stroke(); ctx.restore();
  star(ctx, cx, cy - R - 6, 22, C.BONE, .9 * seg(b, .5, 1)); star(ctx, cx, cy + R + 6, 22, C.BONE, .9 * seg(b, .5, 1));
}

/* payoff saddle: the minimax point of a zero-sum game, as a rotating wire mesh */
function artSaddle(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "saddle");
  const [cx, cy0] = boxC(B), cy = cy0 + 10, N = 15, sc = 150, rot = F.t * .35 + .5, tilt = .95, ct = Math.cos(tilt), st = Math.sin(tilt);
  const proj = (x, y, z) => { const rx = x * Math.cos(rot) - y * Math.sin(rot), ry = x * Math.sin(rot) + y * Math.cos(rot); return [cx + rx * sc, cy + (ry * st - z * ct * 1.1) * sc * .9] };
  const z = (x, y) => (x * x - y * y) * .62 * (1 + .1 * F.kick), g = E.o5(seg(b, 0, 2.2)), n = Math.round(N * g);
  ctx.save(); ctx.lineWidth = 1;
  for (let pass = 0; pass < 2; pass++) for (let i = 0; i <= N; i++) {
    ctx.beginPath(); for (let j = 0; j <= N; j++) { const u = -1 + 2 * i / N, v = -1 + 2 * j / N; const p = pass ? proj(v, u, z(v, u)) : proj(u, v, z(u, v)); j ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]) }
    const m = Math.abs(-1 + 2 * i / N); ctx.strokeStyle = m < .12 ? C.ROSE2 : C.CHAMP; ctx.globalAlpha = (m < .12 ? .9 : .42) * Math.min(1, g * 1.4); ctx.stroke();
  }
  ctx.restore();
  const p0 = proj(0, 0, 0), k = frac(b); disc(ctx, p0[0], p0[1], 4, C.ROSE2, clamp(b - 2)); ring(ctx, p0[0], p0[1], 8 + 34 * k, C.ROSE2, .5 * (1 - k) * clamp(b - 2));
  small(ctx, "MINIMAX  =  MAXIMIN", B.x + B.w / 2, B.y + B.h - 8, { al: "c", p: seg(b, 2.5, .6), col: C.ROSE2 });
}

/* P(strong | Premium) = p / (p + (1-p) b), the site's own formula, plotted */
function artCurve(ctx, B, b) {
  art(B.x, B.y, B.w, B.h, "curve");
  const px = B.x + 56, py = B.y + B.h - 70, pw = B.w - 90, ph = B.h - 170, p = .4, f = bb => p / (p + (1 - p) * bb);
  const X = v => px + v * pw, Y = v => py - v * ph;
  line(ctx, px, py, px + pw, py, C.BONE, .45); line(ctx, px, py, px, py - ph - 6, C.BONE, .45);
  [0, .5, 1].forEach(v => { line(ctx, px - 5, Y(v), px, Y(v), C.BONE, .4); small(ctx, v.toFixed(1), px - 12, Y(v) + 4, { al: "r", size: 10, f: "m", ls: 0, col: C.ASH, p: seg(b, .2, .5) }); line(ctx, X(v), py, X(v), py + 5, C.BONE, .4); small(ctx, v.toFixed(1), X(v), py + 20, { al: "c", size: 10, f: "m", ls: 0, col: C.ASH, p: seg(b, .2, .5) }) });
  line(ctx, px, Y(p), px + pw, Y(p), C.CHAMP, .25); small(ctx, "PRIOR p = 0.4", px + 10, Y(p) + 18, { col: C.CHAMP, p: seg(b, 1, .5), size: 10 });
  small(ctx, "BLUFF RATE b", px + pw / 2, py + 44, { al: "c", col: C.ASH, p: seg(b, .3, .5) }); small(ctx, "P(STRONG | PREMIUM)", px, py - ph - 34, { col: C.ASH, p: seg(b, .3, .5) });
  const u = E.o5(seg(b, .6, 2.6)); ctx.save(); ctx.strokeStyle = C.ROSE2; ctx.lineWidth = 1.8; ctx.beginPath(); for (let i = 0; i <= 80 * u; i++) { const bb = i / 80; i ? ctx.lineTo(X(bb), Y(f(bb))) : ctx.moveTo(X(bb), Y(f(bb))) } ctx.stroke(); ctx.restore();
  [0, .25, .5, .75, 1].forEach((bb, k) => { const a = seg(b, 3.2 + k * .5, .4); if (a > 0) { disc(ctx, X(bb), Y(f(bb)), 3.6, C.BONE, a); small(ctx, f(bb).toFixed(2), X(bb) + (bb > .8 ? -8 : 12), Y(f(bb)) + (bb === 0 ? 18 : -12), { al: bb > .8 ? "r" : "l", size: 11, f: "m", ls: 0, col: C.BONE, p: a }); const kk = frac(b - 3.2 - k * .5); if (kk < .5 && b < 6 + k * .5) ring(ctx, X(bb), Y(f(bb)), 5 + 14 * kk * 2, C.ROSE2, .5 * (1 - kk * 2)) } });
  small(ctx, "HONEST: b = 0  →  P = 1", px + 8, py - 10 - 0, { col: C.ROSE2, p: seg(b, 6, .5), size: 10, ghost: true });
}

/* halftone close-up (built once): a face made of dots, so enlarging the key-art reads as a choice, not as softness */
function mkHalftone(key, sx, sy, sw, sh, dw, dh, cell = 7) {
  const gw = Math.ceil(dw / cell), gh = Math.ceil(dh / cell), t = document.createElement("canvas"); t.width = gw; t.height = gh;
  const tc = t.getContext("2d"); tc.drawImage(TG.IMG.thumb, sx, sy, sw, sh, 0, 0, gw, gh); const d = tc.getImageData(0, 0, gw, gh).data;
  const cv = document.createElement("canvas"); cv.width = dw; cv.height = dh; const c = cv.getContext("2d"); c.fillStyle = C.CHAMP;
  const dots = [];
  for (let y = 0; y < gh; y++) for (let x = 0; x < gw; x++) { const i = (y * gw + x) * 4, l = Math.pow((d[i] * .3 + d[i + 1] * .55 + d[i + 2] * .15) / 255, .62), r = l * cell * .62; if (r > .35) dots.push([x * cell + cell / 2, y * cell + cell / 2, r]) }
  dots.forEach(([x, y, r]) => { c.beginPath(); c.arc(x, y, r, 0, 6.283); c.fill() });
  TG.P[key] = { cv, ch: channels(cv, dw, dh), w: dw, h: dh };
}
