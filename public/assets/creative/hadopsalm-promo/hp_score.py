"""HADOPSALM promo - the score.

Epic uplifting trance-techno, A minor, 144 BPM. At 60 fps a beat is exactly 25 frames and 30.0 s is exactly 72 beats = 18 bars.
Built to be played loud on a sub: a 46 Hz kick tail, a 33-65 Hz offbeat bass, side-chained supersaw gates, a pluck arp and a
supersaw anthem. One event list drives the synth AND the renderer.

    bars 1-2    (beats  0- 8)  THE SURFACE   sonar pings, sub heartbeat, drone, reversed swell
    bars 3-4    (beats  8-16)  BUILD         filtered kick, arp, hats, snare roll 16ths -> 32nds, a breath of silence
    bars 5-8    (beats 16-32)  DROP I        drift + keepers: kick, offbeat sub, gated supersaws, arp, anthem (bar 7-8)
    bars 9-10   (beats 32-40)  BREAKDOWN     brine: epic chords, glyph-rail bells, the alert() chime
    bars 11-12  (beats 40-48)  BUILD II      bench: kick returns, rows cascade, snare roll, pitch riser, silence
    bars 13-16  (beats 48-64)  DROP II       relay: everything, rolling 16th sub, doubled arps, anthem, ranks ladder
    bars 17-18  (beats 64-72)  THE TRENCH    final boom, bells, tail
"""
import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve

from nc_dsp import (SR, TAU, mtof, lp, hp, bp, sat, place, blsaw, reverb_ir, v_hat, v_clap, v_snare, v_bell,
                    v_riser, v_whoosh, v_impact, v_downlift)

BPM = 144
BEAT = 60.0 / BPM
FPS = 60
FB = 25
OUT_FRAMES = 1800
OUT_DUR = OUT_FRAMES / FPS                  # exactly 30.000 s
BUF_DUR = 31.0


def bt(b):
    return b * BEAT


CH = {"Am": (33, [57, 60, 64]), "F": (29, [53, 57, 60]), "C": (36, [60, 64, 67]), "G": (31, [55, 59, 62])}
BAR_CH = {1: "Am", 2: "Am", 3: "F", 4: "G", 5: "Am", 6: "F", 7: "C", 8: "G", 9: "F", 10: "G", 11: "Am", 12: "G",
          13: "Am", 14: "F", 15: "C", 16: "G", 17: "Am", 18: "Am"}
LEAD = {"Am": [(0, 76, 1.5), (1.5, 79, .5), (2, 81, 1.5), (3.5, 79, .5)],
        "F": [(0, 77, 1.5), (1.5, 81, .5), (2, 84, 1.5), (3.5, 81, .5)],
        "C": [(0, 79, 1.5), (1.5, 76, .5), (2, 79, 1.5), (3.5, 84, .5)],
        "G": [(0, 83, 1.0), (1, 79, 1.0), (2, 74, 1.0), (3, 79, 1.0)]}
ARP = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 2, 1, 0, 1, 2, 3]
GATE = [1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 0]
PENTA = [57, 60, 62, 64, 67, 69, 72, 74, 76, 79, 81, 84]          # A minor pentatonic for the glyph rail
# timing the picture and the sound share (beats)
TB = dict(intro=0, build=8, drop1=16, keepers=24, brine=32, key0=34.0, alert=37.0, build2=40, relay=48, rank0=56, trench=61.5, end=64)
PAYLOAD = "';alert(1)//"


def bar_of(b):
    return int(b // 4) + 1


def chord_at(b):
    return CH[BAR_CH[min(18, bar_of(b))]]


def build_events():
    names = ("kick", "clap", "snare", "hat", "ohat", "bass", "arp", "lead", "stab", "pad", "ping", "key", "row", "pop", "chime", "alert",
             "impact", "crash", "riser", "whoosh", "vacuum", "boom", "word", "bell", "drone", "depth", "down", "ride")
    ev = {k: [] for k in names}

    def add(k, b, s=1.0, x=None):
        ev[k].append((float(bt(b)), float(s), x))

    # ---------------------------------------------------------------- THE SURFACE 0-8
    for b in (0, 2, 4, 6):
        add("boom", b, .55 + .1 * (b / 2), "soft")
    for b, m in ((1, 93), (3, 88), (5, 93), (7, 100)):
        add("ping", b, .8, m)
    add("drone", 0, .8, "Am")
    add("riser", 4, 1.0, 4 * BEAT)
    for b in (6.5, 7.0, 7.5):
        add("ohat", b, .5)
    for b in (2, 4, 6):
        add("word", b, 1.0, "intro")
    # ---------------------------------------------------------------- BUILD 8-16
    for b in range(8, 16):
        add("kick", b, .55 + .05 * (b - 8), "build")
    for b in np.arange(8.5, 16, 1.0):
        add("ohat", b, .55)
    for b in np.arange(12, 16, .25):
        add("hat", b, .35)
    for b in (13, 15):
        add("clap", b, .8)
    for bar in (8, 12):
        ch = chord_at(bar)
        for st in range(16):
            tones = ch[1] + [ch[1][0] + 12]
            add("arp", bar + st * .25, (.75 if st % 4 == 0 else .5) * (.6 + .08 * (bar - 8)), tones[ARP[st]] + 12)
    add("pad", 8, .8, "Am")
    add("pad", 12, .8, "F")
    add("riser", 8, 1.0, 8 * BEAT)
    add("whoosh", 12, .7)
    roll = [14.0, 14.5, 15.0, 15.25, 15.5, 15.625, 15.75, 15.875]
    for i, r in enumerate(roll):
        add("snare", r, .3 + .6 * i / 7, "roll")
    for b in (8, 10, 12, 14):
        add("word", b, 1.0, "build")
    add("vacuum", 15.88, 1.0, .12 * BEAT)

    # ---------------------------------------------------------------- DROP machinery
    def drop(b0, b1, rolling=False, lead_from=None, intense=1.0):
        b = b0
        while b < b1 - 1e-6:
            add("kick", b, 1.0, "four")
            add("ohat", b + .5, .8)
            for q in (1, 3):
                add("hat", b + q * .25, .45)
            add("hat", b, .3)
            if int(b) % 2 == 1:
                add("clap", b, 1.0)
            b += 1.0
        bar = b0
        while bar < b1 - 1e-6:
            ch = chord_at(bar)
            add("stab", bar, 1.0, BAR_CH[bar_of(bar)])
            add("crash", bar, .55 if bar != b0 else 1.0)
            tones = ch[1] + [ch[1][0] + 12]
            for st in range(16):
                tt = bar + st * .25
                if tt >= b1:
                    break
                add("arp", tt, (.85 if st % 4 == 0 else .55) * intense, tones[ARP[st]] + 12 + (12 if st >= 8 and rolling else 0))
                off = st % 4 == 2
                if off or (rolling and st % 4 == 3):
                    add("bass", tt, 1.0 if off else .7, (ch[0] + (12 if st in (14, 15) else 0), .14 if off else .1))
            if lead_from is not None and bar >= lead_from:
                for o, m, d in LEAD[BAR_CH[bar_of(bar)]]:
                    add("lead", bar + o, 1.0, (m, d))
            add("boom", bar, .9, "bar")
            bar += 4

    drop(16, 32, False, 24)
    add("impact", 16, 1.0, "drop")
    add("word", 16, 1.0, "title")
    for b in range(18, 32, 2):
        add("word", b, 1.0, "drop1")
    for b in (23.5, 27.5, 31.5):
        for i in range(8):
            add("snare", b + i * .0625 * 2, .3 + .06 * i, "fill")
    add("riser", 28, .9, 4 * BEAT)
    add("vacuum", 31.88, 1.0, .12 * BEAT)
    # UI sound: lantern / source / wire / jar
    add("alert", 19.0, .6, "lantern")
    add("pop", 21.0, 1.0, 88)
    for i in range(5):
        add("row", 22 + i * .25, .8, 76 + 2 * i)
    add("pop", 23.5, 1.0, 93)
    for i, b in enumerate((24, 24.5, 25, 25.5, 26)):
        add("pop", b, .9, 81 + 2 * i)
    add("ping", 27, .9, 100)
    add("pop", 28, 1.0, 88)
    add("pop", 29, 1.0, 93)
    for i in range(10):
        add("key", 30 + i * .1, .7, i)
    add("chime", 31, 1.0, "Am")
    # ---------------------------------------------------------------- BREAKDOWN 32-40
    add("boom", 32, 1.0, "bar")
    add("impact", 32, .8, "small")
    add("pad", 32, 1.0, "F")
    add("pad", 36, 1.0, "G")
    add("crash", 32, .8)
    for bar in (32, 36):
        for o, m, d in LEAD[BAR_CH[bar_of(bar)]]:
            add("lead", bar + o, .8, (m, d))
    for i in range(len(PAYLOAD)):
        add("key", TB["key0"] + i * .25, .9, i)
        add("bell", TB["key0"] + i * .25, .6, PENTA[(i * 2 + (i // 4)) % len(PENTA)])
    add("alert", TB["alert"], 1.0, "alert")
    add("chime", TB["alert"], 1.0, "Am")
    add("impact", TB["alert"], .7, "small")
    add("riser", 38, 1.0, 2 * BEAT)
    for i in range(8):
        add("snare", 39 + i * .125, .3 + .07 * i, "roll")
    add("vacuum", 39.9, 1.0, .1 * BEAT)
    for b in (32, 34, 37, 38, 39):
        add("word", b, 1.0, "brine")
    # ---------------------------------------------------------------- BUILD II 40-48
    for b in range(40, 48):
        add("kick", b, .9, "four")
        add("ohat", b + .5, .6)
    for b in np.arange(40, 48, .25):
        add("hat", b, .35)
    for b in (41, 43, 45, 47):
        add("clap", b, .9)
    add("pad", 40, 1.0, "Am")
    add("pad", 44, 1.0, "G")
    for i in range(12):
        add("row", 40 + i * .25, .8, 72 + 2 * (i % 7))
    for bar in (40, 44):
        ch = chord_at(bar)
        for st in range(16):
            add("bass", bar + st * .25, .9, (ch[0], .12)) if st % 4 == 2 else None
            tones = ch[1] + [ch[1][0] + 12]
            add("arp", bar + st * .25, .55 + .015 * st, tones[ARP[st]] + 12)
    add("riser", 40, 1.0, 8 * BEAT)
    add("whoosh", 40, .8)
    roll = list(np.arange(44, 46, .25)) + list(np.arange(46, 47.5, .125)) + list(np.arange(47.5, 48, .0625))
    for i, r in enumerate(roll):
        add("snare", r, .25 + .7 * i / len(roll), "roll")
    for b in (40, 44, 46, 47):
        add("word", b, 1.0, "bench")
    add("vacuum", 47.9, 1.0, .1 * BEAT)
    # ---------------------------------------------------------------- DROP II 48-64
    drop(48, 64, True, 48, 1.0)
    add("impact", 48, 1.0, "drop")
    add("crash", 48, 1.0)
    for b in range(48, 64):
        add("word", b, 1.0, "relay")
    for b in (51.5, 55.5, 59.5):
        for i in range(8):
            add("snare", b + i * .0625 * 2, .3 + .06 * i, "fill")
    for i in range(6):                                   # the six ranks, a chime each, Trench lands on 61.5
        add("chime", 59 + i * .5, .8, "Am")
    add("riser", 60, 1.0, 4 * BEAT)
    add("whoosh", 60, 1.0)
    for i in range(16):
        add("snare", 62 + i * .125, .3 + .045 * i, "roll")
    add("vacuum", 63.88, 1.0, .12 * BEAT)
    # ---------------------------------------------------------------- THE TRENCH 64-72
    add("impact", 64, 1.0, "final")
    add("boom", 64, 1.0, "final")
    add("crash", 64, 1.0)
    add("kick", 64, 1.0, "four")
    add("pad", 64, 1.0, "Am")
    add("drone", 64, 1.0, "Am")
    for i, m in enumerate((69, 72, 76, 81, 84, 88, 93, 88, 84, 81)):
        add("bell", 64.5 + i * .5, .75 - .04 * i, m)
    for b in (64, 66, 68):
        add("word", b, 1.0, "end")
    add("ping", 69, .8, 100)
    add("ping", 70.5, .7, 93)
    for k in ev:
        ev[k].sort(key=lambda e: e[0])
    return ev


# ------------------------------------------------------------------ voices
def v_kick_hp(s=1.0):
    n = int(.62 * SR)
    t = np.arange(n) / SR
    f = 47 + 200 * np.exp(-t / .020)
    ph = TAU * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / .18)
    sub = np.sin(TAU * 46 * t) * np.exp(-t / .34) * 1.15
    rng = np.random.default_rng(3)
    click = hp(rng.standard_normal(n), 1800) * np.exp(-t / .0028) * .55
    x = sat((body + sub) * 1.7, 1.35) * .92 + click
    return x * np.minimum(1, t / .0008) * s


def v_sub(midi, dur, s=1.0):
    n = int((dur + .04) * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    ph = TAU * np.cumsum(f * (1 + .35 * np.exp(-t / .012))) / SR
    x = np.sin(ph) + .28 * np.sin(2 * ph) + .1 * np.sin(3 * ph)
    env = np.minimum(1, t / .004) * np.minimum(1, np.maximum(0, dur + .02 - t) / .02)
    return sat(x * 1.9, 1.5) * env * .8 * s


def v_boom(kind="bar", s=1.0):
    dur = {"soft": .9, "bar": 1.1, "final": 2.6}[kind]
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 36 + 60 * np.exp(-t / .05)
    x = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / (dur * .35))
    return sat(x * 1.8, 1.4) * np.minimum(1, t / .003) * (.45 if kind == "soft" else .7) * s


def v_supersaw(midis, dur, s=1.0, bright=.65, voices=7, nh=16):
    n = int(dur * SR)
    x = np.zeros(n)
    dets = np.linspace(-.24, .24, voices)
    for m in midis:
        f = mtof(m)
        for d in dets:
            x += blsaw(f * 2 ** (d / 12), n, nh) * (.55 if abs(d) > .01 else .85)
    x = lp(x, 900 + 7000 * bright, 2)
    return x / (len(midis) * voices) * 6.0 * s


def gated(sig, bar_start_t, gate=GATE):
    n = len(sig)
    g = np.zeros(n)
    step = BEAT / 4
    for k, on in enumerate(gate):
        if on:
            a, b = int(k * step * SR), int((k + 1) * step * SR)
            ramp = int(.004 * SR)
            seg = np.ones(max(0, min(b, n) - a))
            if len(seg) > 2 * ramp:
                seg[:ramp] = np.linspace(0, 1, ramp)
                seg[-ramp:] = np.linspace(1, 0, ramp)
            g[a:a + len(seg)] = seg
    return sig * g


def v_pluck(midi, s=1.0):
    n = int(.26 * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    x = np.zeros(n)
    for d in (-.08, 0, .08):
        x += blsaw(f * 2 ** (d / 12), n, 14)
    x = lp(x, 7500, 1) * np.exp(-t / .09)
    return x * np.minimum(1, t / .001) * .26 * s


def v_lead(midi, dur, s=1.0):
    n = int((dur + .12) * SR)
    t = np.arange(n) / SR
    f = mtof(midi) * (1 + .003 * np.sin(TAU * 5.4 * t) * np.minimum(1, t / .4))
    ph = TAU * np.cumsum(f) / SR
    x = np.zeros(n)
    for d in (-.12, -.04, .04, .12):
        x += sum(np.sin(h * (ph * 2 ** (d / 12))) / h for h in range(1, 14))
    x = lp(x, 5200, 2)
    env = np.minimum(1, t / .02) * np.minimum(1, np.maximum(0, dur + .08 - t) / .1)
    return x * env * .11 * s


def v_ping(midi, s=1.0):
    n = int(1.4 * SR)
    t = np.arange(n) / SR
    f = mtof(midi)
    x = np.sin(TAU * f * t) * np.exp(-t / .5) + .3 * np.sin(TAU * f * 2.01 * t) * np.exp(-t / .2)
    return x * np.minimum(1, t / .002) * .3 * s


def v_pop(midi, s=1.0):
    n = int(.16 * SR)
    t = np.arange(n) / SR
    f = mtof(midi) * (1 + .4 * np.exp(-t / .02))
    return np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / .04) * .3 * s


def v_key(s=1.0):
    n = int(.05 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(31)
    return (bp(rng.standard_normal(n), 2200, 7000, 1) * np.exp(-t / .004) + .6 * np.sin(TAU * 190 * t) * np.exp(-t / .014)) * .5 * s


def v_alert(kind, s=1.0):
    n = int(.7 * SR)
    t = np.arange(n) / SR
    if kind == "lantern":
        return (np.sin(TAU * 440 * t * (1 + t * 2)) * np.exp(-t / .2)) * .22 * s
    x = np.sin(TAU * 1568 * t) * np.exp(-t / .12) + np.sin(TAU * 2349 * t) * np.exp(-t / .2) * .6
    return x * .35 * s


def v_pad(ch, dur, s=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = v_supersaw([m - 12 for m in ch[1]], dur, 1.0, .35, 5, 10)
    return x * np.minimum(1, t / .5) * np.minimum(1, np.maximum(0, dur - t) / .6) * .55 * s


def v_drone(dur, s=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sin(TAU * 55 * t) + .4 * np.sin(TAU * 110.4 * t) + .2 * np.sin(TAU * 165.2 * t)
    return x * np.minimum(1, t / (dur * .6)) * np.minimum(1, np.maximum(0, dur - t) / .8) * .22 * s


def addsig(*sigs):
    n = max(len(x) for x in sigs)
    out = np.zeros(n)
    for x in sigs:
        out[:len(x)] += x
    return out


# ------------------------------------------------------------------ mixer
def render(ev):
    N = int(BUF_DUR * SR)
    bus = {k: np.zeros((2, N)) for k in ("kick", "drums", "sub", "mel", "fx", "wet")}
    rng = np.random.default_rng(4)

    def P(b, sig, t, g=1.0, pan=0.0):
        place(bus[b], sig, t, g, pan)

    kicks = []
    for t, s, x in ev["kick"]:
        g = {"build": .8, "four": 1.0}[x] * s
        P("kick", v_kick_hp(1.0), t, g)
        kicks.append((t, 1.0 if x == "four" else .7))
    for t, s, x in ev["boom"]:
        P("sub", v_boom(x if x in ("soft", "final") else "bar"), t, s)
    for t, s, x in ev["clap"]:
        P("drums", addsig(v_clap(1.0, 1), v_snare(.7, 2) * .7), t, s * .8, .05)
    for t, s, x in ev["snare"]:
        P("drums", v_snare(.9, int(t * 100) % 9), t, s * .75, rng.uniform(-.2, .2))
    for t, s, x in ev["hat"]:
        P("drums", v_hat(1.0, False, int(t * 100) % 7), t, s * .5, rng.uniform(-.4, .4))
    for t, s, x in ev["ohat"]:
        P("drums", v_hat(1.0, True, int(t * 7) % 5), t, s * .55, .15)
    for t, s, x in ev["bass"]:
        m, d = x
        P("sub", v_sub(m, d * 1.0 * (BEAT / .4167) * 1.0, 1.0) * 1.0, t, s * .95)
    for t, s, x in ev["arp"]:
        P("mel", v_pluck(x), t, s * .8, rng.uniform(-.5, .5))
        P("wet", v_pluck(x), t, s * .3)
    for t, s, x in ev["stab"]:
        ch = CH[x]
        sig = v_supersaw(ch[1] + [ch[1][0] + 12], 4 * BEAT + .1, 1.0, .7, 7, 16)
        P("mel", gated(sig, t), t, s * .95)
        P("wet", gated(sig, t), t, s * .35)
    for t, s, x in ev["pad"]:
        P("mel", v_pad(CH[x], 4 * BEAT + .6), t, s * .8)
    for t, s, x in ev["lead"]:
        m, d = x
        sig = v_lead(m, d * BEAT)
        P("mel", sig, t, s * 1.0, .1)
        P("wet", sig, t, s * .8)
    for t, s, x in ev["bell"]:
        P("mel", v_bell(x, 1.0, 2.6), t, s * .7, rng.uniform(-.4, .4))
        P("wet", v_bell(x, 1.0, 2.6), t, s * .6)
    for t, s, x in ev["ping"]:
        P("fx", v_ping(x), t, s)
        P("wet", v_ping(x), t, s * .8)
    for t, s, x in ev["pop"]:
        P("fx", v_pop(x), t, s * .9, rng.uniform(-.3, .3))
        P("wet", v_pop(x), t, s * .3)
    for t, s, x in ev["row"]:
        P("fx", v_pop(x + 12) * .6, t, s * .7, rng.uniform(-.4, .4))
    for t, s, x in ev["key"]:
        P("fx", v_key(), t, s * .8, rng.uniform(-.2, .2))
    for t, s, x in ev["alert"]:
        P("fx", v_alert(x), t, s)
        P("wet", v_alert(x), t, s * .5)
    for t, s, x in ev["chime"]:
        for m, g in zip(CH[x][1] + [CH[x][1][0] + 12], (.8, .7, .6, .7)):
            P("mel", v_bell(m + 24, 1.0, 3.0), t, s * g * .6)
            P("wet", v_bell(m + 24, 1.0, 3.0), t, s * g * .5)
    for t, s, x in ev["drone"]:
        P("sub", v_drone(5.5 if t < 5 else 7.0), t, s)
    for t, s, x in ev["riser"]:
        P("fx", v_riser(float(x), 1.0), t, s * .8)
    for t, s, x in ev["whoosh"]:
        P("fx", v_whoosh(1.2, 1.0, True), t, s * .8)
    for t, s, x in ev["impact"]:
        P("fx", v_impact(x, 1.0), t, s * (1.0 if x in ("drop", "final") else .8))
    for t, s, x in ev["crash"]:
        n = int(1.8 * SR)
        nz = hp(np.random.default_rng(int(t * 10)).standard_normal(n), 5000) * np.exp(-np.arange(n) / SR / .6) * .25
        P("fx", nz, t, s * .55)

    # sidechain: bass / pads / arps / leads duck hard under every kick (the pump)
    duck = np.ones(N)
    L = int(.3 * SR)
    tt = np.arange(L) / SR
    shape = 1 - np.exp(-tt / .09) * np.minimum(1, tt / .002)
    for t, s in kicks:
        i = int(t * SR)
        if i + L < N:
            duck[i:i + L] = np.minimum(duck[i:i + L], 1 - s * .9 * (1 - shape))
    bus["sub"] *= duck
    mel_duck = 1 - .75 * (1 - duck)
    bus["mel"] *= mel_duck
    # silence gates before the drops
    for t, s, d in ev["vacuum"]:
        i0, n = int(t * SR), int(d * SR)
        for k in bus:
            bus[k][:, i0:i0 + n] *= .0
    ir = reverb_ir(3.2, 1.4, 4, 6000)
    wet = np.stack([fftconvolve(bus["wet"][c], ir[c])[:N] for c in range(2)]) * .6
    mix = bus["kick"] * 1.15 + bus["drums"] * 1.0 + bus["sub"] * .95 + bus["mel"] * 1.3 + bus["fx"] * .9 + wet * 1.0
    mix = mix - mix.mean(axis=1, keepdims=True)
    mix = np.stack([hp(mix[0], 22, 2), hp(mix[1], 22, 2)])
    out_n = int(OUT_DUR * SR)
    mix = mix[:, :out_n]
    ref = np.percentile(np.abs(mix), 99.5)
    mix = mix / ref * 0.95
    mix = sat(mix, 1.45)
    fade = np.minimum(1, (out_n - np.arange(out_n)) / (1.4 * SR))
    mix = mix * fade
    mix *= 0.98 / np.abs(mix).max()
    stems = {k: bus[k][:, :out_n] for k in ("kick", "sub", "mel", "drums", "fx")}
    return mix.astype(np.float32), stems


def frame_env(x, n=OUT_FRAMES):
    mono = np.abs(x).mean(0) if x.ndim == 2 else np.abs(x)
    h = SR / FPS
    out = np.zeros(n)
    for i in range(n):
        seg = mono[int(i * h):int((i + 1) * h)]
        out[i] = np.sqrt((seg ** 2).mean()) if len(seg) else 0
    return out / (out.max() or 1)


def write_wav(path, mix):
    wavfile.write(str(path), SR, (np.clip(mix.T, -1, 1) * 32767).astype(np.int16))


if __name__ == "__main__":
    import sys
    import time
    t0 = time.time()
    ev = build_events()
    mix, stems = render(ev)
    write_wav(sys.argv[1] if len(sys.argv) > 1 else "hadopsalm_score.wav", mix)
    print("audio", mix.shape, round(time.time() - t0, 1), "s", {k: len(v) for k, v in ev.items() if v})
