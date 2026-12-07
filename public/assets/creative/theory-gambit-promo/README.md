# Theory Gambit - promo (84.7 s, 1280x720, 30 fps, H.264 + AAC)

Kinetic typography + motion graphics, high-fashion glitch/mesh editorial. The music is the clock: 136 BPM, 4 beats a bar,
48 bars = 192 beats = the whole track. Every entrance, cut and pulse is placed on a beat number; the kick envelope and
bass flux of the actual audio (assets/data.json) drive the chromatic split, mesh bulge and glow.

    pip install numpy scipy playwright && playwright install chromium     # ffmpeg on PATH
    python tools/build_data.py          # entries from the site repo + beat grid + per-frame bass/hat envelope -> assets/data.json
    python render.py --audit            # safe-space audit: text vs text, text vs art, text vs margins (0 / 0 now)
    python render.py --still 9,43,150   # stills at global beat numbers
    python render.py --video out/theory-gambit-promo.mp4 --chunks 2     # ~90 s on 2 cores

## Files
| path | role |
|---|---|
| js/core.js | design system (site tokens), clock, per-glyph kinetic type (slam / rise / track / scatter / glitch / type), portrait glitch + RGB split, diamond fishnet mesh, logo compositor |
| js/art.js | one geometric motion graphic per theory: PD matrix, Nash best-reply underlines, Cournot cobweb, backward-induction tree, replicator simplex, Shapley (computed), nested-triangle hypergames, belief rings, metagame matrix, synthesis fusion, saddle mesh, P(strong given Premium) curve |
| js/scenes.js | director, HUD, post (tear, flash, vignette, grain), audit |
| assets/ | logo.png (brand master, unchanged), thumbnail.jpg (portrait source), data.json (generated). music.mp3 is not included: add your own 136 BPM, 84.7 s track as assets/music.mp3 to rebuild data.json or mux audio |
| fonts/ | Cormorant Garamond, Jost, JetBrains Mono (the site's three faces) |

## Sync map (beat = 0.441 s, bar = 1.765 s)
| bars | beats | scene |
|---|---|---|
| 0-1 | 0-8 | Cold open: one word per beat, "Every move is a reply to a mind you can't see." |
| 2-5 | 8-24 | Portrait reveal, the exact mark, THEORY GAMBIT, FEEL / SEE / PROVE on beats 14.5 / 15.5 / 16.5, 118 count-up |
| 6-9 | 24-40 | 118 counts up, 118 nodes light with it, ten chapters on ten beats, +2 synthesis games |
| 10-21 | 40-88 | Six featured theories, 2 bars each: Prisoner's Dilemma, Nash, Cournot, Subgame Perfect, Replicator Dynamics, Shapley |
| 22-29 | 88-120 | The wall: one of 32 theories per beat, a new portrait crop each bar |
| 30-37 | 120-152 | Finale: Hypergames, Levels of Hypergames, Metagames, Synthetic theories (rose-lit) |
| 38-43 | 152-176 | Feel (halftone face), See (saddle mesh), Prove (the site's Bayes formula, plotted) |
| 44-47 | 176-192 | Resolve: mark, name, URL, fade to black with the music |

## Layout rules (all scenes)
12 column grid, 56 px margin, 24 px gutter. Content frame y 96-624; HUD rails live outside it, inside the text column only.
Each scene is a text column (left 56-628 or right 652-1224) against an art box; the audit fails the build if they touch.
Deliberate rule-breaks: full-bleed portrait, outline mega type ("Hyper"), type clipped by rise masks, glitch tears at every scene cut.
To change the face, replace assets/thumbnail.jpg (portrait on the left 60-700 px) or edit the crops at the bottom of js/scenes.js.
