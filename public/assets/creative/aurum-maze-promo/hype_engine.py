"""Rendering engine for the AURUM MAZE hype promo: psychedelic backgrounds, kinetic type, fast gold-line maze, post FX.
Design space is 1920x1080 (units); everything is scaled by u = width/1920.  Final output is 1280x720 @ 30 fps."""
import math
from collections import deque
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

import am_assets as A
import am_film as F

HERE = Path(__file__).resolve().parent
FPS = 30
BEAT, S16, BAR = 12, 3, 48

f32 = np.float32
# Aurum Maze brand tokens (am_assets): warm black, gold line, ivory, Pac yellow, four ghost colours, frightened blue
BGC = np.array(A.BG, f32) / 255
GOLD = np.array(A.GOLD, f32) / 255
GOLD2 = np.array(A.GOLD2, f32) / 255
IVORY = np.array(A.IVORY, f32) / 255
PACY = np.array(A.PAC, f32) / 255
BLINKY = np.array(A.GHOST_COL["blinky"], f32) / 255
PINKY = np.array(A.GHOST_COL["pinky"], f32) / 255
INKY = np.array(A.GHOST_COL["inky"], f32) / 255
CLYDE = np.array(A.GHOST_COL["clyde"], f32) / 255
FRIGHT = np.array(A.FRIGHT, f32) / 255
MAG, CYA, LIM, VIO, ORG, RED = PINKY, INKY, PACY, FRIGHT * .6 + IVORY * .4, CLYDE, BLINKY
WHITE = IVORY.copy()
CHORD_COL = [PINKY, INKY, GOLD2, FRIGHT * .5 + IVORY * .5]          # Fm Db Ab Eb  -> the colour follows the harmony


def bs(b):
    return (b - 1) * BAR


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def eo(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def eo5(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 5


def ebk(x, s=1.9):      # ease-out-back (overshoot)
    x = min(1.0, max(0.0, x)) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def mixc(a, b, t):
    return np.asarray(a, f32) * (1 - t) + np.asarray(b, f32) * t


_RAMP_X = [0.0, .35, .7, 1.0]
_RAMP = np.array([BGC * 2.2 + np.array([.03, .02, 0], f32), GOLD * .55, GOLD, GOLD2], f32)


def pal(x):
    """brand ramp (warm black -> deep gold -> gold line -> gold-2). x is any array; the phase repeats."""
    t = .5 + .5 * np.cos(2 * np.pi * np.asarray(x, f32))
    return np.stack([np.interp(t, _RAMP_X, _RAMP[:, c]) for c in range(3)], -1).astype(f32)


def bfs(a, b, opn):
    q = deque([a]); prev = {a: None}
    while q:
        c = q.popleft()
        if c == b:
            break
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (c[0] + d[0], c[1] + d[1])
            if n in opn and n not in prev:
                prev[n] = c; q.append(n)
    p = []
    c = b
    while c is not None:
        p.append(c); c = prev[c]
    return p[::-1]


def chain(targets):
    out = [targets[0]]
    for a, b in zip(targets[:-1], targets[1:]):
        out += bfs(a, b, A.OPEN)[1:]
    return out


def envelope(arr, decay):
    out = np.zeros_like(arr); v = 0.0; k = math.exp(-1 / decay)
    for i in range(len(arr)):
        v = max(v * k, float(arr[i])); out[i] = v
    return out


class Engine(F.Film):
    def __init__(self, width=1280):
        super().__init__(width)
        W, H = self.W, self.H
        self.ev = np.load(HERE / "assets" / "sync.npz")
        ev = self.ev
        self.NF = len(ev["lo"])
        for k in ("K", "S", "OH", "B", "Ld", "Ar", "Ac"):
            setattr(self, k, ev[k])
        self.Hh = ev["H"]
        self.Lm, self.Am = ev["Lm"], ev["Am"]
        self.kE = envelope(self.K, 3.2); self.sE = envelope(self.S, 3.5); self.hE = envelope(self.Hh, 2.0)
        self.bE = envelope(self.B, 2.5); self.lE = envelope(self.Ld, 4.0); self.aE = envelope(self.Ar, 2.5)
        self.acE = envelope(self.Ac, 2.5)
        self.lo = np.maximum(ev["lo"], np.concatenate([[0], ev["lo"][:-1]]) * .75)
        self.mid, self.hi, self.rms = ev["mid"], ev["hi"], ev["rms"]
        # low-res field grids for backgrounds
        lw, lh = 320, 180
        yy, xx = np.mgrid[0:lh, 0:lw].astype(f32)
        self.lg_x = (xx / lw - .5) * 2 * (16 / 9)
        self.lg_y = (yy / lh - .5) * 2
        self.lg_rad = np.hypot(self.lg_x, self.lg_y)
        self.lg_ang = np.arctan2(self.lg_y, self.lg_x)
        # full-res polar grid for the kaleidoscope
        yy, xx = np.mgrid[0:H, 0:W].astype(f32)
        self.px, self.py = xx - W / 2, yy - H / 2
        self.pr = np.hypot(self.px, self.py); self.pa = np.arctan2(self.py, self.px)
        self.prev = None
        self._gm = {}
        self.cx = W / 2; self.cy = H / 2
        # routes: one continuous run from frame 15 to the power pellet at frame 378, then onward
        i0 = len(F.LOOP2) - 1
        tail = F.ROUTE[F.ROUTE.index((26, 5)) + 1: F.ROUTE.index((26, 23)) + 1]
        self.R1 = list(F.LOOP2) + tail                                         # 122 tiles, 121 steps -> 363 frames
        self.R2 = chain([(26, 23), (26, 26), (21, 26), (21, 29), (1, 29), (1, 26), (6, 26), (6, 20), (1, 20), (1, 23),
                         (1, 26), (1, 29), (12, 29), (12, 26), (15, 26), (15, 29), (26, 29), (26, 23), (26, 20), (21, 20),
                         (21, 8), (26, 8), (26, 3), (15, 3), (15, 1), (26, 1), (26, 5), (1, 5), (1, 3), (1, 1), (12, 1)])

    # ------------------------------------------------------------ small helpers
    def U(self, v):
        return v * self.u

    def route_pos(self, route, fl):
        """tile-space position (x, y, dir) along a route at fractional step fl."""
        fl = max(0.0, min(len(route) - 1.001, fl))
        j = int(fl); a, b = route[j], route[j + 1]; q = fl - j
        d = (b[0] - a[0], b[1] - a[1])
        if abs(d[0]) > 2:
            d = (1 if d[0] > 0 else -1, 0); q = 0
        return a[0] + d[0] * q + .5, a[1] + d[1] * q + .5, d

    def hue_at(self, f):
        """smooth palette position that steps with the chord (Fm Db Ab Eb) - the picture changes colour with the harmony."""
        bar = f // BAR; t = (f % BAR) / 8.0          # t runs 0..6 inside a bar; the colour glides to the next chord's hue in the last 1.2 beats
        base = [.10, .48, .87, .22]                  # Fm magenta | Db cyan | Ab gold | Eb violet
        a, b = base[bar % 4], base[(bar + 1) % 4]
        return lerp(a, b, ease((t - 5.0) / 1.0)) if t > 5.0 else a

    def accent(self, f):
        bar = f // BAR
        return CHORD_COL[bar % 4]

    # ------------------------------------------------------------ backgrounds
    def psy(self, f, kind="dark", hue=.0, amp=1.0, speed=1.0, n=7, bass=0.0, sat=.9, rot=0.0):
        """Brand backdrop: warm black with a very soft gold glow that breathes with the bass. The maze is the only pattern."""
        if not hasattr(self, "_rg"):
            self._rg = np.exp(-(self.pr / (self.W * .55)) ** 2).astype(f32)
        img = np.empty((self.H, self.W, 3), f32); img[:] = BGC
        k = .045 + .05 * min(1.0, float(bass)) * min(1.0, amp)
        img += (self._rg * k)[..., None] * GOLD
        return img

    def kaleido(self, img, n=6, rot=0.0, zoom=1.0, mix=1.0):
        return img          # mandala pattern removed (not on brand)
        seg = 2 * math.pi / n
        a = np.abs(((self.pa + rot) % seg) - seg / 2)
        r = self.pr / zoom
        mx = (self.W / 2 + r * np.cos(a)).astype(f32)
        my = (self.H / 2 + r * np.sin(a)).astype(f32)
        k = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return k if mix >= 1 else img * (1 - mix) + k * mix

    # ------------------------------------------------------------ fast maze
    def maze2(self, img, cam, color=GOLD, reveal=None, dim=1.0, glow=.3, thick=1.0, fill=.05, flash=0.0):
        W, H = self.W, self.H
        k = cam.k
        crisp = np.zeros((H, W), np.uint8)
        halo = np.zeros((H // 4, W // 4), np.uint8)
        fl = np.zeros((H // 4, W // 4), np.uint8)
        n = len(A.LOOPS)
        for rank, li in enumerate(F.LOOP_SORTED):
            if reveal is None:
                fr = 1.0
            elif isinstance(reveal, (list, tuple, np.ndarray)):
                fr = reveal[li]
            else:
                fr = min(1.0, max(0.0, reveal * (n + 3) - rank) / 3.0)
            if fr <= 0:
                continue
            l = A.LOOPS[li]
            if fr < 1:
                m = int(np.searchsorted(F.ARCLEN[li], F.ARCLEN[li][-1] * fr)) + 1
                l = l[:max(2, m)]
            px, py = cam(l[:, 0], l[:, 1])
            if px.max() < -50 or px.min() > W + 50 or py.max() < -50 or py.min() > H + 50:
                continue
            pts = np.round(np.stack([px, py], 1) * 16).astype(np.int32).reshape(-1, 1, 2)
            cv2.polylines(crisp, [pts], False, 255, max(1, int(round(k * .11 * thick))), cv2.LINE_AA, 4)
            p4 = np.round(np.stack([px, py], 1) * 4).astype(np.int32).reshape(-1, 1, 2)
            cv2.polylines(halo, [p4], False, 255, max(1, int(k * .34 * thick / 4)), cv2.LINE_AA, 2)
            if fr >= 1:
                cv2.fillPoly(fl, [p4], 255, cv2.LINE_AA, 2)
        hb = cv2.resize(cv2.GaussianBlur(halo, (0, 0), max(1.0, k * .12 / 4)), (W, H), interpolation=cv2.INTER_LINEAR)
        col = np.asarray(color, f32) * (1 - flash) + WHITE * flash
        img += (hb.astype(f32) / 255 * glow * dim)[..., None] * col
        if fill > 0:
            fb_ = cv2.resize(fl, (W, H), interpolation=cv2.INTER_LINEAR)
            img += (fb_.astype(f32) / 255 * (fill + .1 * flash) * dim)[..., None] * col
        cr = (crisp.astype(f32) / 255 * dim)[..., None]
        img[:] = img * (1 - cr) + col * cr

    def dots(self, img, cam, eaten=None, f=0, tint=IVORY, size=1.0, power_scale=1.0):
        """pellets (draw only the visible ones), tinted."""
        W, H = self.W, self.H
        k = cam.k
        m = np.zeros((H, W), np.uint8); pw = np.zeros((H, W), np.uint8)
        for (x, y, p) in A.PELLETS:
            if eaten is not None and (x, y) in eaten:
                continue
            px, py = cam(x + .5, y + .5); px = float(px); py = float(py)
            if px < -30 or py < -30 or px > W + 30 or py > H + 30:
                continue
            if p:
                r = k * (.3 + .08 * math.sin(f * .6)) * power_scale
                cv2.circle(pw, (int(round(px * 16)), int(round(py * 16))), int(r * 16), 255, -1, cv2.LINE_AA, 4)
            else:
                cv2.circle(m, (int(round(px * 16)), int(round(py * 16))), max(16, int(k * .1 * size * 16)), 255, -1, cv2.LINE_AA, 4)
        a = (m.astype(f32) / 255)[..., None]
        img[:] = img * (1 - a) + np.asarray(tint, f32) * a
        if pw.any():
            pb = cv2.GaussianBlur(cv2.resize(pw, (W // 4, H // 4)), (0, 0), max(1.0, k * .3 / 4))
            pb = cv2.resize(pb, (W, H)).astype(f32) / 255
            img += (pb * .7)[..., None] * np.array([1, .95, .8], f32)
            a = (pw.astype(f32) / 255)[..., None]
            img[:] = img * (1 - a) + np.array([1, .96, .8], f32) * a

    # ------------------------------------------------------------ primitives
    def blit(self, img, m, x0, y0, col, alpha=1.0, add=0.0):
        h, w = m.shape
        xs, ys, xe, ye = max(x0, 0), max(y0, 0), min(x0 + w, self.W), min(y0 + h, self.H)
        if xe <= xs or ye <= ys:
            return
        mm = m[ys - y0:ye - y0, xs - x0:xe - x0]
        roi = img[ys:ye, xs:xe]
        c = np.asarray(col, f32)
        if c.ndim == 2:            # vertical gradient column (h,3) -> broadcast
            c = c[ys - y0:ye - y0][:, None, :]
        a = (mm * alpha)[..., None]
        if add:
            roi += a * c * add
        else:
            roi[:] = roi * (1 - a) + c * a

    def ring(self, img, cx, cy, r, th, col, a=1.0):
        u = self.u
        m = np.zeros((self.H, self.W), np.uint8)
        cv2.circle(m, (int(cx * u * 16), int(cy * u * 16)), int(max(1, r * u) * 16), 255, max(1, int(th * u)), cv2.LINE_AA, 4)
        img += (m.astype(f32) / 255 * a)[..., None] * np.asarray(col, f32)

    def disc(self, img, cx, cy, r, col, a=1.0):
        u = self.u
        m = np.zeros((self.H, self.W), np.uint8)
        cv2.circle(m, (int(cx * u * 16), int(cy * u * 16)), int(max(1, r * u) * 16), 255, -1, cv2.LINE_AA, 4)
        img += (m.astype(f32) / 255 * a)[..., None] * np.asarray(col, f32)

    def speedlines(self, img, seed, n=46, inner=.18, outer=1.3, col=WHITE, a=.5, th=2, cx=None, cy=None, grow=1.0):
        rg = np.random.default_rng(seed)
        m = np.zeros((self.H, self.W), np.uint8)
        cx = self.W / 2 if cx is None else cx * self.u; cy = self.H / 2 if cy is None else cy * self.u
        R = self.W * .75
        for _ in range(n):
            ang = rg.random() * 2 * math.pi
            r0 = (inner + rg.random() * .5) * R * grow; r1 = r0 + (outer - inner) * R * (.25 + rg.random() * .5) * grow
            p0 = (int((cx + math.cos(ang) * r0) * 16), int((cy + math.sin(ang) * r0) * 16))
            p1 = (int((cx + math.cos(ang) * r1) * 16), int((cy + math.sin(ang) * r1) * 16))
            cv2.line(m, p0, p1, 255, max(1, int(th * self.u * (.5 + rg.random()))), cv2.LINE_AA, 4)
        img += (m.astype(f32) / 255 * a)[..., None] * np.asarray(col, f32)

    # ------------------------------------------------------------ kinetic typography
    BASE = 240

    def gm(self, s, wght, italic):
        key = (s, wght, italic)
        if key not in self._gm:
            f = A.font(self.BASE, wght, italic)
            adv = f.getlength(s)
            pad = int(self.BASE * .14)
            im = Image.new("L", (int(adv + 2 * pad), int(self.BASE * 1.3)), 0)
            ImageDraw.Draw(im).text((pad, int(self.BASE * .98)), s, font=f, fill=255, anchor="ls")
            self._gm[key] = (np.asarray(im, f32) / 255, adv, pad)
        return self._gm[key]

    def tw_width(self, s, h, wght=900, italic=False, track=0.0):
        return (self.gm(s, wght, italic)[1] + track * self.BASE * (len(s) - 1)) * h / self.BASE

    def tw(self, img, s, cx, cy, h, col=IVORY, a=1.0, wght=900, italic=False, rot=0.0, sx=1.0, sy=1.0, skew=0.0,
           split=0.0, glow=0.0, outline=0.0, shadow=0.0, col2=None, fit=1.0):
        """kinetic text centred on (cx, cy) (design units), h = font size. Returns nothing."""
        if a <= .004 or h <= 1:
            return
        m, adv, pad = self.gm(s, wght, italic)
        u = self.u
        wmax = 1920 * fit
        sc_ = h * u / self.BASE
        if adv * sc_ * sx > wmax * u:       # auto-fit so slams never leave the frame
            sc_ *= wmax * u / (adv * sc_ * sx)
        w2, h2 = max(2, int(m.shape[1] * sc_ * sx)), max(2, int(m.shape[0] * sc_ * sy))
        mm = cv2.resize(m, (w2, h2), interpolation=cv2.INTER_AREA)
        ox = (pad + adv / 2) * sc_ * sx
        oy = self.BASE * .98 * sc_ * sy - .3635 * self.BASE * sc_ * sy
        if rot or skew:
            diag = int(math.hypot(w2, h2)) + 8
            cw, ch = diag, diag
            T = np.array([[1, skew, 0], [0, 1, 0]], f32)
            ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            Rm = np.array([[ca, -sa], [sa, ca]], f32)
            L = Rm @ T[:, :2]
            c0 = np.array([ox, oy], f32)
            off = np.array([cw / 2, ch / 2], f32) - L @ c0
            M2 = np.concatenate([L, off[:, None]], 1)
            mm = cv2.warpAffine(mm, M2, (cw, ch), flags=cv2.INTER_LINEAR)
            x0 = int(round(cx * u - cw / 2)); y0 = int(round(cy * u - ch / 2))
        else:
            x0 = int(round(cx * u - ox)); y0 = int(round(cy * u - oy))
        hh = mm.shape[0]
        c = np.asarray(col, f32)
        if col2 is not None:
            tt = np.linspace(0, 1, hh, dtype=f32)[:, None]
            c = c[None, :] * (1 - tt) + np.asarray(col2, f32)[None, :] * tt
        if shadow > 0:
            sm = cv2.GaussianBlur(mm, (0, 0), max(1.0, h * u * .05))
            h_, w_ = sm.shape
            xs, ys, xe, ye = max(x0, 0), max(y0, 0), min(x0 + w_, self.W), min(y0 + h_, self.H)
            if xe > xs and ye > ys:
                img[ys:ye, xs:xe] *= (1 - (sm[ys - y0:ye - y0, xs - x0:xe - x0] * shadow * a))[..., None]
        if glow > 0:
            gb = cv2.GaussianBlur(mm, (0, 0), max(1.5, h * u * .06))
            self.blit(img, gb, x0, y0, c if col2 is None else c.mean(0), a * glow, add=1.0)
        if split > 0:
            d = int(round(split * u))
            self.blit(img, mm, x0 - d, y0, GOLD * .7, a * .45, add=1.0)
            self.blit(img, mm, x0 + d, y0, GOLD * .5, a * .45, add=1.0)
        if outline > 0:
            k = max(1, int(outline * u))
            er = cv2.erode(mm, np.ones((k * 2 + 1, k * 2 + 1), np.uint8))
            mm = np.clip(mm - er, 0, 1)
        self.blit(img, mm, x0, y0, c, a)

    def slam(self, img, s, t, cx, cy, h, col=IVORY, wght=900, italic=False, hold=None, out=6, **kw):
        """word slam: huge + split at t=0, snaps to size in ~5 frames with a squash overshoot, optional fade-out."""
        if t < 0:
            return
        k = math.exp(-t / 2.6)
        sc = 1 + .7 * k
        sx, sy = sc * (1 + .25 * k), sc * (1 - .18 * k)
        a = clamp(t / 1.5 + .35)
        if hold is not None and t > hold:
            a *= 1 - ease((t - hold) / out)
            if a <= 0:
                return
        sh = kw.pop("split", 0.0) + 22 * k
        jit = 8 * k * math.sin(t * 7.3)
        self.tw(img, s, cx + jit, cy, h, col, a, wght, italic, sx=sx, sy=sy, split=sh, glow=kw.pop("glow", .22), **kw)

    def letters(self, img, s, t, cx, cy, h, col=IVORY, stagger=1.5, wght=900, italic=False, track=.02, a=1.0, split=0.0, col2=None, glow=.22, drop=1.0):
        """per-letter slam-in (each letter falls from a big scale with an overshoot)."""
        f = A.font(self.BASE, wght, italic)
        adv = [f.getlength(ch) * h / self.BASE for ch in s]
        gap = track * h
        total = sum(adv) + gap * (len(s) - 1)
        x = cx - total / 2
        for i, ch in enumerate(s):
            lt = t - i * stagger
            if ch != " " and lt >= 0:
                k = math.exp(-lt / 3.0)
                self.tw(img, ch, x + adv[i] / 2, cy - 60 * k * drop, h, col, a * clamp(lt / 1.2 + .2), wght, italic,
                        sx=1 + .5 * k, sy=1 + .9 * k, split=split + 16 * k, glow=glow, col2=col2, fit=3)
            x += adv[i] + gap

    # ------------------------------------------------------------ post
    def post(self, img, f, bloom=.2, flash=0.0, fcol=(1, .95, .85), zoom=1.0, rot=0.0, shake=(0, 0), ca=0.0, fade=1.0,
             glitch=0.0, vig=1.0, trail=0.0, tzoom=1.012, trot=0.4, grain=.006, contrast=1.15):
        W, H, u = self.W, self.H, self.u
        if trail > 0 and self.prev is not None:
            Mt = cv2.getRotationMatrix2D((W / 2, H / 2), trot, tzoom)
            pw = cv2.warpAffine(self.prev, Mt, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            img = np.maximum(img, pw * trail)
        if flash > 0:
            img = img + flash * np.asarray(fcol, f32) * (.7 + .3 * self.vig[..., None])
        q = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        b1 = cv2.GaussianBlur(np.clip(q - .45, 0, None), (0, 0), 2.4)
        q2 = cv2.resize(q, (W // 16, H // 16), interpolation=cv2.INTER_AREA)
        b2 = cv2.GaussianBlur(np.clip(q2 - .3, 0, None), (0, 0), 2.0)
        img = img + (cv2.resize(b1, (W, H)) * bloom + cv2.resize(b2, (W, H)) * bloom * 1.5) * np.array([1, .95, .85], f32)
        out = np.clip(img, 0, 2.0)
        out = 1 - np.exp(-out * 1.35)
        out = out / (1 - math.exp(-1.35))
        out = np.clip(out, 0, 1)
        if contrast != 1:
            out = np.clip((out - .5) * contrast + .5 + (contrast - 1) * .02, 0, 1)
        self.prev = out
        if abs(zoom - 1) > 1e-4 or rot or shake != (0, 0):
            M_ = cv2.getRotationMatrix2D((W / 2, H / 2), rot, zoom)
            M_[0, 2] += shake[0] * u; M_[1, 2] += shake[1] * u
            out = cv2.warpAffine(out, M_, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if ca >= .5:
            d = int(round(ca * u))
            out = out.copy()
            out[..., 0] = np.roll(out[..., 0], d, axis=1)
            out[..., 2] = np.roll(out[..., 2], -d, axis=1)
        if glitch > 0:
            rg = np.random.default_rng(f * 7 + 3)
            out = out.copy()
            for _ in range(int(2 + glitch * 7)):
                y0 = int(rg.integers(0, H - 8)); hh = int(rg.integers(4, max(6, int(H * .08 * glitch + 6))))
                dx = int(rg.integers(-1, 2) * (20 + rg.random() * 90 * glitch) * u)
                out[y0:y0 + hh] = np.roll(out[y0:y0 + hh], dx, axis=1)
                if rg.random() < .35:
                    ch = int(rg.integers(0, 3)); out[y0:y0 + hh, :, ch] = np.roll(out[y0:y0 + hh, :, ch], int(dx * .5) + 8, axis=1)
        out = out * (1 - (1 - self.vig[..., None]) * vig) * fade
        if grain > 0:
            ox, oy = int(self.rng.integers(0, 8)), int(self.rng.integers(0, 8))
            out = out + (self.noise[oy:oy + H, ox:ox + W] * grain)[..., None]
        return np.clip(out * 255 + self.dither[..., None], 0, 255).astype(np.uint8)
