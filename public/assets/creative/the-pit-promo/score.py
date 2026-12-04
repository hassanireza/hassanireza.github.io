"""THE PIT promo - score + event timeline.  150 BPM, D phrygian, 30.000 s.
One event list feeds the synth AND the picture (timeline.json), so every hit lands on a whole frame (12 frames per beat).
Sections (beats): 0-8 cold open | 8-16 title drop | 16-26 build the fighter | 26-38 the duel | 38-56 six chapters |
                  56-64 the bosses | 64-75 end card.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
BPM = 150
BEAT = 60.0 / BPM
DUR = 30.0
N = int(SR * DUR)
rng = np.random.default_rng(7)
bt = lambda b: b * BEAT
mtof = lambda m: 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)

CHAPTERS = ["rig", "ring", "drill", "vault", "lords", "cart"]
# duel: (beat, who, move, pose, dmg)   Mote = 0, Rust = 1
DUEL = [(30, 0, "punch", "punch", 4), (31, 1, "kick", "kick", 3), (32, 0, "sweep", "kick", 4), (33, 1, "punch", "punch", 3),
        (34, 0, "fireball", "cast", 6), (35, 1, "rage", "rage", 0), (36, 0, "fireball", "cast", 6), (37, 0, "punch", "punch", 4)]
TYPED = 'hero = {"name": "Mote", "hp": 30, "attack": 6, "defense": 2}'


def events():
    ev = {k: [] for k in ("kick", "impact", "key", "hit", "part", "chap", "gong", "check", "pass", "ko")}
    for b in np.arange(8, 56, 1.0):
        ev["kick"].append(float(bt(b)))
    for b in np.arange(56, 64, 2.0):
        ev["kick"].append(float(bt(b)))
    for b in np.arange(64, 68, 1.0):
        ev["kick"].append(float(bt(b)))
    for b in (8, 16, 28, 38, 56, 64, 68):
        ev["impact"].append(float(bt(b)))
    for b in (0, 8, 64):
        ev["gong"].append(float(bt(b)))
    for i, ch in enumerate(TYPED):
        ev["key"].append(dict(t=float(bt(18.0 + i * 0.085)), i=i))     # one char per frame (0.085 beat = 1.02 frames): typed by beat 23.2
    ev["check"] = [float(bt(23.5 + i * 0.4)) for i in range(4)]
    ev["pass"] = [float(bt(25.0))]
    for (b, who, mv, pose, dmg) in DUEL:
        ev["hit"].append(dict(t=float(bt(b + 0.25)), t0=float(bt(b)), who=who, move=mv, pose=pose, dmg=dmg))
    ev["ko"].append(float(bt(37.5)))
    for k, c in enumerate(CHAPTERS):
        b0 = 38 + 3 * k
        ev["chap"].append(dict(t=float(bt(b0)), id=c))
        for j, off in enumerate((0.5, 1.0, 1.5, 2.0)):
            ev["part"].append(dict(t=float(bt(b0 + off)), id=c, j=j))
    return ev


# ------------------------------------------------------------------ dsp
def _sos(kind, fc, order=2):
    return butter(order, np.clip(fc, 20, SR / 2 - 300) / (SR / 2), kind, output="sos")


def lp(x, f, o=2):
    return sosfilt(_sos("low", f, o), x)


def hp(x, f, o=2):
    return sosfilt(_sos("high", f, o), x)


def bp(x, lo, hi, o=2):
    return sosfilt(butter(o, [max(20, lo) / (SR / 2), min(hi, SR / 2 - 300) / (SR / 2)], "band", output="sos"), x)


def sat(x, d=2.0):
    return np.tanh(x * d) / np.tanh(d)


def tt(d):
    return np.arange(int(d * SR)) / SR


def noise(d):
    return rng.standard_normal(int(d * SR))


def env_ad(d, a=.003, k=6.0):
    t = tt(d)
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-k * t / d)


class Bus:
    def __init__(s):
        s.L = np.zeros(N + SR * 8)
        s.R = np.zeros(N + SR * 8)

    def put(s, sig, t, g=1.0, pan=0.0):
        i = int(round(t * SR))
        if i < 0 or i >= N:
            return
        sig = sig[: len(s.L) - i]
        a = (pan + 1) * np.pi / 4
        s.L[i:i + len(sig)] += sig * g * np.cos(a)
        s.R[i:i + len(sig)] += sig * g * np.sin(a)


def reverb_ir(d=2.8):
    t = tt(d)
    L = hp(lp(noise(d), 5200), 150) * np.exp(-7.0 * t / d)
    R = hp(lp(noise(d), 5200), 150) * np.exp(-7.0 * t / d)
    pre = int(.018 * SR)
    L, R = np.r_[np.zeros(pre), L], np.r_[np.zeros(pre), R]
    return L / np.sqrt((L ** 2).sum()), R / np.sqrt((R ** 2).sum())


# ------------------------------------------------------------------ voices
def v_kick():
    d = .42
    t = tt(d)
    f = 46 + 130 * np.exp(-t * 42)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    c = np.zeros_like(t)
    c[:int(.012 * SR)] = hp(noise(.012), 2500) * .6
    return sat(x + c, 1.6)


def v_taiko(f0=96, g=1.0, d=.9):
    t = tt(d)
    f = f0 * .55 + f0 * .9 * np.exp(-t * 18)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5.5)
    n = lp(noise(d), 900) * np.exp(-t * 22) * .8
    sk = bp(noise(.04), 1800, 5200) * np.exp(-tt(.04) * 90)
    n[:len(sk)] += sk * .6
    return sat(x + n, 1.8) * g


def v_gong(f0=62, d=6.0, g=1.0):
    t = tt(d)
    x = np.zeros_like(t)
    for r, a, k in ((1, 1, .55), (1.51, .7, .7), (2.09, .6, .9), (2.63, .45, 1.1), (3.17, .35, 1.4), (4.12, .25, 1.8), (5.4, .15, 2.6)):
        x += a * np.sin(2 * np.pi * f0 * r * t * (1 + .002 * np.sin(t * (2 + r)))) * np.exp(-k * t)
    sh = hp(noise(d), 3500) * np.exp(-2.4 * t) * .08
    return sat(x * np.minimum(1, t / .015) + sh, 1.2) * g


def v_clap(g=1.0):
    d = .3
    t = tt(d)
    x = np.zeros_like(t)
    for o in (0, .011, .022):
        i = int(o * SR)
        n = bp(noise(.2), 1100, 3800) * np.exp(-tt(.2) * 40)
        x[i:i + len(n)] += n
    x += bp(noise(d), 900, 3000) * np.exp(-t * 14) * .5
    x += np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28) * .5
    return sat(x, 1.5) * g


def v_hat(open_=False):
    d = .22 if open_ else .05
    return hp(noise(d), 7500) * env_ad(d, .001, 9 if open_ else 7)


def v_clank(f=180, d=.9):
    t = tt(d)
    x = np.zeros_like(t)
    for r, a in ((1, 1), (2.76, .7), (5.4, .5), (8.93, .3), (11.34, .2)):
        x += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * (6 + 5 * r))
    x += bp(noise(d), 2000, 9000) * np.exp(-t * 40) * .6
    return sat(x, 1.7) * .6


def v_riser(d):
    t = tt(d)
    u = (t / d) ** 2.2
    n = noise(d)
    out = np.zeros_like(t)
    K = 24
    Lb = len(t) // K + 1
    for k in range(K):
        a, b = k * Lb, min(len(t), (k + 1) * Lb + 512)
        if a >= len(t):
            break
        q = (k / (K - 1)) ** 1.5
        out[a:b] += bp(n[a:b], 200 + 7000 * q, 700 + 9500 * q) * np.hanning(b - a) ** .3
    out /= np.abs(out).max() + 1e-9
    f = 90 + 1400 * u
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * .35
    return (out * .8 + tone) * u ** 1.1


def v_impact(d=2.4):
    t = tt(d)
    f = 36 + 160 * np.exp(-t * 30)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.4)
    n = lp(noise(d), 4200) * np.exp(-t * 7) * .7
    return sat(x * 1.2 + n, 1.8)


def v_bass(m, d):
    t = tt(d)
    ph = np.cumsum(np.full(len(t), float(mtof(m)))) / SR
    x = (2 * (ph % 1) - 1) * .6 + np.sign(np.sin(2 * np.pi * ph)) * .3 + np.sin(2 * np.pi * ph) * .8
    e_ = np.exp(-t * 14)
    x = lp(x, 520) * (1 - e_) + lp(x, 1000) * e_
    return sat(x, 2.2) * env_ad(d, .004, 3.4)


def v_saw(m, d, cut=2400, det=.12, k=3.0, a=.004):
    t = tt(d)
    x = np.zeros_like(t)
    for dt in (-det, 0, det):
        ph = np.cumsum(np.full(len(t), float(mtof(m + dt)))) / SR
        x += 2 * (ph % 1) - 1
    e_ = np.exp(-t * 8)
    x = x / 3
    x = lp(x, cut * .4) * (1 - e_) + lp(x, cut) * e_
    return sat(x, 1.8) * env_ad(d, a, k)


def v_choir(m, d, vow="a"):
    t = tt(d)
    f = float(mtof(m))
    vib = 1 + .004 * np.sin(2 * np.pi * 5.2 * t)
    ph = np.cumsum(f * vib) / SR
    src = (2 * (ph % 1) - 1) + .5 * (2 * ((2 * ph) % 1) - 1)
    F = {"a": (700, 1100, 2500), "o": (450, 800, 2400), "u": (320, 800, 2200)}[vow]
    x = sum(bp(src, fc * .85, fc * 1.15, 2) * w for fc, w in zip(F, (1, .6, .3)))
    e = np.minimum(1, t / (d * .35)) * np.minimum(1, (d - t) / (d * .4 + 1e-6))
    return x * e * .9


def v_pluck(m, d=.28):
    return v_saw(m, d, cut=3600, det=.08, k=7, a=.002)


def v_key():
    d = .05
    t = tt(d)
    return hp(noise(d), 3000) * np.exp(-t * 120) * .7 + np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 90) * .35


def v_blip(m, d=.4):
    t = tt(d)
    f = float(mtof(m))
    return np.sin(2 * np.pi * f * t + 2 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t * 14)) * np.exp(-t * 9)


def v_bell(m, d=3.4):
    t = tt(d)
    f = float(mtof(m))
    return np.sin(2 * np.pi * f * t + 3.5 * np.exp(-t * 3) * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t * 1.7)


def v_punch(heavy=1.0):
    d = .35
    t = tt(d)
    f = 60 + 220 * np.exp(-t * 55)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14) * heavy
    c = bp(noise(d), 600, 5000) * np.exp(-t * 36) * .9
    return sat(x + c, 2.0)


def v_zap(d=.7):
    t = tt(d)
    f = 3200 * np.exp(-t * 5) + 200
    x = np.sin(2 * np.pi * np.cumsum(f) / SR + 4 * np.sin(2 * np.pi * 70 * t))
    return sat(x * np.exp(-t * 5) + hp(noise(d), 4000) * np.exp(-t * 9) * .3, 1.4) * .8


def v_ko():
    d = 1.6
    t = tt(d)
    f = 160 * np.exp(-t * 1.6) + 28
    return sat(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.4), 1.6)


def build():
    ev = events()
    dry, wet = Bus(), Bus()
    duck = np.ones(N + SR * 8)
    D = 38  # D2

    def P(sig, b, g=1.0, pan=0.0, send=0.0):
        dry.put(sig, bt(b), g, pan)
        if send:
            wet.put(sig, bt(b), g * send, pan)

    def PT(sig, t, g=1.0, pan=0.0, send=0.0):
        dry.put(sig, t, g, pan)
        if send:
            wet.put(sig, t, g * send, pan)

    def vac(b0, b1):
        i0, i1 = int(bt(b0) * SR), int(bt(b1) * SR)
        duck[i0:i1] = np.linspace(.5, 0, i1 - i0)

    # ---------------- COLD OPEN 0-8
    PT(v_gong(55, 7.0), 0, 1.0, 0, .5)
    t8 = tt(bt(8))
    dr = sum(np.sin(2 * np.pi * float(mtof(m)) * t8 + 1.2 * np.sin(2 * np.pi * .13 * t8)) for m in (26, 38, 39)) * .16
    dr = lp(dr, 420) * np.minimum(1, t8 / 2.5)
    PT(dr, 0, 1.0, 0, .3)
    for b, s in ((0.0, .9), (2, .7), (4, .8), (5, .8), (6, .9), (6.5, .8), (7, 1.0), (7.5, 1.0)):
        P(v_taiko(80 + 20 * s, s), b, .9, 0, .35)
    P(v_riser(bt(4.6)), 3.4, .55, 0, .3)
    for b in (1.5, 2.5, 3.5, 4.5, 5.5):
        P(v_clank(900 + 60 * b, .5), b, .35, -.4 if int(b) % 2 else .4, .5)
    for i, b in enumerate((.5, 2.0, 3.5, 5.0, 6.0)):
        P(v_choir(50 + (0, 1, 0, 3, 1)[i], 1.8, "o"), b, .5, 0, .6)
    for i, r in enumerate((6.0, 6.5, 7.0, 7.25, 7.5, 7.625, 7.75)):
        P(v_clap(.3 + .5 * i / 6), r, .5, 0, .2)
    vac(7.75, 8.0)

    # ---------------- helpers for the groove
    bassA = [0, 0, None, 0, 3, None, 0, None, 0, 0, None, 0, 1, None, 0, 3]
    bassB = [0, 0, None, 0, 3, None, 0, None, 0, None, 5, None, 3, 1, 0, None]

    def bass_bar(b0, pat, g=1.0):
        for s, st in enumerate(pat):
            if st is not None:
                P(v_bass(D + st, bt(.25) * .92), b0 + s * .25, .62 * g)

    def hats(b0, b1, step=.5, g=.5):
        b = b0
        while b < b1 - 1e-6:
            acc = (b % 1) == .5
            P(v_hat(open_=acc and step == .5 and int(b) % 2 == 1), b, g * (1.0 if acc else .55), rng.uniform(-.3, .3))
            b += step

    def stab(b0, notes, g=1.0):
        for n in notes:
            P(v_saw(n, bt(.3) * 2.4, cut=3000, det=.18, k=5), b0, .17 * g, 0, .25)

    def groove(b0, b1, pat=None, snare=True):
        b, i = b0, 0
        while b < b1 - 1e-6:
            for k in range(4):
                P(v_kick(), b + k, .95)
            if snare:
                P(v_clap(), b + 1, .65, 0, .22)
                P(v_clap(), b + 3, .65, 0, .22)
            bass_bar(b, (bassA, bassB)[i % 2] if pat is None else pat)
            b += 4
            i += 1

    L1 = [(0, 74, 1), (1, 75, .5), (1.5, 74, .5), (2, 72, 1), (3, 70, .5), (3.5, 69, .5)]
    L2 = [(0, 74, 1), (1, 77, .5), (1.5, 75, .5), (2, 74, 1), (3, 72, 1)]

    # ---------------- TITLE DROP 8-16
    P(v_impact(), 8, 1.0, 0, .5)
    P(v_gong(49, 7), 8, .8, 0, .6)
    P(v_taiko(70, 1.0, 1.1), 8, 1.0, 0, .4)
    groove(8, 16)
    hats(8, 16, .5, .5)
    for bar in (8, 12):
        for o, notes in ((0, (50, 57)), (1.5, (51, 58)), (3, (50, 57))):
            stab(bar + o, notes)
        P(v_choir(50, 3.6, "a"), bar, .6, 0, .7)
        P(v_choir(57, 3.6, "a"), bar, .5, 0, .7)
    for b in np.arange(9.5, 16, 2.0):
        P(v_taiko(120, .7, .5), b, .6, .2, .3)
    P(v_riser(bt(1.9)), 14.1, .45, 0, .3)
    for r in (15.0, 15.25, 15.5, 15.625, 15.75, 15.875):
        P(v_clap(.5), r, .4, 0, .2)

    # ---------------- BUILD 16-26
    P(v_impact(1.6), 16, .7, 0, .4)
    groove(16, 26)
    hats(16, 26, .25, .32)
    for bi, b0 in enumerate(range(20, 26, 4)):
        for o, m, d in (L1, L2)[bi % 2]:
            P(v_saw(m, bt(d) * 1.3, cut=3400, det=.1, k=3), b0 + o, .2, .15, .35)
    for i, b in enumerate(range(20, 26)):
        P(v_pluck(62 + (0, 3, 5, 3)[i % 4]), b + .5, .12, -.4, .3)
    for k in ev["key"]:
        PT(v_key(), k["t"], .45, (k["i"] % 5 - 2) * .1)
    for t_ in ev["check"]:
        PT(v_blip(81, .3), t_, .3, .3, .4)
    P(v_blip(86, 1.0), 25.0, .5, 0, .6)
    P(v_blip(93, 1.0), 25.0, .35, 0, .6)
    P(v_clank(260, 1.2), 25.0, .8, 0, .5)

    # ---------------- DUEL 26-38
    P(v_clank(150, 1.2), 26.0, .8, -.3, .6)
    for b in (26.75, 27.0, 27.25, 27.5, 27.625, 27.75, 27.875):
        P(v_taiko(100 + 12 * (b - 26.75), .8, .4), b, .55, 0, .2)
    vac(27.875, 28.0)
    P(v_impact(), 28, 1.0, 0, .5)
    P(v_gong(58, 6), 28, .8, 0, .6)
    P(v_taiko(62, 1.0, 1.0), 28, 1.0, 0, .4)
    groove(28, 38)
    hats(28, 38, .25, .38)
    for b in np.arange(28.5, 38, 1.0):
        P(v_taiko(130, .6, .35), b, .5, .25, .25)
    for bar in (28, 32, 36):
        for o, notes in ((0, (50, 57, 62)), (.75, (51, 58, 63)), (1.5, (50, 57, 62)), (3, (53, 60, 65))):
            stab(bar + o, notes)
    for bi, b0 in enumerate(range(28, 38, 4)):
        for o, m, d in (L1, L2)[bi % 2]:
            P(v_saw(m + 12, bt(d) * 1.2, cut=4200, det=.12, k=3), b0 + o, .15, -.2, .35)
    for (b, who, mv, pose, dmg) in DUEL:
        t_ = bt(b + .25)
        if pose == "cast":
            PT(v_zap(), bt(b), .5, .1, .35)
        if dmg:
            PT(v_punch(1.4 if pose == "cast" else 1.0), t_, .95, -.3 if who else .3, .2)
        else:
            PT(v_clank(120, .9), t_, .6, 0, .5)
        PT(v_clank(300, .5), t_, .25, 0, .4)
    PT(v_ko(), bt(37.5), .9, 0, .4)

    # ---------------- CHAPTERS 38-56
    for k in range(6):
        b0 = 38 + 3 * k
        if k > 0:
            P(v_impact(1.4), b0, .6, 0, .4)
        P(v_clank(110 + 22 * k, 1.2), b0, .75, 0, .5)
    groove(38, 56)
    hats(38, 56, .25, .36)
    for bi, b0 in enumerate(range(38, 56, 2)):
        root = (50, 53, 57, 53, 51, 55, 58, 55, 50)[bi % 9]
        for s in range(8):
            P(v_pluck(root + (0, 7, 12, 7, 0, 12, 7, 5)[s] + 12), b0 + s * .25, .1 + .04 * (s % 2 == 0), (s % 3 - 1) * .4, .35)
    for k in range(6):
        for o, m, d in (L1, L2)[k % 2][:4]:
            P(v_saw(m + (0, 2, 0, 3, 5, 7)[k], bt(d) * 1.3, cut=3800, det=.1, k=3), 38 + 3 * k + o * .75, .15, .2, .3)
    for p in ev["part"]:
        PT(v_blip(74 + 5 * (p["j"] % 4) + (0, 2, 3, 5, 7, 8)[CHAPTERS.index(p["id"])], .45), p["t"], .38, (p["j"] - 1.5) * .3, .5)
    for b in np.arange(38.5, 56, 2.0):
        P(v_taiko(110, .7, .5), b + .5, .5, -.2, .25)
    P(v_riser(bt(2.0)), 54.0, .5, 0, .3)

    # ---------------- BOSSES 56-64 (half time, heavy)
    P(v_impact(), 56, 1.0, 0, .5)
    P(v_gong(46, 6.5), 56, .9, 0, .6)
    for b in np.arange(56, 64, 2.0):
        P(v_taiko(58, 1.0, 1.1), b, 1.0, 0, .45)
        P(v_kick(), b, 1.0)
    for b0 in (56, 60):
        bass_bar(b0, [0, None, None, 0, None, None, 0, None, 3, None, None, 1, None, None, 0, None])
        bass_bar(b0 + 2, [0, None, None, 0, None, None, 0, None, 5, None, None, 3, None, None, 1, None])
    for b in np.arange(57, 64, 2.0):
        P(v_clap(), b, .8, 0, .3)
    hats(56, 64, .25, .3)
    for b in np.arange(56.5, 64, 1.0):
        P(v_taiko(145, .6, .3), b, .4, .3, .2)
    for bar, notes in ((56, (50, 57, 62)), (60, (51, 58, 63))):
        for o in (0, 1.5, 3):
            stab(bar + o, notes, 1.1)
        P(v_choir(notes[0], 3.8, "o"), bar, .55, 0, .7)
        P(v_choir(notes[1], 3.8, "o"), bar, .45, 0, .7)
    P(v_riser(bt(3.4)), 60.6, .6, 0, .3)
    for r in (62.0, 62.5, 63.0, 63.25, 63.5, 63.625, 63.75, 63.875):
        P(v_clap(.5), r, .5, 0, .2)
    for r in (63.0, 63.5, 63.75):
        P(v_taiko(90, .9, .5), r, .7, 0, .3)
    vac(63.875, 64.0)

    # ---------------- END CARD 64-75
    P(v_impact(3.0), 64, 1.0, 0, .5)
    P(v_gong(52, 7.5), 64, 1.0, 0, .7)
    P(v_taiko(60, 1.0, 1.1), 64, 1.0, 0, .4)
    groove(64, 68, pat=bassA)
    hats(64, 68, .25, .4)
    for o in (0, 1.5, 3):
        stab(64 + o, (50, 57, 62), 1.1)
    for o, m, d in L1:
        P(v_saw(m + 12, bt(d) * 1.4, cut=4800, det=.12, k=2.4), 64 + o, .17, .1, .5)
    P(v_choir(50, 6.4, "a"), 64, .6, 0, .8)
    P(v_choir(57, 6.4, "a"), 64, .5, 0, .8)
    for i, m in enumerate((74, 78, 81, 86)):                      # D major lift (picardy) in bells
        P(v_bell(m, 3.6), 68 + i * .25, .26, (i - 1.5) * .3, .8)
    P(v_impact(3.0), 68, .9, 0, .5)
    P(v_taiko(60, 1.0, 1.1), 68, .9, 0, .4)
    for m in (50, 54, 57):
        P(v_choir(m, 6.0, "a"), 68, .45, 0, .9)
    P(v_gong(49, 7), 68, .7, 0, .8)
    for i, b in enumerate((72.0, 73.0)):
        P(v_bell(86 - 7 * i, 3.0), b, .16, 0, .9)

    # ---------------- mix
    ir = reverb_ir()
    dl, dr_ = dry.L[:N] * duck[:N], dry.R[:N] * duck[:N]
    wl, wr = fftconvolve(wet.L, ir[0])[:N] * duck[:N] ** 2, fftconvolve(wet.R, ir[1])[:N] * duck[:N] ** 2
    L, R = dl + wl * .65, dr_ + wr * .65
    m = np.stack([sat(hp(L, 28), 1.3), sat(hp(R, 28), 1.3)], 1)
    fade = np.ones(N)
    fi, fo = int(.012 * SR), int(1.0 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo) ** 1.4
    m *= fade[:, None]
    m /= np.abs(m).max() + 1e-9
    return m * 10 ** (-1.2 / 20), ev


def write(path_wav, m):
    wavfile.write(path_wav, SR, (np.clip(m, -1, 1) * 32767).astype(np.int16))


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else here / "out"
    out.mkdir(exist_ok=True)
    m, ev = build()
    write(out / "pit_promo_score.wav", m)
    json.dump(dict(bpm=BPM, beat=BEAT, fps=30, dur=DUR, typed=TYPED, chapters=CHAPTERS, ev=ev,
                   duel=[dict(b=d[0], who=d[1], move=d[2], pose=d[3], dmg=d[4]) for d in DUEL]), open(here / "timeline.json", "w"), indent=1)
    print("ok", m.shape, float(np.abs(m).max()))
