/**
 * Drag haptics on iPhone (iOS 26.5+), built on how WebKit's native switch tracks a finger.
 *
 * Why this exists: since iOS 26.5 a script can no longer tick a switch (click() and label
 * forwarding are untrusted). But a finger that STARTS on a native <input type="checkbox"
 * switch> and drags is tracked by WebKit itself: each time the finger crosses the switch's
 * midpoint the thumb flips, and that flip plays the system tick. It is a real touch, so no
 * trusted-event or user-gesture check applies. We exploit that to make a ratchet:
 *
 *   1. A transparent switch covers the dial, so every touch starts on it.
 *   2. On touchstart it shrinks to its native size with the finger on the thumb's side
 *      (25% across when off, 75% when on) and rides under the finger.
 *   3. WebKit only begins tracking about 200 ms after touchstart, so we wait 210 ms.
 *   4. Each time the dial crosses a tick line we move the switch so the finger sits on the
 *      OTHER side of its midpoint (80% when off, 20% when on). On the next touchmove WebKit
 *      flips the thumb: that flip is the tick. Moves use left/top (not a transform) and a
 *      forced layout, otherwise WebKit tests the finger against a stale box.
 *   5. Only one flip can be in flight; extra requests queue and play on later moves, which
 *      is what spaces a fast spin into a rapid ratchet instead of dropping it.
 *
 * Rules learned from device reports (haptick, and a dial built on the same switch):
 *   - never cancel touchstart/pointerdown on the switch, or tracking is off for the touch;
 *   - never capture the pointer for a touch that began on the switch;
 *   - WebKit remembers where the first-ever touch on a switch landed, so a fresh switch is
 *     created for every gesture;
 *   - the switch's own click/input/change must stop here.
 *
 * Add ?hapticdebug to the URL to show a small live counter (flips vs requests) so the real
 * behaviour can be read off an iPhone.
 */

export interface DragTickerOptions {
  /** The element the switch covers. Must be position: relative (or absolute). */
  host: HTMLElement;
  /** A plain tap (no drag) landed here, in viewport coordinates. */
  onTap: (clientX: number, clientY: number) => void;
}

const TRACKING_DELAY_MS = 210; // WebKit starts following the finger 200 ms after touchstart
const PENDING_TIMEOUT_MS = 170; // give up on a flip that never came, so the ratchet cannot jam
const THUMB_SIDE = { off: 0.25, on: 0.75 };
const OTHER_SIDE = { off: 0.8, on: 0.2 };
const MAX_QUEUE = 12;
// A tick that could not play within this long is dropped, not played late: a click that lands
// after its line has left the notch is worse than none.
const STALE_MS = 160;

// Survives gestures: once a flip has been seen, WebKit's switch tracking is known to work here.
let everFlipped = false;

export class DragTicker {
  private readonly host: HTMLElement;
  private readonly onTap: (x: number, y: number) => void;
  private el: HTMLInputElement | null = null;

  private active = false;
  private riding = false;
  private pending = false;
  private queue: number[] = [];
  private fx = 0;
  private fy = 0;
  private w = 0;
  private h = 0;
  private dragged = false;
  private sx = 0;
  private sy = 0;
  private holdTimer = 0;
  private pendingTimer = 0;
  private rearmTimer = 0;

  private flips = 0;
  private requests = 0;
  private misses = 0;
  private readonly debugEl: HTMLDivElement | null;

  constructor(options: DragTickerOptions) {
    this.host = options.host;
    this.onTap = options.onTap;
    this.debugEl = /[?&]hapticdebug/.test(location.search) ? this.makeDebug() : null;
    this.arm();
  }

  /** True while a finger that began on the switch is down. */
  get isActive(): boolean {
    return this.active;
  }

  /** True once WebKit has been seen flipping the switch under a finger on this page. */
  get confirmed(): boolean {
    return everFlipped;
  }

  /** The switch element, so the owner can recognise touches that began on it. */
  get element(): HTMLInputElement | null {
    return this.el;
  }

  /** Ask for a tick (count = 2 gives the double knock used for a seated detent). */
  request(count = 1): void {
    if (!this.active || !this.el) return;
    const now = performance.now();
    for (let i = 0; i < count && this.queue.length < MAX_QUEUE; i++) this.queue.push(now);
    this.requests += count;
    this.drain();
    this.paintDebug();
  }

  /** Feed every pointermove so the switch keeps riding under the finger. */
  move(x: number, y: number): void {
    if (!this.active) return;
    if (Math.hypot(x - this.sx, y - this.sy) > 6) this.dragged = true;
    this.fx = x;
    this.fy = y;
    if (!this.riding || this.pending) return;
    this.place(this.side(THUMB_SIDE));
    // A flip that has just landed leaves the next request to a later move.
    if (this.queue.length > 0) this.drain();
  }

  /** Pointer lifted or cancelled. */
  end(): void {
    if (!this.active) return;
    this.active = false;
    this.riding = false;
    this.pending = false;
    this.queue = [];
    window.clearTimeout(this.holdTimer);
    window.clearTimeout(this.pendingTimer);
    // The tap's click follows pointerup; swap in a fresh switch only after it has been delivered.
    window.clearTimeout(this.rearmTimer);
    this.rearmTimer = window.setTimeout(() => this.arm(), 140);
    this.paintDebug();
  }

  destroy(): void {
    window.clearTimeout(this.holdTimer);
    window.clearTimeout(this.pendingTimer);
    window.clearTimeout(this.rearmTimer);
    this.disarm();
    this.debugEl?.remove();
  }

  /* ---------------------------------------------------------------- */

  private arm(): void {
    this.disarm();
    const el = document.createElement("input");
    el.type = "checkbox";
    el.setAttribute("switch", "");
    el.setAttribute("aria-hidden", "true");
    el.tabIndex = -1;
    el.className = "dial-drag-switch";
    // Covers the whole host so a touch always starts on it. Opacity 0 keeps it hit-testable.
    el.style.cssText =
      "position:absolute;left:0;top:0;width:100%;height:100%;margin:0;padding:0;opacity:0;z-index:1;touch-action:none;-webkit-tap-highlight-color:transparent;";
    el.addEventListener("pointerdown", this.onDown);
    el.addEventListener("change", this.onChange);
    el.addEventListener("click", this.onClick);
    el.addEventListener("input", this.stop);
    this.host.appendChild(el);
    this.el = el;
  }

  private disarm(): void {
    const el = this.el;
    if (!el) return;
    el.removeEventListener("pointerdown", this.onDown);
    el.removeEventListener("change", this.onChange);
    el.removeEventListener("click", this.onClick);
    el.removeEventListener("input", this.stop);
    el.remove();
    this.el = null;
  }

  private readonly stop = (e: Event): void => {
    e.stopPropagation();
  };

  private readonly onDown = (e: PointerEvent): void => {
    const el = this.el;
    if (!el || e.pointerType === "mouse") return;
    window.clearTimeout(this.rearmTimer);
    this.active = true;
    this.riding = false;
    this.pending = false;
    this.queue = [];
    this.dragged = false;
    this.sx = e.clientX;
    this.sy = e.clientY;
    this.fx = e.clientX;
    this.fy = e.clientY;
    el.checked = false;
    // Native size, finger on the thumb's side. WebKit maps the touchstart point into this box
    // when it starts tracking, so it has to be right from the first frame.
    el.style.width = "auto";
    el.style.height = "auto";
    const r = el.getBoundingClientRect();
    this.w = r.width || 51;
    this.h = r.height || 31;
    this.place(THUMB_SIDE.off);
    window.clearTimeout(this.holdTimer);
    this.holdTimer = window.setTimeout(() => {
      this.riding = true;
      this.place(this.side(THUMB_SIDE));
      this.drain();
      this.paintDebug();
    }, TRACKING_DELAY_MS);
  };

  private readonly onChange = (e: Event): void => {
    e.stopPropagation();
    if (!this.active) return;
    this.flips++;
    everFlipped = true;
    this.pending = false;
    window.clearTimeout(this.pendingTimer);
    // Re-seat the switch under the finger on the thumb's new side; the next flip waits for a move.
    if (this.riding) this.place(this.side(THUMB_SIDE));
    this.paintDebug();
  };

  private readonly onClick = (e: MouseEvent): void => {
    e.stopPropagation();
    // A click after a real drag is just WebKit committing the thumb. Only an untouched tap counts.
    if (this.dragged) return;
    this.onTap(e.clientX || this.fx, e.clientY || this.fy);
  };

  /** Which side the thumb is on now: sides[off] when the switch is off, sides[on] when on. */
  private side(sides: { off: number; on: number }): number {
    return this.el?.checked ? sides.on : sides.off;
  }

  /** Put the switch under the finger with the finger `fraction` of the way across it. */
  private place(fraction: number): void {
    const el = this.el;
    if (!el) return;
    const hr = this.host.getBoundingClientRect();
    el.style.left = `${(this.fx - hr.left - fraction * this.w).toFixed(2)}px`;
    el.style.top = `${(this.fy - hr.top - this.h / 2).toFixed(2)}px`;
    // Force layout now: WebKit tests the finger against the box as laid out, and a stale box misses flips.
    void el.offsetWidth;
  }

  /** Start the next queued flip if none is in flight. */
  private drain(): void {
    if (!this.active || !this.riding || this.pending || !this.el) return;
    const now = performance.now();
    while (this.queue.length > 0 && now - (this.queue[0] as number) > STALE_MS) this.queue.shift();
    if (this.queue.length === 0) return;
    this.queue.shift();
    this.pending = true;
    // Jump the switch so the finger is on the far side of its midpoint; the next touchmove flips it.
    this.place(this.side(OTHER_SIDE));
    window.clearTimeout(this.pendingTimer);
    this.pendingTimer = window.setTimeout(() => {
      if (!this.pending) return;
      this.pending = false;
      this.misses++;
      this.place(this.side(THUMB_SIDE));
      this.paintDebug();
    }, PENDING_TIMEOUT_MS);
  }

  private makeDebug(): HTMLDivElement {
    const d = document.createElement("div");
    d.style.cssText =
      "position:fixed;left:6px;top:calc(env(safe-area-inset-top,0px) + 4px);z-index:9999;padding:3px 6px;font:11px/1.3 ui-monospace,monospace;color:#9f9;background:rgba(0,0,0,.65);pointer-events:none;border-radius:3px;";
    document.body.appendChild(d);
    return d;
  }

  private paintDebug(): void {
    if (!this.debugEl) return;
    this.debugEl.textContent = `flips ${this.flips} / requested ${this.requests} / missed ${this.misses} / ${
      this.active ? (this.riding ? "riding" : "holding") : "idle"
    }`;
  }
}
