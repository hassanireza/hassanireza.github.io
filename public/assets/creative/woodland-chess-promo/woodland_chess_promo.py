"""Woodland Chess: Play with Intent. 1280x720 16:9, 30 fps, 55.7 s. Everything is code: dot particles, kinetic type, HUD.
   python wc_score.py                                     score.wav + bands.npy + kicks.npy
   python woodland_chess_promo.py --save promo.mp4        render and mux the score
   python woodland_chess_promo.py --stills 3,10,20        PNG stills into ./stills
Abyssal Liturgy colours only: Void ground, Bone and Fog type, silver dots. Type sits straight on the picture, separated only by a thin dark outline hugging each glyph (no halo, no vignette).
Type is kinetic: every phrase gets its own entrance (punch, drop, spin, spread, flip, unfold, zoom...), a beat-pulsed hold and its own exit, never a left-to-right reveal.
Picture and music share one clock: 140 BPM, 130 beats, every phrase is placed on a beat."""
import argparse, math, os, random, subprocess, sys, time
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 30
BPM = 140; SPB = 60 / BPM; TOTAL = 130
NF = int(TOTAL * SPB * FPS)
HERE = os.path.dirname(os.path.abspath(__file__))
if not os.path.exists(os.path.join(HERE, 'kicks.npy')):                  # first run: synthesise the score (score.wav + kick times)
    subprocess.check_call([sys.executable, os.path.join(HERE, 'wc_score.py')], cwd=HERE)
KICKS = np.load(os.path.join(HERE, 'kicks.npy')) * SPB          # seconds
# Abyssal Liturgy: Cormorant Garamond italic (display), Jost (body), JetBrains Mono (utility). file, variable weight
FONTS = {'D': ('CormorantGaramond-Italic[wght].ttf', 430), 'S': ('CormorantGaramond-Italic[wght].ttf', 450),
         'J': ('Jost[wght].ttf', 450), 'M': ('JetBrainsMono[wght].ttf', 450), 'B': ('JetBrainsMono[wght].ttf', 550)}
BONE = np.array([230, 227, 218], np.float32); FOG = np.array([154, 163, 168], np.float32); VOID = np.array([8, 9, 11], np.float32)

def clip(x, a=0.0, b=1.0): return np.clip(x, a, b)
def eo(x): x = clip(x); return 1 - (1 - x) ** 3
def eb(x): x = clip(x); return 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2
def eio(x): x = clip(x); return x * x * (3 - 2 * x)
def ebo(x):
    x = float(clip(x))
    if x < 1 / 2.75: return 7.5625 * x * x
    if x < 2 / 2.75: x -= 1.5 / 2.75; return 7.5625 * x * x + 0.75
    if x < 2.5 / 2.75: x -= 2.25 / 2.75; return 7.5625 * x * x + 0.9375
    x -= 2.625 / 2.75; return 7.5625 * x * x + 0.984375

# ------------------------------------------------------------------ text engine
_F = {}; _G = {}; _L = {}
def font(fk, size):
    k = (fk, size)
    if k not in _F:
        f = ImageFont.truetype(os.path.join(HERE, 'fonts', FONTS[fk][0]), size)
        try: f.set_variation_by_axes([FONTS[fk][1]])
        except Exception: pass
        _F[k] = f
    return _F[k]

def glyph(fk, size, ch):
    k = (fk, size, ch)
    if k not in _G:
        f = font(fk, size); asc, desc = f.getmetrics(); adv = f.getlength(ch); pad = int(size * 0.16) + 4
        w = int(math.ceil(adv)) + 2 * pad; h = asc + desc + 2 * pad
        im = Image.new('L', (w, h), 0); ImageDraw.Draw(im).text((pad, pad + asc), ch, font=f, fill=255, anchor='ls')
        _G[k] = (np.asarray(im), adv, asc, desc)
    return _G[k]

def line(fk, size, text, track=0.0):
    k = (fk, size, text, track)
    if k not in _L:
        x = 0.0; L = []; asc = desc = 0
        for ch in text:
            m, adv, a, d = glyph(fk, size, ch); asc, desc = a, d
            if ch == ' ' and fk in ('D', 'S', 'J'): adv += 0.16 * size          # open up word spaces in the serif and sans
            L.append((ch, x, adv)); x += adv + track * size
        _L[k] = (L, x - track * size, asc, desc)
    return _L[k]

def fit(fk, size, text, maxw, track=0.0):
    while size > 20 and line(fk, size, text, track)[1] > maxw: size -= 6
    return size

def blit(layer, m, cx, cy, a):
    h, w = m.shape; x0 = int(round(cx - w / 2)); y0 = int(round(cy - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb: return
    layer[ya:yb, xa:xb] += m[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.float32) * (a / 255.0)

def xform(m, sx, sy, rot):
    """Scale (in glyph axes) then rotate a glyph mask about its centre; the output grows to fit."""
    if abs(sx - 1) < 0.01 and abs(sy - 1) < 0.01 and abs(rot) < 0.3: return m
    sx = max(sx, 0.02); sy = max(sy, 0.02); h, w = m.shape; th = math.radians(rot); c, s_ = math.cos(th), math.sin(th)
    A = np.array([[c, -s_], [s_, c]], np.float32) @ np.diag([sx, sy]).astype(np.float32)
    cr = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], np.float32) @ A.T
    nw = min(1500, int(math.ceil(np.ptp(cr[:, 0]))) + 2); nh = min(1500, int(math.ceil(np.ptp(cr[:, 1]))) + 2)
    Mx = np.zeros((2, 3), np.float32); Mx[:, :2] = A; Mx[:, 2] = np.array([nw / 2, nh / 2], np.float32) - A @ np.array([w / 2, h / 2], np.float32)
    return cv2.warpAffine(m, Mx, (nw, nh), flags=cv2.INTER_LINEAR)

# ---- kinetic vocabulary. Every phrase is given its own entrance and exit; the order letters fire in is random, centre-out or right-to-left, never left-to-right.
IN_DISPLAY = ['punch', 'drop', 'spin', 'spread', 'fromright', 'flip', 'rise', 'zoom', 'unfold']
IN_RISE = ['rise', 'unfold', 'spread', 'zoom', 'flip']
IN_LABEL = ['scramble', 'spreadl', 'dropl', 'popl', 'scramble']
IN_SANS = ['dropl', 'spreadl', 'popl', 'risel']
OUT_DISPLAY = ['zoomout', 'sink', 'squash', 'flyleft', 'shrink', 'rotout']
OUT_LABEL = ['sinkl', 'popout', 'sinkl']
ORDER = {'punch': 'all', 'drop': 'rand', 'spin': 'center', 'spread': 'all', 'fromright': 'rev', 'flip': 'rand', 'rise': 'rand', 'zoom': 'center', 'unfold': 'rand',
         'scramble': 'rand', 'spreadl': 'all', 'dropl': 'rand', 'popl': 'rand', 'risel': 'rand', 'fade': 'all'}
_ORD = {}
def order(idx, n, kind):
    """Rank in [0,1] for each visible glyph: when in the stagger it fires."""
    k = (idx, n, kind)
    if k not in _ORD:
        if n <= 1 or kind == 'all': r = np.zeros(n)
        elif kind == 'rand': r = np.random.default_rng(1000 + idx).permutation(n) / (n - 1)
        elif kind == 'center': d = np.abs(np.arange(n) - (n - 1) / 2); r = d / max(d.max(), 1e-6)
        else: r = 1 - np.arange(n) / (n - 1)                      # 'rev': right to left
        _ORD[k] = r
    return _ORD[k]
SCR = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#/+%'

def draw_text(LB, LF, E, tb, f=0):
    """LB = Bone alpha layer, LF = Fog alpha layer. Kinetic: per-phrase entrance, beat-pulsed hold, per-phrase exit."""
    b0, b1, text, fk, size, x, y, anc, mode, stag, col, track, ist, xst, idx = E
    life = b1 - b0; tl = tb - b0
    if callable(text): text = text(tb)
    L, wid, asc, desc = line(fk, size, text, track)
    ox = x if anc == 'l' else (x - wid / 2 if anc == 'c' else x - wid)
    cxl = ox + wid / 2; cyo = (desc - asc) / 2; vc = y - 0.28 * size
    vis = [i for i, g in enumerate(L) if g[0] != ' ']; n = len(vis)
    if not n: return
    rk = order(idx, n, ORDER.get(ist, 'rand'))
    lab = ist in ('scramble', 'spreadl', 'dropl', 'popl', 'risel', 'fade')
    dur = min(0.30, 0.26 * life) if ist != 'fade' else 0.12
    spread = 0.0 if ist in ('fade', 'punch', 'spread', 'spreadl', 'fromright') else (min(0.35, 0.1 + 0.012 * n, 0.3 * life) if lab else min(0.22, 0.2 * life))
    if ist == 'punch': spread = min(0.06, 0.1 * life)
    pw = float(clip(tl / (dur + spread)))
    ew = 0.0 if life < 0.6 else min(0.25, 0.3 * life); eq = float(clip((tb - (b1 - ew)) / ew)) if ew else 0.0
    ke = kick_env(tb * SPB) if size >= 60 else 0.0
    layer = LB if col == 'bone' else LF
    big = max(size * 0.7, 60); rng = np.random.default_rng(idx * 977)
    sg = rng.choice([-1.0, 1.0], n)
    for j, i in enumerate(vis):
        ch, lx, adv = L[i]; m = glyph(fk, size, ch)[0]
        p = float(clip((tl - rk[j] * spread) / dur)) if ist != 'fade' else float(clip(tl / dur))
        if p <= 0: continue
        q = float(clip(eq * 1.5 - rk[(j * 7) % n] * 0.5)) if ew else 0.0
        if q >= 1: continue
        a = 1.0; sx = sy = 1.0; rot = 0.0; dx = dy = 0.0; ws = 1.0; spr = 1.0
        if p < 1:                                                     # ---- entrance
            if ist == 'punch': ws = 1 + 1.5 * (1 - float(eb(pw))); a = min(1, pw * 6); rot = 5 * sg[j] * (1 - float(eo(pw)))
            elif ist == 'drop': dy = -big * 1.9 * (1 - ebo(p)); a = min(1, p * 8)
            elif ist == 'spin': s_ = max(0.05, float(eb(p))); sx = sy = s_; rot = 140 * sg[j] * (1 - float(eo(p))); a = min(1, p * 6)
            elif ist == 'spread': spr = 1 + 1.4 * (1 - float(eo(pw))); ws = 1.25 - 0.25 * float(eo(pw)); a = min(1, pw * 3)
            elif ist == 'fromright': dx = min(520, size * 1.6) * (1 - float(eb(pw))); a = min(1, pw * 5)
            elif ist == 'flip': sy = max(0.02, float(eb(p))); a = min(1, p * 8)
            elif ist == 'rise': dy = big * 1.1 * (1 - float(eb(p))); sy = 0.65 + 0.35 * float(eo(p)); a = min(1, p * 5)
            elif ist == 'zoom': ws = 0.3 + 0.7 * float(eb(pw)); a = min(1, pw * 4)
            elif ist == 'unfold': sx = max(0.02, float(eb(p))); sy = 0.8 + 0.2 * float(eo(p)); rot = -8 * sg[j] * (1 - float(eo(p))); a = min(1, p * 7)
            elif ist == 'scramble':
                a = min(1, p * 6)
                if p < 0.8: ch = SCR[random.Random(idx * 131 + j * 17 + f // 2).randrange(len(SCR))]; m = glyph(fk, size, ch)[0]
            elif ist == 'spreadl': spr = 1 + 0.9 * (1 - float(eo(pw))); a = min(1, pw * 3)
            elif ist == 'dropl': dy = -size * 0.9 * (1 - ebo(p)); a = min(1, p * 6)
            elif ist == 'popl': ws = 1 + 0.9 * (1 - float(eb(p))); a = min(1, p * 6)
            elif ist == 'risel': dy = size * 0.7 * (1 - float(eb(p))); a = min(1, p * 6)
            else: a = min(1, p * 4)
        if q > 0:                                                     # ---- exit
            if xst == 'zoomout': ws = 1 + 0.5 * float(eio(eq)); a *= 1 - q
            elif xst == 'sink': dy += big * 1.2 * q * q; rot += 25 * sg[j] * q; a *= 1 - q
            elif xst == 'squash': sy *= max(0.02, 1 - float(eio(q))); a *= 1 - q ** 3
            elif xst == 'flyleft': dx -= min(520, size * 2.0) * q * q; a *= 1 - q
            elif xst == 'shrink': ws *= 1 - 0.7 * float(eio(eq)); a *= 1 - q
            elif xst == 'rotout': rot += 90 * sg[j] * q; ws *= 1 - 0.5 * q; a *= 1 - q
            elif xst == 'sinkl': dy += size * 0.6 * q; a *= 1 - q
            elif xst == 'popout': ws *= 1 + 0.4 * q; a *= 1 - q
            else: a *= 1 - q
        elif p >= 1 and size >= 60 and mode != 'static': ws = 1 + 0.03 * ke + 0.014 * float(clip(tl / max(life, 0.1)))   # held: beat pulse + slow push-in
        cx = cxl + (lx + adv / 2 - wid / 2) * ws * spr + dx; cy = vc + (y + cyo - vc) * ws + dy
        blit(layer, xform(m, ws * sx, ws * sy, rot), cx, cy, a)

TEXT = []
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 88, 1192, 100, 612          # resting type never leaves this box (HUD owns the rim)
_RNG = random.Random(11); _LAST = {}
def pick(pool, key):
    c = [s for s in pool if s != _LAST.get(key)]; s = _RNG.choice(c); _LAST[key] = s; return s
def tx(b0, b1, text, fk, size, x, y, anc='l', mode='slam', stag=0.1, col='bone', maxw=None, track=0.0):
    if maxw and not callable(text): size = fit(fk, size, text, maxw, track)
    if mode == 'static': ist, xst = 'fade', 'fade'
    elif mode == 'wipe': ist = pick(IN_LABEL if fk in ('M', 'B') else IN_SANS, 'lab'); xst = pick(OUT_LABEL, 'xlab')
    elif mode == 'rise': ist = pick(IN_RISE, 'rise'); xst = pick(OUT_DISPLAY, 'xdisp')
    else: ist = pick(IN_DISPLAY, 'disp'); xst = pick(OUT_DISPLAY, 'xdisp')
    TEXT.append((b0, b1, text, fk, size, x, y, anc, mode, stag, col, track, ist, xst, len(TEXT)))
def eyebrow(b0, b1, text, x, y, anc='l', size=22, col='fog', stag=0.025):
    tx(b0, b1, text, 'M', size, x, y, anc, 'wipe', stag, col, track=0.12)

D, S, M, B, J = 'D', 'S', 'M', 'B', 'J'
CX = 640; COLW = 540; FULLW = SAFE_R - SAFE_L
DESC = 0.30                                                     # descender depth as a fraction of size; eyebrows sit below it
def head(b0, b1, text, base, size, maxw=COLW, anc='l', x=SAFE_L, mode='slam', stag=0.1):
    """One headline line. Returns the y of its lowest possible ink so the next element can sit clear of it."""
    sz = fit(D, size, text, maxw); tx(b0, b1, text, D, sz, x, base, anc, mode, stag, 'bone'); return base + int(DESC * sz)
def stack(b0, b1, l1, l2, base, size, maxw=COLW, t2=None, b2=None):
    """Two headline lines, one size, line gap 1.18 x size so descenders never touch ascenders."""
    sz = min(fit(D, size, l1, maxw), fit(D, size, l2, maxw)); y2 = base + int(1.18 * sz)
    tx(b0, b1, l1, D, sz, SAFE_L, base, 'l', 'slam', 0.1); tx(t2 if t2 else b0 + 0.5, b2 if b2 else b1, l2, D, sz, SAFE_L, y2, 'l', 'slam', 0.1)
    return y2 + int(DESC * sz)
def sub(b0, b1, text, low, x=SAFE_L, size=22, anc='l', col='fog'):
    eyebrow(b0, b1, text, x, low + 44, anc, size, col)
def mid(b0, b1, text, y=440, size=240, mode='slam'): tx(b0, b1, text, D, size, CX, y, 'c', mode, 0.08, 'bone', maxw=1000)
LOGO = fit(D, 190, 'Woodland', COLW)
# ---- 0-16 intro. Starts mid-position (White to move) and lets the viewer's own knowledge of the game do the work.
eyebrow(0, 2, 'WHITE TO MOVE', CX, 400, 'c', 30)
mid(2, 4, 'Your move.'); mid(4, 6, 'Same board.'); mid(6, 8, 'New edge.')
for b, w, sb in ((8, 'Stockfish.', 'THE ENGINE'), (9, 'Lichess.', 'THE NETWORK'), (10, 'Analysis.', 'THE REVIEW'), (11, 'Lessons.', 'THE LIBRARY')):
    mid(b, b + 1, w); eyebrow(b, b + 1, sb, CX, 440 + int(DESC * 240) + 44, 'c', 26)
mid(12, 14, 'One app.', 440, 250); mid(14, 15.5, 'Play with intent.', 440, 160, 'rise')
# ---- 16-24 drop I: logo (text column left, mark right)
tx(16, 24, 'Woodland', D, LOGO, SAFE_L, 270); y2 = 270 + int(1.18 * LOGO); tx(17, 24, 'Chess', D, LOGO, SAFE_L, y2)
tx(19.5, 24, 'Play with intent.', S, 64, SAFE_L, y2 + 84, 'l', 'rise', 0.03)
eyebrow(20.5, 24, 'AI  ·  MULTIPLAYER  ·  ANALYZE  ·  LEARN', SAFE_L, y2 + 140, 'l', 20)
# ---- 24-48 AI
low = head(24, 28, 'Play the AI.', 240, 180, FULLW); sub(26.5, 28, 'VS STOCKFISH 18 LITE', low, size=24)
low = stack(28, 32, 'Stockfish', '18', 240, 150, t2=28.5)
sub(29.5, 32, 'THE ENGINE RUNS ON YOUR DEVICE', low); eyebrow(30.5, 32, 'WEBASSEMBLY  ·  NO SERVER', SAFE_L, low + 82, 'l', 22)
tx(28, 32, lambda tb: 'DEPTH %02d   EVAL %+.2f' % (min(28, 8 + int((tb - 28) * 20)), 0.3 + 0.9 * math.sin(tb * 2.1)), B, 26, SAFE_L, low + 140, 'l', 'static', 0, 'bone')
head(32, 36, 'Three levels.', 240, 180, FULLW)
for b, w, x in ((32.5, 'RELAXED', 330), (33.5, 'CLASSIC', 640), (34.5, 'EXPERT', 950)):
    tx(b, 36, w, B, 24, x, 606, 'c', 'wipe', 0.04, 'bone', track=0.16)
head(36, 40, 'Ten playing schools.', 190, 120, FULLW)
SCH = ['ATTACKING', 'DYNAMIC', 'POSITIONAL', 'DEFENSIVE', 'SOVIET', 'BRITISH', 'HUNGARIAN', 'CLASSICAL GERMAN', 'AMERICAN', 'UNIVERSAL']
SC_C = (640, 425); SC_R = 118
for s_, nm in enumerate(SCH):
    a = -math.pi / 2 + s_ * 2 * math.pi / 10; lx = SC_C[0] + (SC_R + 34) * math.cos(a); ly = SC_C[1] + (SC_R + 34) * math.sin(a) + 8
    anc = 'l' if math.cos(a) > 0.3 else ('r' if math.cos(a) < -0.3 else 'c')
    tx(36.5 + s_ * 0.22, 40, nm, 'M', 22, lx, ly, anc, 'wipe', 0.02, 'bone', track=0.08)
for b0_, b1_, w_ in ((40, 42, 'No account.'), (42, 44, 'No server.'), (44, 45, 'Just'), (45, 48, 'play.')):
    low = head(b0_, b1_, w_, 240, 190, FULLW)
low = 240 + int(DESC * 190); sub(40.3, 47.6, 'THE COMPUTER MODE NEEDS NO LOGIN AND NO BACKEND', low)
# ---- 48-64 Lichess
low = stack(48, 52, 'Play', 'online.', 250, 170, t2=48.5); sub(49, 52, 'MULTIPLAYER  ·  REAL PEOPLE', low)
low = head(52, 56, 'Lichess.', 290, 165); sub(53, 56, 'SIGN IN WITH YOUR LICHESS ACCOUNT', low); eyebrow(54, 56, 'BOARD API  ·  OAUTH WITH PKCE', SAFE_L, low + 82, 'l', 22)
stack(56, 58, 'Real', 'opponents.', 250, 140, t2=56.5); stack(58, 60, 'Live', 'games.', 250, 140, t2=58.5)
for b, w in ((60, 'Now'), (61, 'see'), (62, 'your'), (63, 'style.')):
    mid(b, b + 1 if b < 63 else 63.5, w, 450, 260)
# ---- 64-88 analyze
low = head(64, 68, 'Analyze.', 280, 160); sub(65, 68, 'EVERY GAME  ·  EVERY MOVE', low)
low = stack(68, 72, 'Your', 'style.', 240, 160, t2=68.5); sub(69, 72, 'ATTACK  ·  FOCUS  ·  DEFEND', low)
RADC = (946, 385); RADR = 150
tx(68.3, 72, 'ATTACK', B, 24, RADC[0], RADC[1] - RADR - 28, 'c', 'wipe', 0.05, 'bone', track=0.16)
tx(68.6, 72, 'FOCUS', B, 24, RADC[0] + RADR * 0.866 + 22, RADC[1] + RADR * 0.5 + 30, 'l', 'wipe', 0.05, 'bone', track=0.16)
tx(68.9, 72, 'DEFEND', B, 24, RADC[0] - RADR * 0.866 - 22, RADC[1] + RADR * 0.5 + 30, 'r', 'wipe', 0.05, 'bone', track=0.16)
low = stack(72, 76, 'Closest', 'players.', 240, 130, maxw=470, t2=72.5); sub(73, 76, 'FROM YOUR GAMES', low)
PL = [('Tal', 91), ('Kasparov', 84), ('Capablanca', 77), ('Petrosian', 71), ('Carlsen', 66)]
for i, (n, v) in enumerate(PL):
    yy = 222 + i * 92
    tx(72.5 + i * 0.4, 76, n, J, 30, 610, yy + 10, 'l', 'wipe', 0.04, 'bone')
    tx(72.9 + i * 0.4, 76, (lambda vv, ii: (lambda tb: '%d%%' % int(vv * eo((tb - 72.9 - ii * 0.4) / 1.2))))(v, i), B, 26, SAFE_R, yy + 10, 'r', 'static', 0, 'bone')
low = head(76, 80, 'Move by move.', 240, 180, FULLW); sub(77, 80, 'STOCKFISH REVIEWS YOUR GAMES ON YOUR DEVICE', low)
stack(80, 84, 'Five things', 'to work on.', 250, 150, maxw=470, t2=80.5)
FT = ['Accuracy', 'Tactical errors', 'Squandered advantages', 'Critical moments', 'Endgame edge']
for i, n in enumerate(FT):
    yy = 222 + i * 92
    tx(80.3 + i * 0.5, 84, '0%d' % (i + 1), 'M', 22, 600, yy + 10, 'l', 'wipe', 0.04, 'fog')
    tx(80.3 + i * 0.5, 84, n, J, 28, 648, yy + 10, 'l', 'wipe', 0.03, 'bone')
stack(84, 88, 'Your', 'games.', 250, 170, t2=84.5, b2=86); head(86, 88, 'device.', 250 + int(1.18 * fit(D, 170, 'games.', COLW)), fit(D, 170, 'games.', COLW))
# ---- 88-108 learn
low = head(88, 92, 'Learn.', 320, 200); sub(89.5, 92, 'STUDY THE BOARD', low, size=26)
for b0_, b1_, w_ in ((92, 93, 'Tactics.'), (93, 94, 'Strategy.'), (94, 96, 'Lore.')): head(b0_, b1_, w_, 280, 160)
low = 280 + int(DESC * 160)
sub(92.2, 93, 'TO SHARPEN YOUR PLAY', low); sub(93.2, 94, 'TO GUIDE IT', low); sub(94.2, 96, 'THE STORIES AND SCIENCE BEHIND THE GAME', low)
low = stack(96, 100, 'Rated', 'puzzles.', 240, 150, t2=96.5); tx(97.5, 100, 'from the Lichess puzzle database', S, 40, SAFE_L, low + 52, 'l', 'rise', 0.02, 'bone', maxw=COLW)
head(100, 101, 'Hints.', 280, 160); head(101, 102, 'Streaks.', 280, 160)
low = stack(102, 104, 'Daily', 'challenge.', 240, 150, t2=102.5); sub(100.2, 104, 'RATINGS  ·  THEMES  ·  ACHIEVEMENTS', low)
for b, w in ((104, 'Get'), (105, 'sharper'), (106, 'every'), (107, 'day.')): mid(b, b + 1, w, 450, 260)
# ---- 108-120 montage: word in the top band, its shape in the band below
WORDS = [('AI', 'STOCKFISH'), ('Online', 'LICHESS'), ('Analyze', 'YOUR STYLE'), ('Learn', 'TACTICS')]
for i in range(4):
    mid(108 + i, 109 + i, WORDS[i][0], 255, 200); eyebrow(108 + i, 109 + i, WORDS[i][1], CX, 255 + int(DESC * 200) + 44, 'c', 26, 'fog', 0.02)
for i in range(8): mid(112 + i * 0.5, 112.5 + i * 0.5, WORDS[i % 4][0], 255, 200)
for i in range(16): mid(116 + i * 0.25, 116.25 + i * 0.25, WORDS[i % 4][0], 255, 200)
# ---- 120-130 call to action
tx(120, 130, 'Woodland', D, LOGO, SAFE_L, 270); tx(120.5, 130, 'Chess', D, LOGO, SAFE_L, y2)
tx(122, 130, 'Play with intent.', S, 64, SAFE_L, y2 + 84, 'l', 'rise', 0.03)
tx(124, 130, 'woodlandchess.github.io', B, 26, SAFE_L, y2 + 140, 'l', 'wipe', 0.03, 'bone', track=0.06)

# ------------------------------------------------------------------ particles
NP = 4200
IDX = np.arange(NP); U = IDX / NP
rs = np.random.default_rng(5); R1, R2, R3 = rs.random(NP), rs.random(NP), rs.random(NP)
G1 = rs.standard_normal(NP); G2 = rs.standard_normal(NP)
def pts(x, y): return np.stack([x, y], 1).astype(np.float32)

def trident_points():
    a = np.asarray(Image.open(os.path.join(HERE, 'assets', 'trident.png')))[..., 3]
    m = (a > 140).astype(np.uint8); h0, w0 = a.shape
    edge = m - cv2.erode(m, np.ones((9, 9), np.uint8)); ex, ey = np.nonzero(edge)[::-1]; ix, iy = np.nonzero(m)[::-1]
    NT = 2400; ne = int(NT * 0.55)
    se = rs.integers(0, len(ex), ne); si = rs.integers(0, len(ix), NT - ne)
    xs = np.concatenate([ex[se], ix[si]]); ys = np.concatenate([ey[se], iy[si]])
    return pts((xs - w0 / 2 + rs.uniform(-1, 1, NT)) / h0, (ys - h0 / 2 + rs.uniform(-1, 1, NT)) / h0)
TRI = trident_points()

def sh_swarm(tb, ke, sb, c=0.0):
    r = (70 + 430 * np.sqrt(R1)) * (1 - 0.8 * c)
    th = R2 * 6.2832 + tb * (0.5 - r / 900) * (1 + 2 * c)
    return pts(640 + r * np.cos(th), 372 + r * np.sin(th) * 0.62)
def sh_trident(tb, ke, sb, cx=942, cy=361, h=380):
    s = h * (1 + 0.03 * math.sin(tb * 1.3) + 0.04 * ke); NT = len(TRI)
    i = np.minimum(IDX, NT - 1); x = cx + TRI[i, 0] * s; y = cy + TRI[i, 1] * s
    k = (IDX - NT) % 3; j = (IDX - NT) / (NP - NT); rad = (190 + 62 * k + 14 * ke) * h / 500
    a = j * 6.2832 * 6 + tb * (0.35 + 0.22 * k) * np.where(k % 2, -1, 1)
    halo = IDX >= NT
    return pts(np.where(halo, cx + rad * np.cos(a), x), np.where(halo, cy + rad * np.sin(a), y))
def sh_wave(tb, ke, sb):                          # band y 393..591
    k = IDX % 5; x = 88 + (IDX // 5) / (NP / 5) * 1104; env = 0.6 + 0.6 * ke
    y = 492 + (k - 2) * 20 + 36 * env * np.sin(x * 0.011 + tb * 2.6 + k * 0.7) + 16 * np.sin(x * 0.027 - tb * 4.1 + k)
    return pts(x, y)
def sh_rings(tb, ke, sb, cx=946, cy=361, r0=34, sp=38):
    k = IDX % 6; r = (r0 + k * sp) * (1 + 0.05 * ke * (k + 1) / 6)
    a = (IDX // 6) / (NP / 6) * 6.2832 + tb * (0.35 + 0.18 * k) * np.where(k % 2, -1, 1)
    return pts(cx + r * np.cos(a), cy + r * np.sin(a))
def sh_cols(tb, ke, sb):                          # bars on a baseline at y 572, 190 tall at most
    g = IDX % 3; j = IDX // 3; col_ = j % 8; row = (j // 8) % 50
    cxs = np.array([330, 640, 950])[g]
    h = np.array([0.34, 0.68, 1.0])[g] * 190 * eo((sb - 0.5 - 1.0 * g) / 0.8) * (1 + 0.03 * ke)
    bar = j < 400
    spark_x = cxs + G1 * 60; spark_y = 572 - h - R1 * 50 - 10 * np.sin(tb * 3 + R2 * 6)
    return pts(np.where(bar, cxs + (col_ - 3.5) * 21, spark_x), np.where(bar, 572 - (row / 49) * h, spark_y))
def sh_schools(tb, ke, sb):
    cx, cy = SC_C; n = 3000; g = IDX % 10
    a = -math.pi / 2 + g * 2 * math.pi / 10
    nx = cx + SC_R * np.cos(a); ny = cy + SC_R * np.sin(a); rr = (12 + 6 * ke) * np.sqrt(R1); th = R2 * 6.2832 + tb * 1.2
    ring = IDX >= n; ra = (IDX - n) / (NP - n) * 6.2832 + tb * 0.4; rad = np.where(IDX % 2 == 0, SC_R, SC_R * 0.5)
    x = np.where(ring, cx + rad * np.cos(ra), nx + rr * np.cos(th)); y = np.where(ring, cy + rad * np.sin(ra), ny + rr * np.sin(th))
    return pts(x, y)
def sh_grid(tb, ke, sb):                          # band y 370..598
    i = IDX % 70; j = (IDX // 70) % 22; gr = IDX < 1540
    x = 88 + i * (1104 / 69); y = 372 + j * (190 / 21)
    y = y + (6 + 14 * ke) * np.sin(i * 0.36 + tb * 3.0 + j * 0.2) * (0.4 + j / 21)
    sx = 88 + R1 * 1104; sy = 372 + ((R2 * 220 - tb * (40 + 60 * R3)) % 220)
    return pts(np.where(gr, x, sx), np.where(gr, y, sy))
_NODES = rs.random((26, 4)) * 6.28
def sh_network(tb, ke, sb, cx=946, cy=365, sx=225, sy=220):
    nx = cx + sx * np.sin(_NODES[:, 0] + tb * 0.19 * (1 + _NODES[:, 3] / 6.28)); ny = cy + sy * np.sin(_NODES[:, 1] + tb * 0.23 * (1 + _NODES[:, 2] / 6.28))
    g = IDX % 26; e = IDX % 52; a = e % 26; b = (a + np.where(e < 26, 1, 5)) % 26
    s = R1; ex = nx[a] + (nx[b] - nx[a]) * s; ey = ny[a] + (ny[b] - ny[a]) * s
    cl = IDX < 2200; th = R2 * 6.2832 + tb * 2; rr = (7 + 5 * ke) * np.sqrt(R3) * 1.6
    return pts(np.where(cl, nx[g] + rr * np.cos(th), ex), np.where(cl, ny[g] + rr * np.sin(th), ey))
def sh_radar(tb, ke, sb, cx=None, cy=None, r=None):
    cx = RADC[0] if cx is None else cx; cy = RADC[1] if cy is None else cy; r = (RADR if r is None else r) * (1 + 0.025 * ke)
    ang = np.array([-90, 30, 150]) * math.pi / 180; v = np.array([0.82, 0.56, 0.70]) * eo((sb - 0.4) / 1.2)
    v = v + 0.03 * np.sin(tb * 2 + np.array([0, 2, 4]))
    D3 = np.stack([np.cos(ang), np.sin(ang)], 1)
    fill = IDX >= 1300
    w0 = R1 ** 0.5; w1 = R2 * (1 - w0); w2 = 1 - w0 - w1
    px = cx + r * (w0 * v[0] * D3[0, 0] + w1 * v[1] * D3[1, 0] + w2 * v[2] * D3[2, 0]); py = cy + r * (w0 * v[0] * D3[0, 1] + w1 * v[1] * D3[1, 1] + w2 * v[2] * D3[2, 1])
    ring = IDX % 3; q = ((IDX % 400) / 400); lv = 0.34 * (1 + ring); e = (IDX // 400) % 3
    ax = D3[e, 0] * (1 - q) + D3[(e + 1) % 3, 0] * q; ay = D3[e, 1] * (1 - q) + D3[(e + 1) % 3, 1] * q
    return pts(np.where(fill, px, cx + r * lv * ax), np.where(fill, py, cy + r * lv * ay))
def sh_bars(tb, ke, sb, vals=(0.91, 0.84, 0.77, 0.71, 0.66), x0=800, sc=290, t0=0.5):
    row = IDX % 5; j = IDX // 5; v = np.array(vals)[row] * eo((sb - t0 - 0.4 * row) / 1.2)
    x = x0 + (j / (NP / 5)) * v * sc; y = 222 + row * 92 + ((j % 3) - 1) * 7 + 2 * np.sin(j * 0.5 + tb * 3)
    return pts(x, y - 8)
def sh_graph(tb, ke, sb):                         # band y 436..600
    x = 88 + (IDX % 200) / 199 * 1104; k = IDX < 1500
    cy_ = 490 + 34 * np.sin(x * 0.012 - tb * 1.4) + 20 * np.sin(x * 0.031 + tb * 2.2) * (0.6 + 0.6 * ke)
    y = np.where(k, cy_ + (IDX % 3 - 1) * 4, cy_ + R1 * (600 - cy_))
    x = np.where(k, x, 88 + np.floor((IDX % 200) / 4) * 4 / 199 * 1104)
    return pts(x, y)
def sh_ladder(tb, ke, sb, prog=None, x0=700, dx=52, dy=46, yb=598):
    p = eio(sb / 3.6) if prog is None else prog
    st = IDX % 9; j = IDX // 9; xs = x0 + st * dx; ys = yb - st * dy
    on = clip(p * 9 - st); loc = j / (NP / 9)
    tx_ = xs + loc * (dx - 8); ty_ = ys + R1 * 6 - (R2 > 0.7) * R3 * dy
    sx = x0 - 36 + R2 * 30; sy = yb + R3 * 8
    return pts(sx + (tx_ - sx) * on, sy + (ty_ - sy) * on + 2 * np.sin(j * 0.2 + tb * 4) * (1 - on))
SHAPES = {'swarm': sh_swarm, 'trident': sh_trident, 'wave': sh_wave, 'rings': sh_rings, 'cols': sh_cols, 'schools': sh_schools,
          'grid': sh_grid, 'network': sh_network, 'radar': sh_radar, 'bars': sh_bars, 'graph': sh_graph, 'ladder': sh_ladder}
MR = {'cx': 640, 'cy': 495, 'r0': 20, 'sp': 18}                      # montage shapes sit in the band under the word
MN = {'cx': 640, 'cy': 495, 'sx': 330, 'sy': 80}
MD = {'cx': 640, 'cy': 495, 'r': 100}
ML = {'prog': 1.0, 'x0': 460, 'dx': 40, 'dy': 17, 'yb': 596}
# (beat, shape, spring K, wander, scatter impulse, kwargs)
SCENES = [
    (0, 'swarm', 2.5, 40, 0, {}), (4, 'swarm', 4.0, 25, 0, {'c': 0.15}), (8, 'swarm', 6.0, 20, 0, {'c': 0.3}), (12, 'swarm', 10.0, 10, 0, {'c': 0.6}),
    (16, 'trident', 55, 2, 900, {}), (24, 'wave', 38, 3, 420, {}), (28, 'rings', 42, 2, 420, {}), (32, 'cols', 45, 2, 420, {}),
    (36, 'schools', 42, 2, 420, {}), (40, 'grid', 40, 2, 420, {}), (48, 'network', 16, 6, 300, {}), (60, 'swarm', 10, 8, 200, {'c': 0.6}),
    (64, 'radar', 50, 2, 900, {}), (72, 'bars', 45, 2, 360, {'x0': 790, 'sc': 300}), (76, 'graph', 40, 2, 360, {}),
    (80, 'bars', 45, 2, 360, {'vals': (0.9, 0.74, 0.6, 0.48, 0.36), 'x0': 990, 'sc': 190}),
    (84, 'rings', 42, 2, 360, {}), (88, 'ladder', 40, 2, 900, {}), (104, 'swarm', 10, 8, 300, {'c': 0.6}),
    (108, 'rings', 50, 2, 500, MR), (109, 'network', 50, 2, 500, MN), (110, 'radar', 50, 2, 500, MD), (111, 'ladder', 50, 2, 500, ML),
    (112, 'rings', 50, 2, 500, MR), (112.5, 'network', 50, 2, 500, MN), (113, 'radar', 50, 2, 500, MD), (113.5, 'ladder', 50, 2, 500, ML),
    (114, 'rings', 50, 2, 500, MR), (114.5, 'network', 50, 2, 500, MN), (115, 'radar', 50, 2, 500, MD), (115.5, 'ladder', 50, 2, 500, ML),
    (116, 'grid', 50, 2, 500, {}), (118, 'wave', 50, 3, 500, {}), (120, 'trident', 55, 2, 1100, {}),
]
def scene_at(tb):
    k = 0
    for i, s in enumerate(SCENES):
        if tb >= s[0]: k = i
    return k
KICK_FRAME = np.array([np.sum(KICKS <= (f + 1) / FPS) - np.sum(KICKS <= f / FPS) for f in range(NF + 2)])

def kick_env(t):
    j = np.searchsorted(KICKS, t, side='right') - 1
    return float(math.exp(-(t - KICKS[j]) * 9)) if j >= 0 and t - KICKS[j] < 0.7 else 0.0

class Sim:
    def __init__(self):
        self.P = pts(rs.random(NP) * W, rs.random(NP) * H); self.V = np.zeros((NP, 2), np.float32); self.sc = -1
        self.tr = np.zeros((H, W), np.float32)
        self.rg = np.random.default_rng(1)
    def step(self, f):
        t = f / FPS; tb = t / SPB; ke = kick_env(t); k = scene_at(tb); s = SCENES[k]
        if k != self.sc:
            if self.sc >= 0 and s[4]:
                d = self.P - np.array([[CX, 372]], np.float32); d /= (np.linalg.norm(d, axis=1, keepdims=True) + 1)
                self.V += d * s[4] * (0.4 + 0.9 * R3[:, None])
            self.sc = k
        sb = tb - s[0]
        sbx = sb
        if s[1] in ('radar', 'ladder', 'rings', 'network') and s[0] >= 108 and s[0] < 116: sbx = sb + 1.6
        T = SHAPES[s[1]](tb, ke, sbx, **s[5])
        Kk, wn = s[2], s[3]
        if s[1] == 'swarm' and 'c' in s[5]:
            c0 = s[5]['c']; Kk = Kk
        for _ in range(2):
            dt = 1 / 60
            A = (T - self.P) * Kk - self.V * (2 * math.sqrt(Kk) * 0.82)
            A += wn * np.stack([np.sin(self.P[:, 1] * 0.013 + t * 1.7 + R1 * 6.28), np.cos(self.P[:, 0] * 0.011 - t * 1.3 + R2 * 6.28)], 1)
            self.V += A * dt; self.P += self.V * dt
        if KICK_FRAME[f] > 0 and s[1] not in ('swarm',) or (KICK_FRAME[f] > 0):
            d = self.P - np.array([[CX, 372]], np.float32); d /= (np.linalg.norm(d, axis=1, keepdims=True) + 1)
            self.V += d * (70 + 90 * R3[:, None]) * (0.6 if s[1] != 'swarm' else 1.0)
        return t, tb, ke, sb

def splat(P, wts):
    x = P[:, 0]; y = P[:, 1]; x0 = np.floor(x).astype(np.int32); y0 = np.floor(y).astype(np.int32); fx = x - x0; fy = y - y0
    ok = (x0 >= 0) & (x0 < W - 1) & (y0 >= 0) & (y0 < H - 1)
    x0, y0, fx, fy, w = x0[ok], y0[ok], fx[ok], fy[ok], wts[ok]
    img = np.zeros(H * W, np.float32); base = y0 * W + x0
    for dx, dy, ww in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        img += np.bincount(base + dy * W + dx, weights=w * ww, minlength=H * W).astype(np.float32)
    return img.reshape(H, W)

# ------------------------------------------------------------------ HUD, colour, post
def make_lut():
    # Abyssal Liturgy ramp for the dots: void -> charcoal -> oxidized silver -> bright silver -> bone; champagne only on rare glints
    xs = np.array([0, .15, .45, .78, 1.0, 1.6, 2.0]); n = 2048; g = np.linspace(0, 2.0, n)
    cols = np.array([[0, 0, 0], [22, 23, 25], [124, 136, 145], [201, 207, 210], [230, 227, 218], [240, 230, 208], [247, 238, 218]], np.float32)
    return np.stack([np.interp(g, xs, cols[:, c]) for c in range(3)], 1).astype(np.uint8)
LUT = make_lut()
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
BG = np.tile(VOID[None, None], (H, W, 1)).astype(np.float32)                                  # flat Void #08090b: blacks stay black, no vignette
OUTLINE = np.array([3, 3, 4], np.float32)                                                       # thin glyph outline colour
OL_K = np.ones((3, 3), np.uint8)
GRAIN = [np.random.default_rng(100 + i).standard_normal((H, W)).astype(np.float32) for i in range(4)]
TABS = ['MULTIPLAYER', 'AI', 'HOME', 'LEARN', 'ANALYZE']
TABX = [330, 485, 640, 795, 950]
def tab_active(tb):
    if tb < 16 or tb >= 128: return -1
    if tb < 24: return 2
    if tb < 48: return 1
    if tb < 64: return 0
    if tb < 88: return 4
    if tb < 108: return 3
    if tb < 120:
        cyc = [1, 0, 4, 3]
        return cyc[int(tb - 108) % 4] if tb < 112 else cyc[int((tb - 112) * 2) % 4] if tb < 116 else cyc[int((tb - 116) * 4) % 4]
    return 2

def hud(LB, LF, tb):
    """Frame furniture. Everything is Fog or Bone at full strength so labels pass AA against the void."""
    for (x, y, dx, dy) in ((30, 30, 1, 1), (W - 30, 30, -1, 1), (30, H - 30, 1, -1), (W - 30, H - 30, -1, -1)):
        cv2.line(LF, (x, y), (x + 30 * dx, y), 0.9, 1, cv2.LINE_AA); cv2.line(LF, (x, y), (x, y + 30 * dy), 0.9, 1, cv2.LINE_AA)
    bar = int(tb // 4) + 1; beat = int(tb % 4) + 1
    for (txt, x, anc) in (('WOODLAND CHESS', 76, 'l'), ('BAR %02d.%d  ·  %d BPM' % (bar, beat, BPM), W - 76, 'r')):
        L, wid, asc, desc = line(M, 20, txt, 0.12); ox = x if anc == 'l' else x - wid
        for ch, lx, adv in L:
            if ch != ' ': blit(LF, glyph(M, 20, ch)[0], ox + lx + adv / 2, 54, 1.0)
    a = tab_active(tb)
    for i, nm in enumerate(TABS):
        L, wid, asc, desc = line(B, 20, nm, 0.12); on = (i == a); layer = LB if on else LF
        for ch, lx, adv in L:
            if ch != ' ': blit(layer, glyph(B, 20, ch)[0], TABX[i] - wid / 2 + lx + adv / 2, H - 50, 1.0)
        if on:
            cv2.line(LB, (int(TABX[i] - wid / 2), H - 34), (int(TABX[i] + wid / 2), H - 34), 1.0, 2, cv2.LINE_AA)
    cv2.line(LF, (30, H - 14), (int(30 + (W - 60) * tb / TOTAL), H - 14), 0.9, 1, cv2.LINE_AA)

FLASH_B = (16, 64, 88, 120, 128)
def render(sim, f, full=True):
    t, tb, ke, sb = sim.step(f)
    if not full: return None
    rg = np.random.default_rng(f)
    wts = (0.8 + 0.5 * R3 + 0.6 * ke).astype(np.float32)
    dots = cv2.GaussianBlur(splat(sim.P, wts), (0, 0), 1.4) * 7.0
    sim.tr *= 0.74; sim.tr += dots
    z = 1.012; M_ = np.float32([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H / 2]]); sim.tr = cv2.warpAffine(sim.tr, M_, (W, H), flags=cv2.INTER_LINEAR)
    light = dots + sim.tr * 0.22
    if ke > 0.5 and 8 <= tb < 126 and int(tb) % 4 == 0 and tb % 1 < 0.2:      # glitch slices: dots only, never the type
        for _ in range(2):
            y0 = int(rg.integers(60, H - 120)); hh = int(rg.integers(8, 40)); sh = int(rg.integers(-26, 26))
            light[y0:y0 + hh] = np.roll(light[y0:y0 + hh], sh, axis=1)
    pz = 0.012 * ke
    for fb in FLASH_B:
        if tb >= fb: pz += math.exp(-(tb - fb) * 5.5) * (0.06 if fb != 128 else 0.04)
    if pz > 0.002:
        z = 1 + pz; M_ = np.float32([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H / 2]]); light = cv2.warpAffine(light, M_, (W, H), flags=cv2.INTER_LINEAR)
    sm = cv2.resize(light, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    b1 = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 2.5), (W, H), interpolation=cv2.INTER_LINEAR)
    light = light + 0.10 * b1
    fl = 0.0
    for fb in FLASH_B:
        if tb >= fb: fl += math.exp(-(tb - fb) * 10) * 0.35
    fl += 0.05 * ke * (tb >= 16)
    if 116 <= tb < 120: fl += 0.12 * math.exp(-((tb * 4) % 1) * 5)
    light = light + fl * 0.4
    light = np.maximum(light - 0.05, 0)                                    # black point: faint haze snaps to pure Void
    light = 1.1 * (1 - np.exp(-light / 1.0))
    # type layers
    LB = np.zeros((H, W), np.float32); LF = np.zeros((H, W), np.float32)
    for E in TEXT:
        if E[0] - 0.01 <= tb < E[1] + 0.001: draw_text(LB, LF, E, tb, f)
    hud(LB, LF, tb)
    aB = np.clip(LB, 0, 1); aF = np.clip(LF, 0, 1)
    # no keep-out plate and no glow knock-out: type sits directly on the picture; separation comes from the thin outline below
    gate = 1.0
    for g0 in (15.5, 63.5):
        if g0 <= tb < g0 + 0.5: gate = 0.08
    fade = float(clip(tb / 0.4) * clip((TOTAL - tb) / 1.3))
    light = light * gate * fade
    img = LUT[(clip(light, 0, 2.0) * (2047 / 2.0)).astype(np.int32)].astype(np.float32)
    img = img + BG * fade
    tf = fade * (1.0 if gate > 0.5 else 0.0)
    ol = np.clip(cv2.GaussianBlur(cv2.dilate(np.maximum(aB, aF), OL_K), (0, 0), 0.6) * 1.6, 0, 1)      # ~1.5 px dark stroke hugging the glyph edges
    img = img * (1 - ol[..., None] * tf) + OUTLINE[None, None] * (ol[..., None] * tf)
    for a_, c_ in ((aF, FOG), (aB, BONE)):
        img = img * (1 - a_[..., None] * tf) + c_[None, None] * (a_[..., None] * tf)
    gr = np.roll(GRAIN[f % 4], int(rg.integers(0, W)), axis=1)
    img += gr[..., None] * 1.0
    return np.clip(img, 0, 255).astype(np.uint8)

def encoder(path, crf):
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', str(crf), '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-g', '60',
           '-maxrate', '2600k', '-bufsize', '5200k', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-an', path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--save'); ap.add_argument('--stills'); ap.add_argument('--crf', type=int, default=23)
    ap.add_argument('--out', default='stills'); ap.add_argument('--audio', default=os.path.join(HERE, 'score.wav')); ap.add_argument('--poster'); a = ap.parse_args()
    sim = Sim()
    if a.stills or a.poster:
        want = sorted(set(int(round(float(x) * FPS)) for x in (a.stills or a.poster).split(',')))
        os.makedirs(a.out, exist_ok=True)
        for f in range(max(want) + 1):
            im = render(sim, f, any(w - 8 <= f <= w for w in want))
            if f in want: cv2.imwrite(os.path.join(a.out, 'f_%05.2f.png' % (f / FPS)), im[..., ::-1])
        return
    if not os.path.exists(a.audio): subprocess.check_call([sys.executable, os.path.join(HERE, 'wc_score.py')], cwd=HERE)
    tmp = a.save + '.silent.mp4'; enc = encoder(tmp, a.crf); t0 = time.time()
    for f in range(NF):
        enc.stdin.write(render(sim, f).tobytes())
        if f % 120 == 0: print('frame', f, '/', NF, '%.0fs' % (time.time() - t0), flush=True)
    enc.stdin.close(); enc.wait()
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-i', a.audio, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-ar', '44100',
                           '-shortest', '-movflags', '+faststart', a.save])
    os.remove(tmp); print('done', time.time() - t0, a.save)

if __name__ == '__main__':
    main()
