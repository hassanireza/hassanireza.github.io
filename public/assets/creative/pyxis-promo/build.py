"""Inline the Pyxis design-system CSS (tokens/base/app, copied untouched from the repo), the font mapping and timeline.json -> promo.html"""
import json
from pathlib import Path

import timeline as TL

H = Path(__file__).resolve().parent

FONTS = """
/* Pyxis asks for Cormorant Garamond (display, italic), Jost (interface) and JetBrains Mono. The first two are not installable offline here,
   so the closest bundled faces answer to the SAME family names - the repo CSS stays untouched. To use the originals, drop the real
   .ttf files in fonts/ and change the three src urls below. */
@font-face { font-family: 'Cormorant Garamond'; font-style: italic; font-weight: 300 700; src: url('fonts/CrimsonPro-Italic.ttf'); }
@font-face { font-family: 'Cormorant Garamond'; font-style: normal; font-weight: 300 700; src: url('fonts/CrimsonPro-Italic.ttf'); }
@font-face { font-family: 'Jost'; font-style: normal; font-weight: 100 600; src: url('fonts/Outfit-Regular.ttf'); }
@font-face { font-family: 'Jost'; font-style: normal; font-weight: 700 900; src: url('fonts/Outfit-Bold.ttf'); }
@font-face { font-family: 'JetBrains Mono'; font-style: normal; font-weight: 100 500; src: url('fonts/JetBrainsMono-Regular.ttf'); }
@font-face { font-family: 'JetBrains Mono'; font-style: normal; font-weight: 600 900; src: url('fonts/JetBrainsMono-Bold.ttf'); }
"""


def main():
    css = "\n".join((H / "pyxis" / f"{n}.css").read_text() for n in ("tokens", "base", "app"))
    html = (H / "promo.src.html").read_text()
    html = html.replace("/*__FONTS__*/", FONTS).replace("/*__PYXIS_CSS__*/", css)
    html = html.replace("/*__TL__*/", "const TL = " + json.dumps(TL.as_dict()) + ";")
    (H / "promo.html").write_text(html)
    print("wrote promo.html", len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
