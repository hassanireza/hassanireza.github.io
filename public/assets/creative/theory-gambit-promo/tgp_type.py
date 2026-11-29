"""THEORY GAMBIT psy promo - kinetic type engine.

Every letter is its own sprite with its own weight, scale, rotation, offset, blur and alpha, so a word can be
played like an instrument: a note's pitch picks which letters pop (`kb_pop`), a bass note swells the weight of
the letters under it, a gate step flickers them, a vortex pulls them into the centre. Fonts are the brand's:
Cormorant Garamond (italic display), Jost, JetBrains Mono. Variable weight is quantised to five stops so the
glyph cache stays small.
"""
import cv2
import numpy as np

import tg_core as c
from tg_core import G, blit

TAU = 2 * np.pi
WSTOPS = (300, 400, 500, 600, 700)
_glyphs = {}


def snap(w):
    return int(min(WSTOPS, key=lambda s: abs(s - w)))


def glyph(kind, ch, size, wght):
    """(mask, ox, oy): uint8 mask and its top-left relative to the pen origin on the baseline, device px."""
    key = (kind, ch, int(size), snap(wght), G.W)
    if key not in _glyphs:
        f = c.font(kind, size * G.u, snap(wght))
        l, t, r, b = f.getbbox(ch, anchor="ls")
        pad = 3
        im = c.Image.new("L", (max(2, r - l + 2 * pad), max(2, b - t + 2 * pad)), 0)
        c.ImageDraw.Draw(im).text((-l + pad, -t + pad), ch, font=f, fill=255, anchor="ls")
        _glyphs[key] = (np.asarray(im, np.uint8), l - pad, t - pad)
    return _glyphs[key]


class Line:
    """A laid-out string. Positions are in design px, relative to the pen start."""

    def __init__(self, text, kind="serif", size=200, wght=400, tr=0.0):
        self.text, self.kind, self.size, self.wght, self.tr = text, kind, size, wght, tr
        f = c.font(kind, size * G.u, wght)
        self.x = np.array([f.getlength(text[:i]) / G.u + tr * i for i in range(len(text))])
        self.adv = np.array([f.getlength(ch) / G.u for ch in text])
        self.width = f.getlength(text) / G.u + tr * max(0, len(text) - 1)
        self.n = len(text)
        self.vis = np.array([ch.strip() != "" for ch in text])        # visible glyph mask
        self.idx = np.cumsum(self.vis) - 1                              # index among visible glyphs

    def origin(self, x, align):
        return x - (self.width / 2 if align == "center" else self.width if align == "right" else 0.0)

    def centers(self, x, y, align="left"):
        """design-px centre of each glyph (x) and a baseline-relative mid height (y)."""
        x0 = self.origin(x, align)
        return x0 + self.x + self.adv / 2, np.full(self.n, y - self.size * .3)


def _arr(v, n, d):
    if v is None:
        return np.full(n, d, np.float32)
    a = np.asarray(v, np.float32)
    return np.full(n, float(a), np.float32) if a.ndim == 0 else a


def put_mask(img, m, cx, cy, sx=1.0, sy=1.0, rot=0.0, alpha=1.0, blur=0.0, stroke=0):
    """draw mask m centred at device (cx, cy) with scale/rotation; max-composite into img."""
    if alpha <= 0.003:
        return
    h, w = m.shape
    if stroke:
        k = max(1, int(stroke * G.u))
        m = cv2.subtract(m, cv2.erode(m, np.ones((2 * k + 1, 2 * k + 1), np.uint8)))
    if blur > 0.5:
        k = int(blur * G.u)
        m = cv2.copyMakeBorder(m, 0, 0, k, k, cv2.BORDER_CONSTANT, value=0)
        m = cv2.blur(m, (max(2, k), 1))
        h, w = m.shape
    if abs(sx - 1) < 1e-3 and abs(sy - 1) < 1e-3 and abs(rot) < 1e-3:
        blit(img, m, cx - w / 2, cy - h / 2, alpha)
        return
    a = np.deg2rad(rot)
    ca, sa = np.cos(a), np.sin(a)
    R = int(np.hypot(w * sx, h * sy)) + 6
    A = np.array([[sx * ca, sy * sa], [-sx * sa, sy * ca]], np.float32)
    off = np.array([R / 2, R / 2], np.float32) - A @ np.array([w / 2, h / 2], np.float32)
    M = np.concatenate([A, off[:, None]], 1)
    buf = cv2.warpAffine(m, M, (R, R), flags=cv2.INTER_LINEAR)
    blit(img, buf, cx - R / 2, cy - R / 2, alpha)


def put(cv, line, x, y, align="left", dx=None, dy=None, sx=None, sy=None, rot=None, a=None, wg=None, blur=None,
        layer="L", stroke=0, only=None):
    """draw every glyph of `line` with the baseline at y. All per-letter args are scalars or arrays of len(text)."""
    n, u = line.n, G.u
    dx, dy, sx, sy, rot = _arr(dx, n, 0), _arr(dy, n, 0), _arr(sx, n, 1), _arr(sy, n, 1), _arr(rot, n, 0)
    a, wg, blur = _arr(a, n, 1), _arr(wg, n, line.wght), _arr(blur, n, 0)
    x0 = line.origin(x, align)
    img = cv.L if layer == "L" else cv.A
    for i, ch in enumerate(line.text):
        if not line.vis[i] or a[i] <= 0.003 or (only is not None and not only[i]):
            continue
        m, ox, oy = glyph(line.kind, ch, line.size, wg[i])
        cx = (x0 + line.x[i] + dx[i]) * u + ox + m.shape[1] / 2
        cy = (y + dy[i]) * u + oy + m.shape[0] / 2
        put_mask(img, m, cx, cy, sx[i], sy[i], rot[i], float(a[i]), float(blur[i]), stroke)


def put_ring(cv, line, cx, cy, radius, ang0, dr=None, a=None, wg=None, sx=None, sy=None, layer="L", flip=False, stroke=0):
    """lay the line along a circle (radius may be an array: a spiral). ang0 in degrees for the first glyph."""
    n, u = line.n, G.u
    radius = _arr(radius, n, radius if np.isscalar(radius) else 0)
    dr, a, wg = _arr(dr, n, 0), _arr(a, n, 1), _arr(wg, n, line.wght)
    sx, sy = _arr(sx, n, 1), _arr(sy, n, 1)
    img = cv.L if layer == "L" else cv.A
    ang = np.deg2rad(ang0) + (line.x + line.adv / 2) / np.maximum(radius, 1) * (-1 if flip else 1)
    for i, ch in enumerate(line.text):
        if not line.vis[i] or a[i] <= .003:
            continue
        m, ox, oy = glyph(line.kind, ch, line.size, wg[i])
        r = radius[i] + dr[i]
        px, py = cx + r * np.cos(ang[i]), cy + r * np.sin(ang[i])
        rot = np.rad2deg(ang[i]) + (-90 if flip else 90)
        # sprite is centred on its ink box; shift the ink centre to the circle
        gcx = ox + m.shape[1] / 2
        gcy = oy + m.shape[0] / 2
        put_mask(img, m, px * u, py * u + 0 * gcy, sx[i], sy[i], -rot + 180 if flip else -rot, float(a[i]), 0, stroke)


def compose(line, **kw):
    """render a line into a standalone full-frame buffer (for slit scans and mirrors)."""
    class T:
        pass
    t = T()
    t.L = np.zeros((G.H, G.W), np.uint8)
    t.A = np.zeros((G.H, G.W), np.uint8)
    put(t, line, kw.pop("x", 960), kw.pop("y", 600), kw.pop("align", "center"), **kw)
    return t.L


def slit_blit(cv, buf, y0, y1, strips, shift, alpha=1.0, layer="L"):
    """copy rows y0..y1 of a composed buffer in `strips` horizontal bands, band i shifted by shift(i) px (design)."""
    img = cv.L if layer == "L" else cv.A
    H = int((y1 - y0) * G.u)
    r0 = int(y0 * G.u)
    bh = max(1, H // strips)
    for i in range(strips):
        a, b = r0 + i * bh, min(r0 + (i + 1) * bh, G.H)
        if b <= a:
            continue
        seg = np.roll(buf[a:b], int(shift(i) * G.u), axis=1)
        if alpha < .999:
            seg = (seg.astype(np.float32) * alpha).astype(np.uint8)
        np.maximum(img[a:b], seg, out=img[a:b])


def mirror_blit(cv, buf, y_axis, alpha=.22, squash=.5, fade_h=260):
    """vertical reflection below y_axis (design px), fading with distance."""
    u = G.u
    ya = int(y_axis * u)
    hh = int(fade_h * u)
    src = buf[max(0, ya - int(hh / squash)):ya][::-1]
    if src.size == 0:
        return
    dst = cv2.resize(src, (G.W, max(1, int(src.shape[0] * squash))), interpolation=cv2.INTER_AREA)
    h = min(dst.shape[0], G.H - ya)
    if h <= 0:
        return
    fade = np.linspace(1, 0, h, dtype=np.float32)[:, None] * alpha
    cv.L[ya:ya + h] = np.maximum(cv.L[ya:ya + h], (dst[:h].astype(np.float32) * fade).astype(np.uint8))


# ------------------------------------------------------------------ note-locked helpers
class Notes:
    """Pitched event lists from the score: times, strengths, midi."""

    def __init__(self, ev, names=("arp", "lead", "bell", "bass", "hey", "blip")):
        self.d = {}
        for k in names:
            L = ev[k]
            T = np.array([e[0] for e in L], np.float64)
            S = np.array([e[1] for e in L], np.float64)
            M = np.array([(e[2][0] if isinstance(e[2], tuple) else e[2]) for e in L], np.float64)
            self.d[k] = (T, S, M)

    def window(self, name, t, span):
        T, S, M = self.d[name]
        k1 = np.searchsorted(T, t + 1e-6, side="right")
        k0 = np.searchsorted(T, t - span, side="left")
        return T[k0:k1], S[k0:k1], M[k0:k1]

    def pop(self, name, t, n, lo, hi, decay=.18, sigma=1.2):
        """per-letter excitation: each note lands on the letter its pitch maps to (low = left, high = right)."""
        T, S, M = self.window(name, t, decay * 5)
        out = np.zeros(n)
        xs = np.arange(n)
        for te, s, m in zip(T, S, M):
            cpos = np.clip((m - lo) / (hi - lo), 0, 1) * (n - 1)
            out += s * np.exp(-(t - te) / decay) * np.exp(-((xs - cpos) ** 2) / (2 * sigma ** 2))
        return np.clip(out, 0, 1.4)

    def last(self, name, t):
        """(age seconds, midi, strength) of the latest note, or (99, 0, 0)."""
        T, S, M = self.d[name]
        k = np.searchsorted(T, t + 1e-6, side="right") - 1
        return (99.0, 0.0, 0.0) if k < 0 else (float(t - T[k]), float(M[k]), float(S[k]))

    def count(self, name, t):
        return int(np.searchsorted(self.d[name][0], t + 1e-6, side="right"))


NOTE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(m):
    m = int(round(m))
    return f"{NOTE[m % 12]}{m // 12 - 1}"
