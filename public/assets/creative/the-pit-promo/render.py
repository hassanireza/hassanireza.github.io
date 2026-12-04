"""Render promo.html frame by frame (deterministic, seek-based) and pipe to ffmpeg.
   python render.py --audit                  safe-space audit
   python render.py --still 8.5,12 --out s   PNG stills at beats
   python render.py --video out.mp4          full render (needs pit_promo_score.wav)
"""
import argparse, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

H = Path(__file__).resolve().parent
FPS, N = 30, 900


def open_page(p):
    b = p.chromium.launch(args=["--disable-lcd-text", "--font-render-hinting=none", "--force-color-profile=srgb"])
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((H / "promo.html").as_uri())
    pg.wait_for_function("window.READY===true", timeout=20000)
    return b, pg, errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--still")
    ap.add_argument("--frames")
    ap.add_argument("--out", default="still")
    ap.add_argument("--video")
    ap.add_argument("--audio")
    ap.add_argument("--crf", default="15")
    a = ap.parse_args()
    with sync_playwright() as p:
        b, pg, errs = open_page(p)
        if a.audit:
            pg.evaluate("render(0)")
            r = pg.evaluate("audit()")
            print("items", r["count"])
            print("OVERLAPS", len(r["overlap"]))
            [print("  ", x) for x in r["overlap"]]
            print("OUTSIDE", len(r["outside"]))
            [print("  ", x) for x in r["outside"]]
        if a.still:
            for k, v in enumerate(a.still.split(",")):
                fr = min(N - 1, int(round(float(v) * 12)))
                pg.evaluate(f"render({fr})")
                pg.screenshot(path=f"{a.out}_{float(v):g}.png")
        if a.video:
            i0, i1 = (0, N) if not a.frames else [int(x) for x in a.frames.split(":")]
            cmd = ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-"]
            if a.audio:
                cmd += ["-i", a.audio]
            cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", a.crf, "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p",
                    "-r", str(FPS), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart"]
            if a.audio:
                cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-af", "volume=-5.8dB,alimiter=limit=0.89:level=disabled:attack=2:release=40", "-shortest"]
            cmd += [a.video]
            ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            t0 = time.time()
            for i in range(i0, i1):
                pg.evaluate(f"render({i})")
                ff.stdin.write(pg.screenshot(type="png"))
                if i % 60 == 0:
                    print(f"frame {i}/{i1}  {time.time() - t0:.0f}s", flush=True)
            ff.stdin.close(); ff.wait()
            print("done", time.time() - t0)
        if errs:
            print("CONSOLE:", errs[:10])
        b.close()


if __name__ == "__main__":
    main()
