"""Woodland Chess score: hype trance / techno, synthesised in NumPy. 140 BPM, D minor (i, VI, III, VII).
Run: python wc_score.py -> score.wav (stereo 44.1k), kicks.npy (kick times for the picture), bands.npy"""
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
BPM = 140
SPB = 60.0 / BPM
S16 = SPB / 4
TOTAL = 130                      # beats
DUR = TOTAL * SPB
N = int(DUR * SR)
rng = np.random.default_rng(7)
L = np.zeros(N, np.float32); R = np.zeros(N, np.float32)
SEND = np.zeros(N, np.float32)
mid = lambda m: 440.0 * 2 ** ((m - 69) / 12)
bt = lambda b: int(round(b * SPB * SR))


def add(buf, i, sig, g=1.0):
    if i >= len(buf) or i + len(sig) <= 0:
        return
    a = max(0, -i); e = min(len(sig), len(buf) - i)
    buf[i + a:i + e] += (np.asarray(sig[a:e]) * g).astype(np.float32)


def put(i, sig, g=1.0, pan=0.0, send=0.0):
    pl = np.cos((pan + 1) * np.pi / 4); pr = np.sin((pan + 1) * np.pi / 4)
    add(L, i, sig, g * pl); add(R, i, sig, g * pr)
    if send:
        add(SEND, i, sig, g * send)


def blep_saw(f, n, ph0=0.0):
    dt = f / SR
    ph = (ph0 + np.cumsum(np.full(n, dt))) % 1.0
    y = 2 * ph - 1
    t = ph / dt
    m1 = ph < dt
    y[m1] -= (2 * t[m1] - t[m1] ** 2 - 1)
    t2 = (ph - 1) / dt
    m2 = ph > 1 - dt
    y[m2] -= (t2[m2] ** 2 + 2 * t2[m2] + 1)
    return y


_lp = {}
def lowpass(x, fc, order=2):
    k = (int(fc), order)
    if k not in _lp:
        _lp[k] = signal.butter(order, fc / (SR / 2), 'low')
    b, a = _lp[k]
    return signal.lfilter(b, a, x)


def adsr(n, a, d, s, r):
    t = np.arange(n) / SR
    env = np.where(t < a, t / max(a, 1e-4), 1 - (1 - s) * np.minimum((t - a) / max(d, 1e-4), 1))
    rel = int(r * SR)
    if 0 < rel < n:
        env[-rel:] *= np.linspace(1, 0, rel)
    return env


noise = rng.standard_normal(N + SR * 4).astype(np.float32)
bh, ah = signal.butter(2, 7000 / (SR / 2), 'high'); HN = signal.lfilter(bh, ah, noise).astype(np.float32)
bb, ab = signal.butter(2, [1200 / (SR / 2), 4500 / (SR / 2)], 'band'); BN = signal.lfilter(bb, ab, noise).astype(np.float32)

# ---------- drums
KICKS = []
def kick_sig():
    n = int(0.42 * SR); t = np.arange(n) / SR
    f = 48 + 130 * np.exp(-t * 34)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    click = HN[:n] * np.exp(-t * 300) * 0.22
    return np.tanh(1.5 * (body + click)) * 0.8
KSIG = kick_sig()

def kick(b, v=1.0):
    put(bt(b), KSIG * v, 1.0); KICKS.append(b)

def hat(b, v=0.3, open_=False):
    n = int((0.16 if open_ else 0.045) * SR); t = np.arange(n) / SR
    i = bt(b); s = HN[i:i + n]
    put(i, s * np.exp(-t * (28 if open_ else 95)), v, pan=0.15 if open_ else -0.1)

def clap(b, v=0.5):
    n = int(0.28 * SR); t = np.arange(n) / SR
    s = np.zeros(n)
    for off in (0, .011, .022):
        k = int(off * SR); s[k:] += BN[500 + k:500 + n] * np.exp(-(t[k:] - off) * 130) * 0.5
    s += BN[9000:9000 + n] * np.exp(-t * 22) * 0.45
    put(bt(b), s, v, send=0.5)

def snare_hit(b, v, pitch=190):
    n = int(0.13 * SR); t = np.arange(n) / SR
    s = BN[3000:3000 + n] * np.exp(-t * 38) * 0.8 + np.sin(2 * np.pi * pitch * t) * np.exp(-t * 28) * 0.5
    put(bt(b), s, v, send=0.25)

def riser(b0, b1, g=0.5):
    i = bt(b0); n = bt(b1) - i; x = np.linspace(0, 1, n)
    f = 300 * (14 ** x)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5 + np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR) * 0.25
    nz = HN[2000:2000 + n] * 0.7 + BN[7000:7000 + n] * 0.4
    put(i, (tone * 0.5 + nz) * (x ** 2.2), g, send=0.3)

def impact(b, g=0.9, crash=True):
    n = int(2.2 * SR); t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * (38 + 70 * np.exp(-t * 6)) * t) * np.exp(-t * 2.2)
    cr = HN[11000:11000 + n] * np.exp(-t * 1.7) * (0.55 if crash else 0.0)
    put(bt(b), boom * 0.9 + cr, g, send=0.5)

def sweep_down(b0, b1, g=0.3):
    i = bt(b0); n = bt(b1) - i; x = np.linspace(1, 0, n)
    put(i, (HN[5000:5000 + n] * 0.6 + BN[800:800 + n] * 0.5) * x ** 1.5, g, send=0.4)

# ---------- melodic
CH = [[50, 53, 57], [46, 50, 53], [53, 57, 60], [48, 52, 55]]
ROOT = [38, 34, 41, 36]

def bass_note(b, root, g=0.6, octave=0):
    m = root + 12 * octave; f = mid(m); n = int(S16 * SR * 0.95)
    x = blep_saw(f, n) * 0.6 + np.sin(2 * np.pi * f * np.arange(n) / SR)
    x = lowpass(x, 950 if octave == 0 else 1600)
    x *= np.exp(-np.arange(n) / SR * 14) * 0.7 + 0.3 * adsr(n, .002, .05, .6, .02)
    put(bt(b), x, g)

def pluck(m, g=0.3, fc=5000, dur16=1.6):
    f = mid(m); n = int(S16 * dur16 * SR); t = np.arange(n) / SR
    x = blep_saw(f, n) * 0.6 + blep_saw(f * 1.004, n, 0.3) * 0.4
    return lowpass(x, fc) * np.exp(-t * 17) * g

def supersaw(m, dur_b, g=0.2, fc=7500, att=0.01, rel=0.12, dets=(-21, -12, -5, 0, 5, 12, 21)):
    f0 = mid(m); n = int(dur_b * SPB * SR); x = np.zeros(n)
    for d in dets:
        x += blep_saw(f0 * 2 ** (d / 1200), n, rng.random())
    x = lowpass(x / len(dets), fc)
    return x * adsr(n, att, 0.1, 0.85, rel) * g

def pad_chord(b, ch, g=0.12):
    for m in ch:
        x = supersaw(m + 12, 4.3, g=g, fc=1800, att=0.5, rel=0.4, dets=(-14, -6, 0, 7, 15))
        put(bt(b), x, 1.0, pan=rng.uniform(-.5, .5), send=0.25)

# ---------- arrangement
def on(b, ranges): return any(a <= b < e for a, e in ranges)
KICK = [(8, 48), (64, 128)]
BASS = [(16, 48), (64, 108), (112, 128)]
HATC = [(8, 48), (56, 64), (64, 128)]
HATO = [(16, 48), (64, 128)]
CLAP = [(16, 48), (64, 128)]
ARP = [(0, 128)]

for b in range(TOTAL):
    if on(b, KICK):
        kick(b, 1.0 if b >= 16 else 0.8)
kick(128, 1.0)
for s in range(TOTAL * 4):
    b = s / 4; bar = int(b // 4) % 4
    if on(int(b), BASS) and s % 4 != 0:
        slot = s % 4
        bass_note(b, ROOT[bar], 0.42 if slot != 3 else 0.34, octave=1 if slot == 3 else 0)
for s in range(TOTAL * 4):
    b = s / 4
    if on(int(b), HATC) and s % 4 != 2:
        hat(b, 0.3 if s % 2 else 0.18)
    if on(int(b), HATO) and s % 4 == 2:
        hat(b, 0.6, True)
for b in range(TOTAL):
    if on(b, CLAP) and b % 2 == 1:
        clap(b, 0.9)
    if 108 <= b < 120:
        clap(b + 0.5, 0.25)

def roll(b0, b1, v0=0.2, v1=0.8):
    s = b0
    while s < b1:
        x = (s - b0) / (b1 - b0); step = 0.5 if x < 0.4 else (0.25 if x < 0.8 else 0.125)
        snare_hit(s, v0 + (v1 - v0) * x, 190 + 260 * x); s += step
roll(12, 16, 0.2, 0.9); roll(56, 64, 0.15, 1.0); roll(116, 120, 0.2, 0.9); roll(104, 108, 0.15, 0.7)
riser(4, 16, 0.5); riser(52, 64, 0.6); riser(100, 108, 0.4); riser(114, 120, 0.4)
for b in (16, 64, 88, 120, 128):
    impact(b, 0.95 if b in (16, 64, 128) else 0.7)
impact(24, 0.35, False); impact(48, 0.5); impact(108, 0.5, False)
sweep_down(48, 52, 0.25); sweep_down(88, 92, 0.2)

# arp plucks with ping-pong delay
ARPB = np.zeros(N, np.float32)
PAT = [0, 1, 2, 3, 2, 1, 3, 2, 0, 1, 2, 3, 1, 2, 3, 2]
for s in range(TOTAL * 4):
    b = s / 4; bi = int(b)
    bar = bi // 4 % 4; ch = CH[bar]
    tones = [ch[0] + 24, ch[1] + 24, ch[2] + 24, ch[0] + 36]
    fc = 1800 + 4200 * min(1, b / 24) if b < 48 else (3200 if b < 64 else 6200)
    g = 0.22 if b < 16 else (0.2 if b < 64 else 0.3)
    add(ARPB, bt(b), pluck(tones[PAT[s % 16]], g, fc))
dry = ARPB.copy()
put(0, dry, 2.6, send=0.18)
for k in range(1, 6):
    sh = k * 3 * int(S16 * SR)
    sig = np.roll(dry, sh); sig[:sh] = 0
    put(0, sig, 2.2 * 0.5 ** k, pan=0.7 if k % 2 else -0.7, send=0.2)

for bar_i in range(TOTAL // 4 + 1):
    b = bar_i * 4
    if b < TOTAL:
        pad_chord(b, CH[bar_i % 4], 0.22 if b < 16 else 0.28)

PH = [[(0, 81, 1.5), (1.5, 86, .5), (2, 84, 1), (3, 81, 1)], [(4, 82, 1.5), (5.5, 86, .5), (6, 84, 1), (7, 82, 1)],
      [(8, 81, 1.5), (9.5, 84, .5), (10, 89, 1), (11, 88, 1)], [(12, 84, 1.5), (13.5, 88, .5), (14, 86, 1), (15, 84, 1)]]
LEADB = np.zeros(N, np.float32)
def lead_phrase(b0, g, up=False):
    for bar in PH:
        for (o, m, d) in bar:
            if b0 + o >= 128:
                continue
            add(LEADB, bt(b0 + o), supersaw(m + (12 if up else 0), d * 0.98, g=g, fc=8500))
b = 24
while b < 48:
    lead_phrase(b, 0.16); b += 16
b = 64
while b < 128:
    lead_phrase(b, 0.2, up=(b >= 88)); b += 16
put(0, LEADB, 3.0, send=0.35)
for bar in PH:
    for (o, m, d) in bar:
        if 48 + o < 60:
            put(bt(48 + o), pluck(m, 0.35, 3500, 4.5), 2.5, pan=0.2, send=0.7)

# ---------- sidechain
duck = np.ones(N, np.float32)
for kb in KICKS:
    i = bt(kb); n = int(0.30 * SR); x = np.arange(n) / SR
    c = 1 - 0.75 * (1 - np.clip(x / 0.17, 0, 1) ** 1.6)
    end = min(N, i + n); duck[i:end] = np.minimum(duck[i:end], c[:end - i])
KB = np.zeros(N, np.float32)
for kb in KICKS:
    add(KB, bt(kb), KSIG, 1.0)
Lm = (L - KB) * duck + KB; Rm = (R - KB) * duck + KB

irn = int(1.9 * SR); ti = np.arange(irn) / SR
irl = rng.standard_normal(irn) * np.exp(-ti / 0.5); irr = rng.standard_normal(irn) * np.exp(-ti / 0.5)
bhp, ahp = signal.butter(1, 300 / (SR / 2), 'high')
irl = lowpass(signal.lfilter(bhp, ahp, irl), 7000); irr = lowpass(signal.lfilter(bhp, ahp, irr), 7000)
sendd = SEND * duck ** 0.5
Lm += signal.fftconvolve(sendd, irl / 120)[:N].astype(np.float32) * 0.55
Rm += signal.fftconvolve(sendd, irr / 120)[:N].astype(np.float32) * 0.55

mask = np.ones(N, np.float32)
for g0 in (15.5, 63.5):
    a, e = bt(g0), bt(g0 + 0.5)
    mask[a:a + 300] = np.linspace(1, 0.04, 300); mask[a + 300:e] = 0.04
fade = int(1.4 * SR); mask[-fade:] *= np.linspace(1, 0, fade) ** 1.5
Lm *= mask; Rm *= mask
bloom = np.clip(np.arange(N) / (4 * SPB * SR), 0, 1) ** 0.7 * 0.3 + 0.7
Lm *= bloom; Rm *= bloom

bhp2, ahp2 = signal.butter(2, 28 / (SR / 2), 'high')
Lm = signal.lfilter(bhp2, ahp2, Lm); Rm = signal.lfilter(bhp2, ahp2, Rm)
pk = max(np.abs(Lm).max(), np.abs(Rm).max())
g = 1.9 / pk
Lm = np.tanh(Lm * g * 1.15) / np.tanh(1.15); Rm = np.tanh(Rm * g * 1.15) / np.tanh(1.15)
out = np.stack([Lm, Rm], 1); out *= 0.93 / np.abs(out).max()
wavfile.write("score.wav", SR, (out * 32767).astype(np.int16))

mono = out.mean(1); FPS = 30; nf = int(DUR * FPS); hop = SR // FPS
lo_b, lo_a = signal.butter(3, 140 / (SR / 2), 'low'); hi_b, hi_a = signal.butter(3, 4500 / (SR / 2), 'high')
lo = signal.lfilter(lo_b, lo_a, mono); hi = signal.lfilter(hi_b, hi_a, mono)
def frames(x): return np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(nf)])
nzf = lambda v: np.clip(v / np.percentile(v, 98), 0, 1.3)
np.save("bands.npy", np.stack([nzf(frames(lo)), nzf(frames(hi)), nzf(frames(mono))], 1).astype(np.float32))
np.save("kicks.npy", np.array(KICKS, np.float32))
print("dur", DUR, "frames", nf, "kicks", len(KICKS), "peak", np.abs(out).max(), "rms", np.sqrt((out ** 2).mean()))
