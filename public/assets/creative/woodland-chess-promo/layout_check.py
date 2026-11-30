"""Dev check: no text over text, nothing outside the safe box, no dot cloud inside any word's box."""
import numpy as np, woodland_chess_promo as w
def bbox(E):
    b0, b1, text, fk, size, x, y, anc, mode, stag, col, track = E
    if callable(text): text = text(b1 - 0.2)
    L, wid, asc, desc = w.line(fk, size, text, track)
    ox = x if anc == 'l' else (x - wid / 2 if anc == 'c' else x - wid)
    l, t, r, b = w.font(fk, size).getbbox(text, anchor='ls')
    return (ox + l, y + t, ox + max(wid, r), y + b)
def hit(a, b, p=0): return a[0] < b[2] + p and b[0] < a[2] + p and a[1] < b[3] + p and b[1] < a[3] + p
BX = [bbox(E) for E in w.TEXT]; bad = 0
for k, E in enumerate(w.TEXT):                       # bounds
    x0, y0, x1, y1 = BX[k]
    if x0 < w.SAFE_L - 14 or x1 > w.SAFE_R + 8 or y0 < 96 or y1 > 640:
        print('OUT OF SAFE', E[0], E[2] if isinstance(E[2], str) else 'dyn', [int(v) for v in BX[k]]); bad += 1
seen = set()
for t in np.arange(0, 130, 0.05):                    # text vs text
    act = [k for k, E in enumerate(w.TEXT) if E[0] <= t < E[1] - 0.06]
    for i in act:
        for j in act:
            if i < j and hit(BX[i], BX[j], 10) and (i, j) not in seen:
                seen.add((i, j)); bad += 1; print('TEXT OVERLAP @%.2f' % t, w.TEXT[i][2] if isinstance(w.TEXT[i][2], str) else 'dyn', '|', w.TEXT[j][2] if isinstance(w.TEXT[j][2], str) else 'dyn')
sim = w.Sim(); rows = []
for f in range(w.NF):                                # dots vs text: sample the settled end of every scene
    t, tb, ke, sb = sim.step(f)
    k = w.scene_at(tb); s = w.SCENES[k]; end = w.SCENES[k + 1][0] if k + 1 < len(w.SCENES) else 130
    if 0.85 < (tb - s[0]) / (end - s[0]) < 0.9 and s[0] < 120 or (s[0] >= 120 and abs(tb - 126) < 0.03):
        act = [i for i, E in enumerate(w.TEXT) if E[0] <= tb < E[1] - 0.06]
        P = sim.P; inside = np.zeros(len(P), bool)
        for i in act:
            b = BX[i]; inside |= (P[:, 0] > b[0] - 8) & (P[:, 0] < b[2] + 8) & (P[:, 1] > b[1] - 8) & (P[:, 1] < b[3] + 8)
        rows.append((round(tb, 1), s[1], round(float(inside.mean()) * 100, 1)))
for r in rows:
    if r[2] > 1.5 and r[1] != 'swarm': print('DOTS IN TEXT', r); bad += 1
print('swarm/other rows', [r for r in rows if r[1] == 'swarm'][:6]); print('problems:', bad)
