# Theory Gambit: Psy Trance Cut

Run: `python theory_gambit_psy.py --save theory-gambit-promo.mp4` (needs numpy, scipy, opencv, pillow, ffmpeg).
Reuses `tg_core.py`, `tg_base.py`, `tg_shapes.py`, fonts and `assets/` untouched.

| File | Role |
|---|---|
| `tgp_score.py` | 150 BPM F# minor psytrance x trance x hype score and its event timeline (pitch kept per note) |
| `tgp_type.py` | per-glyph kinetic type: weight, scale, rotation, rings, slit scan, `Notes.pop` keyboard mapping |
| `tgp_fx.py` | kaleidoscope, feedback, moire, mandala, Lissajous rose, note river, spectrum, audio analysis |
| `tgp_scenes.py` | director |
| `theory_gambit_psy.py` | CLI |

## Sync map (beats, 0.4 s each)
- 0-16 Portal: one bell per letter of "What is a game?", height = pitch; riser pulls the word into a vortex.
- 16-32 Build: FEEL / SEE / PROVE, weight ripples on each kick, arp pitch picks the popping letter; snare roll strobes YOUR MOVE.
- 32-64 Drop I: bass notes play the title; rings of type excited by arp pitch class; chapters decode per arp note; 116 counter.
- 64-80 Breakdown: letters reveal on 16ths and flicker with the trance gate; rose re-tunes to each lead note.
- 80-128 Drop II: anthem plays the headline keyboard-style; 36 theories on four mechanics; HEY shouts hit PLAY / THE / THEORY.
- 128-150 Resolve: bells ring the brand home.
