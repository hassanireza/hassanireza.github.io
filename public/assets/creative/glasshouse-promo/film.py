#!/usr/bin/env python3
"""GLASSHOUSE promo, 13 s, 1280x720, 30 fps. Pure Python (Pillow + NumPy; ffmpeg only encodes).
    python3 score.py                       -> glass_promo_score.wav
    python3 film.py render out.mp4         -> full film with the score
    python3 film.py still 1.0 5.0 ...      -> PNG stills        python3 film.py audit  -> safe-area check
150 BPM: beat k = k * 0.4 s = 12 frames. Every cut and slam sits on a beat or half beat, the same grid as score.py.
Design system: the game's own (void / bone / ok / bad tints) pushed to full signal for the promo; Anton + Liberation Mono.
"""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, DUR = 1280, 720, 30, 13.0
BEAT = 0.4
bt = lambda b: b * BEAT
SAFE = (80, 48, 1200, 672)

VOID, BONE, RED, DRED = (8, 9, 11), (230, 227, 218), (255, 52, 66), (70, 8, 14)
OK, WARN, DIM, ASH = (118, 255, 168), (255, 196, 80), (129, 140, 146), (60, 66, 70)

cl = lambda x, a=0.0, b=1.0: min(b, max(a, x))
def rnd(*k):
    return np.random.default_rng(abs(hash(k)) % (2 ** 32)).random()

# ------------------------------------------------------------------ fonts + cached text layers
_f = {}
def font(kind, size):
    k = (kind, int(size))
    if k not in _f:
        _f[k] = ImageFont.truetype(os.path.join(HERE, 'fonts', {'a': 'Anton-Regular.ttf', 'm': 'LiberationMono-Bold.ttf', 'r': 'LiberationMono-Regular.ttf'}[kind]), int(size))
    return _f[k]

_t = {}
def tl(txt, size, fill, kind='a', track=0, stroke=0):
    k = (txt, int(size), fill, kind, track, stroke)
    if k in _t: return _t[k]
    f = font(kind, size); adv = [f.getlength(c) + track for c in txt]
    w = int(sum(adv) - track + size * 0.3) + 8 + stroke * 2; h = int(size * 1.5) + stroke * 2
    lay = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); x = size * 0.15 + stroke
    for c, a in zip(txt, adv):
        if stroke: d.text((x, size * 0.2), c, font=f, fill=(0, 0, 0, 0), stroke_width=stroke, stroke_fill=fill)
        else: d.text((x, size * 0.2), c, font=f, fill=fill + (255,))
        x += a
    box = lay.getbbox() or (0, 0, w, h); lay = lay.crop(box)
    _t[k] = lay; return lay

def fit(txt, kind, track, maxw, size):
    lay = tl(txt, size, BONE, kind, track)
    return size * maxw / lay.width if lay.width > maxw else size

_g = {}
def glow_of(lay, key, r):
    if key not in _g:
        pad = r * 3; g = Image.new('RGBA', (lay.width + pad * 2, lay.height + pad * 2), (0, 0, 0, 0)); g.paste(lay, (pad, pad))
        _g[key] = (g.filter(ImageFilter.GaussianBlur(r)), pad)
    return _g[key]

def put(im, lay, cx, cy, s=1.0, rot=0.0, a=1.0, glow=0, gcol=None, key=None):
    """Composite an RGBA layer centred on (cx, cy), scaled, rotated, with optional additive glow."""
    if a <= 0.01: return
    if s != 1.0: lay = lay.resize((max(1, int(lay.width * s)), max(1, int(lay.height * s))), Image.BILINEAR)
    if rot: lay = lay.rotate(rot, Image.BILINEAR, expand=True)
    x, y = int(cx - lay.width / 2), int(cy - lay.height / 2)
    if glow:
        g, pad = glow_of(lay, (key or id(lay), lay.size, glow), glow)
        gl = g.copy()
        if gcol:
            solid = Image.new('RGBA', gl.size, gcol + (255,)); solid.putalpha(gl.getchannel('A')); gl = solid
        al = gl.getchannel('A').point(lambda v: int(min(255, v * 0.8 * a)))
        reg = im.crop((x - pad, y - pad, x - pad + gl.width, y - pad + gl.height))
        add = Image.new('RGB', gl.size, (0, 0, 0)); add.paste(gl.convert('RGB'), (0, 0), al)
        im.paste(ImageChops.add(reg, add), (x - pad, y - pad))
    if a < 1: lay = lay.copy(); lay.putalpha(lay.getchannel('A').point(lambda v: int(v * a)))
    im.paste(lay.convert('RGB'), (x, y), lay.getchannel('A'))

# ------------------------------------------------------------------ motion
def slam(age, amp=1.0):
    """scale, alpha, (dx, dy) for a hard slam-in: starts 1.5x, snaps to 1, shakes, settles."""
    s = 1 + 0.5 * amp * max(0, 1 - age / 0.11) ** 2
    a = cl(age / 0.025)
    sh = 16 * amp * math.exp(-age * 17)
    return s, a, (sh * (rnd('x', round(age * 60)) - .5) * 2, sh * (rnd('y', round(age * 60)) - .5) * 2)

def pulse(t, b0=4.0, k=7.0):
    """Kick envelope, 1 on each beat (from b0), decaying."""
    if t < bt(b0): return 0.0
    ph = ((t - bt(b0)) % BEAT)
    return math.exp(-ph * k)

def word(im, txt, t, b0, b1, cx, cy, size=200, fill=BONE, kind='a', track=0, maxw=1120, rot=0.0, glow=0, gcol=None, amp=1.0, a=1.0, bump=0.0):
    t0, t1 = bt(b0), bt(b1)
    if not (t0 <= t < t1): return None
    size = fit(txt, kind, track, maxw, size); lay = tl(txt, size, fill, kind, track)
    s, al, (dx, dy) = slam(t - t0, amp)
    s *= 1 + bump * pulse(t)
    put(im, lay, cx + dx, cy + dy, s, rot, al * a, glow, gcol or fill, key=(txt, size, fill))
    return lay.size

def letters(im, txt, t, b0, b1, cx, cy, size, fill=BONE, kind='a', track=0, stag=0.035, maxw=1160, glow=0, gcol=None):
    t0, t1 = bt(b0), bt(b1)
    if not (t0 <= t < t1): return
    size = fit(txt, kind, track, maxw, size)
    ls = [tl(c, size, fill, kind) if c != ' ' else None for c in txt]
    adv = [(font(kind, size).getlength(c) + track) for c in txt]; tot = sum(adv) - track; x = cx - tot / 2
    for i, (c, lay) in enumerate(zip(txt, ls)):
        w = adv[i]
        if lay is not None:
            s, al, (dx, dy) = slam(t - t0 - i * stag, 1.0)
            if t - t0 - i * stag >= 0:
                put(im, lay, x + lay.width / 2 + dx * .5, cy + dy * .5, s * (1 + .03 * pulse(t)), 0, al, glow, gcol or fill, key=(c, size, fill))
        x += w

def typed(im, txt, t, b0, b1, x, cy, size, fill, kind='m', track=0, anchor='l', cursor=True):
    t0, t1 = bt(b0), bt(b1)
    if not (t0 <= t < t1): return
    n = int(cl((t - t0) / 0.32) * len(txt) + .999)
    shown = txt[:n] + ('█' if cursor and int(t * 8) % 2 == 0 and n < len(txt) else '')
    if not shown: return
    lay = tl(shown, size, fill, kind, track); put(im, lay, x + (lay.width / 2 if anchor == 'l' else 0 if anchor == 'c' else -lay.width / 2), cy)

def rect(im, box, fill=None, outline=None, w=2, r=0, a=1.0):
    d = ImageDraw.Draw(im, 'RGBA')
    col = lambda c: c + (int(255 * a),) if c else None
    d.rounded_rectangle(box, r, fill=col(fill), outline=col(outline), width=w)

# ------------------------------------------------------------------ eye
def eye(im, cx, cy, w, op, look=(0, 0), col=RED, a=1.0, lw=6):
    hgt = w * 0.30 * op
    if hgt < 2: return
    S = 2; lw_, lh_ = int(w * S + 60), int(hgt * 2 * S + 60)
    lay = Image.new('RGBA', (lw_, lh_), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    xs = np.linspace(-1, 1, 80); top = [(lw_ / 2 + x * w / 2 * S, lh_ / 2 - hgt * S * (1 - x * x) ** 0.9) for x in xs]
    bot = [(lw_ / 2 + x * w / 2 * S, lh_ / 2 + hgt * S * (1 - x * x) ** 0.9) for x in xs[::-1]]
    mask = Image.new('L', lay.size, 0); ImageDraw.Draw(mask).polygon(top + bot, fill=255)
    iris = Image.new('RGBA', lay.size, (0, 0, 0, 0)); di = ImageDraw.Draw(iris)
    ir = hgt * S * 0.95; ix, iy = lw_ / 2 + look[0] * S, lh_ / 2 + look[1] * S
    di.ellipse([ix - ir, iy - ir, ix + ir, iy + ir], fill=col + (255,)); di.ellipse([ix - ir * .55, iy - ir * .55, ix + ir * .55, iy + ir * .55], fill=VOID + (255,))
    di.ellipse([ix - ir * .22 - ir * .25, iy - ir * .35 - ir * .25, ix - ir * .22 + ir * .05, iy - ir * .35 + ir * .05], fill=BONE + (255,))
    lay.paste(iris, (0, 0), mask)
    d.line(top + [bot[0]] + bot + [top[0]], fill=col + (255,), width=lw * S, joint='curve')
    lay = lay.resize((lay.width // S, lay.height // S), Image.LANCZOS)
    put(im, lay, cx, cy, 1, 0, a, glow=18, gcol=col, key=('eye', int(w), int(op * 40), col))

# ------------------------------------------------------------------ background
RAIN = None
def rain_layer():
    global RAIN
    if RAIN is None:
        r = np.random.default_rng(5); f = font('r', 16); cols = []
        for c in range(40):
            im = Image.new('L', (32, 1440), 0); d = ImageDraw.Draw(im)
            y = 0
            while y < 1440:
                if r.random() < .35: y += int(r.integers(60, 220)); continue
                ln = int(r.integers(5, 20))
                for k in range(ln):
                    d.text((6, y), r.choice(list('0123456789abcdef#$%&*+=?@!')), font=f, fill=int(255 * (k + 1) / ln))
                    y += 19
            cols.append((im, 140 + int(r.integers(0, 380))))
        RAIN = cols
    return RAIN

def bg(t, mode, tint, rain_a):
    if mode == 'bone': base = np.zeros((H, W, 3), np.float32) + np.array(BONE, np.float32)
    elif mode == 'red': base = np.zeros((H, W, 3), np.float32) + np.array((255, 52, 66), np.float32)
    elif mode == 'ok': base = np.zeros((H, W, 3), np.float32) + np.array((10, 24, 16), np.float32)
    else: base = np.zeros((H, W, 3), np.float32) + np.array(VOID, np.float32)
    im = Image.fromarray(base.astype(np.uint8))
    if mode in ('void', 'ok') and rain_a > 0:
        m = Image.new('L', (W, H), 0)
        for i, (col, sp) in enumerate(rain_layer()):
            off = int((t * sp) % 720); m.paste(col.crop((0, 720 - off, 32, 1440 - off)) if off else col.crop((0, 0, 32, 720)), (i * 32, 0))
        m = m.point(lambda v: int(v * rain_a))
        tintim = Image.new('RGB', (W, H), tint); im = Image.composite(tintim, im, m)
    return im

# ------------------------------------------------------------------ scene pieces
def chip(im, txt, cx, cy, t, b0, b1, col=RED, size=22, fill=None, dot=True):
    if not (bt(b0) <= t < bt(b1)): return
    lay = tl(txt, size, VOID if fill else col, 'm', 3)
    bw, bh = lay.width + 44 + (26 if dot else 0), lay.height + 26
    rect(im, (cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2), fill=fill, outline=col, w=3, r=8)
    put(im, lay, cx + (13 if dot else 0), cy)
    if dot and int(t * 6) % 2 == 0:
        x = cx - bw // 2 + 24; ImageDraw.Draw(im).ellipse([x - 6, cy - 6, x + 6, cy + 6], fill=col)

def password_ui(im, t):
    """b12-14: a masked field, a finger taps SHOW, the password is out in the open."""
    t0 = bt(12)
    if not (t0 <= t < bt(14.5)): return
    age = t - t0; s, al, (dx, dy) = slam(age, .5)
    cx, cy, cw, ch = 640 + dx, 330 + dy, 900, 330
    rect(im, (cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2), fill=(15, 18, 21), outline=(70, 78, 84), w=3, r=22)
    put(im, tl('PASSWORD', 26, DIM, 'm', 6), cx - cw // 2 + 40 + tl('PASSWORD', 26, DIM, 'm', 6).width / 2, cy - ch // 2 + 44)
    shown = age >= 0.5 + 0.0
    leak = t >= bt(13.25)
    fx0, fy0, fx1, fy1 = cx - cw // 2 + 40, cy - 70, cx + cw // 2 - 230, cy + 36
    rect(im, (fx0, fy0, fx1, fy1), fill=(8, 9, 11), outline=RED if leak else (90, 98, 104), w=4, r=16)
    txt = 'Tr0ub4dor&3' if leak else '•' * 11
    lay = tl(txt, 54, RED if leak else BONE, 'm', 4); put(im, lay, fx0 + 28 + lay.width / 2, (fy0 + fy1) / 2)
    pressed = bt(13.0) <= t < bt(13.5)
    bx0, by0, bx1, by1 = cx + cw // 2 - 200, cy - 70, cx + cw // 2 - 40, cy + 36
    rect(im, (bx0, by0, bx1, by1), fill=BONE if pressed else (28, 33, 37), outline=BONE, w=3, r=16)
    sh = tl('SHOW', 34, VOID if pressed else BONE, 'm', 4); put(im, sh, (bx0 + bx1) / 2, (by0 + by1) / 2)
    # the hacker's feed
    fl = tl('> viewer.screen: ' + ('"Tr0ub4dor&3"' if leak else '••••••••••• (masked)'), 26, RED if leak else DIM, 'r', 1)
    put(im, fl, cx - cw // 2 + 40 + fl.width / 2, cy + 105)
    # a finger, a dot with a ring, landing on SHOW at b13
    ft = t - bt(12.6)
    if ft > 0:
        k = cl(ft / (bt(13.0) - bt(12.6)))
        px = bx1 - 40 + (1 - k) ** 2 * 260; py = by1 + 10 + (1 - k) ** 2 * 200
        ImageDraw.Draw(im, 'RGBA').ellipse([px - 26, py - 26, px + 26, py + 26], fill=(230, 227, 218, 235), outline=(8, 9, 11, 255), width=4)
        if t >= bt(13.0):
            r_ = 30 + (t - bt(13.0)) * 260
            ImageDraw.Draw(im, 'RGBA').ellipse([px - r_, py - r_, px + r_, py + r_], outline=(255, 52, 66, int(255 * max(0, 1 - (t - bt(13.0)) / .3))), width=4)

def marquee(im, t, b0, b1):
    if not (bt(b0) <= t < bt(b1)): return
    names = ['KEYLOGGER', 'CLIPBOARD SNIFFER', 'COOKIE THIEF', 'SIM SWAP', 'ROGUE EXTENSION', 'BREACH REPLAY', 'VOICE CLONE', 'FAKE CAPTCHA']
    for r in range(6):
        txt = '  /  '.join(names[(r * 2 + j) % 8] for j in range(6)) + '  /  '
        lay = tl(txt, 78, (46, 52, 58), 'a', 4, 2)
        sp = 330 * (1 if r % 2 else -1); off = ((t - bt(b0)) * sp) % lay.width
        y = 70 + r * 116
        for k in (-1, 0, 1):
            x = -off + k * lay.width if sp > 0 else -((t - bt(b0)) * -sp % lay.width) + k * lay.width
            im.paste(lay.convert('RGB'), (int(x), y - lay.height // 2), lay.getchannel('A'))

def pips(im, t, b_list, cx, cy):
    for i in range(3):
        x = cx + (i - 1) * 150; hit = t >= bt(b_list[i])
        age = t - bt(b_list[i]); s = 1 + (0.5 * max(0, 1 - age / .12) ** 2 if hit else 0)
        r = int(46 * s)
        d = ImageDraw.Draw(im, 'RGBA')
        d.ellipse([x - r, cy - r, x + r, cy + r], fill=RED + (255,) if hit else (0, 0, 0, 0), outline=RED if hit else (110, 118, 124), width=5)
        if hit:
            d.line([x - 22, cy - 22, x + 22, cy + 22], fill=VOID, width=8); d.line([x - 22, cy + 22, x + 22, cy - 22], fill=VOID, width=8)

# ------------------------------------------------------------------ the film
def mode_at(t):
    b = t / BEAT
    if 9 <= b < 10 or 11 <= b < 12: return 'red'
    if 14.5 <= b < 15: return 'bone'
    if 27 <= b < 28: return 'ok'
    if 31.5 <= b < 31.75: return 'bone'
    return 'void'

def scene(t):
    b = t / BEAT; mode = mode_at(t)
    tint = RED if b < 4 or 12 <= b < 24 else (OK if 24 <= b < 29 else (90, 100, 108))
    rain_a = .22 if b < 4 else .16
    if 27 <= b < 28: tint, rain_a = OK, .3
    im = bg(t, mode, tint, rain_a if mode in ('void', 'ok') else 0)

    # ---------- A  b0-4  someone is watching
    if b < 3.75:
        op = cl((t - bt(.3)) / bt(3.2)) ** 0.8
        look = (math.sin(t * 5) * 90 * cl(op * 1.5), math.cos(t * 3.2) * 18)
        eye(im, 640, 390, 1040, op, look, DRED if b < 2.5 else (150, 24, 36), 1.0, 5)
        chip(im, 'LIVE  SCREEN SHARED', 640, 78, t, 0, 3.75, RED, 24)
        word(im, 'SOMEONE', t, 0, 3.75, 640, 190, 150, BONE, amp=1.2)
        word(im, 'IS WATCHING', t, 1, 3.75, 640, 370, 190, RED, glow=0, amp=1.2)
        word(im, 'YOUR SCREEN', t, 2.5, 3.75, 640, 560, 130, BONE, track=2, amp=1.1)
    # ---------- B  b4-8  the drop
    elif b < 8:
        letters(im, 'GLASSHOUSE', t, 4, 8, 640, 305, 330, BONE, glow=22, gcol=RED, maxw=1140)
        if t >= bt(4.5):
            k = ex_(cl((t - bt(4.5)) / .3)); rect(im, (int(640 - 570 * k), 490, int(640 + 570 * k), 500), fill=RED)
        typed(im, 'THE PASSWORD GAME', t, 5, 8, 640, 560, 46, BONE, 'm', 12, 'c')
        chip(im, 'HACKER ONLINE  WATCHING LIVE', 640, 636, t, 6, 8, RED, 24)
        ImageDraw.Draw(im).rectangle([0, 0, 0, 0])
    # ---------- C  b8-16
    elif b < 16:
        cap = {8: '> screen.live()', 10: '> document.cookie', }
        word(im, 'HE SEES', t, 8, 9, 640, 340, 330, BONE, amp=1.3, glow=0)
        word(im, 'YOUR SCREEN', t, 9, 10, 640, 340, 250, VOID, amp=1.3)
        word(im, 'HE READS', t, 10, 11, 640, 340, 330, BONE, amp=1.3)
        word(im, 'YOUR COOKIES', t, 11, 12, 640, 340, 250, VOID, amp=1.3)
        for b0, c, col in ((8, '> screen.live()', RED), (9, '> viewer.sees(everything)', VOID), (10, '> document.cookie', RED), (11, '> session=9f3a41c07e...', VOID)):
            if bt(b0) <= t < bt(b0 + 1): put(im, tl(c, 34, col, 'm', 2), 640, 560)
        password_ui(im, t)
        if bt(13.5) <= t < bt(14):
            s, al, (dx, dy) = slam(t - bt(13.5), 1.3)
            put(im, tl('BREACHED.', fit('BREACHED.', 'a', 0, 1000, 330), RED), 640 + dx, 330 + dy, s, -4, al, glow=14, gcol=RED, key='br')
            put(im, tl('THE HACKER SAW EVERYTHING.', 34, BONE, 'm', 4), 640, 560, a=al)
        word(im, 'ONE TAP.', t, 14, 14.5, 640, 340, 330, BONE, amp=1.3)
        word(im, 'YOU LOSE.', t, 14.5, 15, 640, 340, 330, VOID, amp=1.3)
        word(im, '17 WAYS', t, 15, 16, 640, 230, 250, BONE, amp=1.3)
        word(im, 'TO LOSE.', t, 15.5, 16, 640, 470, 250, RED, amp=1.3, glow=16)
    # ---------- D  b16-24
    elif b < 24:
        tiers = [(16, 'GLASS', 'TIER 1  SOMEONE WATCHES YOUR SCREEN', RED), (17, 'POCKET', 'TIER 2  MALWARE ON YOUR DEVICE', WARN), (18, 'VAULT', 'TIER 3  WHAT YOU SAVE, AND WHERE', BONE), (19, 'TRENCH', 'TIER 4  DEEPFAKES  SIM SWAPS  ROGUE EXTENSIONS', RED)]
        for b0, nm, sub, col in tiers:
            if bt(b0) <= t < bt(b0 + 1):
                num = tl('0' + str(b0 - 15), 560, (24, 28, 32), 'a'); put(im, num, 1000, 380, a=1)
                word(im, nm, t, b0, b0 + 1, 640, 320, 330, col, amp=1.3, glow=18 if col != BONE else 0)
                if True: put(im, tl(sub, 28, DIM, 'm', 3), 640, 540, a=cl((t - bt(b0)) / .08))
        marquee(im, t, 20, 24)
        word(im, '17 ROUNDS', t, 20, 21, 640, 360, 300, BONE, amp=1.3, glow=0)
        if bt(21) <= t < bt(23):
            word(im, '3 STRIKES', t, 21, 23, 640, 250, 280, BONE, amp=1.3)
            pips(im, t, (21.5, 22, 22.5), 640, 520)
        word(im, 'NO MERCY.', t, 23, 24, 640, 360, 300, RED, amp=1.4, glow=24)
    # ---------- E  b24-28  you can win
    elif b < 28:
        cap = [(24, 'GENERATE.', '> generator.fill()  never show it', BONE), (25, 'HIDE IT.', '> screen: ••••••••••••••••', BONE), (26, 'SUBMIT.', '> create account', BONE)]
        for b0, wd, c, col in cap:
            if bt(b0) <= t < bt(b0 + 1):
                word(im, wd, t, b0, b0 + 1, 640, 330, 330, col, amp=1.3)
                put(im, tl(c, 34, OK, 'm', 2), 640, 560)
        if bt(27) <= t < bt(28):
            word(im, 'SAFE.', t, 27, 28, 640, 320, 420, OK, amp=1.4, glow=30)
            k = cl((t - bt(27)) / .35); rect(im, (240, 540, 1040, 566), outline=OK, w=3, r=13); rect(im, (244, 544, int(244 + 792 * k), 562), fill=OK, r=9)
            put(im, tl('NOTHING LEAKED', 26, OK, 'm', 6), 640, 600, a=k)
    # ---------- F  b28-32.5  end card
    else:
        word(im, 'CAN YOU', t, 28, 29.5, 640, 215, 230, BONE, amp=1.3)
        word(im, 'BEAT HIM?', t, 28.5, 29.5, 640, 470, 280, RED, amp=1.3, glow=22)
        if b >= 29.5:
            eye(im, 640, 150, 300, 1.0, (math.sin(t * 4) * 36, 0), RED, 1.0, 5)
            word(im, 'GLASSHOUSE', t, 29.5, 33, 640, 330, 250, BONE, amp=1.2, glow=14, gcol=RED, maxw=1000)
            if b >= 30:
                lay = tl('FREE  IN YOUR BROWSER  NO SIGN-UP', 26, DIM, 'm', 4); put(im, lay, 640, 450, a=cl((t - bt(30)) / .1))
            if b >= 30.5:
                s, al, _ = slam(t - bt(30.5), .5); bw, bh = 400, 96
                rect(im, (640 - bw // 2, 530 - bh // 2, 640 + bw // 2, 530 + bh // 2), fill=BONE, r=48)
                put(im, tl('PLAY NOW', 50, VOID, 'a', 6), 640, 531, s)
            if b >= 31:
                put(im, tl('hadopsalm.github.io', 32, BONE, 'm', 3), 640, 628, a=cl((t - bt(31)) / .1))
    return im

def ex_(x): return 1 - (1 - cl(x)) ** 3

# ------------------------------------------------------------------ post
_vig = None; _grain = None
def post(im, t, fi):
    global _vig, _grain
    b = t / BEAT; p = pulse(t)
    z = 1 + (0.022 * p if b >= 4 else 0) + (0.06 * max(0, 1 - (t - bt(4)) / .15) if bt(4) <= t < bt(4.15) else 0)
    if z > 1.002:
        w, h = W / z, H / z; im = im.crop((int((W - w) / 2), int((H - h) / 2), int((W + w) / 2), int((H + h) / 2))).resize((W, H), Image.BILINEAR)
    a = np.asarray(im, dtype=np.int16).copy()
    # glitch slices on hits and in the intro
    g = 0.0
    if b < 3.75: g = 0.25 + 0.6 * (b / 3.75) ** 2 if int(t * 30) % 3 == 0 else 0.1
    for hb in (4, 8, 9, 10, 11, 12, 13, 13.5, 14, 14.5, 15, 16, 20, 21, 23, 27, 31.5):
        if bt(hb) <= t < bt(hb) + .1: g = max(g, 0.7)
    if g > .15:
        r = np.random.default_rng(fi)
        for _ in range(int(2 + 5 * g)):
            y0 = int(r.integers(0, H - 20)); hh = int(r.integers(6, 60)); sh = int(r.integers(-60, 60) * g)
            a[y0:y0 + hh] = np.roll(a[y0:y0 + hh], sh, axis=1)
    k = int(round(1 + 5 * p * (1 if b >= 4 else 0) + 5 * g))
    if k:
        a[..., 0] = np.roll(a[..., 0], k, 1); a[..., 2] = np.roll(a[..., 2], -k, 1)
    a[::3] = (a[::3] * 0.88).astype(np.int16)
    if _vig is None:
        yy, xx = np.mgrid[0:H, 0:W]; d = np.sqrt(((xx - W / 2) / (W * .62)) ** 2 + ((yy - H / 2) / (H * .62)) ** 2); _vig = np.clip(1 - 0.55 * d ** 2.2, .35, 1)[..., None]
        _grain = [np.random.default_rng(i).integers(-9, 9, (H, W, 1)).astype(np.int16) for i in range(6)]
    a = (a * _vig).astype(np.int16) + _grain[fi % 6]
    # white flash on the big hits
    fl = 0.0
    for hb, amp in ((4, .9), (16, .5), (27, .45), (31.5, 1.0)):
        if bt(hb) <= t < bt(hb) + .16: fl = max(fl, amp * (1 - (t - bt(hb)) / .16))
    if fl: a += (fl * (255 - a)).astype(np.int16)
    # blackout gap before the drop
    if bt(3.75) <= t < bt(4): a *= 0
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def frame(fi):
    t = fi / FPS
    return post(scene(t), t, fi)

def render(out, wav):
    from multiprocessing import Pool
    n = int(DUR * FPS)
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', wav,
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-maxrate', '8M', '-bufsize', '16M', '-profile:v', 'high', '-level', '4.1', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
           '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-af', 'alimiter=limit=0.92:level=disabled:attack=2:release=40', '-t', str(DUR), '-movflags', '+faststart', out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(2) as p:
        for i, im in enumerate(p.imap(_fr, range(n), chunksize=4)):
            ff.stdin.write(im)
            if i % 60 == 0: print('frame', i, '/', n, flush=True)
    ff.stdin.close(); ff.wait(); print('done', out)

def _fr(i): return frame(i).tobytes()

def audit():
    """Safe-area check of the main text layers at their final size (not mid-slam)."""
    bad = 0
    for fi in range(0, int(DUR * FPS), 3):
        t = fi / FPS; im = scene(t); a = np.asarray(im.convert('L'), dtype=np.int16)
        # bright text px outside the safe box (ignores the dim marquee/rain): count strong pixels near the frame edge
        edge = np.zeros_like(a, bool); edge[:, :SAFE[0] - 20] = True; edge[:, SAFE[2] + 20:] = True
        hi = (a > 190) if mode_at(t) != 'bone' else (a < 60)
        n = int((hi & edge).sum())
        if n > 300 and (t / BEAT) % 1 > 0.35: print('edge ink at', round(t, 2), n); bad += 1
    print('audit ok' if not bad else f'{bad} frames to check')

if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'still':
        for v in sys.argv[2:]: frame(int(round(float(v) * FPS))).save(f'still_{float(v):g}.png')
    elif c == 'render': render(sys.argv[2], os.path.join(HERE, 'glass_promo_score.wav'))
    elif c == 'audit': audit()
