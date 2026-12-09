import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { haptics } from "../../lib/haptics";
import { playDialSound, unlockDialSound } from "../../lib/dialSound";
import { DragTicker } from "../../lib/dragTick";
import "./AstrolabeMenu.css";

export interface DialItem {
  label: string;
  /** One plain line shown under the name when this destination is selected. */
  note: string;
  to: string;
  external?: boolean;
}

interface Props {
  items: DialItem[];
}

/* Geometry in a 400 x 400 viewBox, centred on (200, 200).
 *
 * Radial bands, from the centre out. Nothing may cross into the next band:
 *   stars   R_STARS 142, half height 10.5, up to 1.3x when selected, glint to ~158
 *   names   baseline R_TEXT 164, cap height ~7, so they end at ~171
 *   ticks   177 to 192 (stars longest), the fixed limb at 196
 */
const C = 200;
const R_STARS = 142;
const R_TEXT = 164;
const STAR_H = 10.5;
const TICK_OUTER = 192;
const TICK_STAR = 177;
const TICK_MID = 182;
const TICK_MINOR = 186;

/** Tick lines per star-to-star segment: 5 light lines, the halfway line, 5 light lines, then the next star. */
const TICKS_PER_STEP = 12;
const HALF = TICKS_PER_STEP / 2;

/* ---- The feel of the ring --------------------------------------------------------------------
 * The ring is a heavy, detented knob, not a pointer glued to the finger.
 *   RATIO       the ring turns this much per degree of finger travel (gearing): slower, more control
 *   DRAG_K/ZETA the ring is dragged by a damped spring toward the finger, so it has mass and lag
 *   LINES_PER_S the ring may pass at most this many lines a second, so every line can be felt
 *   detent()    every line is a small hill the ring dwells on; halfway lines and stars are higher
 *   SETTLE_*    after release it coasts and seats on a star with a small, slow overshoot
 */
const RATIO = 0.6;
const DRAG_K = 420;
const DRAG_ZETA = 0.95;
const SETTLE_K = 105;
const SETTLE_ZETA = 0.82;
/**
 * THE RULE THAT MAKES FEEL AND SIGHT AGREE.
 * A phone can only play a distinct click about 30 times a second. So the ring is not allowed to pass
 * more than LINES_PER_S lines a second: the speed limit is derived from the haptic rate, not the other
 * way round. Below the limit every line that passes the notch plays exactly one click, in order, at
 * the moment it passes; at the limit the ring simply cannot outrun its own clicks. Nothing is ever
 * thinned, skipped or throttled. (At 30 lines/s and 60 fps the ring moves under one line per frame.)
 */
const LINES_PER_S = 30;
/** How far (degrees) the finger's aim point may run ahead of the ring, so the ring never keeps spinning after the thumb stops. */
const MAX_LAG = 40;
/** A line that has just clicked may click again only after the ring has left it by this many lines (anti-stutter on a trembling finger). */
const REARM = 0.2;

/** Pulls a free position onto the nearest line, harder on halfway lines and hardest on stars. */
function detent(aim: number, lineDeg: number): number {
  const u = aim / lineDeg;
  const n = Math.round(u);
  const f = u - n;
  const k = (((-n % TICKS_PER_STEP) + TICKS_PER_STEP) % TICKS_PER_STEP) | 0;
  const p = k === 0 ? 2.6 : k === HALF ? 2.0 : 1.5;
  const a = Math.min(1, Math.abs(f) * 2);
  return (n + (Math.sign(f) * Math.pow(a, p)) / 2) * lineDeg;
}

/** A four-point gem, cut into eight triangular facets around the centre. Centred on (0, 0). */
const GEM_FACETS = (() => {
  const h = STAR_H;
  const w = h * 0.27;
  const v: Array<[number, number]> = [
    [0, -h],
    [w, -w],
    [h, 0],
    [w, w],
    [0, h],
    [-w, w],
    [-h, 0],
    [-w, -w],
  ];
  return v.map((pt0, i) => {
    const q = v[(i + 1) % v.length] as [number, number];
    return `M0 0L${pt0[0].toFixed(2)} ${pt0[1].toFixed(2)}L${q[0].toFixed(2)} ${q[1].toFixed(2)}Z`;
  });
})();
const GEM_OUTLINE = (() => {
  const h = STAR_H;
  const w = h * 0.27;
  return `M0 ${-h}L${w} ${-w}L${h} 0L${w} ${w}L0 ${h}L${-w} ${w}L${-h} 0L${-w} ${-w}Z`;
})();
const GLINT = STAR_H * 1.2;

/** One cut star: facets with their own tones, a hairline edge, and (when selected) a glint. */
function Gem({ glint = true }: { glint?: boolean }) {
  return (
    <>
      {GEM_FACETS.map((d, i) => (
        <path key={i} className={`gem-f gem-f${i}`} d={d} />
      ))}
      <path className="gem-edge" d={GEM_OUTLINE} />
      {glint && (
        <path className="gem-glint" d={`M${-GLINT} 0H${GLINT}M0 ${-GLINT}V${GLINT}`} />
      )}
    </>
  );
}

/**
 * The iPhone haptic. iOS 26.5+ only plays the system tick when the user's own tap lands on a
 * label for a native switch, so this transparent label sits over whatever should tick when
 * tapped. The real tap becomes a trusted click, the label forwards it to the hidden switch, and
 * the click on the switch is stopped so the handler runs once. Harmless on other platforms.
 */
function TapSwitch({
  className,
  style,
  onTap,
}: {
  className: string;
  style?: React.CSSProperties;
  onTap: () => void;
}) {
  return (
    <label className={className} style={style} aria-hidden="true" onClick={onTap}>
      <input type="checkbox" {...{ switch: "" }} tabIndex={-1} className="dial-switch" onClick={(e) => e.stopPropagation()} />
    </label>
  );
}

/** Hit area of one star: a wedge of the ring, so a tap anywhere near a star picks it. */
const wedge = (stepDeg: number) => {
  const half = Math.tan(rad(stepDeg / 2));
  const inner = 15 * half; // percent of the dial's width, at 30% of the radius
  return `polygon(${(50 - inner).toFixed(2)}% 35%, ${(50 - 50 * half).toFixed(2)}% 0%, ${(50 + 50 * half).toFixed(2)}% 0%, ${(50 + inner).toFixed(2)}% 35%)`;
};

const rad = (deg: number) => (deg * Math.PI) / 180;
const pt = (angleFromTop: number, r: number) => ({
  x: C + Math.sin(rad(angleFromTop)) * r,
  y: C - Math.cos(rad(angleFromTop)) * r,
});
const wrap180 = (d: number) => ((((d + 180) % 360) + 360) % 360) - 180;
const f2 = (v: number) => v.toFixed(2);

/**
 * The astrolabe.
 *
 * One small rotating ring sits at the bottom of the screen. Opening it
 * spreads a full brass-style dial across the page: the seven destinations are
 * stars on a ring you turn with your thumb. Whatever star reaches the notch at
 * the top is selected and named in the centre; tap the name to go there.
 * Dragging, flicking, tapping a star, the mouse wheel and the arrow keys all
 * turn the same ring, which settles on a star with a small magnetic overshoot.
 */
export default function AstrolabeMenu({ items }: Props) {
  const n = items.length;
  const step = 360 / n;
  const navigate = useNavigate();

  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [turned, setTurned] = useState(false);

  const reteRef = useRef<SVGGElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const activeRef = useRef(0);
  const wheelLock = useRef(0);
  const m = useRef({ rot: 0, aim: 0, target: 0, vel: 0, raf: 0, last: 0, dragging: false, quiet: false });
  const tapRingRef = useRef<HTMLDivElement>(null);
  const ticker = useRef<DragTicker | null>(null);
  const tapStarRef = useRef<(x: number, y: number) => void>(() => undefined);
  const prevLine = useRef(0); // the ring's position in lines at the last frame
  const lineDeg = step / TICKS_PER_STEP;
  const motion = useRef({ rot: 0, t: 0, speed: 0 }); // measured angular speed, deg/s
  const lastFelt = useRef({ line: Number.NaN, armed: true });
  const maxSpeed = LINES_PER_S * (360 / n / TICKS_PER_STEP); // deg/s the ring may turn: the haptic rate in degrees
  const drag = useRef({ id: -1, lastAngle: 0, lastT: 0, vel: 0, dist: 0, x: 0, y: 0 });

  /* ---------------------------------------------------------------- */
  /* Static artwork                                                    */
  /* ---------------------------------------------------------------- */

  // One tick line every step/12 degrees: a long one on each star, a medium one halfway, light ones between.
  // Drawn as three paths so the three kinds can differ in weight as well as length, and so each drawn line
  // is exactly one line the haptics count.
  const ticks = useMemo(() => {
    let minor = "";
    let mid = "";
    let star = "";
    const total = n * TICKS_PER_STEP;
    for (let k = 0; k < total; k++) {
      const a = (k * step) / TICKS_PER_STEP;
      const r = k % TICKS_PER_STEP === 0 ? TICK_STAR : k % HALF === 0 ? TICK_MID : TICK_MINOR;
      const p1 = pt(a, r);
      const p2 = pt(a, TICK_OUTER);
      const d = `M${f2(p1.x)} ${f2(p1.y)}L${f2(p2.x)} ${f2(p2.y)}`;
      if (k % TICKS_PER_STEP === 0) star += d;
      else if (k % HALF === 0) mid += d;
      else minor += d;
    }
    return { minor, mid, star };
  }, [n, step]);

  const constellation = useMemo(
    () =>
      items
        .map((_, i) => {
          const p = pt(i * step, R_STARS);
          return `${f2(p.x)},${f2(p.y)}`;
        })
        .join(" "),
    [items, step],
  );

  const lesser = useMemo(() => items.map((_, i) => pt(i * step + step / 2, R_STARS)), [items, step]);

  /* ---------------------------------------------------------------- */
  /* Motion                                                            */
  /* ---------------------------------------------------------------- */

  /**
   * One haptic event per line that passes the notch, in order, nothing merged or dropped. Line k is
   * under the notch exactly when the ring's position in lines equals k, so a click fires when the
   * position crosses an integer: light click for each light line, firmer click on the halfway line,
   * a seated double knock on a star. Silent while the dial winds open.
   */
  const feel = useCallback(
    (from: number, to: number, speed: number) => {
      const up = to > from;
      const lo = Math.min(from, to);
      const hi = Math.max(from, to);
      const first = Math.floor(lo) + 1; // lines in (lo, hi]
      const last = Math.floor(hi);
      for (let i = 0; i <= last - first; i++) {
        const b = up ? first + i : last - i; // in the order the ring met them
        const f = lastFelt.current;
        if (f.line === b && !f.armed) continue;
        lastFelt.current = { line: b, armed: false };
        const r = ((b % TICKS_PER_STEP) + TICKS_PER_STEP) % TICKS_PER_STEP;
        const kind = r === 0 ? "detent" : r === HALF ? "mark" : "tick";
        haptics.tick(kind, speed);
        // iPhone on iOS 26.5+: the switch under the finger flips once per line (twice for a seated star).
        ticker.current?.request(kind === "detent" ? 2 : 1);
        // Sound stands in wherever nothing can be felt: desktop, or an iPhone with no finger on the switch.
        if (!haptics.scripted && !(ticker.current?.isActive && ticker.current.confirmed)) playDialSound(kind, speed);
      }
    },
    [],
  );

  const paint = useCallback(() => {
    const s = m.current;
    const deg = `rotate(${s.rot.toFixed(3)} ${C} ${C})`;
    reteRef.current?.setAttribute("transform", deg);
    if (tapRingRef.current) tapRingRef.current.style.transform = `rotate(${s.rot.toFixed(3)}deg)`;
    const nowMs = performance.now();
    const mo = motion.current;
    const dtMs = Math.max(1, nowMs - mo.t);
    mo.speed = mo.speed * 0.55 + ((Math.abs(s.rot - mo.rot) / dtMs) * 1000) * 0.45;
    mo.rot = s.rot;
    mo.t = nowMs;
    // Position in lines: line k sits under the notch exactly when this equals k.
    const pos = -s.rot / lineDeg;
    const lf = lastFelt.current;
    if (!lf.armed && Math.abs(pos - lf.line) >= REARM) lf.armed = true;
    if (pos !== prevLine.current) {
      if (!s.quiet) feel(prevLine.current, pos, Math.min(1, mo.speed / maxSpeed));
      prevLine.current = pos;
    }
    const idx = ((Math.round(-s.rot / step) % n) + n) % n;
    if (idx !== activeRef.current) {
      activeRef.current = idx;
      setActive(idx);
    }
  }, [n, step, feel, lineDeg, maxSpeed]);

  const run = useCallback(() => {
    const s = m.current;
    if (s.raf) return;
    s.last = performance.now();
    const frame = (now: number) => {
      const dt = Math.min(0.033, (now - s.last) / 1000);
      s.last = now;
      if (s.dragging) {
        // Heavy follow: the ring is dragged toward the (detented) finger position by a damped spring,
        // so it has mass, lags a little, and cannot be whipped faster than the haptic rate allows.
        const goal = detent(s.aim, lineDeg);
        const damp = 2 * DRAG_ZETA * Math.sqrt(DRAG_K);
        for (let i = 0; i < 2; i++) {
          s.vel += (DRAG_K * (goal - s.rot) - damp * s.vel) * (dt / 2);
          s.vel = Math.max(-maxSpeed, Math.min(maxSpeed, s.vel));
          s.rot += s.vel * (dt / 2);
        }
        s.aim = Math.max(s.rot - MAX_LAG, Math.min(s.rot + MAX_LAG, s.aim));
        s.target = s.rot;
      } else {
        // Slow, slightly underdamped settle onto the star: a small overshoot that rocks back.
        const damp = 2 * SETTLE_ZETA * Math.sqrt(SETTLE_K);
        for (let i = 0; i < 2; i++) {
          s.vel += (SETTLE_K * (s.target - s.rot) - damp * s.vel) * (dt / 2);
          // The wind-in on opening is silent theatre and may spin freely; anything the thumb can feel obeys the limit.
          if (!s.quiet) s.vel = Math.max(-maxSpeed, Math.min(maxSpeed, s.vel));
          s.rot += s.vel * (dt / 2);
        }
        if (Math.abs(s.target - s.rot) < 0.03 && Math.abs(s.vel) < 0.2) {
          s.rot = s.target;
          s.vel = 0;
          s.raf = 0;
          s.quiet = false;
          paint();
          return;
        }
      }
      paint();
      s.raf = requestAnimationFrame(frame);
    };
    s.raf = requestAnimationFrame(frame);
  }, [paint, lineDeg, maxSpeed]);

  /** Turn so star `i` lands under the notch, by the shortest way round. */
  const snapTo = useCallback(
    (i: number) => {
      const s = m.current;
      const base = -i * step;
      s.target = base + Math.round((s.rot - base) / 360) * 360;
      run();
    },
    [step, run],
  );

  const nudge = useCallback(
    (dir: 1 | -1) => {
      const s = m.current;
      const cur = Math.round(-s.target / step);
      s.target = -(cur + dir) * step;
      s.quiet = false;
      setTurned(true);
      run();
    },
    [step, run],
  );

  /* ---------------------------------------------------------------- */
  /* Open / close                                                      */
  /* ---------------------------------------------------------------- */

  const close = useCallback((returnFocus = true) => {
    setOpen(false);
    if (returnFocus) triggerRef.current?.focus({ preventScroll: true });
  }, []);

  const toggle = () => {
    haptics.tick("tap");
    unlockDialSound(); // audio may only start inside a real tap on iOS
    if (open) {
      close();
      return;
    }
    // Wind the ring in from a spin so opening feels mechanical, not a fade.
    const s = m.current;
    s.rot = s.target + 150;
    s.vel = 0;
    s.quiet = true; // the wind-in is theatre, not something the thumb did
    setOpen(true);
    run();
  };

  const go = useCallback(
    (item: DialItem) => {
      if (item.external) {
        window.open(item.to, "_blank", "noopener,noreferrer");
        close(false);
        return;
      }
      close(false);
      window.setTimeout(() => navigate(item.to), 240);
    },
    [close, navigate],
  );

  useEffect(() => {
    document.body.classList.toggle("dial-open", open);
    if (!open) return;
    const t = window.setTimeout(() => {
      // Focus the star the ring is settling on (not whichever one is passing the notch mid-spin).
      const idx = ((Math.round(-m.current.target / step) % n) + n) % n;
      listRef.current?.querySelectorAll<HTMLAnchorElement>("a")[idx]?.focus({ preventScroll: true });
    }, 420);
    return () => window.clearTimeout(t);
  }, [open, n, step]);

  // iPhone on iOS 26.5+ only: a switch under the finger turns a drag into haptic ticks.
  useEffect(() => {
    const host = stageRef.current;
    if (!host || !haptics.tapOnly) return;
    const t = new DragTicker({ host, onTap: (x, y) => tapStarRef.current(x, y) });
    ticker.current = t;
    return () => {
      t.destroy();
      ticker.current = null;
    };
  }, []);

  useEffect(() => {
    const s = m.current;
    return () => {
      document.body.classList.remove("dial-open");
      cancelAnimationFrame(s.raf);
      s.raf = 0;
    };
  }, []);

  /* ---------------------------------------------------------------- */
  /* Gestures                                                          */
  /* ---------------------------------------------------------------- */

  const angleOf = (clientX: number, clientY: number) => {
    const r = stageRef.current?.getBoundingClientRect();
    if (!r) return 0;
    return (Math.atan2(clientY - (r.top + r.height / 2), clientX - (r.left + r.width / 2)) * 180) / Math.PI;
  };

  const onPointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    const s = m.current;
    s.dragging = true;
    s.quiet = false;
    s.aim = s.rot;
    s.vel = 0;
    const d = drag.current;
    d.id = e.pointerId;
    d.lastAngle = angleOf(e.clientX, e.clientY);
    d.lastT = performance.now();
    d.vel = 0;
    d.dist = 0;
    d.x = e.clientX;
    d.y = e.clientY;
    run();
  };

  const onPointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (d.id !== e.pointerId) return;
    const s = m.current;
    d.dist += Math.hypot(e.clientX - d.x, e.clientY - d.y);
    d.x = e.clientX;
    d.y = e.clientY;
    ticker.current?.move(e.clientX, e.clientY);
    // A still finger is a tap, and a tap must reach the haptic label under it. So the stage
    // only captures the pointer once the finger has really started to drag.
    if (d.dist < 6) return;
    // A touch that began on the haptic switch must not be captured, or WebKit stops tracking it.
    if (!ticker.current?.isActive && !e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.setPointerCapture(e.pointerId);
    const a = angleOf(e.clientX, e.clientY);
    const delta = wrap180(a - d.lastAngle);
    const now = performance.now();
    const dt = Math.max(1, now - d.lastT) / 1000;
    d.vel = d.vel * 0.7 + (delta / dt) * 0.3;
    d.lastAngle = a;
    d.lastT = now;
    // The finger only moves the aim point; the heavy ring follows it (see run()).
    s.aim += delta * RATIO;
  };

  const onPointerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (d.id !== e.pointerId) return;
    d.id = -1;
    const s = m.current;
    s.dragging = false;
    ticker.current?.end();
    // Release: a flick keeps spinning a little, then lands on the nearest star.
    const projected = s.rot + Math.max(-maxSpeed, Math.min(maxSpeed, s.vel)) * 0.2;
    s.target = -Math.round(-projected / step) * step;
    if (d.dist >= 6) setTurned(true);
    run();
  };

  /** A real tap on a star's wedge: select it, or enter it if it is already selected. */
  const onTapStar = (i: number) => {
    if (drag.current.dist >= 6) return; // the end of a drag, not a tap
    haptics.tick("tap");
    if (i === activeRef.current) {
      const item = items[i];
      if (item) go(item);
      return;
    }
    setTurned(true);
    m.current.quiet = false;
    snapTo(i);
  };

  /** A tap on the haptic switch (iPhone 26.5+): pick the star nearest the finger, ignoring the dead centre. */
  tapStarRef.current = (x: number, y: number) => {
    const r = stageRef.current?.getBoundingClientRect();
    if (!r) return;
    const dx = x - (r.left + r.width / 2);
    const dy = y - (r.top + r.height / 2);
    const radius = Math.hypot(dx, dy) / (r.width / 2);
    if (radius < 0.3 || radius > 1.08) return;
    const tapAngle = (Math.atan2(dy, dx) * 180) / Math.PI + 90;
    let best = 0;
    let bestDiff = Infinity;
    for (let i = 0; i < n; i++) {
      const diff = Math.abs(wrap180(tapAngle - (i * step + m.current.rot)));
      if (diff < bestDiff) {
        bestDiff = diff;
        best = i;
      }
    }
    onTapStar(best);
  };

  /** Keyboard focus moving to another link turns the dial there. Focus on the star already chosen changes nothing. */
  const onLinkFocus = (i: number) => {
    const s = m.current;
    if (i === ((Math.round(-s.target / step) % n) + n) % n) return;
    s.quiet = false;
    snapTo(i);
  };

  const onWheel = (e: React.WheelEvent) => {
    const now = performance.now();
    if (now - wheelLock.current < 140 || Math.abs(e.deltaY) + Math.abs(e.deltaX) < 4) return;
    wheelLock.current = now;
    nudge(e.deltaY + e.deltaX > 0 ? 1 : -1);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      e.preventDefault();
      close();
    } else if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      nudge(1);
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      nudge(-1);
    }
  };

  const current = items[active] ?? items[0];
  if (!current) return null;

  const linkProps = (item: DialItem) =>
    item.external
      ? { target: "_blank", rel: "noopener noreferrer", onClick: () => close(false) }
      : {
          onClick: (e: React.MouseEvent) => {
            e.preventDefault();
            go(item);
          },
        };

  const arrow = (
    <svg className="dial-arrow" viewBox="0 0 16 16" aria-hidden="true">
      <path d="M3 3h10v10h-2V6.414L3.707 13.707 2.293 12.293 9.586 5H3V3z" />
    </svg>
  );

  return (
    <div className="astro">
      <div
        id="dial-overlay"
        className={`dial-overlay${open ? " open" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-label="Site navigation"
        inert={!open}
        onKeyDown={onKeyDown}
        onWheel={onWheel}
      >
        <div className="dial-wrap">
          <div
            ref={stageRef}
            className="dial-stage"
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
            onPointerCancel={onPointerUp}
          >
            <svg className="dial-svg" viewBox="0 0 400 400" aria-hidden="true" focusable="false">
              <defs>
                <linearGradient id="dial-diamond" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stopColor="#4a6b86" />
                  <stop offset="0.3" stopColor="#94bcd8" />
                  <stop offset="0.5" stopColor="#f4fbff" />
                  <stop offset="0.66" stopColor="#cfe6f5" />
                  <stop offset="0.85" stopColor="#6f95b3" />
                  <stop offset="1" stopColor="#4a6b86" />
                </linearGradient>
                <path id="dial-name-path" d={`M${C} ${C + R_TEXT} A${R_TEXT} ${R_TEXT} 0 0 1 ${C} ${C - R_TEXT} A${R_TEXT} ${R_TEXT} 0 0 1 ${C} ${C + R_TEXT}`} />
              </defs>

              {/* The fixed limb: outer ring and degree scale */}
              <circle className="dial-ring dial-ring-limb" cx={C} cy={C} r="196" />
              <circle className="dial-ring dial-ring-inner" cx={C} cy={C} r="104" />

              {/* The notch the selected star settles under */}
              <path className="dial-notch" d="M200 17 L193.5 3 L206.5 3 Z" />
              <path className="dial-notch-line" d="M200 20 V23" />

              {/* The turning ring (the rete) */}
              <g ref={reteRef}>
                <path className="dial-ticks dial-ticks-minor" d={ticks.minor} />
                <path className="dial-ticks dial-ticks-mid" d={ticks.mid} />
                <path className="dial-ticks dial-ticks-star" d={ticks.star} />
                <circle className="dial-ring dial-ring-stars" cx={C} cy={C} r={R_STARS} />
                <polygon className="dial-constellation" points={constellation} />
                {lesser.map((p, i) => (
                  <circle key={i} className="dial-lesser" cx={p.x} cy={p.y} r="1.6" />
                ))}
                {items.map((item, i) => (
                  <g key={item.label}>
                    <text className={`dial-name${i === active ? " is-active" : ""}`} textAnchor="middle">
                      <textPath href="#dial-name-path" startOffset={`${((50.11 + (i * step) / 3.6) % 100).toFixed(3)}%`}>
                        {item.label}
                      </textPath>
                    </text>
                    <g transform={`rotate(${i * step} ${C} ${C})`}>
                      <g transform={`translate(${C} ${C - R_STARS})`}>
                        <g className={`dial-star${i === active ? " is-active" : ""}`}>
                          <Gem />
                        </g>
                      </g>
                    </g>
                  </g>
                ))}
              </g>
            </svg>

            <div ref={tapRingRef} className={haptics.tapOnly ? "dial-taps dial-taps--off" : "dial-taps"}>
              {items.map((item, i) => (
                <TapSwitch
                  key={item.label}
                  className="dial-tap"
                  style={{ transform: `rotate(${i * step}deg)`, clipPath: wedge(step) }}
                  onTap={() => onTapStar(i)}
                />
              ))}
            </div>

            <div className="dial-center">
              <div key={active} className="dial-readout">
                <span className="dial-label-wrap">
                  <span className="dial-label" aria-hidden="true">
                    {current.label}
                    {arrow}
                  </span>
                  <TapSwitch
                    className="dial-tap-label"
                    onTap={() => {
                      haptics.tick("tap");
                      go(current);
                    }}
                  />
                </span>
                <p className="dial-note">{current.note}</p>
              </div>
            </div>
          </div>

          <p className={`dial-hint${turned ? " gone" : ""}`} aria-hidden="true">
            Turn the ring. Tap the name to enter.
          </p>
        </div>

        {/* Real links for keyboards and screen readers; focusing one turns the dial to it. */}
        <nav aria-label="Site pages">
          <ul ref={listRef} className="dial-sr">
            {items.map((item, i) => (
              <li key={item.label}>
                {item.external ? (
                  <a href={item.to} onFocus={() => onLinkFocus(i)} {...linkProps(item)}>
                    {item.label}
                  </a>
                ) : (
                  <Link to={item.to} onFocus={() => onLinkFocus(i)} {...linkProps(item)}>
                    {item.label}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </nav>
      </div>

      <div className="dial-trigger-wrap">
        <div className="dial-trigger-stack">
        <button
          ref={triggerRef}
          type="button"
          className="dial-trigger"
          aria-expanded={open}
          aria-controls="dial-overlay"
          aria-label={open ? "Close navigation" : "Open navigation"}
          onClick={toggle}
        >
          <svg viewBox="0 0 48 48" aria-hidden="true" focusable="false">
            <circle className="dt-ring" cx="24" cy="24" r="21.5" />
            <g className="dt-orbit">
              {items.map((_, i) => {
                const p = pt(i * step, 21.5);
                return <circle key={i} className="dt-dot" cx={p.x - C + 24} cy={p.y - C + 24} r={i === 0 ? 1.9 : 1.2} />;
              })}
            </g>
            <g transform="translate(24 24) scale(1.05)">
              <g className="dt-star">
                <Gem glint={false} />
              </g>
            </g>
            <path className="dt-x" d="M17.5 17.5 L30.5 30.5 M30.5 17.5 L17.5 30.5" />
          </svg>
        </button>
        <TapSwitch className="dial-trigger-hit" onTap={toggle} />
        </div>
        <span className="dial-trigger-caption" aria-hidden="true">
          {open ? "Close" : "Navigate"}
        </span>
      </div>
    </div>
  );
}
