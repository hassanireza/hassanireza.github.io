"""AURUM MAZE promo - 34 s, 1920x1080, 25 fps, cut to the supplied track.

Music grid (measured, then tempo-locked 0.17 % to exactly 125 BPM so the grid is whole frames at 25 fps):
    beat = 12 frames, sixteenth = 3 frames, bar = 48 frames, bar 1 downbeat = frame 34.
    The sparse intro is bars 1-3, a build is bar 4, the drop lands on bar 5 (frame 226).
Picture rules: the game's own design system (warm black, gold line, ivory type, Pac yellow, the four ghost
colours, frightened blue) and the game's own geometry: the real maze, the real ghost art, the real fruit.
Pac-Man moves one tile per sixteenth note, which is within a hair of the arcade's real speed.
"""
import argparse
import math
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

import am_assets as A

HERE = Path(__file__).resolve().parent
FPS, NF = 25, 850
D0, BAR, BEAT, SIX = 34, 48, 12, 3
EV = np.load(HERE / "assets" / "events.npz")
K, M, Hh = EV["K"], EV["M"], EV["H"]
K = np.concatenate([K, np.zeros(NF)])[:NF + 60]
M = np.concatenate([M, np.zeros(NF)])[:NF + 60]
Hh = np.concatenate([Hh, np.zeros(NF)])[:NF + 60]

GOLD = np.array(A.GOLD, np.float32) / 255
GOLD2 = np.array(A.GOLD2, np.float32) / 255
IVORY = np.array(A.IVORY, np.float32) / 255
PACC = np.array(A.PAC, np.float32) / 255
GCOL = {g: np.array(c, np.float32) / 255 for g, c in A.GHOST_COL.items()}
FR = np.array(A.FRIGHT, np.float32) / 255
GH_ORDER = ["blinky", "pinky", "inky", "clyde"]
SCORE_WORDS = ["200", "400", "800", "1600"]


def bar_start(k):          # 1-based bar number
    return D0 + (k - 1) * BAR


def pulse(arr, f, decay=5.0, lag=0):
    """most recent event strength at or before frame f, decayed over `decay` frames."""
    f = int(f)
    for d in range(0, int(decay * 3) + 1):
        i = f - d
        if 0 <= i < len(arr) and arr[i] > .2:
            return float(arr[i]) * math.exp(-d / decay)
    return 0.0


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def eo(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def eo5(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 5


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------ routes (real maze tiles)
def mk_route(wps):
    for w in wps:
        assert w in A.OPEN, w
    return A.route(wps)


ROUTE = mk_route([(1, 5), (26, 5), (26, 8), (21, 8), (21, 20), (26, 20), (26, 23), (26, 26), (21, 26), (21, 29), (1, 29), (1, 26), (6, 26), (6, 20), (1, 20), (1, 23), (1, 26)])
LOOP2 = mk_route([(1, 1), (12, 1), (12, 5), (6, 5), (6, 8), (1, 8), (1, 5), (26, 5), (26, 1), (15, 1), (15, 5), (21, 5), (21, 8), (26, 8), (26, 5)])
EAT_ORDER = []
_seen = set()
for t in ROUTE + LOOP2:
    if t not in _seen:
        _seen.add(t)
        EAT_ORDER.append(t)
PEL_ORDER = [(x, y, p) for (x, y, p) in A.PELLETS]
LOOP_SORTED = sorted(range(len(A.LOOPS)), key=lambda i: -A.LOOP_LEN[i])
ARCLEN = []
for l in A.LOOPS:
    d = np.hypot(*np.diff(l, axis=0).T)
    ARCLEN.append(np.concatenate([[0], np.cumsum(d)]))


class Film:
    def __init__(self, width=1920):
        self.W = int(width)
        self.H = int(round(width * 9 / 16))
        self.u = self.W / 1920.0
        W, H = self.W, self.H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx / W - .5), (yy / H - .5) * .9)
        self.vig = (1 - .55 * np.clip((r - .30) / .55, 0, 1) ** 1.4).astype(np.float32)
        # backdrop: the site's gold glow from above
        top = np.exp(-(((xx / W - .5) / .65) ** 2 + ((yy / H + .1) / .75) ** 2))
        self.bg = (np.array(A.BG, np.float32)[None, None, :] / 255 + top[..., None] * np.array([.075, .06, .016], np.float32)).astype(np.float32)
        self.rng = np.random.default_rng(4)
        self.noise = self.rng.standard_normal((H + 8, W + 8)).astype(np.float32)
        self.dither = self.rng.random((H, W)).astype(np.float32) - .5
        self._sp = {}
        self._tx = {}
        self.eaten_f = {}

    # ------------------------------------------------------------ primitives
    def new(self, tint=None):
        return self.bg.copy()

    def sprite_rs(self, key, rgba, size):
        k = (key, size)
        if k not in self._sp:
            self._sp[k] = cv2.resize(rgba, (size, size), interpolation=cv2.INTER_AREA)
        return self._sp[k]

    def paste_rgba(self, img, spr, cx, cy, alpha=1.0, add=0.0):
        """spr: BGRA uint8 (already sized). centre at pixel (cx, cy)."""
        h, w = spr.shape[:2]
        x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
        xs, ys, xe, ye = max(x0, 0), max(y0, 0), min(x0 + w, self.W), min(y0 + h, self.H)
        if xe <= xs or ye <= ys:
            return
        s = spr[ys - y0:ye - y0, xs - x0:xe - x0]
        a = (s[..., 3:4].astype(np.float32) / 255) * alpha
        rgb = s[..., 2::-1].astype(np.float32) / 255
        roi = img[ys:ye, xs:xe]
        roi[:] = roi * (1 - a) + rgb * a + add * a * rgb

    def ghost(self, img, gid, cx, cy, size, look=(0, 0), state="normal", alpha=1.0, bob=0.0):
        s = int(size * self.u)
        if s < 4:
            return
        spr = self.sprite_rs(("g", gid, look, state), A.ghost_sprite(gid, look, state, 256), s) if False else cv2.resize(A.ghost_sprite(gid, look, state, 256), (s, s), interpolation=cv2.INTER_AREA)
        self.paste_rgba(img, spr, cx * self.u, (cy + bob) * self.u, alpha)

    def fruit(self, img, name, cx, cy, size, alpha=1.0):
        s = int(size * self.u)
        spr = cv2.resize(A.fruit_sprite(name, 256), (s, s), interpolation=cv2.INTER_AREA)
        self.paste_rgba(img, spr, cx * self.u, cy * self.u, alpha)

    def pac(self, img, cx, cy, r, ang=0.0, mouth=.5, alpha=1.0, halo=1.0):
        u = self.u
        R = r * u
        x, y = cx * u, cy * u
        pad = int(R * 2.6) + 4
        xs, ys = int(max(0, x - pad)), int(max(0, y - pad))
        xe, ye = int(min(self.W, x + pad)), int(min(self.H, y + pad))
        if xe <= xs or ye <= ys:
            return
        roi = img[ys:ye, xs:xe]
        yy, xx = np.mgrid[ys:ye, xs:xe].astype(np.float32)
        d = np.hypot(xx - x, yy - y)
        roi += (np.exp(-(d / (R * 1.45)) ** 2) * .16 * halo * alpha)[..., None] * PACC
        m = np.zeros((ye - ys, xe - xs), np.uint8)
        a0 = math.degrees(ang) + mouth * 42
        a1 = math.degrees(ang) + 360 - mouth * 42
        cv2.ellipse(m, (int(round((x - xs) * 16)), int(round((y - ys) * 16))), (int(R * 16), int(R * 16)), 0, a0, a1, 255, -1, cv2.LINE_AA, 4)
        pts = np.array([[(x - xs) * 16, (y - ys) * 16]], np.float32)
        cv2.fillPoly(m, [np.round(np.concatenate([pts, np.array([[(x - xs + math.cos(ang + math.radians(mouth * 42)) * R) * 16, (y - ys + math.sin(ang + math.radians(mouth * 42)) * R) * 16]], np.float32)])).astype(np.int32).reshape(-1, 1, 2)], 0) if False else m
        cov = m.astype(np.float32)[..., None] / 255 * alpha
        g = np.clip(1 - np.hypot(xx - (x - R * .35), yy - (y - R * .4)) / (R * 1.4), 0, 1)[..., None]
        col = PACC[None, None, :] * (.85 + .25 * g) + np.array([.2, .18, .02], np.float32) * g * .6
        roi[:] = roi * (1 - cov) + np.clip(col, 0, 1) * cov

    def text(self, img, s, x, y, size, color=IVORY, wght=500, align="left", italic=False, tracking=0.0, alpha=1.0, upper=False):
        if alpha <= .003:
            return
        key = (s, int(size * self.u), wght, italic, tracking, upper)
        if key not in self._tx:
            self._tx[key] = A.text_mask(s, int(size * self.u), wght, italic, tracking * self.u, upper)
        m, (ox, oy) = self._tx[key]
        h, w = m.shape
        wtxt = w - 2 * ox
        x0 = x * self.u - ox - (0 if align == "left" else (wtxt / 2 if align == "center" else wtxt))
        y0 = y * self.u - oy
        xi, yi = int(round(x0)), int(round(y0))
        xs, ys, xe, ye = max(xi, 0), max(yi, 0), min(xi + w, self.W), min(yi + h, self.H)
        if xe <= xs or ye <= ys:
            return
        a = (m[ys - yi:ye - yi, xs - xi:xe - xi] * alpha)[..., None]
        roi = img[ys:ye, xs:xe]
        roi[:] = roi * (1 - a) + np.asarray(color, np.float32) * a

    def text_w(self, s, size, wght=500, italic=False, tracking=0.0, upper=False):
        m, (ox, oy) = A.text_mask(s, int(size * self.u), wght, italic, tracking * self.u, upper)
        return (m.shape[1] - 2 * ox) / self.u

    def glow(self, img, cx, cy, r, color, v):
        u = self.u
        x0, x1 = int(max(0, (cx - r * 3) * u)), int(min(self.W, (cx + r * 3) * u))
        y0, y1 = int(max(0, (cy - r * 3) * u)), int(min(self.H, (cy + r * 3) * u))
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d2 = ((xx - cx * u) ** 2 + (yy - cy * u) ** 2) / ((r * u) ** 2)
        img[y0:y1, x0:x1] += (np.exp(-d2 * .9) * v)[..., None] * np.asarray(color, np.float32)

    def line_img(self, pts, th, col, alpha=1.0, img=None):
        pass

    # ------------------------------------------------------------ maze
    def cam(self, cx, cy, scale, rot=0.0, ox=None, oy=None):
        ox = self.W / 2 if ox is None else ox * self.u
        oy = self.H / 2 if oy is None else oy * self.u
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        k = scale * self.u

        def f(x, y):
            x = (np.asarray(x, np.float32) - cx) * k
            y = (np.asarray(y, np.float32) - cy) * k
            return ox + x * c - y * s, oy + x * s + y * c
        f.k = k
        return f

    def maze(self, img, cam, reveal=None, flash=0.0, dim=1.0, clip=None):
        """the game's gold line. reveal: None (all) | float 0..1 of loop-count | list of per-loop 0..1."""
        W, H = self.W, self.H
        crisp = np.zeros((H, W), np.uint8)
        halo = np.zeros((H, W), np.uint8)
        fill = np.zeros((H, W), np.uint8)
        k = cam.k
        n = len(A.LOOPS)
        for rank, li in enumerate(LOOP_SORTED):
            if reveal is None:
                fr = 1.0
            elif isinstance(reveal, (list, tuple, np.ndarray)):
                fr = reveal[li]
            else:
                fr = min(1.0, max(0.0, reveal * (n + 3) - rank * 1.0) / 3.0)
            if fr <= 0:
                continue
            l = A.LOOPS[li]
            if fr < 1:
                m = int(np.searchsorted(ARCLEN[li], ARCLEN[li][-1] * fr)) + 1
                l = l[:max(2, m)]
            px, py = cam(l[:, 0], l[:, 1])
            pts = np.round(np.stack([px, py], 1) * 16).astype(np.int32).reshape(-1, 1, 2)
            cv2.polylines(halo, [pts], False, 255, max(1, int(k * .34)), cv2.LINE_AA, 4)
            cv2.polylines(crisp, [pts], False, 255, max(1, int(round(k * .11))), cv2.LINE_AA, 4)
            if fr >= 1:
                cv2.fillPoly(fill, [pts], 255, cv2.LINE_AA, 4)
        hb = cv2.GaussianBlur(halo, (0, 0), max(1.0, k * .12)).astype(np.float32) / 255
        col = GOLD * (1 - flash) + np.array([1.0, .98, .91], np.float32) * flash
        img += (hb * .17 * dim)[..., None] * col
        img += (fill.astype(np.float32) / 255 * (.07 + .09 * flash) * dim)[..., None] * col
        cr = (crisp.astype(np.float32) / 255 * dim)[..., None]
        img[:] = img * (1 - cr) + col * cr

    def pellets(self, img, cam, eaten=None, pulse_p=0.0, f=0, only_n=None, scale_in=1.0):
        W, H = self.W, self.H
        m = np.zeros((H, W), np.uint8)
        pw = np.zeros((H, W), np.uint8)
        k = cam.k
        for i, (x, y, p) in enumerate(A.PELLETS):
            if only_n is not None and i >= only_n:
                continue
            if eaten is not None and (x, y) in eaten:
                continue
            px, py = cam(x + .5, y + .5)
            px, py = float(px), float(py)
            if px < -20 or py < -20 or px > W + 20 or py > H + 20:
                continue
            if p:
                r = k * (.28 + .06 * math.sin(f * .5)) * scale_in
                cv2.circle(pw, (int(round(px * 16)), int(round(py * 16))), int(r * 16), 255, -1, cv2.LINE_AA, 4)
            else:
                cv2.circle(m, (int(round(px * 16)), int(round(py * 16))), max(16, int(k * .09 * scale_in * 16)), 255, -1, cv2.LINE_AA, 4)
        pv = np.array([.957, .918, .816], np.float32)
        a = (m.astype(np.float32) / 255)[..., None]
        img[:] = img * (1 - a) + pv * a
        b = (pw.astype(np.float32) / 255)
        pb = cv2.GaussianBlur(pw, (0, 0), max(1.0, k * .3)).astype(np.float32) / 255
        img += (pb * .55)[..., None] * np.array([1.0, .95, .77], np.float32)
        a = b[..., None]
        img[:] = img * (1 - a) + np.array([1.0, .953, .77], np.float32) * a

    # ------------------------------------------------------------ finish
    def finish(self, img, bloom=.22, flash=0.0, zoom=1.0, shake=(0, 0), ca=0.0, fade=1.0, grain=.016):
        W, H, u = self.W, self.H, self.u
        if flash > 0:
            img += flash * np.array([1.0, .93, .78], np.float32) * (.6 + .4 * self.vig[..., None])
        q = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        b1 = cv2.GaussianBlur(np.clip(q - .5, 0, None), (0, 0), 2.6)
        q2 = cv2.resize(q, (W // 16, H // 16), interpolation=cv2.INTER_AREA)
        b2 = cv2.GaussianBlur(np.clip(q2 - .35, 0, None), (0, 0), 2.2)
        img = img + (cv2.resize(b1, (W, H)) * bloom + cv2.resize(b2, (W, H)) * bloom * 1.3) * np.array([1.0, .92, .6], np.float32)
        out = np.clip(img, 0, 1.6)
        out = 1 - np.exp(-out * 1.6)
        out = out / (1 - math.exp(-1.6))
        out = np.clip(out, 0, 1)
        if abs(zoom - 1) > 1e-4 or shake != (0, 0):
            M_ = cv2.getRotationMatrix2D((W / 2, H / 2), 0, zoom)
            M_[0, 2] += shake[0] * u
            M_[1, 2] += shake[1] * u
            out = cv2.warpAffine(out, M_, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if ca >= 1:
            d = int(round(ca * u))
            out[..., 0] = np.roll(out[..., 0], d, axis=1)
            out[..., 2] = np.roll(out[..., 2], -d, axis=1)
        out = out * self.vig[..., None] * fade
        ox, oy = int(self.rng.integers(0, 8)), int(self.rng.integers(0, 8))
        out = out + (self.noise[oy:oy + H, ox:ox + W] * grain)[..., None]
        return (np.clip(out, 0, 1) * 255 + self.dither[..., None]).clip(0, 255).astype(np.uint8)

    # ------------------------------------------------------------ the film
    def frame(self, f):
        if f < D0:
            return self.s_open(f)
        if f < bar_start(4):
            return self.s_lines(f)
        if f < bar_start(5):
            return self.s_build(f)
        if f < bar_start(6):
            return self.s_drop(f)
        if f < bar_start(8):
            return self.s_swipe(f)
        if f < bar_start(10):
            return self.s_ghosts(f)
        if f < bar_start(12):
            return self.s_rounds(f)
        if f < bar_start(14):
            return self.s_dots(f)
        if f < bar_start(17):
            return self.s_peak(f)
        return self.s_lockup(f)

    # ---- frames 0-34: one dot, one kick
    def s_open(self, f):
        img = self.new()
        cx, cy = 960, 540
        for kf in (3, 10, 22, 29):
            if f >= kf and (K[kf] > .3 or kf in (22, 29)):
                age = f - kf
                self.glow(img, cx + (kf - 16) * 14, cy, 24 + age * 3, GOLD, max(0, .7 - age * .05))
        a = ease((f - 2) / 6)
        self.glow(img, cx, cy, 40, np.array([1, .95, .77]), .5 * a)
        r = 12 * self.u * (1 + .4 * pulse(K, f, 4))
        cv2.circle(img, (int(cx * self.u), int(cy * self.u)), max(2, int(r)), (1.0, .95, .77), -1, cv2.LINE_AA)
        # ring from the kick
        for kf in (3, 10):
            age = f - kf
            if 0 <= age < 14:
                cv2.circle(img, (int(cx * self.u), int(cy * self.u)), int((20 + age * 22) * self.u), tuple(float(c) * (1 - age / 14) for c in GOLD), max(1, int(2 * self.u)), cv2.LINE_AA)
        # small text: the logline types in on the last 12 frames
        self.text(img, "MOBILE FIRST PAC-MAN", 960, 640, 22, GOLD, 600, "center", tracking=7, alpha=ease((f - 20) / 10))
        return self.finish(img, flash=0.0)

    # ---- bars 1-3: the gold line draws itself, one stroke per hit
    def s_lines(self, f):
        img = self.new()
        t = f - D0
        # reveal: each kick/mid hit advances the build; loops drawn largest first
        hits = 0.0
        for g in range(D0, f + 1):
            hits += (K[g] > .3) * 1.0 + (M[g] > .35) * .5
        prog = hits / 30.0
        k_end = 34.0
        z = lerp(78.0, k_end, ease(t / (3 * BAR)))
        cx = lerp(5.0, 14.0, ease(t / (3 * BAR)))
        cy = lerp(4.0, 15.5, ease(t / (3 * BAR)))
        cam = self.cam(cx, cy, z, ox=1180 if t > BAR else lerp(960, 1180, ease(t / BAR)), oy=540)
        rev = []
        n = len(A.LOOPS)
        for li in range(n):
            rank = LOOP_SORTED.index(li)
            rev.append(min(1.0, max(0.0, prog * (n + 2) - rank) / 2.0))
        self.maze(img, cam, reveal=rev, flash=.0, dim=1.0)
        npel = int(min(len(A.PELLETS), max(0, (f - D0 - BAR * .8)) * 2.2 + sum(Hh[D0:f + 1] > .3) * 2))
        if t > BAR * .6:
            self.pellets(img, cam, only_n=npel, f=f)
        # type
        a = ease((t - 6) / 10)
        self.text(img, "THE 1980 ARCADE MAZE,", 130, 420, 34, GOLD, 600, tracking=8, alpha=a * .0 + a if t > 2 * BAR else 0.0) if False else None
        if t > BAR:
            self.text(img, "THE 1980 ARCADE MAZE", 120, 470, 28, GOLD, 600, tracking=9, alpha=ease((t - BAR) / 8))
            self.text(img, "redrawn", 120, 560, 84, IVORY, 500, alpha=ease((t - BAR - 3) / 8))
            self.text(img, "in gold line.", 120, 650, 84, GOLD2, 500, italic=True, alpha=ease((t - BAR - 6) / 8))
        if t > 2 * BAR:
            for i, (nm, y) in enumerate((("swipe", 770), ("ghost", 830), ("maze", 890))):
                a = ease((t - 2 * BAR - i * BEAT * .5) / 8)
                lab = ["Swipe to steer", "Arcade ghost AI", "256 rounds"][i]
                m = A.icon_mask(nm, 96)
                s = int(36 * self.u)
                mm = cv2.resize(m, (s, s), interpolation=cv2.INTER_AREA)
                y0, x0 = int((y - 28) * self.u), int(120 * self.u)
                roi = img[y0:y0 + s, x0:x0 + s]
                roi[:] = roi * (1 - mm[..., None] * a) + GOLD * mm[..., None] * a
                self.text(img, lab, 176, y, 28, IVORY, 500, alpha=a * .9)
        # a kick breathes the whole board
        kp = pulse(K, f, 4)
        return self.finish(img, zoom=1 + .006 * kp, flash=.0)

    # ---- bar 4: the build. Pac and the four ghosts line up, the snare roll counts them in, power pellet at the end
    def s_build(self, f):
        t = f - bar_start(4)
        img = self.new()
        z = lerp(34.0, 112.0, ease(t / BAR) ** 1.4)
        cam = self.cam(lerp(14, 6.5, ease(t / BAR)), lerp(15.5, 3.0, ease(t / BAR)), z, ox=960, oy=lerp(540, 580, ease(t / BAR)))
        self.maze(img, cam, reveal=None, dim=1.0)
        self.pellets(img, cam, f=f, eaten={(x, 3) for x in range(2, 7)} if False else None)
        # row of four ghosts + Pac sliding in on the 5th row, lined up like the banner
        y = 5.5
        base = 3.0
        sp = 1.55
        n_show = 1 + sum(1 for i in range(4) if t >= i * 9 + 4)
        for i, g in enumerate(GH_ORDER):
            tt = t - (i * 9 + 4)
            if tt < 0:
                continue
            p = eo5(tt / 8)
            x = base + i * sp
            px, py = cam(x - (1 - p) * 8, y)
            self.ghost(img, g, float(px) / self.u, float(py) / self.u, z * 1.1, look=(1, 0), bob=math.sin(f * .6 + i) * 3)
        if t >= 40:
            p = eo5((t - 40) / 6)
        else:
            p = 0
        px, py = cam(base + 4 * sp + 1.2 - (1 - ease((t - 2) / 10)) * 6, y)
        self.pac(img, float(px) / self.u, float(py) / self.u, z * .46, 0.0, .5 + .5 * math.sin(f * .9) ** 2, alpha=ease((t - 2) / 6))
        # snare roll pulses
        mp = pulse(M, f, 3)
        if t >= 36:
            fl = ease((t - 40) / 8) * .45
        else:
            fl = 0.0
        return self.finish(img, flash=fl * .3 + mp * .05, zoom=1 + .02 * ease(t / BAR), ca=2 * mp)

    # ---- bar 5: the drop
    def s_drop(self, f):
        t = f - bar_start(5)
        img = self.new()
        kp = pulse(K, f, 5)
        # chase along ROUTE: one tile per sixteenth. Pac eats the power pellet at bar start, ghosts turn blue.
        i = t / SIX + 8
        idx = int(i)
        fr = i - idx
        def pos(j):
            j = max(0, min(len(ROUTE) - 2, j))
            a, b = ROUTE[j], ROUTE[j + 1]
            return a[0] + (b[0] - a[0]) * 0, a[1], b
        def at(fl):
            j = int(fl)
            j = max(0, min(len(ROUTE) - 2, j))
            a, b = ROUTE[j], ROUTE[j + 1]
            q = fl - j
            if abs(a[0] - b[0]) > 2:
                q = 0
            return a[0] + (b[0] - a[0]) * q + .5, a[1] + (b[1] - a[1]) * q + .5, (b[0] - a[0], b[1] - a[1])
        px, py, d = at(i)
        zoom = lerp(120, 64, eo(t / (BAR * .8)))
        cam = self.cam(px, py, zoom, ox=960, oy=540)
        self.maze(img, cam, flash=eo(max(0, 1 - t / 6)) * .9, dim=1.0)
        eaten = set(ROUTE[:idx + 1])
        self.pellets(img, cam, eaten=eaten, f=f)
        ang = math.atan2(d[1], d[0]) if d != (0, 0) else 0
        # four frightened ghosts ahead, spaced; each is eaten on one of the four strongest hits of the bar
        eat_f = [bar_start(5) + o for o in (6, 15, 24, 33)]
        for gi, g in enumerate(GH_ORDER):
            gap = 5 + gi * 3.5
            gj = i + gap * (1 - ease(max(0, min(1, (t - 3) / (eat_f[gi] - bar_start(5) - 3 + .01)))) ) if f < eat_f[gi] else None
            if gj is not None:
                gx, gy, gd = at(gj)
                state = "fright"
                if f > bar_start(5) + 36:
                    state = "flash" if (f // 3) % 2 == 0 else "fright"
                sx, sy = cam(gx, gy)
                self.ghost(img, g, float(sx) / self.u, float(sy) / self.u, zoom * 1.05, look=(math.copysign(1, gd[0]) if gd[0] else 0, math.copysign(1, gd[1]) if gd[1] else 0) if False else (1 if gd[0] > 0 else -1 if gd[0] < 0 else 0, 1 if gd[1] > 0 else -1 if gd[1] < 0 else 0), state=state, bob=math.sin(f * .7 + gi) * 4)
            else:
                age = f - eat_f[gi]
                if age < 18:
                    sx, sy = cam(px + .6, py - .6 - age * .12)
                    self.text(img, SCORE_WORDS[gi], float(sx) / self.u, float(sy) / self.u, int(zoom * .55), np.array([.5, .95, .95]), 700, "center", alpha=1 - age / 18)
                    for q in range(10):
                        a_ = q * .63 + gi
                        r_ = age * 11
                        cv2.circle(img, (int(sx + math.cos(a_) * r_ * self.u), int(sy + math.sin(a_) * r_ * self.u)), max(1, int(3 * self.u)), tuple(float(c) for c in (.5, .95, .95)), -1, cv2.LINE_AA)
        mouth = .15 + .85 * abs(math.sin(i * math.pi))
        self.pac(img, 960, 540, zoom * .46, ang, mouth)
        fl = max(0.0, 1 - t / 6) * .5
        sh = (math.sin(f * 3.1) * 5 * kp, math.cos(f * 2.3) * 4 * kp)
        return self.finish(img, flash=fl, zoom=1 + .02 * kp, shake=sh, ca=2.5 * kp + (fl * 4))

    # ------------------------------------------------------------ shared helpers
    def route_at(self, route, fl):
        j = max(0, min(len(route) - 2, int(fl)))
        a, b = route[j], route[j + 1]
        q = fl - j
        if abs(a[0] - b[0]) > 2:
            q = 0
        d = (b[0] - a[0], b[1] - a[1])
        if abs(d[0]) > 2:
            d = (0, 0)
        return a[0] + d[0] * q + .5, a[1] + d[1] * q + .5, d

    def look(self, d):
        return (1 if d[0] > 0 else -1 if d[0] < 0 else 0, 1 if d[1] > 0 else -1 if d[1] < 0 else 0)

    def card_text(self, img, s, x, y, size, color=IVORY, wght=500, **kw):
        self.text(img, s, x, y, size, color, wght, **kw)

    def round_rect(self, img, x0, y0, x1, y1, r, fill=None, edge=None, ea=1.0, fa=1.0, width=1.5):
        u = self.u
        m = np.zeros((self.H, self.W), np.uint8)
        e = np.zeros((self.H, self.W), np.uint8)
        pts = []
        for (cx, cy, a0) in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for k in range(9):
                a = math.radians(a0 + k * 10)
                pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        pp = np.round(np.array(pts, np.float32) * u * 16).astype(np.int32).reshape(-1, 1, 2)
        cv2.fillPoly(m, [pp], 255, cv2.LINE_AA, 4)
        cv2.polylines(e, [pp], True, 255, max(1, int(width * u)), cv2.LINE_AA, 4)
        if fill is not None:
            a = (m.astype(np.float32) / 255 * fa)[..., None]
            img[:] = img * (1 - a) + np.asarray(fill, np.float32) * a
        if edge is not None:
            a = (e.astype(np.float32) / 255 * ea)[..., None]
            img[:] = img * (1 - a) + np.asarray(edge, np.float32) * a
        return m

    # ---- bars 6-7: swipe to steer, inside a phone
    def s_swipe(self, f):
        t = f - bar_start(6)
        img = self.new()
        kp = pulse(K, f, 4)
        i0 = 70
        i = i0 + t / SIX
        px, py, d = self.route_at(ROUTE, i)
        # left: type
        a1 = ease(t / 8)
        self.text(img, "SWIPE ANYWHERE", 130, 330, 26, GOLD, 600, tracking=9, alpha=a1)
        words = [("Swipe", 0), ("to steer.", 12)] if t < BAR else [("Built for", 0), ("one thumb.", 12)]
        tt = t % BAR
        for k_, (w, off) in enumerate(words):
            self.text(img, w, 130, 460 + k_ * 130, 120, IVORY if k_ == 0 else GOLD2, 600 if k_ == 0 else 500, italic=(k_ == 1), alpha=eo5((tt - off) / 7))
        self.text(img, "Buffered turns. Corner cutting.", 130, 770, 30, IVORY, 400, alpha=.8 * ease((tt - 24) / 8))
        self.text(img, "Just like the cabinet, under one thumb.", 130, 815, 30, IVORY, 400, alpha=.6 * ease((tt - 30) / 8))
        # phone
        pw, ph = 500, 920
        cx0, cy0 = 1400, 540
        x0, y0, x1, y1 = cx0 - pw / 2, cy0 - ph / 2, cx0 + pw / 2, cy0 + ph / 2
        slide = eo5(t / 10)
        x0 += (1 - slide) * 700
        x1 += (1 - slide) * 700
        game = self.new()
        zoom = 46.0 * (1 + .04 * kp)
        cam = self.cam(px, py, zoom, ox=(x0 + x1) / 2, oy=(y0 + y1) / 2 + 60)
        self.maze(game, cam, dim=1.0)
        self.pellets(game, cam, eaten=set(ROUTE[:int(i) + 1]), f=f)
        for gi, g in enumerate(GH_ORDER):
            gx, gy, gd = self.route_at(ROUTE, i - 5 - gi * 3.2)
            sx, sy = cam(gx, gy)
            self.ghost(game, g, float(sx) / self.u, float(sy) / self.u, zoom * 1.05, look=self.look(gd), bob=math.sin(f * .6 + gi) * 3)
        sx, sy = cam(px, py)
        ang = math.atan2(d[1], d[0]) if d != (0, 0) else 0
        self.pac(game, float(sx) / self.u, float(sy) / self.u, zoom * .46, ang, .15 + .85 * abs(math.sin(i * math.pi)))
        # turns ahead: the swipe that makes them
        turns = []
        for j in range(int(i) - 2, int(i) + 8):
            if 1 <= j < len(ROUTE) - 1:
                da = (ROUTE[j][0] - ROUTE[j - 1][0], ROUTE[j][1] - ROUTE[j - 1][1])
                db = (ROUTE[j + 1][0] - ROUTE[j][0], ROUTE[j + 1][1] - ROUTE[j][1])
                if da != db and abs(da[0]) < 2 and abs(db[0]) < 2:
                    turns.append((j, db))
        mask = self.round_rect(game, x0, y0, x1, y1, 56, fill=None)
        mk = (mask.astype(np.float32) / 255)[..., None]
        img[:] = img * (1 - mk) + game * mk
        self.round_rect(img, x0, y0, x1, y1, 56, edge=GOLD, ea=.9, width=2.5)
        self.round_rect(img, x0 + 10, y0 + 10, x1 - 10, y1 - 10, 48, edge=GOLD, ea=.18, width=1.5)
        # the finger, swiping on each turn, with a trail
        for (j, db) in turns:
            tj = (j - i) * SIX              # frames until the turn
            if -6 < tj < 14:
                p = ease((12 - tj) / 12)
                fx0, fy0 = (x0 + x1) / 2, y1 - 180
                vx, vy = db
                ex, ey = fx0 + vx * 120 * p, fy0 + vy * 120 * p
                fa = 1 - ease((-tj) / 6) if tj < 0 else 1.0
                cv2.line(img, (int(fx0 * self.u), int(fy0 * self.u)), (int(ex * self.u), int(ey * self.u)), tuple(float(c) * fa for c in GOLD2), max(2, int(7 * self.u)), cv2.LINE_AA)
                self.glow(img, ex, ey, 40, GOLD2, .45 * fa)
                cv2.circle(img, (int(ex * self.u), int(ey * self.u)), int(26 * self.u), tuple(float(c) * fa for c in (1, .95, .8)), -1, cv2.LINE_AA)
                cv2.circle(img, (int(ex * self.u), int(ey * self.u)), int(40 * self.u), tuple(float(c) * fa * .6 for c in GOLD), max(1, int(2 * self.u)), cv2.LINE_AA)
        fl = max(0.0, 1 - (f - bar_start(6)) / 5) * .35 + (max(0.0, 1 - (f - bar_start(7)) / 5) * .25 if f >= bar_start(7) else 0)
        return self.finish(img, flash=fl, zoom=1 + .008 * kp, shake=(math.sin(f * 2.7) * 2 * kp, 0))

    # ---- bars 8-9: arcade ghost AI, four cards then a conga line
    GHOST_INFO = {
        "blinky": ("THE CHASER", "Blinky", "Your exact tile.", "Speeds up when few dots remain."),
        "pinky": ("THE AMBUSHER", "Pinky", "4 tiles ahead of you.", "Facing up also shifts her 4 left."),
        "inky": ("THE FLANKER", "Inky", "A pincer with Blinky.", "Line through the tile 2 ahead, doubled."),
        "clyde": ("THE SHY ONE", "Clyde", "You, until 8 tiles away.", "Inside 8 tiles he runs home."),
    }

    def diagram(self, img, gid, x0, y0, w, h, f, a):
        self.round_rect(img, x0, y0, x0 + w, y0 + h, 14, fill=(.02, .02, .018), edge=(.94, .84, .59), ea=.12 * a, fa=a)
        for gx in range(1, 12):
            for gy in range(1, 7):
                cv2.circle(img, (int((x0 + gx * w / 12) * self.u), int((y0 + gy * h / 7) * self.u)), max(1, int(1.5 * self.u)), tuple(float(c) * .22 * a for c in IVORY), -1, cv2.LINE_AA)
        col = GCOL[gid]
        U = w / 12.0
        pac = (x0 + w * .62, y0 + h * .68)
        mar = (f // 3) * 2.0
        def dash(p, q, c, al=1.0, th=2.2):
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            n = int(L // 12)
            for k in range(n):
                s0 = (k * 12 + (mar % 12)) / L
                e0 = s0 + 6 / L
                if e0 > 1:
                    break
                cv2.line(img, (int((p[0] + (q[0] - p[0]) * s0) * self.u), int((p[1] + (q[1] - p[1]) * s0) * self.u)), (int((p[0] + (q[0] - p[0]) * e0) * self.u), int((p[1] + (q[1] - p[1]) * e0) * self.u)), tuple(float(x) * al * a for x in c), max(1, int(th * self.u)), cv2.LINE_AA)
        def target(p, c):
            cv2.circle(img, (int(p[0] * self.u), int(p[1] * self.u)), int(10 * self.u), tuple(float(x) * a for x in c), max(1, int(2 * self.u)), cv2.LINE_AA)
            cv2.line(img, (int((p[0] - 16) * self.u), int(p[1] * self.u)), (int((p[0] + 16) * self.u), int(p[1] * self.u)), tuple(float(x) * a for x in c), max(1, int(1.6 * self.u)), cv2.LINE_AA)
        if gid == "blinky":
            gp = (x0 + w * .22, y0 + h * .28)
            dash(gp, pac, col)
        elif gid == "pinky":
            gp = (x0 + w * .78, y0 + h * .2)
            tgt = (pac[0] - 4 * U * .85, pac[1])
            cv2.line(img, (int(pac[0] * self.u), int(pac[1] * self.u)), (int(tgt[0] * self.u), int(tgt[1] * self.u)), tuple(float(c) * .5 * a for c in IVORY), max(1, int(2 * self.u)), cv2.LINE_AA)
            dash(gp, tgt, col)
            target(tgt, col)
        elif gid == "inky":
            bl = (x0 + w * .16, y0 + h * .76)
            piv = (pac[0] - 2 * U * .85, pac[1] - 2 * U * .2)
            tgt = (piv[0] * 2 - bl[0], piv[1] * 2 - bl[1])
            gp = (x0 + w * .78, y0 + h * .78)
            dash(bl, tgt, (1, 1, 1), .8)
            cv2.drawMarker(img, (int(piv[0] * self.u), int(piv[1] * self.u)), tuple(float(c) * a for c in IVORY), cv2.MARKER_DIAMOND, int(12 * self.u), 1, cv2.LINE_AA)
            dash(gp, tgt, col)
            target(tgt, col)
            self.ghost(img, "blinky", bl[0], bl[1], 40, alpha=a)
        else:
            gp = (x0 + w * .86, y0 + h * .28)
            cv2.circle(img, (int(pac[0] * self.u), int(pac[1] * self.u)), int(8 * U * .85 * self.u), tuple(float(c) * .7 * a for c in col), max(1, int(2 * self.u)), cv2.LINE_AA)
            dash(gp, pac, col)
        self.pac(img, pac[0], pac[1], 18, 0, .5, alpha=a, halo=.4)
        self.ghost(img, gid, gp[0], gp[1], 44, alpha=a, look=(-1, 0), bob=math.sin(f * .5) * 2)

    def s_ghosts(self, f):
        t = f - bar_start(8)
        img = self.new()
        kp = pulse(K, f, 4)
        # the maze, very dim, tilting slowly behind
        cam = self.cam(14, 15.5, 34 * (1.0 + .03 * math.sin(t / 30)), rot=-4 + t * .05, ox=960, oy=540)
        self.maze(img, cam, dim=.26)
        if t < BAR:
            cw, chh = 400, 650
            cx = [255, 705, 1155, 1605]
            for gi, g in enumerate(GH_ORDER):
                tt = t - gi * 6
                if tt < 0:
                    continue
                p = eo5(tt / 6)
                pop = 1 + .05 * pulse(K, f, 3) if tt < 12 else 1.0
                x0 = cx[gi] - cw / 2
                y0 = 540 - chh / 2 + (1 - p) * 60
                self.round_rect(img, x0, y0, x0 + cw, y0 + chh, 22, fill=(.045, .04, .028), edge=(.94, .84, .59), ea=.16 * p, fa=.92 * p)
                eb, nm, hunts, detail = self.GHOST_INFO[g]
                self.ghost(img, g, x0 + 62, y0 + 62, 82 * (.7 + .3 * p), alpha=p, look=(1, 0), bob=math.sin(f * .5 + gi) * 2)
                self.text(img, eb, x0 + 124, y0 + 50, 20, GOLD, 700, tracking=5, alpha=p)
                self.text(img, nm, x0 + 124, y0 + 94, 54, IVORY, 500, alpha=p)
                self.diagram(img, g, x0 + 28, y0 + 142, cw - 56, 210, f, p)
                self.round_rect(img, x0 + 28, y0 + 372, x0 + cw - 28, y0 + 452, 12, fill=(.07, .062, .04), edge=(.94, .84, .59), ea=.1 * p, fa=.9 * p)
                self.text(img, "HUNTS", x0 + 44, y0 + 402, 16, GOLD, 700, tracking=3, alpha=p)
                self.text(img, hunts, x0 + 44, y0 + 434, 25, IVORY, 400, alpha=p)
                self.round_rect(img, x0 + 28, y0 + 468, x0 + cw - 28, y0 + 548, 12, fill=(.07, .062, .04), edge=(.94, .84, .59), ea=.1 * p, fa=.9 * p)
                self.text(img, "DETAIL", x0 + 44, y0 + 498, 16, GOLD, 700, tracking=3, alpha=p)
                self.text(img, detail, x0 + 44, y0 + 530, 21, IVORY, 400, alpha=p * .9)
                self.round_rect(img, x0 + 28, y0 + 564, x0 + cw - 28, y0 + 626, 12, fill=(.07, .062, .04), edge=(.94, .84, .59), ea=.1 * p, fa=.9 * p)
                self.text(img, "WHEN SCARED", x0 + 44, y0 + 592, 16, GOLD, 700, tracking=3, alpha=p)
                self.text(img, "Wanders at random", x0 + 44, y0 + 618, 22, IVORY, 400, alpha=p * .9)
                if tt < 4:
                    self.glow(img, cx[gi], 540, 380, GCOL[g], .22 * (1 - tt / 4))
            self.text(img, "REAL ARCADE GHOST AI", 960, 110, 26, GOLD, 600, "center", tracking=10, alpha=ease(t / 10))
        else:
            tt = t - BAR
            # conga: Pac leads, four ghosts chase across the screen; second half, the pellet turns the tables
            turn = 24
            if tt < turn:
                xs = lerp(-300, 2250, tt / turn * .95 + .0)
                dirn = 1
            else:
                xs = lerp(2250, -400, (tt - turn) / (BAR - turn))
                dirn = -1
            ypos = 540 + math.sin(tt * .22) * 20
            self.text(img, "FOUR PERSONALITIES." if tt < turn else "ONE POWER PELLET.", 960, 250, 90, IVORY if tt < turn else GOLD2, 600, "center", italic=tt >= turn, alpha=eo5((tt % turn) / 6) if tt < turn else eo5((tt - turn) / 6))
            if tt < turn:
                x_pac = xs
                for gi, g in enumerate(GH_ORDER):
                    gx = x_pac - 330 - gi * 250
                    self.ghost(img, g, gx, ypos + math.sin(f * .7 + gi) * 10, 230, look=(1, 0))
                    # speed lines
                    for q in range(3):
                        cv2.line(img, (int((gx - 140 - q * 30) * self.u), int((ypos - 50 + q * 50) * self.u)), (int((gx - 200 - q * 60) * self.u), int((ypos - 50 + q * 50) * self.u)), tuple(float(c) * .5 for c in GCOL[g]), max(1, int(3 * self.u)), cv2.LINE_AA)
                self.pac(img, x_pac, ypos, 120, 0, .15 + .85 * abs(math.sin(f * .7)))
            else:
                x_pac = xs
                for gi, g in enumerate(GH_ORDER):
                    gx = x_pac - 330 - gi * 250 + 0
                    st = "flash" if (f // 3) % 2 == 0 and tt > BAR - 12 else "fright"
                    gxx = x_pac + 360 + gi * 250
                    self.ghost(img, g, gxx, ypos + math.sin(f * .7 + gi) * 10, 230, look=(-1, 0), state=st)
                self.pac(img, x_pac, ypos, 120, math.pi, .15 + .85 * abs(math.sin(f * .7)))
            if tt == turn or tt == turn + 1:
                self.glow(img, 960, 540, 600, np.array([.25, .33, .85]), .35)
        fl = max(0.0, 1 - t / 5) * .25 if t < 5 else 0
        return self.finish(img, flash=fl, zoom=1 + .008 * kp)

    # ---- bars 10-11: 256 rounds, eight fruits, the kill screen
    def s_rounds(self, f):
        t = f - bar_start(10)
        img = self.new()
        kp = pulse(K, f, 4)
        if t < BAR:
            slot = min(15, t // SIX)
            val = (slot + 1) * 16
            cam = self.cam(14, 15.5, 36, rot=t * .12, ox=960, oy=540)
            self.maze(img, cam, dim=.2)
            self.text(img, "ROUND", 130, 300, 30, GOLD, 600, tracking=12)
            col = GOLD2 if val == 256 else IVORY
            pn = pulse(M, f, 3) * .5 + kp * .5
            self.text(img, f"{val:03d}", 112, 640, int(330 * (1 + .03 * kp)), col, 800)
            self.text(img, "of 256", 130, 720, 46, IVORY, 400, alpha=.7)
            for j, fn in enumerate(A.FRUITS):
                tj = t - j * 6
                if tj < 0:
                    continue
                p = eo5(tj / 6)
                x = 150 + j * 210
                self.fruit(img, fn, x, 900, 150 * (.4 + .6 * p) * (1 + .06 * math.sin(tj * .4) * (tj < 12)), alpha=p)
                self.text(img, f"{j + 1}", x, 1005, 24, GOLD, 600, "center", tracking=2, alpha=p * .8)
            self.text(img, "THE BONUS FRUIT, ROUND BY ROUND", 130, 830, 20, GOLD, 600, tracking=8, alpha=ease((t - 6) / 8) * .9)
        else:
            tt = t - BAR
            cam = self.cam(14, 15.5, 33, ox=1280, oy=540)
            self.maze(img, cam, dim=1.0)
            half = 14
            self.pellets(img, cam, eaten={(x, y) for (x, y, p) in A.PELLETS if x >= half} if tt > 0 else None, f=f)
            # the kill screen: the right half turns to glyphs
            x_start = cam(half, 0)[0]
            rng = np.random.default_rng((f // 2) * 7 + 3)
            chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-!/"
            pal = [(.95, .35, .30), (.95, .66, .81), (.44, .85, .82), (.94, .63, .29), (.97, .95, .91), (.25, .34, .85)]
            k = cam.k
            for gx in range(half, 28):
                for gy in range(31):
                    if rng.random() < .62 - .35 * ease(tt / 12):
                        continue
                    ch = chars[int(rng.integers(0, len(chars)))]
                    c = pal[int(rng.integers(0, len(pal)))]
                    sx, sy = cam(gx + .5, gy + .6)
                    self.text(img, ch, float(sx) / self.u, float(sy) / self.u, k / self.u * .95, c, 700, "center", alpha=.9 * ease(tt / 3))
            if tt > 2:
                for q in range(3):
                    yy = int(self.H * rng.random())
                    img[yy:yy + int(8 * self.u), int(x_start):] += np.array(pal[q], np.float32) * .12
            self.text(img, "ROUND 256", 130, 330, 30, GOLD, 600, tracking=12, alpha=ease(tt / 8))
            self.text(img, "The board", 130, 470, 100, IVORY, 600, alpha=eo5((tt - 3) / 6))
            self.text(img, "splits.", 130, 585, 100, GOLD2, 500, italic=True, alpha=eo5((tt - 9) / 6))
            self.text(img, "The 1980 cabinet's famous kill screen,", 130, 690, 28, IVORY, 400, alpha=.75 * ease((tt - 18) / 8))
            self.text(img, "kept as an ending.", 130, 735, 28, IVORY, 400, alpha=.75 * ease((tt - 24) / 8))
        fl = max(0.0, 1 - (f - bar_start(11)) / 5) * .4 if f >= bar_start(11) else max(0.0, 1 - t / 5) * .25
        return self.finish(img, flash=fl, zoom=1 + .01 * kp, ca=(3 if f >= bar_start(11) else 0))

    # ---- bars 12-13: 244 dots, then the ghost chain
    def s_dots(self, f):
        img = self.new()
        kp = pulse(K, f, 4)
        if f < bar_start(13):
            t = f - bar_start(12)
            i = 6 + t / SIX
            px, py, d = self.route_at(LOOP2, i)
            cam = self.cam(14, 15.5, 33, ox=1280, oy=540)
            self.maze(img, cam, dim=1.0)
            eaten = set(LOOP2[:int(i) + 1])
            self.pellets(img, cam, eaten=eaten, f=f)
            sx, sy = cam(px, py)
            self.pac(img, float(sx) / self.u, float(sy) / self.u, 24, math.atan2(d[1], d[0]) if d != (0, 0) else 0, .15 + .85 * abs(math.sin(i * math.pi)))
            self.text(img, "DOTS", 130, 300, 30, GOLD, 600, tracking=12)
            left = 244 - len([1 for (x, y, p) in A.PELLETS if (x, y) in eaten])
            self.text(img, f"{max(0, left):03d}", 112, 640, int(330 * (1 + .03 * kp)), IVORY, 800)
            self.text(img, "left to clear", 130, 720, 46, IVORY, 400, alpha=.7)
            score = 10 * len([1 for (x, y, p) in A.PELLETS if (x, y) in eaten and not p]) + 50 * len([1 for (x, y, p) in A.PELLETS if (x, y) in eaten and p])
            self.text(img, "SCORE", 130, 850, 20, GOLD, 700, tracking=8)
            self.text(img, f"{score:05d}", 130, 930, 80, GOLD2, 600)
        else:
            t = f - bar_start(13)
            i = 40 + t / SIX
            px, py, d = self.route_at(ROUTE, i)
            cam = self.cam(px, py, 70 * (1 + .03 * kp), ox=960, oy=540)
            self.maze(img, cam, dim=.9)
            self.pellets(img, cam, eaten=set(ROUTE[:int(i) + 1]), f=f)
            eat = [bar_start(13) + o for o in (BEAT, 2 * BEAT, 3 * BEAT, 4 * BEAT - 3)]
            for gi, g in enumerate(GH_ORDER):
                if f < eat[gi]:
                    gap = 2 + gi * 2.5
                    gj = i + gap * max(0.0, 1 - (t / (eat[gi] - bar_start(13) + .1))) + 1.0
                    gx, gy, gd = self.route_at(ROUTE, gj)
                    sx, sy = cam(gx, gy)
                    self.ghost(img, g, float(sx) / self.u, float(sy) / self.u, 74, look=self.look(gd), state="fright" if t < 40 else ("flash" if (f // 3) % 2 == 0 else "fright"))
                else:
                    age = f - eat[gi]
                    if age < 20:
                        self.text(img, SCORE_WORDS[gi], 960 + (gi - 1.5) * 330, 300 + age * -3, 120, np.array([.5, .95, .95]), 800, "center", alpha=1 - age / 20)
            sx, sy = cam(px, py)
            self.pac(img, 960, 540, 32, math.atan2(d[1], d[0]) if d != (0, 0) else 0, .15 + .85 * abs(math.sin(i * math.pi)))
            self.text(img, "GHOST CHAIN", 960, 130, 26, GOLD, 600, "center", tracking=12, alpha=ease(t / 8))
            if t >= 4 * BEAT - 3:
                tt = t - (4 * BEAT - 3)
                self.text(img, "12 000", 960, 560, int(240 * (1 + .1 * math.sin(tt))), GOLD2, 800, "center", alpha=eo5(tt / 4))
                self.text(img, "ALL FOUR GHOSTS, ALL FOUR TIMES", 960, 660, 28, IVORY, 600, "center", tracking=8, alpha=ease((tt - 3) / 5))
        fl = max(0.0, 1 - (f - bar_start(13)) / 5) * .3 if f >= bar_start(13) else max(0.0, 1 - (f - bar_start(12)) / 5) * .25
        return self.finish(img, flash=fl, zoom=1 + .008 * kp)

    # ---- bars 14-16: kinetic peak, then a zoom into the ghost house
    def s_peak(self, f):
        img = self.new()
        kp = pulse(K, f, 3)
        mp = pulse(M, f, 3)
        t = f - bar_start(14)
        bar_i = t // BAR
        tb = t % BAR
        views = [(14, 15.5, 34, 0), (6, 4, 90, 0), (21, 26, 80, 90), (14, 15.5, 58, 180), (9, 20, 100, 270), (22, 8, 70, 45)]
        if bar_i == 0:
            vi = (tb // BEAT)
        else:
            vi = 2 + ((t // (BEAT // 2)) % 4)
        vi = int(vi) % len(views)
        cx, cy, z, rot = views[vi]
        if bar_i < 2:
            i = 10 + t / SIX
            rt = LOOP2 if bar_i == 0 else ROUTE
            px, py, d = self.route_at(rt, i % (len(rt) - 4))
            if vi in (1, 4):
                cx, cy = px, py
            cam = self.cam(cx, cy, z, rot=rot, ox=960, oy=540)
            self.maze(img, cam, dim=1.0, flash=.25 * pulse(K, f, 2))
            self.pellets(img, cam, eaten=set(rt[:int(i % (len(rt) - 4)) + 1]), f=f)
            for gi, g in enumerate(GH_ORDER):
                gx, gy, gd = self.route_at(rt, (i % (len(rt) - 4)) - 4 - gi * 3)
                sx, sy = cam(gx, gy)
                self.ghost(img, g, float(sx) / self.u, float(sy) / self.u, z * 1.05, look=self.look(gd), bob=math.sin(f * .7 + gi) * 3)
            sx, sy = cam(px, py)
            self.pac(img, float(sx) / self.u, float(sy) / self.u, z * .46, math.atan2(d[1], d[0]) - math.radians(rot) * 0 if d != (0, 0) else 0, .15 + .85 * abs(math.sin(i * math.pi)))
            words = ["NO BACKEND", "NO ACCOUNT", "ONE THUMB", "256 ROUNDS"] if bar_i == 0 else ["ARCADE GHOST AI", "GOLD LINE", "REAL MAZE", "REAL RULES", "ONE BOARD", "ANY PHONE", "STATIC SITE", "PLAY NOW"]
            w = words[int(tb // BEAT) % 4] if bar_i == 0 else words[int(tb // (BEAT // 2)) % 8]
            slot = (tb % BEAT) if bar_i == 0 else (tb % (BEAT // 2))
            a = eo5(slot / 3)
            self.text(img, w, 960, 560, 190 if bar_i == 0 else 150, IVORY if int(tb // (BEAT // 2 if bar_i else BEAT)) % 2 == 0 else GOLD2, 800, "center", alpha=a * .96, italic=int(tb // (BEAT // 2 if bar_i else BEAT)) % 2 == 1)
        else:
            # bar 16: into the ghost house, snare fill, flash into the lockup
            tt = t - 2 * BAR
            z = 34 * math.exp(ease(tt / BAR) * 3.0)
            cam = self.cam(14, 14.5, z, rot=ease(tt / BAR) * 90, ox=960, oy=540)
            self.maze(img, cam, dim=1.0, flash=.45 * pulse(M, f, 2))
            self.pellets(img, cam, f=f)
            for gi, g in enumerate(GH_ORDER):
                sx, sy = cam(12.0 + gi * 1.35 + .6, 14.3)
                self.ghost(img, g, float(sx) / self.u, float(sy) / self.u, z * 1.1, look=(1, 0), bob=math.sin(f * .7 + gi) * 3)
            sx, sy = cam(14.0, 11.5)
            self.pac(img, float(sx) / self.u, float(sy) / self.u, z * .46, math.pi / 2, .5)
            if tt > BAR * .4:
                self.text(img, "READY?", 960, 560, 220, GOLD2, 800, "center", alpha=eo5((tt - BAR * .4) / 6) * (1 - ease((tt - BAR * .92) / 3)))
        kfl = .2 * kp
        if f == bar_start(17) - 3:
            kfl = .5
        elif f > bar_start(17) - 3:
            kfl = .12
        return self.finish(img, flash=kfl, zoom=1 + .02 * kp, ca=2 + 4 * mp, shake=(math.sin(f * 2.9) * 5 * kp, math.cos(f * 2.1) * 4 * kp))

    # ---- bar 17: the lockup (the banner, in motion)
    def s_lockup(self, f):
        t = f - bar_start(17)
        img = self.new()
        kp = pulse(K, f, 5)
        cam = self.cam(14, 15.5, 33.5, ox=1580, oy=540)
        self.maze(img, cam, dim=1.0, flash=max(0.0, 1 - t / 6) * .8)
        self.pellets(img, cam, f=f)
        # ghosts + Pac in a row on the banner's corridor
        y = 5.5
        for i, g in enumerate(GH_ORDER):
            tt = t - 3 - i * 2
            p = eo5(tt / 8)
            sx, sy = cam(3.3 + i * 2.15 - (1 - p) * 3, y)
            self.ghost(img, g, float(sx) / self.u, float(sy) / self.u, 70, look=(1, 0), alpha=p, bob=math.sin(f * .5 + i) * 2)
        sx, sy = cam(3.3 + 4 * 2.15, y)
        self.pac(img, float(sx) / self.u, float(sy) / self.u, 30, 0, .15 + .85 * abs(math.sin(f * .5)), alpha=ease((t - 8) / 6))
        self.text(img, "MOBILE FIRST PAC-MAN", 130, 320, 26, GOLD, 700, tracking=9, alpha=ease(t / 6))
        sc = 1 + .02 * kp
        self.text(img, "Aurum", 124, 520, int(190 * sc), IVORY, 600, alpha=eo5((t - 1) / 6))
        wA = self.text_w("Aurum ", int(190 * sc), 600)
        self.text(img, "Maze", 124 + wA, 520, int(190 * sc), GOLD2, 500, italic=True, alpha=eo5((t - 3) / 6))
        L = 330 * eo(ease((t - 5) / 10))
        cv2.line(img, (int(130 * self.u), int(560 * self.u)), (int((130 + L) * self.u), int(560 * self.u)), tuple(float(c) for c in GOLD), max(2, int(3 * self.u)), cv2.LINE_AA)
        self.text(img, "The 1980 arcade maze, redrawn in gold line.", 130, 635, 38, IVORY, 400, alpha=.9 * ease((t - 8) / 8))
        self.text(img, "Built for one thumb. No backend, no account.", 130, 690, 38, IVORY, 400, alpha=.55 * ease((t - 11) / 8))
        pills = [("swipe", "Swipe to steer"), ("ghost", "Arcade ghost AI"), ("maze", "256 rounds")]
        x = 130
        for j, (ic, lab) in enumerate(pills):
            a = ease((t - 14 - j * 3) / 7)
            w = 56 + self.text_w(lab, 26, 600) + 22
            self.round_rect(img, x, 760, x + w, 826, 14, fill=(.06, .055, .04), edge=(.94, .84, .59), ea=.2 * a, fa=.8 * a)
            m = A.icon_mask(ic, 64)
            s = int(30 * self.u)
            mm = cv2.resize(m, (s, s), interpolation=cv2.INTER_AREA)
            y0, x0 = int(778 * self.u), int((x + 16) * self.u)
            roi = img[y0:y0 + s, x0:x0 + s]
            roi[:] = roi * (1 - mm[..., None] * a) + GOLD * mm[..., None] * a
            self.text(img, lab, x + 56, 802, 26, IVORY, 600, alpha=a * .9)
            x += w + 18
        fade = 1.0 - ease((t - (BAR - 9)) / 9)
        return self.finish(img, zoom=1 + .006 * kp, fade=fade, flash=max(0.0, 1 - t / 7) * .85, ca=3 * max(0.0, 1 - t / 7))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--sheet")
    ap.add_argument("--out", default="sheet.png")
    ap.add_argument("--save")
    ap.add_argument("--frames")
    ap.add_argument("--crf", type=int, default=16)
    a = ap.parse_args()
    fm = Film(a.width)
    if a.sheet:
        fr = [int(x) for x in a.sheet.split(",")]
        ims = [cv2.resize(fm.frame(f), (480, 270)) for f in fr]
        cols = 4
        rows = (len(ims) + cols - 1) // cols
        sh = np.zeros((rows * 270, cols * 480, 3), np.uint8)
        for k, im in enumerate(ims):
            sh[(k // cols) * 270:(k // cols + 1) * 270, (k % cols) * 480:(k % cols + 1) * 480] = im
        cv2.imwrite(a.out, sh[..., ::-1])
        return
    f0, f1 = (0, NF) if not a.frames else [int(x) for x in a.frames.split(":")]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{fm.W}x{fm.H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf), "-pix_fmt", "yuv420p", a.save]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(f0, f1):
        p.stdin.write(fm.frame(f).tobytes())
        if (f - f0) % 25 == 0:
            print(f"frame {f}/{f1} {time.time() - t0:.0f}s", flush=True)
    p.stdin.close()
    p.wait()


if __name__ == "__main__":
    main()
