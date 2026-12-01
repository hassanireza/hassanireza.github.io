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

/* Geometry in a 400 x 400 viewBox, centred on (200, 200). */
const C = 200;
/** Degrees per second at which the dial counts as "fast" (clicks tighten and lighten up to here). */
const FAST_DEG_PER_S = 540;
const R_STARS = 150;
const R_TEXT = 166;
const STAR = "M200 36 C201.2 44 203 47.2 214 50 C203 52.8 201.2 56 200 64 C198.8 56 197 52.8 186 50 C197 47.2 198.8 44 200 36Z";

/** Tick lines per star-to-star segment. A star sits on every 12th line, so detents line up exactly. */
const TICKS_PER_STEP = 12;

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
  const m = useRef({ rot: 0, target: 0, vel: 0, raf: 0, last: 0, dragging: false, quiet: false });
  const tapRingRef = useRef<HTMLDivElement>(null);
  const ticker = useRef<DragTicker | null>(null);
  const tapStarRef = useRef<(x: number, y: number) => void>(() => undefined);
  const lastLine = useRef(0);
  const motion = useRef({ rot: 0, t: 0, speed: 0 }); // measured angular speed, deg/s
  const lastFelt = useRef({ line: Number.NaN, at: 0 });
  const drag = useRef({ id: -1, lastAngle: 0, lastT: 0, vel: 0, dist: 0, x: 0, y: 0 });

  /* ---------------------------------------------------------------- */
  /* Static artwork                                                    */
  /* ---------------------------------------------------------------- */

  // One tick line every step/12 degrees: long on each star, medium halfway between, short between.
  const ticks = useMemo(() => {
    let d = "";
    const total = n * TICKS_PER_STEP;
    for (let k = 0; k < total; k++) {
      const a = (k * step) / TICKS_PER_STEP;
      const inner = k % TICKS_PER_STEP === 0 ? 172 : k % (TICKS_PER_STEP / 2) === 0 ? 178 : 184;
      const p1 = pt(a, inner);
      const p2 = pt(a, 192);
      d += `M${f2(p1.x)} ${f2(p1.y)}L${f2(p2.x)} ${f2(p2.y)}`;
    }
    return d;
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

  /** Plays the strongest line that passed the notch since the last frame. Silent while the dial winds open. */
  const feel = useCallback(
    (from: number, to: number, speed: number) => {
      const lo = Math.min(from, to) + 1;
      const hi = Math.max(from, to);
      let kind: "tick" | "mark" | "detent" = "tick";
      let line = hi;
      for (let b = hi; b >= lo && b > hi - TICKS_PER_STEP * 2; b--) {
        const r = ((b % TICKS_PER_STEP) + TICKS_PER_STEP) % TICKS_PER_STEP;
        if (r === 0) {
          kind = "detent";
          line = b;
          break;
        }
        if (r === TICKS_PER_STEP / 2 && kind === "tick") {
          kind = "mark";
          line = b;
        }
      }
      // A spring that overshoots a line and rebounds must click it once, not three times.
      const now = performance.now();
      const f = lastFelt.current;
      if (f.line === line && now - f.at < 380) return;
      lastFelt.current = { line, at: now };
      haptics.tick(kind, speed);
      // iPhone on iOS 26.5+: the switch under the finger flips once per line (twice for a seated star).
      ticker.current?.request(kind === "detent" ? 2 : 1);
      // Sound stands in wherever nothing can be felt: desktop, or an iPhone whose switch has not flipped yet.
      if (!haptics.scripted && !ticker.current?.confirmed) playDialSound(kind, speed);
    },
    [],
  );

  const paint = useCallback(() => {
    const s = m.current;
    const deg = `rotate(${s.rot.toFixed(3)} ${C} ${C})`;
    reteRef.current?.setAttribute("transform", deg);
    if (tapRingRef.current) tapRingRef.current.style.transform = `rotate(${s.rot.toFixed(3)}deg)`;
    // Which tick line is under the notch now; every line crossed is a haptic opportunity.
    const nowMs = performance.now();
    const mo = motion.current;
    const dtMs = Math.max(1, nowMs - mo.t);
    mo.speed = mo.speed * 0.55 + ((Math.abs(s.rot - mo.rot) / dtMs) * 1000) * 0.45;
    mo.rot = s.rot;
    mo.t = nowMs;
    const line = Math.floor((-s.rot / step) * TICKS_PER_STEP + 1e-9);
    if (line !== lastLine.current) {
      if (!s.quiet) feel(lastLine.current, line, Math.min(1, mo.speed / FAST_DEG_PER_S));
      lastLine.current = line;
    }
    const idx = ((Math.round(-s.rot / step) % n) + n) % n;
    if (idx !== activeRef.current) {
      activeRef.current = idx;
      setActive(idx);
    }
  }, [n, step, feel]);

  const run = useCallback(() => {
    const s = m.current;
    if (s.raf) return;
    s.last = performance.now();
    const frame = (now: number) => {
      const dt = Math.min(0.033, (now - s.last) / 1000);
      s.last = now;
      if (!s.dragging) {
        // Underdamped spring: the ring overshoots its star a hair and snaps back.
        const K = 170;
        const damp = 2 * 0.62 * Math.sqrt(K);
        for (let i = 0; i < 2; i++) {
          s.vel += (K * (s.target - s.rot) - damp * s.vel) * (dt / 2);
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
  }, [paint]);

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
    s.rot += delta;
    s.target = s.rot;
  };

  const onPointerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (d.id !== e.pointerId) return;
    d.id = -1;
    const s = m.current;
    s.dragging = false;
    ticker.current?.end();
    // Release: a flick keeps spinning a little, then lands on the nearest star.
    const projected = s.rot + Math.max(-600, Math.min(600, d.vel)) * 0.16;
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
                <linearGradient id="dial-gold" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stopColor="#5e4519" />
                  <stop offset="0.35" stopColor="#c2a052" />
                  <stop offset="0.55" stopColor="#eee3c2" />
                  <stop offset="0.8" stopColor="#9a7a36" />
                  <stop offset="1" stopColor="#5e4519" />
                </linearGradient>
                <path id="dial-name-path" d={`M${C} ${C + R_TEXT} A${R_TEXT} ${R_TEXT} 0 0 1 ${C} ${C - R_TEXT} A${R_TEXT} ${R_TEXT} 0 0 1 ${C} ${C + R_TEXT}`} />
              </defs>

              {/* The fixed limb: outer ring and degree scale */}
              <circle className="dial-ring dial-ring-limb" cx={C} cy={C} r="196" />
              <circle className="dial-ring dial-ring-inner" cx={C} cy={C} r="104" />

              {/* The notch the selected star settles under */}
              <path className="dial-notch" d="M200 17 L193.5 3 L206.5 3 Z" />
              <path className="dial-notch-line" d="M200 20 V28" />

              {/* The turning ring (the rete) */}
              <g ref={reteRef}>
                <path className="dial-ticks" d={ticks} />
                <circle className="dial-ring dial-ring-stars" cx={C} cy={C} r={R_STARS} />
                <polygon className="dial-constellation" points={constellation} />
                {lesser.map((p, i) => (
                  <circle key={i} className="dial-lesser" cx={p.x} cy={p.y} r="1.6" />
                ))}
                {items.map((item, i) => (
                  <g key={item.label}>
                    <text className={`dial-name${i === active ? " is-active" : ""}`} textAnchor="middle">
                      <textPath href="#dial-name-path" startOffset={`${((50 + (i * step) / 3.6) % 100).toFixed(3)}%`}>
                        {item.label}
                      </textPath>
                    </text>
                    <g transform={`rotate(${i * step} ${C} ${C})`}>
                      <path className={`dial-star${i === active ? " is-active" : ""}`} d={STAR} />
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
            <path className="dt-star" d="M24 13 C24.6 19 26 22.4 35 24 C26 25.6 24.6 29 24 35 C23.4 29 22 25.6 13 24 C22 22.4 23.4 19 24 13Z" />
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
