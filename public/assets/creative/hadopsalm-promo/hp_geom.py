"""Geometry helpers for the Hadopsalm promo: flatten the app's SVG icon paths and rounded rectangles into polylines."""
import numpy as np
from svgelements import Arc, Close, Line, Move, Path as SPath


def _rect_pts(x, y, w, h, rx):
    if rx <= 0.01:
        return np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], np.float64)
    rx = min(rx, w / 2, h / 2)
    k = 7
    out = []
    for (cx, cy, a0) in ((x + w - rx, y + rx, -90), (x + w - rx, y + h - rx, 0), (x + rx, y + h - rx, 90), (x + rx, y + rx, 180)):
        a = np.radians(np.linspace(a0, a0 + 90, k))
        out.append(np.stack([cx + rx * np.cos(a), cy + rx * np.sin(a)], 1))
    return np.concatenate(out, 0)


def _path_polys(d):
    subs, cur, closed = [], [], False
    for seg in SPath(d):
        if isinstance(seg, Move):
            if len(cur) > 1:
                subs.append((np.array(cur, np.float64), closed))
            cur, closed = [(seg.end.x, seg.end.y)], False
        elif isinstance(seg, Close):
            closed = True
        elif isinstance(seg, Line):
            if not cur:
                cur = [(seg.start.x, seg.start.y)]
            cur.append((seg.end.x, seg.end.y))
        else:
            n = 16 if not isinstance(seg, Arc) else 28
            ts = np.linspace(0, 1, n)[1:]
            pts = seg.npoint(ts)
            if not cur:
                cur = [(seg.start.x, seg.start.y)]
            cur.extend((float(p[0]), float(p[1])) for p in pts)
    if len(cur) > 1:
        subs.append((np.array(cur, np.float64), closed))
    return subs
