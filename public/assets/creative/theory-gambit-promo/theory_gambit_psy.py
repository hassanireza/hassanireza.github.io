"""Theory Gambit psy promo: 60 s, 16:9, 30 fps, psychedelic psytrance x hype x trance, rendered entirely in code.

    python theory_gambit_psy.py --save theory-gambit-promo.mp4                 # full 1920x1080 master (renders the score first)
    python theory_gambit_psy.py --width 960 --stills 1,6,9 --out stills       # quick stills at the given seconds
    python theory_gambit_psy.py --width 640 --sheet 1,3,5,7 --out sheet.png   # contact sheet

Same brand system as the rest of the site (Abyssal Liturgy ramp, Cormorant Garamond / Jost / JetBrains Mono,
champagne reserved for the mark and the flashes); the psychedelia is geometry, feedback and mirrors, not colour.
Score: tgp_score.py. Type engine: tgp_type.py. Image tools: tgp_fx.py. Director: tgp_scenes.py.
"""
import argparse
import os
import time

import cv2
import numpy as np

import tg_core as c
import tgp_score as sc
from tgp_scenes import Psy

FRAMES = 1800


def main():
    ap = argparse.ArgumentParser(description="Theory Gambit psy promo: 60 s, 16:9, 30 fps, rendered in code.")
    ap.add_argument("--save", help="output mp4 (with music)")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--audio", default="score_psy.wav", help="wav path (rendered if missing)")
    ap.add_argument("--stills", help="comma separated seconds -> PNGs in --out")
    ap.add_argument("--sheet", help="comma separated seconds -> contact sheet png (path in --out)")
    ap.add_argument("--out", default=".")
    ap.add_argument("--crf", type=int, default=26)
    ap.add_argument("--lead", type=int, default=10, help="frames rendered in full before each still (feedback warm-up)")
    a = ap.parse_args()
    if not os.path.exists(a.audio):
        sc.render_audio(a.audio)
    p = Psy(a.width, FRAMES, assets=c.HERE / "assets", wav=a.audio)
    if a.stills or a.sheet:
        ts = [float(x) for x in (a.stills or a.sheet).split(",")]
        want = sorted(set(int(round(x * 30)) for x in ts))
        warm = set(j for f in want for j in range(max(0, f - a.lead), f))
        got = {}
        for i in range(0, max(want) + 1):
            if i in want:
                got[i] = p.render(i)
            elif i in warm:
                p.render(i, post=False)
            else:
                p.begin(i)
        if a.stills:
            os.makedirs(a.out, exist_ok=True)
            for i, im in got.items():
                cv2.imwrite(f"{a.out}/f_{i / 30:05.2f}.png", im[..., ::-1])
        else:
            ims = [cv2.resize(got[i], (480, 270)) for i in want]
            cols = 4
            rows = (len(ims) + cols - 1) // cols
            sheet = np.zeros((rows * 270, cols * 480, 3), np.uint8)
            for k, im in enumerate(ims):
                sheet[(k // cols) * 270:(k // cols + 1) * 270, (k % cols) * 480:(k % cols + 1) * 480] = im
            cv2.imwrite(a.out if a.out.endswith(".png") else "sheet.png", sheet[..., ::-1])
        return
    out = c.FFOut(a.save, 30, a.crf, audio=a.audio)
    t0 = time.time()
    for i in range(FRAMES):
        out.write(p.render(i))
        if i % 60 == 0:
            print(f"frame {i}/{FRAMES}  {time.time() - t0:.0f}s", flush=True)
    out.close()


if __name__ == "__main__":
    main()
