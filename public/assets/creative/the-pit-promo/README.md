# The Pit promo (Noctiluca Machine, Episode 2) - source

30.000 s, 1280x720, 30 fps, H.264 + AAC. Same clock for picture and sound: 150 BPM, 12 frames per beat.

    pip install numpy scipy playwright && playwright install chromium     # ffmpeg on PATH
    python score.py                 # -> out/pit_promo_score.wav + timeline.json (both generated) (events shared by sound and picture)
    python build.py                 # inlines the game's CSS + timeline -> promo.html
    python render.py --audit        # safe-space audit (text vs text, text vs art, safe margins)
    python render.py --video out.mp4 --audio out/pit_promo_score.wav   # ~8 min; render in --frames a:b chunks if your shell limits time

Assets are the game's own: src/machine/pit-art.tsx scenes (rig, ring, drill, vault, lords, cart), Fighter.tsx pixel fighters,
Pieces.tsx Mote, Icon.tsx paths, machine.css art + pixel-fighter keyframes (_art.css, _pf.css), favicon.svg mark.
Fonts (bundled, SIL OFL): Anton, Crimson Text, Liberation Mono. Music is original.
