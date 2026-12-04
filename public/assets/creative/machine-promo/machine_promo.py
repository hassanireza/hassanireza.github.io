"""MACHINE promo: 29.9 s, 1280x720, kinetic typography for the Sunken Works game, rendered entirely in code.

    python machine_promo.py --save machine_promo.mp4
    python machine_promo.py --sheet 0,4,8,10,17,24 --out sheet.png        # contact sheet of chosen beats

Picture and sound share one clock: mc_score.build_events() feeds the synth and this renderer, 150 BPM, 12 frames per beat.
Palette is Abyssal Liturgy only: void/bone greys, sage for lit parts, amber for rust. The machines are the game's own
art.tsx geometry (mc_art.py), including its hand wobble and CSS animations.
"""
import argparse
import math
import time
from pathlib import Path

import cv2
import numpy as np

import mc_art as art
import mc_score as sc
import nc_core as c
from nc_core import G, draw_word, eo, eo5, eio, ei, prog, lerp

HERE = Path(__file__).resolve().parent
B = sc.BEAT
bt = sc.bt
T = sc.T
SAGE = np.array([154, 184, 164], np.float32)
AMBER = np.array([201, 180, 140], np.float32)
CX, CY = 960.0, 540.0

NAMES = {"boiler": ("Boiler", "Room"), "sonar": ("Sonar", "Deck"), "conveyor": ("Conveyor", "Hall"), "stores": ("Cold", "Stores"),
         "forge": ("Tool", "Forge"), "archive": ("Archive",), "foundry": ("Mind", "Foundry"), "loom": ("Wire", "Loom"), "core": ("The", "Core")}
TAGS = {"boiler": "POWER", "sonar": "SENSES", "conveyor": "LOGISTICS", "stores": "MEMORY", "forge": "TOOLING", "archive": "RECORDS",
        "foundry": "BUILDS ROBOTS", "loom": "WEAVES IT TOGETHER", "core": "THINKS"}
CONCEPT = {"boiler": "OUTPUT  ·  STRINGS", "sonar": "CONDITIONS", "conveyor": "LOOPS AND PATTERNS", "stores": "LISTS  ·  DICTS  ·  COMPREHENSIONS",
           "forge": "FUNCTIONS  ·  RECURSION", "archive": "TEXT  ·  ERRORS  ·  DICTS", "foundry": "CLASSES AND ERRORS", "loom": "FUNCTIONAL TOOLS",
           "core": "GRAPHS  ·  DP  ·  GAME TREES"}
BUBBLE = {"sonar": ("search", "Yes or no?"), "conveyor": ("swap", "Again. And again."), "stores": ("copy", "Three crates. No more."),
          "forge": ("wrench", "Teeth in, teeth out."), "archive": ("shield", "Fail, but gently."), "foundry": ("copy", "One mould. Many robots."),
          "loom": ("reset", "It remembers its place."), "core": ("clock", "Never solve it twice.")}
DEPT_IDS = [d["id"] for d in art.DEPTS]
NPARTS = {d["id"]: len(d["levels"]) for d in art.DEPTS}
VALVE = 'def valve(pressure):\n    if pressure > 100:\n        return "vent"\n    else:\n        return "hold"'
CELL = dict(w=108, h=104, gx=12, gy=26, pad=6)


def cell_pos(n):
    row, cc = n // 3, n % 3
    col = cc if row % 2 == 0 else 2 - cc
    return CELL["pad"] + col * (CELL["w"] + CELL["gx"]), CELL["pad"] + row * (CELL["h"] + CELL["gy"]), col, row


class Post2(c.Post):
    """the shared post chain plus a sage (lit) and an amber (rust) tint driven by their own masks."""

    def run(self, cv, cvR, fx):
        H, W, u = G.H, G.W, G.u
        L, A, R = cv.L, cv.A, cvR.L
        zoom, sh = fx.get("zoom", 1.0), fx.get("shake", (0.0, 0.0))
        if abs(zoom - 1) > 1e-3 or sh != (0.0, 0.0):
            M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, zoom)
            M[0, 2] += sh[0] * u
            M[1, 2] += sh[1] * u
            L, A, R = (cv2.warpAffine(x, M, (W, H), flags=cv2.INTER_LINEAR) for x in (L, A, R))
        gl = fx.get("glitch", [])
        if gl:
            L, A, R = L.copy(), A.copy(), R.copy()
            for (y0, h, dx) in gl:
                y0, h, dx = int(y0 * u), int(h * u), int(dx * u)
                if h > 0 and y0 + h <= H:
                    for x in (L, A, R):
                        x[y0:y0 + h] = np.roll(x[y0:y0 + h], dx, axis=1)
        Lt = np.maximum(L, np.maximum(A, R) * .85)
        f = Lt.astype(np.float32) * (1 / 255.0)
        b, st = fx.get("bloom", .45), fx.get("streak", .2)
        q = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        q2 = cv2.resize(q, (max(2, W // 16), max(2, H // 16)), interpolation=cv2.INTER_AREA)
        bl = cv2.resize(cv2.GaussianBlur(q, (0, 0), 2.2), (W, H)) * (.9 * b) + cv2.resize(cv2.GaussianBlur(q2, (0, 0), 2.0), (W, H)) * (1.6 * b)
        f += bl
        if st > 0:
            hi = np.clip(q - .55, 0, None)
            k = max(3, int(W / 4 * .35)) | 1
            sk = cv2.GaussianBlur(cv2.blur(hi, (k, 1)), (0, 0), 1.2)
            f += cv2.resize(sk, (W, H)) * (st * 2.0)
        f += self.bg
        fl = fx.get("flash", 0.0)
        if fl > 0:
            f += fl * (.55 + .3 * self.vig)
        f *= self.vig
        ox, oy = int(self.rng.integers(0, W)), int(self.rng.integers(0, H))
        f += self.noise[oy:oy + H, ox:ox + W] * fx.get("grain", .012) * (.4 + .6 * np.clip(1 - f, 0, 1))
        f = np.clip(f, 0, 1.0)
        rgb = c.LUT[(f * 255 + self.dither).clip(0, 255).astype(np.uint8)].astype(np.float32)
        for mask, tint in ((A, SAGE), (R, AMBER)):
            if mask.any():
                a = mask.astype(np.float32) * (1 / 255.0)
                w = np.clip(a + 1.3 * cv2.resize(cv2.GaussianBlur(cv2.resize(a, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 1.6), (W, H)), 0, 1)[..., None]
                col = tint[None, None, :] * np.clip(f * 1.12, 0, 1)[..., None]
                rgb = rgb * (1 - .9 * w) + col * (.9 * w)
        ca = fx.get("ca", 0.0) * u
        if ca >= 1:
            d = int(round(ca))
            rgb[..., 0] = np.roll(rgb[..., 0], d, axis=1)
            rgb[..., 2] = np.roll(rgb[..., 2], -d, axis=1)
        return (rgb * fx.get("fade", 1.0)).clip(0, 255).astype(np.uint8)


class Canvas3(c.Canvas):
    pass


class Promo:
    def __init__(self, width=1280, audio=True):
        c.setup(width)
        self.ev = sc.build_events()
        self.env = c.Env(sc.OUT_FRAMES, self.ev)
        self.cv, self.cvR, self.post = c.Canvas(), c.Canvas(), Post2()
        self.words = {}
        r = np.random.default_rng(5)
        n = 260
        self.dust = dict(x=r.random(n) * 1920, y=r.random(n) * 1080, vx=(r.random(n) - .5) * 8, vy=-(r.random(n) * 7 + 2), z=r.random(n), ph=r.random(n) * 6.28)
        self.mix, self.stems = sc.render(self.ev) if audio else (None, None)
        self.benv = sc.frame_env(self.stems["bass"]) if audio else np.zeros(sc.OUT_FRAMES)
        self.part_t = {}
        for t, s, (d, j, m) in self.ev["part"]:
            self.part_t[(d, j)] = t
        self.part_t[("boiler", 0)] = bt(T["passb"])
        self.all_part_times = sorted(self.part_t.values())
        self.i, self.t, self.b = 0, 0.0, 0.0

    # ------------------------------------------------------------- helpers
    def W(self, text, kind="serif", size=200, wght=400, tr=0.0):
        k = (text, kind, size, wght, tr, G.W)
        if k not in self.words:
            self.words[k] = c.Word(text, kind, size, wght, tr)
        return self.words[k]

    def fit(self, text, kind, size, max_w, wght=400, tr=0.0):
        f = c.font(kind, size * G.u, wght)
        w = f.getlength(text) / G.u + tr * max(0, len(text) - 1)
        return self.W(text, kind, int(size * min(1.0, max_w / w)), wght, tr)

    def pulse(self, name, decay=.12, kind=None):
        return self.env.pulse(name, self.i, decay, kind)

    def since(self, name, kind=None):
        return self.env.since(name, self.i, kind)

    def aclock(self, t):
        """animation clock: runs with the picture, then slows like a tape stop at the rust bar."""
        t0, L = bt(T["rust"]), 1.1
        if t <= t0:
            return t
        tau = t - t0
        a = L / 2.6 * (1 - (1 - min(tau, L) / L) ** 2.6)
        return t0 + a + .03 * max(0.0, tau - L)

    def parts_online(self, t):
        return int(np.searchsorted(self.all_part_times, t + 1e-6, side="right"))

    def text(self, w, x, y, align="left", a=1.0, tint=None, **kw):
        """draw a Word into the mono layer, or into the sage / amber masks (which also light the mono)."""
        tgt = {None: self.cv, "A": self.cv, "R": self.cvR}[tint]
        layer = "A" if tint == "A" else "L"
        draw_word(tgt, w, x, y, align, alpha=a, layer=layer, **kw)

    def slam(self, w, x, y, since, dur=.2, tr0=200., blur0=140., align="left", alpha=1.0, xb=0.0, sx=1.0, sy=1.0, dx=0.0, tint=None, stroke=0):
        p = prog(since, 0, dur)
        e = eo5(p)
        self.text(w, x + dx, y, align, alpha * float(np.clip(p * 5, 0, 1)), tint, tr=lerp(tr0, 0.0, e), blur=lerp(blur0, 0.0, e) + xb, sx=sx, sy=sy, stroke=stroke)

    def big(self, w, x, y, start_b, end_b=None, align="left", tint=None, k=0.0, **kw):
        """a word that slams in on beat `start_b` and blurs out over the last 0.1 s before `end_b`."""
        s = self.t - bt(start_b)
        if s < 0:
            return
        ex = 0.0
        if end_b is not None:
            ex = prog(self.t, bt(end_b) - .1, bt(end_b))
            if ex >= 1:
                return
        self.slam(w, x, y, s, align=align, alpha=1 - ex, xb=ex * 160, sx=1 + .025 * k + ex * .6, sy=1 + .025 * k, tint=tint, **kw)

    def mono(self, text, x, y, size=22, v=150, align="left", tr=8.0, tint=None, wght=400):
        self.text(self.W(text, "mono", size, wght, tr), x, y, align, v / 255.0, tint)

    def glitch(self, n, seed=0):
        r = np.random.default_rng(self.i * 31 + seed)
        for _ in range(n):
            self.fx["glitch"].append((int(r.integers(0, 1000)), int(r.integers(10, 80)), int(r.integers(-160, 160))))

    def shock(self, cx, cy, age, v=230, speed=2800., th=3., life=.8, layer="L"):
        if 0 <= age <= life:
            r, k = age * speed, 1 - age / life
            self.cv.ring((cx, cy), r, v * k, th * (1 + 2 * k))
            self.cv.ring((cx, cy), r * .84, v * k * .5, th)

    def hit(self, amt=1.0):
        k = max(self.pulse("kick", .13, "four"), self.pulse("kick", .13, "break") * .8)
        k2 = max(self.pulse("impact", .22), 0)
        self.fx["zoom"] *= 1 + (.010 * k + .035 * k2) * amt
        sh = 3 * k + 9 * k2
        self.fx["shake"] = (float(np.sin(self.i * 12.989) * sh), float(np.sin(self.i * 78.233) * sh))
        self.fx["ca"] = max(self.fx["ca"], 1.1 * k + 3.2 * k2)
        d, s = self.since("impact")
        self.fx["flash"] = max(self.fx["flash"], s * float(np.exp(-d / .05)) * .75)
        return k, k2

    def draw_dust(self, gain=1.0):
        d, t, u = self.dust, self.t, G.u
        x = (d["x"] + d["vx"] * t * (.4 + d["z"])) % 1920
        y = (d["y"] + d["vy"] * t * (.4 + d["z"])) % 1080
        v = (30 + 150 * d["z"] ** 2) * (.55 + .45 * np.sin(t * 1.3 + d["ph"] * 3)) * gain
        xi, yi = np.clip((x * u).astype(int), 0, G.W - 1), np.clip((y * u).astype(int), 0, G.H - 1)
        np.maximum.at(self.cv.L, (yi, xi), v.astype(np.uint8))

    def scope(self, y=1000, gain=1.0, v=150):
        """the sub bass drawn as a hairline across the floor: amplitude comes from the audio's own bass stem."""
        e = float(self.benv[min(self.i, len(self.benv) - 1)])
        xs = np.linspace(80, 1840, 220)
        win = np.sin(np.pi * (xs - 80) / 1760) ** 1.2
        t = self.t
        ys = y - win * (4 + 46 * e * gain) * (np.sin(xs / 38 - t * 18) * .6 + np.sin(xs / 91 + t * 7) * .4)
        self.cv.poly(np.stack([xs, ys], 1), v * (.45 + .55 * e), 1.6)

    def gear(self, cx, cy, r, n, depth, ang, v=60, th=2.0, tint=None):
        pts = []
        for i in range(n):
            a = ang + 2 * math.pi * i / n
            w = math.pi / n
            for rad, da in ((r, -.5), (r + depth, -.28), (r + depth, .28), (r, .5)):
                pts.append((cx + rad * math.cos(a + w * da), cy + rad * math.sin(a + w * da)))
        self.cv.poly(pts, v, th, True)
        self.cv.ring((cx, cy), r * .35, v * .8, th)
        self.cv.ring((cx, cy), r * .12, v, th)
        for k in range(6):
            a = ang * 1.0 + k * math.pi / 3
            self.cv.line((cx + r * .12 * math.cos(a), cy + r * .12 * math.sin(a)), (cx + r * .35 * math.cos(a), cy + r * .35 * math.sin(a)), v * .8, th)

    # ------------------------------------------------------------- art wrappers
    def target(self):
        return {"L": self.cv.L, "A": self.cv.A, "R": self.cvR.L}

    def marks_for(self, dept, t):
        """locked / now / done per part, from the part events of the score; the next part is 'now'."""
        n = NPARTS[dept]
        ts = [self.part_t.get((dept, j), 1e9) for j in range(n)]
        marks, since, nxt = [], [], False
        for j in range(n):
            if t >= ts[j] - 1e-6:
                marks.append("done")
                since.append(self.aclock(t) - self.aclock(ts[j]))
            elif not nxt:
                marks.append("now")
                since.append(0.0)
                nxt = True
            else:
                marks.append("locked")
                since.append(0.0)
        return marks, since

    def dept(self, dept, X, Y, sc_, marks=None, since=None, reveal=1.0, rust=False, alpha=1.0, bright=1.0, t=None):
        if marks is None:
            marks, since = self.marks_for(dept, self.t)
        st = art.State(marks, since, rust=rust, reveal=reveal, alpha=alpha, boil=1.0, bright=bright)
        art.draw_scene(self.target(), dept, X, Y, sc_, G.u, self.t if t is None else t, st)

    def mote(self, x, y, size=130, lit=True, v=1.0, look=1.0):
        """Mote, the salvage robot (Pieces.tsx): antenna with a glowing lure, a body with an eye, short legs."""
        u, ss = G.u, 2
        k = size / 40.0
        w = h = int(size * u * 1.6)
        bx, by = int(x * u - w / 2), int(y * u - h * .55)
        buf = art.Buf(w, h, ss)
        s = k * u * ss
        ox, oy = (x * u - bx) * ss - 20 * s, (y * u - by) * ss - 22 * s
        P = lambda pts: np.array(pts, np.float64) * s + [ox, oy]
        t = np.linspace(0, 1, 14)
        bez = np.stack([(1 - t) ** 3 * 22 + 3 * (1 - t) ** 2 * t * 22 + 3 * (1 - t) * t * t * 26 + t ** 3 * 32,
                        (1 - t) ** 3 * 14 + 3 * (1 - t) ** 2 * t * 8 + 3 * (1 - t) * t * t * 5 + t ** 3 * 5], 1)
        wlw = max(1, 1.5 * k * .9)
        buf.stroke(P(bez), False, 204 * v, wlw * u * .8)
        body = art._rect_pts(11, 14, 22, 16, 6)
        buf.cover(P(body))
        buf.stroke(P(body), True, 204 * v, wlw * u * .8)
        buf.stroke(P(art._arc_pts(19, 22, 3.2, 3.2, 24)), True, 204 * v, wlw * u * .65)
        buf.disc(P([(19, 22)])[0], 1.2 * s, (255 if lit else 90) * v)
        for seg in (((16, 30), (16, 35)), ((28, 30), (28, 35)), ((13, 35), (19, 35)), ((25, 35), (31, 35))):
            buf.stroke(P(seg), False, 204 * v, wlw * u * .8)
        pulse = .85 + .4 * (.5 - .5 * math.cos(2 * math.pi * self.t / 2.4)) + .5 * self.pulse("tick", .1)
        if lit:
            buf.disc(P([(32, 5)])[0], 2.6 * s * pulse, 230 * v, "A")
            buf.disc(P([(32, 5)])[0], 5.5 * s * pulse, 70 * v, "A")
        else:
            buf.disc(P([(32, 5)])[0], 2.6 * s, 80 * v)
        buf.blit(self.target(), bx, by)

    def bubble(self, x, y, w, h, icon, text, since, v=1.0, tail=(-1, 1)):
        """a thought bubble: a pictogram and a few words, after Machinarium. pops with a spring."""
        if since < 0:
            return
        u, ss = G.u, 2
        p = prog(since, 0, .28)
        e = eo5(p) * (1 + .06 * math.sin(p * 9) * (1 - p))
        if e <= 0.02:
            return
        ax, ay = x + 30, y + h + 40                           # the tail is the anchor of the pop
        sx_ = lambda X: ax + (X - ax) * e
        sy_ = lambda Y: ay + (Y - ay) * e
        pad = 80
        bw, bh = int((w + 2 * pad) * u), int((h + 2 * pad + 70) * u)
        bx0, by0 = int((x - pad) * u), int((y - pad) * u)
        buf = art.Buf(bw, bh, ss)
        S = u * ss
        T_ = lambda pts: (np.array(pts, np.float64) * [1, 1] - [x - pad, y - pad]) * S
        r = art._rect_pts(x, y, w, h, h / 2)
        r = np.stack([sx_(r[:, 0]), sy_(r[:, 1])], 1)
        buf.cover(T_(r))
        buf.stroke(T_(r), True, 150 * v, 2.2 * u)
        for (cxx, cyy, rr) in ((x + 34, y + h + 20, 13), (x + 12, y + h + 44, 7)):
            cc = art._arc_pts(sx_(cxx), sy_(cyy), rr * e, rr * e, 20)
            buf.cover(T_(cc))
            buf.stroke(T_(cc), True, 150 * v, 2.0 * u)
        ic = (x + h / 2, y + h / 2)
        rc = art._arc_pts(sx_(ic[0]), sy_(ic[1]), h * .38 * e, h * .38 * e, 40)
        buf.stroke(T_(rc), True, 70 * v, 1.6 * u)
        isz = h * .46 / 24.0
        for P_, cl in art.icon_polys(icon):
            pts = np.stack([sx_(ic[0] + (P_[:, 0] - 12) * isz), sy_(ic[1] + (P_[:, 1] - 12) * isz)], 1)
            buf.stroke(T_(pts), cl, 255 * v, 2.0 * u)
        buf.blit(self.target(), bx0, by0)
        if p > .55:
            a = float(eo(prog(since, .12, .3)))
            self.text(self.fit(text, "serif", int(h * .5), w - h - 24, 400), x + h + 6, y + h * .66, "left", a * v)

    def map(self, X, Y, sc_, state, reveal=1.0, alpha=1.0, rust_for=None, flow=0.0, names=True):
        """the Works: nine cells on a serpentine of pipes (MachineScreen.tsx). state[n] = dict(marks, since, glow, rust)."""
        cv_ = self.cv
        W_, H_ = CELL["w"], CELL["h"]
        pos = [cell_pos(n) for n in range(9)]
        for n in range(8):
            (x0, y0, c0, r0), (x1, y1, c1, r1) = pos[n], pos[n + 1]
            if r0 == r1:
                a = (x0 + (W_ if c1 > c0 else 0), y0 + 38)
                b = (x1 + (0 if c1 > c0 else W_), y1 + 38)
            else:
                a, b = (x0 + W_ / 2, y0 + H_), (x1 + W_ / 2, y1)
            A_, B_ = (X + a[0] * sc_, Y + a[1] * sc_), (X + b[0] * sc_, Y + b[1] * sc_)
            fl = state[n].get("flow", 0.0)
            cv_.line(A_, B_, (34 + 90 * fl) * alpha * reveal, 5 * sc_ * .5)
            if fl > 0:
                cv_.line(A_, B_, 255 * fl * alpha, 2.0, layer="A")
                for k in range(3):
                    q = ((self.t * 1.6 + k / 3 + n * .13) % 1.0)
                    px_, py_ = A_[0] + (B_[0] - A_[0]) * q, A_[1] + (B_[1] - A_[1]) * q
                    cv_.disc((px_, py_), 4.5 * fl, 255 * alpha, "A")
        for n, d in enumerate(DEPT_IDS):
            x0, y0, _, _ = pos[n]
            s = state[n]
            gx, gy = X + x0 * sc_, Y + y0 * sc_
            rect = [(gx, gy), (gx + W_ * sc_, gy), (gx + W_ * sc_, gy + H_ * sc_), (gx, gy + H_ * sc_)]
            glow = s.get("glow", 0.0)
            cv_.fill_poly(rect, 0)
            edge = 44 + 150 * glow
            cv_.poly(rect, edge * alpha * reveal, 1.8 + 1.6 * glow, True)
            if s.get("full"):
                cv_.poly(rect, 200 * alpha, 2.2, True, layer="A")
            if s.get("rust"):
                cv_.poly(rect, 220 * alpha, 2.4, True, layer="A")
                self.cvR.poly(rect, 255 * alpha, 2.4, True)
            self.dept(d, gx + 4 * sc_, gy + 4 * sc_, (W_ - 8) / 320.0 * sc_, s["marks"], s["since"], reveal=reveal, rust=s.get("rust", False), alpha=alpha)
            if names:
                nm = " ".join(NAMES[d]).upper()
                self.mono(nm, gx + 8 * sc_, gy + (H_ - 8) * sc_, 13, (120 + 120 * glow) * alpha * reveal, tr=1.6, tint=("R" if s.get("rust") else None))
                for j in range(NPARTS[d]):
                    on = s["marks"][j] == "done"
                    px_, py_ = gx + (W_ - 8 - 5.5 * (NPARTS[d] - 1 - j)) * sc_, gy + (H_ - 12) * sc_
                    cv_.disc((px_, py_), 2.6, (255 if on else 50) * alpha * reveal, "R" if (on and s.get("rust")) else ("A" if on else "L"))
                    if on and s.get("rust"):
                        self.cvR.disc((px_, py_), 2.6, 255 * alpha)

    def mark(self, cx, cy, s=1.0, v=235, reveal=1.0):
        """Noctiluca mark (favicon.svg): orbit, one lit cell, two satellites."""
        cv_, t = self.cv, self.t
        k = .5 * s
        cv_.ellipse((cx, cy), 330 * k, 196 * k, -24, v * .55 * reveal, 2.0 + 1.5 * s, 0, 360 * reveal)
        cv_.disc((cx, cy), 132 * k, 255 * reveal)
        th = math.radians(-24)
        th = math.radians(-24)
        for off, r_, vv in ((0.0, 26, 215), (math.pi, 18, 160)):       # one orbit, one direction, constant half-orbit apart
            a = math.radians(-31) + t * 1.1 + off
            x, y = 330 * k * math.cos(a), 196 * k * math.sin(a)
            cv_.disc((cx + x * math.cos(th) - y * math.sin(th), cy + x * math.sin(th) + y * math.cos(th)), r_ * k * 1.1, vv * reveal)

    def hud(self, meter=True):
        self.mono("NOCTILUCA", 96, 82, 20, 140, tr=10)
        self.mono("MACHINE", 1824, 82, 20, 140, "right", tr=10)
        if meter:
            n = self.parts_online(self.t)
            self.mono(f"PARTS ONLINE  {n:02d} / 37", 96, 1006, 20, 200, tr=8)
            x0, x1 = 96, 560
            self.cv.rect(x0, 1030, x1, 1032, 60)
            self.cv.rect(x0, 1029, x0 + (x1 - x0) * n / 37.0, 1033, 230)
            self.cv.rect(x0, 1029, x0 + (x1 - x0) * n / 37.0, 1033, 255, "A")

    # ------------------------------------------------------------- scenes
    def begin(self, i):
        self.i, self.t = i, i / 30.0
        self.b = self.t / B
        self.cv.clear()
        self.cvR.clear()
        self.fx = dict(bloom=.5, streak=.24, ca=0.0, grain=.012, flash=0.0, zoom=1.0, shake=(0.0, 0.0), glitch=[], fade=1.0)

    def works_state(self, t, rust_n=0, glow=None, flow_all=0.0, full=False, rust_set=()):
        st = []
        for n, d in enumerate(DEPT_IDS):
            marks, since = self.marks_for(d, t)
            s = dict(marks=marks, since=since, glow=0.0, flow=flow_all, full=full and all(m == "done" for m in marks), rust=(n in rust_set))
            if glow:
                s["glow"] = glow(n)
            st.append(s)
        return st

    def s_intro(self):
        t, b = self.t, self.b
        self.fx["fade"] = float(eo(prog(t, 0, .3)))
        kd = self.pulse("tick", .08)
        step = int(b) + 1 if b >= 0 else 0
        frac = (b - int(b)) * B
        ang = (int(b) + float(eo5(prog(frac, 0, .14))) * (1 + .18 * math.sin(frac * 60) * (1 - prog(frac, 0, .14)))) * (2 * math.pi / 36)
        self.gear(1500, 640, 400, 18, 46, ang, v=48 + 70 * kd)
        self.gear(1020, 830, 190, 10, 30, -ang * 1.8 + .2, v=34 + 50 * kd)
        self.draw_dust(.9)
        # the lure: one sage point that blinks on every tick
        lx, ly = 190, 880
        self.cv.disc((lx, ly), 5 + 4 * kd, 200 + 55 * kd, "A")
        self.cv.ring((lx, ly), 16 + 90 * (1 - np.exp(-self.since("tick")[0] / .08)) * .5, 150 * kd, 1.4, layer="A")
        if b < 3:
            idx = int(b)
            words = ["Dark.", "Drowned.", "Asleep."]
            self.big(self.W(words[idx], "serif", 430, 400), CX, 690, idx, idx + 1, "center")
            self.mono("FAR BELOW THE LIGHTS", 136, 1000, 22, 170 * float(eo(prog(t, bt(.5), bt(1.2)))), tr=12)
        elif b < 4:
            self.big(self.fit("Nine machines.", "serif", 330, 1650, 400), CX, 640, 3, 4, "center")
            self.mono("ONE DROWNED COMPANY", CX, 740, 28, 210 * float(eo(prog(t, bt(3.3), bt(3.8)))), "center", tr=18)
        else:
            q = (b - 4) / 4.0
            size = int(60 + 640 * q ** 2.4)
            if q > .12:
                self.map(1060, 130, 2.2, self.works_state(0), reveal=float(eio(prog(q, .12, .95))), alpha=.4, names=False)
            w = self.W("WAKE", "serifup", size, 500, 8 + 40 * q)
            a = .25 + .75 * float(eo(q * 1.5))
            self.text(w, CX, 540 + size * .33, "center", a, tr=30 * (1 - q) ** 2)
            sn = self.pulse("snare", .06)
            self.glitch(int(sn * 1.0 * q * (q < .8)))
            self.fx["ca"] = 1 + 6 * q ** 2
            self.fx["zoom"] *= 1 + .05 * q ** 3
            self.cv.ring((lx, ly), 20 + 900 * q ** 3, 130 * q, 1.2, layer="A")
        if self.t >= bt(7.75):
            self.cv.clear()
            self.cvR.clear()
            self.fx["bloom"] = .2

    def s_title(self):
        t, b = self.t, self.b
        k, k2 = self.hit()
        s = t - bt(8)
        self.shock(CX, 560, s, 240, 3000, 3.2, .9)
        self.gear(1420, 560, 470, 22, 54, (b - 8) * .11, v=44 + 40 * k)
        self.draw_dust(.8)
        self.scope(1000, 1.0, 120)
        if b < 14:
            w = self.fit("MACHINE", "serifup", 380, 1640, 500, 26)
            self.slam(w, CX, 640, s, .26, 260, 180, "center", sx=1 + .02 * k, sy=1 + .02 * k)
            self.cv.line((CX - 800, 700), (CX - 800 + 1600 * float(eio(prog(s, .15, .8))), 700), 120, 1.2)
        if b >= 10 and b < 14:
            self.big(self.W("The Sunken Works", "serif", 130, 400), CX, 830, 10, 14, "center")
        if b >= 12 and b < 14:
            self.mono("A GAME OF REAL PYTHON", CX, 930, 26, 210 * float(eo(prog(t, bt(12), bt(12.5)))), "center", tr=16)
        if b >= 14:
            q = float(eio(prog(b, 14, 15.6)))
            w = self.fit("MACHINE", "serifup", int(380 - 300 * q), 1640, 500, 26)
            self.text(w, lerp(CX, 96 + c.text_width(w) * .5, q), lerp(640, 118, q), "center", 1 - .7 * q, sx=1.0)
            self.cv.ring((CX, 560), 100 + 900 * (b - 14) ** 2, 80, 1.4)
            self.glitch(int(self.pulse("snare", .06) * 4), 3)
        self.mote(1640, 910, 120, True, .9)
        self.hud(False)
        self.fx["streak"] = .3 + .3 * k

    def loop_art(self, X, Y, sc_, since0, parts_extra=None):
        t = self.t
        marks, since = self.marks_for("boiler", t)
        if t < bt(T["loop"] + 1.0):
            marks = ["locked"] * 4
        elif marks[0] != "done":
            marks[0] = "now"
        rv = float(eio(prog(t, bt(16), bt(17.2))))
        self.dept("boiler", X, Y, sc_, marks, since, reveal=rv)

    def s_loop(self):
        t, b = self.t, self.b
        k, k2 = self.hit(.7)
        self.draw_dust(.6)
        self.scope(1004, .9, 110)
        if b < 26:
            X, Y, SC = 990, 300, 2.75
            self.loop_art(X, Y, SC, 16)
            # flash ring when the part switches on
            d = t - bt(T["passb"])
            if 0 <= d < .7:
                self.shock(X + 42 * SC, Y + 150 * SC, d, 200, 900, 2.4, .7, "A")
                self.cv.ring((X + 42 * SC, Y + 150 * SC), 50 + 500 * d, 200 * (1 - d / .7), 2.0, layer="A")
            # Mote and his thought
            self.mote(880, 770, 150, True, 1.0)
            if b >= 18:
                a = 1.0 - float(prog(t, bt(T["passb"]), bt(T["passb"]) + .2))
                self.bubble(790, 420, 410, 130, "flame", "Cold. Say something.", t - bt(18), a)
            # headline
            if b < 19.2:
                self.big(self.W("Write", "serif", 280, 400), 130, 470, 16, 19.2, k=k)
                self.big(self.W("Python.", "serif", 280, 400), 130, 730, 17, 19.2, k=k)
            else:
                q = float(eo(prog(t, bt(19.2), bt(19.8)))) * (1 - float(prog(t, bt(24.8), bt(25.0))))
                self.text(self.W("Write Python.", "serif", 110, 400), 130, 230, "left", q)
            # code panel
            if b >= 19.2:
                pa = float(eo(prog(t, bt(19.2), bt(19.8))))
                x0, y0, x1, y1 = 130, 620, 760, 900
                self.cv.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 130 * pa, 1.6, True)
                self.cv.line((x0, y0 + 52), (x1, y0 + 52), 70 * pa, 1)
                for j in range(3):
                    self.cv.disc((x0 + 26 + j * 20, y0 + 26), 5, 150 * pa * (1 if j == 0 else .5))
                self.mono("main.py", x0 + 110, y0 + 33, 20, 160 * pa, tr=4)
                nk = self.env.count("key", self.i)
                typed = min(14, nk)
                code = 'print("hello")'[:typed]
                if code:
                    wd = self.W(code, "mono", 62, 400, 0)
                    self.text(wd, x0 + 40, y0 + 150, "left", 1.0)
                    wpx = c.text_width(wd)
                else:
                    wpx = 0
                if (int(t / B * 2) % 2 == 0 or typed < 14) and b < 23.3:
                    self.cv.rect(x0 + 44 + wpx, y0 + 98, x0 + 62 + wpx, y0 + 164, 255)
                kd, ks = self.since("key")
                if kd < .1:
                    self.cv.ring((x0 + 44 + wpx, y0 + 130), 18 + kd * 500, 150 * (1 - kd / .1), 1.2)
                # hidden checks
                self.mono("HIDDEN CHECKS", x0 + 40, y0 + 232, 20, 160 * pa, tr=8)
                nc = self.env.count("check", self.i)
                for j in range(4):
                    bx = x0 + 330 + j * 62
                    on = j < nc
                    self.cv.poly([(bx, y0 + 204), (bx + 44, y0 + 204), (bx + 44, y0 + 248), (bx, y0 + 248)], (255 if on else 70), 1.6, True)
                    if on:
                        self.cv.poly([(bx + 10, y0 + 227), (bx + 20, y0 + 238), (bx + 35, y0 + 214)], 255, 3.2)
                        self.cv.poly([(bx + 10, y0 + 227), (bx + 20, y0 + 238), (bx + 35, y0 + 214)], 255, 3.2, layer="A")
            if b >= T["passb"]:
                s = t - bt(T["passb"])
                self.slam(self.W("PASS", "mono", 64, 700, 18), 1110, 220, s, .16, 100, 80, "left", tint="A")
                self.mono("PART ONLINE", 1112, 262, 20, 220 * float(eo(prog(s, .15, .4))), tr=10, tint="A")
                self.fx["flash"] = max(self.fx["flash"], .18 * float(np.exp(-s / .06)))
                self.glitch(int(self.pulse("impact", .05) * 4), 2)
            if b >= 25 and b < 26:
                self.big(self.W("Switched on.", "serif", 150, 400), 130, 330, 25, 26, "left")
        elif b < 29:
            idx = int(b - 26)
            xs = [90, 700, 1310]
            labels = ["Locked.", "Bold.", "Alive."]
            for j in range(3):
                if b < 26 + j:
                    continue
                if j == 0:
                    marks, since, kw = ["locked"] * 4, [0] * 4, {}
                elif j == 1:
                    marks, since, kw = ["now", "locked", "locked", "locked"], [0] * 4, {}
                else:
                    s_ = t - bt(28)
                    marks, since, kw = ["done"] * 4, [s_] * 4, {}
                    if s_ < 0:
                        marks, since = ["now"] * 1 + ["locked"] * 3, [0] * 4
                self.dept("boiler", xs[j], 330, 1.75, marks, since, reveal=float(eo(prog(t - bt(26 + j), 0, .22))))
                w = self.fit(labels[j], "serif", 170, 520, 400)
                col = "A" if j == 2 else None
                self.big(w, xs[j] + 20, 780, 26 + j, 29, tint=col, k=k)
                self.mono(["LOOK 01", "LOOK 02", "LOOK 03"][j] + ["  ·  HAIRLINE", "  ·  BREATHING", "  ·  RUNNING"][j], xs[j] + 20, 890, 18, 170, tr=6)
            if b >= 28:
                d = t - bt(28)
                self.shock(1310 + 160 * 1.75, 330 + 100 * 1.75, d, 190, 1100, 2.4, .7)
        else:
            X, Y, SC = 990, 300, 2.75
            marks, since = self.marks_for("boiler", t)
            self.dept("boiler", X, Y, SC, marks, since)
            self.mote(880, 770, 150, True, 1.0)
            self.big(self.W("Every", "serif", 270, 400), 130, 500, 29, 32, k=k)
            self.big(self.W("part.", "serif", 270, 400), 130, 760, 30, 32, k=k)
            self.mono("37 PARTS  ·  9 DEPARTMENTS", 134, 290, 26, 200 * float(eo(prog(t, bt(29.3), bt(29.9)))), tr=14)
            for jj, tb in enumerate((30, 30.5, 31)):
                d = t - bt(tb)
                if 0 <= d < .5:
                    pcx = [X + 140 * SC, X + 268 * SC, X + 103 * SC][jj]
                    pcy = [Y + 58 * SC, Y + 152 * SC, Y + 40 * SC][jj]
                    self.cv.ring((pcx, pcy), 30 + 360 * d, 220 * (1 - d / .5), 2.0, layer="A")
        self.hud()
        self.fx["streak"] = .26 + .3 * k

    def s_mont(self):
        t, b = self.t, self.b
        k, k2 = self.hit(.8)
        i = min(7, int((b - 32) // 2))
        d = sc.MONT[i]
        b0 = 32 + 2 * i
        s = t - bt(b0)
        n_total = i + 2
        self.draw_dust(.6)
        self.scope(1004, 1.0, 110)
        marks, since = self.marks_for(d, t)
        X, Y, SC = 960, 285, 2.9
        self.dept(d, X, Y, SC, marks, since, reveal=float(eio(prog(s, 0, .16))), bright=1.0 + .25 * k)
        # lit pulse rings from the part that just came on
        for j in range(NPARTS[d]):
            tj = self.part_t.get((d, j))
            if tj is not None and 0 <= t - tj < .35:
                q = (t - tj) / .35
                bx = [X + 160 * SC, X + 160 * SC][0]
                self.cv.ring((X + 160 * SC, Y + 120 * SC), 40 + 700 * q, 90 * (1 - q), 1.6, layer="A")
        # department typography
        lines = NAMES[d]
        size = 300 if len(lines) == 1 else 235
        ex = float(prog(t, bt(b0 + 2) - .08, bt(b0 + 2)))
        for li, ln in enumerate(lines):
            w = self.fit(ln, "serif", size, 800, 400)
            y = (700 if len(lines) == 1 else 560 + li * 225)
            self.slam(w, 130, y, s - li * .035, .17, 220, 160, "left", alpha=1 - ex, xb=ex * 150, sx=1 + .02 * k + ex * .5, sy=1 + .02 * k)
        self.mono(f"{i + 2:02d} / 09   ·   {TAGS[d]}", 134, 330, 26, 220 * float(eo(prog(s, .05, .3))) * (1 - ex), tr=12)
        self.cv.line((136, 366), (136 + 560 * float(eio(prog(s, .05, .5))), 366), 120, 1)
        self.mono(CONCEPT[d], 134, 900, 22, 190 * float(eo(prog(s, .15, .45))) * (1 - ex), tr=10)
        if d in BUBBLE:
            icon, txt = BUBBLE[d]
            self.bubble(980, 135, 560, 112, icon, txt, t - bt(b0 + .5), 1 - ex)
        if s < .06:
            self.fx["flash"] = max(self.fx["flash"], .22)
            self.glitch(3, i)
        self.hud()
        self.fx["streak"] = .3 + .3 * k

    def s_rust(self):
        t, b = self.t, self.b
        k, k2 = .0, .0
        # tape stop: everything slows with the music
        self.draw_dust(.4)
        self.scope(1004, .3, 80)
        s = t - bt(48)
        rust_n = int(np.clip((b - 48.2) / .25, 0, 9))
        rset = set(range(rust_n))
        svc = b >= T["svc"]
        st = self.works_state(t, glow=lambda n: .25, rust_set=rset)
        for n in range(9):
            for j in range(NPARTS[DEPT_IDS[n]]):
                pass
        fade_in = float(eo(prog(b, 48, 48.3)))
        self.map(1000, 100, 2.35, st, reveal=1.0, alpha=1.0)
        # shown in amber: the rust
        self.big(self.W("Ignore it.", "serif", 250, 400), 130, 520, 48, 49.5, "left", tint="R")
        self.big(self.W("It rusts.", "serif", 250, 400), 130, 790, 49, 52, "left", tint="R")
        if svc:
            q = float(eo5(prog(t, bt(T["svc"]), bt(T["svc"]) + .2)))
            x0, y0 = 130, 880
            pill = [(x0 + 4, y0), (x0 + 340, y0), (x0 + 344, y0 + 4), (x0 + 344, y0 + 62), (x0 + 340, y0 + 66), (x0 + 4, y0 + 66), (x0, y0 + 62), (x0, y0 + 4)]
            tap = float(prog(t, bt(51.5), bt(51.5) + .1))
            self.cv.poly(pill, 240 * q, 2.4, True)
            self.cvR.poly(pill, 255 * q, 2.4, True)
            self.mono("SERVICE", x0 + 172, y0 + 43, 28, 255 * q, "center", tr=14, tint="R")
            if tap > 0:
                self.cv.rect(x0, y0, x0 + 344, y0 + 66, 90 * (1 - tap * .3))
            self.cv.ring((x0 + 172, y0 + 33), 20 + 140 * (self.pulse("svc", .15)), 200 * self.pulse("svc", .15), 2)
        self.fx["bloom"] = .35
        self.fx["grain"] = .02 + .01 * float(np.sin(self.i * 3.7))
        self.fx["ca"] = 1.5 * (1 - prog(b, 48, 50))
        if b >= 51:
            q = (b - 51)
            self.cv.ring((CX, 560), 30 + 1400 * q ** 3, 120 * q, 1.6)
            self.glitch(int(self.pulse("snare", .06) * 3), 5)
        if self.t >= bt(51.85):
            self.cv.clear()
            self.cvR.clear()
        self.hud()

    def s_final(self):
        t, b = self.t, self.b
        k, k2 = self.hit(1.0)
        s = t - bt(52)
        self.draw_dust(.8)
        self.scope(1004, 1.2, 140)
        self.shock(1420, 540, s, 240, 3000, 3.2, .9)
        cascade = lambda n: float(eo(prog(t, bt(52.5 + n * .25), bt(52.5 + n * .25) + .3)))

        def glow(n):
            g = cascade(n)
            if 56 <= b < 58.5:
                g = max(g, .9 * float(np.exp(-max(0.0, t - bt(56 + n * .25)) / .12)) * (t >= bt(56 + n * .25)))
            return g * (.55 + .45 * k) if g > 0 else 0.0
        st = self.works_state(t, glow=glow, flow_all=1.0, full=True)
        for n in range(9):
            st[n]["flow"] = cascade(n)
            if b >= 52.5 + n * .25:
                st[n]["marks"] = ["done"] * NPARTS[DEPT_IDS[n]]
                st[n]["since"] = [max(0.0, t - bt(52.5 + n * .25)) + 3.0] * NPARTS[DEPT_IDS[n]]
        alpha = 1.0 if b < 60 else (.55 if b < 64 else .3)
        self.map(1000, 100, 2.35, st, 1.0, alpha)
        if b < 56:
            lines = [("Wake", 52, 380), ("the", 53, 640), ("Works.", 54, 900)]
            for w_, sb_, y_ in lines:
                self.big(self.W(w_, "serif", 290, 400), 130, y_, sb_, 56, "left", k=k, tint="A" if w_ == "Works." else None)
        elif b < 58:
            self.big(self.W("9", "serif", 690, 400), 130, 760, 56, 58, "left", k=k)
            self.mono("DEPARTMENTS", 570, 640, 26, 230 * float(eo(prog(t, bt(56.2), bt(56.7)))), tr=10)
            self.mono("ONE DROWNED COMPANY", 602, 690, 18, 170 * float(eo(prog(t, bt(56.5), bt(57))), ), tr=6)
        elif b < 60:
            self.big(self.W("37", "serif", 640, 400), 120, 760, 58, 60, "left", k=k, tint="A")
            self.mono("PARTS", 600, 640, 26, 230 * float(eo(prog(t, bt(58.2), bt(58.7)))), tr=10)
            self.mono("EACH A SMALL PYTHON JOB", 642, 690, 18, 170 * float(eo(prog(t, bt(58.5), bt(59))), ), tr=5)
        elif b < 62:
            self.big(self.W("Real", "serif", 220, 400), 130, 350, 60, 62, "left", k=k)
            self.big(self.W("Python.", "serif", 220, 400), 130, 560, 60, 62, "left", k=k)
            n_arp = self.env.count("arp", self.i) - self.env.count("arp", int(bt(60) * 30) - 1)
            frac = float(np.clip((n_arp + 2) / 9.0, 0, 1))
            R_ = int(frac * len(VALVE))
            rr = np.random.default_rng(self.i * 13 + 5)
            pool = list("01{}[]()<>=:+-*/%#_.,;|")
            lines_ = VALVE.split("\n")
            pos = 0
            for li, ln in enumerate(lines_):
                seg = []
                for ci, ch in enumerate(ln):
                    idx = pos + ci
                    seg.append(ch if idx < R_ else (pool[int(rr.integers(0, len(pool)))] if idx < R_ + 8 and ch != " " else " "))
                pos += len(ln) + 1
                tx = "".join(seg)
                if tx.strip():
                    self.text(self.W(tx, "mono", 34, 400, 0), 134, 745 + li * 46, "left", .95)
            self.mono("FROM THE SONAR DECK  ·  PART 02", 134, 690, 18, 150, tr=8)
        elif b < 64:
            self.big(self.fit("No manuals.", "serif", 200, 780, 400), 130, 400, 62, 64, "left", k=k)
            self.big(self.fit("Only thoughts.", "serif", 200, 780, 400), 130, 610, 63, 64, "left", k=k)
            for j, (ic, tx) in enumerate((("flame", "Cold. Say something."), ("search", "Yes or no?"), ("clock", "Never solve it twice."))):
                self.bubble(130 + j * 70, 770 + j * 0 if False else 800 + j * 0, 540, 100, ic, tx, t - bt(63.0 + j * .25), 1.0) if False else None
            for j, (ic, tx) in enumerate((("flame", "Cold. Say something."), ("search", "Yes or no?"))):
                self.bubble(130, 740 + j * 118, 470 if j == 0 else 330, 92, ic, tx, t - bt(63.0 + j * .5), 1.0)
        else:
            lines = [("Wake", 64, 340), ("every", 65, 620), ("machine.", 66, 900)]
            for w_, sb_, y_ in lines:
                self.big(self.W(w_, "serif", 290, 400), 130, y_, sb_, 68 if w_ != "machine." else 67.8, "left", k=k, tint="A" if w_ == "machine." else None)
        if self.t >= bt(67.75):
            self.cv.clear()
            self.cvR.clear()
        self.hud()
        self.fx["streak"] = .3 + .3 * k

    def s_end(self):
        t, b = self.t, self.b
        k, k2 = self.hit(1.0)
        s = t - bt(68)
        self.shock(CX, 540, s, 255, 3200, 3.4, 1.0)
        self.draw_dust(.7)
        self.gear(CX, 590, 620, 28, 60, (b - 68) * .05, v=34 + 30 * k)
        self.mark(150, 140, .5, 190, float(eo(prog(s, .2, .8))))
        self.mono("NOCTILUCA", 300, 148, 22, 190, tr=12)
        w = self.fit("MACHINE", "serifup", 360, 1640, 500, 26)
        self.slam(w, CX, 640, s, .28, 260, 200, "center", sx=1 + .02 * k, sy=1 + .02 * k)
        self.big(self.W("The Sunken Works", "serif", 120, 400), CX, 790, 69, None, "center")
        a = float(eo(prog(t, bt(70), bt(70.8))))
        self.mono("NOCTILUCAPY.GITHUB.IO/MACHINE", CX, 905, 36, 235 * a, "center", tr=14)
        self.cv.line((CX - 560 * a, 840), (CX + 560 * a, 840), 110, 1.2)
        lit = t < bt(74.5)
        self.mote(1640, 930, 120, lit, 1.0)
        self.scope(1010, .5, 110)
        self.fx["streak"] = .35 + .3 * k
        fo = prog(t, bt(74.0), sc.OUT_DUR)
        self.fx["fade"] = 1 - float(eio(fo)) * .96

    def frame(self, i):
        self.begin(i)
        b = self.b
        if b < 8:
            self.s_intro()
        elif b < 16:
            self.s_title()
        elif b < 32:
            self.s_loop()
        elif b < 48:
            self.s_mont()
        elif b < 52:
            self.s_rust()
        elif b < 68:
            self.s_final()
        else:
            self.s_end()
        return self.post.run(self.cv, self.cvR, self.fx)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--save")
    ap.add_argument("--sheet")
    ap.add_argument("--out", default="sheet.png")
    ap.add_argument("--frames")
    ap.add_argument("--noaudio", action="store_true")
    ap.add_argument("--crf", type=int, default=21)
    a = ap.parse_args()
    P = Promo(a.width, audio=not a.noaudio or bool(a.save))
    if a.sheet:
        beats = [float(x) for x in a.sheet.split(",")]
        tiles = []
        for bb in beats:
            fr = min(sc.OUT_FRAMES - 1, int(round(bb * sc.FB)))
            P.i = fr
            img = P.frame(fr)
            tiles.append(cv2.resize(img[:, :, ::-1], (640, 360), interpolation=cv2.INTER_AREA))
            cv2.putText(tiles[-1], f"b{bb}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 255, 255), 1)
        cols = 3
        rows = [np.concatenate(tiles[r:r + cols] + [np.zeros_like(tiles[0])] * (cols - len(tiles[r:r + cols])), 1) for r in range(0, len(tiles), cols)]
        cv2.imwrite(a.out, np.concatenate(rows, 0))
        return
    if a.save:
        wav = Path(a.save).with_suffix(".wav")
        sc.write_wav(wav, P.mix)
        i0, i1 = (0, sc.OUT_FRAMES) if not a.frames else [int(x) for x in a.frames.split(":")]
        out = c.FFOut(a.save, 30, a.crf, audio=wav, preset="slow")
        t0 = time.time()
        for i in range(i0, i1):
            out.write(P.frame(i))
            if i % 60 == 0:
                print(f"frame {i}/{i1}  {time.time() - t0:.0f}s", flush=True)
        out.close()
        print("done", time.time() - t0)


if __name__ == "__main__":
    main()
