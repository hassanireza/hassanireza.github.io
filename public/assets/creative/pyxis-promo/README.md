# Pyxis promo - source

10.000 s, 1280x720 (16:9, 720p), 30 fps, H.264 + AAC. 180 BPM = exactly 10 frames per beat, picture and sound share `timeline.py`.

    pip install numpy scipy playwright pillow && playwright install chromium     # ffmpeg on PATH
    python analyze_reference.py reference.mp3   # optional: re-analyse the reference track -> analysis.json
    python score.py                             # -> out/pyxis_score.wav
    python build.py                             # inlines Pyxis CSS + timeline -> promo.html
    python render.py --audit                    # safe-space / collision / contrast / reading-time audit
    python render.py --video out/pyxis_promo.mp4 --audio out/pyxis_score.wav    # ~1 min

Files: timeline.py (cues), score.py (music), promo.src.html (scenes), build.py, render.py, analyze_reference.py.
Assets from the Pyxis repo: styles tokens/base/app.css (untouched), logo (icon-512.png), feature icons, real component markup rebuilt in promo.src.html.
Reference music analysis: 136 BPM, four-on-the-floor, off-beat hats, stab on last 16th, D minor/F major, low-heavy. New score is original, 180 BPM, same grammar.
Fonts: Cormorant Garamond and Jost were not available offline, so Crimson Pro Italic and Outfit answer to those family names (see build.py); JetBrains Mono is exact.
Design rules enforced by the audit: safe area 64 px sides / 48 px top-bottom, no text-on-text or text-on-art overlap, min 18 px type, contrast >= 8.9:1.
