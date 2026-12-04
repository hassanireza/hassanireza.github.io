#!/usr/bin/env python3
"""
KALYXIS TEASER, 13 s, 16:9, 1280x720, 100% Python (Pillow + NumPy + ffmpeg for encoding only).

    python3 kalyxis_teaser.py render MUSIC.mp4 out.mp4     render the film (audio taken from MUSIC.mp4)
    python3 kalyxis_teaser.py still 1.5 4.0 ...            save PNG stills
    python3 kalyxis_teaser.py audit                        safe-area + contrast audit

Edit grid: 145 BPM, beat k lands at B0 + k*BP seconds (measured from the music). Every cut sits on a beat.
Design system: dusk ink, bone type, star gold, signal-red field; Cormorant Garamond / Jost / JetBrains Mono.
"""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, DUR, SS = 1280, 720, 30, 13.0, 2
B0, BP = 0.062, 0.4135
SAFE = (80, 48, 1200, 672)
kb = lambda k: B0 + k * BP
beat = lambda t: (t - B0) / BP

RED, INK, BONE, GOLD, SILVER = (234, 0, 37), (8, 9, 12), (232, 228, 216), (214, 195, 143), (205, 211, 216)
BG, BG2, BG3, BG4 = (8, 9, 12), (13, 15, 20), (18, 21, 27), (26, 30, 38)
T2, T3, T4 = (168, 174, 181), (127, 134, 142), (79, 86, 96)
SYN = dict(k=(184, 169, 217), s=(159, 196, 168), n=(214, 180, 138), f=(143, 183, 212), t=(205, 184, 146),
           p=T2, o=T2, v=BONE, b0=GOLD, b1=(184, 169, 217), m=(212, 154, 154), ok=(159, 196, 168))

cl = lambda x, a=0.0, b=1.0: min(b, max(a, x))
lerp = lambda a, b, t: a + (b - a) * t
eo = lambda x: 1 - (1 - cl(x)) ** 4
def ex(x):
    x = cl(x); return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)

# ------------------------------------------------------------------ fonts
FONTS = {'corm': ('CormorantGaramond-Italic.ttf', 300, 700), 'jost': ('Jost.ttf', 100, 900), 'mono': ('JetBrainsMono.ttf', 100, 800)}
_fc = {}
def F(key, size, w=400):
    name, lo, hi = FONTS[key]; w = int(cl(round(w / 10) * 10, lo, hi)); k = (key, round(size * 4), w)
    if k not in _fc:
        f = ImageFont.truetype(os.path.join(HERE, 'fonts', name), size)
        f.set_variation_by_axes([w]); _fc[k] = f
    return _fc[k]

# ------------------------------------------------------------------ assets
def load_logo():
    im = Image.open(os.path.join(HERE, 'assets', 'app-icon-source.jpg')).convert('RGB').crop((78, 78, 1176, 1176))
    big = Image.new('L', (im.width * 2, im.height * 2), 0)
    ImageDraw.Draw(big).rounded_rectangle([0, 0, big.width - 1, big.height - 1], radius=int(big.width * .225), fill=255)
    im = im.convert('RGBA'); im.putalpha(big.resize(im.size, Image.LANCZOS)); return im
LOGO = load_logo()
NOISE = np.asarray(Image.open(os.path.join(HERE, 'assets', 'noise.png')).convert('L'), dtype=np.float32) / 255
_lc = {}
def logo(size):
    k = int(size)
    if k not in _lc: _lc[k] = LOGO.resize((k, k), Image.LANCZOS)
    return _lc[k]

# ------------------------------------------------------------------ audit
AUDIT, LOG = False, []
lum = lambda c: sum(w * (v / 255 / 12.92 if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), c[:3]))
def cr(a, b):
    x, y = lum(a), lum(b); return (max(x, y) + .05) / (min(x, y) + .05)
def reg(im, x, y, w, h, fg, kind, size, label, scale=SS):
    if not AUDIT: return
    box = (int(max(0, x * scale)), int(max(0, y * scale)), int(min(im.width, (x + w) * scale)), int(min(im.height, (y + h) * scale)))
    if box[2] - box[0] < 2 or box[3] - box[1] < 2: return
    a = np.asarray(im.crop(box).convert('RGB')).reshape(-1, 3)
    pts = a[np.random.randint(0, len(a), 60)]; worst = min(cr(fg, tuple(int(v) for v in p)) for p in pts)
    LOG.append(dict(label=label, kind=kind, x=x, y=y, w=w, h=h, size=size, contrast=round(worst, 2)))

# ------------------------------------------------------------------ type engines (logical 1280x720 coordinates)
def kin(im, text, x, y, size, t, t0, pu=0, fill=BONE, anchor='l', maxw=None, w1=600, w0=260, stag=.032, dur=.38):
    f1 = F('corm', size * SS, w1); wt = f1.getlength(text) / SS
    if maxw and wt > maxw:
        size *= maxw / wt; f1 = F('corm', size * SS, w1); wt = f1.getlength(text) / SS
    x0 = x if anchor == 'l' else x - wt / 2 if anchor == 'c' else x - wt
    n = len(text)
    if t >= t0 + n * stag + dur: reg(im, x0, y - size * .72, wt, size * .95, fill, 'head', size, text)
    LW, LH = int((wt + 60) * SS), int(size * 1.4 * SS); base = int(size * SS)
    layer = Image.new('RGBA', (LW, LH), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    for i, ch in enumerate(text):
        if ch == ' ': continue
        p = (t - t0 - i * stag) / dur
        if p <= 0: continue
        e = ex(p); xi = f1.getlength(text[:i]); gw = f1.getlength(text[:i + 1]) - xi
        w = lerp(w0, w1, e) + (pu * 110 if p > 1 else 0); f = F('corm', size * SS, w)
        cx = 30 * SS + xi + gw / 2; yoff = (1 - e) * size * .9 * SS; ang = (1 - e) * 5.2 * (1 if i % 2 else -1)
        if p >= 1: ld.text((cx, base), ch, font=f, fill=fill + (255,), anchor='ms')
        else:
            ts = int(size * 1.7 * SS); tile = Image.new('RGBA', (ts, ts), (0, 0, 0, 0)); by = int(ts * .62)
            ImageDraw.Draw(tile).text((ts / 2, by), ch, font=f, fill=fill + (255,), anchor='ms')
            tile = tile.rotate(ang, resample=Image.BICUBIC, center=(ts / 2, by))
            layer.paste(tile, (int(cx - ts / 2), int(base + yoff - by)), tile)
    im.paste(layer, (int((x0 - 30) * SS), int((y - size) * SS)), layer)
    return x0, wt

def chip(im, text, x, y, t, t0, size=16, anchor='l', num=None):
    if t < t0: return
    text = text.upper(); f = F('jost', size * SS, 500); tr = size * .13 * SS
    tw = sum(f.getlength(c) + tr for c in text) - tr; pad = 14 * SS; nw = size * 2.2 * SS if num else 0
    w, h = tw + pad * 2 + nw, size * 2.35 * SS; bx = x * SS - (w / 2 if anchor == 'c' else 0)
    p = eo((t - t0) / .28); layer = Image.new('RGBA', (int(w) + 4, int(h) + 4), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    d.rounded_rectangle([1, 1, w, h], radius=2 * SS, fill=INK + (255,), outline=SILVER + (88,), width=SS)
    if num:
        r = size * .85 * SS; d.ellipse([pad + 1, h / 2 - r, pad + 1 + 2 * r, h / 2 + r], fill=GOLD + (255,))
        d.text((pad + 1 + r, h / 2 + SS), num, font=F('jost', size * SS, 600), fill=INK + (255,), anchor='mm')
    cx = pad + nw
    for c in text: d.text((cx, h / 2 + SS), c, font=f, fill=BONE + (255,), anchor='lm'); cx += f.getlength(c) + tr
    layer = layer.crop((0, 0, int((w + 4) * p) + 1, layer.height))
    im.paste(layer, (int(bx - 1), int(y * SS - 1)), layer)
    if p >= 1 and AUDIT: LOG.append(dict(label=text, kind='chip', x=bx / SS + 1, y=y + 1, w=w / SS - 2, h=h / SS - 2, size=size, contrast=round(cr(BONE, INK), 2)))

# ------------------------------------------------------------------ backgrounds
_g = {}
def red_bg(pu, gx):
    k = int(gx)
    if k not in _g:
        yy, xx = np.mgrid[0:360, 0:640].astype(np.float32); d = np.hypot(xx * 2 - gx, yy * 2 - 360) / 620
        glow = np.clip(1 - d, 0, 1) ** 1.3; edge = np.clip(d - .55, 0, 1)
        _g[k] = (glow, edge)
    glow, edge = _g[k]; base = np.array(RED, np.float32)[None, None, :] + 0
    a = base + glow[..., None] * np.array([12, 30, 26], np.float32) - edge[..., None] * np.array([105, 0, 18], np.float32)
    a += pu * np.array([20, 30, 38], np.float32) * .35
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((W * SS, H * SS), Image.BILINEAR)
_ink = {}
def ink_bg(cx=640, cy=330, k=1.0):
    kk = (cx, cy)
    if kk not in _ink:
        yy, xx = np.mgrid[0:360, 0:640].astype(np.float32); d = np.hypot(xx * 2 - cx, yy * 2 - cy) / 640
        a = np.array(INK, np.float32)[None, None, :] + np.clip(1 - d, 0, 1)[..., None] ** 1.6 * np.array([36, 40, 58], np.float32)
        _ink[kk] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((W * SS, H * SS), Image.BILINEAR)
    return _ink[kk].copy()

# ------------------------------------------------------------------ phone UI (logical 390x844, drawn at scale K)
PY = dict(name='main.py', lang='Python', lines=[
    [('k', 'def '), ('f', 'squares'), ('b0', '('), ('v', 'n'), ('b0', '):')],
    [('k', '    return '), ('b0', '['), ('v', 'i '), ('o', '* '), ('v', 'i '), ('k', 'for '), ('v', 'i '), ('k', 'in ')],
    [('v', '        '), ('f', 'range'), ('b1', '('), ('n', '1'), ('p', ', '), ('v', 'n '), ('o', '+ '), ('n', '1'), ('b1', ')'), ('b0', ']')],
    [],
    [('f', 'print'), ('b0', '('), ('s', '"Squares:"'), ('p', ', '), ('o', '*'), ('f', 'squares'), ('b1', '('), ('n', '5'), ('b1', ')'), ('b0', ')')]],
    out=['Python ready · on device', 'Squares: 1 4 9 16 25', 'Finished in 0.04 s'])
CPP = dict(name='main.cpp', lang='C++', lines=[
    [('k', '#include '), ('s', '<iostream>')], [('k', '#include '), ('s', '<vector>')], [],
    [('t', 'int '), ('f', 'main'), ('b0', '() {')],
    [('t', '  std::vector'), ('p', '<'), ('t', 'int'), ('p', '> '), ('v', 'sq;')],
    [('k', '  for '), ('b1', '('), ('t', 'int '), ('v', 'i '), ('o', '= '), ('n', '1'), ('p', '; '), ('v', 'i '), ('o', '<= '), ('n', '5'), ('p', '; '), ('o', '++'), ('v', 'i'), ('b1', ')')],
    [('v', '    sq.'), ('f', 'push_back'), ('b0', '('), ('v', 'i '), ('o', '* '), ('v', 'i'), ('b0', ');')],
    [('v', '  std::cout '), ('o', '<< '), ('s', '"Squares:"'), ('p', ';')],
    [('k', '  for '), ('b1', '('), ('t', 'int '), ('v', 's : sq'), ('b1', ') '), ('v', 'std::cout')],
    [('v', '    '), ('o', '<< '), ('s', "' '"), ('o', ' << '), ('v', 's'), ('p', ';')],
    [('k', '  return '), ('n', '0'), ('p', ';')], [('b0', '}')]],
    out=['GCC · online compiler', 'Squares: 1 4 9 16 25', 'Finished in 0.31 s'])
FILES = {'py': PY, 'cpp': CPP}

def ui(K, st):
    """Draws the app screen at scale K and returns an RGB image of 390K x 844K."""
    im = Image.new('RGB', (int(390 * K), int(844 * K)), BG); d = ImageDraw.Draw(im, 'RGBA')
    R = lambda *v: [x * K for x in v]
    def tx(x, y, s, fam, size, w, fill, anc='lm'):
        if AUDIT and anc[0] in 'lmr':
            f = F(fam, size * K, w); tw = f.getlength(s); x0 = x * K - (tw if anc[0] == 'r' else tw / 2 if anc[0] == 'm' else 0)
            reg(im, x0, y * K - size * K * .6, tw, size * K * 1.2, fill, 'ui', size * st['_s'], s, scale=1)
        d.text((x * K, y * K), s, font=F(fam, size * K, w), fill=fill, anchor=anc)
    f_ = FILES[st.get('file', 'py')]; kbp = st.get('kb', 0); yS = 798 - 284 * kbp; ph = 240 * st.get('pp', 0); yPan = yS - ph
    # status + app bar
    tx(34, 26, '9:41', 'jost', 15, 600, BONE)
    d.rounded_rectangle(R(330, 20, 352, 31), 3 * K, fill=BONE + (90,)); d.rounded_rectangle(R(331, 21, 346, 30), 2 * K, fill=BONE + (255,))
    d.rectangle(R(0, 44, 390, 104), fill=BG2); d.line(R(0, 103.5, 390, 103.5), fill=SILVER + (30,), width=max(1, int(K)))
    for i, yy in enumerate((66, 74, 82)): d.line(R(18, yy, 38 - (6 if i == 1 else 0), yy), fill=T2, width=max(1, int(1.6 * K)))
    lg = logo(int(30 * K)); im.paste(lg, (int(52 * K), int(59 * K)), lg)
    tx(90, 75, 'Kalyxis', 'corm', 24, 600, BONE)
    rp = st.get('runP', 0); sc = 1 - .08 * rp; cx, cy, w2, h2 = 301, 74, 43 * sc, 17 * sc
    if rp > 0:
        for g in range(4): d.rounded_rectangle(R(cx - w2 - g * 3, cy - h2 - g * 3, cx + w2 + g * 3, cy + h2 + g * 3), 4 * K, fill=GOLD + (int(40 * rp / (g + 1)),))
    d.rounded_rectangle(R(cx - w2, cy - h2, cx + w2, cy + h2), 2 * K, fill=GOLD)
    d.polygon(R(cx - 26, cy - 7, cx - 26, cy + 7, cx - 14, cy), fill=INK)
    tx(cx - 6, cy + 1, 'Stop' if st.get('running') else 'Run', 'jost', 16, 600, INK)
    d.ellipse(R(358, 66, 374, 82), outline=T2, width=max(1, int(1.4 * K)))
    # tabs
    d.rectangle(R(0, 104, 390, 146), fill=BG2); d.line(R(0, 145.5, 390, 145.5), fill=SILVER + (30,), width=max(1, int(K)))
    tx0 = 8
    for key, nm in (('py', 'main.py'), ('cpp', 'main.cpp')):
        act = key == st.get('file', 'py'); wd = len(nm) * 7.9 + (42 if act else 30)
        if act:
            d.rounded_rectangle(R(tx0, 110, tx0 + wd, 146), 2 * K, fill=BG, outline=SILVER + (34,), width=max(1, int(K)))
            d.ellipse(R(tx0 + 12, 125, tx0 + 18, 131), fill=GOLD)
        tx(tx0 + (27 if act else 15), 128, nm, 'mono', 13, 500, BONE if act else T3); tx0 += wd + 4
    # editor
    ed = Image.new('RGBA', im.size, (0, 0, 0, 0)); ed_d = ImageDraw.Draw(ed)
    y0 = 156; left = st.get('typed', 999); cw = F('mono', 13 * K, 400).getlength('M'); caret = None
    for i, line in enumerate(f_['lines']):
        yy = y0 + i * 21; shown = left > 0 or i == 0
        if left <= 0 and not (i == 0 and left >= 0): break
        tx(28, yy + 10, str(i + 1), 'mono', 12, 400, T4, 'rm'); x = 42
        for kind, t in line:
            if left <= 0: break
            part = t[:left]; left -= len(part)
            if part.strip(): tx(x, yy + 10, part, 'mono', 13, 400, SYN[kind])
            x += cw * len(part) / K
        caret = (x, yy); left -= 1
        if left < 0 and st.get('typed', 999) < 900: break
    if caret and st.get('caret', 1): d.rectangle(R(caret[0] + 1, caret[1] + 1, caret[0] + 3, caret[1] + 19), fill=GOLD)
    # console panel
    if ph > 0:
        d.rectangle(R(0, yPan, 390, yPan + ph + 2), fill=BG2); d.line(R(0, yPan, 390, yPan), fill=SILVER + (60,), width=max(1, int(K)))
        for nm, x, i in (('Output', 16, 0), ('Input', 92, 1), ('Problems', 150, 1)): tx(x, yPan + 22, nm, 'jost', 14, 600 if not i else 400, BONE if not i else T3)
        d.rectangle(R(16, yPan + 37, 66, yPan + 39), fill=GOLD)
        if st.get('running'): d.rounded_rectangle(R(350, yPan + 14, 366, yPan + 30), 2 * K, fill=GOLD)
        outs = f_['out']; n = int(st.get('out', 0))
        for i, l in enumerate(outs):
            if i >= n: break
            yy = yPan + 62 + i * 24; fin = i == len(outs) - 1
            if fin: d.line(R(18, yy, 22, yy + 4, 29, yy - 5), fill=SYN['ok'], width=max(1, int(1.8 * K)))
            tx(38 if fin else 18, yy, l, 'mono', 13, 400, SYN['ok'] if fin else (BONE if i else T2))
    # status bar + keys
    d.rectangle(R(0, yS, 390, yS + 24), fill=BG2); d.line(R(0, yS, 390, yS), fill=SILVER + (30,), width=max(1, int(K)))
    tx(14, yS + 12, 'Ln %d, Col %d' % (st.get('ln', 4), st.get('col', 12)), 'jost', 12, 400, T2); tx(120, yS + 12, f_['lang'], 'jost', 12, 400, T2)
    tx(310, yS + 12, 'LF', 'jost', 12, 400, T2, 'rm'); tx(376, yS + 12, 'Saved' if st.get('saved') else 'Editing', 'jost', 12, 500, SYN['ok'] if st.get('saved') else GOLD, 'rm')
    if kbp > 0:
        yA = yS + 24; d.rectangle(R(0, yA, 390, yA + 44), fill=BG2)
        for i, kk in enumerate(('Tab', 'Undo', 'Find', 'Redo', '( )')):
            x = 24 + i * 70; hi = st.get('acc') == i
            d.rounded_rectangle(R(x, yA + 6, x + 62, yA + 38), 2 * K, fill=(GOLD + (36,)) if hi else BG3, outline=GOLD if hi else SILVER + (30,), width=max(1, int(K)))
            tx(x + 31, yA + 22, kk, 'mono', 12, 500, GOLD if hi else BONE, 'mm')
        yK = yA + 44; d.rectangle(R(0, yK, 390, 844), fill=(10, 11, 15))
        for ri, row in enumerate(('qwertyuiop', 'asdfghjkl', 'zxcvbnm')):
            kw, g = 33, 5; x0 = (390 - len(row) * (kw + g) + g) / 2
            for i, ch in enumerate(row):
                d.rounded_rectangle(R(x0 + i * (kw + g), yK + 10 + ri * 50, x0 + i * (kw + g) + kw, yK + 52 + ri * 50), 5 * K, fill=BG4)
                d.text(((x0 + i * (kw + g) + kw / 2) * K, (yK + 31 + ri * 50) * K), ch, font=F('jost', 19 * K, 400), fill=T2, anchor='mm')
        d.rounded_rectangle(R(110, yK + 160, 280, yK + 202), 5 * K, fill=BG4)
    d.rounded_rectangle(R(145, 826, 245, 830), 2 * K, fill=T3 + (180,))
    return im

_sh = {}
def phone(cx, top, s, st):
    """Returns (RGBA layer, x, y) in frame pixels. Screen scale K = s*SS."""
    K = s * SS; st = dict(st, _s=s); w, h, bz = int(390 * K), int(844 * K), int(9 * K); pad = int(60 * K)
    L = Image.new('RGBA', (w + 2 * bz + 2 * pad, h + 2 * bz + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    key = (w, h)
    if key not in _sh:
        sh = Image.new('RGBA', L.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([pad, pad + int(18 * K), pad + w + 2 * bz, pad + int(18 * K) + h + 2 * bz], radius=int(58 * K), fill=(50, 0, 8, 150))
        _sh[key] = sh.filter(ImageFilter.GaussianBlur(int(26 * K)))
    L.alpha_composite(_sh[key]); d = ImageDraw.Draw(L)
    d.rounded_rectangle([pad, pad, pad + w + 2 * bz, pad + h + 2 * bz], radius=int(58 * K), fill=(4, 5, 8, 255), outline=BONE + (95,), width=max(1, int(1.5 * K)))
    scr = ui(K, st); m = Image.new('L', scr.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, scr.width - 1, scr.height - 1], radius=int(48 * K), fill=255)
    L.paste(scr, (pad + bz, pad + bz), m); d.rounded_rectangle([pad + bz + w / 2 - 55 * K, pad + bz + 10 * K, pad + bz + w / 2 + 55 * K, pad + bz + 40 * K], radius=int(15 * K), fill=(0, 0, 0, 255))
    return L, int(cx * SS - (w + 2 * bz) / 2 - pad), int(top * SS - bz - pad)
def place(im, layer, bands=None):
    L, x, y = layer
    if not bands: im.paste(L, (x, y), L); return
    for (ya, yb, dx) in bands:       # frame-pixel y range, x offset
        ya, yb = int(ya), int(yb); piece = L.crop((0, max(0, ya - y), L.width, max(0, min(L.height, yb - y))))
        if piece.height > 0: im.paste(piece, (int(x + dx), max(ya, y)), piece)

# ------------------------------------------------------------------ scenes
TL, TR, PRX, PLX, Y = 80, 600, 930, 350, 400
def run_state(t, kr, file, t_end):
    run = cl((t - kb(kr)) / .35)
    return dict(file=file, typed=999, runP=math.sin(run * math.pi) if 0 < run < 1 else 0, running=run >= 1 and t < t_end,
                pp=eo((t - kb(kr + .35)) / .35), out=max(0, (t - kb(kr + .6)) / (BP * .38)), saved=t > t_end, ln=5, col=20)

def intro(t):
    im = ink_bg(); pu = math.exp(-((beat(t) % 1) ** 1) * 5); a = eo(t / .55); sz = 300 * (.88 + .12 * ex(t / .7) + .006 * pu)
    glow = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); ImageDraw.Draw(glow).ellipse([(640 - 230) * SS, (330 - 230) * SS, (640 + 230) * SS, (330 + 230) * SS], fill=GOLD + (int(26 * a + 14 * pu),))
    im.paste(glow.filter(ImageFilter.GaussianBlur(70 * SS)), (0, 0), glow.filter(ImageFilter.GaussianBlur(70 * SS)))
    lg = logo(sz * SS).copy(); lg.putalpha(lg.getchannel('A').point(lambda v: int(v * a)))
    im.paste(lg, (int(640 * SS - lg.width / 2), int(330 * SS - lg.height / 2)), lg)
    chip(im, 'Kalyxis', 640, 520, t, .6, anchor='c'); return im
def code_scene(t, k0, file, side, word, label, typing=None, run_at=None, run_end=None):
    pu = math.exp(-((beat(t) % 1)) * 5); px = PRX if side == 'R' else PLX; tx_ = TL if side == 'R' else TR
    im = red_bg(pu, px)
    st = run_state(t, run_at, file, run_end) if run_at else dict(file=file, typed=int(max(0, t - kb(k0) - .1) * typing), ln=5, col=20)
    if not run_at: st['caret'] = 1
    place(im, phone(px, 56, .85, st))
    chip(im, label, tx_, 236, t, kb(k0) + .1); kin(im, word, tx_, Y, 168, t, kb(k0) + .03, pu, maxw=560 if side == 'L' else 600)
    return im
def anywhere(t):
    k0 = 15; pu = math.exp(-((beat(t) % 1)) * 5); im = red_bg(pu, PRX); dev = ('iPhone', 'Android', 'Tablet', 'Desktop', 'Desktop')[int(cl(beat(t) - k0, 0, 4))]
    st = dict(file='cpp', typed=999, kb=1, acc=int((t - kb(k0)) / BP * 1) % 5, caret=1, ln=11, col=2, saved=True); q = 1 - eo((t - kb(k0)) / .5)
    L = phone(PRX, 56, .85, st); place(im, L, [(0, H * SS * .3, -q * 840 * SS / 2), (H * SS * .3, H * SS * .58, q * 900 * SS / 2), (H * SS * .58, H * SS, -q * 960 * SS / 2)])
    chip(im, 'On your ' + dev, TL, 236, t, kb(k0) + .05); kin(im, 'Anywhere.', TL, Y, 150, t, kb(k0) + .03, pu, maxw=610); return im
def wordmark(t):
    k0 = 20; pu = math.exp(-((beat(t) % 1)) * 5); im = red_bg(pu, 640); tl = t - kb(k0); s = 230 * (.82 + .18 * ex(tl / .45))
    lg = logo(s * SS); sh = Image.new('RGBA', (lg.width + 200, lg.height + 200), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([100, 130, 100 + lg.width, 130 + lg.height], radius=int(lg.width * .225), fill=(60, 0, 8, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(36)); cx, cy = 640 * SS, 215 * SS
    im.paste(sh, (int(cx - sh.width / 2), int(cy - sh.height / 2)), sh); im.paste(lg, (int(cx - lg.width / 2), int(cy - lg.height / 2)), lg)
    kin(im, 'Kalyxis', 640, 622, 190, t, kb(k0) + .12, pu, anchor='c', maxw=640, stag=.05, w1=560); return im
def endcard(t):
    k0 = 24; im = ink_bg(); tl = t - kb(k0); fade = 1 - cl((t - (DUR - .6)) / .5)
    lg = logo(150 * SS).copy(); a = eo(tl / .4)
    lg.putalpha(lg.getchannel('A').point(lambda v: int(v * a))); im.paste(lg, (int(640 * SS - lg.width / 2), int(205 * SS - lg.height / 2)), lg)
    sz, y, gp = 84, 400, 34; f = F('corm', sz * SS, 560); w1, w2 = f.getlength('Write it.') / SS, f.getlength('Run it.') / SS; x0 = 640 - (w1 + w2 + gp) / 2
    kin(im, 'Write it.', x0, y, sz, t, kb(k0 + 1), w1=560, stag=.04); kin(im, 'Run it.', x0 + w1 + gp, y, sz, t, kb(k0 + 2), w1=560, stag=.04)
    kin(im, 'Anywhere.', 640, y + 98, sz, t, kb(k0 + 3), anchor='c', w1=560, stag=.04)
    return im if fade >= 1 else Image.blend(Image.new('RGB', im.size, (0, 0, 0)), im, fade)   # last half second fades to true black
def scene(t):
    k = beat(t)
    if k < 3: return intro(t)
    if k < 6: return code_scene(t, 3, 'py', 'R', 'Python.', 'Runs on your device', typing=95)
    if k < 9: return code_scene(t, 6, 'py', 'L', 'Run it.', 'Python · live console', run_at=6.15, run_end=kb(8.1))
    if k < 12: return code_scene(t, 9, 'cpp', 'R', 'C++.', 'Compiled with GCC', typing=135)
    if k < 15: return code_scene(t, 12, 'cpp', 'L', 'Run it.', 'Run C and C++ files', run_at=12.15, run_end=kb(14.1))
    if k < 20: return anywhere(t)
    if k < 24: return wordmark(t)
    return endcard(t)

CUTS = [(kb(k), 1.0) for k in (3, 6, 9, 12, 15, 20, 24)] + [(kb(k), .45) for k in (16, 17, 18, 19)]
CUTS.sort()
_vig = {}
def post(im, t):
    a = np.asarray(im.resize((W, H), Image.LANCZOS), dtype=np.float32); k = beat(t)
    dark = k < 3 or k >= 24; base = np.array(INK if dark else RED, np.float32)
    cut = [c for c in CUTS if c[0] <= t + 1e-6]; td, amp = (t - cut[-1][0], cut[-1][1]) if cut else (9, 0)
    if td < .3 and amp:
        q = (1 - eo(td / .3)) ** 1.6; out = np.empty_like(a); out[:] = base; seed = 1 if int(round(cut[-1][0] * 10)) % 2 else -1
        for (u, v, dr) in ((0, .17, -1), (.17, .46, 1), (.46, .62, -1.4), (.62, .9, .8), (.9, 1, -.6)):
            y0, y1 = int(u * H), int(v * H); dx = int(dr * seed * q * amp * W * .42)
            src = a[y0:y1]; 
            if dx >= 0: out[y0:y1, dx:] = src[:, :W - dx] if dx else src
            else: out[y0:y1, :W + dx] = src[:, -dx:]
        a = out
    if dark not in _vig:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = np.clip((np.hypot((xx - W / 2) / W, (yy - H / 2) / H * 1.2) - .3) / .5, 0, 1)
        _vig[dark] = (1 - d * (.4 if dark else .3))[..., None] ** 1
    a = a * _vig[dark]
    n = np.tile(NOISE, (H // 128 + 2, W // 128 + 2)); oy, ox = (int(t * 30) * 61) % 128, (int(t * 30) * 37) % 128; n = n[oy:oy + H, ox:ox + W][..., None]
    b = np.clip(a / 255, 0, 1); ov = np.where(b < .5, 2 * b * n, 1 - 2 * (1 - b) * (1 - n)); a = (b * .84 + ov * .16) * 255
    if amp >= .5 and td < .07: a = a + (np.array(BONE, np.float32) - a) * (.2 * (1 - td / .07))
    if t < .25: a = a * (t / .25)
    return np.clip(a, 0, 255).astype(np.uint8)

def frame(t): return post(scene(t), t)

# ------------------------------------------------------------------ CLI
def audit():
    global AUDIT, LOG; AUDIT = True; bad = 0
    for i in range(1, 52):
        t = i * .25; LOG = []; scene(t)
        for e in LOG:
            why = []
            if e['kind'] in ('head', 'chip') and (e['x'] < SAFE[0] - 1 or e['y'] < SAFE[1] - 1 or e['x'] + e['w'] > SAFE[2] + 1 or e['y'] + e['h'] > SAFE[3] + 1): why.append('outside safe area')
            lim = 3.0 if e['kind'] == 'head' else 4.5
            if e['contrast'] < lim and e['kind'] != 'ui': why.append('contrast %.2f<%.1f' % (e['contrast'], lim))
            if e['kind'] == 'ui' and e['size'] < 9.5: why.append('tiny %.1fpx' % e['size'])
            if why: bad += 1; print('t=%5.2f %-5s %-24r %s' % (t, e['kind'], e['label'][:24], ', '.join(why)))
    print('violations:', bad)
def main():
    m = sys.argv[1] if len(sys.argv) > 1 else 'render'
    if m == 'still':
        for t in sys.argv[2:]: Image.fromarray(frame(float(t))).save(os.path.join(HERE, 'still_%s.png' % t))
    elif m == 'audit': audit()
    else:
        src, out = sys.argv[2], sys.argv[3]; wav = os.path.join(HERE, 'music_13s.wav')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vn', '-t', str(DUR), '-af', 'afade=t=out:st=%.2f:d=0.6' % (DUR - .6), '-ac', '2', '-ar', '44100', wav], check=True)
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-', '-i', wav,
                               '-c:v', 'libx264', '-crf', '21', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', out], stdin=subprocess.PIPE)
        n = int(DUR * FPS)
        for i in range(n):
            ff.stdin.write(frame(i / FPS).tobytes())
            if i % 15 == 0: open(os.path.join(HERE, 'progress.txt'), 'w').write(str(i))
        ff.stdin.close(); ff.wait(); open(os.path.join(HERE, 'done.flag'), 'w').write('ok')
if __name__ == '__main__': main()
