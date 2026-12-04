"""mc_art: the Machine game's own SVG scenes (src/machine/art.tsx), redrawn in code.

assets/machine_art.json holds the markup that art.tsx renders for every department plus the app's icon paths, so the
video draws the same geometry as the game: line art, rivets, a hand wobble on the static layer, locked / now / done
looks, and every CSS animation of the app (a-spin, a-swing, a-ping ...) re-implemented here as a function of time.

Everything is drawn into a 2x supersampled scratch buffer (layers: L mono, A sage = lit, R amber = rust, C cover)
and then area-averaged down, so strokes keep sub-pixel weights at 720p.
"""
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import numpy as np
from svgelements import Arc, Close, Line, Move, Path as SPath

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "assets" / "machine_art.json").read_text(encoding="utf8"))
ICONS = DATA["icons"]
DEPTS = DATA["depts"]
DEPT_BY_ID = {d["id"]: d for d in DEPTS}

# luminance levels that map through the promo LUT (void -> deep -> ash -> silver -> bright -> bone)
V_ASH, V_SILVER, V_BRIGHT, V_BONE = 62, 140, 204, 255


# ------------------------------------------------------------------ css animation engine
def _bez(x1, y1, x2, y2):
    def f(t):
        lo, hi = 0.0, 1.0
        for _ in range(18):
            m = (lo + hi) / 2
            xm = 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m * m * x2 + m ** 3
            if xm < t:
                lo = m
            else:
                hi = m
        m = (lo + hi) / 2
        return 3 * (1 - m) ** 2 * m * y1 + 3 * (1 - m) * m * m * y2 + m ** 3
    return f


TIMING = {
    "linear": lambda x: x,
    "ease-in-out": _bez(.42, 0, .58, 1),
    "ease-out": _bez(0, 0, .58, 1),
    "ease-in": _bez(.42, 0, 1, 1),
    "strike": _bez(.6, 0, .9, .4),
    "steps2": lambda x: math.floor(x * 2) / 2.0,
    "steps1": lambda x: 0.0,
}

# name: ({prop: [(pct, value)...]}, timing, alternate)
ANIM = {
    "a-spin": ({"rot": [(0, 0), (1, 360)]}, "linear", False),
    "a-spinr": ({"rot": [(0, 0), (1, -360)]}, "linear", False),
    "a-flick": ({"sy": [(0, .82), (1, 1.1)], "sx": [(0, 1), (1, 1.08)], "op": [(0, .7), (1, 1)]}, "ease-in-out", True),
    "a-rise": ({"ty": [(0, 0), (1, -34)], "sx": [(0, .7), (1, 1.5)], "sy": [(0, .7), (1, 1.5)], "op": [(0, 0), (.15, .9), (1, 0)]}, "ease-out", False),
    "a-rise-in": ({"ty": [(0, 0), (1, 60)], "op": [(0, 1), (1, 0)]}, "ease-in", False),
    "a-blink": ({"op": [(0, .15), (.5, 1), (1, .15)]}, "steps2", False),
    "a-swing": ({"rot": [(0, -22), (1, 22)]}, "ease-in-out", True),
    "a-wobble": ({"rot": [(0, -30), (.3, 25), (.6, -8), (1, -30)]}, "ease-in-out", False),
    "a-slide": ({"tx": [(0, -6), (1, 8)]}, "ease-in-out", True),
    "a-slide-wide": ({"tx": [(0, -4), (1, 82)]}, "ease-in-out", True),
    "a-bob": ({"ty": [(0, -4), (1, 6)]}, "ease-in-out", True),
    "a-dash": ({"dash": [(0, 0), (1, -16)]}, "linear", False),
    "a-ping": ({"sx": [(0, .3), (1, 1.5)], "sy": [(0, .3), (1, 1.5)], "op": [(0, .9), (1, 0)]}, "ease-out", False),
    "a-pulse": ({"sx": [(0, 1), (.5, 1.9), (1, 1)], "sy": [(0, 1), (.5, 1.9), (1, 1)], "op": [(0, .8), (.5, .3), (1, .8)]}, "ease-in-out", False),
    "a-strike": ({"rot": [(0, -40), (1, 18)]}, "strike", True),
    "a-cross": ({"tx": [(0, 0), (1, 240)], "op": [(0, 0), (.08, .8), (.92, .8), (1, 0)]}, "linear", False),
    "a-stamp": ({"ty": [(0, 0), (.45, 20), (.55, 20), (1, 0)]}, "ease-in-out", False),
    "a-flap": ({"rot": [(0, 0), (1, -40)]}, "ease-in-out", True),
    "a-flip": ({"rot": [(0, -30), (1, 30)]}, "ease-in-out", True),
    "a-gate": ({"rot": [(0, 0), (1, -70)]}, "ease-in-out", True),
    "a-jump": ({"tx": [(0, -22), (.25, 12), (.5, -8), (.75, 20), (1, 0)]}, "steps1", False),
    "a-lure": ({"sx": [(0, .85), (.5, 1.25), (1, .85)], "sy": [(0, .85), (.5, 1.25), (1, .85)], "op": [(0, .5), (.5, 1), (1, .5)]}, "ease-in-out", False),
}


def anim_values(name, t, dur, delay):
    """CSS animation sampled at time t (seconds since the part came online). Before the delay: base state."""
    spec = ANIM.get(name)
    if spec is None or t < delay:
        return {}
    props, timing, alt = spec
    x = (t - delay) / max(dur, 1e-3)
    it = int(math.floor(x))
    ph = x - it
    if alt and it % 2 == 1:
        ph = 1 - ph
    out = {}
    tf = TIMING[timing]
    for p, ks in props.items():
        for a, b in zip(ks[:-1], ks[1:]):
            if ph <= b[0] + 1e-9:
                span = max(b[0] - a[0], 1e-9)
                q = tf((ph - a[0]) / span)
                out[p] = a[1] + (b[1] - a[1]) * q
                break
        else:
            out[p] = ks[-1][1]
    return out


def mat(tx=0.0, ty=0.0, rot=0.0, sx=1.0, sy=1.0, ox=0.0, oy=0.0):
    """T(o) . Translate . Rotate . Scale . T(-o), 3x3 affine (row vectors are NOT used: M @ [x,y,1])."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    RS = np.array([[c * sx, -s * sy, 0], [s * sx, c * sy, 0], [0, 0, 1]], np.float64)
    To = np.array([[1, 0, ox], [0, 1, oy], [0, 0, 1]], np.float64)
    Tn = np.array([[1, 0, -ox], [0, 1, -oy], [0, 0, 1]], np.float64)
    Tr = np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], np.float64)
    return To @ Tr @ RS @ Tn


def parse_transform(s):
    M = np.eye(3)
    for name, args in re.findall(r"(\w+)\(([^)]*)\)", s or ""):
        a = [float(v) for v in re.split(r"[ ,]+", args.strip()) if v]
        if name == "translate":
            M = M @ mat(a[0], a[1] if len(a) > 1 else 0)
        elif name == "scale":
            M = M @ mat(sx=a[0], sy=a[1] if len(a) > 1 else a[0])
        elif name == "rotate":
            M = M @ (mat(rot=a[0], ox=a[1], oy=a[2]) if len(a) == 3 else mat(rot=a[0]))
    return M


# ------------------------------------------------------------------ geometry
def _arc_pts(cx, cy, rx, ry, n):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


def _rect_pts(x, y, w, h, rx):
    if rx <= 0.01:
        return np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], np.float64)
    rx = min(rx, w / 2, h / 2)
    k = 7
    out = []
    for (cx, cy, a0) in ((x + w - rx, y + rx, -90), (x + w - rx, y + h - rx, 0), (x + rx, y + h - rx, 90), (x + rx, y + rx, 180)):
        a = np.radians(np.linspace(a0, a0 + 90, k))
        out.append(np.stack([cx + rx * np.cos(a), cy + rx * np.sin(a)], 1))
    return np.concatenate(out, 0)


def _path_polys(d):
    subs, cur, closed = [], [], False
    for seg in SPath(d):
        if isinstance(seg, Move):
            if len(cur) > 1:
                subs.append((np.array(cur, np.float64), closed))
            cur, closed = [(seg.end.x, seg.end.y)], False
        elif isinstance(seg, Close):
            closed = True
        elif isinstance(seg, Line):
            if not cur:
                cur = [(seg.start.x, seg.start.y)]
            cur.append((seg.end.x, seg.end.y))
        else:
            n = 16 if not isinstance(seg, Arc) else 28
            ts = np.linspace(0, 1, n)[1:]
            pts = seg.npoint(ts)
            if not cur:
                cur = [(seg.start.x, seg.start.y)]
            cur.extend((float(p[0]), float(p[1])) for p in pts)
    if len(cur) > 1:
        subs.append((np.array(cur, np.float64), closed))
    return subs


def _subdivide(P, closed, step=3.0):
    if len(P) < 2:
        return P
    Q = P if not closed else np.concatenate([P, P[:1]], 0)
    out = [Q[0]]
    for a, b in zip(Q[:-1], Q[1:]):
        n = max(1, int(math.ceil(math.hypot(*(b - a)) / step)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * (k / n))
    out = np.array(out)
    return out[:-1] if closed else out


def _plen(P, closed):
    Q = P if not closed else np.concatenate([P, P[:1]], 0)
    return float(np.hypot(*(Q[1:] - Q[:-1]).T).sum())


class Node:
    __slots__ = ("tag", "cls", "style", "tf", "op", "kids", "polys", "fill", "dash", "anim", "dur", "delay", "origin", "rough", "length", "a0", "frame", "mv")

    def __init__(self):
        self.kids, self.polys, self.anim, self.length, self.a0 = [], [], None, 0.0, 0.0
        self.dash, self.rough, self.frame, self.mv = None, False, False, False


def _style(s):
    return dict(kv.split(":", 1) for kv in (s or "").split(";") if ":" in kv)


def build(el, rough=False, frame=False, mv=False):
    n = Node()
    n.tag = el.tag
    n.cls = set((el.get("class") or "").split())
    st = _style(el.get("style"))
    n.tf = parse_transform(el.get("transform"))
    n.op = float(el.get("opacity", 1))
    n.rough = rough or "rough" in n.cls
    n.frame = frame
    n.mv = mv or "mv" in n.cls
    n.anim = next((c for c in n.cls if c in ANIM), None)
    n.dur = float(st.get("animation-duration", "1s").rstrip("s"))
    n.delay = float(st.get("animation-delay", "0s").rstrip("s"))
    if "transform-origin" in st:
        a = st["transform-origin"].replace("px", "").split()
        n.origin = (float(a[0]), float(a[1]))
    else:
        n.origin = (0.0, 0.0)
    if el.get("stroke-dasharray"):
        n.dash = [float(v) for v in re.split(r"[ ,]+", el.get("stroke-dasharray").strip())]
    n.fill = "fi" in n.cls or "glow" in n.cls
    g = lambda k, d=0.0: float(el.get(k, d))
    polys = []
    if el.tag == "rect":
        polys = [(_rect_pts(g("x"), g("y"), g("width"), g("height"), g("rx")), True)]
    elif el.tag == "circle":
        r = g("r")
        polys = [(_arc_pts(g("cx"), g("cy"), r, r, 72 if r > 14 else 40), True)]
    elif el.tag == "ellipse":
        polys = [(_arc_pts(g("cx"), g("cy"), g("rx"), g("ry"), 72), True)]
    elif el.tag == "path":
        polys = _path_polys(el.get("d"))
    if n.rough and polys and n.dash is None:
        polys = [(_subdivide(P, c), c) for P, c in polys]
    n.polys = polys
    n.length = sum(_plen(P, c) for P, c in polys)
    for k in el:
        n.kids.append(build(k, n.rough, frame, n.mv))
    return n


class Scene:
    def __init__(self, svg):
        root = ET.fromstring(svg)
        self.frame, self.parts = [], []
        for ch in root:
            cls = set((ch.get("class") or "").split())
            if "frame" in cls:
                self.frame = [build(k, False, True) for k in ch]
            elif "part" in cls:
                self.parts.append([build(k) for k in ch if "hit" not in (k.get("class") or "")])
        self.np = len(self.parts)
        # draw-on bookkeeping: frame first, then parts
        order = []

        def walk(n):
            if n.polys:
                order.append(n)
            for k in n.kids:
                walk(k)
        for n in self.frame:
            walk(n)
        for p in self.parts:
            for n in p:
                walk(n)
        tot = sum(max(n.length, 1.0) for n in order) or 1.0
        a = 0.0
        for n in order:
            n.a0 = a / tot
            a += max(n.length, 1.0)
            n.length = max(n.length, 1.0) / tot       # fraction of the whole drawing
        self.order = order


_SCENES = {}


def scene(dept_id):
    if dept_id not in _SCENES:
        _SCENES[dept_id] = Scene(DEPT_BY_ID[dept_id]["svg"])
    return _SCENES[dept_id]


def icon_polys(name):
    return [(P, c) for P, c in _path_polys(ICONS[name])]


# ------------------------------------------------------------------ scratch buffer
class Buf:
    """Supersampled scratch buffer. Layers: L mono, A sage (lit), R amber (rust), C cover (void fills)."""

    def __init__(self, w, h, ss=2):
        self.ss, self.w, self.h = ss, w, h
        self.L = np.zeros((h * ss, w * ss), np.uint8)
        self.A = np.zeros_like(self.L)
        self.R = np.zeros_like(self.L)
        self.C = np.zeros_like(self.L)

    def _i(self, P):
        return np.round(P * 16).astype(np.int32).reshape(-1, 1, 2)

    def stroke(self, P, closed, val, width, tint=None):
        """val: mono level. tint: None | 'A' | 'R' (also drawn on that mask at 255)."""
        if val <= 0 or len(P) < 2:
            return
        th = max(1, int(round(width * self.ss)))
        I = self._i(P)
        cv2.polylines(self.L, [I], closed, int(min(255, val)), th, cv2.LINE_AA, 4)
        if tint:
            cv2.polylines(self.A if tint == "A" else self.R, [I], closed, 255 if val > 0 else 0, th, cv2.LINE_AA, 4)

    def fill(self, P, val, tint=None):
        if len(P) < 3:
            return
        I = self._i(P)
        cv2.fillPoly(self.L, [I], int(min(255, val)), cv2.LINE_AA, 4)
        if tint:
            cv2.fillPoly(self.A if tint == "A" else self.R, [I], 255, cv2.LINE_AA, 4)

    def cover(self, P):
        """a void fill: erases what was drawn before it inside this buffer and what is behind it in the target."""
        if len(P) < 3:
            return
        I = self._i(P)
        for im in (self.L, self.A, self.R):
            cv2.fillPoly(im, [I], 0, cv2.LINE_AA, 4)
        cv2.fillPoly(self.C, [I], 255, cv2.LINE_AA, 4)

    def disc(self, c, r, val, tint=None):
        R = int(round(r * 16))
        if R < 1:
            return
        ctr = (int(round(c[0] * 16)), int(round(c[1] * 16)))
        cv2.circle(self.L, ctr, R, int(min(255, val)), -1, cv2.LINE_AA, 4)
        if tint:
            cv2.circle(self.A if tint == "A" else self.R, ctr, R, 255, -1, cv2.LINE_AA, 4)

    def blit(self, target, x, y, alpha=1.0):
        """area-average down and composite into target layers (dict L,A,R of uint8 at device res) at device px (x, y)."""
        ss = self.ss
        for key in ("L", "A", "R", "C"):
            src = getattr(self, key)
            if not src.any():
                continue
            sm = cv2.resize(src, (self.w, self.h), interpolation=cv2.INTER_AREA)
            if alpha < 0.999:
                sm = (sm.astype(np.float32) * alpha).astype(np.uint8)
            if key == "C":
                self._cover = sm
            else:
                setattr(self, "_" + key, sm)
        H, W = target["L"].shape
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + self.w, W), min(y + self.h, H)
        if x1 <= x0 or y1 <= y0:
            return
        sl = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
        dl = (slice(y0, y1), slice(x0, x1))
        cov = getattr(self, "_cover", None)
        for key in ("L", "A", "R"):
            d = target[key][dl]
            if cov is not None and self.C.any():
                d[:] = (d.astype(np.uint16) * (255 - cov[sl]) // 255).astype(np.uint8)
            s = getattr(self, "_" + key, None)
            if s is not None:
                np.maximum(d, s[sl], out=d)
        self._cover = None
        for key in ("L", "A", "R"):
            setattr(self, "_" + key, None)


WOB_AMP = 0.6


def wobble(P, ph, amp=None):
    amp = WOB_AMP if amp is None else amp
    x, y = P[:, 0], P[:, 1]
    dx = .55 * np.sin(.19 * x + .11 * y + 1.7 + ph) + .45 * np.sin(.07 * x - .23 * y + .4 - ph * .7)
    dy = .55 * np.sin(.13 * x - .17 * y + 2.9 + ph * .8) + .45 * np.sin(.21 * x + .05 * y + 5.1 + ph * 1.3)
    return P + amp * np.stack([dx, dy], 1)


def dashed(P, closed, pattern, offset):
    """split a polyline into dash segments (pattern lengths in the same units as P)."""
    Q = P if not closed else np.concatenate([P, P[:1]], 0)
    seg = np.hypot(*(Q[1:] - Q[:-1]).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    total = cum[-1]
    if total < 1e-6:
        return []
    per = sum(pattern)
    pat = pattern if len(pattern) % 2 == 0 else pattern * 2
    out = []
    pos = -((offset % per) + per) % per
    pos = -(-offset % per) if offset else 0.0
    s = -(offset % per)
    i = 0
    cur = s
    while cur < total:
        on = pat[i % len(pat)]
        if i % 2 == 0:
            a, b = max(cur, 0.0), min(cur + on, total)
            if b > a:
                ia = np.searchsorted(cum, a, side="right") - 1
                ib = np.searchsorted(cum, b, side="left")
                pts = [np.array([np.interp(a, cum, Q[:, 0]), np.interp(a, cum, Q[:, 1])])]
                pts += [Q[k] for k in range(ia + 1, ib)]
                pts.append(np.array([np.interp(b, cum, Q[:, 0]), np.interp(b, cum, Q[:, 1])]))
                out.append(np.array(pts))
        cur += on
        i += 1
    return out


# ------------------------------------------------------------------ the renderer
class State:
    """How one scene is shown. marks[i] in locked | now | done; since[i] = seconds since part i came online."""

    def __init__(self, marks, since=None, rust=False, reveal=1.0, speed=1.0, alpha=1.0, boil=0.0, bright=1.0, fsince=None):
        self.marks, self.since = marks, since or [99.0] * len(marks)
        self.rust, self.reveal, self.speed, self.alpha, self.boil, self.bright = rust, reveal, speed, alpha, boil, bright


def draw_scene(target, dept_id, X, Y, sc, u, t, st, margin=26):
    """Draw department `dept_id` into `target` (dict of device-res layers). (X, Y): design px of the viewBox origin,
    sc: design px per viewBox unit, u: device px per design px, t: seconds (for the breathing 'now' look)."""
    S = scene(dept_id)
    ss = 2
    ps = sc * u * ss                         # buffer px per viewBox unit
    bw, bh = int(math.ceil((320 + 2 * margin) * sc * u)), int(math.ceil((200 + 2 * margin) * sc * u))
    bx, by = int(math.floor(X * u - margin * sc * u)), int(math.floor(Y * u - margin * sc * u))
    buf = Buf(bw, bh, ss)
    ox, oy = (X * u - bx) * ss, (Y * u - by) * ss             # buffer coords of viewBox (0,0)
    base = np.array([[ps, 0, ox], [0, ps, oy], [0, 0, 1]], np.float64)
    nd = sum(1 for m in st.marks if m == "done")
    allon = nd == len(st.marks)
    wunit = sc / 0.95                        # css px -> design px weight, keeps the app's line proportions at our size
    lw = lambda css: max(.8, css * wunit * u)             # device px
    phase = math.floor(t * 10) * .55 * st.boil
    tint_on = "R" if st.rust else "A"
    ra = st.reveal * 1.0

    def px(P, M):
        Q = np.concatenate([P, np.ones((len(P), 1))], 1) @ (base @ M).T
        return Q[:, :2]

    def leaf(n, M, op, part_state, since, anim_t):
        cls = n.cls
        if "hit" in cls or not n.polys:
            return
        if n.mv and part_state != "done":
            return
        # draw-on
        loc = 1.0 if ra >= 0.999 else float(np.clip((ra - n.a0) / max(n.length, 1e-6), 0, 1))
        if loc <= 0:
            return
        boot = since < 1.4
        bk = (1.0 if not boot else (.2 + .8 * min(1.0, since / .56))) * (1.0 + (.8 * (1 - since / 1.4) if boot else 0.0))
        o = op * min(1.0, bk) * st.alpha
        bright = st.bright * (1.0 if not boot else 1.0 + 0.9 * max(0.0, 1 - since / .8))
        if n.frame:
            if allon:
                v, tint, w = 150 * .7, tint_on if st.rust else "A", lw(1)
            elif nd:
                v, tint, w = 112, None, lw(1)
            else:
                v, tint, w = V_ASH * .85, None, lw(1)
            if "rv" in cls:
                for P, c in n.polys:
                    cx, cy = px(P, M).mean(0)
                    buf.disc((cx, cy), 1.3 * ps, V_ASH * 1.1 * o)
                return
            if st.rust and nd:
                tint, v = "R", 120
            for P, c in n.polys:
                Q = P if loc >= 1 else None
                buf.stroke(px(P if loc >= 1 else P[:max(2, int(len(P) * loc))], M), c and loc >= 1, v * o * bright, w, tint)
            return
        if "rv" in cls:
            for P, c in n.polys:
                cx, cy = px(P, M).mean(0)
                buf.disc((cx, cy), 1.3 * ps, (V_ASH * 1.1 if part_state != "locked" else V_ASH * .6) * o)
            return
        # style by part state
        is_glow, is_lit, is_fi = "glow" in cls, "lit" in cls, "fi" in cls
        if part_state == "locked":
            v, w, tint = V_ASH * .75, lw(1.0), None
        elif part_state == "now":
            br = .7 + .3 * (.5 - .5 * math.cos(2 * math.pi * t / 2.2))
            v, w, tint = V_BONE * br, lw(2.4), None
            o = o * 1.0
        else:
            v, w, tint = V_BRIGHT, lw(1.5), None
            if is_lit:
                v, w, tint = 205, lw(1.6), tint_on
            if st.rust:
                v = 190 if not is_lit else 200
                tint = "R"
        v = min(255, v * bright)
        for i, (P, c) in enumerate(n.polys):
            if loc < 1:
                k = max(2, int(len(P) * loc))
                Q = px(P[:k], M)
                buf.stroke(Q, False, v * o, w, tint)
                continue
            Q = px(P, M)
            if is_glow:
                buf.fill(Q, 200 * o * min(1.3, bright), tint_on)
                continue
            if is_fi:
                buf.cover(Q)
            if n.dash is not None and "st" in cls:
                pat = [d * ps / 2.0 * 1.0 for d in n.dash]
                off = n.__dict__.get("_off", 0.0) if False else 0.0
                for seg in dashed(Q, c, pat, off):
                    buf.stroke(seg, False, v * o, w, tint)
            elif "st" in cls or is_fi:
                buf.stroke(Q, c or is_fi, v * o, w, tint)

    def visit(n, M, op, part_state, since, anim_t, rough_ph):
        vals = {}
        if n.anim and part_state == "done":
            vals = anim_values(n.anim, anim_t * st.speed if not st.rust else anim_t * st.speed * .45, n.dur, n.delay)
        Mn = M @ n.tf
        if vals:
            Mn = Mn @ mat(vals.get("tx", 0), vals.get("ty", 0), vals.get("rot", 0), vals.get("sx", 1), vals.get("sy", 1), n.origin[0], n.origin[1])
        o = op * n.op * vals.get("op", 1.0)
        if n.polys:
            if n.rough and rough_ph is not None:
                saved = n.polys
                n.polys = [(wobble(P, rough_ph), c) for P, c in n.polys]
                dash_off = vals.get("dash", 0.0)
                leaf(n, Mn, o, part_state, since, anim_t)
                n.polys = saved
            else:
                if n.dash is not None and "dash" in vals:
                    _leaf_dash(n, Mn, o, part_state, since, anim_t, vals["dash"])
                else:
                    leaf(n, Mn, o, part_state, since, anim_t)
        for k in n.kids:
            visit(k, Mn, o, part_state, since, anim_t, rough_ph)

    def _leaf_dash(n, Mn, o, part_state, since, anim_t, off):
        # dash offset animates; draw with the shifted pattern
        cls = n.cls
        v, w = (205, lw(1.6)) if "lit" in cls else (V_BRIGHT, lw(1.5))
        if st.rust:
            v = 200
        tint = tint_on if "lit" in cls else None
        if st.rust and "lit" in cls:
            tint = "R"
        pat = [d * ps / 2.0 for d in n.dash]
        for P, c in n.polys:
            Q = px(P, Mn)
            for seg in dashed(Q, c, pat, off * ps / 2.0):
                buf.stroke(seg, False, v * o * st.alpha, w, tint)

    I = np.eye(3)
    for n in S.frame:
        visit(n, I, 1.0, "frame", 99.0, 99.0, None)
    for i, part in enumerate(S.parts):
        ps_ = st.marks[i] if i < len(st.marks) else "locked"
        since = st.since[i] if i < len(st.since) else 99.0
        rph = phase + i * .7 if (ps_ != "done" or True) else None
        for n in part:
            visit(n, I, 1.0, ps_, since, since if ps_ == "done" else 0.0, rph if st.boil > 0 or True else None)
    buf.blit(target, bx, by, 1.0)
    return buf
