"""Builds assets/data.json: the 116 catalog entries (from the site repo), beat grid and per-frame bass envelope of the music.
   python tools/build_data.py            (needs numpy, scipy, ffmpeg)"""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np, scipy.io.wavfile as w, scipy.signal as sg

R = Path(__file__).resolve().parent.parent
FPS = 30
src = (R / "tools" / "entries.ts.src").read_text()
entries = [json.loads(m) for m in re.findall(r'^\s*(\{"slug".*\}),?$', src, re.M)]
assert len(entries) == 116, len(entries)

wav = R / "out" / "_a.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(R / "assets/music.mp3"), "-ac", "1", "-ar", "22050", str(wav)], check=True)
sr, x = w.read(wav); x = x.astype(float) / 32768
dur = len(x) / sr
hop, n = 256, 1024
f, t, S = sg.stft(x, sr, nperseg=n, noverlap=n - hop); S = np.abs(S)
low = S[(f >= 30) & (f < 150)].sum(0); hi = S[(f >= 2000) & (f < 9000)].sum(0)
def flux(b): return np.maximum(np.diff(np.log1p(b * 20), prepend=np.log1p(b[0] * 20)), 0)
lf, hf = flux(low), flux(hi)
# tempo/phase lock on the bass onsets
best = None
for bpm in np.arange(132, 140.01, 0.05):
    p = 60 / bpm
    for off in np.arange(0, p, 0.005):
        idx = np.searchsorted(t, np.arange(off, dur, p)); idx = idx[idx < len(lf)]
        s = lf[idx].sum()
        if best is None or s > best[0]: best = (s, bpm, off)
_, bpm, off = best
n_fr = int(dur * FPS)
def per_frame(v):
    out = []
    for i in range(n_fr):
        a = (t >= i / FPS) & (t < (i + 1) / FPS)
        out.append(float(v[a].max()) if a.any() else 0.0)
    o = np.array(out); return (o / (np.percentile(o, 98) + 1e-9)).clip(0, 1)
data = {"bpm": round(float(bpm), 3), "offset": round(float(off), 4), "duration": round(float(dur), 4), "frames": n_fr,
        "bass": [round(float(v), 2) for v in per_frame(lf)], "hats": [round(float(v), 2) for v in per_frame(hf)], "entries": entries}
(R / "assets" / "data.json").write_text(json.dumps(data, separators=(",", ":")))
print("bpm", data["bpm"], "offset", data["offset"], "dur", data["duration"], "frames", n_fr)
