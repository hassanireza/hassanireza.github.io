"""MACHINE promo - the score.

Machinarium meets trance-techno meets a b-boy break. 150 BPM, E dorian. 30 fps gives 12 frames per beat and 3 per 16th,
so every hit, key click and pluck lands on a whole frame. One event list (build_events) feeds the synth AND the renderer.

    bars 1-2    (beats  0-8)   COLD OPEN   clock ticks, music box, a drone, riser, snare roll, a breath of silence
    bars 3-4    (beats  8-16)  TITLE DROP  breakbeat, deep rolling sub, marimba hocket (3+3+2)
    bars 5-8    (beats 16-32)  THE LOOP    typed code plays marimba notes, hidden checks, PASS, the part switches on
    bars 9-12   (beats 32-48)  EIGHT DEPARTMENTS  four-on-the-floor + break ghosts, rolling bass, trance arp, a part per 8th
    bar 13      (beats 48-52)  RUST        tape stop, slowed clock, wobbling music box, SERVICE, riser
    bars 14-17  (beats 52-68)  THE WORKS AWAKE  everything, clarinet lead, cells light as a 9-note run
    bar 18      (beats 68-75)  END CARD    final impact, E major bells, last tock
"""
import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve

from nc_dsp import (SR, TAU, mtof, lp, hp, bp, sat, place, blsaw, reverb_ir, v_kick, v_clap, v_snare, v_hat, v_bell,
                    v_riser, v_whoosh, v_impact, v_downlift)

BPM = 150
BEAT = 60.0 / BPM            # 0.4 s
FPS = 30
FB = 12                      # frames per beat
OUT_FRAMES = 897             # 29.9 s, safely under the 30 s cap
OUT_DUR = OUT_FRAMES / FPS
BUF_DUR = 30.4


def bt(b):
    return b * BEAT


# the beat map both sound and picture read
T = dict(intro=0, drop=8, loop=16, type0=19.5, enter=23.0, passb=24.0, tri=26, every=29, mont=32, rust=48, svc=50.5, final=52,
         nine=56, parts=58, real=60, nomanual=62, wake=64, end=68)

DOR = [0, 2, 3, 5, 7, 9, 10]
CHORDS = {"Em": (40, [64, 67, 71]), "C": (36, [60, 64, 67]), "D": (38, [62, 66, 69]), "Bm": (35, [59, 62, 66]), "E": (40, [64, 68, 71])}
BAR_CH = {1: "Em", 2: "Bm", 3: "Em", 4: "C", 5: "Em", 6: "C", 7: "D", 8: "Bm", 9: "Em", 10: "C", 11: "D", 12: "Bm", 13: "Bm",
          14: "Em", 15: "C", 16: "D", 17: "Bm", 18: "E"}


def bar_of(b):
    return int(b // 4) + 1


def chord_at(b):
    return CHORDS[BAR_CH[min(18, bar_of(b))]]


def dor(i, base=64):
    return base + DOR[i % 7] + 12 * (i // 7)


MOTIF = {"Em": [(0, 76), (3, 71), (6, 67), (8, 71), (11, 74), (14, 76)], "C": [(0, 72), (3, 76), (6, 67), (8, 72), (11, 76), (14, 79)],
         "D": [(0, 74), (3, 69), (6, 66), (8, 69), (11, 74), (14, 78)], "Bm": [(0, 71), (3, 66), (6, 62), (8, 66), (11, 71), (14, 74)],
         "E": [(0, 76), (3, 80), (6, 71), (8, 76), (11, 80), (14, 83)]}
LEAD = {"Em": [(0, 71, 1.5), (1.5, 74, .5), (2, 76, 1.0), (3, 74, .5), (3.5, 71, .5)],
        "C": [(0, 72, 1.5), (1.5, 76, .5), (2, 79, 1.5), (3.5, 76, .5)],
        "D": [(0, 78, 1.0), (1, 74, .5), (1.5, 76, .5), (2, 78, 1.5), (3.5, 81, .5)],
        "Bm": [(0, 74, 1), (1, 71, 1), (2, 66, 1), (3, 71, 1)]}
ARP_IDX = [0, 2, 4, 2, 1, 3, 5, 3, 0, 2, 4, 5, 4, 2, 1, 3]
ACCENT = {0, 3, 6, 8, 11, 14}                      # 3+3+2, the quirk shared by Machinarium and a b-boy break
P1 = dict(K=[0, 6, 10], S=[4, 12], G=[7, 9, 15])
P2 = dict(K=[0, 3, 10, 11], S=[4, 12], G=[6, 14, 15])
DEPT_PARTS = {"sonar": [0, 2, 4, 6], "conveyor": [0, 2, 4, 6], "stores": [0, 2, 4, 6], "forge": [0, 2, 4, 6], "archive": [0, 2, 4, 6],
              "foundry": [0, 2, 4, 6], "loom": [0, 2, 4, 6], "core": [0, 2, 3, 4, 6]}
MONT = ["sonar", "conveyor", "stores", "forge", "archive", "foundry", "loom", "core"]        # 8 departments, 2 beats each (boiler is the loop scene)
DEPT_ORDER = ["boiler"] + MONT


def build_events():
    ev = {k: [] for k in ("kick", "snare", "clap", "hat", "ohat", "bass", "arp", "mar", "box", "lead", "pad", "tick", "key", "check", "part", "word",
                          "impact", "crash", "riser", "whoosh", "vacuum", "cell", "bell", "clank", "pop", "chime", "ratchet", "down", "stop",
                          "svc", "drone", "blip", "tock")}

    def add(k, b, s=1.0, x=None):
        ev[k].append((float(bt(b)), float(s), x))

    rb = np.random.default_rng(12)

    # ---------------------------------------------------------------- COLD OPEN 0-8
    for b in range(0, 8):
        add("tick", b, .9, "tick" if b % 2 == 0 else "tock")
    for b in np.arange(4.5, 8, 1.0):
        add("tick", b, .45, "tick")
    for b, s in ((0, .5), (2, .5), (4, .6), (5, .5), (6, .7), (6.5, .5), (7, .8), (7.5, .6)):
        add("kick", b, s, "heart")
    for b, m in ((.5, 76), (1.25, 71), (2, 67), (2.5, 71), (3.25, 74), (4, 76), (4.75, 71), (5.5, 67), (6, 71), (6.5, 74), (7, 76), (7.5, 79)):
        add("box", b, .8, m)
    add("drone", 0, .7, "Em")
    add("riser", 3.5, 1.0, 4.5 * BEAT)
    roll = [6.0, 6.5, 7.0, 7.25, 7.5, 7.625, 7.75 - .125 + .0625]
    for i, r in enumerate(roll):
        add("snare", r, .3 + .6 * i / (len(roll) - 1), "roll")
    add("whoosh", 7.0, .8)
    add("vacuum", 7.75, 1.0, .25 * BEAT)
    for b in (0, 1, 2):
        add("word", b, 1.0, f"open{b}")
        add("clank", b, .7 + .1 * b, 60 + 3 * b)
    add("word", 3, 1.0, "nine")
    add("word", 4, 1.0, "wake")
    for q in range(10):
        add("blip", 1.3 + q * .62 + rb.random() * .2, .4 + .3 * rb.random(), 88 + int(rb.random() * 12))

    # ---------------------------------------------------------------- TITLE DROP 8-16 (breakbeat)
    add("impact", 8, 1.0, "drop")
    add("crash", 8, 1.0)
    add("clank", 8, 1.0, 40)
    add("word", 8, 1.0, "MACHINE")
    add("word", 10, 1.0, "sunken")
    add("word", 12, 1.0, "python")

    def breaks(b0, b1, loud=1.0, ghosts=True):
        bar = b0
        i = 0
        while bar < b1 - 1e-6:
            pat = P1 if i % 2 == 0 else P2
            for st in pat["K"]:
                add("kick", bar + st * .25, loud, "break")
            for st in pat["S"]:
                add("snare", bar + st * .25, loud, "back")
            if ghosts:
                for st in pat["G"]:
                    add("snare", bar + st * .25, .22 * loud, "ghost")
            for st in range(0, 16, 2):
                add("hat", bar + st * .25, (.5 if st % 4 == 0 else .32) * loud)
            add("ohat", bar + 14 * .25, .7 * loud)
            bar += 4
            i += 1

    def sub_break(b0, b1):
        bar = b0
        while bar < b1 - 1e-6:
            root = chord_at(bar)[0]
            for st, d, o in ((0, 3, 0), (3, 2, 0), (6, 2, 0), (8, 2, 12), (10, 2, 0), (12, 3, 0), (14, 2, 12)):
                add("bass", bar + st * .25, 1.0 if st in (0, 8) else .8, (root + o, d * .25 * BEAT / .25 * .25))
            bar += 4

    def motif(b0, b1, s=1.0, inst="mar"):
        bar = b0
        while bar < b1 - 1e-6:
            for st, m in MOTIF[BAR_CH[bar_of(bar)]]:
                add(inst, bar + st * .25, (1.0 if st in (0, 8) else .75) * s, m)
            bar += 4

    breaks(8, 16)
    sub_break(8, 16)
    motif(8, 16, 1.0, "mar")
    for r0 in (15,):
        for i in range(8):
            add("snare", r0 + i * .125, .35 + .07 * i, "fill")
    add("riser", 14, .7, 2 * BEAT)
    add("pad", 8, .8, "Em")
    add("pad", 12, .8, "C")

    # ---------------------------------------------------------------- THE LOOP 16-32
    add("word", 16, 1.0, "write")
    add("word", 17, 1.0, "python")
    add("clank", 16, .9, 52)
    add("clank", 17, .9, 55)
    add("pop", 18.0, 1.0)
    add("word", 18, 1.0, "bubble")
    # light groove: kick on 1 and 3, rim ghosts, 8th hats, sub, sparse marimba
    for bar in (16, 20):
        for b in (0, 2):
            add("kick", bar + b, .7, "break")
        for st in range(0, 16, 2):
            add("hat", bar + st * .25, .3 if st % 4 else .42)
        add("snare", bar + 1, .5, "back")
        add("snare", bar + 3, .5, "back")
    for bar in (16, 20):
        root = chord_at(bar)[0]
        add("bass", bar, .9, (root, 1.4))
        add("bass", bar + 2, .8, (root, 1.4))
    add("pad", 16, .7, "Em")
    add("pad", 20, .7, "Em")
    # typing: one key per 16th, each key plays a marimba note up and down the scale
    code_len = len('print("hello")')
    for i in range(code_len):
        b = T["type0"] + i * .25
        add("key", b, .8 + .2 * (i % 2), i)
        idx = [0, 2, 4, 6, 8, 6, 4, 2, 5, 7, 9, 11, 9, 7][i % 14]
        add("mar", b, .75, dor(idx, 64))
    add("key", T["enter"], 1.0, "enter")
    for i in range(4):
        add("check", T["enter"] + i * .25, .8, 76 + [0, 4, 7, 12][i])
    add("word", T["enter"], 1.0, "checks")
    # PASS
    add("kick", 24, 1.0, "four")
    add("impact", 24, .8, "small")
    add("crash", 24, .8)
    add("chime", 24, 1.0, "Em")
    add("ratchet", 24, 1.0)
    add("word", 24, 1.0, "pass")
    add("clank", 24, .8, 64)
    for b in range(24, 32):
        add("kick", b, 1.0 if b > 24 else 0.0, "four")
    breaks(24, 28, .7, True)
    for b in np.arange(24, 32, 1.0):
        add("ohat", b + .5, .6)
    for bar in (24, 28):
        for q in range(16):
            if q % 4:
                add("bass", bar + q * .25, 1.0 if q % 2 else .8, (chord_at(bar)[0], .22))
    motif(24, 32, .8, "mar")
    # three looks of one part
    for i, b in enumerate((26, 27, 28)):
        add("word", b, 1.0, f"tri{i}")
    add("clank", 26, .7, 47)
    add("clank", 27, .8, 52)
    add("chime", 28, 1.0, "Em")
    add("ratchet", 28, .9)
    add("impact", 28, .7, "small")
    add("word", 29, 1.0, "every")
    for i, b in enumerate((30, 30.5, 31)):
        add("part", b, 1.0, ("boiler", i + 1, dor(2 + 2 * i, 64)))
    add("riser", 30, 1.0, 2 * BEAT)
    for i in range(8):
        add("snare", 31 + i * .125, .4 + .07 * i, "fill")
    add("vacuum", 31.85, 1.0, .15 * BEAT)

    # ---------------------------------------------------------------- EIGHT DEPARTMENTS 32-48
    def trance(b0, b1, loud=1.0, arps=True, ghosts=True):
        b = b0
        while b < b1 - 1e-6:
            add("kick", b, loud, "four")
            add("ohat", b + .5, .75 * loud)
            if int(b) % 2 == 1:
                add("clap", b, loud)
            for q in (1, 3):
                add("hat", b + q * .25, .3 * loud)
            b += 1.0
        bar = b0
        i = 0
        while bar < b1 - 1e-6:
            ch = chord_at(bar)
            if ghosts:
                for st in (7, 9, 15) if i % 2 == 0 else (6, 14, 15):
                    add("snare", bar + st * .25, .2 * loud, "ghost")
            for st in range(16):
                if bar + st * .25 >= b1:
                    break
                if st % 4:
                    add("bass", bar + st * .25, (1.0 if st % 4 == 1 else .8), (ch[0] + (12 if (st == 15) else 0), .22))
                if arps:
                    tones = ch[1] + [m + 12 for m in ch[1]]
                    add("arp", bar + st * .25, 1.0 if st in ACCENT else .55, tones[ARP_IDX[st] % 6] + 12 * (st // 8 % 2 == 1))
            add("pad", bar, .8, BAR_CH[bar_of(bar)])
            add("crash", bar, .5)
            bar += 4
            i += 1

    trance(32, 48, 1.0)
    add("impact", 32, .9, "drop2")
    add("whoosh", 32, 1.0)
    for k, dname in enumerate(MONT):
        b0 = T["mont"] + 2 * k
        add("word", b0, 1.0, dname)
        add("clank", b0, .9, 46 + 2 * k)
        add("pop", b0 + .5, .7)
        for j, st in enumerate(DEPT_PARTS[dname]):
            midi = dor(k + 2 * j, 64) + 0
            add("part", b0 + st * .25, 1.0, (dname, j, midi))
    for b in (39, 43, 47):
        for i in range(8):
            add("snare", b + i * .125, .3 + .06 * i, "fill")
    add("riser", 44, 1.0, 4 * BEAT)
    add("lead", 40, 1.0, "start")
    for bar in (40, 44):
        for st, m, d in LEAD[BAR_CH[bar_of(bar)]]:
            add("lead", bar + st, 1.0, (m, d))

    # ---------------------------------------------------------------- RUST 48-52 (tape stop, slowed clock, wobble)
    add("stop", 48, 1.0)
    add("down", 48, 1.0, 2 * BEAT)
    add("word", 48, 1.0, "ignore")
    add("word", 49, 1.0, "rusts")
    for i, b in enumerate((48.5, 49.5, 50.5)):
        add("tick", b, .6, "tock")
    for b, m in ((48.5, 71), (49, 69), (49.75, 66), (50.25, 64)):
        add("box", b, .8, m - 12 if m > 72 else m)
    add("drone", 48.5, .6, "Bm")
    add("svc", 50.5, 1.0)
    add("word", 50.5, 1.0, "service")
    add("riser", 50.5, 1.0, 1.5 * BEAT)
    for i, r in enumerate([51.0, 51.25, 51.5, 51.625, 51.75, 51.875]):
        add("snare", r, .3 + .1 * i, "roll")
    add("vacuum", 51.85, 1.0, .15 * BEAT)

    # ---------------------------------------------------------------- THE WORKS AWAKE 52-68
    add("impact", 52, 1.0, "drop2")
    add("crash", 52, 1.0)
    add("clank", 52, 1.0, 40)
    trance(52, 68, 1.0)
    for i, w in enumerate(("wake", "the", "works")):
        add("word", 52 + i, 1.0, f"w{i}")
    for i in range(9):
        add("cell", 52.5 + i * .25, 1.0, dor(i, 64) + 12)
    add("impact", 54.75, .7, "small")
    add("word", 56, 1.0, "nine")
    add("word", 58, 1.0, "parts")
    add("word", 60, 1.0, "real")
    add("word", 62, 1.0, "no")
    add("word", 63, 1.0, "thoughts")
    for i, b in enumerate((64, 65, 66)):
        add("word", b, 1.0, f"x{i}")
    for bar in (52, 56, 60, 64):
        for st, m, d in LEAD[BAR_CH[bar_of(bar)]]:
            add("lead", bar + st, 1.0, (m, d))
    for b in (55, 59, 63):
        for i in range(8):
            add("snare", b + i * .125, .3 + .06 * i, "fill")
    for i in range(8):
        add("snare", 66.5 + i * .0625 * 2, .4 + .08 * i, "fill")
    add("riser", 64, 1.0, 4 * BEAT)
    add("vacuum", 67.75, 1.0, .25 * BEAT)

    # ---------------------------------------------------------------- END CARD 68-75
    add("impact", 68, 1.0, "final")
    add("crash", 68, 1.0)
    add("clank", 68, 1.0, 36)
    add("word", 68, 1.0, "end")
    add("kick", 68, 1.0, "four")
    add("chime", 68, 1.0, "E")
    for i, m in enumerate((76, 80, 83, 88, 83, 80, 76)):
        add("bell", 68.5 + i * .5, .7 - .05 * i, m)
    add("pad", 68, .9, "E")
    add("drone", 68, .8, "E")
    for b, kind in ((70, "tick"), (71.5, "tock"), (73, "tick")):
        add("tick", b, .6, kind)
    add("tock", 74.5, 1.0)
    add("word", 70, 1.0, "url")
    for k in ev:
        ev[k].sort(key=lambda e: e[0])
    return ev


# ------------------------------------------------------------------ voices (new ones; the rest come from nc_dsp)
def v_marimba(midi, s=1.0, dur=.55):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    x = np.sin(TAU * f * t) * np.exp(-t / .26) + .55 * np.sin(TAU * f * 3.98 * t) * np.exp(-t / .07) + .22 * np.sin(TAU * f * 9.2 * t) * np.exp(-t / .03)
    rng = np.random.default_rng(int(midi))
    x += .12 * hp(rng.standard_normal(n), 2500) * np.exp(-t / .003)
    return x * np.minimum(1, t / .001) * np.minimum(1, (dur - t) / .02) * .55 * s


def v_box(midi, s=1.0, dur=2.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    x = np.zeros(n)
    for r, d, a in ((1, 1.1, 1.0), (2.76, .5, .5), (5.4, .22, .3), (8.93, .09, .18)):
        x += a * np.sin(TAU * f * r * t) * np.exp(-t / d)
    return x * np.minimum(1, t / .001) * .4 * s


def v_clar(midi, dur, s=1.0):
    n = int(dur * SR) + int(.1 * SR)
    t = np.arange(n) / SR
    f = mtof(midi) * (1 + .0055 * np.sin(TAU * 5.3 * t) * np.minimum(1, t / .3))
    ph = TAU * np.cumsum(f) / SR
    x = sum(np.sin(h * ph) / h ** .85 for h in (1, 3, 5, 7, 9))
    rng = np.random.default_rng(int(midi) + 5)
    x += .05 * bp(rng.standard_normal(n), 1500, 5000, 1)
    x = lp(x, 3000, 2)
    env = np.minimum(1, t / .035) * np.minimum(1, np.maximum(0, (dur + .06 - t)) / .08)
    return x * env * .24 * s


def v_deep(midi, dur, s=1.0):
    n = int(dur * SR) + int(.02 * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    fr = f * (1 + .8 * np.exp(-t / .02))
    ph = TAU * np.cumsum(fr) / SR
    x = np.sin(ph) + .4 * np.sin(2 * ph) * np.exp(-t / .3) + .15 * np.sin(3 * ph)
    env = np.minimum(1, t / .004) * np.exp(-t / (dur * 1.1)) * np.minimum(1, np.maximum(0, dur + .01 - t) / .012)
    return sat(x * 1.8, 1.4) * env * .75 * s


def v_tick(kind="tick", s=1.0):
    n = int(.05 * SR)
    t = np.arange(n) / SR
    f = 2100 if kind == "tick" else 1350
    x = np.sin(TAU * f * t) * np.exp(-t / .006) + .6 * np.sin(TAU * f * 2.3 * t) * np.exp(-t / .003)
    rng = np.random.default_rng(7 if kind == "tick" else 9)
    x += .5 * bp(rng.standard_normal(n), 2500, 7000, 1) * np.exp(-t / .002)
    return x * .5 * s


def v_key(s=1.0):
    n = int(.06 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(31)
    x = bp(rng.standard_normal(n), 2200, 7000, 1) * np.exp(-t / .004) + .7 * np.sin(TAU * 170 * t) * np.exp(-t / .016)
    return x * .55 * s


def v_ratchet(s=1.0):
    dur = .3
    n = int(dur * SR)
    out = np.zeros(n)
    t = 0.0
    k = 0
    rng = np.random.default_rng(14)
    while t < dur - .03:
        i = int(t * SR)
        m = int(.012 * SR)
        tt = np.arange(m) / SR
        f = 2200 + 1500 * (t / dur)
        c = np.sin(TAU * f * tt) * np.exp(-tt / .0025) + .6 * hp(rng.standard_normal(m), 3000) * np.exp(-tt / .0015)
        out[i:i + m] += c[:max(0, min(m, n - i))] * (.5 + .5 * t / dur)
        t += .045 - .033 * (t / dur) ** .8
        k += 1
    return out * .5 * s


def v_clank(midi=50, s=1.0):
    n = int(.9 * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    x = np.zeros(n)
    for r, d, a in ((1, .35, 1.0), (1.47, .22, .8), (2.09, .16, .6), (2.56, .12, .5), (3.2, .08, .4), (4.1, .05, .3)):
        x += a * np.sin(TAU * f * r * t) * np.exp(-t / d)
    rng = np.random.default_rng(int(midi))
    x += .6 * bp(rng.standard_normal(n), 1200, 6000, 1) * np.exp(-t / .012)
    body = np.sin(TAU * 60 * t) * np.exp(-t / .08) * .8
    return sat((x * .35 + body) * 1.2, 1.2) * .6 * s


def v_pop(s=1.0):
    n = int(.22 * SR)
    t = np.arange(n) / SR
    f = 480 + 800 * (1 - np.exp(-t / .03))
    x = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / .05)
    x += .3 * np.sin(TAU * np.cumsum(f * 2) / SR) * np.exp(-t / .02)
    return x * .5 * s


def v_blip(midi, s=1.0):
    n = int(.18 * SR)
    t = np.arange(n) / SR
    return np.sin(TAU * mtof(midi) * t) * np.exp(-t / .05) * .16 * s


def v_check(midi, s=1.0):
    n = int(.14 * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    return (np.sin(TAU * f * t) + .3 * np.sin(TAU * 2 * f * t)) * np.exp(-t / .035) * np.minimum(1, t / .001) * .3 * s


def v_pad_w(ch, dur, s=1.0, bright=.55):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for m in ch[1]:
        f = mtof(m - 12)
        for det in (-.1, .0, .09):
            x += blsaw(f * 2 ** (det / 12), n, 6) * .5
    x = lp(x, 500 + 2200 * bright, 2)
    # accordion-ish: slow tremolo
    x *= (1 + .12 * np.sin(TAU * 5.1 * t))
    atk = np.minimum(1, t / .35)
    rel = np.minimum(1, np.maximum(0, dur - t) / .4)
    return x * atk * rel * .16 * s


def v_drone(ch, dur, s=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(ch[0] + 12)
    x = np.sin(TAU * f * t) + .5 * np.sin(TAU * 2 * f * t * 1.002) + .25 * np.sin(TAU * 3 * f * t)
    swell = np.minimum(1, t / (dur * .7))
    return x * swell * np.minimum(1, np.maximum(0, dur - t) / .5) * .1 * s


def v_arp_pluck(midi, s=1.0):
    n = int(.2 * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    x = np.sin(TAU * f * t) * np.exp(-t / .07) + .5 * np.sin(TAU * f * 2 * t) * np.exp(-t / .05) + .3 * np.sin(TAU * f * 4.01 * t) * np.exp(-t / .025)
    x += .25 * np.sign(np.sin(TAU * f * 1.004 * t)) * np.exp(-t / .03)
    x = lp(x, 6500, 1)
    return x * np.minimum(1, t / .0015) * .36 * s


def v_service(s=1.0):
    n = int(.5 * SR)
    t = np.arange(n) / SR
    x = np.sin(TAU * 820 * t) * np.exp(-t / .03) + .7 * np.sin(TAU * 410 * t) * np.exp(-t / .08)
    return x * .45 * s


def addsig(*sigs):
    n = max(len(x) for x in sigs)
    out = np.zeros(n)
    for x in sigs:
        out[:len(x)] += x
    return out


def tape_stop(x, t0, length=1.0):
    i0 = int(t0 * SR)
    n = int(length * SR)
    seg = x[..., i0:i0 + n].copy()
    tt = np.arange(n) / SR
    speed = np.clip(1 - (tt / length), 0.03, 1) ** 1.6
    p = np.cumsum(speed) / 1.0
    p = np.clip(p, 0, n - 1)
    out = np.zeros_like(seg)
    for c in range(seg.shape[0]):
        out[c] = np.interp(p, np.arange(n), seg[c]) * np.clip(1 - tt / length, 0, 1) ** .6
    x[..., i0:i0 + n] = out
    return x


# ------------------------------------------------------------------ mixer
def render(ev):
    N = int(BUF_DUR * SR)
    bus = {k: np.zeros((2, N)) for k in ("drums", "bass", "mel", "fx", "wet")}
    pans = np.random.default_rng(2)

    def P(b, name, sig, t, g=1.0, pan=0.0):
        place(bus[b], sig, t, g, pan)

    duck_src = []
    for t, s, x in ev["kick"]:
        if x in ("four", "break"):
            duck_src.append((t, s))
    for t, s, x in ev["kick"]:
        sig = v_kick(1.0, "heart" if x == "heart" else ("drop2" if x == "four" else "drop"))
        g = {"heart": .55, "break": .95, "four": 1.0}[x] * s
        P("drums", "kick", sig, t, g)
    for t, s, x in ev["snare"]:
        if x == "ghost":
            P("drums", "s", v_snare(.45, int(t * 10) % 5) * .6, t, s * 1.0, pans.uniform(-.2, .2))
        elif x in ("roll", "fill"):
            P("drums", "s", v_snare(.9, int(t * 100) % 9), t, s * .8, pans.uniform(-.3, .3))
        else:
            P("drums", "s", addsig(v_snare(1.0, 1), v_clap(.55, 2)), t, s * .95)
    for t, s, x in ev["clap"]:
        P("drums", "c", v_clap(1.0, int(t) % 3), t, s * .8, .05)
    for t, s, x in ev["hat"]:
        P("drums", "h", v_hat(1.0, False, int(t * 100) % 7), t, s * .55, pans.uniform(-.4, .4))
    for t, s, x in ev["ohat"]:
        P("drums", "oh", v_hat(1.0, True, int(t * 7) % 5), t, s * .5, .2)
    for t, s, x in ev["tick"]:
        P("fx", "t", v_tick(x, 1.0), t, s * 1.0, -.15 if x == "tick" else .15)
        P("wet", "t", v_tick(x, 1.0), t, s * .3, 0)
    for t, s, x in ev["tock"]:
        P("fx", "t", addsig(v_tick("tock", 1.0) * 1.4, v_box(64 - 12, 1.0, 2.5)), t, s)
    for t, s, x in ev["key"]:
        P("fx", "k", v_key(1.0), t, s * .8, pans.uniform(-.2, .2))
    for t, s, x in ev["check"]:
        P("mel", "c", v_check(x), t, s * 1.0, .2)
        P("wet", "c", v_check(x), t, s * .5)
    for t, s, x in ev["bass"]:
        midi, d = x
        d = max(.08, d)
        sig = v_deep(midi, d * 1.0, 1.0)
        P("bass", "b", sig, t, s * .9)
        P("bass", "b", np.sin(TAU * mtof(midi - 12) * np.arange(int((d + .05) * SR)) / SR) * np.minimum(1, np.arange(int((d + .05) * SR)) / (.01 * SR)) * np.exp(-np.arange(int((d + .05) * SR)) / SR / (d * 1.2)) * .35, t, s * .7)
    for t, s, x in ev["arp"]:
        P("mel", "a", v_arp_pluck(x), t, s * .7, pans.uniform(-.5, .5))
        P("wet", "a", v_arp_pluck(x), t, s * .25)
    for t, s, x in ev["mar"]:
        P("mel", "m", v_marimba(x), t, s * .8, pans.uniform(-.3, .3))
        P("wet", "m", v_marimba(x), t, s * .35)
    for t, s, x in ev["box"]:
        P("mel", "bx", v_box(x), t, s * .75, pans.uniform(-.3, .3))
        P("wet", "bx", v_box(x), t, s * .6)
    for t, s, x in ev["bell"]:
        P("mel", "bl", v_bell(x, 1.0, 2.4), t, s * .8, pans.uniform(-.3, .3))
        P("wet", "bl", v_bell(x, 1.0, 2.4), t, s * .5)
    for t, s, x in ev["lead"]:
        if x == "start":
            continue
        m, d = x
        sig = v_clar(m, d * BEAT, 1.0)
        P("mel", "ld", sig, t, s * 1.0, .1)
        P("wet", "ld", sig, t, s * .55)
    for t, s, x in ev["pad"]:
        sig = v_pad_w(CHORDS[x], 4 * BEAT + .5, 1.0)
        P("mel", "p", sig, t, s * 1.0)
    for t, s, x in ev["drone"]:
        P("mel", "dr", v_drone(CHORDS[x], 3.2, 1.0), t, s)
    for t, s, x in ev["part"]:
        dname, j, midi = x
        P("mel", "pt", addsig(v_marimba(midi, 1.0, .5), .5 * v_box(midi + 12, 1.0, 1.0)), t, s * 1.0, pans.uniform(-.4, .4))
        P("fx", "pt", v_ratchet(.8) * .6, t, s * .55, pans.uniform(-.3, .3))
        P("wet", "pt", v_box(midi + 12, 1.0, 1.0), t, s * .4)
    for t, s, x in ev["cell"]:
        P("mel", "ce", addsig(v_marimba(x, 1.0, .5), .5 * v_bell(x, 1.0, 1.4)), t, s * 1.0, pans.uniform(-.5, .5))
        P("wet", "ce", v_bell(x, 1.0, 1.4), t, s * .5)
    for t, s, x in ev["ratchet"]:
        P("fx", "r", v_ratchet(1.0), t, s)
    for t, s, x in ev["clank"]:
        P("fx", "cl", v_clank(x, 1.0), t, s * .9)
        P("wet", "cl", v_clank(x, 1.0) * .5, t, s * .35)
    for t, s, x in ev["pop"]:
        P("fx", "po", v_pop(1.0), t, s * .8, .3)
    for t, s, x in ev["blip"]:
        P("mel", "bp", v_blip(x), t, s, pans.uniform(-.7, .7))
        P("wet", "bp", v_blip(x), t, s * .6)
    for t, s, x in ev["svc"]:
        P("fx", "sv", v_service(1.0), t, s)
        P("wet", "sv", v_service(1.0), t, s * .3)
    for t, s, x in ev["chime"]:
        for m, g in zip(CHORDS[x][1] + [CHORDS[x][1][0] + 12], (.8, .7, .6, .7)):
            P("mel", "ch", v_bell(m + 12, 1.0, 3.0), t, s * g * .7)
            P("wet", "ch", v_bell(m + 12, 1.0, 3.0), t, s * g * .5)
    for t, s, x in ev["riser"]:
        P("fx", "ri", v_riser(float(x), 1.0), t, s * .8)
    for t, s, x in ev["whoosh"]:
        P("fx", "wh", v_whoosh(1.0, 1.0, True), t, s * .8)
    for t, s, x in ev["down"]:
        P("fx", "dn", v_downlift(float(x), 1.0), t, s * .9)
    for t, s, x in ev["impact"]:
        P("fx", "im", v_impact(x, 1.0), t, s * (1.0 if x in ("final", "drop", "drop2") else .8))
    for t, s, x in ev["crash"]:
        P("fx", "cr", addsig(v_impact("small", 1.0) * .4, hp(np.random.default_rng(int(t * 10)).standard_normal(int(1.6 * SR)), 5000) * np.exp(-np.arange(int(1.6 * SR)) / SR / .5) * .22), t, s * .6)

    # sidechain: music ducks under kicks
    duck = np.ones(N)
    L = int(.22 * SR)
    shape = 1 - .72 * np.exp(-np.arange(L) / SR / .06) * np.minimum(1, np.arange(L) / (.004 * SR))
    for t, s in duck_src:
        i = int(t * SR)
        if i + L < N:
            duck[i:i + L] = np.minimum(duck[i:i + L], 1 - s * (1 - shape))
    bus["bass"] *= duck
    bus["mel"] *= (1 - .5 * (1 - duck))
    # vacuum: a gate that kills everything for a breath
    for t, s, d in ev["vacuum"]:
        i0 = int((t - .0) * SR)
        n = int(d * SR)
        for k in bus:
            bus[k][:, i0:i0 + n] *= np.linspace(.02, .02, n)[None, :] if k != "wet" else 0.0
    # reverb send
    ir = reverb_ir(2.4, 1.3, 4, 5200)
    wet = np.stack([fftconvolve(bus["wet"][c], ir[c])[:N] for c in range(2)]) * .55
    music = bus["drums"] * .95 + bus["bass"] * 1.0 + bus["mel"] * 1.05
    music = music + wet * .8
    # tape stop on the music bus at the rust bar
    music = tape_stop(music, bt(T["rust"]), 1.1)
    fx = bus["fx"]
    # fx tails survive the stop, but the riser of the previous section is cut at 48
    mix = music + fx * .78
    mix = mix - np.mean(mix, axis=1, keepdims=True)
    mix = np.stack([hp(mix[0], 28, 2), hp(mix[1], 28, 2)])
    # gain-stage to the 99.7th percentile, then a soft clip: loud, but kicks keep their transient
    ref = np.percentile(np.abs(mix[:, :int(OUT_DUR * SR)]), 99.7)
    mix = mix / ref * 0.92
    mix = sat(mix, 1.15)
    out_n = int(OUT_DUR * SR)
    mix = mix[:, :out_n]
    # last half second fade
    fade = np.minimum(1, (out_n - np.arange(out_n)) / (.5 * SR))
    mix *= fade
    pk = np.abs(mix).max()
    mix *= (10 ** (-1.0 / 20)) / pk
    stems = {k: (bus[k][:, :out_n]) for k in ("drums", "bass", "mel", "fx")}
    return mix.astype(np.float32), stems


def frame_env(x, n=OUT_FRAMES, hopf=1.0):
    mono = np.abs(x).mean(0) if x.ndim == 2 else np.abs(x)
    h = SR / FPS
    out = np.zeros(n)
    for i in range(n):
        a, b = int(i * h), int((i + 1) * h)
        seg = mono[a:b]
        out[i] = np.sqrt((seg ** 2).mean()) if len(seg) else 0
    m = out.max() or 1
    return out / m


def write_wav(path, mix):
    wavfile.write(str(path), SR, (np.clip(mix.T, -1, 1) * 32767).astype(np.int16))


if __name__ == "__main__":
    import sys
    import time
    t0 = time.time()
    ev = build_events()
    mix, stems = render(ev)
    write_wav(sys.argv[1] if len(sys.argv) > 1 else "machine_score.wav", mix)
    print("audio", mix.shape, round(time.time() - t0, 1), "s", {k: len(v) for k, v in ev.items() if v})
