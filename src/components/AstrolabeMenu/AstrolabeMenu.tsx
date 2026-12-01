import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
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
const R_STARS = 150;
const R_TEXT = 166;
const STAR = "M200 36 C201.2 44 203 47.2 214 50 C203 52.8 201.2 56 200 64 C198.8 56 197 52.8 186 50 C197 47.2 198.8 44 200 36Z";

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
  const m = useRef({ rot: 0, target: 0, vel: 0, raf: 0, last: 0, dragging: false });
  const drag = useRef({ id: -1, lastAngle: 0, lastT: 0, vel: 0, dist: 0, x: 0, y: 0 });

  /* ---------------------------------------------------------------- */
  /* Static artwork                                                    */
  /* ---------------------------------------------------------------- */

  const ticks = useMemo(() => {
    let d = "";
    for (let k = 0; k < 120; k++) {
      const a = k * 3;
      const long = k % 5 === 0;
      const p1 = pt(a, long ? 177 : 184);
      const p2 = pt(a, 192);
      d += `M${f2(p1.x)} ${f2(p1.y)}L${f2(p2.x)} ${f2(p2.y)}`;
    }
    return d;
  }, []);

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

  const paint = useCallback(() => {
    const s = m.current;
    reteRef.current?.setAttribute("transform", `rotate(${s.rot.toFixed(3)} ${C} ${C})`);
    const idx = ((Math.round(-s.rot / step) % n) + n) % n;
    if (idx !== activeRef.current) {
      activeRef.current = idx;
      setActive(idx);
    }
  }, [n, step]);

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
    if (open) {
      close();
      return;
    }
    // Wind the ring in from a spin so opening feels mechanical, not a fade.
    const s = m.current;
    s.rot = s.target + 150;
    s.vel = 0;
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
    e.currentTarget.setPointerCapture(e.pointerId);
    const s = m.current;
    s.dragging = true;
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
    const a = angleOf(e.clientX, e.clientY);
    const delta = wrap180(a - d.lastAngle);
    const now = performance.now();
    const dt = Math.max(1, now - d.lastT) / 1000;
    d.vel = d.vel * 0.7 + (delta / dt) * 0.3;
    d.lastAngle = a;
    d.lastT = now;
    d.dist += Math.hypot(e.clientX - d.x, e.clientY - d.y);
    d.x = e.clientX;
    d.y = e.clientY;
    s.rot += delta;
    s.target = s.rot;
  };

  const onPointerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (d.id !== e.pointerId) return;
    d.id = -1;
    const s = m.current;
    s.dragging = false;

    if (d.dist < 8) {
      // A tap: pick the star nearest the finger. Tapping the selected one enters it.
      const tapAngle = angleOf(e.clientX, e.clientY) + 90;
      let best = 0;
      let bestDiff = Infinity;
      for (let i = 0; i < n; i++) {
        const diff = Math.abs(wrap180(tapAngle - (i * step + s.rot)));
        if (diff < bestDiff) {
          bestDiff = diff;
          best = i;
        }
      }
      s.target = s.rot;
      if (best === activeRef.current && bestDiff < step / 2) {
        const item = items[best];
        if (item) go(item);
        return;
      }
      setTurned(true);
      snapTo(best);
      return;
    }

    // A flick keeps spinning a little, then lands on the nearest star.
    const projected = s.rot + Math.max(-600, Math.min(600, d.vel)) * 0.16;
    s.target = -Math.round(-projected / step) * step;
    setTurned(true);
    run();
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
              <path className="dial-ticks" d={ticks} />
              <circle className="dial-ring dial-ring-inner" cx={C} cy={C} r="104" />

              {/* The notch the selected star settles under */}
              <path className="dial-notch" d="M200 17 L193.5 3 L206.5 3 Z" />
              <path className="dial-notch-line" d="M200 20 V28" />

              {/* The turning ring (the rete) */}
              <g ref={reteRef}>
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

            <div className="dial-center">
              <div key={active} className="dial-readout">
                {current.external ? (
                  <a href={current.to} className="dial-label" tabIndex={-1} aria-hidden="true" {...linkProps(current)}>
                    {current.label}
                    {arrow}
                  </a>
                ) : (
                  <Link to={current.to} className="dial-label" tabIndex={-1} aria-hidden="true" {...linkProps(current)}>
                    {current.label}
                    {arrow}
                  </Link>
                )}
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
                  <a href={item.to} onFocus={() => snapTo(i)} {...linkProps(item)}>
                    {item.label}
                  </a>
                ) : (
                  <Link to={item.to} onFocus={() => snapTo(i)} {...linkProps(item)}>
                    {item.label}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </nav>
      </div>

      <div className="dial-trigger-wrap">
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
        <span className="dial-trigger-caption" aria-hidden="true">
          {open ? "Close" : "Navigate"}
        </span>
      </div>
    </div>
  );
}
