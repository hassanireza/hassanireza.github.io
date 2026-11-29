"""THEORY GAMBIT psy promo - the director.

Six sections, one clock (tgp_score). Every typographic move below is tied to something you can hear:

    PORTAL      one letter per bell, its height is the bell's pitch; the word is sucked into a vortex on the riser
    BUILD       letter weight ripples with each kick; arp pitch picks which letter pops; the snare roll strobes the type
    DROP I      the psy bass plays the title like a keyboard; rings of type are excited by arp pitch class;
                chapters decode one arp note at a time; a counter climbs on the arp
    BREAKDOWN   letters reveal on 16ths and flicker with the trance gate; a Lissajous rose re-tunes to each lead note
    DROP II     the anthem plays the headline like a piano (low notes left, high notes right); 36 theories slam in
                four different mechanics; "HEY" shouts hit the last three words
    RESOLVE     the bells ring the brand home
"""
import zlib

import cv2
import numpy as np

import tg_core as c
import tg_shapes as shp
import tgp_fx as fx
import tgp_score as sc
import tgp_type as ty
from tg_base import Base, CX, CY, HC, TAU, CHAPTERS
from tg_core import G, eo, eo5, eio, ei, prog, lerp

bt = sc.bt
BEAT = sc.BEAT
OFF_HC = np.array([HC[0] - CX, HC[1] - CY, 0.0], np.float32)
VAC = (15.5, 31.5, 63.5, 79.5, 127.5)
CH_SHAPES = ["torus", "galaxy", "helix", "sphere", "mandala", "tunnel", "vortex", "rings", "flower", "lattice"]
# (entry number, label, point-cloud shape): 12 on the beat, 24 on the 8th
MONT = [(27, "Prisoner's Dilemma", "matrix"), (15, "Nash Equilibrium", "tris"), (13, "Dominant Strategy", "matrix"), (28, "Stag Hunt", "stag"),
        (32, "Ultimatum Game", "split"), (36, "Tragedy of the Commons", "commons"), (17, "Minimax Theorem", "saddle"), (70, "Shapley Value", "net"),
        (41, "Dollar Auction", "stairs"), (75, "Prospect Theory", "s"), (50, "Tit for Tat", "helix"), (47, "Hotelling's Game", "voronoi"),
        (20, "Backward Induction", "tree"), (26, "Price of Anarchy", "galaxy"), (54, "Evolution", "torus"), (63, "Mechanism Design", "lattice"),
        (58, "Signaling Games", "net"), (43, "Colonel Blotto", "bars"), (89, "Hypergame Theory", "sphere"), (44, "Cournot Competition", "bars"),
        (65, "Auctions", "stairs"), (31, "Matching Pennies", "coin"), (29, "Chicken and Hawk-Dove", "collide"), (30, "Battle of the Sexes", "split"),
        (76, "Allais Paradox", "bell"), (56, "Replicator Dynamics", "helix"), (99, "Monte Carlo Search", "galaxy"), (105, "Self-Play", "tris"),
        (93, "Infinite Games", "rings"), (95, "Credible Threats", "collide"), (40, "Beauty Contest", "bell"), (69, "The Core", "sphere"),
        (88, "Sunk Cost", "stairs"), (61, "Cheap Talk", "net"), (73, "Nash Bargaining", "split"), (92, "Changing the Game", "vortex")]


class PsyEnv(c.Env):
    def __init__(self, nframes, fps=30):
        self.ev = sc.build_events()
        self.n = nframes
        self.t = np.arange(nframes) / fps
        self.cache = {}


class Psy(Base):
    def __init__(self, width=1920, nframes=1800, assets=None, wav="score_psy.wav"):
        self.lines = {}
        super().__init__(width, nframes, assets)
        self.env = PsyEnv(nframes)
        self.notes = ty.Notes(self.env.ev)
        self.kal, self.trail = fx.Kaleido(), fx.Trail()
        self.feat = fx.AudioFeat(wav, nframes)
        self.sk = 3.0                                  # spirograph lobes, re-tuned by each lead note
        self.b, self.au = 0.0, {}

    # ------------------------------------------------------------ plumbing
    def shape(self, name, **kw):
        key = (name, tuple(sorted(kw.items())))
        if key not in self.shapes:
            r = np.random.default_rng(zlib.crc32(name.encode()) % 9999 + 3)
            if name in fx.EXTRA:
                self.shapes[key] = fx.EXTRA[name](self.N, r, **kw)
            elif name == "matrix":
                self.shapes[key] = shp.matrix2x2(self.N, r, **kw)
            else:
                self.shapes[key] = shp.shape_for(name, self.N, r)
        return self.shapes[key].copy()

    def L(self, text, kind="serif", size=200, wght=400, tr=0.0):
        k = (text, kind, size, wght, tr, G.W)
        if k not in self.lines:
            self.lines[k] = ty.Line(text, kind, size, wght, tr)
        return self.lines[k]

    def LF(self, text, kind, size, max_w, wght=400, tr=0.0):
        f = c.font(kind, size * G.u, wght)
        w = f.getlength(text) / G.u + tr * max(0, len(text) - 1)
        return self.L(text, kind, int(size * min(1.0, max_w / w)), wght, tr)

    def begin(self, i):
        super().begin(i)
        self.b = self.t / BEAT
        self.au = self.feat.at(i)

    def fold(self, n, rot, mix, zoom=1.0, spin=0.0):
        if mix > .01:
            self.cv.L[:] = self.kal.apply(self.cv.L, n, rot, zoom, spin, mix)

    def feed(self, decay, zoom=1.02, rot=0.0):
        self.cv.L[:] = self.trail.apply(self.cv.L, decay, zoom, rot)

    def slam_arr(self, line, x, align, ss, dur=.25, spread=.8, blur0=110, stag=0.0):
        cx, _ = line.centers(x, 0, align)
        mid = x if align == "center" else line.origin(x, align) + line.width / 2
        p = np.clip((ss - np.arange(line.n) * stag) / dur, 0, 1)
        e = 1 - (1 - p) ** 5
        return (cx - mid) * spread * (1 - e), np.clip(p * 5, 0, 1), blur0 * (1 - e)

    def dim(self, x0, y0, x1, y1, k=.35, feather=90):
        """soft dark panel behind type so light art never swallows it."""
        u = G.u
        m = np.ones((G.H // 4, G.W // 4), np.float32)
        m[int(y0 * u / 4):int(y1 * u / 4), int(x0 * u / 4):int(x1 * u / 4)] = k
        m = cv2.resize(cv2.GaussianBlur(m, (0, 0), feather * u / 4), (G.W, G.H), interpolation=cv2.INTER_LINEAR)
        self.cv.L[:] = (self.cv.L * m).astype(np.uint8)

    def lead_readout(self, x=1808, y=150, show=1.0):
        age, m, s = self.notes.last("lead", self.t)
        if m > 0:
            self.mono(f"LEAD  {ty.note_name(m)}", x, y, 22, 200 * show * float(np.exp(-age / 1.2) * .6 + .4), "right", tr=8)

    def glint(self, line, x, y, align, pop, thr=.55, **kw):
        """champagne highlight on the letters that were just played."""
        m = pop > thr
        if m.any():
            ty.put(self.cv, line, x, y, align, a=np.clip((pop - thr) * 2, 0, 1), layer="A", only=m, **kw)

    # ------------------------------------------------------------ cloud schedule
    def build_schedule(self):
        S = self.sched

        def at(b, f):
            S.append((bt(b), f))

        def tgt(name, om=5.0, st=.5, k=1.0, off=(0.0, 0.0)):
            return lambda s: s.cloud.set_target(s.shape(name) * k + np.array([off[0], off[1], 0], np.float32), om, st)

        def noise(amp):
            return lambda s: s.cloud.set_target(np.zeros((s.N, 3), np.float32) + s.cloud.rng.standard_normal((s.N, 3)).astype(np.float32) * amp, 9.0, .3)

        def alpha(v):
            return lambda s: s.cloud.__setattr__("talpha", np.ones_like(s.cloud.talpha) * v)

        def burst(name, power, spin, om=3.2, k=1.0, off=(0.0, 0.0)):
            def f(s):
                s.cloud.alpha = np.ones_like(s.cloud.alpha)
                s.cloud.talpha = np.ones_like(s.cloud.talpha)
                s.cloud.explode(power, spin=spin)
                s.cloud.set_target(s.shape(name) * k + np.array([off[0], off[1], 0], np.float32), om, .9)
            return f

        def both(*fs):
            return lambda s: [f(s) for f in fs]

        at(0, lambda s: setattr(s.cloud, "tgt", s.cloud.pos.copy()))
        at(2, both(alpha(1), tgt("flower", 1.2, .8)))
        at(9, tgt("mandala", 1.5, .6, .9))
        at(13, tgt("vortex", 2.0, .5, .9))
        at(15, noise(6)); at(15.5, alpha(0))
        at(16, burst("rings", 1800, 250, 4.0))
        at(24, tgt("mandala", 3.0, .5, .9))
        at(28, tgt("vortex", 3.0, .5, 1.0))
        at(31, noise(6)); at(31.5, alpha(0))
        at(32, burst("brand", 2400, 300, 3.2, 1.35, (330, 0)))
        at(40, tgt("rings", 4.0, .5))
        for j in range(10):
            at(48 + j, tgt(CH_SHAPES[j], 14.0, .6, .7, (330 if j % 2 == 0 else -330, 0)))
        at(58, tgt("sphere", 3.0, .5, 1.1))
        at(63, noise(5)); at(63.5, alpha(0))
        at(64, burst("galaxy", 900, 120, 1.6, .9))
        at(72, tgt("tunnel", 1.6, .6, .8))
        at(79, noise(5)); at(79.5, alpha(0))
        at(80, burst("mandala", 2600, 360, 3.0, 1.2))
        at(88, tgt("vortex", 3.0, .5, 1.0))
        for j, (idx, label, shape) in enumerate(MONT):
            b0 = 96 + j if j < 12 else 108 + (j - 12) * .5
            at(b0, tgt(shape, 14.0, .6, .68, (440 if j % 2 == 0 else -440, 0)))
        at(120, tgt("brand", 7.0, .5, .3, (OFF_HC[0], OFF_HC[1])))
        at(126.5, noise(4)); at(127.5, alpha(0))
        at(128, burst("brand", 1500, 200, 2.6, 1.15, (OFF_HC[0], OFF_HC[1])))
        S.sort(key=lambda e: e[0])

    # ------------------------------------------------------------ shared pieces
    def vacuum(self, b):
        v0 = max(x for x in VAC if x <= b)
        q = prog(b, v0, v0 + .5)
        cv = self.cv
        cv.ring((CX, CY), lerp(700, 1, float(ei(q))), 220 * (1 - q * .4), 2.0)
        cv.line((CX - 900 * (1 - q), CY), (CX + 900 * (1 - q), CY), 150 * (1 - q), 1)
        cv.disc((CX, CY), 2 + 6 * q, 255)
        self.fx["bloom"] = .75

    def wave_floor(self, v=150, tilt=300.0, kinds=("build", "drop", "drop2", "final")):
        t = self.t
        kicks = [(a, s) for a, s, x in self.env.ev["kick"] if a <= t and a > t - 3.2 and x in kinds]
        self.wave.draw(self.cv, t, kicks, cy=640 + tilt, v=v)

    # ================================================================ 0-16 PORTAL
    def s_portal(self):
        t, b, cv, au = self.t, self.b, self.cv, self.au
        heart = self.kick(.25, heart=True)
        fi = float(eo(prog(b, 0, 3)))
        fx.moire(cv, t, v=(14 + 14 * prog(b, 4, 15) + 24 * heart) * fi, spacing=17 - 7 * prog(b, 0, 15), sep=50 + 100 * prog(b, 2, 15) + 30 * heart, rot=t * 8)
        cv.disc((CX, 540), 2 + 7 * heart + 9 * au["low"], 255 * fi)
        for k in range(3):
            cv.ring((CX, 540), 36 + k * 22 + 180 * prog(b, 0, 15) ** 2 * (k + 1) * .5, 110 * fi * (1 - k * .25), 1.2)
        self.draw_cloud(gain=(.2 + .25 * prog(b, 10, 15)) * fi + .12 * heart, yaw=t * .14, pitch=.35, scale=1.0 + .05 * heart)
        self.draw_dust(.7)
        fx.spectrum_ring(cv, au["spec"], CX, 540, 330, 470, 120 * prog(b, 6, 15) * (1 - prog(b, 14.5, 15.5)))
        self.fold(6, t * .06, .35 * prog(b, 8, 15))
        self.dim(200, 380, 1720, 760, .4)
        # ---- "WHAT IS A GAME?": one letter per bell, height = pitch (a staircase you can hear)
        ln = self.L("WHAT IS A GAME?", "serif", 172, 400, 6)
        n = ln.n
        idx = ln.idx
        age = np.array([t - bt(2 + int(idx[i])) if ln.vis[i] else -1 for i in range(n)])
        pitch = np.array([sc.BELLS[int(idx[i])] if ln.vis[i] else 66 for i in range(n)])
        p = np.clip(age / .4, 0, 1)
        pop = np.where(age >= 0, np.exp(-np.maximum(age, 0) / .2), 0)
        dy = -(pitch - 66) * 5.5 * eo(np.clip(age / .25, 0, 1))
        a = eo(p)
        cx, cy = ln.centers(CX, 640, "center")
        q = float(prog(b, 13.4, 15.5))
        dxv = np.zeros(n)
        dyv = dy.copy()
        rot = np.zeros(n)
        if q > 0:
            ang = (q ** 1.5) * 4 * np.pi
            rx, ry = cx - CX, (cy + dy) - 540
            sc_ = 1 - .97 * float(ei(q))
            nx = (rx * np.cos(ang) - ry * np.sin(ang)) * sc_
            ny = (rx * np.sin(ang) + ry * np.cos(ang)) * sc_
            dxv, dyv = nx - rx, ny - ry + dy
            rot = -np.rad2deg(ang)
            a = a * (1 - float(ei(q)) ** .5)
        sxy = 1 + .3 * pop
        wg = 300 + 400 * pop
        ty.put(cv, ln, CX, 640, "center", dx=dxv, dy=dyv, sx=sxy, sy=sxy, rot=rot, a=a, wg=wg, blur=(1 - p) * 60)
        self.glint(ln, CX, 640, "center", pop, dx=dxv, dy=dyv, sx=sxy, sy=sxy, rot=rot, wg=wg)
        for i in range(n):
            if ln.vis[i] and age[i] > 0 and q < .6:
                self.mono(ty.note_name(pitch[i]), cx[i] + dxv[i], 640 + 54, 15, 150 * a[i] * (1 - q), "center", tr=2)
        self.fx["streak"] = .2 + .3 * heart
        self.fx["bloom"] = .5 + .25 * au["high"]
        self.hud("001 / WHAT IS A GAME?", show=float(prog(b, 0, 3)))

    # ================================================================ 16-32 BUILD
    def s_build(self):
        t, b, cv, au = self.t, self.b, self.cv, self.au
        k = self.kick(.16)
        q = prog(b, 16, 32)
        d, s = self.impact_flash(warm=False)
        fx.moire(cv, t * (1 + 3 * q), v=18 + 22 * q, spacing=18 - 8 * q, sep=100 + 200 * q, rot=t * 20)
        fx.rays(cv, CX, CY, 96, t * .2, v=14 + 34 * q * (.5 + k), r0=80)
        self.draw_cloud(gain=.4 + .25 * k, yaw=t * .3, pitch=.25, scale=1 + .04 * k)
        self.draw_dust(.8)
        self.fold(6 if b < 28 else 12, t * .12, .15 + .55 * q, 1.0 + .1 * k)
        self.feed(.45 * q, 1.015, .4)
        self.dim(80, 300, 1840, 900, .55)
        if b < 28:
            idx = int((b - 16) // 4)
            word = ["FEEL", "SEE", "PROVE"][idx]
            t0 = bt(16 + 4 * idx)
            ss = t - t0
            ln = self.LF(word, "serif", 600, 1700, 400)
            n = ln.n
            pop = self.notes.pop("arp", t, n, 60, 82, .16, .9)
            dk, _ = self.since("kick", ["build"])
            wv = np.exp(-((dk - np.arange(n) * .035) % BEAT) / .1)
            dx, a, bl = self.slam_arr(ln, CX, "center", ss, .3, .9, 120)
            ex = prog(b, 16 + 4 * idx + 3.75, 16 + 4 * idx + 4)
            sxy = 1 + .25 * pop + ex * 1.2
            kw = dict(dx=dx * (1 + ex * 3), dy=-70 * pop - 28 * wv, sx=sxy, sy=sxy, a=a * (1 - ex), wg=300 + 420 * wv, blur=bl + ex * 160)
            ty.put(cv, ln, CX, 700, "center", **kw)
            self.glint(ln, CX, 700, "center", pop, **{x: v for x, v in kw.items() if x not in ("a", "blur")})
            ty.put(cv, ln, CX, 360, "center", a=.16 * (1 - ex), stroke=2, sy=.5, dx=dx)
            ty.put(cv, ln, CX, 1010, "center", a=.16 * (1 - ex), stroke=2, sy=.5, dx=dx)
            self.shock(CX, CY, ss, 220, 2800, 3.0, .7)
            if ss < .06:
                self.fx["flash"] = max(self.fx["flash"], .28)
                self.glitch_bands(3, idx)
            self.mono(f"0{idx + 1} / {word}", 112, 250, 26, 210, tr=14)
            for j, nm in enumerate(("FEEL", "SEE", "PROVE")):
                x0 = 112 + j * 150
                fill = float(prog(b, 16 + 4 * j, 20 + 4 * j))
                cv.rect(x0, 1002, x0 + 130, 1003, 50)
                cv.rect(x0, 1002, x0 + 130 * fill, 1004, 230)
        else:
            r = float(prog(b, 28, 31.5))
            ln = self.LF("YOUR MOVE.", "serif", 330, 1600, 400)
            n = ln.n
            sn = self.pulse("snare", .05)
            gs = 1 + 1.2 * float(ei(r)) ** 1.5
            cx, _ = ln.centers(CX, 0, "center")
            jit = np.sin(np.arange(n) * 3.1 + self.i * 1.7) * 7 * sn
            a = 1 - .5 * float(sn > .35)
            ty.put(cv, ln, CX, 640, "center", dx=(cx - CX) * (gs - 1) + jit * 4, dy=jit * 3, sx=gs, sy=gs, rot=jit * r * 2, a=a, wg=300 + 400 * (.3 + sn))
            self.mono("YOUR MOVE", CX, 900, 28, 190 * r, "center", tr=24)
            self.fx["invert"] = float(sn > .4) * .8 * r
            self.glitch_bands(int(sn * 4 * r))
            self.fx["ca"] = 1 + 5 * r ** 2
            self.fx["zoom"] = 1 + .05 * r
        self.fx["streak"] = .25 + .3 * k
        self.fx["bloom"] = .5 + .3 * k
        self.hud("THE METHOD", show=1.0)

    # ================================================================ 32-64 DROP I
    def drop_bg(self, k, rot=0.0, kal=8, kmix=.5, tr=.74, wave=True, cloud=True, moire_v=22, **cam):
        t, cv = self.t, self.cv
        if wave:
            self.wave_floor(110, 360)
        fx.moire(cv, t * 2, v=moire_v + 18 * k, spacing=17, sep=140 + 100 * np.sin(t * .7), rot=t * 30)
        if cloud:
            c_ = dict(yaw=t * .35, pitch=.2 + .1 * np.sin(t * .5), scale=1 + .05 * k)
            c_.update(cam)
            self.draw_cloud(gain=.38 + .22 * k, **c_)
        self.draw_dust(.8)
        self.fold(kal, t * .25 + rot, kmix + .3 * k, 1.0 + .05 * k)
        self.feed(tr, 1.025, .6)

    def s_drop1(self):
        t, b, cv, au = self.t, self.b, self.cv, self.au
        d, s = self.impact_flash()
        k = self.punch(.03, 7.0, 3.0)
        kal = 8 if b < 48 else 6
        self.drop_bg(k, kal=kal, kmix=.25)
        if b < 40:
            self._title(t, b, k)
        elif b < 48:
            self._rings(t, b, k)
        elif b < 58:
            self._chapters(t, b, k)
        else:
            self._counter(t, b, k)
        self.fx["bloom"] = .34 + .26 * k + .08 * au["low"]
        self.fx["streak"] = .25 + .25 * k

    def _title(self, t, b, k):
        cv = self.cv
        ss = t - bt(32)
        self.shock(HC[0], HC[1], ss, 240, 3200, 3.5, .9)
        self.spokes(HC[0], HC[1], ss, 100, 230, .5)
        self.dim(0, 250, 1000, 1000, .35)
        rv = float(eo(prog(ss, .1, .9)))
        self.brand_mark(HC[0], HC[1], r=110, v=235, reveal=rv, rings=True, thread=True, lag=1.0)
        for j, (word, y) in enumerate((("Theory", 520), ("Gambit", 850))):
            ln = self.LF(word, "serif", 380, 1000, 400)
            pop = self.notes.pop("bass", t, ln.n, 28, 43, .13, 1.0)
            dx, a, bl = self.slam_arr(ln, 100, "left", ss - j * .1, .35, .9, 150, .02)
            kw = dict(dx=dx, dy=-26 * pop, sx=1 + .05 * pop, sy=1 + .22 * pop, wg=300 + 420 * pop)
            ty.put(cv, ln, 100, y, "left", a=a, blur=bl, **kw)
            self.glint(ln, 100, y, "left", pop, thr=.6, **kw)
        u = float(eo(prog(ss, 1.0, 1.6)))
        cv.line((108, 905), (108 + 700 * float(eio(prog(ss, .9, 1.7))), 905), 130 * u, 1)
        self.mono("116 THEORIES  /  ONE GAME EACH", 112, 960, 26, 210 * u, tr=12)
        self.hud("THEORY GAMBIT", show=1.0)

    def _rings(self, t, b, k):
        cv = self.cv
        ss = t - bt(40)
        self.dim(CX - 700, CY - 700, CX + 700, CY + 700, .5, 200)
        self.brand_mark(CX, CY, r=105, v=235, reveal=1.0, rings=False, thread=False, lag=1.0)
        T, S, M = self.notes.window("arp", t, .6)
        specs = [("FEEL IT  \u00b7  SEE IT  \u00b7  PROVE IT  \u00b7  ", 58, 330, 40, 1), ("THE GAME IS THE LESSON  \u00b7  ", 40, 470, -28, -1),
                 ("116 THEORIES  \u00b7  10 CHAPTERS  \u00b7  60 TO 90 SECONDS  \u00b7  ", 30, 590, 18, 1)]
        e = float(eo(prog(ss, 0, .6)))
        for j, (txt, size, rad, spd, dr) in enumerate(specs):
            ln = self.L(txt, "serif", size, 400, 4)
            ang0 = t * spd + j * 40
            angs = ang0 + np.rad2deg((ln.x + ln.adv / 2) / rad)
            pop = np.zeros(ln.n)
            for te, s_, m in zip(T, S, M):
                cen = ((m - 54) % 24) * 15 + t * spd * .5
                dd = (angs - cen + 180) % 360 - 180
                pop += s_ * np.exp(-(t - te) / .16) * np.exp(-dd ** 2 / (2 * 22 ** 2))
            pop = np.clip(pop, 0, 1.3)
            kw = dict(dr=pop * 16, a=e, wg=300 + 350 * pop, sx=1 + .3 * pop, sy=1 + .3 * pop)
            ty.put_ring(cv, ln, CX, CY, rad * (.4 + .6 * e), ang0, **kw)
            m_ = pop > .55
            if m_.any():
                kw["a"] = np.clip((pop - .5) * 2, 0, 1)
                ty.put_ring(cv, ln, CX, CY, rad * (.4 + .6 * e), ang0, layer="A", **kw)
        self.mono("60 - 90 SEC", CX, 1000, 22, 160 * e, "center", tr=10)
        self.hud("FEEL  /  SEE  /  PROVE", show=1.0)

    def _chapters(self, t, b, k):
        cv = self.cv
        j = int(b - 48)
        t0 = bt(48 + j)
        ss = t - t0
        roman, name = CHAPTERS[j]
        left = j % 2 == 0
        self.dim(60 if left else 900, 380, 1020 if left else 1860, 720, .35)
        nl = self.L(roman, "serif", 800, 300)
        wd = float(eo(prog(ss, 0, .25)))
        nx = 1500 if left else 420
        ty.put(cv, nl, nx, 820, "center", a=.22 * wd, stroke=2, sx=1 + .05 * k, sy=1 + .05 * k)
        ty.put(cv, nl, nx, 820, "center", a=.06 * wd)
        ln = self.LF(name, "serif", 168, 1050, 400)
        arp_n = self.notes.count("arp", t) - self.notes.count("arp", t0 - 1e-6)
        rev = min(ln.n, arp_n * 2 + 2)
        pop = self.notes.pop("arp", t, ln.n, 60, 82, .14, 2.2)
        show = np.arange(ln.n) < rev
        dx, a, bl = self.slam_arr(ln, 108 if left else 1812, "left" if left else "right", ss, .2, .5, 80)
        ty.put(cv, ln, 108 if left else 1812, 640, "left" if left else "right", dx=dx, dy=-30 * pop, a=a * show, sx=1 + .18 * pop, sy=1 + .18 * pop,
               wg=300 + 380 * pop, blur=bl, only=show)
        self.glint(ln, 108 if left else 1812, 640, "left" if left else "right", pop * show, dy=-30 * pop)
        self.mono(f"CHAPTER {roman}  /  {j + 1:02d} OF 10", 112 if left else 1808, 250, 26, 210, "left" if left else "right", tr=12)
        for i in range(10):
            cv.rect(112 + i * 40, 1002, 112 + i * 40 + 30, 1003, 230 if i <= j else 50)
        self.shock(1420 if left else 500, 540, ss, 210, 1900, 2.0, .4)
        if ss < .06:
            self.fx["flash"] = max(self.fx["flash"], .3)
            self.glitch_bands(3, j)
        self.hud(f"CHAPTER {roman} / {CHAPTERS[j][1].upper()[:28]}", show=1.0)

    def _counter(self, t, b, k):
        cv = self.cv
        ss = t - bt(58)
        self.dim(300, 150, 1620, 950, .35, 160)
        n_arp = self.notes.count("arp", t) - self.notes.count("arp", bt(58))
        val = int(round(116 * float(eo5(prog(b, 58, 61.2)))))
        ln = self.L(f"{val}", "serif", 560, 300)
        pop = np.clip(np.exp(-self.notes.last("arp", t)[0] / .1) * np.ones(ln.n), 0, 1)
        ty.put(cv, ln, CX, 640, "center", sx=1 + .04 * pop, sy=1 + .04 * pop, wg=300 + 300 * pop)
        self.mono("THEORIES", CX, 740, 34, 220 * float(eo(prog(b, 58.3, 59))), "center", tr=26)
        u = float(eo(prog(b, 61.2, 62.2)))
        if u > 0:
            self.mono("10 CHAPTERS    /    ONE GAME EACH    /    60 TO 90 SECONDS", CX, 880, 26, 190 * u, "center", tr=8)
            cv.line((CX - 560, 840), (CX + 560, 840), 100 * u, 1)
        for j in range(116):
            if j <= val:
                cv.disc((150 + (j % 58) * 28.2, 160 + (j // 58) * 18), 2.2, 220)
        q = float(prog(b, 62.5, 63.5))
        self.fx["zoom"] *= 1 + .9 * float(ei(q))
        self.fx["fade"] = 1 - float(ei(prog(b, 63.0, 63.5)))
        self.hud("THE CURRICULUM", show=1.0)

    # ================================================================ 64-80 BREAKDOWN
    def s_break(self):
        t, b, cv, au = self.t, self.b, self.cv, self.au
        ss = t - bt(64)
        heart = self.kick(.22, heart=True)
        gp = self.pulse("gstep", .07)
        self.fx["flash"] = max(0.0, .45 * (1 - ss / .5)) if ss < .5 else 0.0
        fx.moire(cv, t, v=34 + 18 * gp, spacing=20, sep=90 + 40 * np.sin(t * .4), rot=t * 5, th=1.0)
        for r in range(8):
            cv.ring((CX, CY), 160 + r * 62 + 26 * gp * (r % 2 or -1), 30 + 70 * gp, 1.0)
        self.draw_cloud(gain=.85, yaw=t * .12, pitch=.9 + .05 * np.sin(t * .3), scale=1.0, cam_z=-100)
        self.draw_dust(.8)
        age, m, s_ = self.notes.last("lead", t)
        if m > 0:
            self.sk += ((2 + ((m - 76) % 12) / 12 * 5) - self.sk) * .3
        if b >= 72:
            fx.spiro(cv, 1380, 520, 300 + 40 * gp, self.sk, t * .8, 230, 520)
            fx.spiro(cv, 1380, 520, 215, self.sk + .5, -t * .6, 120, 360, 1.0, False)
        fx.spectrum_ring(cv, au["spec"], CX if b < 72 else 1380, CY if b < 72 else 520, 420, 520, 110 * (b >= 72 or ss > 1))
        self.fold(6, t * .05, .3 + .2 * gp)
        self.feed(.8, 1.012, .3)
        if b < 72:
            for j, (txt, b0, y, size) in enumerate((("No lectures.", 64, 400, 170), ("No tutorials.", 66, 590, 170), ("Just play.", 68, 790, 230))):
                ln = self.LF(txt, "serif", size, 1300, 300 if j < 2 else 400)
                t0 = bt(b0)
                age_l = t - t0 - np.arange(ln.n) * sc.BEAT / 4 * .5
                p = np.clip(age_l / .3, 0, 1)
                flick = .65 + .35 * (self.env.since("gstep", self.i)[0] < sc.S16)
                a = eo(p) * (flick if b >= 68 else 1.0)
                pop = np.exp(-np.maximum(age_l, 0) / .18) * (age_l >= 0)
                kw = dict(dx=0, dy=(1 - eo(p)) * 60 - 16 * pop, sx=1 + .12 * pop, sy=1 + .12 * pop, wg=300 + 300 * pop)
                ty.put(cv, ln, 130, y, "left", a=a, blur=(1 - p) * 40, **kw)
                self.glint(ln, 130, y, "left", pop, thr=.5, **kw)
            self.hud("THE METHOD", show=1.0)
        elif b < 76:
            self._method(t, b)
        else:
            self._ready(t, b)

    def _method(self, t, b):
        cv = self.cv
        ss = t - bt(72)
        stage = min(2, int(b - 72))
        a = float(eo(prog(ss, 0, .5)))
        grow = [prog(ss, .1 + .25 * j, .35 + .25 * j) for j in range(4)]
        self.fig_matrix(1380, 560, 160, (.5, .3, 1.0, .8), grow, rings=True, arrows=prog(b, 73, 74) if stage >= 1 else 0.0, hl_row=1 if stage == 2 else None,
                        hl=prog(b, 74, 74.6), v=235 * a)
        tk = self.since("tick")[0]
        if tk < .15:
            cv.ring((1380 + (-80 if stage == 0 else 80), 640), 10 + tk * 420, 200 * (1 - tk / .15), 1.5)
        beats = ["FEEL", "SEE", "PROVE"]
        words = ["Play first.", "See the structure.", "Prove it."]
        ln = self.LF(words[stage], "serif", 150, 1000, 300)
        t0 = bt(72 + stage)
        dx, al, bl = self.slam_arr(ln, 130, "left", t - t0, .25, .6, 80)
        pop = self.notes.pop("bell", t, ln.n, 78, 100, .2, 2.0)
        ty.put(cv, ln, 130, 520, "left", dx=dx, a=al, blur=bl, dy=-20 * pop, wg=300 + 300 * pop)
        for j in range(3):
            x0 = 130 + j * 170
            fill = float(eo(prog(b, 72 + j, 72.9 + j)))
            cv.rect(x0, 600, x0 + 150, 601, 50)
            cv.rect(x0, 600, x0 + 150 * fill, 602, 240)
            self.mono(beats[j], x0, 585, 18, 230 if j <= stage else 90, tr=4)
        self.mono("60 - 90 SEC", 1380, 900, 22, 160 * a, "center", tr=10)
        self.hud("MOBILE FIRST", show=1.0)

    def _ready(self, t, b):
        cv = self.cv
        ln = self.L("READY?", "serif", 400, 400, 6)
        RT = [76, 77, 78, 78.5, 79, 79.25]
        n = ln.n
        age = np.array([t - bt(RT[int(ln.idx[i])]) if ln.vis[i] else -1 for i in range(n)])
        sn = self.pulse("snare", .06)
        r = float(prog(b, 76, 79.5))
        pop = np.where(age >= 0, np.exp(-np.maximum(age, 0) / .14), 0)
        cx, _ = ln.centers(CX, 0, "center")
        gs = 1 + .9 * float(ei(r)) ** 2
        jit = np.sin(np.arange(n) * 2.3 + self.i * 1.3) * 6 * sn
        a = eo(np.clip(age / .12, 0, 1)) * (1 - .4 * float(sn > .35))
        kw = dict(dx=(cx - CX) * (gs - 1) + jit * 3, dy=jit * 4, sx=gs * (1 + .3 * pop), sy=gs * (1 + .3 * pop), rot=jit * r * 3, wg=300 + 400 * pop)
        ty.put(cv, ln, CX, 650, "center", a=a, **kw)
        self.glint(ln, CX, 650, "center", pop, **kw)
        self.mono("YOUR MOVE", CX, 800 + 160 * float(ei(r)), 28, 190, "center", tr=24)
        for j in range(12):
            ph = (j / 12 + (t - bt(76)) * .5 * (1 + (t - bt(76)))) % 1
            cv.ring((CX, CY), 30 + 760 * ph ** 2, 160 * ph, 1.0 + 2 * ph)
        self.fx["ca"] = 1 + 5 * r ** 2
        if b > 78.5:
            self.fx["invert"] = float(sn > .35) * (r - .5) * .8
            self.glitch_bands(int(sn * 3))
        if b > 79.2:
            self.fx["zoom"] *= 1 + .9 * float(ei(prog(b, 79.2, 79.5)))
            self.fx["fade"] = 1 - float(ei(prog(b, 79.3, 79.5)))
        self.hud("THE CURRICULUM", show=1.0)

    # ================================================================ 80-128 DROP II
    def s_drop2(self):
        t, b, cv, au = self.t, self.b, self.cv, self.au
        d, s = self.impact_flash()
        k = self.punch(.035, 9.0, 3.5)
        self.wave_floor(120, 330)
        fx.moire(cv, t * 2.5, v=24 + 22 * k, spacing=16, sep=160 + 120 * np.sin(t * .9), rot=t * 40)
        fx.rays(cv, CX, CY, 120, t * .3, v=14 + 30 * k, r0=100)
        age, m, s_ = self.notes.last("lead", t)
        if m > 0:
            self.sk += ((2 + ((m - 76) % 12) / 12 * 6) - self.sk) * .35
        if b < 120:
            fx.mandala(cv, CX, CY, 360 + 40 * k, 12, t * .25, 110 + 80 * k, 5, k)
            fx.spiro(cv, CX, CY, 420, self.sk, t * 1.2, 160, 480, 1.2, False)
        self.draw_cloud(gain=.36 + .2 * k, yaw=t * .4, pitch=.25, scale=1.0 + .05 * k)
        self.draw_dust(.8)
        self.fold(12 if b < 112 else 8, t * .3, .45 + .3 * k, 1.0 + .06 * k)
        self.feed(.76, 1.03, -.8)
        self.dim(0, 220, 1920, 1020, .45, 120)
        if b < 96:
            self._outs(t, b, k)
        elif b < 120:
            self._montage(t, b, k)
        else:
            self._play(t, b, k)
        if b < 120:
            fx.note_river(cv, self.notes, "lead", t, 112, 1000, 930, 1010, 72, 92, 2.4, 200)
            fx.spectrum_bars(cv, au["spec"], 1040, 1808, 1010, 70, 150, False)
        self.fx["bloom"] = .36 + .3 * k + .1 * au["low"]
        self.fx["streak"] = .25 + .25 * k
        self.fx["warm"] = .06 + .1 * k

    def _outs(self, t, b, k):
        cv = self.cv
        idx = int((b - 80) // 4)
        t0 = bt(80 + 4 * idx)
        ss = t - t0
        ex = prog(b, 80 + 4 * idx + 3.75, 80 + 4 * idx + 4)
        if idx < 3:
            word = ["OUTSMART.", "OUTPLAY.", "OUTTHINK."][idx]
            ln = self.LF(word, "serif", 430, 1740, 400)
            pop = self.notes.pop("lead", t, ln.n, 74, 90, .22, 1.3)
            dx, a, bl = self.slam_arr(ln, CX, "center", ss, .3, .9, 150)
            sxy = 1 + .2 * pop + float(ex) * 1.6
            kw = dict(dx=dx * (1 + ex * 2), dy=-40 * pop, sx=sxy, sy=1 + .2 * pop + .03 * k, wg=300 + 420 * pop)
            ty.put(cv, ln, CX, 640, "center", a=a * (1 - ex), blur=bl + ex * 200, **kw)
            self.glint(ln, CX, 640, "center", pop, thr=.5, **kw)
            for yy in (310, 890):
                ty.put(cv, ln, CX, yy, "center", a=.17 * (1 - ex), stroke=2, sy=.5)
            self.mono(["01  /  YOU", "02  /  THEM", "03  /  THE ROOM"][idx], 112, 250, 26, 200, tr=12)
        else:
            for j, (txt, y, dly) in enumerate((("EVERY", 560, 0.0), ("RIVAL.", 980, .5 * BEAT))):
                ln = self.LF(txt, "serif", 520, 1700, 400)
                pop = self.notes.pop("lead", t, ln.n, 74, 90, .22, 1.3)
                dx, a, bl = self.slam_arr(ln, CX, "center", ss - dly, .25, .9, 150)
                kw = dict(dx=dx, dy=-40 * pop, sx=1 + .2 * pop, sy=1 + .2 * pop, wg=300 + 420 * pop)
                ty.put(cv, ln, CX, y, "center", a=a, blur=bl, **kw)
                self.glint(ln, CX, y, "center", pop, thr=.5, **kw)
            if b >= 95:
                sn = self.pulse("snare", .06)
                self.fx["invert"] = float(sn > .4) * .5
                self.glitch_bands(int(sn * 4))
        self.shock(CX, CY, ss, 240, 3200, 3.5, .9)
        self.spokes(CX, CY, ss, 100, 230, .5)
        self.lead_readout()
        self.hud(None, show=1.0)

    def _montage(self, t, b, k):
        cv = self.cv
        if b < 108:
            j = int(b - 96)
            t0 = bt(96 + j)
        else:
            j = 12 + int((b - 108) * 2)
            t0 = bt(108 + (j - 12) / 2)
        j = min(j, len(MONT) - 1)
        num, label, shape = MONT[j]
        ss = t - t0
        left = j % 2 == 0
        mech = j % 4
        x, al = (108, "left") if left else (1812, "right")
        ln = self.LF(label, "serif", 250, 1000, 400)
        n = ln.n
        pop = self.notes.pop("lead", t, n, 74, 90, .2, 1.6) + .6 * self.notes.pop("arp", t, n, 54, 80, .1, 1.2)
        pop = np.clip(pop, 0, 1.3)
        nb = self.L(f"{num:03d}", "mono", 600, 300, -12)
        ty.put(cv, nb, CX, 800, "center", a=.2 * float(eo(prog(ss, 0, .1))), stroke=2)
        y = 620
        if mech == 0:
            dx, a, bl = self.slam_arr(ln, x, al, ss, .14, .9, 110)
            kw = dict(dx=dx, dy=-30 * pop, sx=1 + .15 * pop, sy=1 + .15 * pop, wg=300 + 380 * pop)
            ty.put(cv, ln, x, y, al, a=a, blur=bl, **kw)
            self.glint(ln, x, y, al, pop, **kw)
        elif mech == 1:
            buf = ty.compose(ln, x=x, y=y, align=al, wg=300 + 380 * pop)
            amp = 160 * float(np.exp(-ss / .12))
            ty.slit_blit(cv, buf, y - 200, y + 90, 12, lambda i: amp * np.sin(i * 1.9 + j) * (1 if i % 2 else -1))
            self.glint(ln, x, y, al, pop)
        elif mech == 2:
            p = np.clip((ss - np.arange(n) * .012) / .22, 0, 1)
            ty.put(cv, ln, x, y, al, dy=-420 * (1 - eo5(p)) - 30 * pop, a=np.clip(p * 4, 0, 1), blur=(1 - p) * 60, wg=300 + 380 * pop, sy=1 + (1 - p) * 1.5)
            self.glint(ln, x, y, al, pop)
        else:
            p = np.clip((ss - np.arange(n) * .008) / .2, 0, 1)
            rot = 120 * (1 - eo5(p)) * np.where(np.arange(n) % 2, 1, -1)
            ty.put(cv, ln, x, y, al, rot=rot, a=np.clip(p * 4, 0, 1), sx=1 + (1 - p) * 1.2 + .15 * pop, sy=1 + (1 - p) * 1.2 + .15 * pop, wg=300 + 380 * pop)
            self.glint(ln, x, y, al, pop)
        self.mono(f"{num:03d} / 116", 112 if left else 1808, 250, 26, 200, al, tr=10)
        self.shock(1420 if left else 500, 540, ss, 210, 1900, 2.0, .4)
        if ss < .08:
            self.fx["flash"] = max(self.fx["flash"], .3 * (1 - ss / .08))
            self.glitch_bands(3, j)
        if b >= 108:
            self.fx["ca"] = 4
        self.lead_readout()
        self.hud(f"{num:03d} / {label.upper()[:30]}", show=1.0)

    def _play(self, t, b, k):
        cv = self.cv
        rows = [("PLAY", 120, 540, 520, "left", 100), ("THE", 122, 780, 260, "right", 1820), ("THEORY.", 124, 1010, 470, "left", 100)]
        for txt, b0, y, size, al, x in rows:
            ln = self.LF(txt, "serif", size, 1700, 400)
            ss = t - bt(b0)
            if ss < 0:
                continue
            n = ln.n
            wave = np.exp(-np.maximum(ss - np.arange(n) * .03, 0) / .16)
            dx, a, bl = self.slam_arr(ln, x, al, ss, .2, .9, 140)
            kw = dict(dx=dx, dy=-30 * wave, sx=1 + .12 * wave, sy=1 + .12 * wave, wg=300 + 420 * wave)
            ty.put(cv, ln, x, y, al, a=a, blur=bl, **kw)
            self.glint(ln, x, y, al, wave, thr=.5, **kw)
        for hb in (120, 122, 124, 125):
            ss = t - bt(hb)
            if 0 <= ss < .6:
                self.shock(CX, CY, ss, 240, 3000, 3.2, .6)
                if ss < .05:
                    self.fx["flash"] = max(self.fx["flash"], .35)
        sn = self.pulse("snare", .05)
        hey = self.notes.last("hey", t)
        if b >= 122:
            self.fx["invert"] = float(hey[0] < .06) * .5
            self.glitch_bands(int(sn * 4) + int(hey[0] < .1) * 3)
        if b >= 126.4:
            q = prog(b, 126.4, 127.5)
            self.fx["zoom"] *= 1 + .9 * float(ei(q))
            self.fx["fade"] = 1 - float(ei(prog(b, 127.0, 127.5)))
        self.mono("PLAY THE THEORY", 112, 1000, 22, 160, tr=10)
        self.hud("PLAY THE THEORY", show=1.0)

    # ================================================================ 128-150 RESOLVE
    def s_resolve(self):
        t, b, cv, au = self.t, self.b, self.cv, self.au
        ss = t - bt(128)
        d, s = self.impact_flash()
        k = self.kick(.3, heart=True)
        self.shock(HC[0], HC[1], ss, 230, 2400, 3.0, 1.1)
        self.spokes(HC[0], HC[1], ss, 80, 200, .6, seed=9)
        fx.moire(cv, t * .6, v=22 + 20 * float(eo(prog(ss, 0, 2))), spacing=22, sep=70, rot=t * 3, cx=HC[0], cy=HC[1])
        self.draw_cloud(gain=1.0, scale=1.0)
        self.draw_dust(.8)
        rv = float(eo(prog(ss, .35, 1.4)))
        fx.spectrum_ring(cv, au["spec"], HC[0], HC[1], 330, 400, 110 * rv, t * .1)
        self.brand_mark(HC[0], HC[1], r=120, v=240, reveal=rv, rings=True, thread=True, lag=1.0, warm=True)
        self.fx["warm"] = .35 * rv
        for j, (word, y) in enumerate((("Theory", 500), ("Gambit", 810))):
            ln = self.LF(word, "serif", 340, 1000, 400)
            pop = self.notes.pop("bell", t, ln.n, 80, 94, .5, 1.2)
            dx, a, bl = self.slam_arr(ln, 100, "left", ss - j * .1, .5, .9, 160, .02)
            kw = dict(dx=dx, dy=-14 * pop, wg=300 + 300 * pop)
            ty.put(cv, ln, 100, y, "left", a=a, blur=bl, **kw)
            self.glint(ln, 100, y, "left", pop, thr=.5, **kw)
        a = float(eo(prog(ss, 1.0, 1.6)))
        cv.line((108, 860), (108 + 560 * float(eio(prog(ss, .9, 1.7))), 860), 130 * a, 1)
        nb, bage, bm, bs = self.notes.count("bell", t) - 1, *self.notes.last("bell", t)[:3]
        for j, wd in enumerate(("FEEL", "SEE", "PROVE")):
            lit = (nb % 3 == j) * np.exp(-bage / .5)
            self.mono(wd, 112 + j * 150, 912, 26, (140 + 110 * lit) * a, tr=12)
        u = float(eo(prog(ss, 1.8, 2.4)))
        self.mono("theorygambit.github.io", 112, 970, 30, 235 * u, tr=4)
        bb = float(eo(prog(ss, 2.2, 2.8)))
        if bb > 0:
            bx, by, bw, bh = 1250 - 150, 940, 300, 72
            cv.poly([(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)], 220 * bb, 1.5, True)
            pw = self.L("PLAY NOW", "sans", 30, 400, 10)
            ty.put(cv, pw, 1250, by + 47, "center", a=bb)
            br = (ss * .9) % 1
            cv.poly([(bx - 20 * br, by - 20 * br), (bx + bw + 20 * br, by - 20 * br), (bx + bw + 20 * br, by + bh + 20 * br), (bx - 20 * br, by + bh + 20 * br)],
                    90 * bb * (1 - br), 1.0, True)
        self.hud(None, show=.6, matrix=False)
        self.mono("hassanireza.github.io", 1808, 994, 18, 110 * u, "right", tr=3)
        self.fx["fade"] = float(1 - eio(prog(t, 57.6, 60.0)))
        self.fx["bloom"] = .55

    # ------------------------------------------------------------ frame
    def render(self, i, post=True):
        self.begin(i)
        b = self.b
        if any(v <= b < v + .5 for v in VAC):
            self.vacuum(b)
        elif b < 16:
            self.s_portal()
        elif b < 32:
            self.s_build()
        elif b < 64:
            self.s_drop1()
        elif b < 80:
            self.s_break()
        elif b < 128:
            self.s_drop2()
        else:
            self.s_resolve()
        return self.post.run(self.cv, self.fx) if post else None
