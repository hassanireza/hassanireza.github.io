"""HADOPSALM promo: 30.000 s, 1280x720 @ 60 fps. A vertical descent from 0 to 11 000 m, in the app's own design system.

    python hadopsalm_promo.py --save hadopsalm-promo.mp4           # full render, muxed with the score (about 3 minutes)
    python hadopsalm_promo.py --sheet 2,6,12,17 --out sheet.png

Everything is drawn from the app's tokens (void / charcoal / bone / fog / ash / silver / bright / dim, ok / warn / bad),
its own icon paths (js/core/icons.js -> assets/hadopsalm_icons.json), its fonts (Cormorant Garamond italic for voice,
JetBrains Mono for readouts) and its components (cards r=14, eyebrows, status pills, the glyph rail, the Wire, Jar and
Bench panels). 144 BPM at 60 fps: one beat = 25 frames. Sound and picture read the same event list (hp_score).
Where Machine moved sideways with slams, this one only goes DOWN: words rise in, then sink out; the world scrolls up.
"""
import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

import hp_score as sc
import hp_geom as art
import nc_core as c
from nc_core import G, draw_word, eo, eo5, eio, prog, lerp

HERE = Path(__file__).resolve().parent
B = sc.BEAT
bt = sc.bt
TB = sc.TB
OK = np.array([154, 184, 164], np.float32)
WARN = np.array([201, 180, 140], np.float32)
BAD = np.array([192, 131, 121], np.float32)
ICON_SRC = json.loads((HERE / "assets" / "hadopsalm_icons.json").read_text())
_ICON = {}
CX = 1010.0


def icon_polys(name):
    if name not in _ICON:
        _ICON[name] = art._path_polys(ICON_SRC[name])
    return _ICON[name]


def frame_of(b):
    return int(round(b * sc.FB))


class Post3(c.Post):
    """shared post chain + three token tints (ok, warn, bad) driven by their own masks."""

    def run(self, cv, masks, fx):
        H, W, u = G.H, G.W, G.u
        L = cv.L
        mk = [cv.A] + [m.L for m in masks]
        zoom, sh = fx.get("zoom", 1.0), fx.get("shake", (0.0, 0.0))
        if abs(zoom - 1) > 1e-3 or sh != (0.0, 0.0):
            M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, zoom)
            M[0, 2] += sh[0] * u
            M[1, 2] += sh[1] * u
            L = cv2.warpAffine(L, M, (W, H), flags=cv2.INTER_LINEAR)
            mk = [cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR) for m in mk]
        gl = fx.get("glitch", [])
        if gl:
            L = L.copy()
            mk = [m.copy() for m in mk]
            for (y0, h, dx) in gl:
                y0, h, dx = int(y0 * u), int(h * u), int(dx * u)
                if h > 0 and y0 + h <= H:
                    for x in [L] + mk:
                        x[y0:y0 + h] = np.roll(x[y0:y0 + h], dx, axis=1)
        Lt = L
        for m in mk:
            Lt = np.maximum(Lt, m * .85).astype(np.uint8)
        f = Lt.astype(np.float32) * (1 / 255.0)
        b, st = fx.get("bloom", .5), fx.get("streak", .2)
        q = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        q2 = cv2.resize(q, (max(2, W // 16), max(2, H // 16)), interpolation=cv2.INTER_AREA)
        f += cv2.resize(cv2.GaussianBlur(q, (0, 0), 2.2), (W, H)) * (.9 * b) + cv2.resize(cv2.GaussianBlur(q2, (0, 0), 2.0), (W, H)) * (1.6 * b)
        if st > 0:
            hi = np.clip(q - .55, 0, None)
            k = max(3, int(W / 4 * .35)) | 1
            f += cv2.resize(cv2.GaussianBlur(cv2.blur(hi, (1, k)), (0, 0), 1.2), (W, H)) * (st * 2.0)     # vertical streaks: light falls
        f += self.bg
        fl = fx.get("flash", 0.0)
        if fl > 0:
            f += fl * (.55 + .3 * self.vig)
        f *= self.vig
        ox, oy = int(self.rng.integers(0, W)), int(self.rng.integers(0, H))
        f += self.noise[oy:oy + H, ox:ox + W] * fx.get("grain", .012) * (.4 + .6 * np.clip(1 - f, 0, 1))
        f = np.clip(f, 0, 1.0)
        rgb = c.LUT[(f * 255 + self.dither).clip(0, 255).astype(np.uint8)].astype(np.float32)
        for mask, tint in zip(mk, (OK, WARN, BAD)):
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


KEYS = ["'", '"', "<", ">", "/", "(", ")", ";", "=", "{", "}", "`", "\\", "-"]
WIRE = [("GET", "/vault", 403, "bad", "FORBIDDEN"), ("GET", "/robots.txt", 200, "ok", "OK"), ("GET", "/vault/keys", 302, "warn", "FOUND"),
        ("POST", "/login", 200, "ok", "OK"), ("GET", "/vault/1", 403, "bad", "FORBIDDEN")]
BENCH = [("BASE64", "Hello hadal"), ("HEX", "53 47 56 73 62 47"), ("BINARY", "01010011 01000111"), ("URL", "SGVsbG8gaGFkYWw%3D"),
         ("ROT13", "FTIfO8tnaGFkYWw="), ("ROT47", "$gE8yN;?DSE8~F6="), ("ATBASH", "HTEhY8tzSGFkYWw="), ("MORSE", "... --. ...- ..."),
         ("CHAR CODES", "83 71 86 115 98 71"), ("REVERSE", "=wWYkFGa8bGVHUS"), ("CAESAR +3", "VJYvH8jqVJIngZz="), ("UTF-8", "SGVsbG8gaGFkYWw=")]


class HP:
    def __init__(self, audio=True):
        c.setup(1280)
        self.ev = sc.build_events()
        self.env = c.Env(sc.OUT_FRAMES, self.ev, fps=sc.FPS)
        self.cv, self.cvW, self.cvD, self.cvS = c.Canvas(), c.Canvas(), c.Canvas(), c.Canvas()
        self.post = Post3()
        self.words = {}
        r = np.random.default_rng(9)
        n = 320
        self.dust = dict(x=r.random(n) * 1920, y=r.random(n) * 1080, vx=(r.random(n) - .5) * 6, z=r.random(n), ph=r.random(n) * 6.28)
        self.mix, self.stems = sc.render(self.ev) if audio else (None, None)
        self.benv = sc.frame_env(self.stems["sub"]) if audio else np.zeros(sc.OUT_FRAMES)
        # depth + scroll are functions of the beat, precomputed per frame
        keys = [(0, 0), (6.5, 0), (8, 3), (15.9, 8), (16, 8), (24, 200), (32, 1000), (40, 4000), (48, 7000), (61.5, 11000), (72, 11000)]
        self.keys = keys
        sp = lambda b: (.12 if b < 6.5 else (lerp(.12, 1.0, float(eio(prog(b, 6.5, 16)))) if b < 16 else
                        (1.5 if b < 32 else (.55 if b < 40 else (lerp(1.0, 2.4, prog(b, 40, 48)) if b < 48 else (2.6 if b < 64 else .25))))))
        bs = np.arange(sc.OUT_FRAMES) / sc.FB
        self.scroll = np.cumsum([sp(b) for b in bs]) / sc.FB * 260
        self.i, self.t, self.b = 0, 0.0, 0.0

    # ------------------------------------------------------------- helpers
    def depth(self, b):
        b = math.floor(b * 2) / 2.0
        for (b0, d0), (b1, d1) in zip(self.keys[:-1], self.keys[1:]):
            if b <= b1:
                return int(lerp(d0, d1, float(eio(prog(b, b0, b1)))) if b1 > b0 else d1)
        return 11000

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

    def tc(self, tint):
        return {None: (self.cv, "L"), "ok": (self.cv, "A"), "warn": (self.cvW, "L"), "bad": (self.cvD, "L")}[tint]

    def text(self, w, x, y, align="left", a=1.0, tint=None, **kw):
        cv_, layer = self.tc(tint)
        draw_word(cv_, w, x, y, align, alpha=a, layer=layer, **kw)

    def mono(self, text, x, y, size=22, v=170, align="left", tr=6.0, tint=None, wght=400):
        self.text(self.W(text, "mono", size, wght, tr), x, y, align, v / 255.0, tint)

    def eyebrow(self, text, x, y, v=150, tint=None, align="left"):
        self.mono(text.upper(), x, y, 17, v, align, 5.0, tint)

    def kin(self, w, x, y, b_in, b_out=None, align="left", tint=None, k=0.0, stag=.028, rise=96, a=1.0, dur=.34, ex=.2):
        """words RISE in letter by letter on the beat, then SINK out downward: the motion language of this video."""
        t = self.t
        s = t - bt(b_in)
        if s < 0:
            return
        n = w.n
        dy, al = [], []
        for i in range(n):
            p = float(prog(s - i * stag, 0, dur))
            dy.append((1 - float(eo5(p))) * rise)
            al.append(float(np.clip(p * 3, 0, 1)))
        e = 0.0
        if b_out is not None:
            e = float(prog(t, bt(b_out) - ex, bt(b_out)))
            if e >= 1:
                return
            dy = [d + e * e * 120 + i * e * 10 for i, d in enumerate(dy)]
        cv_, layer = self.tc(tint)
        draw_word(cv_, w, x, y, align, alpha=a * (1 - e), dy=dy, a=al, layer=layer, blur=e * 26 + (1 - min(1, s / .12)) * 18, sx=1 + .012 * k, sy=1 + .012 * k + e * .25)

    def pill(self, label, x, y, tint=None, v=235, size=22, a=1.0, align="left"):
        w = self.W(label, "mono", size, 500, 3.0)
        wd = c.text_width(w)
        h = size + 18
        x0 = x if align == "left" else x - wd - 28
        pts = art._rect_pts(x0, y - h + 7, wd + 28, h, h / 2)
        cv_, layer = self.tc(tint)
        cv_.poly(pts, v * a * (.9 if tint else .5), 1.8, True, layer)
        self.text(w, x0 + 14, y - 4, "left", a * v / 255.0, tint)
        return wd + 28

    def panel(self, x, y, w, h, r=14, edge=80, fill=13, tint=None, a=1.0):
        pts = art._rect_pts(x, y, w, h, r)
        self.cv.fill_poly(pts, int(fill * a))
        self.cv.fill_poly(pts, 0, "A")
        self.cvW.fill_poly(pts, 0)
        self.cvD.fill_poly(pts, 0)
        cv_, layer = self.tc(tint)
        cv_.poly(pts, edge * a, 1.8, True, layer)

    def icon(self, name, cx, cy, size, v=235, th=1.9, tint=None, a=1.0):
        cv_, layer = self.tc(tint)
        k = size / 24.0
        for P, cl in icon_polys(name):
            pts = np.stack([cx + (P[:, 0] - 12) * k, cy + (P[:, 1] - 12) * k], 1)
            cv_.poly(pts, v * a, max(1.6, min(7.0, th * k * .6)), cl, layer)

    def glitch(self, n, seed=0):
        r = np.random.default_rng(self.i * 31 + seed)
        for _ in range(n):
            self.fx["glitch"].append((int(r.integers(0, 1000)), int(r.integers(8, 60)), int(r.integers(-120, 120))))

    def shock(self, cx, cy, age, v=230, speed=2600., th=3., life=.9, tint=None):
        if 0 <= age <= life:
            r, k = age * speed, 1 - age / life
            cv_, layer = self.tc(tint)
            cv_.ring((cx, cy), r, v * k, th * (1 + 2 * k), layer=layer)
            cv_.ring((cx, cy), r * .84, v * k * .5, th, layer=layer)

    def hit(self, amt=1.0):
        k = max(self.pulse("kick", .16, "four"), self.pulse("kick", .16, "build") * .6)
        k2 = self.pulse("impact", .3)
        self.fx["zoom"] *= 1 + (.012 * k + .045 * k2) * amt
        sh = 3.5 * k * amt + 12 * k2
        self.fx["shake"] = (float(np.sin(self.i * 1.7) * sh * .6), float(np.sin(self.i * 3.9) * sh))
        self.fx["ca"] = max(self.fx["ca"], 1.0 * k + 3.4 * k2)
        d, s = self.since("impact")
        self.fx["flash"] = max(self.fx["flash"], s * float(np.exp(-d / .06)) * .8)
        return k, k2

    def snow(self, gain=1.0):
        d, t, u = self.dust, self.t, G.u
        sp = (self.scroll[self.i] - self.scroll[max(0, self.i - 1)]) * sc.FPS
        y = (d["z"] * 1080 * 3 - self.scroll[self.i] * (.25 + d["z"] * 1.1)) % 1080
        x = (d["x"] + d["vx"] * t) % 1920
        v = (28 + 170 * d["z"] ** 2) * (.55 + .45 * np.sin(t * 1.1 + d["ph"] * 3)) * gain
        xi, yi = np.clip((x * u).astype(int), 0, G.W - 1), np.clip((y * u).astype(int), 0, G.H - 1)
        np.maximum.at(self.cv.L, (yi, xi), v.astype(np.uint8))
        if sp > 600:                                                        # streak the snow when we plunge
            for k in range(0, len(x), 3):
                if d["z"][k] > .5:
                    self.cv.line((x[k], y[k]), (x[k], y[k] + min(90, sp * .05) * d["z"][k]), 60 * d["z"][k], 1)

    def hud(self, chapter="", show_depth=True, ruler=True):
        i = self.i
        D = self.depth(self.b)
        if ruler:
            x0 = 118
            self.cv.line((x0, 130), (x0, 960), 56, 1.4)
            off = self.scroll[i] % 36
            mpp = max(.08, D * .0006)
            for k in range(-1, 24):
                y = 130 + k * 36 + (36 - off)
                if 130 <= y <= 960:
                    big = ((k + int(self.scroll[i] // 36)) % 5) == 0
                    self.cv.line((x0 - (14 if big else 7), y), (x0, y), 120 if big else 55, 1.4)
                    if big:
                        val = int(D + (y - 545) * mpp)
                        if 0 <= val <= 11000:
                            self.mono(f"{val}", x0 - 22, y + 5, 13, 105, "right", 1.0)
            self.cv.disc((x0, 545), 7, 255)
            self.cv.ring((x0, 545), 15 + 5 * self.pulse("kick", .12), 200, 1.6)
            self.cv.line((x0 + 14, 545), (x0 + 60, 545), 200, 1.6)
        self.mono("HADOPSALM", 200, 84, 19, 150, tr=11)
        if chapter:
            self.mono(chapter, 1824, 84, 19, 150, "right", tr=9)
        if show_depth:
            self.eyebrow("DEPTH", 200, 962, 110)
            self.mono(f"{D:05d} M", 200, 1010, 46, 235, tr=4, wght=500)
            self.cv.rect(430, 996, 430 + 360 * min(1, D / 11000.0), 1000, 220)
            self.cv.rect(430, 996, 430 + 360 * min(1, D / 11000.0), 1000, 255, "A")
            self.cv.line((430, 998), (790, 998), 40, 1)

    def zone(self, b, name, rng_, roman):
        """a stratum line sweeps up the frame as a chapter begins."""
        s = self.b - b
        if 0 <= s < 1.6:
            y = lerp(1000, 120, float(eio(prog(s, 0, 1.4))))
            a = 1 - float(prog(s, 1.1, 1.6))
            self.cv.line((190, y), (1830, y), 150 * a, 1.6)
            self.mono(f"{roman}  ·  {name.upper()}  ·  {rng_}", 1824, y - 14, 18, 200 * a, "right", tr=8)

    # ------------------------------------------------------------- scenes
    def begin(self, i):
        self.i, self.t = i, i / sc.FPS
        self.b = self.t / B
        for k in (self.cv, self.cvW, self.cvD):
            k.clear()
        self.fx = dict(bloom=.5, streak=.22, ca=0.0, grain=.012, flash=0.0, zoom=1.0, shake=(0.0, 0.0), glitch=[], fade=1.0)

    def s_intro(self):
        t, b = self.t, self.b
        self.fx["fade"] = float(eo(prog(t, 0, .5)))
        self.snow(.7)
        k = self.pulse("boom", .25)
        # the surface, a hairline that breathes with the sub
        sy_ = lerp(330, -200, float(eio(prog(b, 6.4, 8.0))))
        xs = np.linspace(190, 1830, 160)
        ys = sy_ + (5 + 26 * float(self.benv[self.i])) * np.sin(xs / 61 + t * 3.1) * np.sin(np.pi * (xs - 190) / 1640)
        self.cv.poly(np.stack([xs, ys], 1), 130, 1.8)
        for q in range(3):
            self.cv.poly(np.stack([xs, ys + 14 * (q + 1) + 4 * np.sin(xs / 40 + t * 2 + q)], 1), 50 - 14 * q, 1.2)
        # the cord and its weight descend from the top
        wy = lerp(-40, 330 - 110, float(eo5(prog(t, 0, 1.6)))) if b < 6.4 else lerp(220, 1150, float(eio(prog(b, 6.4, 8.0))) ** 1.4)
        self.cv.line((CX, -20), (CX, wy), 150, 1.8)
        self.cv.disc((CX, wy + 14), 13, 255)
        self.cv.disc((CX, wy + 14), 7, 255, "A")
        d, s = self.since("ping")
        if d < 1.4 and b < 8:
            self.cv.ring((CX, wy + 14), 20 + d * 520, 190 * s * (1 - d / 1.4) ** 1.5, 1.8, layer="A")
            self.cv.ring((CX, wy + 14), 20 + d * 520 * .72, 100 * s * (1 - d / 1.4) ** 1.5, 1.2)
        words = [("Hymns", 2, 4), ("from the", 4, 6), ("hadal dark.", 6, 8)]
        for txt, bi, bo in words:
            w = self.fit(txt, "serif", 330, 1560, 400)
            self.kin(w, CX, 640, bi, bo, "center", k=k)
        self.mono("0 M", 200, 1010, 46, 235 * float(eo(prog(t, bt(.4), bt(1.4)))) * (1 - float(prog(b, 6.4, 7.2))), tr=4, wght=500)
        self.eyebrow("SURFACE", 200, 962, 110 * float(eo(prog(t, bt(.4), bt(1.4)))) * (1 - float(prog(b, 6.4, 7.2))))
        if b >= 6.4:
            self.hud("", True, True)
        self.fx["streak"] = .1 + .5 * float(prog(b, 6.4, 8))

    def s_build(self):
        t, b = self.t, self.b
        k, k2 = self.hit(.6)
        self.snow(1.0)
        self.hud("PRE-DESCENT")
        q = float(prog(b, 8, 16))
        if b > 12:
            self.cv.ring((CX, 545), 40 + 1200 * (q ** 3), 70 * q, 1.4)
        stats = [(8, 10, "4", "DESCENTS"), (10, 12, "30", "LEVELS"), (12, 14, "11 000", "METRES OF DARK"), (14, 15.9, "0", "SPOILERS")]
        for bi, bo, num, lab in stats:
            if bi <= b < bo + .01:
                sz = 560 if len(num) < 4 else 400
                w = self.fit(num, "mono", sz, 800, 500)
                self.kin(w, 240, 700, bi, bo, "left", k=k, rise=140)
                self.text(w, 240, 700, "left", .3 * float(eo(prog(t - bt(bi), .1, .5))) * (1 - float(prog(t, bt(bo) - .2, bt(bo)))), stroke=3, dy=0)
                self.mono(lab, 250, 790, 30, 225 * float(eo(prog(t - bt(bi), .12, .45))) * (1 - float(prog(t, bt(bo) - .2, bt(bo)))), tr=16)
        # chapter cards of the Strata screen climb in, one per beat
        rows = [("I", "Drift", "0 – 200 m"), ("II", "Keepers", "200 – 1000 m"), ("III", "Brine", "1000 – 4000 m"), ("IV", "Relay", "4000 – 11000 m")]
        x0, w_ = 1130, 690
        for j, (rn, nm, rg) in enumerate(rows):
            bi = 9 + j * 1.5
            p = float(eo5(prog(t - bt(bi), 0, .4)))
            if p <= 0:
                continue
            y0 = 190 + j * 190 + (1 - p) * 140
            ex = float(prog(b, 15.5, 15.95))
            self.panel(x0, y0 + ex * 90, w_, 160, 14, 44, 10, a=p * (1 - ex))
            self.text(self.W(rn, "serif", 74, 400), x0 + 36, y0 + 98 + ex * 90, "left", .94 * p * (1 - ex))
            self.text(self.W(nm, "serif", 66, 400), x0 + 170, y0 + 82 + ex * 90, "left", .94 * p * (1 - ex))
            self.mono(rg.upper(), x0 + 172, y0 + 130 + ex * 90, 19, 150 * p * (1 - ex), tr=5)
            self.icon("arrow", x0 + w_ - 60, y0 + 80 + ex * 90, 36, 150 * p * (1 - ex))
        self.glitch(int(self.pulse("snare", .05) * 2.5 * q))
        self.fx["streak"] = .25 + .5 * q
        self.fx["ca"] = max(self.fx["ca"], 5 * q ** 3)
        if self.t >= bt(15.88):
            for kk in (self.cv, self.cvW, self.cvD):
                kk.clear()

    def s_drop1(self):
        t, b = self.t, self.b
        k, k2 = self.hit(1.0)
        self.snow(1.1)
        s = t - bt(16)
        if b < 18:
            self.hud("", True)
            self.shock(CX, 540, s, 240, 2800, 3.4, .9)
            self.cv.line((CX, -20), (CX, 120 + 40 * float(eo5(prog(s, 0, .12)))), 150, 1.8)
            w = self.fit("Hadopsalm", "serif", 380, 1560, 400)
            self.kin(w, CX, 600, 16, 18, "center", k=k, stag=.012, rise=120)
            self.mono("HYMNS FROM THE HADAL DARK", CX, 770, 28, 220 * float(eo(prog(s, .25, .6))) * (1 - float(prog(t, bt(18) - .2, bt(18)))), "center", tr=22)
            self.cv.line((CX - 520 * float(eio(prog(s, .1, .9))), 822), (CX + 520 * float(eio(prog(s, .1, .9))), 822), 110, 1.4)
        elif b < 24:
            self.drift(k)
        else:
            self.keepers(k)
        self.fx["streak"] = .25 + .3 * k

    def drift(self, k):
        t, b = self.t, self.b
        self.hud("I  ·  DRIFT  ·  0 – 200 M")
        self.zone(18, "Drift", "0 – 200 M", "I")
        self.kin(self.fit("Drift.", "serif", 330, 700, 400), 210, 560, 18, 24, k=k)
        self.eyebrow("Chapter I  ·  sunlit to twilight", 214, 250, 160 * float(eo(prog(t, bt(18.2), bt(18.7)))))
        self.mono("LENS · SOURCE · WIRE · JAR", 214, 730, 22, 200 * float(eo(prog(t, bt(18.5), bt(19)))), tr=8)
        # the browser card
        p = float(eo5(prog(t, bt(18), bt(18.6))))
        px, py, pw, ph = 960, 160 + (1 - p) * 120, 870, 800
        self.panel(px, py, pw, ph, 14, 46, 9, a=p)
        self.icon("back", px + 42, py + 52, 30, 150 * p)
        self.icon("reload", px + 96, py + 52, 28, 150 * p)
        pill = art._rect_pts(px + 140, py + 24, pw - 190, 56, 28)
        self.cv.poly(pill, 70 * p, 1.6, True)
        self.icon("lock", px + 182, py + 52, 24, 170 * p)
        self.mono("lantern.hadal/shore", px + 214, py + 62, 26, 245 * p, tr=2)
        self.cv.line((px, py + 104), (px + pw, py + 104), 40 * p, 1.4)
        # page body: quiet lines of text, and a hidden ink revealed by the lens
        body = ["The shore keeps a ledger of the tides.", "Nothing here is written for you.", "Walk the sand and look again.", "Some ink only answers to light."]
        for j, ln in enumerate(body):
            self.mono(ln, px + 50, py + 190 + j * 62, 27, 150 * p, tr=1.2)
        if b >= 19:
            lp_ = float(prog(b, 19, 21.2))
            cx_, cy_ = lerp(px + 130, px + 640, float(eio(lp_))), py + 330 + 30 * math.sin(lp_ * 6.0)
            found = b >= 21
            self.icon("lens", px + pw - 70, py + 52, 30, 235, tint="ok", a=float(eo(prog(b, 19, 19.4))))
            self.cvS.clear()
            hw = self.W("KEY-7F3A", "mono", 56, 600, 4)
            draw_word(self.cvS, hw, px + 80, py + 560, "left", alpha=1.0)
            m = np.zeros((G.H, G.W), np.float32)
            cv2.circle(m, (int(cx_ * G.u), int(cy_ * G.u + 230 * G.u)), int(120 * G.u), 1.0, -1, cv2.LINE_AA)
            m = cv2.GaussianBlur(m, (0, 0), 14 * G.u)
            if found:
                m[:] = 1.0
            ink = (self.cvS.L.astype(np.float32) * m).astype(np.uint8)
            np.maximum(self.cv.A, ink, out=self.cv.A)
            self.cv.ring((cx_, cy_ + 230), 120, 150 * (1 - found) * float(eo(prog(b, 19, 19.4))), 1.6, layer="A")
            if found:
                self.pill("FOUND", px + pw - 40, py + 640, "ok", 245, 24, float(eo5(prog(t, bt(21), bt(21.3)))), "right")
                d = t - bt(21)
                self.shock(px + 380, py + 560, d, 200, 900, 2, .7, "ok")
        # source rows
        src = [("12", '<main class="shore">'), ("13", "  <!-- keeper: the key is in the wire -->"), ("14", '  <p data-hold="tide">'), ("15", '  <meta name="next" content="/vault">'), ("16", "</main>")]
        for j, (ln, code) in enumerate(src):
            tj = 22 + j * .25
            if b >= tj:
                a = float(eo(prog(t, bt(tj), bt(tj) + .12)))
                yy = py + 700 + (j - 2) * 0 + j * 0
                if j == 0:
                    self.panel(px + 24, py + 660, pw - 48, 120, 10, 40, 6, a=a)
                    self.icon("source", px + 64, py + 690, 26, 200, a=a)
                yj = py + 692 + (j % 3) * 0
        if b >= 22:
            a = float(eo(prog(t, bt(22), bt(22.4))))
            self.panel(px + 24, py + 640, pw - 48, 140, 10, 46, 6, a=a)
            self.eyebrow("source", px + 52, py + 672, 150 * a)
            self.icon("source", px + pw - 70, py + 668, 26, 190 * a)
            vis = [x for j, x in enumerate(src) if b >= 22 + j * .25]
            for j, (ln, code) in enumerate(vis[-3:]):
                hot = "keeper" in code
                self.mono(f"{ln}", px + 52, py + 712 + j * 30, 20, 110, tr=1)
                self.mono(code[:40], px + 100, py + 712 + j * 30, 21, 245 if hot else 170, tr=.3, tint="ok" if hot else None)
        if b >= 23.5:
            a = float(eo5(prog(t, bt(23.5), bt(23.8))))
            self.pill("POCKET  +1", px + pw - 40, py + 150, "ok", 245, 24, a, "right")
            self.icon("pin", px + pw - 70, py + 210, 30, 235, tint="ok", a=a)

    def keepers(self, k):
        t, b = self.t, self.b
        self.hud("II  ·  KEEPERS  ·  200 – 1000 M")
        self.zone(24, "Keepers", "200 – 1000 M", "II")
        self.kin(self.fit("Keepers.", "serif", 300, 700, 400), 210, 560, 24, 26, k=k)
        self.kin(self.fit("Edit the request.", "serif", 230, 700, 400), 210, 560, 26, 28, k=k)
        self.kin(self.fit("Forge the cookie.", "serif", 230, 700, 400), 210, 560, 28, 31.9, k=k)
        self.eyebrow("Chapter II  ·  twilight", 214, 250, 160 * float(eo(prog(t, bt(24.2), bt(24.7)))))
        self.mono("SOURCE · WIRE · JAR · BENCH", 214, 730, 22, 200 * float(eo(prog(t, bt(24.5), bt(25)))), tr=8)
        px, py, pw = 960, 150, 870
        # wire
        self.panel(px, py, pw, 560, 14, 46, 9)
        self.icon("wire", px + 44, py + 46, 30, 220)
        self.eyebrow("wire", px + 76, py + 53, 190)
        nrows = min(6, 1 + int(max(0, b - 24) // .5)) if b < 29 else 6
        rows = list(WIRE) + [("GET", "/vault/1", 200, "ok", "OK")]
        for j in range(min(len(rows), (nrows if b < 29 else 6) if b >= 24 else 0)):
            if j < 5 and b < 24 + j * .5:
                continue
            if j == 5 and b < 29:
                continue
            tj = 24 + j * .5 if j < 5 else 29
            a = float(eo5(prog(t, bt(tj), bt(tj) + .18)))
            y = py + 112 + j * 72 + (1 - a) * 24
            held = (j == 4 and 27 <= b < 29)
            self.cv.line((px + 24, y + 38), (px + pw - 24, y + 38), 30 * a, 1)
            self.mono(rows[j][0], px + 36, y + 18, 22, 190 * a, tr=3)
            self.mono(rows[j][1], px + 150, y + 18, 28, 245 * a, tr=2)
            st = rows[j][2]
            st_t = "ok" if st == 200 else ("warn" if st == 302 else "bad")
            if j == 4 and b >= 29:
                st_t, st = "ok", 200
            self.pill(str(st), px + pw - 60, y + 24, st_t, 250, 24, a, "right")
            if held:
                self.cvW.poly(art._rect_pts(px + 20, y - 14, pw - 40, 62, 10), 255 * a, 2.2, True)
                self.pill("HELD", px + pw - 230, y + 24, "warn", 250, 22, 1.0, "right")
        if 27 <= b < 29.9:
            a = float(eo(prog(t, bt(27), bt(27.4))))
            self.panel(px, py + 590, pw, 190, 14, 46, 9, a=a, tint="warn")
            self.eyebrow("edit held request", px + 36, py + 636, 190 * a, tint="warn")
            self.mono("X-Role:", px + 36, py + 706, 30, 170 * a, tr=3)
            sw = float(prog(b, 28, 28.8))
            val = "guest" if sw < .5 else "admin"
            self.mono(val, px + 200, py + 706, 30, 245 * a, tr=3, tint="warn" if sw >= .5 else None)
            self.icon("send", px + pw - 80, py + 700, 44, 240, tint="ok" if b >= 29 else None, a=a)
            self.cv.ring((px + pw - 80, py + 700), 40 + 90 * self.pulse("pop", .15), 160 * self.pulse("pop", .15), 1.6, layer="A")
        if b >= 29.9:
            a = float(eo(prog(t, bt(29.9), bt(30.3)))) * (1 - float(prog(b, 31.9, 32)))
            self.panel(px, py + 590, pw, 190, 14, 46, 9, a=a)
            self.icon("jar", px + 56, py + 640, 34, 220, a=a)
            self.eyebrow("jar", px + 96, py + 647, 190 * a)
            n = int(np.clip((self.env.count("key", self.i) - self.env.count("key", frame_of(30) - 1)), 0, 10))
            cook = "role=admin"[:n] if b >= 30 else "role=guest"
            if b >= 30 and n < 10:
                cook = "role=" + "admin"[:max(0, n - 5)] if n >= 5 else "role=guest"[:5 + 0] + "guest"[max(0, n):]
            self.mono(cook if n > 0 else "role=guest", px + 40, py + 724, 40, 240 * a, tr=3, tint="ok" if n >= 10 else None)
            if b >= 31:
                self.pill("KEY  ✓", px + pw - 40, py + 650, "ok", 250, 26, float(eo5(prog(t, bt(31), bt(31.25)))), "right")
                self.shock(px + pw - 130, py + 640, t - bt(31), 220, 1200, 2.2, .8, "ok")

    def s_brine(self):
        t, b = self.t, self.b
        k, k2 = self.hit(.5)
        self.snow(.7)
        self.hud("III  ·  BRINE  ·  1000 – 4000 M")
        self.zone(32, "Brine", "1000 – 4000 M", "III")
        s = t - bt(32)
        self.shock(CX, 540, s, 220, 2200, 3, 1.0)
        # a title that gives way to the work
        big = 1 - float(eio(prog(b, 33.6, 34.4)))
        if big > 0:
            self.kin(self.W("Brine.", "serif", 460, 400), 210, 640, 32, 34.4, k=k)
        self.text(self.W("Brine.", "serif", 110, 400), 210, 230, "left", float(eo(prog(b, 34, 34.6))) * .95)
        px, py, pw, ph = 700, 330, 1130, 430
        a = float(eo5(prog(b, 33.4, 34.0)))
        if a > 0:
            self.panel(px, py + (1 - a) * 80, pw, ph, 14, 46, 9, a=a)
            yo = py + (1 - a) * 80
            self.icon("lock", px + 44, yo + 54, 26, 170 * a)
            self.mono("sandbox.hadal/echo?q=", px + 84, yo + 62, 24, 220 * a, tr=2)
            self.pill("SEALED SANDBOX", px + pw - 40, yo + 62, "warn", 235, 17, a, "right")
            self.cv.line((px, yo + 104), (px + pw, yo + 104), 40 * a, 1.4)
            self.eyebrow("search", px + 44, yo + 160, 140 * a)
            pay = sc.PAYLOAD
            n = int(np.clip(self.env.count("key", self.i) - self.env.count("key", frame_of(sc.TB["key0"]) - 1), 0, len(pay)))
            fld = art._rect_pts(px + 44, yo + 180, pw - 88, 78, 12)
            self.cv.poly(fld, 90 * a, 1.8, True)
            self.mono(pay[:n], px + 70, yo + 232, 40, 245 * a, tr=3)
            if b < sc.TB["alert"] and int(t / B * 2) % 2 == 0 and b > 34:
                w_ = c.text_width(self.W(pay[:n] or " ", "mono", 40, 400, 3))
                self.cv.rect(px + 72 + w_, yo + 196, px + 82 + w_, yo + 244, 255)
            out = pay[:n]
            self.eyebrow("page says", px + 44, yo + 316, 140 * a)
            esc = b >= sc.TB["alert"]
            self.mono(("You searched for: " + out)[:70], px + 44, yo + 372, 28, (235 if esc else 160) * a, tr=1.5, tint="ok" if esc else None)
        # glyph rail
        ra = float(eo5(prog(b, 34, 34.6)))
        if ra > 0:
            lastc = sc.PAYLOAD[min(len(sc.PAYLOAD) - 1, max(0, self.env.count("key", self.i) - self.env.count("key", frame_of(sc.TB["key0"]) - 1) - 1))] if b >= sc.TB["key0"] else ""
            for j, g in enumerate(KEYS):
                kx, ky = 700 + j * 81, 835 + (1 - ra) * 60
                hot = (g == lastc) and b < sc.TB["alert"] + .3 and self.pulse("key", .12) > .2
                self.panel(kx, ky, 72, 80, 12, 160 if hot else 70, 40 if hot else 13, a=ra)
                self.mono(g, kx + 36, ky + 54, 38, 255 if hot else 190, "center", 0, tint="ok" if hot else None)
        self.eyebrow("glyph rail", 700, 826, 140 * ra)
        # alert()
        if b >= sc.TB["alert"] and b < 39.6:
            s2 = t - bt(sc.TB["alert"])
            p = float(eo5(prog(s2, 0, .22)))
            mx, my, mw, mh = 1265 - 330, 420, 660, 300
            self.shock(CX + 100, 550, s2, 255, 900, 2.4, .6, "warn")
            self.panel(mx, my + (1 - p) * 60, mw, mh, 16, 255, 14, tint="warn", a=p)
            self.eyebrow("sandbox.hadal says", mx + 40, my + 70 + (1 - p) * 60, 190 * p, "warn")
            self.text(self.W("1", "serif", 160, 400), mx + 40, my + 210 + (1 - p) * 60, "left", .95 * p, "warn")
            self.pill("OK", mx + mw - 40, my + mh - 40 + (1 - p) * 60, None, 245, 24, p, "right")
            self.fx["flash"] = max(self.fx["flash"], .25 * float(np.exp(-s2 / .07)))
        if b >= 38:
            self.kin(self.fit("alert()", "mono", 120, 440, 500), 210, 560, 38, 39.8, k=k, tint="warn")
        if b >= 39:
            self.kin(self.fit("Out of the quotes.", "serif", 110, 440, 400), 210, 700, 39, 39.9, k=k)
        if b >= 38.2 and b < 39.6:
            self.pill("XSS  ✓", 1790, 290, "ok", 250, 24, float(eo5(prog(b, 38.2, 38.6))), "right")
        q = float(prog(b, 38, 40))
        self.fx["streak"] = .2 + .5 * q
        self.glitch(int(self.pulse("snare", .05) * 3))
        if self.t >= bt(39.88):
            for kk in (self.cv, self.cvW, self.cvD):
                kk.clear()

    def s_bench(self):
        t, b = self.t, self.b
        k, k2 = self.hit(.9)
        self.snow(1.3)
        self.hud("BENCH  ·  4000 – 7000 M")
        self.zone(40, "Bench", "4000 – 7000 M", "·")
        q = float(prog(b, 44, 48))
        self.cv.ring((CX, 545), 40 + 1300 * q ** 3, 90 * q, 1.4)
        self.kin(self.fit("Every decoding.", "serif", 250, 700, 400), 210, 480, 40, 44, k=k)
        self.kin(self.fit("Chain them.", "serif", 250, 700, 400), 210, 480, 44, 46, k=k)
        self.kin(self.W("Likely.", "serif", 300, 400), 210, 480, 46, 47.9, k=k, tint="ok")
        self.eyebrow("The bench  ·  paste anything", 214, 240, 160 * float(eo(prog(t, bt(40.2), bt(40.7)))))
        px, py, pw = 960, 140, 870
        p = float(eo5(prog(t, bt(40), bt(40.5))))
        self.panel(px, py, pw, 830, 14, 46, 9, a=p)
        self.icon("bench", px + 46, py + 52, 32, 220, a=p)
        self.eyebrow("bench", px + 84, py + 59, 190 * p)
        fld = art._rect_pts(px + 28, py + 92, pw - 56, 64, 12)
        self.cv.poly(fld, 80 * p, 1.6, True)
        self.mono("SGVsbG8gaGFkYWw=", px + 52, py + 136, 28, 240 * p, tr=3)
        for j, (lab, out) in enumerate(BENCH):
            tj = 40 + j * .25
            if b < tj:
                continue
            a = float(eo5(prog(t, bt(tj), bt(tj) + .1)))
            y = py + 180 + j * 52 + (1 - a) * 14
            like = (j == 0 or j == 11) and b >= 46
            self.cv.line((px + 28, y + 40), (px + pw - 28, y + 40), 30 * a, 1)
            self.mono(lab, px + 36, y + 25, 20, (235 if like else 170) * a, tr=4, tint="ok" if like and j == 0 else None)
            self.mono(out[:30], px + 290, y + 27, 24, (245 if like else 150) * a, tr=.5, tint="ok" if like and j == 0 else None)
            if like and j == 0:
                self.pill("LIKELY", px + pw - 40, y + 30, "ok", 250, 20, float(eo5(prog(b, 46, 46.3))), "right")
                self.cv.poly(art._rect_pts(px + 18, y - 4, pw - 36, 50, 8), 220 * a, 1.8, True, "A")
        if b >= 46:
            self.shock(px + 400, py + 215, t - bt(46), 200, 1000, 2.2, .8, "ok")
        q = float(prog(b, 44, 48))
        self.fx["ca"] = max(self.fx["ca"], 5 * q ** 2)
        self.fx["streak"] = .3 + .5 * q
        self.glitch(int(self.pulse("snare", .05) * 4 * q))
        if self.t >= bt(47.9):
            for kk in (self.cv, self.cvW, self.cvD):
                kk.clear()

    def s_relay(self):
        t, b = self.t, self.b
        k, k2 = self.hit(1.2)
        self.snow(1.5)
        self.hud("IV  ·  RELAY  ·  4000 – 11000 M" if b < 59 else "RANK", show_depth=True)
        s = t - bt(48)
        # three tools, three beats (1.25 s) each: long enough to read the name AND its line
        tools = [("lens", "Lens", "See what's hidden."), ("source", "Source", "Read the page's mind."), ("wire", "Wire", "Hear every request.")]
        if b < 50:
            self.shock(CX, 540, s, 255, 3000, 3.4, 1.0)
            self.zone(48, "Relay", "4000 – 11000 M", "IV")
            w = self.W("IV", "serif", 620, 400)
            self.kin(w, 220, 720, 48, 50, "left", k=k, rise=160)
            self.text(w, 220, 720, "left", .3 * (1 - float(prog(t, bt(50) - .2, bt(50)))), stroke=4)
            self.kin(self.W("Relay.", "serif", 260, 400), 800, 640, 48.1, 50, "left", k=k)
            self.kin(self.W("MISSIONS FROM A FICTIONAL RELAY STATION", "mono", 24, 400, 7), 806, 780, 48.25, 50, "left", stag=.004, dur=.2, rise=30)
        elif b < 59:
            j = int((b - 50) // 3)
            bi, bo = 50 + 3 * j, 53 + 3 * j
            ic, nm, sub = tools[j]
            self.kin(self.fit(nm, "serif", 360, 940, 400), 210, 620, bi, bo, "left", k=k)
            self.kin(self.W(sub, "serif", 76, 400), 216, 740, bi + .2, bo, "left", stag=.008, dur=.22, a=.92, ex=.12)
            ia = float(eo5(prog(t - bt(bi), 0, .2))) * (1 - float(prog(t, bt(bo) - .12, bt(bo))))
            self.icon(ic, 1450, 520 + 40 * (1 - ia), 540, 235, 3.2, tint="ok", a=ia)
            self.icon(ic, 1450, 520 + 40 * (1 - ia), 540, 70, 3.2, a=ia * .5)
            self.shock(1450, 520, t - bt(bi), 200, 1500, 2.4, .5, "ok")
            self.eyebrow(f"Tool  {j + 1:02d} / 03", 214, 330, 160)
            for q2, nm2 in enumerate(("lens", "source", "wire", "jar", "bench", "pin")):          # the tool tabs of the app
                tx = 700 + q2 * 130
                on = q2 == j
                self.panel(tx, 878, 100, 82, 12, 150 if on else 36, 36 if on else 9)
                self.icon(nm2, tx + 50, 919, 36, 245 if on else 110, tint="ok" if on else None)
        elif b < 62:
            ranks = [("Shallows", 0), ("Twilight", 3), ("Midnight", 9), ("Abyss", 16), ("Hadal", 24), ("Trench", 30)]
            cur = min(5, int((b - 59) / .5))
            for j, (nm, sv) in enumerate(ranks):
                bi = 59 + j * .5
                if b < bi:
                    continue
                p = float(eo5(prog(t, bt(bi), bt(bi) + .25)))
                y = 240 + j * 136
                now = (j == cur)
                v_ = 245 if now else 130
                self.text(self.W(nm, "serif", 118, 400), 260, y + (1 - p) * 60, "left", (.97 if now else .55) * p, "ok" if (now and j == 5) else None)
                self.mono(f"{sv:>2} / 30 SOLVED", 880, y - 14 + (1 - p) * 60, 26, v_ * p, tr=6)
                if not now:
                    self.icon("check", 232, y - 30, 32, 190 * p, tint="ok")
            f = float(np.clip((b - 59) / 2.5, 0, 1))
            self.cv.line((1500, 220), (1500, 900), 60, 3)
            self.cv.line((1500, 900), (1500, 900 - 680 * f), 255, 6)
            self.cv.line((1500, 900), (1500, 900 - 680 * f), 255, 6, layer="A")
            self.cv.disc((1500, 900 - 680 * f), 14, 255)
            self.cv.ring((1500, 900 - 680 * f), 24 + 30 * self.pulse("kick", .14), 200, 2)
            for j, fr in enumerate((0, .1, .3, .53, .8, 1)):
                self.cv.line((1480, 900 - 680 * fr), (1520, 900 - 680 * fr), 160, 2)
            if b >= 61.5:
                s2 = t - bt(61.5)
                self.shock(1500, 220, s2, 255, 2400, 3, .9, "ok")
                self.fx["flash"] = max(self.fx["flash"], .4 * float(np.exp(-s2 / .08)))
        else:
            self.cv.ring((CX, 545), 40 + 1400 * float(prog(b, 62, 64)) ** 3, 120, 1.4)
            self.kin(self.W("30 levels.", "serif", 280, 400), 230, 470, 62, None, "left", k=k, stag=.012, dur=.25)
            self.kin(self.W("4 descents.", "serif", 280, 400), 230, 780, 62.5, None, "left", k=k, stag=.012, dur=.25)
        self.fx["streak"] = .3 + .3 * k
        if self.t >= bt(63.88):
            for kk in (self.cv, self.cvW, self.cvD):
                kk.clear()

    def s_end(self):
        t, b = self.t, self.b
        k, k2 = self.hit(1.0)
        s = t - bt(64)
        self.snow(.8)
        self.shock(CX, 560, s, 255, 3200, 3.6, 1.1)
        self.cv.line((CX, -20), (CX, 255 + 12 * float(eo5(prog(s, 0, .15)))), 160, 2)
        cy = 255 + 12 * float(eo5(prog(s, 0, .15)))
        self.cv.disc((CX, cy + 16), 16 + 6 * k, 255)
        self.cv.disc((CX, cy + 16), 9, 255, "A")
        self.cv.ring((CX, cy + 16), 34 + 10 * math.sin(t * 3), 150, 1.6, layer="A")
        for q, yy in enumerate((140, 178, 214)):                                        # strata, as in the mark
            a = float(eo(prog(s, .1 + .1 * q, .6 + .1 * q)))
            self.cv.line((CX - 700 * a, yy), (CX + 700 * a, yy), 70 - 14 * q, 1.4)
        w = self.fit("Hadopsalm", "serif", 330, 1560, 400)
        self.kin(w, CX, 560, 64, None, "center", k=k, stag=.012, rise=110)
        self.mono("HYMNS FROM THE HADAL DARK", CX, 730, 28, 230 * float(eo(prog(s, .3, .7))), "center", tr=22)
        a = float(eo(prog(t, bt(66), bt(66.8))))
        chips = ["30 LEVELS", "4 DESCENTS", "NO SPOILERS", "WORKS OFFLINE"]
        xs = []
        tot = 0
        for ch in chips:
            tot += c.text_width(self.W(ch, "mono", 24, 500, 3.0)) + 28 + 18
        x = CX - tot / 2
        for j, ch in enumerate(chips):
            pa = float(eo5(prog(t, bt(66 + j * .25), bt(66 + j * .25) + .2)))
            x += self.pill(ch, x, 806, "ok" if j == 1 else None, 245, 24, pa) + 18
        self.mono("HADOPSALM.GITHUB.IO", CX, 950, 42, 245 * float(eo(prog(t, bt(68), bt(68.8)))), "center", tr=14, wght=500)
        self.cv.line((CX - 560 * a, 868), (CX + 560 * a, 868), 100, 1.2)
        self.hud("", False, False)
        fo = prog(t, bt(70.6), sc.OUT_DUR)
        self.fx["fade"] = 1 - float(eio(fo))
        self.fx["streak"] = .3 + .3 * k

    def frame(self, i):
        self.begin(i)
        b = self.b
        if b < 8:
            self.s_intro()
        elif b < 16:
            self.s_build()
        elif b < 32:
            self.s_drop1()
        elif b < 40:
            self.s_brine()
        elif b < 48:
            self.s_bench()
        elif b < 64:
            self.s_relay()
        else:
            self.s_end()
        return self.post.run(self.cv, [self.cvW, self.cvD], self.fx)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save")
    ap.add_argument("--sheet")
    ap.add_argument("--out", default="sheet.png")
    ap.add_argument("--frames")
    ap.add_argument("--noaudio", action="store_true")
    ap.add_argument("--crf", type=int, default=20)
    a = ap.parse_args()
    P = HP(audio=not a.noaudio or bool(a.save))
    if a.sheet:
        tiles = []
        for bb in [float(x) for x in a.sheet.split(",")]:
            fr = min(sc.OUT_FRAMES - 1, int(round(bb * sc.FB)))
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
        full = not a.frames
        i0, i1 = (0, sc.OUT_FRAMES) if full else [int(x) for x in a.frames.split(":")]
        tmp = Path(a.save).with_name(Path(a.save).stem + "_silent.mp4") if full else Path(a.save)
        out = c.FFOut(str(tmp), sc.FPS, a.crf, audio=None, preset="slow")
        t0 = time.time()
        for i in range(i0, i1):
            out.write(P.frame(i))
            if i % 120 == 0:
                print(f"frame {i}/{i1}  {time.time() - t0:.0f}s", flush=True)
        out.close()
        if full:        # picture + the 320 kbps score, exactly 30.000 s
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "320k",
                            "-shortest", "-movflags", "+faststart", a.save], check=True)
            tmp.unlink()
        print("done", time.time() - t0)


if __name__ == "__main__":
    main()
