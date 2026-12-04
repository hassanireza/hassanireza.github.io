"""GLASSHOUSE promo score. 150 BPM, F# minor, 13.000 s, stereo 44.1 kHz. Pure numpy/scipy.
Beat k lands at k*0.4 s, the same grid the picture uses (film.py), so every hit lands on a whole frame (12 frames per beat).
Map (beats): 0-4 riser + silence gap | 4-16 drop | 16-24 heavier, growl bass | 24-28 hits for the win | 28-31.5 final push | 31.5 last hit + tail
"""
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100; BPM = 150; BEAT = 60 / BPM; DUR = 13.0; N = int(SR * DUR)
rng = np.random.default_rng(13)
bt = lambda b: b * BEAT
mtof = lambda m: 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)
T = np.arange(N) / SR

def filt(x, kind, fc, order=2):
    fc = float(fc) if np.ndim(fc) == 0 else np.asarray(fc, float)
    return sosfilt(butter(order, np.clip(fc, 20, SR / 2 - 400) / (SR / 2), kind, output="sos"), x)

def put(buf, x, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N: return
    x = x[: N - i]
    l, r = gain * (1 - max(0, pan)), gain * (1 + min(0, pan))
    buf[0, i:i + len(x)] += x * l; buf[1, i:i + len(x)] += x * r

def saw(f, n, ph0=0.0, harm=14):
    t = np.arange(n) / SR; out = np.zeros(n)
    for k in range(1, harm + 1):
        out += np.sin(2 * np.pi * f * k * t + ph0 * k) / k
    return out * (2 / np.pi)

def kick(drive=3.2, dur=0.38):
    n = int(SR * dur); t = np.arange(n) / SR
    f = 46 + 190 * np.exp(-t * 38)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 7.5)
    click = filt(rng.standard_normal(n), "high", 2500) * np.exp(-t * 400) * 0.35
    y = np.tanh((body + click) * drive)
    return y * np.minimum(1, t * 2000) * (1 - np.clip((t - dur + 0.03) / 0.03, 0, 1))

def hat(open_=False):
    d = 0.16 if open_ else 0.035; n = int(SR * (d * 5)); t = np.arange(n) / SR
    return filt(rng.standard_normal(n), "high", 7500) * np.exp(-t / d) * 0.5

def clap():
    n = int(SR * 0.45); t = np.arange(n) / SR; x = rng.standard_normal(n)
    env = sum(np.exp(-np.clip(t - o, 0, None) * 90) * (t >= o) for o in (0, 0.011, 0.023)) * 0.6 + np.exp(-t * 14) * 0.5
    y = filt(x, "band", [900, 4200]) * env
    return y * 1.4

def snare():
    n = int(SR * 0.3); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * (190 + 90 * np.exp(-t * 40)) * t) * np.exp(-t * 22)
    return np.tanh((tone * 0.9 + filt(rng.standard_normal(n), "high", 1800) * np.exp(-t * 20) * 0.9) * 1.6)

def tom(f0):
    n = int(SR * 0.32); t = np.arange(n) / SR
    return np.tanh(np.sin(2 * np.pi * np.cumsum(f0 * (1 + 1.2 * np.exp(-t * 18))) / SR) * np.exp(-t * 11) * 2)

def impact(dur=1.6):
    n = int(SR * dur); t = np.arange(n) / SR
    sub = np.sin(2 * np.pi * np.cumsum(30 + 60 * np.exp(-t * 6)) / SR) * np.exp(-t * 2.2)
    crash = filt(rng.standard_normal(n), "high", 3500) * np.exp(-t * 3.0) * 0.55
    thud = np.tanh(np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 3) + 40) / SR) * np.exp(-t * 6) * 3) * 0.8
    return sub * 1.1 + crash + thud

def riser(dur, f0=180, f1=3200):
    n = int(SR * dur); t = np.arange(n) / SR; u = t / dur
    f = f0 * (f1 / f0) ** u
    siren = np.sin(2 * np.pi * np.cumsum(f) / SR + 3 * np.sin(2 * np.pi * 6 * t))
    saw_ = np.zeros(n); ph = 2 * np.pi * np.cumsum(f * 0.5) / SR
    for k in range(1, 9): saw_ += np.sin(k * ph) / k
    noise = filt(rng.standard_normal(n), "high", 1800)
    return (siren * 0.35 + saw_ * 0.35 + noise * 0.6 * u) * u ** 1.6

def stab(root, dur=0.2, cut0=5200, cut1=700):
    n = int(SR * dur); t = np.arange(n) / SR; y = np.zeros(n)
    for iv in (0, 3, 7, 12):
        for det in (-0.22, -0.1, 0, 0.1, 0.22):
            y += saw(mtof(root + iv + det), n, rng.uniform(0, 6), 10)
    env = np.exp(-t * 11) * np.minimum(1, t * 800) * (1 - np.clip((t - dur + 0.02) / 0.02, 0, 1))
    y = y * env
    # moving lowpass: crossfade 3 static filtered copies
    a, b, c = filt(y, "low", cut0), filt(y, "low", (cut0 + cut1) / 2), filt(y, "low", cut1)
    u = np.clip(t / 0.12, 0, 1); w1 = np.clip(1 - u * 2, 0, 1); w3 = np.clip(u * 2 - 1, 0, 1); w2 = 1 - w1 - w3
    return (a * w1 + b * w2 + c * w3) * 0.07

def lead_note(m, dur):
    n = int(SR * dur); t = np.arange(n) / SR
    y = saw(mtof(m), n, 0, 18) + 0.6 * saw(mtof(m + 0.14), n, 1.3, 18)
    y = filt(y, "low", 4200)
    return y * np.exp(-t * 14) * np.minimum(1, t * 900)

def growl(m, dur, amt=1.0):
    n = int(SR * dur); t = np.arange(n) / SR; f = mtof(m)
    mod = np.sin(2 * np.pi * f * 2 * t)
    car = np.sin(2 * np.pi * f * t + (3.5 + 3 * np.sin(2 * np.pi * 7 * t)) * amt * mod)
    car += 0.5 * np.sin(2 * np.pi * f * 0.5 * t)
    y = np.tanh(car * 2.4)
    return filt(y, "low", 1900) * np.minimum(1, t * 800) * (1 - np.clip((t - dur + 0.015) / 0.015, 0, 1))

def sub(m, dur):
    n = int(SR * dur); t = np.arange(n) / SR; f = mtof(m)
    y = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    return np.tanh(y * 1.5) * np.minimum(1, t * 600) * (1 - np.clip((t - dur + 0.01) / 0.01, 0, 1))

def reverb(x, wet=0.18, tail=0.9):
    n = int(SR * tail); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 5.5); ir = filt(ir, "high", 400) * 0.02
    return x + wet * fftconvolve(x, ir)[: len(x)] * 8

KIK = kick(); KIK_SOFT = kick(2.0)
drums = np.zeros((2, N)); bass = np.zeros((2, N)); mus = np.zeros((2, N)); fx = np.zeros((2, N))
kick_times = []

# ---------------------------------------------------------------- 0-4 : riser, heartbeat, hats, snare roll, gap
put(fx, riser(bt(3.75), 160, 3600), 0, 0.55)
put(drums, KIK_SOFT, bt(0), 0.35); put(drums, KIK_SOFT, bt(2), 0.5)
for b in np.arange(2.0, 3.75, 0.25): put(drums, hat(), bt(b), 0.45 + 0.1 * (b - 2), pan=0.3)
for b in (1.0, 3.0): put(drums, KIK_SOFT, bt(b), 0.55)
for j, b in enumerate(np.arange(3.0, 3.75, 0.125)): put(drums, snare(), bt(b), 0.35 + 0.08 * j)
for b in (0.0,): put(fx, impact(1.2) * 0.35, bt(b), 0.7)

# ---------------------------------------------------------------- 4-31.5 : the drop
ROOT = 30  # F#1 midi (46 Hz)
END = 31.5
for b in np.arange(4, END, 1.0):
    put(drums, KIK, bt(b), 1.0); kick_times.append(bt(b))
for b in np.arange(4, END, 1.0):                          # offbeat open hat + 16th hats
    put(drums, hat(True), bt(b + 0.5), 0.55, pan=-0.25)
    for s in (0.25, 0.75): put(drums, hat(), bt(b + s), 0.4, pan=0.3)
for b in np.arange(5, END, 2.0): put(drums, clap(), bt(b), 0.85)       # clap on 2 and 4
for b in np.arange(4, END, 4.0): put(drums, snare(), bt(b + 3.5), 0.45)  # fill ghost

# galloping bass: 3 notes between kicks, sidechained later. Pitch pattern per beat.
PAT = [0, 0, 0, 12, 0, 0, 3, 0]
for k, b in enumerate(np.arange(4, END, 0.25)):
    if (k % 4) == 0: continue                      # leave room for the kick
    i = int(round((b - 4) / 0.25)); step = PAT[i % 8]
    sec = b >= 16
    note = ROOT + step
    if sec: put(bass, growl(note + 12, 0.095, 1.0) * 0.85, bt(b), 0.9)
    else: put(bass, np.tanh(saw(mtof(note + 12), int(SR * 0.095), 0, 16) * 2.2) * 0.45 * np.minimum(1, np.arange(int(SR * 0.095)) / 300), bt(b), 0.9)
ROOTS = [0, 0, -4, -2]                              # i, i, VI, VII every 4 beats from the drop
for b in np.arange(4, END, 1.0):                   # sub under every beat, ducked by the kick later
    put(bass, sub(ROOT + ROOTS[int(((b - 4) // 4) % 4)], 0.38), bt(b), 0.75)

# chord stabs, 3-3-2 over the bar (eighths 0,3,6)
for bar in range(7):
    b0 = 4 + bar * 4
    if b0 >= END: break
    r = ROOTS[bar % 4]
    for e in (0, 3, 6):
        bb = b0 + e * 0.5
        if bb < END: put(mus, stab(54 + r), bt(bb), 1.0, pan=0.0)

# arp lead: from beat 8, 16th notes, two octaves up, widening
ARP = [0, 3, 7, 12, 7, 3, 10, 7]
for k, b in enumerate(np.arange(8, END, 0.25)):
    if b >= 24 and b < 28 and (k % 2): continue
    r = ROOTS[int(((b - 4) // 4) % 4)]
    put(mus, lead_note(66 + r + ARP[k % 8] + (12 if b >= 28 else 0), 0.11), bt(b), 0.33, pan=0.35 if k % 2 else -0.35)

# ---------------------------------------------------------------- impacts and transitions
put(fx, impact(), bt(4), 1.0)
put(fx, impact(1.2), bt(16), 0.7); put(fx, riser(bt(2), 300, 3000), bt(14), 0.6)
put(fx, riser(bt(1), 600, 4000), bt(15), 0.5)
for b in (8, 12): put(fx, impact(0.9), bt(b), 0.4)
put(fx, riser(bt(3.5), 220, 3600), bt(20), 0.5)
for b in np.arange(22.5, 24.0, 0.125): put(drums, snare(), bt(b), 0.4 + 0.5 * (b - 22.5) / 1.5)
for j, f in enumerate((120, 95, 80)): put(drums, tom(f), bt(24 + j), 0.8)       # GENERATE / HIDE / SUBMIT
put(fx, impact(1.4), bt(27), 0.9)                                                   # SAFE.
put(fx, riser(bt(1), 400, 3800), bt(30), 0.5)
put(fx, impact(2.0), bt(31.5), 1.1)
put(drums, KIK, bt(31.5), 1.0)

# the quiet before the drop: cut everything for 0.1 beat (b3.75 -> b4) to make the slam hit harder
gate = np.ones(N); gate[int(bt(3.75) * SR): int(bt(4) * SR)] = 0.0
gate[int(bt(15.75) * SR): int(bt(16) * SR)] = 0.25
drums *= gate; bass *= gate; mus *= gate
fx[:, int(bt(3.75) * SR): int(bt(4) * SR)] *= 0.0

# kick sidechain on bass + music, and a general pump
duck = np.ones(N)
env = np.exp(-np.arange(int(SR * 0.28)) / SR * 9)
for kt in kick_times + [bt(31.5)]:
    i = int(kt * SR); m = min(len(env), N - i)
    duck[i:i + m] = np.minimum(duck[i:i + m], 0.12 + 0.88 * (1 - env[:m]) ** 1.2)
bass *= duck; mus *= (0.35 + 0.65 * duck)
# no beat after the last hit: bass/arp stop
stop = int(bt(31.5) * SR); bass[:, stop:] *= 0; mus[:, stop:] *= 0

mus = np.stack([reverb(mus[0], 0.25), reverb(mus[1], 0.25)])
drums_b = drums.copy()
mix = drums * 0.95 + bass * 1.15 + mus * 0.9 + fx * 0.8

# sub weight: extra clean 46 Hz layer under kicks, tanh glue, then limit
subl = np.zeros(N)
for kt in kick_times + [bt(31.5)]:
    i = int(kt * SR); n = int(SR * 0.3); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * 46.25 * t) * np.exp(-t * 6) * np.minimum(1, t * 400)
    m = min(n, N - i); subl[i:i + m] += s[:m] * 0.5
mix += subl[None, :]
mix = np.tanh(mix * 1.15) / np.tanh(1.15)
mix = filt(mix, "high", 22, 2)
fade = np.ones(N); fade[-int(SR * 0.06):] = np.linspace(1, 0, int(SR * 0.06)); mix *= fade
mix *= 0.93 / np.abs(mix).max()
out = (mix.T * 32767).astype(np.int16)
wavfile.write("glass_promo_score.wav", SR, out)
rms = np.sqrt((mix ** 2).mean()); print("peak", np.abs(mix).max().round(3), "rms dBFS", round(20 * np.log10(rms), 1), "dur", N / SR)
