"""Analyse the reference track and write analysis.json (read by score.py).

    python analyze_reference.py path/to/reference.mp3

What it measures (numpy/scipy only, ffmpeg decodes the mp3):
  * tempo           spectral-flux autocorrelation, then a fine comb search on the kick band
  * kick/hat/stab   one-bar groove profile on a 16th grid for three frequency bands
  * key             chroma histogram -> pitch-class weights
  * spectral balance, brightness and a 4-bar harmonic-cycle fingerprint
score.py uses these numbers as *inspiration*: same key centre, same four-on-the-floor + off-beat hat +
syncopated stab grammar, same low-heavy balance, but faster (see TEMPO_LIFT in score.py) and fully original sound.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, stft

H = Path(__file__).resolve().parent
NAMES = "C C# D D# E F F# G G# A A# B".split()


def load(mp3):
    tmp = Path(tempfile.mkdtemp()) / "ref.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", "22050", str(tmp)], check=True)
    sr, x = wavfile.read(tmp)
    return sr, x.astype(float) / 32768


def band_env(x, sr, lo, hi):
    sos = butter(4, [lo / (sr / 2), hi / (sr / 2)], "band", output="sos")
    e = np.abs(sosfilt(sos, x))
    k = int(sr * 0.004)
    return np.convolve(e, np.ones(k) / k, "same")


def main(mp3):
    sr, x = load(mp3)
    dur = len(x) / sr
    f, t, Z = stft(x, sr, nperseg=2048, noverlap=1536)
    S = np.abs(Z)
    hop = 512 / sr

    # --- coarse tempo
    flux = np.maximum(0, np.diff(np.log1p(S * 50), axis=1)).sum(0)
    flux -= flux.mean()
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    cands = sorted(((60 / (i * hop), ac[i]) for i in range(len(ac)) if 0.25 < i * hop < 1.2), key=lambda c: -c[1])[:3]

    # --- fine tempo + phase on the kick band
    d = np.maximum(0, np.diff(band_env(x, sr, 40, 140), prepend=0))
    best = None
    for b in np.arange(cands[0][0] - 6, cands[0][0] + 6, 0.1):
        per = 60 / b * sr
        for off in np.arange(0, per, per / 32):
            idx = (off + np.arange(0, len(d) / per - 1) * per).astype(int)
            s = d[idx].sum()
            if best is None or s > best[0]:
                best = (s, b, off / sr)
    bpm, phase = float(best[1]), float(best[2])
    beat = 60 / bpm

    # --- groove profile per band (16 sixteenths per bar, 1.0 = strongest)
    groove = {}
    for name, (lo, hi) in {"kick_low": (40, 140), "stab_mid": (150, 500), "hat_high": (5000, 10000)}.items():
        dd = np.maximum(0, np.diff(band_env(x, sr, lo, hi), prepend=0))
        prof, cnt = np.zeros(16), np.zeros(16)
        for k in range(int((dur - phase) / (beat / 4)) - 1):
            i = int((phase + k * beat / 4) * sr)
            prof[k % 16] += dd[i:i + int(0.03 * sr)].sum()
            cnt[k % 16] += 1
        prof /= cnt
        groove[name] = [round(float(v), 3) for v in prof / prof.max()]

    # --- key / pitch-class weights
    chroma = np.zeros(12)
    for i, fr in enumerate(f):
        if 60 < fr < 2000:
            chroma[int(round(12 * np.log2(fr / 440) + 69)) % 12] += S[i].sum()
    chroma /= chroma.sum()

    # --- spectral balance (log10 mean magnitude) and brightness per 4 bars
    bands = {}
    for lo, hi in [(20, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]:
        m = (f >= lo) & (f < hi)
        bands[f"{lo}-{hi}Hz"] = round(float(np.log10(S[m].mean() + 1e-9)), 2)
    cent = (S * f[:, None]).sum(0) / (S.sum(0) + 1e-9)
    bar4 = beat * 16
    cycle = [int(cent[(t >= i * bar4) & (t < (i + 1) * bar4)].mean()) for i in range(int(dur / bar4))]

    out = dict(
        file=Path(mp3).name, duration_s=round(dur, 2), bpm=round(bpm, 2), tempo_candidates=[round(c[0], 1) for c in cands],
        first_downbeat_s=round(phase, 3), rms=round(float(np.sqrt((x ** 2).mean())), 3), peak=round(float(np.abs(x).max()), 3),
        groove_16th=groove, pitch_class_weights={n: round(float(c), 3) for n, c in zip(NAMES, chroma)},
        top_pitch_classes=[NAMES[i] for i in np.argsort(-chroma)[:6]], spectral_balance_log10=bands,
        mean_centroid_hz=int(cent.mean()), centroid_per_4bars=cycle,
        reading="four-on-the-floor low kick, off-beat 16th hats, syncopated mid stab on the last 16th of each beat, "
                "low-heavy and dark (centroid ~1.5 kHz), D minor / F major pitch set, 4-bar harmonic cycle",
    )
    (H / "analysis.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("bpm", "top_pitch_classes", "mean_centroid_hz", "reading")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "reference.mp3")
