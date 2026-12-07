"""Render promo.html frame by frame (deterministic, seek-based) with Playwright and pipe PNGs to ffmpeg.

    python render.py --audit                          safe-space / overlap / contrast / reading-time audit
    python render.py --still 0,1.2,3.5 --out out/s    PNG stills at those seconds
    python render.py --sheet out/sheet.png            contact sheet of every beat (30 frames)
    python render.py --video out/pyxis_promo.mp4 --audio out/pyxis_score.wav
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import timeline as TL

H = Path(__file__).resolve().parent
FPS, N = TL.FPS, TL.N


def open_page(p):
    b = p.chromium.launch(args=["--disable-lcd-text", "--font-render-hinting=none", "--force-color-profile=srgb"])
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((H / "promo.html").as_uri())
    pg.wait_for_function("window.READY===true", timeout=30000)
    return b, pg, errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--still")
    ap.add_argument("--frames", help="a:b frame range for --video")
    ap.add_argument("--sheet")
    ap.add_argument("--out", default="out/still")
    ap.add_argument("--video")
    ap.add_argument("--audio")
    ap.add_argument("--crf", default="14")
    a = ap.parse_args()
    (H / "out").mkdir(exist_ok=True)
    with sync_playwright() as p:
        b, pg, errs = open_page(p)
        if a.audit:
            r = pg.evaluate("audit()")
            print("audited item-frames:", r["settled"], "| min contrast vs void: %.1f:1" % r["minContrast"], "| min text size: %spx" % r["minFontPx"])
            print("TEXT/ART OVERLAPS:", len(r["overlap"]), *r["overlap"], sep="\n  ")
            print("OUTSIDE SAFE AREA (x 64-1216, y 48-672):", len(r["outside"]), *r["outside"], sep="\n  ")
            print("TEXT UNDER 18px:", len(r["size"]), *r["size"], sep="\n  ")
            hold = pg.evaluate("holds()")
            print("READING TIME (s fully formed on screen):")
            for g, fr in sorted(hold.items(), key=lambda kv: kv[1]):
                print(f"  {g:5s} {fr / FPS:4.2f}s")
            (H / "out" / "audit.json").write_text(json.dumps(dict(audit=r, hold_frames=hold), indent=1))
        if a.still:
            for v in a.still.split(","):
                fr = min(N - 1, int(round(float(v) * FPS)))
                pg.evaluate(f"render({fr})")
                pg.screenshot(path=f"{a.out}_{float(v):g}.png")
        if a.sheet:
            from PIL import Image
            tiles = []
            for b_ in range(0, N, TL.FPB):
                pg.evaluate(f"render({b_ + 7})")
                pg.screenshot(path="/tmp/_t.png")
                tiles.append(Image.open("/tmp/_t.png").convert("RGB").resize((426, 240)))
            cols = 5
            rows = (len(tiles) + cols - 1) // cols
            sh = Image.new("RGB", (cols * 426, rows * 240))
            for i, t in enumerate(tiles):
                sh.paste(t, ((i % cols) * 426, (i // cols) * 240))
            sh.save(a.sheet)
        if a.video:
            i0, i1 = (0, N) if not a.frames else [int(x) for x in a.frames.split(":")]
            cmd = ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-"]
            if a.audio:
                cmd += ["-i", a.audio]
            cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", a.crf, "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart"]
            if a.audio:
                cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest"]
            cmd += [a.video]
            ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            t0 = time.time()
            for i in range(i0, i1):
                pg.evaluate(f"render({i})")
                ff.stdin.write(pg.screenshot(type="png"))
                if i % 30 == 0:
                    print(f"frame {i}/{i1}  {time.time() - t0:.0f}s", flush=True)
            ff.stdin.close()
            ff.wait()
            print("done", round(time.time() - t0), "s")
        if errs:
            print("CONSOLE:", errs[:10])
        b.close()


if __name__ == "__main__":
    main()
