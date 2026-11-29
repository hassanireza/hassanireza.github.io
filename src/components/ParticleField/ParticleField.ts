/**
 * Home-page particle field.
 *
 * Two independent layers drawn on one transparent canvas:
 *
 *  1. DUST  - a sparse, blue-noise scattered field of slow drifting motes at
 *     different depths. Each mote moves by itself (slow sine wander) and the
 *     whole field is carried by a "wind" that follows the phone's tilt, with
 *     screen wrap-around (the Doodle Jump trick). Soft feathered dimming keeps
 *     text readable; nothing is ever teleported or hard-clipped, so there is
 *     no visible clean rectangle.
 *
 *  2. MARK  - the "R . H" monogram. It owns its own particles, sampled
 *     uniformly at random from a high-resolution glyph mask (not the first N
 *     pixels of a coarse grid), so the letters come out evenly filled, crisp
 *     and organic instead of sparse and pixelated.
 *
 * Everything is integrated with the real frame time (dt) and exponential
 * smoothing, so motion is identical on 60 Hz and 120 Hz screens and never
 * jitters (no per-frame random kicks, no translucent trail fills).
 */

export interface Rect {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export interface ParticleFieldOptions {
  /** Number of loose dust motes. Default scales with screen area. */
  ambientCount?: number;
  /** Cap on particles forming the mark. Default scales with the glyph area. */
  markCount?: number;
  /** Mark font size as a fraction of min(width, height). Default 0.22. */
  fontSizeFactor?: number;
  label?: string;
  /** Vertical position of the label as a fraction of the height (default 0.48). */
  labelY?: number;
  colorText?: string;
  colorAccent?: string;
  /** Screen rects (viewport px) over which dust is softly dimmed for readability. */
  getQuietZones?: () => Rect[];
}

interface Point {
  x: number;
  y: number;
}

interface Dust {
  x: number;
  y: number;
  z: number; // depth 0 (far) .. 1 (near)
  p1: number;
  p2: number;
  r: number;
  level: number; // index into the dust sprite set
  alpha: number;
  accent: boolean;
  dim: number; // eased readability dimming, 0..1
}

// iPhones render at 3x; capping at 2 upscaled the canvas and made every dot soft.
const MAX_DPR = 3;
const MASK_SCALE = 2; // mask resolution multiplier (sub-pixel glyph detail)
const WRAP_MARGIN = 12;
const FEATHER = 110; // px over which dust fades out around text

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const smoothstep = (e0: number, e1: number, x: number) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
};
const ease = (dt: number, tau: number) => 1 - Math.exp(-dt / tau);

type PermissionEvent = { requestPermission?: () => Promise<string> };

export class ParticleField {
  private readonly canvas: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D;

  private readonly ambientOverride?: number;
  private readonly markOverride?: number;
  private readonly fontSizeFactor: number;
  private readonly label: string;
  private readonly labelY: number;
  private readonly colorText: string;
  private readonly colorAccent: string;
  private readonly getQuietZones?: () => Rect[];
  private readonly reducedMotion: boolean;

  private width = 0;
  private height = 0;
  private dpr = 1;

  private dust: Dust[] = [];

  // Mark particles, struct-of-arrays for speed.
  private mCount = 0;
  private mx = new Float32Array(0);
  private my = new Float32Array(0);
  private mtx = new Float32Array(0);
  private mty = new Float32Array(0);
  private mdelay = new Float32Array(0);
  private mphase = new Float32Array(0);
  private mgrow = new Float32Array(0);

  // Pre-rendered dot sprites (crisp bright core + soft halo), built per DPR.
  private markSprites: HTMLCanvasElement[] = [];
  private dustSprites: HTMLCanvasElement[] = [];
  private accentSprites: HTMLCanvasElement[] = [];
  private markRadii = [0.5, 0.62, 0.76];
  private dustRadii = [0.5, 0.75, 1.0, 1.3];

  private zones: Rect[] = [];
  private zoneTimer = 0;

  private time = 0;
  private lastStamp = 0;
  private rafId = 0;
  private running = false;
  private destroyed = false;

  private pointer: Point = { x: -9999, y: -9999 };
  private tiltTarget: Point = { x: 0, y: 0 };
  private tilt: Point = { x: 0, y: 0 };
  private wind: Point = { x: 0, y: 0 };
  private orientationOn = false;
  private resizeTimer = 0;

  constructor(canvas: HTMLCanvasElement, options: ParticleFieldOptions = {}) {
    this.canvas = canvas;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("2D canvas context unavailable");
    this.ctx = ctx;

    this.ambientOverride = options.ambientCount;
    this.markOverride = options.markCount;
    this.fontSizeFactor = options.fontSizeFactor ?? 0.22;
    this.label = options.label ?? "R \u00b7 H";
    this.labelY = options.labelY ?? 0.48;
    this.colorText = options.colorText ?? "#e6e3da";
    this.colorAccent = options.colorAccent ?? "#7c8891";
    this.getQuietZones = options.getQuietZones;
    this.reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    this.loop = this.loop.bind(this);
    this.onResize = this.onResize.bind(this);
    this.onPointerMove = this.onPointerMove.bind(this);
    this.onTouchMove = this.onTouchMove.bind(this);
    this.onPointerLeave = this.onPointerLeave.bind(this);
    this.onOrientation = this.onOrientation.bind(this);
    this.onFirstGesture = this.onFirstGesture.bind(this);
  }

  /* ------------------------------------------------------------------ */
  /* Layout                                                              */
  /* ------------------------------------------------------------------ */

  private layout(): void {
    this.width = window.innerWidth;
    this.height = window.innerHeight;
    this.dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR);
    this.canvas.width = Math.round(this.width * this.dpr);
    this.canvas.height = Math.round(this.height * this.dpr);
  }

  /**
   * One dot = hard bright core + a faint halo. Drawn with drawImage from a
   * sprite rendered at device resolution, so edges stay razor sharp and the
   * glow costs nothing per frame.
   */
  private makeSprite(radius: number, color: string, haloAlpha: number): HTMLCanvasElement {
    const reach = 3.2; // halo radius in multiples of the core radius
    const sizeCss = radius * reach * 2;
    const px = Math.max(4, Math.ceil(sizeCss * this.dpr));
    const c = document.createElement("canvas");
    c.width = px;
    c.height = px;
    const g = c.getContext("2d");
    if (!g) return c;
    const mid = px / 2;
    const coreR = radius * this.dpr;

    const halo = g.createRadialGradient(mid, mid, coreR * 0.6, mid, mid, mid);
    halo.addColorStop(0, this.withAlpha(color, haloAlpha));
    halo.addColorStop(1, this.withAlpha(color, 0));
    g.fillStyle = halo;
    g.fillRect(0, 0, px, px);

    g.fillStyle = color;
    g.beginPath();
    g.arc(mid, mid, coreR, 0, Math.PI * 2);
    g.fill();
    return c;
  }

  private withAlpha(hex: string, a: number): string {
    const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
    if (!m) return hex;
    return `rgba(${parseInt(m[1] as string, 16)},${parseInt(m[2] as string, 16)},${parseInt(m[3] as string, 16)},${a})`;
  }

  private buildSprites(): void {
    this.markSprites = this.markRadii.map((r) => this.makeSprite(r, this.colorText, 0.24));
    this.dustSprites = this.dustRadii.map((r) => this.makeSprite(r, this.colorText, 0.22));
    this.accentSprites = this.dustRadii.map((r) => this.makeSprite(r, this.colorAccent, 0.22));
  }

  private rebuild(): void {
    this.layout();
    this.buildSprites();
    this.refreshZones();
    this.buildDust();
    this.buildMark();
  }

  /** Blue-noise-ish scatter (best-candidate sampling): random but never clumped or gridded. */
  private buildDust(): void {
    const w = this.width;
    const h = this.height;
    const count = this.ambientOverride ?? Math.round(clamp((w * h) / 3800, 70, 320));
    const placed: Point[] = [];
    const dust: Dust[] = [];
    for (let i = 0; i < count; i++) {
      let best: Point = { x: Math.random() * w, y: Math.random() * h };
      let bestDist = -1;
      const candidates = placed.length === 0 ? 1 : 7;
      for (let c = 0; c < candidates; c++) {
        const cand = { x: Math.random() * w, y: Math.random() * h };
        let nearest = Infinity;
        for (const q of placed) {
          const dx = cand.x - q.x;
          const dy = cand.y - q.y;
          const d = dx * dx + dy * dy;
          if (d < nearest) nearest = d;
        }
        if (nearest > bestDist) {
          bestDist = nearest;
          best = cand;
        }
      }
      placed.push(best);
      const z = Math.pow(Math.random(), 1.5);
      dust.push({
        x: best.x,
        y: best.y,
        z,
        p1: Math.random() * Math.PI * 2,
        p2: Math.random() * Math.PI * 2,
        r: 0,
        level: Math.min(3, Math.floor(z * 4)),
        alpha: 0.35 + 0.6 * z,
        accent: Math.random() > 0.9,
        dim: 1,
      });
    }
    this.dust = dust;
  }

  /**
   * Samples the monogram from a high-resolution glyph mask. Points are chosen
   * uniformly at random from ALL filled mask pixels, so strokes are evenly and
   * densely covered, with sub-pixel jitter so no grid pattern shows.
   */
  private buildMark(): void {
    const w = this.width;
    const h = this.height;
    const S = MASK_SCALE;

    let fs = Math.min(w, h) * this.fontSizeFactor;
    const font = (size: number) => `500 ${size}px 'Cormorant Garamond', Georgia, serif`;

    const probe = document.createElement("canvas").getContext("2d");
    if (!probe) return;
    probe.font = font(fs);
    const maxWidth = w * 0.78;
    const measured = probe.measureText(this.label).width;
    if (measured > maxWidth) fs *= maxWidth / measured;
    probe.font = font(fs);
    const textW = Math.ceil(probe.measureText(this.label).width);

    const pad = Math.ceil(fs * 0.25);
    const boxW = textW + pad * 2;
    const boxH = Math.ceil(fs * 1.5) + pad * 2;

    const off = document.createElement("canvas");
    off.width = boxW * S;
    off.height = boxH * S;
    const g = off.getContext("2d", { willReadFrequently: true });
    if (!g) return;
    g.scale(S, S);
    g.font = font(fs);
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillStyle = "#fff";
    g.strokeStyle = "#fff";
    g.lineWidth = Math.max(0.6, fs * 0.012); // keeps hairline serifs from vanishing
    g.lineJoin = "round";
    g.fillText(this.label, boxW / 2, boxH / 2);
    g.strokeText(this.label, boxW / 2, boxH / 2);

    const data = g.getImageData(0, 0, off.width, off.height).data;
    const filled: number[] = [];
    for (let i = 3; i < data.length; i += 4) {
      if ((data[i] as number) > 110) filled.push((i - 3) >> 2);
    }
    if (filled.length === 0) {
      this.mCount = 0;
      return;
    }

    const areaCss = filled.length / (S * S);
    const wanted = this.markOverride ?? Math.round(clamp(areaCss / 3.2, 900, 2400));
    const n = Math.min(wanted, filled.length);

    // Partial Fisher-Yates: n distinct random mask pixels.
    for (let i = 0; i < n; i++) {
      const j = i + Math.floor(Math.random() * (filled.length - i));
      const tmp = filled[i] as number;
      filled[i] = filled[j] as number;
      filled[j] = tmp;
    }

    const originX = w / 2 - boxW / 2;
    const originY = h * this.labelY - boxH / 2;

    this.mCount = n;
    this.mx = new Float32Array(n);
    this.my = new Float32Array(n);
    this.mtx = new Float32Array(n);
    this.mty = new Float32Array(n);
    this.mdelay = new Float32Array(n);
    this.mphase = new Float32Array(n);
    this.mgrow = new Float32Array(n);

    const spread = Math.min(w, h) * 0.55;
    for (let i = 0; i < n; i++) {
      const idx = filled[i] as number;
      const px = (idx % off.width) + Math.random() - 0.5;
      const py = Math.floor(idx / off.width) + Math.random() - 0.5;
      const tx = originX + px / S;
      const ty = originY + py / S;
      this.mtx[i] = tx;
      this.mty[i] = ty;
      // Start scattered in a soft cloud and drift in, staggered left to right.
      const a = Math.random() * Math.PI * 2;
      const r = Math.sqrt(Math.random()) * spread;
      this.mx[i] = tx + Math.cos(a) * r;
      this.my[i] = ty + Math.sin(a) * r * 0.8;
      this.mdelay[i] = this.time + 0.2 + Math.random() * 0.9 + ((tx - originX) / boxW) * 0.5;
      this.mphase[i] = Math.random() * Math.PI * 2;
      this.mgrow[i] = 0;
    }
  }

  private refreshZones(): void {
    this.zones = this.getQuietZones ? this.getQuietZones() : [];
  }

  /* ------------------------------------------------------------------ */
  /* Input                                                               */
  /* ------------------------------------------------------------------ */

  private onPointerMove(e: MouseEvent): void {
    this.pointer.x = e.clientX;
    this.pointer.y = e.clientY;
  }

  private onTouchMove(e: TouchEvent): void {
    const t = e.touches[0];
    if (!t) return;
    this.pointer.x = t.clientX;
    this.pointer.y = t.clientY;
  }

  private onPointerLeave(): void {
    this.pointer.x = -9999;
    this.pointer.y = -9999;
  }

  /** Phone tilt -> normalised -1..1 on both axes (portrait only). */
  private onOrientation(e: DeviceOrientationEvent): void {
    const angle = (typeof screen !== "undefined" && screen.orientation ? screen.orientation.angle : 0) || 0;
    if (angle !== 0 || e.gamma === null || e.beta === null) {
      this.tiltTarget.x = 0;
      this.tiltTarget.y = 0;
      return;
    }
    this.tiltTarget.x = clamp(e.gamma / 28, -1, 1); // lean right -> drift right
    this.tiltTarget.y = clamp((e.beta - 55) / 28, -1, 1); // more upright -> drift down
  }

  private enableOrientation(): void {
    if (this.orientationOn) return;
    this.orientationOn = true;
    window.addEventListener("deviceorientation", this.onOrientation);
  }

  /** iOS only hands out motion data after a user gesture + permission. */
  private onFirstGesture(): void {
    window.removeEventListener("pointerup", this.onFirstGesture);
    const doe = window.DeviceOrientationEvent as unknown as PermissionEvent | undefined;
    if (!doe || typeof doe.requestPermission !== "function") return;
    doe
      .requestPermission()
      .then((state) => {
        if (state === "granted" && !this.destroyed) this.enableOrientation();
      })
      .catch(() => undefined);
  }

  private setupOrientation(): void {
    if (typeof window.DeviceOrientationEvent === "undefined") return;
    const doe = window.DeviceOrientationEvent as unknown as PermissionEvent;
    if (typeof doe.requestPermission === "function") {
      window.addEventListener("pointerup", this.onFirstGesture);
    } else {
      this.enableOrientation();
    }
  }

  private onResize(): void {
    window.clearTimeout(this.resizeTimer);
    this.resizeTimer = window.setTimeout(() => {
      if (this.destroyed) return;
      const dw = Math.abs(window.innerWidth - this.width);
      const dh = Math.abs(window.innerHeight - this.height);
      // Mobile browser toolbars nudge innerHeight; only rebuild for a real
      // change so nothing visibly resets.
      if (dw > 1 || dh > 120) this.rebuild();
      else this.layout();
    }, 160);
  }

  /* ------------------------------------------------------------------ */
  /* Frame                                                               */
  /* ------------------------------------------------------------------ */

  private step(dt: number): void {
    this.time += dt;
    const t = this.time;

    // Smooth the tilt, then build the wind: a slow self-driven breeze plus the tilt.
    const kTilt = ease(dt, 0.7);
    this.tilt.x += (this.tiltTarget.x - this.tilt.x) * kTilt;
    this.tilt.y += (this.tiltTarget.y - this.tilt.y) * kTilt;
    const windTargetX = Math.cos(t * 0.045) * 0.28 + this.tilt.x;
    const windTargetY = Math.sin(t * 0.037) * 0.22 + this.tilt.y;
    const kWind = ease(dt, 1.1);
    this.wind.x += (windTargetX - this.wind.x) * kWind;
    this.wind.y += (windTargetY - this.wind.y) * kWind;

    this.zoneTimer += dt;
    if (this.zoneTimer > 0.8) {
      this.zoneTimer = 0;
      this.refreshZones();
    }

    const w = this.width;
    const h = this.height;

    // Dust
    const kDim = ease(dt, 0.35);
    for (const d of this.dust) {
      const speed = 0.35 + 0.9 * d.z;
      const vx = (this.wind.x * 52 + Math.sin(t * 0.21 + d.p1) * 7) * speed;
      const vy = (this.wind.y * 52 + Math.cos(t * 0.17 + d.p2) * 7) * speed;
      d.x += vx * dt;
      d.y += vy * dt;
      if (d.x < -WRAP_MARGIN) d.x += w + WRAP_MARGIN * 2;
      else if (d.x > w + WRAP_MARGIN) d.x -= w + WRAP_MARGIN * 2;
      if (d.y < -WRAP_MARGIN) d.y += h + WRAP_MARGIN * 2;
      else if (d.y > h + WRAP_MARGIN) d.y -= h + WRAP_MARGIN * 2;

      let dim = 1;
      for (const z of this.zones) {
        const dx = Math.max(z.left - d.x, 0, d.x - z.right);
        const dy = Math.max(z.top - d.y, 0, d.y - z.bottom);
        const dist = Math.hypot(dx, dy);
        dim = Math.min(dim, 0.12 + 0.88 * smoothstep(0, FEATHER, dist));
      }
      d.dim += (dim - d.dim) * kDim;
    }

    // Mark
    const kSettle = ease(dt, 0.45);
    const kGrow = ease(dt, 0.5);
    const offX = this.tilt.x * 7;
    const offY = this.tilt.y * 7;
    const px = this.pointer.x;
    const py = this.pointer.y;
    const repel = 80;
    for (let i = 0; i < this.mCount; i++) {
      if (t < (this.mdelay[i] as number)) continue;
      const ph = this.mphase[i] as number;
      let tx = (this.mtx[i] as number) + offX + Math.sin(t * 0.9 + ph) * 0.55;
      let ty = (this.mty[i] as number) + offY + Math.cos(t * 0.8 + ph * 1.3) * 0.55;

      const dx = tx - px;
      const dy = ty - py;
      const d2 = dx * dx + dy * dy;
      if (d2 < repel * repel && d2 > 0.01) {
        const dist = Math.sqrt(d2);
        const f = 1 - dist / repel;
        const push = f * f * 26;
        tx += (dx / dist) * push;
        ty += (dy / dist) * push;
      }

      this.mx[i] = (this.mx[i] as number) + (tx - (this.mx[i] as number)) * kSettle;
      this.my[i] = (this.my[i] as number) + (ty - (this.my[i] as number)) * kSettle;
      this.mgrow[i] = (this.mgrow[i] as number) + (1 - (this.mgrow[i] as number)) * kGrow;
    }
  }

  private draw(): void {
    const ctx = this.ctx;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.clearRect(0, 0, this.width, this.height);
    ctx.imageSmoothingEnabled = true;
    const t = this.time;

    // Dust
    for (const d of this.dust) {
      const twinkle = 0.75 + 0.25 * Math.sin(t * 0.8 + d.p1 * 3);
      const a = d.alpha * d.dim * twinkle;
      if (a < 0.01) continue;
      const sprite = (d.accent ? this.accentSprites : this.dustSprites)[d.level] as HTMLCanvasElement;
      const size = sprite.width / this.dpr;
      ctx.globalAlpha = Math.min(a, 1);
      ctx.drawImage(sprite, d.x - size / 2, d.y - size / 2, size, size);
    }

    // Mark: additive blending so dense strokes glow and shine, bright cores stay crisp.
    ctx.globalCompositeOperation = "lighter";
    ctx.globalAlpha = 1;
    for (let i = 0; i < this.mCount; i++) {
      const grow = this.mgrow[i] as number;
      if (grow < 0.04) continue;
      const b = i % 3;
      const sprite = this.markSprites[b] as HTMLCanvasElement;
      const size = (sprite.width / this.dpr) * grow;
      const ph = this.mphase[i] as number;
      // Slow per-dot glint: each dot brightens and dims out of step with its neighbours.
      const glint = 0.78 + 0.22 * Math.sin(t * 1.3 + ph * 2);
      ctx.globalAlpha = glint;
      ctx.drawImage(sprite, (this.mx[i] as number) - size / 2, (this.my[i] as number) - size / 2, size, size);
    }
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = 1;
  }

  private loop(stamp: number): void {
    if (!this.running) return;
    const now = stamp / 1000;
    const dt = this.lastStamp === 0 ? 1 / 60 : clamp(now - this.lastStamp, 0, 1 / 15);
    this.lastStamp = now;
    this.step(dt);
    this.draw();
    this.rafId = requestAnimationFrame(this.loop);
  }

  async start(): Promise<void> {
    if (this.reducedMotion) return; // the canvas is hidden for these users

    window.addEventListener("resize", this.onResize);
    window.addEventListener("mousemove", this.onPointerMove);
    window.addEventListener("touchmove", this.onTouchMove, { passive: true });
    window.addEventListener("touchend", this.onPointerLeave);
    window.addEventListener("mouseleave", this.onPointerLeave);
    this.setupOrientation();

    // Request the exact face/weight the mask uses, so the glyph is measured
    // against the real font and not the fallback on a cold cache.
    await Promise.all([document.fonts.load("500 16px 'Cormorant Garamond'"), document.fonts.ready]);
    if (this.destroyed) return;

    this.rebuild();
    this.running = true;
    this.rafId = requestAnimationFrame(this.loop);
  }

  destroy(): void {
    this.destroyed = true;
    this.running = false;
    cancelAnimationFrame(this.rafId);
    window.clearTimeout(this.resizeTimer);
    window.removeEventListener("resize", this.onResize);
    window.removeEventListener("mousemove", this.onPointerMove);
    window.removeEventListener("touchmove", this.onTouchMove);
    window.removeEventListener("touchend", this.onPointerLeave);
    window.removeEventListener("mouseleave", this.onPointerLeave);
    window.removeEventListener("pointerup", this.onFirstGesture);
    window.removeEventListener("deviceorientation", this.onOrientation);
  }
}
