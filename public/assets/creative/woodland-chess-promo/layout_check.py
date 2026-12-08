"""Dev check: no text over text, nothing outside the safe box. (Dots now run behind type on purpose; a thin outline separates them.)"""
import numpy as np, woodland_chess_promo as w
def bbox(E):
    b0, b1, text, fk, size, x, y, anc, mode, stag, col, track = E[:12]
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
print('problems:', bad)
