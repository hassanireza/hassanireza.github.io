"""PYXIS promo score - original music, 180 BPM, D minor, 10.000 s, 48 kHz stereo.

    python score.py            -> out/pyxis_score.wav   (+ out/score_report.json)

Inspired by the reference track (see analyze_reference.py / analysis.json) but NOT sampled from it:
  reference (analysed)                              this score
  136 BPM                                           180 BPM  (+32 %, "higher beat rate"; 10 frames per beat @ 30 fps)
  four-on-the-floor low kick                        four-on-the-floor kick, tighter and punchier
  hi-hat on the 'e' of every beat                   closed hat on the 'e', ghost hats on '&' and 'a'
  mid stab on the last 16th of every beat           chord stab on the last 16th ('a') of every beat
  low-heavy, dark (centroid ~1.5 kHz)               sub + saw bass, dark pad, bright only for the "evening star" bells
  D / F / C / G / A / Bb pitch set, 4-bar cycle     Dm - Bb - F - C cycle, resolving to Dm on the end card
Picture and sound share timeline.py, so every impact/word/tick below sits on the exact frame of its motion graphic.
"""
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

import timeline as TL

H = Path(__file__).resolve().parent
SR = 48000
BEAT = 60.0 / TL.BPM
DUR = TL.N / TL.FPS
N = int(round(SR * DUR))
rng = np.random.default_rng(11)
mtof = lambda m: 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)
fr_t = lambda f: f / TL.FPS                      # frame -> seconds
bt = lambda b: b * BEAT                          # beat  -> seconds

L = np.zeros(N)
R = np.zeros(N)
BUS = {k: [np.zeros(N), np.zeros(N)] for k in ("drums", "bass", "pad", "stab", "bell", "fx")}


# ------------------------------------------------------------------ dsp helpers
def sos(kind, fc, order=2):
    fc = np.clip(np.asarray(fc, float), 20, SR / 2 - 500)
    wn = float(fc) / (SR / 2) if fc.ndim == 0 else list(fc / (SR / 2))
    return butter(order, wn, kind, output="sos")


lp = lambda x, f, o=2: sosfilt(sos("low", f, o), x)
hp = lambda x, f, o=2: sosfilt(sos("high", f, o), x)
bp = lambda x, lo, hi, o=2: sosfilt(sos("band", [lo, hi], o), x)
sat = lambda x, d=2.0: np.tanh(x * d) / np.tanh(d)
tt = lambda d: np.arange(int(d * SR)) / SR


def put(bus, t0, sig, gain=1.0, pan=0.0):
    """Mix mono `sig` into a bus at time t0 with constant-power pan (-1..1)."""
    i = int(round(t0 * SR))
    if i >= N or i + len(sig) <= 0:
        return
    a = max(0, -i)
    seg = sig[a:a + (N - max(i, 0))]
    i = max(i, 0)
    th = (pan + 1) * np.pi / 4
    BUS[bus][0][i:i + len(seg)] += seg * gain * np.cos(th)
    BUS[bus][1][i:i + len(seg)] += seg * gain * np.sin(th)


def saw(f, n, ph=0.0):
    return 2 * ((np.cumsum(np.full(n, f / SR)) + ph) % 1.0) - 1


# ------------------------------------------------------------------ voices
def kick(vel=1.0):
    t = tt(0.34)
    f = 46 + 130 * np.exp(-t / 0.028)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.15)
    click = hp(rng.standard_normal(len(t)), 2500) * np.exp(-t / 0.004) * 0.35
    return sat((body * 1.15 + click) * vel, 1.6)


def snare_clap(vel=1.0):
    t = tt(0.22)
    n = bp(rng.standard_normal(len(t)), 900, 7500)
    burst = sum(np.exp(-np.clip(t - o, 0, None) / 0.012) * (t >= o) for o in (0, 0.011, 0.023))
    return n * (0.6 * burst + 0.5 * np.exp(-t / 0.07)) * vel


def hat(open_=False, vel=1.0):
    t = tt(0.16 if open_ else 0.05)
    n = hp(rng.standard_normal(len(t)), 7200, 3)
    return n * np.exp(-t / (0.06 if open_ else 0.012)) * vel


def boom(vel=1.0, d=0.9):
    t = tt(d)
    f = 38 + 60 * np.exp(-t / 0.12)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.35)
    crash = hp(rng.standard_normal(len(t)), 4500) * np.exp(-t / 0.22) * 0.22
    return sat((s + crash) * vel, 1.4)


def thump(vel=1.0):
    """Word-slam: low body + snappy mid noise, ~0.14 s."""
    t = tt(0.16)
    s = np.sin(2 * np.pi * np.cumsum(70 + 80 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.05)
    n = bp(rng.standard_normal(len(t)), 1800, 6500) * np.exp(-t / 0.018) * 0.45
    return (s + n) * vel


def whoosh(d=0.32, rise=True, vel=1.0):
    t = tt(d)
    n = rng.standard_normal(len(t))
    fc = np.linspace(500, 7000, len(t)) if rise else np.linspace(7000, 500, len(t))
    out = np.zeros(len(t))
    k = 512
    for i in range(0, len(t), k):                 # time-varying band-pass, block-wise
        c = fc[min(i, len(fc) - 1)]
        out[i:i + k] = sosfilt(sos("band", [c * 0.6, c * 1.5]), n[i:i + k])
    env = (t / d) ** 2 if rise else (1 - t / d) ** 2
    return out * env * vel


def bass_note(midi, d, vel=1.0):
    t = tt(d)
    f = float(mtof(midi))
    s = np.sin(2 * np.pi * f * t) + 0.55 * lp(saw(f, len(t)), 520, 2)
    env = np.minimum(1, t / 0.004) * np.exp(-np.clip(t - d * 0.55, 0, None) / 0.05)
    return sat(s * env * vel, 1.8)


def pad_chord(midis, d, vel=1.0):
    t = tt(d)
    out = np.zeros(len(t))
    for m in midis:
        f = float(mtof(m))
        for det in (-7, 0, 7):
            out += saw(f * 2 ** (det / 1200), len(t), rng.random())
    env = np.minimum(1, t / 0.18) * np.minimum(1, (d - t) / 0.12)
    cut = 700 + 1600 * np.minimum(1, t / (d * 0.8))
    y = np.zeros(len(t))
    k = 1024
    for i in range(0, len(t), k):
        y[i:i + k] = sosfilt(sos("low", cut[min(i, len(cut) - 1)]), out[i:i + k])
    return y * env * vel / (len(midis) * 3)


def stab_chord(midis, vel=1.0):
    t = tt(0.16)
    out = np.zeros(len(t))
    for m in midis:
        f = float(mtof(m))
        out += saw(f, len(t)) + 0.6 * np.sign(np.sin(2 * np.pi * f * 1.003 * t))
    env = np.exp(-t / 0.05) * np.minimum(1, t / 0.002)
    return lp(out, 3200) * env * vel / (len(midis) * 1.6)


def bell(midi, d=0.9, vel=1.0):
    """'Evening star' FM bell - the only bright voice, used as the gold accent of the mix."""
    t = tt(d)
    f = float(mtof(midi))
    mod = np.sin(2 * np.pi * f * 3.5 * t) * 2.2 * np.exp(-t / 0.18)
    s = np.sin(2 * np.pi * f * t + mod) * np.exp(-t / 0.28) + 0.25 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t / 0.12)
    return s * vel * np.minimum(1, t / 0.002)


def key_tick(vel=1.0):
    t = tt(0.025)
    return hp(rng.standard_normal(len(t)), 2200) * np.exp(-t / 0.004) * vel


def reverb(x, rt=1.1, wet=1.0):
    t = tt(rt)
    ir = rng.standard_normal((2, len(t))) * np.exp(-t / (rt / 4.5))
    ir = np.stack([lp(ir[0], 6000), lp(ir[1], 6000)])
    return [fftconvolve(x[0], ir[0])[:N] * wet * 0.03, fftconvolve(x[1], ir[1])[:N] * wet * 0.03]


# ------------------------------------------------------------------ arrangement
CH = {"Dm": [50, 53, 57], "Bb": [46, 50, 53], "F": [53, 57, 60], "C": [48, 52, 55]}
ROOT = {"Dm": 38, "Bb": 34, "F": 41, "C": 36}
SCALE = [62, 65, 67, 69, 72, 74, 77, 79, 81, 84]          # D minor-ish bell ladder (D4 F4 G4 A4 C5 D5 F5 G5 A5 C6)
NB = int(TL.N / TL.FPB)                                   # 30 beats
events = {"kick": [], "impact": [], "word": [], "tick": [], "chime": []}

# kicks: four on the floor, b0..b27, b28 = final hit
kick_times = [bt(b) for b in range(0, 28)] + [bt(28)]
for ti in kick_times:
    put("drums", ti, kick(1.0 if int(round(ti / BEAT)) % 4 == 0 else 0.9), 0.95)
    events["kick"].append(round(ti, 4))

for b in range(3, 28):                                     # hats, claps, stabs, bass enter on beat 3 (first scene change)
    ch = TL.chord_at_beat(b)
    put("drums", bt(b + 0.25), hat(False, 1.0), 0.20, -0.25)         # 'e'  (reference: hi-hat peak)
    put("drums", bt(b + 0.5), hat(False, 0.45), 0.10, 0.25)          # '&'  ghost
    put("drums", bt(b + 0.75), hat(b % 2 == 1, 0.55), 0.12, 0.3)     # 'a'  ghost / open every 2nd beat
    if b % 2 == 1 and b >= 6:
        put("drums", bt(b), snare_clap(0.8), 0.30, 0.1)              # backbeat clap
    put("stab", bt(b + 0.75), stab_chord([m + 12 for m in CH[ch]], 1.0), 0.20, -0.15 if b % 2 else 0.15)  # reference: stab on last 16th
    put("bass", bt(b + 0.5), bass_note(ROOT[ch], BEAT * 0.46), 0.62)                                       # off-beat bass
    if b in (3, 4, 5) or b >= 24:
        put("bass", bt(b), bass_note(ROOT[ch], BEAT * 0.3, 0.8), 0.36)

# denser 16th hats in the build (python scene) and before the end card
for b in list(range(12, 18)) + list(range(22, 26)):
    for s in (0, 2):
        put("drums", bt(b + s * 0.25), hat(False, 0.5), 0.09, 0.4)

# pads: one chord per bar (ducked later), swelling in from beat 0
for b in range(0, 30, 4):
    d = min(4, 30 - b) * BEAT + 0.05
    ch = TL.chord_at_beat(b)
    if b == 24:                                            # C for 2 beats then resolve to Dm with the end card
        put("pad", bt(24), pad_chord(CH["C"], 2 * BEAT + 0.05), 0.55)
        put("pad", bt(26), pad_chord(CH["Dm"], 4 * BEAT + 0.05, 1.2), 0.62)
        continue
    if b == 28:
        continue
    put("pad", bt(b), pad_chord(CH[ch], d), 0.55 if b else 0.8)

# arpeggio of stars on 16ths in the "python" build and end
arp = [0, 2, 4, 5, 7, 5, 4, 2]
for b in range(12, 18):
    for s in range(4):
        n = SCALE[arp[(b * 4 + s) % 8] % len(SCALE)] if (s % 2 == 0 or b % 2) else None
        if n:
            put("bell", bt(b + s * 0.25), bell(n, 0.5, 0.5), 0.07, -0.4 + 0.2 * s)

# ---- cue-driven events (picture-locked)
for name, (f, kind) in TL.CUES.items():
    t0 = fr_t(f)
    if kind == "impact":
        big = name in ("end", "final", "logo")
        put("fx", t0, boom(1.0 if big else 0.7, 1.0 if big else 0.7), 0.75 if big else 0.5)
        put("fx", t0 - 0.30, whoosh(0.30, True, 0.8), 0.20 if t0 >= 0.3 else 0.0)
        put("bell", t0, bell(int(SCALE[3]), 1.2, 0.8), 0.13)
        events["impact"].append(round(t0, 4))
    elif kind == "word":
        put("fx", t0, thump(0.9), 0.40)
        put("fx", t0 - 0.12, whoosh(0.12, True, 0.6), 0.16)
        events["word"].append(round(t0, 4))
    elif kind == "tick":
        i = len(events["tick"])
        put("bell", t0, bell(SCALE[(i * 2) % 7 + 2], 0.45, 0.8), 0.10)
        put("fx", t0, key_tick(1.0), 0.12)
        events["tick"].append(round(t0, 4))
    elif kind == "chime":
        for j, m in enumerate((74, 77, 81)):
            put("bell", t0 + j * 0.045, bell(m, 0.9, 0.9), 0.11)
        events["chime"].append(round(t0, 4))

# typing ticks on the 16th grid
t = fr_t(TL.TYPE[0])
while t < fr_t(TL.TYPE[1]):
    put("fx", round(t / (BEAT / 4)) * (BEAT / 4), key_tick(0.9 + 0.2 * rng.random()), 0.12, rng.uniform(-0.3, 0.3))
    t += BEAT / 4

# final chord (end card) + riser into the last impact
put("stab", bt(28), stab_chord([m + 12 for m in CH["Dm"]] + [74], 1.4), 0.34)
for m, g in ((38, 0.5), (50, 0.35), (57, 0.28), (62, 0.22), (65, 0.2)):
    put("bell", bt(28), bell(m + 12, 2.0, 1.0), g * 0.3)
put("fx", bt(28) - 0.45, whoosh(0.45, True, 1.0), 0.18)

# ------------------------------------------------------------------ mix
def duck_curve():
    g = np.ones(N)
    tt_ = np.arange(N) / SR
    for ti in kick_times:
        d = tt_ - ti
        m = d >= 0
        g[m] = np.minimum(g[m], 1 - 0.82 * np.exp(-d[m] / 0.11))
    return g


duck = duck_curve()
for bus in ("bass", "pad", "stab"):
    BUS[bus][0] *= duck if bus != "stab" else (0.35 + 0.65 * duck)
    BUS[bus][1] *= duck if bus != "stab" else (0.35 + 0.65 * duck)

rv_in = [BUS["pad"][0] * 0.5 + BUS["bell"][0] * 1.2 + BUS["stab"][0] * 0.8, BUS["pad"][1] * 0.5 + BUS["bell"][1] * 1.2 + BUS["stab"][1] * 0.8]
rv = reverb(rv_in, 1.0, 1.0)
GAIN = {"drums": 1.0, "bass": 0.85, "pad": 0.55, "stab": 0.8, "bell": 0.9, "fx": 0.9}
L = sum(BUS[k][0] * GAIN[k] for k in BUS) + rv[0]
R = sum(BUS[k][1] * GAIN[k] for k in BUS) + rv[1]
mix = np.stack([L, R])
mix = np.stack([hp(mix[0], 28), hp(mix[1], 28)])
mix = sat(mix, 1.25)
fade = np.ones(N)
n_out = int(0.28 * SR)
fade[-n_out:] = np.cos(np.linspace(0, np.pi / 2, n_out)) ** 2        # tail fades out on the last 0.28 s
fade[:int(0.002 * SR)] = np.linspace(0, 1, int(0.002 * SR))
mix *= fade
mix *= 0.89 / np.abs(mix).max()

if __name__ == "__main__":
    (H / "out").mkdir(exist_ok=True)
    wavfile.write(H / "out" / "pyxis_score.wav", SR, (mix.T * 32767).astype(np.int16))
    rms = float(np.sqrt((mix ** 2).mean()))
    (H / "out" / "score_report.json").write_text(json.dumps(
        dict(bpm=TL.BPM, beat_s=round(BEAT, 4), duration_s=round(N / SR, 3), key="D minor (Dm-Bb-F-C-Dm)", rms=round(rms, 3), peak=0.89,
             events=events), indent=1))
    print(f"wrote out/pyxis_score.wav  {N / SR:.3f}s  {TL.BPM} BPM  rms {rms:.3f}  kicks {len(events['kick'])} impacts {len(events['impact'])}")
