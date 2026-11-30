"""AURUM MAZE - 'GOLD RUSH' hype promo.  46 s, 1280x720, 30 fps, cut to aurum_maze_goldrush.wav (150 BPM).

    python hype_film.py --sheet 0,24,60,...  --out sheet.png      # contact sheet
    python hype_film.py --save silent.mp4 [--frames a:b]            # picture only (sequential: feedback trails need it)
    python make_music.py                                           # (re)builds the track + assets/sync.npz

Bars (48 frames each):  1-4 teaser | 5-8 build | 9-16 drop 1 | 17-20 breakdown | 21-27 drop 2 | 28 final build | 29 hit
"""
import argparse
import math
import subprocess
import time

import cv2
import numpy as np

import am_assets as A
import am_film as F
from hype_engine import *   # noqa

NF = 1380
GH = ["blinky", "pinky", "inky", "clyde"]
GC = {g: np.array(c, f32) / 255 for g, c in A.GHOST_COL.items()}
FRUITS = A.FRUITS


class Hype(Engine):
    BURSTS = (384, 576, 672, 768, 960, 1344)

    def accent(self, f):
        return GOLD2

    def speedlines(self, *a, **k):         # lightning-style streaks removed
        return

    def ring(self, img, cx, cy, r, th, col, a=1.0):
        if r > 420:                          # no big circular shockwaves
            return
        super().ring(img, cx, cy, r, th, col, a)

    def maze_burst(self, img, f):
        """brand transition: the gold maze line draws itself over the cut, thick, then fades (replaces white flashes)."""
        for t0 in self.BURSTS:
            t = f - t0
            if 0 <= t < 16:
                q = t / 16.0
                cam = self.cam(14, 15.5, 52 * (1 + .5 * q), rot=6 * q, ox=960, oy=540)
                self.maze2(img, cam, color=GOLD2, reveal=min(1.0, q * 2.4), dim=1 - ease((q - .35) / .65), glow=.5, thick=2.2, fill=0)

    def post(self, img, f, **kw):
        self.maze_burst(img, f)
        kw["flash"] = min(kw.get("flash", 0.0), .16)
        kw["ca"] = kw.get("ca", 0.0) * .3
        kw["glitch"] = kw.get("glitch", 0.0) * .45
        kw["bloom"] = min(kw.get("bloom", .2), .12)
        return super().post(img, f, **kw)

    # ------------------------------------------------------------ shared bits
    def kfx(self, f, zk=.04, sh=6.0, ca=2.0):
        k = float(self.kE[f])
        return 1 + zk * k, (math.sin(f * 2.9) * sh * k, math.cos(f * 2.1) * sh * k * .8), ca * k

    def sp(self, cam, tx, ty):
        x, y = cam(tx, ty)
        return float(x) / self.u, float(y) / self.u

    def seg_dir(self, route, j):
        a, b = route[j], route[j + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        if abs(dx) > 2:
            dx, dy = (1 if dx > 0 else -1), 0
        return (dx, dy)

    def turn_age(self, route, fl):
        """current heading and frames since the last turn (a swipe is shown at every turn)."""
        j = int(max(0, min(len(route) - 2, fl))); d = self.seg_dir(route, j); k = j
        while k > 0 and self.seg_dir(route, k - 1) == d:
            k -= 1
        return d, (fl - k) * 3

    def screen_ang(self, cam, tx, ty, d):
        """heading on SCREEN: where the tile-space move direction ends up after the camera's rotation/zoom."""
        if d == (0, 0):
            return 0.0
        x0, y0 = cam(tx, ty); x1, y1 = cam(tx + d[0] * .25, ty + d[1] * .25)
        return math.atan2(float(y1 - y0), float(x1 - x0))

    def pac_at(self, img, cam, tx, ty, d, sc, f, chomp=None, alpha=1.0):
        x, y = self.sp(cam, tx, ty)
        ang = self.screen_ang(cam, tx, ty, d)
        m = chomp if chomp is not None else .15 + .85 * float(self.bE[f])
        self.pac(img, x, y, sc * .46, ang, m, alpha=alpha)

    def ghost_at(self, img, cam, tx, ty, d, sc, gid, f, state="normal", alpha=1.0, pop=1.0, off=0):
        x, y = self.sp(cam, tx, ty)
        a_ = self.screen_ang(cam, tx, ty, d)
        c_, s_ = math.cos(a_), math.sin(a_)
        look = (int(round(c_)), 0) if abs(c_) >= abs(s_) else (0, int(round(s_)))
        self.ghost(img, gid, x, y, sc * 1.08 * pop, look=look, state=state, alpha=alpha, bob=math.sin(f * .7 + off) * 3)

    def follow(self, route, fl, scale, rot=0.0, ox=960, oy=540, lead=0.0):
        x, y, d = self.route_pos(route, fl)
        return self.cam(x + d[0] * lead, y + d[1] * lead, scale, rot=rot, ox=ox, oy=oy), (x, y, d)

    def eaten(self, route, fl):
        return set(route[:max(0, int(fl)) + 1])

    def word(self, img, f, t0, s, cx, cy, h, col=IVORY, hold=9, out=5, **kw):
        t = f - t0
        if 0 <= t <= hold + out + 1:
            self.slam(img, s, t, cx, cy, h, col, hold=hold, out=out, shadow=kw.pop("shadow", .85), **kw)

    def flashes(self, f, bars_pairs=()):
        return 0.0

    # ------------------------------------------------------------ BAR 1  (0-47): insert coin, one dot per sixteenth
    def s_corridor(self, f):
        img = self.psy(f, "tunnel", hue=.22, amp=ease(f / 36) * .9, speed=.8, bass=.3 * float(self.kE[f]))
        y = 560
        # corridor walls draw themselves ahead of Pac
        px = 20 + f * 35
        L = int(min(1920, px + 260))
        for yy in (470, 650):
            cv2.line(img, (int(0), int(yy * self.u)), (int(L * self.u), int(yy * self.u)), tuple(float(c) for c in GOLD), max(2, int(4 * self.u)), cv2.LINE_AA)
            self.glow(img, L, yy, 50, GOLD, .25)
        for i in range(17):
            xi = 125 + 105 * i
            te = (xi - 20) / 35.0
            if f < te - 1.8:        # vanishes as it enters Pac's mouth
                p = clamp((f - (te - 12)) / 8) * .9 + .1
                self.disc(img, xi, y, 11 * p, IVORY * .95, 1)
            # eaten: gone the instant Pac reaches it
        self.pac(img, px, y, 66, 0, .15 + .85 * abs(math.sin(f * .55)))
        self.glow(img, px, y, 90, PACC := F.PACC, .35)
        # coin + title
        if f < 3:
            self.disc(img, 960, 540, 40 + f * 70, GOLD2, .8 - f * .26)
        self.word(img, f, 0, "INSERT", 960, 300, 210, IVORY, hold=40)
        self.word(img, f, 12, "COIN", 960, 840, 210, GOLD2, hold=28, italic=True)
        z, shk, ca = self.kfx(f, .03, 5, 2)
        return self.post(img, f, bloom=.22, flash=.25 * max(0.0, 1 - f / 4), zoom=z, shake=shk, ca=ca + 2 * max(0, 1 - f / 8), fade=ease(f / 2 + .2))

    # ------------------------------------------------------------ BAR 2 (48-95): the gold line draws itself, one stroke per sixteenth
    def s_draw(self, f):
        t = f - 48
        hue = self.hue_at(f)
        img = self.psy(f, "tunnel", hue=hue, amp=.85, speed=1.0, bass=float(self.lo[f]) * .6)
        z = lerp(260, 31, eo5(t / 34))
        rot = lerp(35, 0, eo(t / 40)) + 2 * math.sin(f * .1)
        cam = self.cam(14, 15.5, z, rot=rot, ox=960, oy=540)
        rev = min(1.0, (t // 3 + 1) / 16.0)
        col = mixc(GOLD, self.accent(f), .3)
        self.maze2(img, cam, color=col, reveal=rev, flash=.5 * float(self.aE[f]), glow=.34)
        fl = (f - 15) / 3
        (x, y, d) = self.route_pos(self.R1, fl)
        if rev >= .99:
            self.dots(img, cam, self.eaten(self.R1, fl), f)
        self.pac_at(img, cam, x, y, d, z, f, chomp=.15 + .85 * float(self.aE[f]))
        for i, (s_, h_) in enumerate((("1980", 1), ("ARCADE", 0), ("REBORN", 1), ("IN GOLD", 0))):
            c = (IVORY, GOLD2, IVORY, self.accent(f) * .6 + .4)[i]
            self.word(img, f, 48 + i * 12, s_, 960, 540 + (-250 if i % 2 == 0 else 250), 250, c, hold=10, italic=bool(h_), rot=-3 + 2 * i % 5)
        z2, shk, ca = self.kfx(f, .035, 7, 3)
        return self.post(img, f, bloom=.24, zoom=z2, shake=shk, ca=ca, flash=.4 * float(self.kE[f]) * (t < 3), trail=.0)

    # ------------------------------------------------------------ BAR 3-4 (96-191): the four ghosts, the chase
    def s_chase(self, f):
        hue = self.hue_at(f)
        t = f - 96
        img = self.psy(f, "tunnel", hue=hue, amp=.95, speed=1.3, bass=float(self.lo[f]) * .8)
        fl = (f - 15) / 3
        z = lerp(40, 118, ease(t / 96)) * (1 + .03 * float(self.kE[f]))
        rot = 6 * math.sin(f * .05) + (14 * ease((t - 48) / 48) * math.sin(f * .12))
        cam, (x, y, d) = self.follow(self.R1, fl, z, rot, lead=2.0)
        col = mixc(GOLD, self.accent(f), .35 + .35 * float(self.acE[f]))
        self.maze2(img, cam, color=col, flash=.25 * float(self.acE[f]) + .3 * float(self.kE[f]) * 0, glow=.3)
        self.dots(img, cam, self.eaten(self.R1, fl), f)
        gaps = [8, 11, 14, 17]
        for i, g in enumerate(GH):
            pop_t = 96 + i * 12
            if f < pop_t:
                continue
            pp = ebk((f - pop_t) / 6)
            gx, gy, gd = self.route_pos(self.R1, fl - gaps[i] * (1 - .25 * ease(t / 96)))
            self.ghost_at(img, cam, gx, gy, gd, z, g, f, pop=pp, off=i)
            if f - pop_t < 8:
                sx, sy = self.sp(cam, gx, gy)
                self.ring(img, sx, sy, 30 + (f - pop_t) * 26, 6, GC[g], 1 - (f - pop_t) / 8)
        self.pac_at(img, cam, x, y, d, z, f)
        shock = 0.0
        # words
        if f < 144:
            self.word(img, f, 96, "4 GHOSTS", 960, 250, 260, IVORY, hold=20, rot=-2)
            self.word(img, f, 120, "1 PAC", 960, 830, 300, GOLD2, hold=20, italic=True, rot=2)
        else:
            self.word(img, f, 144, "ONE THUMB", 960, 250, 230, IVORY, hold=20, rot=-2)
            if f >= 168:
                a = 1.0 if f < 180 else (1.0 if (f // 2) % 2 == 0 else .35)
                self.word(img, f, 168, "READY?", 960, 810, 330, GOLD2 if f < 180 else WHITE, hold=22, italic=True)
        z2, shk, ca = self.kfx(f, .04, 9, 3)
        g_ = .0 if f < 180 else .5 * ease((f - 180) / 11)
        return self.post(img, f, bloom=.24, zoom=z2, shake=shk, ca=ca + 4 * g_, glitch=g_, flash=.1 * g_ * ((f % 3) == 0))

    # ------------------------------------------------------------ BAR 5-8 (192-383): the build
    def s_build(self, f):
        t = f - 192
        prog = t / 186.0
        img = self.psy(f, "tunnel", hue=lerp(.1, -.01, prog), amp=.95 + .1 * prog, speed=lerp(1.4, 4.5, prog ** 1.4), n=7, bass=float(self.sE[f]) * .6)
        fl = (f - 15) / 3
        bar = f // BAR + 1
        if bar < 8:
            z = lerp(95, 150, ease(t / 144))
            rot = {5: 0, 6: 12 * math.sin(f * .09), 7: (f - 288) * 1.3}[bar] if bar < 8 else 0
            cam, (x, y, d) = self.follow(self.R1, fl, z, rot, lead=1.5)
        else:
            tt = (f - 336) / 42.0
            z = 150 * math.exp(3.2 * ease(tt))
            cam, (x, y, d) = self.follow(self.R1, fl, z, (f - 288) * 1.3 * (1 - ease(tt)), lead=0.0)
        col = mixc(GOLD2, GOLD, prog)
        self.maze2(img, cam, color=col, flash=.2 * float(self.sE[f]), glow=.34)
        self.dots(img, cam, self.eaten(self.R1, fl), f, power_scale=1.0)
        gap0 = [8, 11, 14, 17]
        for i, g in enumerate(GH):
            gx, gy, gd = self.route_pos(self.R1, fl - gap0[i] * (1 - .75 * ease(prog)) - 1.5)
            if bar < 8 or f < 372:
                self.ghost_at(img, cam, gx, gy, gd, min(z, 220), g, f, off=i)
        self.pac_at(img, cam, x, y, d, min(z, 220), f)
        img *= (1 - .5 * ease((t - 24) / 120))          # darker field behind the type as the build tightens
        # snare-locked text: RUN (quarter, 8th, 16th, 32nd)
        if bar == 5:
            for k in range(4):
                self.word(img, f, 192 + k * 12, "RUN", 960 + (k % 2) * 40 - 20, 540, 380, (IVORY, GOLD2, IVORY, GOLD2)[k], hold=9, rot=-4 + 3 * k)
        elif bar == 6:
            for k in range(8):
                self.word(img, f, 240 + k * 6, "RUN", 520 + (k % 4) * 290, 300 + (k // 4) * 480, 300, (IVORY, GOLD2)[k % 2], hold=3, out=3, rot=(-1) ** k * 5)
        elif bar == 7:
            k = (f - 288) // 3
            words = ["DON'T", "STOP", "NOW", "RUN"] * 4
            w = words[k % 16]
            self.slam(img, w, (f - 288) % 3, 960, 540, 220 + 14 * k, (IVORY, GOLD2, IVORY, GOLD2)[k % 4], hold=2, out=1, shadow=.6, rot=(-1) ** k * 3)
        else:
            for i, wd in enumerate(("POWER", "UP", "NOW")):
                self.word(img, f, 336 + i * 12, wd, 960, 540, 430, (IVORY, GOLD2, WHITE)[i], hold=10)
        # growing tension
        if prog > .05:
            self.speedlines(img, f, n=int(8 + 46 * prog), inner=.28, a=.10 + .25 * prog, col=mixc(GOLD2, GOLD, .5), grow=1 + prog)
        if f >= 372:       # the pellet fills the screen: white-gold disc growing from the middle
            q = (f - 372) / 6.0
            self.disc(img, 960, 540, 100 + 900 * q ** 2, GOLD2 * .9 + WHITE * .1, .95)
        zz, shk, ca = self.kfx(f, .03 + .03 * prog, 5 + 10 * prog, 2 + 5 * prog)
        pulse = float(self.sE[f]) * (.12 + .18 * prog)
        return self.post(img, f, bloom=.16, zoom=zz, shake=shk, ca=ca, flash=pulse * .6, glitch=.15 * prog ** 2, vig=1 + .6 * prog)

    def s_gap(self, f):
        """frames 378-383: the hole in the music. black, one dot, then the drop."""
        img = np.zeros((self.H, self.W, 3), f32) + np.array(A.BG, f32) / 255
        q = (f - 378) / 5.0
        self.disc(img, 960, 540, 3 + 6 * q, WHITE, 1)
        self.ring(img, 960, 540, 260 * (1 - q) ** 2 + 12, 3, GOLD2, .5 * (1 - q * .5))
        return self.post(img, f, bloom=.3, grain=.004)

    # ------------------------------------------------------------ BAR 9-16 (384-767): drop 1
    def drop_common(self, f, kind="tunnel", amp=1.0, speed=2.2, n=8):
        hue = self.hue_at(f) + .0
        return self.psy(f, kind, hue=hue, amp=amp, speed=speed, n=n, bass=float(self.lo[f]) * .9 + .5 * float(self.kE[f]))

    def s_title(self, f):
        """bar 9: boom + the title, letter by letter; Pac and four frightened ghosts hop on the bass."""
        t = f - 384
        img = self.drop_common(f, "tunnel", 1.2, 3.0)
        z0 = 46 + 4 * math.sin(t * .1)
        cam = self.cam(14, 15.5, z0 * (1 + .05 * float(self.kE[f])), rot=t * .35, ox=960, oy=540)
        self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .35), dim=.55, glow=.3, flash=.5 * float(self.kE[f]))
        for k in range(3):
            q = (t - k * 3) / 20.0
            if 0 <= q < 1:
                self.ring(img, 960, 540, 80 + 1700 * eo5(q), 16 * (1 - q) + 2, mixc(WHITE, GOLD2, k / 2.), (1 - q) * .9)
        if t < 22:
            self.speedlines(img, t // 2 + 11, n=70, inner=.1, a=.55 * (1 - t / 22), col=WHITE, th=3, grow=1 + t / 12)
        # title
        self.letters(img, "AURUM", t, 960, 400, 330, IVORY, stagger=1.3, split=4, col2=GOLD2 * .92 + IVORY * .08)
        self.letters(img, "MAZE", t - 7, 960, 700, 330, GOLD2, stagger=1.3, italic=True, split=4, col2=GOLD * .95)
        # row of heroes on the bass
        for i, g in enumerate(GH):
            hop = 60 * float(self.bE[f]) * (1 if i % 2 == 0 else .7)
            x = 480 + i * 210
            self.ghost(img, g, x, 920 - hop, 150, look=(1, 0), state="fright" if (f // 3) % 2 == 0 or t < 30 else "normal", bob=0)
        self.pac(img, 480 + 4 * 210, 920 - 60 * float(self.bE[f]), 70, math.pi, .15 + .85 * float(self.bE[f]))
        z, shk, ca = self.kfx(f, .05, 14, 4)
        sh = 1.0 + (22 * max(0, 1 - t / 7)) * 0
        return self.post(img, f, bloom=.26, zoom=z, shake=(shk[0] * 1.3, shk[1] * 1.3), ca=ca + 8 * max(0.0, 1 - t / 10), flash=1.1 * max(0.0, 1 - t / 9) ** 1.5,
                         glitch=max(0.0, .6 - t / 16))

    VIEWS = [(14, 15.5, 36, 0), (6, 4, 95, 0), (21, 26, 80, 90), (14, 15.5, 58, 180), (9, 20, 100, 270), (22, 8, 74, 45)]

    def s_hunt(self, f):
        """bars 10-12: frightened ghosts, Pac hunts them down, camera cuts on every beat, score pops land on the claps."""
        t = f - 432
        beat = (f - 384) // BEAT
        img = self.drop_common(f, "tunnel", 1.1, 2.4, 8)
        fl = (f - 384) / 3.0 + 0
        vi = beat % 6
        cx, cy, z, rot = self.VIEWS[vi]
        follow = vi in (1, 4, 5, 2)
        if follow:
            cam, (x, y, d) = self.follow(self.R2, fl, z * 1.15, rot + 8 * math.sin(f * .07), lead=2.0)
        else:
            x, y, d = self.route_pos(self.R2, fl)
            cam = self.cam(cx, cy, z, rot=rot + (f % 12) * .4, ox=960, oy=540)
        zs = z * (1 + .05 * float(self.kE[f]))
        cam.k = cam.k * (1 + .05 * float(self.kE[f]))
        self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .45), glow=.3, flash=.35 * float(self.kE[f]))
        self.dots(img, cam, self.eaten(self.R2, fl), f, tint=IVORY)
        eats = [444, 468, 492, 516]
        scores = ["200", "400", "800", "1600"]
        scale_tile = cam.k / self.u
        for i, g in enumerate(GH):
            e = eats[i]
            if f >= e + 12:
                continue
            gap = max(0.0, (e - f) / 6.0) + .2
            gx, gy, gd = self.route_pos(self.R2, fl + gap + 1.0)
            if f < e:
                fr = f > e - 30 and (f // 3) % 2 == 0
                self.ghost_at(img, cam, gx, gy, gd, scale_tile, g, f, state="flash" if fr else "fright", off=i)
            else:
                sx, sy = self.sp(cam, x, y)
                q = (f - e) / 12.0
                self.ring(img, sx, sy, 20 + 200 * q, 8, GC[g], 1 - q)
                self.tw(img, scores[i], sx, sy - 40 - 90 * q, 120, IVORY, 1 - q * q, 900, shadow=.5, split=8 * (1 - q))
        self.pac_at(img, cam, x, y, d, scale_tile, f)
        # copy: one word / phrase per beat
        lines = ["SWIPE.", "TURN.", "ESCAPE.", "REPEAT.", "FOUR GHOSTS", "REAL AI", "REAL RULES", "REAL MAZE", "244 DOTS", "4 POWER PELLETS", "8 FRUITS", "256 ROUNDS"]
        k = (f - 432) // BEAT
        if 0 <= k < 12:
            alt = k % 2
            self.word(img, f, 432 + k * BEAT, lines[k], 960, 220 if alt else 860, 250 if len(lines[k]) < 9 else 200, (IVORY, GOLD2, IVORY, GOLD2)[k % 4], hold=9, italic=bool(k % 3 == 2), rot=(-1) ** k * 3)
        z2, shk, ca = self.kfx(f, .045, 9, 3.5)
        return self.post(img, f, bloom=.24, zoom=z2, shake=shk, ca=ca, rot=1.5 * math.sin(f * .09) * float(self.kE[f]), flash=.18 * float(self.sE[f]))

    def s_feature(self, f):
        """bars 13-16: the four feature slams (ghost AI, 256 rounds, 8 fruits, kill screen)."""
        bar = f // BAR + 1
        t = f - bs(bar)
        hue = self.hue_at(f)
        img = self.psy(f, "plasma" if bar % 2 == 1 else "rays", hue=hue, amp=1.5, speed=1.8, n=8, bass=float(self.lo[f]) * .9 + .4 * float(self.kE[f]))
        cam = self.cam(14, 15.5, 52 + 5 * math.sin(f * .04), rot=f * .5, ox=960, oy=540)
        self.maze2(img, cam, color=mixc(GOLD, self.accent(f), .5), dim=.55, glow=.25, fill=0)
        sh = 0.0
        gl = 0.0
        if bar == 13:                       # ARCADE GHOST AI
            self.word(img, f, bs(13), "ARCADE", 960, 170, 190, GOLD2, hold=44, italic=True)
            self.word(img, f, bs(13) + 6, "GHOST AI", 960, 360, 260, IVORY, hold=40)
            names = ["BLINKY", "PINKY", "INKY", "CLYDE"]
            tag = ["CHASES", "AMBUSHES", "FLANKS", "SULKS"]
            for i, g in enumerate(GH):
                pt = 12 + i * 8
                if t >= pt:
                    q = ebk((t - pt) / 8)
                    x = 300 + i * 440 / 1.0 * 1.0
                    x = 270 + i * 460 * (1.0)
                    x = 330 + i * 420
                    hop = 30 * float(self.bE[f]) * (i % 2 + 1) / 2
                    self.ghost(img, g, x, 700 - hop, max(8, 260 * q), look=(1, 0), bob=0)
                    self.tw(img, names[i], x, 880, 56, GC[g], clamp((t - pt) / 4), 800, shadow=.5)
                    self.tw(img, tag[i], x, 940, 38, IVORY, clamp((t - pt - 3) / 4) * .8, 600, shadow=.5)
        elif bar == 14:                     # 256 ROUNDS
            n = int(round(256 * eo5(min(1.0, t / 34.0))))
            n = max(1, n)
            s_ = f"{n}"
            self.tw(img, s_, 960, 500, 640, IVORY if n < 256 else GOLD2, 1.0, 900, split=12 * (1 if n < 256 else 0) + 6 * float(self.kE[f]), shadow=.6, glow=.3, fit=.9)
            self.word(img, f, bs(14) + 30, "ROUNDS", 960, 880, 230, GOLD2, hold=40, italic=True)
            if t >= 34:
                self.ring(img, 960, 500, 100 + (t - 34) * 80, 10, GOLD2, max(0, 1 - (t - 34) / 10))
        elif bar == 15:                     # 8 FRUITS
            self.tw(img, "8", 960, 320, 520, IVORY, .96, 900, split=8, shadow=.6, glow=.3)
            self.word(img, f, bs(15) + 4, "FRUITS", 960, 640, 260, GOLD2, hold=44, italic=True)
            for i, nm in enumerate(FRUITS):
                pt = 6 * i
                if t >= pt:
                    q = ebk((t - pt) / 6)
                    x = 160 + i * 228
                    y = 880 - 50 * float(self.aE[f]) * (i % 2)
                    self.fruit(img, nm, x, y, max(8, 190 * q))
        else:                               # KILL SCREEN
            gl = .55 + .3 * math.sin(f * .7)
            self.word(img, f, bs(16), "KILL", 560, 330, 340, GOLD2, hold=44, split=10)
            self.word(img, f, bs(16) + 8, "SCREEN", 1070, 720, 340, IVORY, hold=40, split=10)
            rg = np.random.default_rng(f)
            glyph = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"
            for _ in range(46):
                gx = 1100 + rg.integers(0, 14) * 56
                gy = 60 + rg.integers(0, 18) * 56
                self.tw(img, glyph[int(rg.integers(0, len(glyph)))], gx, gy, 54, pal(np.array([rg.random()]))[0], .85, 800)
            self.round_rect(img, 1075, 30, 1900, 1050, 8, fill=None, edge=GOLD, ea=.5, fa=0)
            if t >= 36:    # fill: speed lines into the next section
                self.speedlines(img, f, n=60, a=.5 * ease((t - 36) / 12), col=WHITE, th=3)
        zz, shk, ca = self.kfx(f, .05, 10, 4)
        end = ease((f - 756) / 11) if f >= 756 else 0.0
        return self.post(img, f, bloom=.26, zoom=zz, shake=shk, ca=ca + 3 * gl, glitch=gl * .8 + .3 * end, flash=.2 * float(self.sE[f]) + .35 * end)

    # ------------------------------------------------------------ BAR 17-20 (768-959): breakdown
    def s_break(self, f):
        t = f - 768
        bar = f // BAR + 1
        prog = t / 191.0
        img = self.psy(f, bass=.3 + .25 * float(self.aE[f]))
        fl = 20 + t / 4.0
        cam, (x, y, d) = self.follow(self.R2, fl, lerp(54, 84, prog) * (1 + .03 * float(self.aE[f])), 0.0, lead=2.0)
        self.maze2(img, cam, color=GOLD2, glow=.35, fill=.06)
        self.dots(img, cam, self.eaten(self.R2, fl), f)
        sc = cam.k / self.u
        for i, g in enumerate(GH):
            gx, gy, gd = self.route_pos(self.R2, fl - 5 - 3 * i)
            self.ghost_at(img, cam, gx, gy, gd, sc, g, f, off=i)
        self.pac_at(img, cam, x, y, d, sc, f, chomp=.15 + .85 * float(self.aE[f]))
        cues = {17: [(0, "ONE MAZE"), (24, "ONE THUMB")], 18: [(0, "NO BACKEND"), (24, "NO ACCOUNT")], 19: [(0, "NO TRACKING"), (24, "PURE ARCADE")]}
        if bar in cues:
            for (o, s_) in cues[bar]:
                tt = f - bs(bar) - o
                if 0 <= tt < 30:
                    self.letters(img, s_, tt, 960, 540, 190 if len(s_) < 10 else 160, IVORY if o == 0 else GOLD2, stagger=1.0, italic=o != 0, glow=.1,
                                 a=1 - ease((tt - 22) / 8), drop=.5)
        else:
            tt = f - bs(20)
            if tt < 36:
                k = int(tt // 12)
                self.word(img, f, bs(20) + (tt // 12) * 12, "READY?", 960, 540, 260 + 70 * k, (IVORY, GOLD2, IVORY)[min(k, 2)], hold=10, italic=True)
            else:
                k = (tt - 36) // 3
                self.slam(img, "READY?", (tt - 36) % 3, 960, 540, 330 + 20 * k, (IVORY, GOLD2)[k % 2], hold=2, out=1, italic=True, shadow=.8)
        z = 1 + .02 * float(self.aE[f]) + (.05 * float(self.kE[f]) if bar == 20 else 0)
        return self.post(img, f, bloom=.12, zoom=z, ca=1.0, fade=ease(t / 6 + .3))

    # ------------------------------------------------------------ BAR 21-27 (960-1295): drop 2
    def s_drop2(self, f):
        bar = f // BAR + 1
        t = f - bs(bar)
        beat = t // BEAT
        hue = self.hue_at(f)
        n_k = [8, 6, 8, 12][beat % 4]
        img = self.psy(f, "tunnel" if bar % 2 else "rays", hue=hue, amp=1.35, speed=3.2, n=8, bass=float(self.lo[f]) * 1.0 + .5 * float(self.kE[f]))
        fl = (f - 960) / 3.0
        kal_n = 0
        zz, shk, ca = self.kfx(f, .06, 12, 4.5)
        fx = dict(flash=.14 * float(self.sE[f]), rot=0.0, glitch=0.0, trail=0.0)
        if bar == 21:                                 # ONE MAZE FOUR GHOSTS - kaleidoscope maze
            views = [(14, 15.5, 36, 0), (6, 4, 100, 30), (21, 26, 90, 90), (14, 15.5, 60, 180)]
            vx, vy, vz, vr = views[beat]
            tt = t % BEAT
            cam = self.cam(vx, vy, vz * (1 + .08 * float(self.kE[f])), rot=vr + t * .8, ox=960, oy=540)
            self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .45), glow=.34, flash=.5 * float(self.kE[f]))
            self.dots(img, cam, None, f)
            img = self.kaleido(img, 8, rot=t * .01, zoom=1.0, mix=.8 if beat < 2 else 1.0)
            for i, s_ in enumerate(("ONE", "MAZE", "FOUR", "GHOSTS")):
                self.word(img, f, bs(21) + i * 12, s_, 960, 540, 420 if len(s_) < 6 else 330, (IVORY, GOLD2, IVORY, GOLD2)[i], hold=9, rot=(-1) ** i * 4)
            fx["rot"] = 2 * math.sin(f * .2) * float(self.kE[f])
        elif bar == 22:                               # power pellet: eat them all, 200-400-800-1600 on the beats
            cam, (x, y, d) = self.follow(self.R2, 130 + (f - bs(22)) / 3.0, 90 + 14 * (beat % 2), rot=15 * math.sin(f * .06) + beat * 90 % 360 * 0, lead=2.0)
            self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .5), glow=.34, flash=.3 * float(self.kE[f]))
            self.dots(img, cam, None, f)
            fl2 = 130 + (f - bs(22)) / 3.0
            sc_t = cam.k / self.u
            scores = ["200", "400", "800", "1600"]
            for i, g in enumerate(GH):
                e = bs(22) + 12 * i + 12
                if f >= e + 12:
                    continue
                gap = max(0.0, (e - f) / 6.0) + .3
                gx, gy, gd = self.route_pos(self.R2, fl2 + gap + 1.0)
                if f < e:
                    self.ghost_at(img, cam, gx, gy, gd, sc_t, g, f, state="fright", off=i)
                else:
                    sx, sy = self.sp(cam, x, y)
                    q = (f - e) / 12.0
                    self.ring(img, sx, sy, 20 + 260 * q, 9, GC[g], 1 - q)
            self.pac_at(img, cam, x, y, d, sc_t, f)
            for i, s_ in enumerate(("EAT", "THEM", "ALL")):
                self.word(img, f, bs(22) + i * 12, s_, 960, 300 if i % 2 == 0 else 780, 360, (IVORY, GOLD2, IVORY)[i], hold=9, rot=(-1) ** i * 3)
            for i, sc_s in enumerate(scores):
                e = bs(22) + 12 * i + 12
                if 0 <= f - e < 14:
                    q = (f - e) / 14.0
                    self.slam(img, sc_s, f - e, 960 + (i - 1.5) * 260, 560 - 80 * q, 170 if i < 3 else 230, (IVORY, GOLD2, IVORY, GOLD2)[i], hold=10, split=6, shadow=.6)
            if f - bs(22) >= 36:
                self.word(img, f, bs(22) + 36, "1600", 960, 540, 600, GOLD2, hold=10, glow=.4)
        elif bar == 23:                               # MOBILE FIRST: a phone, a thumb, swipes
            self.psy_overlay(img, f)
            ph_x0, ph_x1, ph_y0, ph_y1 = 700, 1220, 60, 1020
            sh = np.zeros_like(img)
            self.round_rect(img, ph_x0 - 8, ph_y0 - 8, ph_x1 + 8, ph_y1 + 8, 56, fill=(.02, .02, .03), edge=mixc(GOLD2, self.accent(f), .5), ea=1.0, fa=.92, width=5)
            tt = f - bs(23)
            cam = self.cam(14, 15.5, 17.4 * (1 + .03 * float(self.kE[f])), rot=0, ox=960, oy=548)
            self.maze2(img, cam, color=GOLD2, glow=.3, dim=.95, thick=1.0)
            fl3 = 40 + tt / 3.0
            x, y, d = self.route_pos(self.R2, fl3 % (len(self.R2) - 3))
            self.dots(img, cam, None, f)
            self.pac_at(img, cam, x, y, d, 17.4, f)
            for i, g in enumerate(GH):
                gx, gy, gd = self.route_pos(self.R2, (fl3 - 5 - 3 * i) % (len(self.R2) - 3))
                self.ghost_at(img, cam, gx, gy, gd, 17.4, g, f, off=i)
            d3, age = self.turn_age(self.R2, fl3 % (len(self.R2) - 3))
            q = ease(age / 9.0)
            dx, dy = d3
            cx0, cy0 = 960, 925
            tx_, ty_ = cx0 + dx * (-55 + 110 * q), cy0 + dy * (-55 + 110 * q)
            L = np.array([-.6, -.6, -.6], f32)
            self.disc(img, tx_, ty_, 38, L, .75)
            self.ring(img, tx_, ty_, 38, 6, IVORY, .95)
            ang = math.atan2(dy, dx)
            for s_ in (-1, 1):
                a2 = ang + s_ * 2.5
                p0 = (tx_ + dx * 52, ty_ + dy * 52)
                p1 = (p0[0] + math.cos(a2) * 26, p0[1] + math.sin(a2) * 26)
                cv2.line(img, (int(p0[0] * self.u), int(p0[1] * self.u)), (int(p1[0] * self.u), int(p1[1] * self.u)), tuple(float(c) for c in IVORY), max(2, int(6 * self.u)), cv2.LINE_AA)
            self.tw(img, "SWIPE", 960, 990, 30, IVORY, .85, 700, shadow=.6)
            for i, s_ in enumerate(("MOBILE", "FIRST", "ONE", "THUMB")):
                side = -1 if i % 2 == 0 else 1
                self.word(img, f, bs(23) + i * 12, s_, 960 + side * 640, 300 + (i // 2) * 420, 230, (IVORY, GOLD2, IVORY, GOLD2)[i], hold=9, rot=side * 4, fit=.34)
        elif bar == 24:                               # the privacy list, fast
            cam = self.cam(14, 15.5, 50, rot=beat * 45 + t * .6, ox=960, oy=540)
            self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .5), glow=.34, flash=.4 * float(self.kE[f]))
            self.dots(img, cam, None, f)
            img = self.kaleido(img, 6, rot=t * .008, mix=.55)
            for i, s_ in enumerate(("NO BACKEND", "NO ACCOUNT", "NO TRACKING", "JUST PLAY")):
                self.word(img, f, bs(24) + i * 12, s_, 960, 540, 250 if i < 3 else 330, (IVORY, GOLD2, IVORY, GOLD2)[i], hold=9, rot=(-1) ** i * 3, italic=i == 3)
                if 0 <= f - bs(24) - i * 12 < 4:
                    fx["flash"] += .25
        elif bar == 25:                               # 256: the kill-screen overload, crash on the one
            gl = .85 * max(.35, 1 - t / 30)
            fx["glitch"] = gl
            cam = self.cam(14, 15.5, 56, rot=math.sin(f * .3) * 8, ox=960, oy=540)
            self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .5), glow=.34, flash=.5 * float(self.kE[f]))
            rg = np.random.default_rng(f)
            glyph = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"
            for _ in range(30):
                gxx = (60 + rg.integers(0, 3) * 70) if rg.random() < .5 else (1700 + rg.integers(0, 3) * 70)
                self.tw(img, glyph[int(rg.integers(0, len(glyph)))], gxx, 70 + rg.integers(0, 10) * 100, 62, GOLD, .22, 800)
            self.word(img, f, bs(25), "256", 960, 400, 560, IVORY, hold=40, split=0)
            self.word(img, f, bs(25) + 12, "ROUNDS", 960, 830, 230, GOLD2, hold=34, italic=True)
            if t < 14:
                pass
        elif bar == 26:                               # ANY PHONE. ANY BROWSER. PLAY NOW.
            cam = self.cam(14, 15.5, 38 + 28 * ease(t / 48), rot=t * 1.6, ox=960, oy=540)
            self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .5), glow=.36, flash=.4 * float(self.kE[f]))
            self.dots(img, cam, None, f)
            img = self.kaleido(img, 8, rot=-t * .012, mix=.7)
            seq = [(0, "ANY", 380), (12, "PHONE", 330), (24, "ANY", 380), (36, "BROWSER", 270)]
            for o, s_, h_ in seq:
                self.word(img, f, bs(26) + o, s_, 960, 540, h_, (IVORY, GOLD2)[o // 24], hold=9, rot=(-1) ** (o // 12) * 3)
            self.speedlines(img, f, n=30, a=.25, col=WHITE)
        else:                                         # bar 27: the logo assembles, 16th by 16th
            cam = self.cam(14, 15.5, 44, rot=t * .5, ox=960, oy=540)
            self.maze2(img, cam, color=mixc(GOLD2, self.accent(f), .45), dim=.6, glow=.3, flash=.45 * float(self.kE[f]))
            self.letters(img, "AURUM", t, 960, 400, 330, IVORY, stagger=1.5, split=4, col2=GOLD2)
            self.letters(img, "MAZE", t - 18, 960, 700, 330, GOLD2, stagger=1.5, italic=True, split=4, col2=GOLD)
            for i, g in enumerate(GH):
                hop = 50 * float(self.bE[f]) * (1 if i % 2 == 0 else .7)
                self.ghost(img, g, 480 + i * 210, 920 - hop, 150, look=(1, 0))
            self.pac(img, 480 + 4 * 210, 920 - 50 * float(self.bE[f]), 70, math.pi, .15 + .85 * float(self.bE[f]))
        if bar not in (21, 24, 26) or True:
            pass
        return self.post(img, f, bloom=.26, zoom=zz, shake=shk, ca=ca, **fx)

    def psy_overlay(self, img, f):
        pass

    # ------------------------------------------------------------ BAR 28 (1296-1343) + hit
    def s_final_build(self, f):
        t = f - 1296
        prog = t / 48.0
        img = self.psy(f, "tunnel", hue=lerp(.72, .0, prog), amp=1.5, speed=lerp(3, 7, prog), bass=float(self.sE[f]) * .7)
        z = 44 * math.exp(1.2 * ease(prog))
        cam = self.cam(14, 15.5, z, rot=t * 1.2, ox=960, oy=540)
        self.maze2(img, cam, color=mixc(GOLD2, WHITE, prog * .4), dim=1.0, glow=.36, flash=.4 * float(self.sE[f]))
        self.dots(img, cam, None, f)
        self.speedlines(img, f, n=int(20 + 70 * prog), inner=.2, a=.3 + .4 * prog, col=mixc(GOLD2, WHITE, prog), th=3, grow=1 + prog * 1.5)
        k = int(t // 12)
        if t < 36:
            self.word(img, f, 1296 + k * 12, ("READY?", "SET", "GO")[k] if k < 3 else "GO", 960, 540, 380 + 50 * k, (IVORY, GOLD2, WHITE)[min(k, 2)], hold=10, italic=k == 0)
        else:
            kk = (t - 36) // 3
            self.slam(img, "PLAY", (t - 36) % 3, 960, 540, 380 + 30 * kk, (WHITE, GOLD2)[kk % 2], hold=2, out=1, shadow=.6)
        zz, shk, ca = self.kfx(f, .05, 12 * (1 + prog), 4 * (1 + prog))
        return self.post(img, f, bloom=.28, zoom=zz, shake=shk, ca=ca + 4 * prog, glitch=.25 * prog ** 2, flash=.2 * prog * float(self.sE[f]), vig=1.3)

    def s_gap2(self, f):
        img = np.zeros((self.H, self.W, 3), f32) + np.array(A.BG, f32) / 255
        q = (f - 1338) / 5.0
        self.ring(img, 960, 540, 500 * (1 - q) ** 2 + 20, 3, GOLD2, .5)
        self.disc(img, 960, 540, 3 + 8 * q, WHITE, 1)
        return self.post(img, f, bloom=.3, grain=.004)

    def s_lockup(self, f):
        t = f - 1344
        img = self.psy(f, "rays", hue=.13 + .04 * t / 36, amp=1.1, speed=1.0, n=8, bass=float(self.kE[f]) * .8)
        cam = self.cam(14, 15.5, 34 * (1 + .02 * float(self.kE[f])), rot=0, ox=1500, oy=540)
        self.maze2(img, cam, color=GOLD, dim=.9, glow=.3)
        self.dots(img, cam, None, f)
        for k in range(3):
            q = (t - k * 3) / 22.0
            if 0 <= q < 1:
                self.ring(img, 960, 540, 80 + 1700 * eo5(q), 14 * (1 - q) + 2, mixc(WHITE, GOLD2, k / 2.), (1 - q) * .9)
        # ghosts + Pac along the corridor, left
        for i, g in enumerate(GH):
            p = eo5((t - 2 - i * 2) / 8)
            self.ghost(img, g, 170 + i * 150 - (1 - p) * 300, 330, 108, look=(1, 0), alpha=p, bob=math.sin(f * .4 + i) * 3)
        self.pac(img, 170 + 4 * 150, 330, 48, 0, .15 + .85 * abs(math.sin(f * .5)), alpha=ease((t - 8) / 6))
        self.tw(img, "MOBILE-FIRST ARCADE", 130 + self.tw_width("MOBILE-FIRST ARCADE", 46, 700) / 2, 200, 46, GOLD2, ease(t / 6), 700, shadow=.6)
        self.slam(img, "Aurum", t, 520, 520, 300, IVORY, wght=800, hold=None, shadow=.6, split=0, glow=.2, fit=.5)
        self.slam(img, "Maze", t - 3, 640, 780, 300, GOLD2, wght=700, italic=True, shadow=.6, glow=.2, fit=.5)
        L = 360 * eo(ease((t - 6) / 12))
        cv2.line(img, (int(130 * self.u), int(930 * self.u)), (int((130 + L) * self.u), int(930 * self.u)), tuple(float(c) for c in GOLD), max(2, int(4 * self.u)), cv2.LINE_AA)
        self.tw(img, "The 1980 arcade maze, redrawn in gold line.", 130 + self.tw_width("The 1980 arcade maze, redrawn in gold line.", 44, 500) / 2, 1000, 44, IVORY, .92 * ease((t - 8) / 8), 500, shadow=.7)
        # play-now pill
        a = ease((t - 12) / 8)
        bx0, bx1, by0, by1 = 1180, 1800, 440, 580
        pulse = 1 + .03 * float(self.kE[f])
        self.round_rect(img, bx0 - 10 * (pulse - 1) * 10, by0, bx1, by1, 70, fill=GOLD * .95, edge=GOLD2, ea=a, fa=a)
        self.tw(img, "PLAY NOW", (bx0 + bx1) / 2, (by0 + by1) / 2, 70, np.array([.07, .06, .04], f32), a, 900)
        fade = 1.0 if f < 1366 else 1 - ease((f - 1366) / 13) ** 1.0
        zz, shk, ca = self.kfx(f, .02, 5, 2)
        return self.post(img, f, bloom=.26, zoom=zz, shake=shk, ca=ca + 6 * max(0, 1 - t / 8), flash=.9 * max(0.0, 1 - t / 10) ** 1.5, fade=fade,
                         glitch=max(0.0, .5 - t / 14))

    # ------------------------------------------------------------ dispatcher
    def frame(self, f):
        if f < 48:
            return self.s_corridor(f)
        if f < 96:
            return self.s_draw(f)
        if f < 192:
            return self.s_chase(f)
        if f < 378:
            return self.s_build(f)
        if f < 384:
            return self.s_gap(f)
        if f < 432:
            return self.s_title(f)
        if f < 576:
            return self.s_hunt(f)
        if f < 768:
            return self.s_feature(f)
        if f < 960:
            return self.s_break(f)
        if f < 1296:
            return self.s_drop2(f)
        if f < 1338:
            return self.s_final_build(f)
        if f < 1344:
            return self.s_gap2(f)
        return self.s_lockup(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--sheet"); ap.add_argument("--out", default="sheet.png")
    ap.add_argument("--save"); ap.add_argument("--frames")
    ap.add_argument("--crf", type=int, default=20)
    a = ap.parse_args()
    fm = Hype(a.width)
    if a.sheet:
        fr = [int(x) for x in a.sheet.split(",")]
        ims = []
        for f in fr:
            t0 = time.time()
            im = fm.frame(f)
            print(f, round(time.time() - t0, 2), flush=True)
            ims.append(cv2.resize(im, (480, 270)))
        cols = 4; rows = (len(ims) + cols - 1) // cols
        sh = np.zeros((rows * 270, cols * 480, 3), np.uint8)
        for k, im in enumerate(ims):
            sh[(k // cols) * 270:(k // cols + 1) * 270, (k % cols) * 480:(k % cols + 1) * 480] = im
        cv2.imwrite(a.out, sh[..., ::-1])
        return
    f0, f1 = (0, NF) if not a.frames else [int(x) for x in a.frames.split(":")]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{fm.W}x{fm.H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", str(a.crf), "-pix_fmt", "yuv420p", a.save]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(f0, f1):
        p.stdin.write(fm.frame(f).tobytes())
        if (f - f0) % 30 == 0:
            print(f"frame {f}/{f1} {time.time() - t0:.0f}s", flush=True)
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    main()
