"""Tiny drop-in for cairosvg.svg2png (no cairo in this sandbox). Supports the SVG subset the game art uses:
path (M L H V C S Q T A Z, abs+rel), circle, ellipse, rect, g with inherited fill/stroke/opacity. 4x supersampled."""
import math, re
import numpy as np, cv2

def _col(c):
    if c is None or c == 'none': return None
    c = c.strip()
    if c.startswith('#'):
        if len(c) == 4: c = '#' + ''.join(ch*2 for ch in c[1:])
        return tuple(int(c[i:i+2], 16) for i in (1, 3, 5))
    return {'white': (255,255,255), 'black': (0,0,0)}.get(c, (255,255,255))

def _arc(p0, rx, ry, phi, fa, fs, p1, n=24):
    (x1, y1), (x2, y2) = p0, p1
    if rx == 0 or ry == 0: return [p1]
    rx, ry = abs(rx), abs(ry); ph = math.radians(phi); c, s = math.cos(ph), math.sin(ph)
    dx, dy = (x1-x2)/2, (y1-y2)/2
    x1p, y1p = c*dx+s*dy, -s*dx+c*dy
    lam = x1p**2/rx**2 + y1p**2/ry**2
    if lam > 1: rx *= math.sqrt(lam); ry *= math.sqrt(lam)
    num = rx*rx*ry*ry - rx*rx*y1p*y1p - ry*ry*x1p*x1p
    den = rx*rx*y1p*y1p + ry*ry*x1p*x1p
    co = math.sqrt(max(0, num/den)) if den else 0
    if fa == fs: co = -co
    cxp, cyp = co*rx*y1p/ry, -co*ry*x1p/rx
    cx, cy = c*cxp - s*cyp + (x1+x2)/2, s*cxp + c*cyp + (y1+y2)/2
    ang = lambda ux, uy, vx, vy: math.atan2(ux*vy-uy*vx, ux*vx+uy*vy)
    t1 = ang(1, 0, (x1p-cxp)/rx, (y1p-cyp)/ry)
    dt = ang((x1p-cxp)/rx, (y1p-cyp)/ry, (-x1p-cxp)/rx, (-y1p-cyp)/ry)
    if not fs and dt > 0: dt -= 2*math.pi
    if fs and dt < 0: dt += 2*math.pi
    out = []
    for i in range(1, n+1):
        t = t1 + dt*i/n
        out.append((cx + rx*math.cos(t)*c - ry*math.sin(t)*s, cy + rx*math.cos(t)*s + ry*math.sin(t)*c))
    return out

def _path(d):
    toks = re.findall(r'[MmLlHhVvCcSsQqTtAaZz]|-?\d*\.?\d+(?:[eE][-+]?\d+)?', d)
    subs, cur, i, cmd = [], [], 0, None
    x = y = sx = sy = 0.0; lc = None; lq = None
    def num():
        nonlocal i
        v = float(toks[i]); i += 1; return v
    while i < len(toks):
        if re.match(r'[A-Za-z]', toks[i]): cmd = toks[i]; i += 1
        elif cmd in 'Mm': cmd = 'L' if cmd == 'M' else 'l'
        rel = cmd.islower(); C = cmd.upper()
        if C == 'Z':
            if cur: subs.append((cur, True))
            cur = []; x, y = sx, sy; lc = lq = None; continue
        if C == 'M':
            if cur: subs.append((cur, False))
            a, b = num(), num(); x, y = (x+a, y+b) if rel else (a, b); sx, sy = x, y; cur = [(x, y)]
        elif C == 'L':
            a, b = num(), num(); x, y = (x+a, y+b) if rel else (a, b); cur.append((x, y))
        elif C == 'H':
            a = num(); x = x+a if rel else a; cur.append((x, y))
        elif C == 'V':
            a = num(); y = y+a if rel else a; cur.append((x, y))
        elif C in 'CS':
            if C == 'C': x1, y1 = num(), num()
            else: x1, y1 = (2*x-lc[0], 2*y-lc[1]) if lc else (x, y); 
            if C == 'C' and rel: x1 += x; y1 += y
            x2, y2, x3, y3 = num(), num(), num(), num()
            if rel: x2 += x; y2 += y; x3 += x; y3 += y
            for k in range(1, 17):
                t = k/16; u = 1-t
                cur.append((u**3*x+3*u*u*t*x1+3*u*t*t*x2+t**3*x3, u**3*y+3*u*u*t*y1+3*u*t*t*y2+t**3*y3))
            lc = (x2, y2); x, y = x3, y3; continue
        elif C in 'QT':
            if C == 'Q':
                x1, y1 = num(), num()
                if rel: x1 += x; y1 += y
            else: x1, y1 = (2*x-lq[0], 2*y-lq[1]) if lq else (x, y)
            x2, y2 = num(), num()
            if rel: x2 += x; y2 += y
            for k in range(1, 13):
                t = k/12; u = 1-t
                cur.append((u*u*x+2*u*t*x1+t*t*x2, u*u*y+2*u*t*y1+t*t*y2))
            lq = (x1, y1); x, y = x2, y2; lc = None; continue
        elif C == 'A':
            rx, ry, ph, fa, fs, a, b = (num() for _ in range(7))
            if rel: a += x; b += y
            cur += _arc((x, y), rx, ry, ph, int(fa), int(fs), (a, b)); x, y = a, b
        lc = lq = None
    if cur: subs.append((cur, False))
    return subs

def _attrs(tag):
    return dict(re.findall(r'([\w:-]+)="([^"]*)"', tag))

def svg2png(bytestring=None, output_width=128, output_height=128, **kw):
    svg = bytestring.decode() if isinstance(bytestring, bytes) else bytestring
    svg = re.sub(r'<style.*?</style>', '', svg, flags=re.S)
    root = _attrs(re.search(r'<svg[^>]*>', svg).group(0))
    vb = [float(v) for v in root.get('viewBox', '0 0 100 100').replace(',', ' ').split()]
    SS = 4; W, H = output_width*SS, output_height*SS
    sc = min(W/vb[2], H/vb[3]); ox = (W-vb[2]*sc)/2 - vb[0]*sc; oy = (H-vb[3]*sc)/2 - vb[1]*sc
    P = lambda p: (p[0]*sc+ox, p[1]*sc+oy)
    canvas = np.zeros((H, W, 4), np.float32)   # premultiplied RGBA
    stack = [dict(fill='#000000', stroke=None, sw=1.0, op=1.0, fop=1.0, sop=1.0, cap='butt')]
    stack[0].update({k: root[k] for k in ('fill', 'stroke') if k in root})
    def merge(par, a):
        s = dict(par)
        if 'fill' in a: s['fill'] = a['fill']
        if 'stroke' in a: s['stroke'] = a['stroke']
        if 'stroke-width' in a: s['sw'] = float(a['stroke-width'])
        if 'opacity' in a: s['op'] = par['op']*float(a['opacity'])
        if 'fill-opacity' in a: s['fop'] = float(a['fill-opacity'])
        if 'stroke-opacity' in a: s['sop'] = float(a['stroke-opacity'])
        if 'stroke-linecap' in a: s['cap'] = a['stroke-linecap']
        return s
    def blit(mask, rgb, al):
        m = (mask.astype(np.float32)/255*al)[..., None]
        col = np.array(rgb, np.float32)[None, None, :]/255
        canvas[..., :3] = canvas[..., :3]*(1-m) + col*m
        canvas[..., 3:] = canvas[..., 3:]*(1-m) + m
    def draw(subs, st):
        f, s = _col(st['fill']), _col(st['stroke'])
        if f is not None:
            m = np.zeros((H, W), np.uint8)
            polys = [np.round(np.array([P(p) for p in pts])*16).astype(np.int32) for pts, _ in subs if len(pts) > 2]
            if polys: cv2.fillPoly(m, polys, 255, lineType=cv2.LINE_AA, shift=4); blit(m, f, st['op']*st['fop'])
        if s is not None and st['sw'] > 0:
            m = np.zeros((H, W), np.uint8); th = max(1, int(round(st['sw']*sc)))
            for pts, closed in subs:
                a = np.round(np.array([P(p) for p in pts])*16).astype(np.int32)
                cv2.polylines(m, [a], closed, 255, th, cv2.LINE_AA, shift=4)
            blit(m, s, st['op']*st['sop'])
    for mt in re.finditer(r'<(/?)(g|path|circle|ellipse|rect|line|polyline)\b([^>]*?)(/?)>', svg):
        close, tag, body, selfc = mt.groups()
        if tag == 'g':
            if close: stack.pop()
            else: stack.append(merge(stack[-1], _attrs(body)))
            continue
        a = _attrs(body); st = merge(stack[-1], a)
        if tag == 'path': subs = _path(a.get('d', ''))
        elif tag in ('circle', 'ellipse'):
            cx, cy = float(a.get('cx', 0)), float(a.get('cy', 0))
            rx = float(a.get('r', a.get('rx', 0))); ry = float(a.get('r', a.get('ry', 0)))
            subs = [([(cx+rx*math.cos(t), cy+ry*math.sin(t)) for t in np.linspace(0, 2*math.pi, 73)], True)]
        elif tag == 'rect':
            x0, y0, w, h = (float(a.get(k, 0)) for k in ('x', 'y', 'width', 'height'))
            subs = [([(x0, y0), (x0+w, y0), (x0+w, y0+h), (x0, y0+h)], True)]
        elif tag in ('line', 'polyline'):
            if tag == 'line': subs = [([(float(a['x1']), float(a['y1'])), (float(a['x2']), float(a['y2']))], False)]
            else:
                v = [float(t) for t in re.findall(r'-?\d*\.?\d+', a.get('points', ''))]; subs = [(list(zip(v[::2], v[1::2])), False)]
        else: continue
        draw(subs, st)
    al = canvas[..., 3:]
    rgb = np.where(al > 1e-4, canvas[..., :3]/np.maximum(al, 1e-4), 0)
    out = np.dstack([rgb, al])
    out = cv2.resize(out, (output_width, output_height), interpolation=cv2.INTER_AREA)
    # un-premultiply after resize is wrong for premult; resize was on straight color, acceptable at edges
    out = np.clip(out*255, 0, 255).astype(np.uint8)
    out = out[..., [2, 1, 0, 3]]   # BGRA for cv2.imencode
    return cv2.imencode('.png', out)[1].tobytes()
