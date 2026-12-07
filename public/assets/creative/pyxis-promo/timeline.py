"""Single source of truth for picture AND sound.  10.000 s, 30 fps, 300 frames, 180 BPM = exactly 10 frames per beat.

Every cue is a whole frame number, so a hit in the score always lands on the same frame as its motion graphic.
build.py embeds this file as JSON into promo.html; score.py builds the audio events from it.

Reading-time rules baked into the layout (checked by `render.py --audit`):
  * every headline holds fully formed for >= 0.6 s (18 frames) before it leaves, <= 3 words per line group
  * the end card shows its full tagline for >= 0.9 s
"""
FPS = 30
N = 300                 # frames
BPM = 180
FPB = 10                # frames per beat  (60/180 s = 0.3333 s = 10 frames @ 30 fps)

# scene -> (first frame, last frame + 1).  Scenes start on beats 0,3,6,9,12,18,22,26.
SCENES = {
    "logo":    (0, 30),
    "tools":   (30, 60),
    "page":    (60, 90),
    "servers": (90, 120),
    "python":  (120, 180),
    "writer":  (180, 220),
    "formats": (220, 260),
    "end":     (260, 300),
}

# name -> (frame, kind).  kinds: impact (scene start) | word (headline word lands) | tick (UI event) | chime (result)
CUES = {
    # --- 0  logo + wordmark (letters land every 2 frames)
    "logo": (0, "impact"), "wm0": (6, "tick"), "wm1": (8, "tick"), "wm2": (10, "tick"), "wm3": (12, "tick"), "wm4": (14, "tick"),
    # --- 1  two tools
    "tools_a": (30, "impact"), "tools_b": (35, "word"), "card1": (38, "tick"), "card2": (42, "tick"),
    # --- 2  one page
    "page_a": (60, "impact"), "page_b": (65, "word"), "toggle1": (72, "tick"), "toggle2": (81, "tick"),
    # --- 3  zero servers
    "srv_a": (90, "impact"), "srv_b": (95, "word"), "chk1": (98, "tick"), "chk2": (100, "tick"), "chk3": (103, "tick"),
    # --- 4  real python in your browser
    "py_a": (120, "impact"), "py_b": (125, "word"), "run": (142, "tick"), "out": (146, "chime"),
    "py_c": (150, "word"), "py_d": (155, "word"), "live": (158, "tick"), "edit": (163, "tick"), "out2": (167, "chime"),
    # --- 5  markdown without the syntax
    "wr_a": (180, "impact"), "wr_b": (188, "word"), "bold": (197, "tick"), "view": (208, "tick"),
    # --- 6  leaves in any format
    "fm_a": (220, "impact"), "fm_b": (226, "word"),
    "row0": (229, "tick"), "row1": (234, "tick"), "row2": (239, "tick"), "row3": (244, "tick"), "row4": (249, "tick"),
    # --- 7  end card
    "end": (260, "impact"), "tag1": (264, "word"), "tag2": (269, "word"), "final": (280, "impact"),
}
TYPE = (122, 140)       # frames during which the code is typed (key ticks on the 16th grid)
KEY_FRAMES = [f / 1.0 for f in range(TYPE[0], TYPE[1] + 1, 2)]

# chord per beat: bars of 4 beats, i - VI - III - VII (Dm Bb F C) like the reference's 4-bar harmonic cycle
CHORDS = ["Dm", "Bb", "F", "C", "Dm", "Bb", "C", "Dm"]


def chord_at_beat(b: float) -> str:
    if b >= 26:
        return "Dm"                     # resolution lands with the end card
    return CHORDS[int(b // 4)]


def as_dict() -> dict:
    return dict(fps=FPS, n=N, bpm=BPM, fpb=FPB, scenes=SCENES, cues={k: v[0] for k, v in CUES.items()}, type=list(TYPE))
