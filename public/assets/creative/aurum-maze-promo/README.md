# AURUM MAZE - "Gold Rush" hype promo (46 s, 1280x720, 30 fps, 16:9)

Final: `aurum_maze_hype_720p.mp4` (H.264 + AAC). Music alone: `aurum_maze_goldrush.wav`.

## Rebuild
    pip install numpy opencv-python pillow scipy     # cairosvg optional: cairosvg.py here is a tiny fallback rasteriser
    python make_music.py                              # synthesises the track (150 BPM, F minor) + assets/sync.npz
    python hype_film.py --save silent.mp4 --crf 14    # renders picture, sequential (feedback trails)
    ffmpeg -i silent.mp4 -i aurum_maze_goldrush.wav -c:v libx264 -preset slow -crf 24 -maxrate 2800k -bufsize 5600k \
           -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart out.mp4
    python hype_film.py --sheet 0,384,960 --out sheet.png   # contact sheet of any frames

## Sync grid (30 fps, 150 BPM): beat = 12 frames, 16th = 3, bar = 48
| Bars | Frames | Section |
|---|---|---|
| 1-4 | 0-191 | Teaser: coin, corridor, gold line draws, four ghosts, chase |
| 5-8 | 192-383 | Build: snare roll 1/4 -> 1/8 -> 1/16 -> 1/32, zoom into the power pellet, silent hole 378-383 |
| 9-16 | 384-767 | Drop 1: title slam, hunt (200/400/800/1600 on claps), ghost AI, 256 rounds, 8 fruits, kill screen |
| 17-20 | 768-959 | Breakdown: kaleidoscope maze, calm copy, kick roll, silent hole 954-959 |
| 21-27 | 960-1295 | Drop 2: one word per beat, phone/swipe, privacy list, 256 overload, logo assembles |
| 28 | 1296-1343 | Final build, silent hole 1338-1343 |
| 29 | 1344-1379 | Final hit, lockup, fade |

`assets/sync.npz` is written by the synth (kick/snare/hat/bass/lead/arp onsets, lead and arp MIDI notes, per-frame
low/mid/high energy). Picture reads from it: background colour follows the chord (Fm magenta, Db cyan, Ab gold, Eb violet),
zoom/shake follow the kick, Pac's mouth follows the bass, text slams land on the beat grid.

Note: contains bright flashes at the drops (frames ~384, 960, 1344) and glitch effects.

---
Picture-only variant (earlier 125 BPM cut):

# Aurum Maze promo (34 s, 1920x1080, 25 fps)

Music grid (measured from the supplied track, tempo-locked 0.17 % to 125.0 BPM so it is whole frames at 25 fps):
beat = 12 frames, sixteenth = 3 frames, bar = 48 frames, bar 1 downbeat = frame 34, the drop = frame 226.
`assets/events.npz` holds per-frame kick / mid / hat onsets extracted from the track; every pulse, pop and cut reads from it.

    pip install numpy opencv-python pillow cairosvg
    python am_film.py --width 960 --sheet 60,240,300,420 --out sheet.png      # contact sheet
    python am_film.py --save video.mp4 --frames 0:850                          # picture only; mux your track with ffmpeg
    ffmpeg -i video.mp4 -i music_125bpm.wav -c:v copy -c:a aac out.mp4         # music: ffmpeg -i track.wav -af atempo=0.99832 music_125bpm.wav

Everything on screen comes from the game: the 28x31 maze (arcadeMaze.ts) drawn with the Renderer's gold-line rules,
the ghost and fruit vector art, the repo icons, the design tokens. Inter (SIL OFL) is bundled.
