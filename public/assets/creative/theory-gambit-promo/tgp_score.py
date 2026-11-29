"""THEORY GAMBIT psy promo - the score.

Psychedelic full-on psytrance, uplifting trance and festival "hype" in one 60 second piece.
150 BPM, 4/4, F# minor (F#m - D - A - E). 30 fps gives exactly 12 frames per beat and 3 per 16th,
so every note, kick, gate step and shout lands on a whole frame. 150 beats = exactly 60.000 s.

    beats   0-16   PORTAL      drone, heartbeat, bells climbing a pentatonic staircase, riser
    beats  16-32   BUILD       kick enters, rolling psy bass, arps, snare roll, rave siren, vacuum
    beats  32-64   DROP I      full-on psytrance: kick, 16th rolling bass, off-beat open hats,
                               twisting acid arps, gated supersaw chords, "HEY" hype shouts
    beats  64-80   BREAKDOWN   kick out, trance gate pads, the anthem melody enters, riser, roll
    beats  80-128  DROP II     everything: anthem lead over rolling bass, claps, double hats, blips
    beats 128-150  RESOLVE     F# major impact, bell motif, long tail

The renderer reads the very same `build_events()`: picture and sound share one clock. Pitch is kept
in every note event (arp, lead, bell, bass, hey) so the typography can be played like a keyboard.
"""
import numpy as np
from scipy.io import wavfile

import tg_score as base
from tg_score import (SR, TAU, mtof, lp, hp, bp, sat, place, blsaw, reverb_ir, reverb, v_clap, v_snare, v_hat,
                      v_bell, v_riser, v_whoosh, v_impact, v_downlift, v_reverse_crash, v_sub, v_tick, v_pad)

BPM = 150
BEAT = 60.0 / BPM            # 0.4 s
BAR = 4 * BEAT               # 1.6 s
S16 = BEAT / 4               # 0.1 s
DUR = 150 * BEAT             # 60.0 s
FPS = 30


def bt(b):
    """seconds of beat b (0-based, fractional ok)."""
    return b * BEAT


# F# minor: i  VI  III  VII.  (bass midi, pad triad midi)
CH = [(30, [57, 61, 66]), (26, [57, 62, 66]), (33, [57, 61, 64]), (28, [56, 59, 64])]
RES = (30, [58, 61, 66, 70])                 # F# major, the picardy resolve
ROOT_OFF = [0, -4, 3, -2]                    # root distance from F# for each chord (arp transposition)
PENTA = [0, 3, 5, 7, 10]                     # F# minor pentatonic
ACID = [0, 0, 12, 0, 3, 0, 12, 7, 0, 0, 12, 0, 10, 0, 5, 7]   # the twisting psy arp (semitones over F#)
# the anthem, eighth-note steps per bar: (step, midi, length in steps)
LEAD = [
    [(0, 85, 2), (2, 81, 2), (4, 78, 1), (5, 81, 1), (6, 85, 2)],
    [(0, 86, 2), (2, 81, 2), (4, 78, 1), (5, 81, 1), (6, 86, 2)],
    [(0, 85, 2), (2, 81, 2), (4, 76, 1), (5, 81, 1), (6, 85, 2)],
    [(0, 88, 2), (2, 83, 2), (4, 80, 1), (5, 83, 1), (6, 88, 1), (7, 83, 1)],
]
BELLS = [66, 69, 71, 73, 76, 78, 81, 83, 85, 88, 90, 93]     # the staircase, one note per letter of "WHAT IS A GAME?"
GATES = ["x.x.xx.xx.x.xx.x", "xxx.xxx.xxx.xxx.", "x.xx.xxx.x.xx.xx", "xx.xx.xx.xx.xx.x"]


# ------------------------------------------------------------------ events
def build_events():
    ev = {k: [] for k in ("kick", "clap", "snare", "hat", "ohat", "bass", "arp", "lead", "pad", "gate", "gstep", "bell",
                          "hey", "siren", "blip", "riser", "whoosh", "impact", "downlift", "vacuum", "tick", "wave", "sub")}

    def add(k, b, s=1.0, x=None):
        ev[k].append((float(bt(b)), float(s), x))

    # ---------- PORTAL (0-16)
    add("sub", 0, 1.0, 16)
    for bar in range(4):
        add("kick", bar * 4 + 0.0, .34 + .06 * bar, "heart")
        add("kick", bar * 4 + 1.5, .2 + .04 * bar, "heart")
    add("pad", 0, .5, 0)
    add("pad", 8, .7, 1)
    for i, m in enumerate(BELLS):
        add("bell", 2 + i, .75 + .02 * i, m)
    add("riser", 8, .7, 8 * BEAT)
    for b in (12, 13, 14, 15):
        for q in range(4):
            if b >= 14 or q % 2 == 0:
                add("tick", b + q * .25, .3 + .1 * (b - 12), None)
    add("whoosh", 14.0, .7)
    add("vacuum", 15.5, 1.0, .5 * BEAT)

    # ---------- BUILD (16-32)
    add("impact", 16, .6, "small")
    for b in range(16, 32):
        add("kick", b, min(.5 + .03 * (b - 16), .95), "build")
    for b in range(20, 32):
        add("hat", b + .5, .6)
    for bar in (7, 8):
        for s in range(16):
            if s % 4 != 2:
                add("hat", (bar - 1) * 4 + s * .25, .28)
    for bar in range(6, 9):                                   # rolling psy bass joins, then the arp
        ch = CH[(bar - 5) % 4]
        for s in range(16):
            if s % 4 != 0 and (bar > 6 or s >= 8):
                add("bass", (bar - 1) * 4 + s * .25, .45 + .12 * (bar - 6), ch[0] + (12 if s in (2, 6, 10, 15) else 0))
    for bar in range(6, 9):
        for s in range(16):
            if bar == 6 and s % 2:
                continue
            add("arp", (bar - 1) * 4 + s * .25, .45 + .05 * (bar - 6), 66 + ACID[s] + ROOT_OFF[(bar - 5) % 4])
    add("clap", 24, .6); add("clap", 26, .6)
    add("whoosh", 24, .6)
    add("riser", 24, 1.0, 8 * BEAT)
    add("siren", 28, 1.0, 4 * BEAT)
    roll = [28 + i * .5 for i in range(4)] + [30 + i * .25 for i in range(4)] + [31 + i * .125 for i in range(4)]
    for i, b in enumerate(roll):
        add("snare", b, .35 + .6 * i / (len(roll) - 1), "roll")
    add("hey", 27, .8, 57)
    add("vacuum", 31.5, 1.0, .5 * BEAT)

    # ---------- DROP I (32-64)
    add("impact", 32, 1.0, "drop")
    add("whoosh", 32, 1.0)
    for bar in range(9, 17):
        c = (bar - 9) % 4
        ch = CH[c]
        b0 = (bar - 1) * 4
        for beat in range(4):
            add("kick", b0 + beat, 1.0, "drop")
            add("ohat", b0 + beat + .5, .85)
        for s in range(16):
            if s % 2 == 1 or s % 4 == 0:
                add("hat", b0 + s * .25, .38 if s % 4 else .28)
            if s % 4 != 0:
                add("bass", b0 + s * .25, .95 if s % 4 == 2 else .75, ch[0] + (12 if s in (2, 6, 10, 15) else 0))
            add("arp", b0 + s * .25, .95 if s % 4 == 0 else .55, 66 + ACID[s] + ROOT_OFF[c] + (12 if bar >= 13 and s % 8 == 7 else 0))
        add("pad", b0, .7, c)
        if bar >= 11:
            g = GATES[(bar - 11) % 4]
            add("gate", b0, .8, (c, g))
            for s, chx in enumerate(g):
                if chx == "x":
                    add("gstep", b0 + s * .25, .8, c)
        if bar >= 13:
            add("clap", b0 + 1, .8); add("clap", b0 + 3, .8)
        if bar in (11, 13, 14, 15):
            add("blip", b0 + 2.75, .7, 78 + PENTA[bar % 5])
            add("blip", b0 + 3.25, .6, 83 + PENTA[(bar + 2) % 5] - 12)
    add("hey", 47.5, .9, 61); add("hey", 63.5, 1.0, 64)
    for bar in (12, 16):
        for i in range(8):
            add("snare", (bar - 1) * 4 + 3 + i * .125, .5 + .06 * i, "fill")
    add("riser", 56, 1.0, 8 * BEAT)
    add("whoosh", 60, .8)
    add("whoosh", 63.5, .9)

    # ---------- BREAKDOWN (64-80)
    add("downlift", 64, 1.0, 2 * BEAT)
    add("impact", 64, .8, "soft")
    for bar in range(17, 21):
        c = (bar - 17) % 4
        b0 = (bar - 1) * 4
        add("pad", b0, .95, c)
        add("kick", b0, .3, "heart"); add("kick", b0 + 2, .22, "heart")
        g = GATES[(bar - 17) % 4]
        if bar >= 18:
            add("gate", b0, .85, (c, g))
            for s, chx in enumerate(g):
                if chx == "x":
                    add("gstep", b0 + s * .25, .8, c)
        for q in range(8):
            add("bell", b0 + q * .5, .4 + .1 * (q % 2), 78 + PENTA[(q * 2 + bar) % 5] + (12 if q > 3 else 0))
        if bar >= 19:
            for step, m, ln in LEAD[(bar - 19) % 4 + 0]:
                add("lead", b0 + step * .5, .5 + .1 * (bar - 19), (m, ln * .5 * BEAT))
    for b in range(72, 80):
        add("tick", b, .5, None)
        add("tick", b + .5, .3, None)
    for b in range(76, 80):
        add("kick", b, .5 + .12 * (b - 76), "build")
    for s in range(16, 32):
        add("hat", 72 + s * .25 - 4, .4)
    roll = [76 + i * .5 for i in range(4)] + [78 + i * .25 for i in range(4)] + [79 + i * .125 for i in range(4)]
    for i, b in enumerate(roll):
        add("snare", b, .3 + .65 * i / (len(roll) - 1), "roll")
    add("riser", 72, 1.0, 8 * BEAT)
    add("siren", 76, 1.0, 4 * BEAT)
    add("vacuum", 79.5, 1.0, .5 * BEAT)

    # ---------- DROP II (80-128)
    add("impact", 80, 1.0, "drop2")
    add("whoosh", 80, 1.0)
    for bar in range(21, 33):
        c = (bar - 21) % 4
        ch = CH[c]
        b0 = (bar - 1) * 4
        for beat in range(4):
            add("kick", b0 + beat, 1.0, "drop2")
            add("ohat", b0 + beat + .5, .9)
            add("clap", b0 + beat, .55) if beat in (1, 3) else None
        for s in range(16):
            add("hat", b0 + s * .25, .45 if s % 2 else .3)
            if s % 4 != 0:
                add("bass", b0 + s * .25, 1.0 if s % 4 == 2 else .8, ch[0] + (12 if s in (2, 6, 10, 15) else 0))
            add("arp", b0 + s * .25, .8 if s % 4 == 0 else .45, 54 + ACID[s] + ROOT_OFF[c] + (12 if s % 8 == 7 else 0))
        add("pad", b0, .8, c)
        g = GATES[(bar - 21) % 4]
        add("gate", b0, 1.0, (c, g))
        for s, chx in enumerate(g):
            if chx == "x":
                add("gstep", b0 + s * .25, 1.0, c)
        for step, m, ln in LEAD[c]:
            add("lead", b0 + step * .5, 1.0, (m, ln * .5 * BEAT))
        if bar in (22, 26, 30):
            add("blip", b0 + 2.75, .7, 85); add("blip", b0 + 3.25, .6, 78)
    for bar in (24, 28):
        for i in range(16):
            add("snare", (bar - 1) * 4 + 2 + i * .125, .4 + .04 * i, "fill")
    for b in (95.5, 111.5):
        add("hey", b, 1.0, 61)
    add("hey", 120, 1.0, 57); add("hey", 122, 1.0, 61); add("hey", 124, 1.0, 64); add("hey", 125, 1.0, 69)
    add("riser", 120, 1.0, 8 * BEAT)
    add("whoosh", 124, .8)
    add("vacuum", 127.5, 1.0, .5 * BEAT)

    # ---------- RESOLVE (128-150)
    add("impact", 128, 1.0, "final")
    add("pad", 128, 1.0, "res")
    add("kick", 128, 1.0, "final")
    add("downlift", 128, 1.0, 2 * BEAT)
    for i, m in enumerate([81, 85, 88, 93, 88, 85, 81]):
        add("bell", 128 + i * 2, .95 - .05 * i, m)
    add("sub", 128, 1.0, 10)
    add("kick", 136, .35, "heart")
    add("kick", 144, .3, "heart")

    for t, s, x in ev["kick"]:
        ev["wave"].append((t, s, x))
    for k in ev:
        ev[k].sort(key=lambda e: e[0])
    return ev


# ------------------------------------------------------------------ voices (new)
_cache = {}


def cached(key, fn):
    if key not in _cache:
        _cache[key] = fn()
    return _cache[key]


def v_pkick(strength=1.0, kind="drop"):
    if kind == "heart":
        return base.v_kick(strength, "heart")
    n = int(.36 * SR)
    t = np.arange(n) / SR
    f = 47 + (230 - 47) * np.exp(-t / .026)
    body = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / (.13 if kind != "build" else .16))
    click = hp(np.random.default_rng(3).standard_normal(n) * np.exp(-t / .003), 2200) * .3
    k = body * (1.45 if kind in ("drop2", "final") else 1.25) + click + np.sin(TAU * 47 * t) * np.exp(-t / .2) * .25
    return sat(k, 1.7 if kind in ("drop2", "final") else 1.35) * strength


def v_pbass(midi, dur=.115):
    def mk():
        n = int(dur * SR)
        t = np.arange(n) / SR
        f = mtof(midi)
        x = blsaw(f, n, 14) * .8 + np.sin(TAU * f * t) * .95
        env = np.minimum(1, t / .002) * np.exp(-t / (dur * 1.3)) * np.clip((dur - t) / .012, 0, 1)
        mix = np.exp(-t / .024)
        y = (lp(x, 280, 2) * (1 - mix) + lp(x, 2600, 2) * mix) * env
        return sat(y * 2.1, 1.6) * .52
    return cached(("pb", midi), mk)


def v_parp(midi, dur=.2):
    def mk():
        n = int(dur * SR)
        t = np.arange(n) / SR
        f = mtof(midi)
        x = (blsaw(f * 1.004, n, 9) + blsaw(f * .996, n, 9)) * .5 + .3 * np.sign(np.sin(TAU * f * t))
        env = np.minimum(1, t / .002) * np.exp(-t / .07)
        mix = np.exp(-t / .045)
        return (lp(x, 1100, 2) * (1 - mix) + lp(x, 7000, 2) * mix) * env * .3
    return cached(("pa", midi), mk)


def v_plead(midi, dur):
    def mk():
        tail = .3
        n = int((dur + tail) * SR)
        t = np.arange(n) / SR
        f = mtof(midi)
        x = sum(blsaw(f * 2 ** (d / 1200.0), n, 9) for d in (-16, -7, 0, 8, 17)) / 5.0 + .22 * np.sin(TAU * f * t)
        gate = np.where(t < dur, 1.0, np.exp(-(t - dur) / .11))
        env = np.minimum(1, t / .004) * (.55 + .45 * np.exp(-t / .16)) * gate
        mix = np.exp(-t / .2)
        return (lp(x, 2100, 2) * (1 - mix) + lp(x, 7500, 2) * mix) * env * .5
    return cached(("pl", midi, round(dur, 3)), mk)


def v_super(ci):
    def mk():
        n = int((BAR + .15) * SR)
        t = np.arange(n) / SR
        root, triad = CH[ci % 4]
        x = np.zeros(n)
        for m in triad:
            for d in (-18, -9, 0, 10, 19):
                x += blsaw(mtof(m + 12) * 2 ** (d / 1200.0), n, 7)
        return lp(x, 4200, 2) * .06
    return cached(("su", ci), mk)


def gate_env(pattern, n_total):
    env = np.zeros(n_total)
    step = int(S16 * SR)
    r = int(.004 * SR)
    for i, ch in enumerate(pattern):
        if ch == "x":
            a, b = i * step, min(n_total, (i + 1) * step)
            seg = np.ones(b - a)
            seg[:r] = np.linspace(0, 1, r)
            seg[-r:] = np.linspace(1, 0, r)
            env[a:b] = seg
    return env


def v_hey(f0=220, strength=1.0, dur=.42):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(f0) * (1 + .1 * np.exp(-t / .08)) * (1 + .012 * np.sin(TAU * 5.5 * t))
    ph = np.cumsum(f) / SR
    src = 2 * (ph % 1) - 1
    a = bp(src, 450, 700) + .6 * bp(src, 1500, 2100)
    b = bp(src, 250, 380) + .5 * bp(src, 2100, 2700)
    mix = np.clip((t - .1) / .2, 0, 1)
    voiced = a * (1 - mix) + b * mix
    breath = hp(np.random.default_rng(int(f0)).standard_normal(n), 3000) * np.exp(-t / .035) * .35
    env = np.minimum(1, t / .008) * np.exp(-t / .2)
    return sat((voiced * 2.2 + breath) * env, 1.4) * .6 * strength


def v_siren(dur, strength=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    p = t / dur
    f = 420 * 2 ** (p * 1.3) * 2 ** ((t / BEAT) % 1.0)
    ph = TAU * np.cumsum(f) / SR
    x = np.sin(ph) + .3 * np.sin(2 * ph) + .12 * np.sin(3 * ph)
    return lp(x, 5200, 1) * np.minimum(1, t / .05) * p ** 1.3 * .3 * strength


def v_blip(midi, strength=1.0):
    n = int(.22 * SR)
    t = np.arange(n) / SR
    f = mtof(midi) * (1 + 1.6 * np.exp(-t / .03))
    return np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / .07) * np.minimum(1, t / .002) * .35 * strength


def pingpong(buf, dt, fb=.45, taps=5, wet=.5):
    out = np.zeros_like(buf)
    N = buf.shape[1]
    for k in range(1, taps + 1):
        s = int(dt * SR * k)
        if s >= N:
            break
        g = (fb ** k) * wet
        src = buf if k % 2 == 0 else buf[::-1]
        out[:, s:] += src[:, :N - s] * g
    return out


# ------------------------------------------------------------------ mix
def render_audio(path_wav, quiet=False):
    ev = build_events()
    N = int(DUR * SR)
    Z = lambda: np.zeros((2, N))
    music, bass, pads, drums, bells, fx, voc, lead = Z(), Z(), Z(), Z(), Z(), Z(), Z(), Z()

    for t, s, d in ev["sub"]:
        place(pads, v_sub(30, d * BEAT, .9, 2.0), t, 1.0)
        place(pads, v_sub(37, d * BEAT, .45, 3.0), t, 1.0)
    for t, s, kind in ev["kick"]:
        place(drums, v_pkick(s, kind), t, 1.0)
    for i, (t, s, x) in enumerate(ev["clap"]):
        place(drums, v_clap(s, i % 4), t, .75)
    for i, (t, s, x) in enumerate(ev["snare"]):
        place(drums, v_snare(s, i % 8), t, .7)
    for i, (t, s, x) in enumerate(ev["hat"]):
        place(drums, v_hat(s, False, i % 16), t, .5, pan=.25 if i % 2 else -.25)
    for i, (t, s, x) in enumerate(ev["ohat"]):
        place(drums, v_hat(s, True, i % 8), t, .5)
    for i, (t, s, x) in enumerate(ev["tick"]):
        place(drums, v_tick(s), t, .55, pan=.5 if i % 2 else -.5)
    for t, s, m in ev["bass"]:
        place(bass, v_pbass(m), t, .9 * s)
    for i, (t, s, m) in enumerate(ev["arp"]):
        place(music, v_parp(m), t, .5 * s, pan=.5 if i % 2 else -.5)
    for t, s, (m, d) in ev["lead"]:
        place(lead, v_plead(m, d), t, .62 * s, pan=0.0)
    for t, s, (ci, pat) in ev["gate"]:
        sig = v_super(ci)
        place(music, sig * gate_env(pat, len(sig)), t, .75 * s)
    for t, s, ci in ev["pad"]:
        chord = RES if ci == "res" else CH[int(ci) % 4]
        place(pads, v_pad(chord, s, 6.0 if ci == "res" else BAR + .7, bright=.75 if ci == "res" else .45), t, 1.0)
    for t, s, m in ev["bell"]:
        place(bells, v_bell(m, s), t, 1.0, pan=np.sin(t * 3.1) * .55)
    for t, s, f0 in ev["hey"]:
        place(voc, v_hey(f0, s), t, 1.0)
    for t, s, d in ev["siren"]:
        place(fx, v_siren(d, s), t, 1.0)
    for t, s, m in ev["blip"]:
        place(voc, v_blip(m, s), t, 1.0, pan=np.sin(t * 7) * .7)
    for t, s, d in ev["riser"]:
        place(fx, v_riser(d, s), t, 1.0)
    for i, (t, s, x) in enumerate(ev["whoosh"]):
        place(fx, v_whoosh(1.1, s, True, i), t - .55, 1.0)
    for t, s, kind in ev["impact"]:
        place(fx, v_impact(kind, s), t, 1.0)
    for t, s, d in ev["downlift"]:
        place(fx, v_downlift(d, s), t, 1.0)
    for t, s, d in ev["vacuum"]:
        place(fx, v_reverse_crash(1.4, .8), t - 1.4 + d, 1.0)

    duck = np.ones(N)
    for t, s, kind in ev["kick"]:
        if kind == "heart":
            continue
        i = int(t * SR)
        n = int(.2 * SR)
        k = np.arange(min(n, N - i)) / n
        depth = .78 if kind in ("drop", "drop2", "final") else .5
        duck[i:i + len(k)] *= 1 - depth * (1 - k ** 1.5)
    music *= duck
    lead *= (.45 + .55 * duck)
    pads *= (.5 + .5 * duck)

    gate = np.ones(N)
    for t, s, d in ev["vacuum"]:
        i0, i1 = int(t * SR), int((t + d) * SR)
        f = int(.004 * SR)
        gate[i0:i1] = 0.0
        gate[max(0, i0 - f):i0] = np.linspace(1, 0, f)[:i0 - max(0, i0 - f)]
        gate[i1:i1 + f] = np.linspace(0, 1, f)[:max(0, min(f, N - i1))]
    for b in (music, bass, drums, lead, voc):
        b *= gate
    pads *= np.maximum(gate, .15)

    irA, irB = reverb_ir(3.6, 2.3, seed=5, damp=7000), reverb_ir(1.2, .5, seed=9, damp=6000)
    echo_src = music * .5 + lead * .8 + voc * .8
    echo = pingpong(echo_src, .75 * BEAT, .5, 5, .55)
    rv = (reverb(bells, irA, .9) + reverb(pads, irA, .45) + reverb(lead, irA, .3) + reverb(voc, irA, .3)
          + reverb(fx, irA, .25) + reverb(music, irB, .1) + reverb(drums, irB, .07) + reverb(echo, irA, .25))
    mix = (music * .9 + bass * 1.05 + lead * .95 + pads * .9 + drums * 1.0 + bells * .9 + voc * .9 + fx * .85 + echo * .8 + rv)

    tt = np.arange(N) / SR
    gp = [(bt(0), .7), (bt(15), .85), (bt(32), 1.0), (bt(63.5), 1.0), (bt(64), .68), (bt(72), .8), (bt(79.5), .95),
          (bt(80), 1.0), (bt(127.5), 1.0), (bt(128), .9), (bt(150), .9)]
    mix *= np.interp(tt, [p[0] for p in gp], [p[1] for p in gp])
    mix[0], mix[1] = hp(mix[0], 25, 2), hp(mix[1], 25, 2)
    mix = sat(mix * .95, 1.4)
    mix = mix / np.max(np.abs(mix)) * .62
    mix *= np.minimum(1, np.arange(N) / (.5 * SR)) * np.minimum(1, (N - np.arange(N)) / (2.4 * SR)) ** 1.5
    wavfile.write(path_wav, SR, (np.clip(mix.T, -1, 1) * 32767).astype(np.int16))
    if not quiet:
        print(f"audio {DUR:.1f}s  peak {np.max(np.abs(mix)):.2f}  rms {np.sqrt((mix ** 2).mean()):.3f}")
    return ev


if __name__ == "__main__":
    import sys
    render_audio(sys.argv[1] if len(sys.argv) > 1 else "score_psy.wav")
