"""AURUM MAZE - 'Gold Rush Protocol'. High-energy psy-trance / techno / chip-gaming track, synthesised from scratch.

150 BPM, F minor, 28 bars + final hit + tail = 46.000 s.  44100 Hz:  1 beat = 17640 samples = 12 video frames @30fps,
1 sixteenth = 3 frames, 1 bar = 48 frames.  Everything that happens in the audio is also written to assets/sync.npz
(kick / snare / hat / bass / lead / arp onsets + band energies per frame) so the picture is cut to the real hits.

Arrangement (bars, 1-based):
  1-4   TEASER   coin blip, chip arp, kick (muffled -> full), rolling bass + acid enter
  5-8   BUILD    snare roll quarter->8th->16th->32nd, riser, rising arp, 1/8-bar total silence before the drop
  9-16  DROP 1   kick, rolling psy-bass, supersaw hook, hats, clap, acid from bar 13
  17-20 BREAK    pads, half-time hook, chip arp, riser, kick roll, silence gap
  21-27 DROP 2   everything + octave hook + offbeat stabs + 16th chip arp
  28    FINAL BUILD  -> bar 29 downbeat: final chord hit, tail
"""
import numpy as np
from scipy.signal import sosfilt, butter, fftconvolve
import wave
from pathlib import Path

SR = 44100
BPM = 150
BEAT = SR * 60 // BPM          # 17640
S16 = BEAT // 4                # 4410
BAR = BEAT * 4                 # 70560
NB = 28
TAIL = int(1.2 * SR)
N = NB * BAR + TAIL            # 2_028_600  (= 46.0 s)
FPS = 30
SPF = SR // FPS                # 1470 samples per frame
NF = N // SPF                  # 1380
rng = np.random.default_rng(7)


def mtof(m):
    return 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)


def t_of(bar, step=0):
    """sample index of bar (1-based) + 16th step."""
    return (bar - 1) * BAR + step * S16


# ------------------------------------------------------------------ DSP helpers
def blep_saw(phase, dt):
    y = 2 * phase - 1
    m1 = phase < dt
    x = phase[m1] / dt[m1]
    y[m1] -= (x + x - x * x - 1)
    m2 = phase > 1 - dt
    x = (phase[m2] - 1) / dt[m2]
    y[m2] -= (x * x + x + x + 1)
    return y


def osc_saw(freq, ph0=0.0):
    dt = np.clip(freq / SR, 1e-6, 0.45)
    ph = (ph0 + np.cumsum(dt)) % 1.0
    return blep_saw(ph, dt)


def osc_pulse(freq, width):
    dt = np.clip(freq / SR, 1e-6, 0.45)
    ph = np.cumsum(dt) % 1.0
    a = blep_saw(ph.copy(), dt)
    b = blep_saw((ph + width) % 1.0, dt)
    return (a - b) * .7


def osc_sine(freq):
    return np.sin(2 * np.pi * np.cumsum(freq / SR))


def tv_lp(x, fc, q=.8, chunk=64):
    """time-varying resonant low-pass (RBJ biquad, state carried across chunks)."""
    out = np.empty_like(x)
    zi = np.zeros((1, 2))
    for i in range(0, len(x), chunk):
        f = min(max(float(fc[i]), 25.0), SR * .45)
        w = 2 * np.pi * f / SR
        al = np.sin(w) / (2 * q)
        c = np.cos(w)
        a0 = 1 + al
        sos = np.array([[(1 - c) / 2 / a0, (1 - c) / a0, (1 - c) / 2 / a0, 1.0, -2 * c / a0, (1 - al) / a0]])
        out[i:i + chunk], zi = sosfilt(sos, x[i:i + chunk], zi=zi)
    return out


def tv_hp(x, fc, chunk=128):
    out = np.empty_like(x)
    zi = np.zeros((1, 2))
    for i in range(0, len(x), chunk):
        f = min(max(float(fc[i]), 20.0), SR * .45)
        w = 2 * np.pi * f / SR
        al = np.sin(w) / (2 * .707)
        c = np.cos(w)
        a0 = 1 + al
        sos = np.array([[(1 + c) / 2 / a0, -(1 + c) / a0, (1 + c) / 2 / a0, 1.0, -2 * c / a0, (1 - al) / a0]])
        out[i:i + chunk], zi = sosfilt(sos, x[i:i + chunk], zi=zi)
    return out


def lp(x, f, order=2):
    return sosfilt(butter(order, f / (SR / 2), 'low', output='sos'), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f / (SR / 2), 'high', output='sos'), x)


def bp(x, f0, f1, order=2):
    return sosfilt(butter(order, [f0 / (SR / 2), f1 / (SR / 2)], 'band', output='sos'), x)


def auto(points, n=N):
    """piece-wise linear automation from [(bar_float, value), ...] where bar_float is 1-based bars."""
    xs = [(b - 1) * BAR for b, _ in points]
    ys = [v for _, v in points]
    return np.interp(np.arange(n), xs, ys)


def sidechain(kicks, depth=.75, tau=.16):
    g = np.ones(N)
    L = int(.5 * SR)
    t = np.arange(L) / SR
    shape = 1 - depth * np.minimum(t / .002, 1) * np.exp(-t / tau)
    for k in kicks:
        e = min(N, k + L)
        g[k:e] = np.minimum(g[k:e], shape[:e - k])
    return g


def place(buf, sig, start, gain=1.0, pan=0.0):
    """add mono sig into stereo buf (2,N) at start with constant-power pan (-1..1)."""
    if start >= N:
        return
    e = min(N, start + len(sig))
    s = sig[:e - start] * gain
    a = (pan + 1) * np.pi / 4
    buf[0, start:e] += s * np.cos(a)
    buf[1, start:e] += s * np.sin(a)


# ------------------------------------------------------------------ musical data
CHORD_ROOT = [41, 37, 44, 39]                       # F2 Db2 Ab2 Eb2   (Fm Db Ab Eb)
CHORD_PAD = [[65, 68, 72], [61, 65, 68], [68, 72, 75], [63, 67, 70]]
HOOK_OFFS = [0, 3, 6, 8, 11, 14]
HOOK = [[72, 68, 72, 77, 75, 72], [68, 65, 68, 73, 72, 68], [75, 72, 75, 80, 79, 75], [70, 67, 70, 75, 73, 70]]
ACID_OFF = [0, 0, 12, 0, 3, 0, 12, 10, 0, 0, 12, 0, 7, 0, 15, 12]
ARP_SHAPE = [0, 1, 2, 3, 4, 5, 4, 3, 2, 1, 0, 1, 2, 3, 4, 5]


def ci(bar):
    return (bar - 1) % 4


BUILDS = (5, 6, 7, 8)
GAPS = {8: 14, 20: 14}     # bar -> step at which everything cuts (silence until next bar)
DROP1, BREAK, DROP2 = range(9, 17), range(17, 21), range(21, 28)
KICK_FULL = set(range(2, 8)) | set(range(9, 17)) | {20} | set(range(21, 28)) | {28}
BASS_BARS = set(range(3, 7)) | set(DROP1) | set(DROP2) | {28}
HAT_BARS = set(range(2, 17)) | {20} | set(DROP2) | {28}


def active_until(bar):
    return t_of(bar, GAPS[bar]) if bar in GAPS else None


# ------------------------------------------------------------------ build the tracks
def main():
    out_dir = Path(__file__).parent
    drums = np.zeros((2, N)); bass_b = np.zeros(N); acid_b = np.zeros(N); lead_b = np.zeros(N)
    arp_b = np.zeros(N); pad_b = np.zeros(N); fx = np.zeros((2, N)); sub_b = np.zeros(N)
    kick_times, snare_times, hat_times, clap_times = [], [], [], []
    bass_notes, lead_notes, arp_notes, acid_notes = [], [], [], []
    gaps = []

    # ---------- kick sample
    L = int(.55 * SR); t = np.arange(L) / SR
    fk = 43.65 + 130 * np.exp(-t / .030) + 380 * np.exp(-t / .004)
    kick = np.sin(2 * np.pi * np.cumsum(fk) / SR) * np.exp(-t / .21)
    kick += np.tanh(3 * np.sin(2 * np.pi * np.cumsum(fk) / SR)) * np.exp(-t / .06) * .35
    click = hp(rng.standard_normal(L), 3000) * np.exp(-t / .0025) * .22
    kick = np.tanh((kick + click) * 1.6) * .95
    kick_muf = lp(kick, 260)

    # ---------- noise sources
    wn = rng.standard_normal(N + SR)
    hat_c = hp(wn, 7500)[:N + SR]
    hat_c /= np.abs(hat_c).max()
    shk = bp(wn, 5000, 11000)[:N + SR]
    shk /= np.abs(shk).max()

    def hat(start, open_=False, vel=1.0, pan=0.0):
        L = int((.22 if open_ else .045) * SR); t = np.arange(L) / SR
        env = np.exp(-t / (.07 if open_ else .012)) * np.minimum(t / .0006, 1)
        place(drums, hat_c[start % (N - L):][:L] * env, start, .36 * vel, pan)
        hat_times.append((start, vel, open_))

    def clap(start, vel=1.0):
        L = int(.30 * SR); t = np.arange(L) / SR
        n = bp(rng.standard_normal(L), 900, 3500)
        env = np.zeros(L)
        for o in (0, .011, .023):
            m = t >= o
            env[m] += np.exp(-(t[m] - o) / .004) * .7
        env += np.exp(-t / .09) * .35 * (t > .03)
        s = n * env
        place(drums, s, start, .75 * vel)
        place(fx, s, start, .35 * vel)
        clap_times.append((start, vel))

    def snare(start, vel=1.0, pitch=190):
        L = int(.22 * SR); t = np.arange(L) / SR
        n = bp(rng.standard_normal(L), 1800, 9000) * np.exp(-t / .07)
        tone = np.sin(2 * np.pi * np.cumsum(pitch + 90 * np.exp(-t / .02)) / SR) * np.exp(-t / .05)
        s = (n * .8 + tone * .6) * np.minimum(t / .0005, 1)
        place(drums, s, start, .8 * vel)
        place(fx, s, start, .18 * vel)
        snare_times.append((start, vel))

    # ---------- coin blip at frame 0 (gaming)
    for i, (m, d) in enumerate([(83, .07), (88, .35)]):
        st = int(i * .07 * SR)
        Lc = int(d * SR); tt = np.arange(Lc) / SR
        s = osc_pulse(np.full(Lc, float(mtof(m))), .5) * np.exp(-tt / (.05 if i == 0 else .16)) * np.minimum(tt / .001, 1)
        place(fx, s, st, .42)
        place(fx, s, st + int(.09 * SR), .16)

    # ---------- drums, bar by bar
    for bar in range(1, NB + 1):
        gap = GAPS.get(bar)
        for beat in range(4):
            st = t_of(bar, beat * 4)
            if gap is not None and beat * 4 >= gap:
                continue
            kk = None
            if bar == 1:
                kk = kick_muf if beat in (0, 2) else None
                if beat == 3:
                    kk = kick_muf
            elif bar in KICK_FULL:
                kk = kick
            if bar == 20 and beat < 2:
                kk = None
            if kk is not None:
                place(drums, kk, st, 1.0 if kk is kick else .55)
                kick_times.append(st)
        if bar == 20:      # 16th kick roll in second half of bar 20
            for s16 in range(8, 14):
                st = t_of(bar, s16)
                place(drums, kick, st, .6 + .05 * (s16 - 8))
                kick_times.append(st) if s16 % 4 else None
        # hats
        if bar in HAT_BARS:
            for s16 in range(16):
                if gap is not None and s16 >= gap:
                    break
                st = t_of(bar, s16)
                if s16 % 4 == 2:
                    hat(st, True, 1.0)
                elif bar >= 3 and (bar >= 9 or s16 % 2 == 1 or bar >= 5):
                    if s16 % 4 != 0:
                        hat(st, False, .55 + .3 * (s16 % 2 == 1))
        if bar == 1:
            for b in range(4):
                hat(t_of(bar, b * 4 + 2), False, .8)
        # clap on 2 & 4
        if bar in set(range(3, 5)) | set(DROP1) | set(DROP2):
            for b in (1, 3):
                clap(t_of(bar, b * 4))
        # snare rolls / fills
        if bar in BUILDS or bar == 20 or bar == 28 or bar == 4 or bar == 16:
            steps = []
            if bar == 5:
                steps = [(s, .45 + s * .015) for s in (0, 4, 8, 12)]
            elif bar == 6:
                steps = [(s, .5 + s * .02) for s in range(0, 16, 2)]
            elif bar == 7:
                steps = [(s, .55 + s * .025) for s in range(16)]
            elif bar == 8:
                steps = [(s, .65 + s * .03) for s in range(8)] + [(8 + k * .5, .9 + k * .012) for k in range(12)]
            elif bar == 20:
                steps = [(s, .6 + s * .02) for s in range(0, 16, 2)][4:] + [(s, .8) for s in (12, 13)]
                steps = [(s, .65 + s * .02) for s in range(8, 14)]
            elif bar == 28:
                steps = [(s, .55 + s * .025) for s in range(0, 16)][:14]
            elif bar == 4:
                steps = [(s, .5 + .06 * (s - 12)) for s in (12, 13, 14, 15)]
            elif bar == 16:
                steps = [(s, .6 + .08 * (s - 12)) for s in (12, 13, 14, 15)]
            for s, v in steps:
                if gap is not None and s >= gap:
                    continue
                snare(t_of(bar, 0) + int(s * S16), min(1.0, v), pitch=190 + 6 * s)

    # ---------- riser noise + pitch riser
    def riser(b0, b1, f0=300, f1=14000, gain=.55, sine=True, cut_step=None):
        a, b = t_of(b0), t_of(b1)
        if cut_step is not None:
            b = t_of(b1 - 1, cut_step)
        n = b - a
        tt = np.linspace(0, 1, n)
        nz = rng.standard_normal(n)
        fc = f0 * (f1 / f0) ** (tt ** 1.5)
        s = tv_lp(nz, fc, .9, 128)
        s = tv_hp(s, 150 + 2200 * tt ** 2)
        env = tt ** 1.7
        place(fx, s * env * gain, a, 1.0, -.1)
        if sine:
            fr = 180 * (3200 / 180) ** (tt ** 1.2)
            sn = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env * .22
            place(fx, sn, a, 1.0, .1)
    riser(1, 3, 400, 9000, .25, False)
    riser(5, 9, 250, 16000, .95, True, cut_step=14)
    riser(17, 21, 300, 15000, .85, True, cut_step=14)
    riser(28, 29, 500, 16000, 1.0, True, cut_step=14)
    # downlifters / reverse-ish crashes into the drops
    def impact(start, big=1.0):
        Lm = int(2.2 * SR); tt = np.arange(Lm) / SR
        boom = np.sin(2 * np.pi * np.cumsum(38 + 70 * np.exp(-tt / .12)) / SR) * np.exp(-tt / .7)
        crash = hp(rng.standard_normal(Lm), 4500) * np.exp(-tt / .55) * .55
        place(fx, boom * .9 * big, start, 1.0)
        place(fx, crash * big, start, 1.0, .0)
    for b, v in [(9, 1.0), (13, .6), (17, .5), (21, 1.0), (25, .7), (29, 1.15)]:
        impact(t_of(b), v)
    # tiny cymbal reverse swells into the sections
    def swell(end, dur=1.1, g=.45):
        n = int(dur * SR); tt = np.arange(n) / SR
        s = hp(rng.standard_normal(n), 5000) * (tt / dur) ** 3
        place(fx, s * g, end - n, 1.0)
    for b in (5, 13, 17, 25):
        swell(t_of(b))

    # ---------- rolling psy bass (mono sequence, continuous arrays)
    freq = np.full(N, 50.0); amp = np.zeros(N); cut_env = np.zeros(N)
    for bar in range(3, NB + 1):
        if bar not in BASS_BARS:
            continue
        root = CHORD_ROOT[ci(bar)]
        gap = GAPS.get(bar)
        for beat in range(4):
            for k in (1, 2, 3):
                s16 = beat * 4 + k
                if gap is not None and s16 >= gap:
                    continue
                st = t_of(bar, s16)
                oct_ = 12 if (k == 3 or (k == 2 and bar % 2 == 0 and beat % 2 == 1)) else 0
                m = root + oct_
                n = int(S16 * .88)
                freq[st:st + S16] = mtof(m)
                tt = np.arange(n) / SR
                amp[st:st + n] = np.minimum(tt / .002, 1) * (.35 + .65 * np.exp(-tt / .10)) * (1.0 if oct_ == 0 else .85)
                cut_env[st:st + n] = np.exp(-tt / .06)
                bass_notes.append((st, m))
    bs = osc_saw(freq) * .8 + osc_saw(freq * 1.004, .3) * .4
    bs += osc_sine(freq) * .7
    bs *= amp
    base_cut = auto([(1, 250), (3, 300), (5, 420), (9, 520), (21, 650), (29, 700)])
    hp_b = auto([(1, 30), (5, 40), (8, 140), (8.9, 240), (9, 30)])  # thin the low-end during the build
    bass_b = tv_lp(bs, base_cut + 1900 * cut_env + 600 * auto([(1, 0), (9, 0), (13, 1), (17, 1), (21, 1), (29, 1)]), 2.2, 64)
    bass_b = tv_hp(bass_b, hp_b)
    # constant sub on kicks' off-beats is the bass already; add a long sub tone in the breakdown
    for bar in BREAK:
        a = t_of(bar); n = BAR
        tt = np.arange(n) / SR
        place(fx, np.sin(2 * np.pi * mtof(CHORD_ROOT[ci(bar)] - 12) * tt) * .55 * np.minimum(tt / .05, 1), a, 1.0)

    # ---------- acid 303
    freq = np.full(N, 100.0); amp = np.zeros(N); acc = np.zeros(N); slide_to = None
    acid_bars = [b for b in range(4, 7)] + [b for b in range(13, 17)] + list(range(17, 20)) + list(DROP2) + [28]
    for bar in acid_bars:
        root = CHORD_ROOT[ci(bar)] + 12
        gap = GAPS.get(bar)
        for s16 in range(16):
            if gap is not None and s16 >= gap:
                continue
            st = t_of(bar, s16)
            m = root + ACID_OFF[s16]
            hi = ACID_OFF[s16] >= 10
            n = int(S16 * (1.05 if s16 % 4 == 3 else .72))
            # glide: portamento from previous note over 18 ms
            g = int(.018 * SR)
            prev = freq[st - 1] if st > 0 else float(mtof(m))
            fnew = float(mtof(m))
            freq[st:st + S16] = fnew
            if prev > 60:
                freq[st:st + g] = np.geomspace(prev, fnew, g)
            tt = np.arange(n) / SR
            amp[st:st + n] = np.minimum(tt / .002, 1) * (.8 if hi else .6) * np.minimum((n - np.arange(n)) / 200, 1)
            acc[st:st + n] = np.exp(-tt / .09) * (1.4 if hi else .7)
            acid_notes.append((st, m))
    asw = osc_saw(freq) * amp
    fcA = auto([(1, 300), (4, 400), (4.99, 900), (5, 450), (8, 2600), (9, 900), (13, 1100), (17, 800), (20, 2400),
                (21, 1500), (25, 2600), (28, 3400), (29, 900)])
    fcA_l = fcA * (1 + .5 * np.sin(2 * np.pi * np.arange(N) / (BAR * 2)))        # slow LFO
    acid_b = tv_lp(asw, fcA_l * (1 + 2.6 * acc), 5.5, 32)
    acid_b = np.tanh(acid_b * 1.6) * .6
    acid_g = auto([(1, 0), (4, 0), (4.01, .75), (9, .75), (9.01, 0), (13, 0), (13.01, .6), (17, .6), (17.01, .35), (20, .35),
                   (21, .9), (29, .9)])
    acid_b = acid_b * acid_g

    # ---------- chip arpeggio (square, PWM)
    freq = np.full(N, 440.0); amp = np.zeros(N)
    arp_g_pts = [(1, .35), (2, .55), (3, .45), (5, .5), (9, .22), (17, .5), (21, .3), (29, .3)]
    arp_bars = list(range(1, 17)) + list(range(17, 29))
    for bar in arp_bars:
        gap = GAPS.get(bar)
        tones = list(CHORD_PAD[ci(bar)])
        tones = [t + 12 for t in tones] + [t + 24 for t in tones]       # two octaves up
        oct_shift = {5: 0, 6: 12, 7: 12, 8: 24}.get(bar, 0)
        for s16 in range(16):
            if gap is not None and s16 >= gap:
                continue
            if bar in DROP1 and bar < 13:     # arp rests slightly in first half of drop 1 -> more space for hook
                if s16 % 2 == 1:
                    continue
            st = t_of(bar, s16)
            m = tones[ARP_SHAPE[s16]] + oct_shift
            n = int(S16 * .62)
            freq[st:st + S16] = mtof(m)
            tt = np.arange(n) / SR
            amp[st:st + n] = np.minimum(tt / .001, 1) * np.exp(-tt / .075) * 0.95 + .0
            arp_notes.append((st, m))
    pw = .5 + .3 * np.sin(2 * np.pi * np.arange(N) / SR * .7)
    arp_b = osc_pulse(freq, pw) * amp
    arp_b = lp(arp_b, 9000)
    arp_g = auto(arp_g_pts)
    arp_b = arp_b * arp_g

    # ---------- lead hook (supersaw pluck) + pads
    freq = np.full(N, 440.0); amp = np.zeros(N)
    hook_bars = list(DROP1) + list(DROP2)
    for bar in hook_bars:
        gap = GAPS.get(bar)
        for j, s16 in enumerate(HOOK_OFFS):
            if gap is not None and s16 >= gap:
                continue
            st = t_of(bar, s16)
            m = HOOK[ci(bar)][j]
            n = int(S16 * (2.6 if j in (2, 5) else 2.2))
            freq[st:st + n] = mtof(m)
            tt = np.arange(n) / SR
            amp[st:st + n] = np.minimum(tt / .002, 1) * (.45 + .55 * np.exp(-tt / .16)) * np.minimum((n - np.arange(n)) / 400, 1)
            lead_notes.append((st, m))
    # half-time lead in breakdown: long notes on beats 1 and 3, one octave up
    for bar in BREAK:
        for j, s16 in enumerate((0, 6, 8, 14)):
            st = t_of(bar, s16)
            gap = GAPS.get(bar)
            if gap is not None and s16 >= gap:
                continue
            m = HOOK[ci(bar)][[0, 2, 3, 5][j]] + 12
            n = int(S16 * (5.5 if j in (0, 2) else 3))
            freq[st:st + n] = mtof(m)
            tt = np.arange(n) / SR
            amp[st:st + n] = np.minimum(tt / .02, 1) * (.5 + .5 * np.exp(-tt / .5)) * np.minimum((n - np.arange(n)) / 1500, 1)
            lead_notes.append((st, m))
    ld = sum(osc_saw(freq * 2 ** (c / 1200), ph) for c, ph in zip((-14, -7, 0, 7, 14), (0, .21, .47, .66, .83))) / 5
    ld2 = sum(osc_saw(freq * 2 * 2 ** (c / 1200), ph) for c, ph in zip((-8, 0, 8), (.1, .5, .9))) / 3    # octave up
    onset_env = np.zeros(N)
    ld = ld + ld2 * auto([(1, 0), (9, .15), (21, .45), (29, .45)])
    lead_b = ld * amp
    lead_b = tv_lp(lead_b, 3200 + 4500 * amp, .9, 128)
    lead_b = hp(lead_b, 200)
    lead_b *= .9

    # final chord stab + pad
    pad_sig = np.zeros(N)
    pad_amp = np.zeros(N)
    for bar in range(1, NB + 2):
        cc = CHORD_PAD[ci(bar)]
        st = t_of(bar)
        n = min(BAR, N - st)
        if n <= 0:
            continue
        pad_amp_bar = 0.0
        if bar in BREAK:
            pad_amp_bar = 1.0
        elif bar in BUILDS:
            pad_amp_bar = .5 + .15 * (bar - 5)
        elif bar in DROP1 or bar in DROP2:
            pad_amp_bar = .32
        elif bar in (3, 4):
            pad_amp_bar = .3
        elif bar == 28:
            pad_amp_bar = .8
        if bar == 29:
            pad_amp_bar = 1.3
        if pad_amp_bar <= 0:
            continue
        for m in cc + [cc[0] - 12]:
            f0 = float(mtof(m))
            for c, ph in zip((-13, -5, 4, 12), (0, .3, .6, .85)):
                tt = np.arange(n) / SR
                env = np.minimum(tt / .12, 1) * pad_amp_bar
                if bar == 29:
                    env = np.minimum(tt / .004, 1) * np.exp(-tt / 1.3) * pad_amp_bar
                pad_sig[st:st + n] += osc_saw(np.full(n, f0 * 2 ** (c / 1200)), ph) * env / 12
    pad_b = tv_lp(pad_sig, auto([(1, 900), (3, 1400), (5, 800), (8.9, 6500), (9, 2200), (17, 1200), (20.9, 8000), (21, 2600), (28, 2000), (29, 7000)]), .8, 256)

    # ---------- stereo placement
    def stereo_from_mono(x, width_ms=14, pan_lfo=0.0, lfo_rate=.25):
        d = int(width_ms * SR / 1000)
        L_ = x.copy(); R_ = np.concatenate([np.zeros(d), x[:-d]])
        if pan_lfo:
            lfo = np.sin(2 * np.pi * lfo_rate * np.arange(N) / SR)
            g = (lfo * pan_lfo)
            L_ = L_ * (1 - g) / (1 + 0.0); R_ = R_ * (1 + g)
        return np.stack([L_, R_]) * .5 + .5 * np.stack([x, x])

    # sidechain: pump the melodic stuff on every kick
    kicks = sorted(set(kick_times))
    sc = sidechain([k for k in kicks], .78, .17)
    sc_light = 1 - (1 - sc) * .55

    mix = np.zeros((2, N))
    mix += drums * 1.0
    mix += np.stack([bass_b * sc_light * .95] * 2)
    mix += stereo_from_mono(acid_b * sc_light, 9, .35, .21) * .62
    mix += stereo_from_mono(lead_b * sc_light, 18) * .55
    mix += stereo_from_mono(arp_b * sc_light, 22, .55, .33) * .38
    mix += stereo_from_mono(pad_b * sc, 26) * .75
    mix += fx * .9

    # ---------- sends: delay (dotted 8th) + reverb
    def delay(x2, taps=5, fb=.45, d=3 * S16, pingpong=True):
        o = np.zeros_like(x2)
        for k in range(1, taps + 1):
            sh = d * k
            g = fb ** k
            if sh >= N:
                break
            if pingpong and k % 2 == 1:
                o[0, sh:] += x2[1, :N - sh] * g
                o[1, sh:] += x2[0, :N - sh] * g
            else:
                o[:, sh:] += x2[:, :N - sh] * g
        return o
    del_src = stereo_from_mono(lead_b * sc_light, 18) * .5 + stereo_from_mono(arp_b * sc_light, 22) * .45 + stereo_from_mono(acid_b * sc_light, 9) * .12
    mix += delay(del_src) * .55

    IRn = int(1.7 * SR)
    ti = np.arange(IRn) / SR
    ir = rng.standard_normal((2, IRn)) * np.exp(-ti / .42) * (1 - np.exp(-ti / .012))
    ir = hp(ir, 220)
    ir = lp(ir, 9500)
    ir /= np.sqrt((ir ** 2).sum(1, keepdims=True))
    rv_src = stereo_from_mono(lead_b * sc_light, 18) * .6 + stereo_from_mono(pad_b, 26) * .5 + stereo_from_mono(arp_b, 22) * .2 + fx * .6 + drums * .12
    rv = np.stack([fftconvolve(rv_src[0], ir[0])[:N], fftconvolve(rv_src[1], ir[1])[:N]])
    mix += rv * .33

    # ---------- the cuts: total silence at the gaps (the "hole" before each drop), keep the reverb ring out low
    for bar, step in GAPS.items():
        a = t_of(bar, step); b = t_of(bar + 1)
        ramp = int(.004 * SR)
        mix[:, a:a + ramp] *= np.linspace(1, .12, ramp)
        mix[:, a + ramp:b] *= .12
        mix[:, b - int(.002 * SR):b] *= np.linspace(1, 1, int(.002 * SR))
    # final bar: cut at 28/14 as well
    a = t_of(28, 14)
    mix[:, a:t_of(29)] *= .12
    gaps = [(t_of(8, 14), t_of(9)), (t_of(20, 14), t_of(21)), (t_of(28, 14), t_of(29))]

    # ---------- master: DC / low cut, glue, soft-clip limiter, fade tail
    mix = np.stack([hp(mix[0], 24, 2), hp(mix[1], 24, 2)])
    mg = auto([(1, .50), (1.9, .62), (2, .80), (3, .92), (5, .86), (8.9, 1.0), (9, 1.14), (17, 1.0), (17.01, .84),
               (20.9, 1.0), (21, 1.18), (29, 1.18)])
    mix *= mg * 1.0
    mix = np.tanh(mix * 1.25) / np.tanh(1.25)
    tail_fade = np.ones(N)
    fl = int(.45 * SR)
    tail_fade[-fl:] = np.linspace(1, 0, fl) ** 1.5
    mix *= tail_fade
    pk = np.abs(mix).max()
    mix = mix / pk * .93

    # ---------- write wav (16-bit)
    pcm = (np.clip(mix.T, -1, 1) * 32767).astype('<i2')
    wav_path = out_dir / "aurum_maze_goldrush.wav"
    with wave.open(str(wav_path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())

    # ---------- sync data per video frame
    def onsets(times, key=None):
        a = np.zeros(NF + 8, np.float32)
        for it in times:
            s = it[0] if isinstance(it, tuple) else it
            v = it[1] if isinstance(it, tuple) and len(it) > 1 and not isinstance(it[1], (int,)) else 1.0
            f = int(round(s / SPF))
            if 0 <= f < len(a):
                a[f] = max(a[f], v if v <= 1.2 else 1.0)
        return a
    K = onsets(kicks)
    S = onsets([(s, v) for s, v in snare_times] + [(s, v) for s, v in clap_times])
    H = onsets([(s, v) for s, v, o in hat_times])
    OH = onsets([(s, v) for s, v, o in hat_times if o])
    B = onsets([s for s, _ in bass_notes])
    Ld = np.zeros(NF + 8, np.float32); Lm = np.zeros(NF + 8, np.float32)
    for s, m in lead_notes:
        f = int(round(s / SPF)); Ld[f] = 1; Lm[f] = m
    Ar = np.zeros(NF + 8, np.float32); Am = np.zeros(NF + 8, np.float32)
    for s, m in arp_notes:
        f = int(round(s / SPF)); Ar[f] = 1; Am[f] = m
    Ac = onsets([s for s, _ in acid_notes])
    # band energies
    mono = mix.mean(0)
    bands = np.zeros((3, NF), np.float32)
    win = np.hanning(2048)
    for f in range(NF):
        c = f * SPF + SPF // 2
        seg = mono[max(0, c - 1024):c + 1024]
        if len(seg) < 2048:
            seg = np.pad(seg, (0, 2048 - len(seg)))
        sp = np.abs(np.fft.rfft(seg * win))
        fr = np.fft.rfftfreq(2048, 1 / SR)
        bands[0, f] = sp[(fr > 25) & (fr < 140)].mean()
        bands[1, f] = sp[(fr >= 140) & (fr < 2200)].mean()
        bands[2, f] = sp[(fr >= 2200) & (fr < 12000)].mean()
    bands /= np.percentile(bands, 98, axis=1, keepdims=True)
    bands = np.clip(bands, 0, 1.4)
    rms = np.array([np.sqrt((mono[f * SPF:(f + 1) * SPF] ** 2).mean()) for f in range(NF)], np.float32)
    rms /= np.percentile(rms, 98)
    np.savez_compressed(out_dir / "assets" / "sync.npz", K=K, S=S, H=H, OH=OH, B=B, Ld=Ld, Lm=Lm, Ar=Ar, Am=Am, Ac=Ac,
                        lo=bands[0], mid=bands[1], hi=bands[2], rms=rms)
    pk_db = 20 * np.log10(np.abs(mix).max())
    print(f"wrote {wav_path.name}: {N / SR:.2f}s, {NF} frames, peak {pk_db:.2f} dBFS, kicks={len(kicks)} lead={len(lead_notes)} bass={len(bass_notes)}")


if __name__ == "__main__":
    main()
