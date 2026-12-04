"""Inline the game's CSS + timeline into one self-contained promo.html."""
import json
from pathlib import Path
H = Path(__file__).resolve().parent
s = (H / "promo.src.html").read_text()
s = s.replace("@@ART@@", (H / "_art.css").read_text()).replace("@@PF@@", (H / "_pf.css").read_text())
s = s.replace("@@TL@@", json.dumps(json.load(open(H / "timeline.json"))))
(H / "promo.html").write_text(s)
print("built", len(s))
