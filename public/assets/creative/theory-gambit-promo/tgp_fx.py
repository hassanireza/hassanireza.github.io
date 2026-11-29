"""THEORY GAMBIT psy promo - psychedelic image tools, all monochrome in the brand's Abyssal Liturgy ramp.

Kaleidoscope folds, feedback tunnels, moire ring fields, sacred-geometry mandalas, pitch-driven spirographs,
a scrolling note river, plus per-frame spectrum analysis of the rendered score so the picture can breathe with
the actual sound (bass energy, highs, a 48 band spectrum) on top of the event clock.
"""
import cv2
import numpy as np
from scipy.io import wavfile

import tg_core as c
from tg_core import G

TAU = 2 * np.pi


# ------------------------------------------------------------------ audio analysis
class AudioFeat:
    def __init__(self, wav, nframes, fps=30, bands=48):
        sr, x = wavfile.read(wav)
        x = x.astype(np.float32).mean(1) / 32768.0
        self.sr = sr
        win = 2048
        h = np.hanning(win).astype(np.float32)
        edges = np.geomspace(40, 12000, bands + 1)
        fr = np.fft.rfftfreq(win, 1 / sr)
        bi = [(np.searchsorted(fr, edges[k]), max(np.searchsorted(fr, edges[k + 1]), np.searchsorted(fr, edges[k]) + 1)) for k in range(bands)]
        spec = np.zeros((nframes, bands), np.float32)
        rms = np.zeros(nframes, np.float32)
        for i in range(nframes):
            c0 = int((i + .5) / fps * sr) - win // 2
            seg = np.zeros(win, np.float32)
            a, b = max(0, c0), min(len(x), c0 + win)
            if b > a:
                seg[a - c0:b - c0] = x[a:b]
            rms[i] = np.sqrt((seg ** 2).mean())
            m = np.abs(np.fft.rfft(seg * h))
            spec[i] = [m[p:q].mean() for p, q in bi]
        spec = np.log1p(spec * 30)
        spec /= np.percentile(spec, 99.5, axis=0, keepdims=True) + 1e-6
        self.spec = np.clip(spec, 0, 1.2)
        self.rms = np.clip(rms / (np.percentile(rms, 99) + 1e-6), 0, 1.2)
        self.low = np.clip(self.spec[:, :8].mean(1), 0, 1.2)
        self.mid = np.clip(self.spec[:, 12:30].mean(1), 0, 1.2)
        self.high = np.clip(self.spec[:, 32:].mean(1), 0, 1.2)

    def at(self, i):
        i = int(np.clip(i, 0, len(self.rms) - 1))
        return dict(spec=self.spec[i], rms=float(self.rms[i]), low=float(self.low[i]), mid=float(self.mid[i]), high=float(self.high[i]))


# ------------------------------------------------------------------ kaleidoscope + feedback
class Kaleido:
    """N-fold mirror fold about the frame centre. Coordinate maps are built at half res and upsampled."""

    def __init__(self, q=2):
        self.q = q
        H, W = G.H // q, G.W // q
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.cx, self.cy = W / 2, H / 2
        dx, dy = xx - self.cx, yy - self.cy
        self.r = np.hypot(dx, dy)
        self.th = np.arctan2(dy, dx)

    def apply(self, img, n=8, rot=0.0, zoom=1.0, spin=0.0, mix=1.0):
        if mix <= 0.01:
            return img
        seg = np.pi / n
        a = np.mod(self.th - rot, 2 * seg)
        a = np.where(a > seg, 2 * seg - a, a) + rot + spin
        sx = self.cx + self.r * np.cos(a) / zoom
        sy = self.cy + self.r * np.sin(a) / zoom
        mx = cv2.resize(sx * self.q, (G.W, G.H), interpolation=cv2.INTER_LINEAR)
        my = cv2.resize(sy * self.q, (G.W, G.H), interpolation=cv2.INTER_LINEAR)
        k = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        if mix >= .99:
            return k
        return cv2.addWeighted(img, 1 - mix, k, mix, 0)


class Trail:
    """video-feedback tunnel: previous frame zoomed/rotated/decayed, max-merged under the new one."""

    def __init__(self):
        self.prev = None

    def reset(self):
        self.prev = None

    def apply(self, L, decay=.9, zoom=1.02, rot=0.0, shift=(0.0, 0.0)):
        if self.prev is not None and decay > 0:
            M = cv2.getRotationMatrix2D((G.W / 2, G.H / 2), rot, zoom)
            M[0, 2] += shift[0] * G.u
            M[1, 2] += shift[1] * G.u
            w = cv2.warpAffine(self.prev, M, (G.W, G.H), flags=cv2.INTER_LINEAR)
            L = np.maximum(L, cv2.convertScaleAbs(w, alpha=decay))
        self.prev = L.copy()
        return L


# ------------------------------------------------------------------ line work
def moire(cv, t, v=60, spacing=15.0, sep=120.0, rot=0.0, cx=960.0, cy=540.0, rmax=1250.0, th=1.0):
    """two concentric ring fields drifting against each other: interference fringes."""
    a = np.deg2rad(rot)
    for sgn in (-1, 1):
        ox, oy = cx + sgn * sep * np.cos(a), cy + sgn * sep * np.sin(a)
        r = (t * 12 * sgn) % spacing
        while r < rmax:
            cv.ring((ox, oy), r, v, th)
            r += spacing


def rays(cv, cx, cy, n=96, rot=0.0, v=60, r0=60.0, r1=1300.0, skip=1):
    for j in range(0, n, skip):
        a = rot + j * TAU / n
        cv.line((cx + r0 * np.cos(a), cy + r0 * np.sin(a)), (cx + r1 * np.cos(a), cy + r1 * np.sin(a)), v, 1)


def mandala(cv, cx, cy, r, n=8, rot=0.0, v=200, layers=5, pulse=0.0, th=1.4):
    """nested n-gons and petal circles: flower of life / yantra in the brand's triangle-and-ring grammar."""
    for L in range(layers):
        rr = r * (1 - L * .17) * (1 + pulse * .06 * (L % 2 or -1))
        ro = rot * (1 if L % 2 == 0 else -1) + L * np.pi / n
        pts = [(cx + rr * np.cos(ro + k * TAU / n), cy + rr * np.sin(ro + k * TAU / n)) for k in range(n)]
        cv.poly(pts, v * (1 - L * .12), th, True)
        for k in range(n):
            p = pts[k]
            cv.ring(p, rr * .34, v * (.5 - L * .06), 1.0)
        cv.ring((cx, cy), rr, v * .55 * (1 - L * .1), 1.0)
    for k in range(n):
        q = pts[k]
        cv.line((cx, cy), q, v * .3, 1)


def spiro(cv, cx, cy, R, k, phase=0.0, v=220, pts=520, thick=1.6, head=True, ratio=1.0):
    """pitch-driven Lissajous rose: k = lobes (float morphs smoothly), phase advances with time."""
    th = np.linspace(0, TAU, pts)
    x = np.sin(k * th + phase)
    y = np.sin((k + ratio) * th)
    P = np.stack([cx + R * x, cy + R * .78 * y], 1)
    n = len(P)
    for j in range(0, n - 1, 3):
        f = (j / n) ** .6
        cv.line(P[j], P[min(j + 3, n - 1)], v * (.15 + .85 * f), thick if j > n * .7 else 1.0)
    if head:
        cv.disc(P[-1], 4.5, 255)
    return P


def note_river(cv, notes, name, t, x0, x1, y0, y1, lo, hi, span=2.4, v=230):
    """notes scroll left into a 'now' line on the right: height = pitch."""
    T, S, M = notes.window(name, t, span)
    cv.line((x1, y0 - 8), (x1, y1 + 8), v * .5, 1)
    for k in range(5):
        yy = y1 - (y1 - y0) * k / 4
        cv.line((x0, yy), (x1, yy), v * .1, 1)
    pts = []
    for te, s, m in zip(T, S, M):
        age = t - te
        x = x1 - age / span * (x1 - x0)
        y = y1 - np.clip((m - lo) / (hi - lo), 0, 1) * (y1 - y0)
        fade = 1 - age / span
        pts.append((x, y))
        cv.disc((x, y), 3 + 5 * s * np.exp(-age / .25), v * fade)
    for a, b in zip(pts[:-1], pts[1:]):
        cv.line(a, b, v * .3, 1)


def spectrum_ring(cv, spec, cx, cy, r0, r1, v=200, rot=0.0, mirror=True):
    n = len(spec)
    for j in range(n):
        for sgn in ((1, -1) if mirror else (1,)):
            a = rot + sgn * (j + .5) / n * np.pi
            L = r0 + (r1 - r0) * float(spec[j]) ** 1.3
            cv.line((cx + r0 * np.cos(a), cy + r0 * np.sin(a)), (cx + L * np.cos(a), cy + L * np.sin(a)), v * (.35 + .65 * float(spec[j])), 2.0)


def spectrum_bars(cv, spec, x0, x1, y, h, v=200, mirror=True):
    n = len(spec)
    w = (x1 - x0) / n
    for j in range(n):
        hh = h * float(spec[j]) ** 1.2
        xx = x0 + (j + .5) * w
        cv.line((xx, y), (xx, y - hh), v * (.3 + .7 * float(spec[j])), max(1, w * .45))
        if mirror:
            cv.line((xx, y), (xx, y + hh * .35), v * .25, max(1, w * .45))


# ------------------------------------------------------------------ extra point-cloud shapes
def _pack(parts, n, rng):
    pts = np.concatenate(parts, 0).astype(np.float32)
    idx = rng.integers(0, len(pts), n)
    return pts[idx] + rng.standard_normal((n, 3)).astype(np.float32) * 2.0


def sh_mandala(n, rng, petals=8, R=420.0):
    parts = []
    for L in range(6):
        rr = R * (1 - L * .15)
        for k in range(petals):
            a = k * TAU / petals + L * np.pi / petals
            cc = np.array([rr * .55 * np.cos(a), rr * .55 * np.sin(a)])
            t = rng.random(900) * TAU
            parts.append(np.stack([cc[0] + rr * .45 * np.cos(t), cc[1] + rr * .45 * np.sin(t), np.full(900, (L - 3) * 40.0)], 1))
    return _pack(parts, n, rng)


def sh_flower(n, rng, R=150.0):
    parts = []
    cs = [(0, 0)] + [(R * np.cos(k * TAU / 6), R * np.sin(k * TAU / 6)) for k in range(6)] + [(2 * R * np.cos(k * TAU / 6), 2 * R * np.sin(k * TAU / 6)) for k in range(6)]
    for (x, y) in cs:
        t = rng.random(1400) * TAU
        parts.append(np.stack([x + R * np.cos(t), y + R * np.sin(t), rng.standard_normal(1400) * 6], 1))
    return _pack(parts, n, rng)


def sh_tunnel(n, rng, rings=22, R=520.0):
    parts = []
    for k in range(rings):
        z = (k - rings / 2) * 120.0
        r = R * (.55 + .45 * np.cos(k * .5))
        t = rng.random(1200) * TAU
        parts.append(np.stack([r * np.cos(t), r * np.sin(t) * .7, np.full(1200, z)], 1))
    return _pack(parts, n, rng)


def sh_vortex(n, rng):
    t = rng.random(n) * 14 * np.pi
    r = 40 + 38 * t
    return (np.stack([r * np.cos(t), r * np.sin(t) * .8, (t - 7 * np.pi) * 24], 1) + rng.standard_normal((n, 3)) * 5).astype(np.float32)


EXTRA = {"mandala": sh_mandala, "flower": sh_flower, "tunnel": sh_tunnel, "vortex": sh_vortex}
