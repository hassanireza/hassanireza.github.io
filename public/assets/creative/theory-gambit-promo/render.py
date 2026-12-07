"""Theory Gambit promo renderer. Deterministic: every frame is a pure function of its number.
   python render.py --audit                       safe-space audit (text vs text / art / margins)
   python render.py --still 0.5,9,13 --out out/s   stills at those beats (global beat numbers)
   python render.py --video out/promo.mp4          full render (parallel chunks, then mux the music)
Needs: playwright + chromium, ffmpeg on PATH."""
import argparse, functools, http.server, json, subprocess, sys, threading, time, os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parent
D = json.loads((R / "assets/data.json").read_text())
FPS, N = 30, D["frames"]
BEAT, OFF = 60 / D["bpm"], D["offset"]


def serve():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k): pass
    h = functools.partial(Q, directory=str(R))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def open_page(p, srv):
    b = p.chromium.launch(args=["--disable-lcd-text", "--font-render-hinting=none", "--force-color-profile=srgb"])
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"http://127.0.0.1:{srv.server_port}/promo.html")
    pg.wait_for_function("window.READY===true", timeout=30000)
    return b, pg, errs


def chunk(args):
    a, c, out = args
    srv = serve()
    with sync_playwright() as p:
        b, pg, errs = open_page(p, srv)
        tmp = out + ".part.mp4"
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                               "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(FPS), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", tmp], stdin=subprocess.PIPE)
        t0 = time.time()
        for i in range(a, c):
            pg.evaluate(f"render({i})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=93))
            if (i - a) % 150 == 0:
                print(f"  chunk {a}:{c} frame {i - a}/{c - a}  {time.time() - t0:.0f}s", flush=True)
        ff.stdin.close()
        if ff.wait() != 0:
            raise SystemExit("ffmpeg failed")
        os.replace(tmp, out)
        if errs:
            print("CONSOLE", errs[:5])
        b.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--still")
    ap.add_argument("--out", default="out/still")
    ap.add_argument("--video")
    ap.add_argument("--chunks", type=int, default=2)
    a = ap.parse_args()
    (R / "out").mkdir(exist_ok=True)
    if a.audit or a.still:
        srv = serve()
        with sync_playwright() as p:
            b, pg, errs = open_page(p, srv)
            if a.audit:
                r = pg.evaluate("audit()")
                print("samples", r["samples"], "| overlaps", len(r["overlap"]), "| outside safe frame", len(r["outside"]))
                [print("  OVERLAP", x) for x in r["overlap"][:60]]
                [print("  OUTSIDE", x) for x in r["outside"][:60]]
            if a.still:
                for v in a.still.split(","):
                    fr = min(N - 1, int(round((float(v) * BEAT + OFF) * FPS)))
                    pg.evaluate(f"render({fr})")
                    pg.screenshot(path=f"{a.out}_{float(v):g}.png")
            if errs:
                print("CONSOLE:", errs[:10])
            b.close()
    if a.video:
        step = -(-N // a.chunks)
        jobs = [(i, min(N, i + step), str(R / "out" / f"_c{k}.mp4")) for k, i in enumerate(range(0, N, step))]
        t0 = time.time()
        with ProcessPoolExecutor(len(jobs)) as ex:
            files = list(ex.map(chunk, jobs))
        lst = R / "out" / "_list.txt"
        lst.write_text("".join(f"file '{f}'\n" for f in files))
        silent = str(R / "out" / "_silent.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", silent], check=True)
        dur = D["duration"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", str(R / "assets/music.mp3"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-af", f"afade=t=out:st={dur - 1.6:.2f}:d=1.6", "-shortest", "-movflags", "+faststart", a.video], check=True)
        print("done", a.video, f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
