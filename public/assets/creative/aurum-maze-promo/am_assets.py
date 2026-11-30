"""AURUM MAZE promo - assets taken straight from the game's own source.

The maze is the real 28 x 31 Midway board (src/game/arcadeMaze.ts). Its gold line is rebuilt with the same
algorithm the game's Renderer uses (trace the wall loops, inset them 0.24 tile, round the corners 0.34 tile).
Ghosts and fruit are the game's own vector shapes (ghostArt.ts, fruitArt.ts), icons are the repo's assets/icons.
"""
import io
import math
import re
from pathlib import Path

import cairosvg
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
A = HERE / "assets"

GOLD = (216, 180, 71)          # --gold / COLORS.line
GOLD2 = (241, 217, 138)        # --gold-2
IVORY = (247, 243, 232)        # --ink
PAC = (255, 216, 74)
BG = (7, 6, 5)
GHOST_COL = {"blinky": (229, 80, 63), "pinky": (242, 169, 207), "inky": (111, 216, 208), "clyde": (240, 160, 75)}
FRIGHT = (63, 86, 217)


# ------------------------------------------------------------------ maze
def maze_rows():
    s = (A / "arcadeMaze.ts").read_text(encoding="utf8")
    return re.findall(r'"([#.o\- h]{28})"', s)


ROWS = maze_rows()
GW, GH = 28, 31


def is_wall(x, y):
    return 0 <= x < GW and 0 <= y < GH and ROWS[y][x] == "#"


def trace_loops():
    edges = {}

    def add(a, b):
        edges.setdefault(a, []).append([b, False])
    for y in range(GH):
        for x in range(GW):
            if not is_wall(x, y):
                continue
            if not is_wall(x, y - 1):
                add((x, y), (x + 1, y))
            if not is_wall(x + 1, y):
                add((x + 1, y), (x + 1, y + 1))
            if not is_wall(x, y + 1):
                add((x + 1, y + 1), (x, y + 1))
            if not is_wall(x - 1, y):
                add((x, y + 1), (x, y))
    loops = []
    for start, lst in list(edges.items()):
        for first in lst:
            if first[1]:
                continue
            loop = [start]
            e = first
            for _ in range(5000):
                e[1] = True
                if e[0] == start:
                    break
                loop.append(e[0])
                nxt = next((q for q in edges.get(e[0], []) if not q[1]), None)
                if nxt is None:
                    break
                e = nxt
            loops.append(loop)
    return loops


def inset_loop(loop, inset=.24):
    n = len(loop)
    sgn = lambda v: (v > 0) - (v < 0)
    out = []
    for i in range(n):
        p, c, q = loop[i - 1], loop[i], loop[(i + 1) % n]
        a = (sgn(c[0] - p[0]), sgn(c[1] - p[1]))
        b = (sgn(q[0] - c[0]), sgn(q[1] - c[1]))
        if a == b:
            continue
        out.append((c[0] + (-a[1] - b[1]) * inset, c[1] + (a[0] + b[0]) * inset))
    return out


def rounded(pts, radius=.34, seg=6):
    n = len(pts)
    out = []
    for i in range(n):
        p, prev, nxt = pts[i], pts[i - 1], pts[(i + 1) % n]
        d1, d2 = math.hypot(prev[0] - p[0], prev[1] - p[1]), math.hypot(nxt[0] - p[0], nxt[1] - p[1])
        r = min(radius, d1 / 2, d2 / 2)
        a = (p[0] + (prev[0] - p[0]) / d1 * r, p[1] + (prev[1] - p[1]) / d1 * r)
        b = (p[0] + (nxt[0] - p[0]) / d2 * r, p[1] + (nxt[1] - p[1]) / d2 * r)
        for k in range(seg + 1):
            t = k / seg
            out.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * p[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * p[1] + t * t * b[1]))
    out.append(out[0])
    return np.array(out, np.float32)


LOOPS = [rounded(inset_loop(l)) for l in trace_loops()]
LOOP_LEN = [float(np.sum(np.hypot(*np.diff(l, axis=0).T))) for l in LOOPS]
PELLETS = [(x, y, ROWS[y][x] == "o") for y in range(GH) for x in range(GW) if ROWS[y][x] in ".o"]
GATE = [(x, y) for y in range(GH) for x in range(GW) if ROWS[y][x] == "-"]

# open corridor graph for route finding
OPEN = {(x, y) for y in range(GH) for x in range(GW) if ROWS[y][x] in ".o "}


def route(waypoints):
    """tile-by-tile path through the maze visiting the waypoints in order (BFS between them, tunnel wrap included)."""
    from collections import deque

    def nbrs(p):
        x, y = p
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = ((x + dx) % GW, y + dy)
            if q in OPEN:
                yield q

    path = [waypoints[0]]
    for a, b in zip(waypoints, waypoints[1:]):
        prev = {a: None}
        dq = deque([a])
        while dq:
            c = dq.popleft()
            if c == b:
                break
            for q in nbrs(c):
                if q not in prev:
                    prev[q] = c
                    dq.append(q)
        seg = []
        c = b
        while c != a:
            seg.append(c)
            c = prev[c]
        path += seg[::-1]
    return path


# ------------------------------------------------------------------ ghosts / fruit / icons
def _ghost_defs():
    s = (A / "ghostArt.ts").read_text(encoding="utf8")
    defs = {}
    for gid in ("blinky", "pinky", "inky", "clyde"):
        blk = s[s.index(f"  {gid}: {{"):]
        blk = blk[:blk.index("\n  }")]
        g = lambda k: re.search(rf'{k}: "([^"]+)"', blk)
        eyes = [(float(a), float(b), float(c), float(d)) for a, b, c, d in re.findall(r"\{ x: ([\d.]+), y: ([\d.]+), rx: ([\d.]+), ry: ([\d.]+) \}", blk)]
        defs[gid] = dict(color=g("color").group(1), shade=g("shade").group(1), light=g("light").group(1), body=g("body").group(1), detail=g("detail").group(1),
                         lids=g("lids").group(1) if g("lids") else None, accessory=g("accessory").group(1) if g("accessory") else None,
                         split="split: true" in blk, blush="blush: true" in blk, eyes=eyes)
    return defs


GHOSTS = _ghost_defs()
_cache = {}


def _png(svg, size):
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=size, output_height=size)
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)


def ghost_sprite(gid, look=(0, 0), state="normal", size=256):
    """RGBA (BGR order) sprite of one ghost. state: normal / fright / flash / eyes."""
    key = ("g", gid, look, state, size)
    if key in _cache:
        return _cache[key]
    d = GHOSTS[gid]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">']
    fill, shade = (d["color"], d["shade"])
    if state == "fright":
        fill, shade = "#3f56d9", "#1c2a8c"
    elif state == "flash":
        fill, shade = "#f7f3e8", "#d9482f"
    if state != "eyes":
        parts.append(f'<path d="{d["body"]}" fill="{fill}" stroke="{shade}" stroke-width="3.4" stroke-linejoin="round"/>')
        if d["split"] and state == "normal":
            parts.append(f'<path d="M50 24 L86 52 L86 88 L74 88 L74 80 L62 80 L62 88 L50 88 Z" fill="{d["light"]}" opacity=".35"/>')
        parts.append(f'<path d="{d["detail"]}" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="2" stroke-linecap="round"/>')
        if d["accessory"] and state == "normal":
            parts.append(f'<path d="{d["accessory"]}" fill="{shade}"/>')
    if state in ("normal", "eyes"):
        for (x, y, rx, ry) in d["eyes"]:
            pr = min(rx, ry) * .66
            parts.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#f7f3e8"/>')
            parts.append(f'<circle cx="{x + look[0] * (rx - pr) * .95}" cy="{y + look[1] * (ry - pr) * .95}" r="{pr}" fill="#1b2a8c"/>')
        if d["lids"] and state == "normal":
            parts.append(f'<path d="{d["lids"]}" stroke="#0b0b0d" stroke-width="5" fill="none" stroke-linecap="round"/>')
        if d["blush"] and state == "normal":
            parts.append('<ellipse cx="22" cy="68" rx="6" ry="3.5" fill="#e77878" opacity=".5"/><ellipse cx="78" cy="68" rx="6" ry="3.5" fill="#e77878" opacity=".5"/>')
    else:
        parts.append(f'<circle cx="38" cy="52" r="4.6" fill="{"#d9482f" if state == "flash" else "#f7e9c7"}"/><circle cx="62" cy="52" r="4.6" fill="{"#d9482f" if state == "flash" else "#f7e9c7"}"/>')
        parts.append(f'<path d="M30 72 L38 64 L46 72 L54 64 L62 72 L70 64" fill="none" stroke="{"#d9482f" if state == "flash" else "#f7e9c7"}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>')
    parts.append("</svg>")
    out = _png("".join(parts), size)
    _cache[key] = out
    return out


def fruit_sprite(name, size=256):
    key = ("f", name, size)
    if key in _cache:
        return _cache[key]
    s = (A / "fruitArt.ts").read_text(encoding="utf8")
    blk = s[s.index(f"  {name}: ["):]
    blk = blk[:blk.index("\n  ]")]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" stroke-linecap="round" stroke-linejoin="round">']
    for m in re.finditer(r'stem\("([^"]+)"(?:, "([^"]+)")?(?:, (\d+))?\)|fillP\("([^"]+)", "([^"]+)"\)|\bc\((\d+), (\d+), (\d+), "([^"]+)"\)', blk):
        if m.group(1):
            parts.append(f'<path d="{m.group(1)}" fill="none" stroke="{m.group(2) or "#7bc16a"}" stroke-width="{m.group(3) or 6}"/>')
        elif m.group(4):
            parts.append(f'<path d="{m.group(4)}" fill="{m.group(5)}"/>')
        else:
            parts.append(f'<circle cx="{m.group(6)}" cy="{m.group(7)}" r="{m.group(8)}" fill="{m.group(9)}"/>')
    parts.append("</svg>")
    out = _png("".join(parts), size)
    _cache[key] = out
    return out


FRUITS = ["Cherries", "Strawberry", "Peach", "Apple", "Grapes", "Galaxian", "Bell", "Key"]


def icon_mask(name, size=128):
    """the repo's line icon as an alpha mask (white strokes)."""
    key = ("i", name, size)
    if key in _cache:
        return _cache[key]
    svg = (A / "icons" / f"{name}.svg").read_text(encoding="utf8").replace("currentColor", "#ffffff")
    if "stroke=" not in svg:
        svg = svg.replace("<svg", '<svg stroke="#ffffff"', 1)
    out = cairosvg.svg2png(bytestring=svg.encode(), output_width=size, output_height=size)
    im = cv2.imdecode(np.frombuffer(out, np.uint8), cv2.IMREAD_UNCHANGED)
    m = im[..., 3].astype(np.float32) / 255
    _cache[key] = m
    return m


# ------------------------------------------------------------------ fonts
FONT_DIR = HERE / "fonts"
_fonts = {}


def font(size, wght=500, italic=False):
    key = (int(size), int(wght), italic)
    if key not in _fonts:
        f = ImageFont.truetype(str(FONT_DIR / ("Inter-Italic[opsz,wght].ttf" if italic else "Inter[opsz,wght].ttf")), int(size))
        try:
            axes = f.get_variation_axes()
            vals = []
            for ax in axes:
                nm = ax["name"] if isinstance(ax["name"], str) else ax["name"].decode()
                vals.append(min(ax["maximum"], max(ax["minimum"], wght)) if "eight" in nm else min(ax["maximum"], max(ax["minimum"], size)))
            f.set_variation_by_axes(vals)
        except Exception:
            pass
        _fonts[key] = f
    return _fonts[key]


def text_mask(text, size, wght=500, italic=False, tracking=0.0, upper=False):
    """float alpha mask of a string + (ox, oy) offset of its baseline-left origin."""
    t = text.upper() if upper else text
    f = font(size, wght, italic)
    widths = [f.getlength(ch) for ch in t]
    w = int(sum(widths) + tracking * (len(t) - 1) + size)
    asc, desc = f.getmetrics()
    im = Image.new("L", (w, asc + desc + 8), 0)
    d = ImageDraw.Draw(im)
    x = size / 2
    if tracking:
        for ch, wd in zip(t, widths):
            d.text((x, 4), ch, font=f, fill=255)
            x += wd + tracking
    else:
        d.text((x, 4), t, font=f, fill=255)
    return np.asarray(im, np.float32) / 255, (size / 2, 4 + asc)
