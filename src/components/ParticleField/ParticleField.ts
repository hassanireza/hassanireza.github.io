/**
 * Home-page particle field - "diamond dust".
 *
 * Two layers on one transparent canvas, drawn with the SAME faceted stones
 * so the background dust and the R . H monogram read as one material:
 *
 *  1. DUST  - a drifting field of tiny cut stones at different depths. A "wind"
 *     carried by the phone's tilt (or the finger / mouse when there is no
 *     motion sensor) pushes it around with screen wrap-around.
 *
 *  2. MARK  - the monogram. Its stones are sampled from a high-resolution
 *     glyph mask (about 40% on the glyph outline, so edges are razor sharp)
 *     and are pulled in by a magnetic spring: weak at first so they sweep in
 *     along curved arcs, then violently strong so they snap onto the glyph,
 *     overshoot a hair and flash as they lock. Touch or a mouse pushes them
 *     away; the same spring pulls them back.
 *
 * Why it reads as diamond and not as glass (or as gold):
 *  - Body: a near-colourless, cold blue-white. Glass is soft and tinted green/blue and
 *    gold is warm; a diamond is the clearest, coldest thing in the frame.
 *  - Cut: every stone is a hard-edged, six-facet brilliant, not a smooth bead. Each facet is
 *    shaded to its own tone, so a stone is dark steel on one side and white on the other.
 *  - Contrast: diamond (index of refraction about 2.42, against about 1.5 for glass) bounces
 *    most light back out, so a stone is mostly dark and then flashes almost pure white.
 *  - Scintillation: as the light or the stone moves, each facet snaps on and off. That is the
 *    sharp, per-stone flicker modelled here (a narrow power-curve pulse, not a soft sine).
 *  - Fire: diamond splits white light into a spectrum (dispersion 0.044, about three times
 *    glass). Only the very brightest flashes grow a thin cyan, violet, rose or amber fringe,
 *    and the two-colour split is offset by a fraction of a pixel, the way fire really shows.
 *  - Glints: an eight-ray star (long cross, short diagonals) like a lens catching a facet.
 *
 * Lighting: every particle owns a tiny random "facet" normal. A light vector
 * (driven by tilt, finger, or a slow auto sweep) is dotted with it, so stones
 * catch and lose the light individually. A travelling highlight band sweeps
 * over everything now and then.
 *
 * Sharpness: sprites are rendered once at device resolution and blitted at
 * whole device pixels with no scaling, so no stone is ever bilinear-blurred.
 *
 * iOS: motion data needs requestPermission() from inside a real tap handler.
 * We listen for touchend/click (not pointerup, which Safari does not accept
 * as a permission gesture) and re-arm if the browser rejects the attempt.
 */

export interface Rect {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export type MotionState = "unsupported" | "needs-tap" | "granted" | "denied";

export interface ParticleFieldOptions {
  /** Number of dust motes. Default scales with screen area. */
  ambientCount?: number;
  /** Cap on particles forming the mark. Default scales with the glyph area. */
  markCount?: number;
  /** Mark font size as a fraction of min(width, height). */
  fontSizeFactor?: number;
  /** Widest the mark may get, as a fraction of the screen width. */
  maxWidthFactor?: number;
  label?: string;
  /** Vertical centre of the mark as a fraction of the height. */
  labelY?: number;
  /** Screen rects (viewport px) over which dust is softly dimmed for readability. */
  getQuietZones?: () => Rect[];
  /** Fired when the motion-sensor state changes (drives the "tap, then tilt" cue). */
  onMotionState?: (state: MotionState) => void;
  /** Fired about 30x per second with the light direction (-1..1) for text sheen. */
  onLight?: (lx: number, ly: number) => void;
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
  size: number;
  nx: number; // facet normal
  ny: number;
  flare: boolean;
  dim: number; // eased readability dimming, 0..1
}

type PermissionEvent = { requestPermission?: () => Promise<string> };

// iPhones render at 3x; capping lower would upscale the canvas and soften every dot.
const MAX_DPR = 3;
const MASK_SCALE = 3; // glyph mask resolution multiplier
const WRAP_MARGIN = 12;
const FEATHER = 110; // px over which dust fades out around text
const LEVELS = 10; // brightness steps per stone sprite
const VARIANTS = 2; // facet rotations per size, so neighbouring stones are never identical
const EDGE_SHARE = 0.4; // fraction of mark particles placed on the glyph outline
const FLARE_SIZE = 22; // css px

const MARK_RADII = [0.42, 0.58, 0.78]; // css px
const DUST_RADII = [0.46, 0.62, 0.84, 1.1];

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const smoothstep = (e0: number, e1: number, x: number) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
};
const ease = (dt: number, tau: number) => 1 - Math.exp(-dt / tau);

type RGB = [number, number, number];
// The Diamond ramp from the brand system (tokens.css): shadow is sprite-only, the rest are
// --diamond-deep, --diamond, --diamond-light and --diamond-peak.
const DIAMOND_STOPS: RGB[] = [
  [18, 30, 46], // shadow (sprite only): the dark inside of a stone
  [93, 127, 154], // diamond-deep  #5d7f9a
  [148, 188, 216], // diamond       #94bcd8
  [207, 230, 245], // diamond-light #cfe6f5
  [244, 251, 255], // diamond-peak  #f4fbff
];

// Fire: the spectral fringe on the brightest flashes (tokens.css --fire-*).
const FIRE: RGB[] = [
  [110, 232, 255], // cyan
  [176, 150, 255], // violet
  [255, 150, 214], // rose
  [255, 214, 140], // amber
];
const FIRE_COUNT = FIRE.length;

// Facet shading for a six-facet stone, light from the upper left: -1 (shadow) .. 1 (flash).
const FACETS = [0.95, 0.4, -0.35, -0.7, -0.15, 0.55];

function diamondAt(t: number): RGB {
  const f = clamp(t, 0, 1) * (DIAMOND_STOPS.length - 1);
  const i = Math.min(DIAMOND_STOPS.length - 2, Math.floor(f));
  const k = f - i;
  const a = DIAMOND_STOPS[i] as RGB;
  const b = DIAMOND_STOPS[i + 1] as RGB;
  return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
}

const mix = (a: RGB, b: RGB, k: number): RGB => [
  a[0] + (b[0] - a[0]) * k,
  a[1] + (b[1] - a[1]) * k,
  a[2] + (b[2] - a[2]) * k,
];
const css = (c: RGB, a = 1) => `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${a})`;

export class ParticleField {
  private readonly canvas: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D;

  private readonly ambientOverride?: number;
  private readonly markOverride?: number;
  private readonly fontSizeFactor: number;
  private readonly maxWidthFactor: number;
  private readonly label: string;
  private readonly labelY: number;
  private readonly getQuietZones?: () => Rect[];
  private readonly onMotionState?: (state: MotionState) => void;
  private readonly onLight?: (lx: number, ly: number) => void;
  private readonly reducedMotion: boolean;

  private width = 0;
  private height = 0;
  private dpr = 1;

  private dust: Dust[] = [];

  // Mark particles, struct-of-arrays for speed.
  private mCount = 0;
  private mx = new Float32Array(0);
  private my = new Float32Array(0);
  private mvx = new Float32Array(0);
  private mvy = new Float32Array(0);
  private mtx = new Float32Array(0);
  private mty = new Float32Array(0);
  private mdelay = new Float32Array(0);
  private mphase = new Float32Array(0);
  private mnx = new Float32Array(0);
  private mny = new Float32Array(0);
  private mappear = new Float32Array(0);
  private mflash = new Float32Array(0);
  private msize = new Uint8Array(0);
  private marrived = new Uint8Array(0);
  private mflare = new Uint8Array(0);
  private box = { x: 0, y: 0, w: 1, h: 1 };
  private formedAt = 0; // time when the formation is basically done (for the intro sweep)

  // Sprites: [size][level * VARIANTS + variant]
  private markSprites: HTMLCanvasElement[][] = [];
  private dustSprites: HTMLCanvasElement[][] = [];
  private flareSprites: HTMLCanvasElement[] = []; // [0] white, [1..] with a spectral fringe

  private zones: Rect[] = [];
  private zoneTimer = 0;

  private time = 0;
  private lastStamp = 0;
  private rafId = 0;
  private running = false;
  private destroyed = false;
  private frame = 0;

  // Input
  private pointer: Point = { x: -9999, y: -9999 };
  private pointerActive = false;
  private flick: Point = { x: 0, y: 0 };
  private tiltTarget: Point = { x: 0, y: 0 };
  private tilt: Point = { x: 0, y: 0 };
  private wind: Point = { x: 0, y: 0 };
  private light: Point = { x: -0.6, y: -0.8 };

  // Motion sensor
  private motion: MotionState = "unsupported";
  private orientationOn = false;
  private sensorLive = false;
  private hasBase = false;
  private baseBeta = 0;
  private baseGamma = 0;
  private rawBeta = 0;
  private rawGamma = 0;
  private sensor: Point = { x: 0, y: 0 };
  private lastAngle = 0;

  private resizeTimer = 0;

  constructor(canvas: HTMLCanvasElement, options: ParticleFieldOptions = {}) {
    this.canvas = canvas;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("2D canvas context unavailable");
    this.ctx = ctx;

    this.ambientOverride = options.ambientCount;
    this.markOverride = options.markCount;
    this.fontSizeFactor = options.fontSizeFactor ?? 0.3;
    this.maxWidthFactor = options.maxWidthFactor ?? 0.8;
    this.label = options.label ?? "R \u00b7 H";
    this.labelY = options.labelY ?? 0.45;
    this.getQuietZones = options.getQuietZones;
    this.onMotionState = options.onMotionState;
    this.onLight = options.onLight;
    this.reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    this.loop = this.loop.bind(this);
    this.onResize = this.onResize.bind(this);
    this.onPointerMove = this.onPointerMove.bind(this);
    this.onPointerDown = this.onPointerDown.bind(this);
    this.onPointerUp = this.onPointerUp.bind(this);
    this.onOrientation = this.onOrientation.bind(this);
    this.onGesture = this.onGesture.bind(this);
  }

  /* ------------------------------------------------------------------ */
  /* Sprites                                                             */
  /* ------------------------------------------------------------------ */

  /**
   * One cut stone: a hard-edged hexagon split into six facets, each shaded to its own tone
   * (white on the side facing the light, steel-dark opposite) at one of LEVELS brightness
   * steps, with a small bright table facet near the top. Rendered at device resolution.
   */
  private makeStone(cssRadius: number, level: number, variant: number): HTMLCanvasElement {
    const r = Math.max(0.95, cssRadius * this.dpr * 1.08);
    const px = Math.ceil(r * 2) + 4;
    const c = document.createElement("canvas");
    c.width = px;
    c.height = px;
    const g = c.getContext("2d");
    if (!g) return c;
    const mid = px / 2;
    const base = diamondAt(level / (LEVELS - 1));
    const white = DIAMOND_STOPS[DIAMOND_STOPS.length - 1] as RGB;
    const dark = DIAMOND_STOPS[0] as RGB;
    const turn = variant * (Math.PI / 6) + 0.18;
    const spread = 0.35 + 0.4 * (1 - level / (LEVELS - 1)); // dim stones keep more contrast between facets
    for (let f = 0; f < 6; f++) {
      const a0 = turn + (f * Math.PI) / 3;
      const a1 = a0 + Math.PI / 3;
      const shade = FACETS[f] as number;
      const tone = shade >= 0 ? mix(base, white, shade * (1 - spread * 0.5)) : mix(base, dark, -shade * (0.35 + spread));
      g.fillStyle = css(tone);
      g.beginPath();
      g.moveTo(mid, mid);
      g.lineTo(mid + Math.cos(a0) * r, mid + Math.sin(a0) * r);
      g.lineTo(mid + Math.cos(a1) * r, mid + Math.sin(a1) * r);
      g.closePath();
      g.fill();
    }
    if (r > 1.6) {
      // The table: a small flash of near-white where the light lands.
      g.fillStyle = css(mix(base, white, 0.85), 0.9);
      g.beginPath();
      g.arc(mid - r * 0.22, mid - r * 0.26, r * 0.26, 0, Math.PI * 2);
      g.fill();
    }
    return c;
  }

  /**
   * Eight-ray glint, drawn additively on the brightest stones: a long cross, short diagonals, and a
   * fringe of spectral colour at the ray tips. `hue` -1 gives a pure white-blue glint; 0..3 add fire.
   */
  private makeFlare(hue: number): HTMLCanvasElement {
    const px = Math.ceil(FLARE_SIZE * this.dpr);
    const c = document.createElement("canvas");
    c.width = px;
    c.height = px;
    const g = c.getContext("2d");
    if (!g) return c;
    const mid = px / 2;
    const fire: RGB = hue >= 0 ? (FIRE[hue] as RGB) : [207, 230, 245];
    const glow = g.createRadialGradient(mid, mid, 0, mid, mid, mid * 0.42);
    glow.addColorStop(0, "rgba(244,251,255,0.55)");
    glow.addColorStop(1, "rgba(207,230,245,0)");
    g.fillStyle = glow;
    g.fillRect(0, 0, px, px);

    const line = Math.max(1, Math.round(this.dpr * 0.7));
    const beam = (angle: number, length: number, alpha: number) => {
      g.save();
      g.translate(mid, mid);
      g.rotate(angle);
      const grad = g.createLinearGradient(-length, 0, length, 0);
      grad.addColorStop(0, css(fire, 0));
      grad.addColorStop(0.3, css(fire, alpha * 0.7));
      grad.addColorStop(0.5, `rgba(244,251,255,${alpha})`);
      grad.addColorStop(0.7, css(fire, alpha * 0.7));
      grad.addColorStop(1, css(fire, 0));
      g.fillStyle = grad;
      g.fillRect(-length, -line / 2, length * 2, line);
      g.restore();
    };
    beam(0, mid, 0.95);
    beam(Math.PI / 2, mid, 0.95);
    beam(Math.PI / 4, mid * 0.52, 0.6);
    beam(-Math.PI / 4, mid * 0.52, 0.6);
    return c;
  }

  private buildSprites(): void {
    const set = (r: number) =>
      Array.from({ length: LEVELS * VARIANTS }, (_, i) => this.makeStone(r, Math.floor(i / VARIANTS), i % VARIANTS));
    this.markSprites = MARK_RADII.map(set);
    this.dustSprites = DUST_RADII.map(set);
    this.flareSprites = [-1, ...FIRE.map((_, i) => i)].map((h) => this.makeFlare(h));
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

  private rebuild(): void {
    this.layout();
    this.buildSprites();
    this.refreshZones();
    this.buildDust();
    this.buildMark();
    if (this.reducedMotion) this.settleInstantly();
  }

  /** Blue-noise-ish scatter (best-candidate sampling): random but never clumped or gridded. */
  private buildDust(): void {
    const w = this.width;
    const h = this.height;
    const count = this.ambientOverride ?? Math.round(clamp((w * h) / 1500, 170, 600));
    const placed: Point[] = [];
    const dust: Dust[] = [];
    for (let i = 0; i < count; i++) {
      let best: Point = { x: Math.random() * w, y: Math.random() * h };
      let bestDist = -1;
      const candidates = placed.length === 0 ? 1 : 6;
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
      const z = Math.pow(Math.random(), 1.4);
      const a = Math.random() * Math.PI * 2;
      dust.push({
        x: best.x,
        y: best.y,
        z,
        p1: Math.random() * Math.PI * 2,
        p2: Math.random() * Math.PI * 2,
        size: Math.min(DUST_RADII.length - 1, Math.floor(z * DUST_RADII.length)),
        nx: Math.cos(a),
        ny: Math.sin(a),
        flare: Math.random() < 0.1,
        dim: 1,
      });
    }
    this.dust = dust;
  }

  /**
   * Samples the monogram from a high-resolution glyph mask. About EDGE_SHARE
   * of the particles sit on the outline pixels (that is what makes the shape
   * read razor sharp); the rest fill the strokes evenly with sub-pixel jitter.
   */
  private buildMark(): void {
    const w = this.width;
    const h = this.height;
    const S = MASK_SCALE;

    let fs = Math.min(w, h) * this.fontSizeFactor;
    const font = (size: number) => `600 ${size}px 'Cormorant Garamond', Georgia, serif`;

    const probe = document.createElement("canvas").getContext("2d");
    if (!probe) return;
    probe.font = font(fs);
    const maxWidth = w * this.maxWidthFactor;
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
    g.lineWidth = Math.max(0.5, fs * 0.01); // keeps hairline serifs from vanishing
    g.lineJoin = "round";
    g.fillText(this.label, boxW / 2, boxH / 2);
    g.strokeText(this.label, boxW / 2, boxH / 2);

    const mw = off.width;
    const mh = off.height;
    const data = g.getImageData(0, 0, mw, mh).data;
    const on = new Uint8Array(mw * mh);
    let onCount = 0;
    for (let i = 0; i < on.length; i++) {
      if ((data[i * 4 + 3] as number) > 120) {
        on[i] = 1;
        onCount++;
      }
    }
    if (onCount === 0) {
      this.mCount = 0;
      return;
    }

    const edge: number[] = [];
    const fill: number[] = [];
    for (let y = 1; y < mh - 1; y++) {
      for (let x = 1; x < mw - 1; x++) {
        const i = y * mw + x;
        if (!on[i]) continue;
        if (!on[i - 1] || !on[i + 1] || !on[i - mw] || !on[i + mw]) edge.push(i);
        else fill.push(i);
      }
    }

    const areaCss = onCount / (S * S);
    const cap = w < 600 ? 4400 : 5400;
    const wanted = this.markOverride ?? Math.round(clamp(areaCss / 2.2, 2000, cap));
    const nEdge = Math.min(edge.length, Math.round(wanted * EDGE_SHARE));
    const nFill = Math.min(fill.length, wanted - nEdge);
    const n = nEdge + nFill;

    const pick = (list: number[], count: number, out: number[]) => {
      for (let i = 0; i < count; i++) {
        const j = i + Math.floor(Math.random() * (list.length - i));
        const tmp = list[i] as number;
        list[i] = list[j] as number;
        list[j] = tmp;
        out.push(list[i] as number);
      }
    };
    const chosen: number[] = [];
    const isEdge: boolean[] = [];
    pick(edge, nEdge, chosen);
    for (let i = 0; i < nEdge; i++) isEdge.push(true);
    pick(fill, nFill, chosen);
    for (let i = 0; i < nFill; i++) isEdge.push(false);

    const originX = w / 2 - boxW / 2;
    const originY = h * this.labelY - boxH / 2;
    this.box = { x: originX, y: originY, w: boxW, h: boxH };

    this.mCount = n;
    this.mx = new Float32Array(n);
    this.my = new Float32Array(n);
    this.mvx = new Float32Array(n);
    this.mvy = new Float32Array(n);
    this.mtx = new Float32Array(n);
    this.mty = new Float32Array(n);
    this.mdelay = new Float32Array(n);
    this.mphase = new Float32Array(n);
    this.mnx = new Float32Array(n);
    this.mny = new Float32Array(n);
    this.mappear = new Float32Array(n);
    this.mflash = new Float32Array(n);
    this.msize = new Uint8Array(n);
    this.marrived = new Uint8Array(n);
    this.mflare = new Uint8Array(n);

    const cx = w / 2;
    const cy = h * this.labelY;
    const reach = Math.hypot(w, h) * 0.5;
    for (let i = 0; i < n; i++) {
      const idx = chosen[i] as number;
      const px = (idx % mw) + Math.random() - 0.5;
      const py = Math.floor(idx / mw) + Math.random() - 0.5;
      const tx = originX + px / S;
      const ty = originY + py / S;
      this.mtx[i] = tx;
      this.mty[i] = ty;

      // Born as loose diamond dust anywhere on screen, with a sideways velocity so the
      // pull bends them into curved, field-line-like arcs instead of straight lines.
      const sx = Math.random() * w;
      const sy = Math.random() * h;
      this.mx[i] = sx;
      this.my[i] = sy;
      const ax = cx - sx;
      const ay = cy - sy;
      const dist = Math.hypot(ax, ay) || 1;
      const spin = (Math.random() < 0.5 ? -1 : 1) * (140 + Math.random() * 260);
      this.mvx[i] = (-ay / dist) * spin;
      this.mvy[i] = (ax / dist) * spin;

      // Nearest dust is called first, so the pull ripples inward across ~0.45s.
      this.mdelay[i] = this.time + 0.05 + Math.random() * 0.22 + (dist / reach) * 0.2;
      this.mphase[i] = Math.random() * Math.PI * 2;
      const a = Math.random() * Math.PI * 2;
      this.mnx[i] = Math.cos(a);
      this.mny[i] = Math.sin(a);
      this.msize[i] = isEdge[i] ? (Math.random() < 0.65 ? 0 : 1) : Math.floor(Math.random() * 3);
      this.mflare[i] = Math.random() < 0.09 ? 1 + Math.floor(Math.random() * 3) : 0; // 0 none, 1 white, 2.. fire
    }
    this.formedAt = this.time + 1.25;
  }

  /** Reduced motion: no flight, no loop - the mark simply is. */
  private settleInstantly(): void {
    for (let i = 0; i < this.mCount; i++) {
      this.mx[i] = this.mtx[i] as number;
      this.my[i] = this.mty[i] as number;
      this.mvx[i] = 0;
      this.mvy[i] = 0;
      this.mappear[i] = 1;
      this.marrived[i] = 1;
    }
  }

  private refreshZones(): void {
    this.zones = this.getQuietZones ? this.getQuietZones() : [];
  }

  /* ------------------------------------------------------------------ */
  /* Input                                                               */
  /* ------------------------------------------------------------------ */

  private onPointerMove(e: PointerEvent): void {
    if (this.pointerActive) {
      // Swiping stirs the dust even when there is no motion sensor.
      this.flick.x = clamp(this.flick.x + (e.clientX - this.pointer.x) * 0.012, -2.2, 2.2);
      this.flick.y = clamp(this.flick.y + (e.clientY - this.pointer.y) * 0.012, -2.2, 2.2);
    }
    this.pointer.x = e.clientX;
    this.pointer.y = e.clientY;
    if (e.pointerType === "mouse") this.pointerActive = true;
  }

  private onPointerDown(e: PointerEvent): void {
    this.pointer.x = e.clientX;
    this.pointer.y = e.clientY;
    this.pointerActive = true;
    if (e.target === this.canvas) this.burst(e.clientX, e.clientY);
  }

  private onPointerUp(e: PointerEvent): void {
    if (e.pointerType === "mouse") return;
    this.pointerActive = false;
    this.pointer.x = -9999;
    this.pointer.y = -9999;
  }

  /** A tap lands like a shock wave: nearby stones are thrown outward, then the magnet takes it back. */
  private burst(x: number, y: number): void {
    const R = Math.min(this.width, this.height) * 0.5;
    for (let i = 0; i < this.mCount; i++) {
      if (this.marrived[i] === 0) continue;
      const dx = (this.mx[i] as number) - x;
      const dy = (this.my[i] as number) - y;
      const d = Math.hypot(dx, dy);
      if (d > R || d < 0.01) continue;
      const f = 1 - d / R;
      const kick = f * f * 760 * (0.6 + Math.random() * 0.8);
      this.mvx[i] = (this.mvx[i] as number) + (dx / d) * kick;
      this.mvy[i] = (this.mvy[i] as number) + (dy / d) * kick;
      this.mflash[i] = Math.max(this.mflash[i] as number, f);
    }
  }

  private screenAngle(): number {
    const a =
      (typeof screen !== "undefined" && screen.orientation ? screen.orientation.angle : undefined) ??
      (window as unknown as { orientation?: number }).orientation ??
      0;
    return ((a % 360) + 360) % 360;
  }

  /** Phone tilt -> -1..1 on both axes, relative to however the phone is being held. */
  private onOrientation(e: DeviceOrientationEvent): void {
    if (e.beta === null || e.gamma === null) return;
    this.sensorLive = true;
    this.rawBeta = e.beta;
    this.rawGamma = e.gamma;
    const angle = this.screenAngle();
    if (!this.hasBase || angle !== this.lastAngle) {
      this.baseBeta = e.beta;
      this.baseGamma = e.gamma;
      this.hasBase = true;
      this.lastAngle = angle;
    }
    const b = e.beta - this.baseBeta;
    const g = e.gamma - this.baseGamma;
    let x = g;
    let y = b;
    if (angle === 90) {
      x = b;
      y = -g;
    } else if (angle === 270) {
      x = -b;
      y = g;
    } else if (angle === 180) {
      x = -g;
      y = -b;
    }
    this.sensor.x = clamp(x / 20, -1, 1); // lean right -> drift right
    this.sensor.y = clamp(y / 20, -1, 1); // tip the top away -> drift down
  }

  private setMotion(state: MotionState): void {
    if (this.motion === state) return;
    this.motion = state;
    this.onMotionState?.(state);
  }

  private listenOrientation(): void {
    if (this.orientationOn) return;
    this.orientationOn = true;
    window.addEventListener("deviceorientation", this.onOrientation);
  }

  private armGesture(): void {
    window.addEventListener("touchend", this.onGesture, { capture: true });
    window.addEventListener("click", this.onGesture, { capture: true });
  }

  private disarmGesture(): void {
    window.removeEventListener("touchend", this.onGesture, { capture: true });
    window.removeEventListener("click", this.onGesture, { capture: true });
  }

  /**
   * Runs inside the first real tap. iOS only accepts requestPermission() from
   * click / touchend handlers (not pointerup), and it must be called
   * synchronously from the handler - hence no awaits before it.
   */
  private onGesture(): void {
    const doe = window.DeviceOrientationEvent as unknown as PermissionEvent;
    if (typeof doe.requestPermission !== "function") return;
    this.disarmGesture();
    let ask: Promise<string>;
    try {
      ask = doe.requestPermission();
    } catch {
      this.armGesture();
      return;
    }
    ask
      .then((state) => {
        if (this.destroyed) return;
        if (state === "granted") {
          this.listenOrientation();
          this.setMotion("granted");
        } else {
          this.setMotion("denied");
        }
      })
      .catch(() => {
        // Not accepted as a gesture: stay armed and try again on the next tap.
        if (!this.destroyed) this.armGesture();
      });
  }

  private setupOrientation(): void {
    if (typeof window.DeviceOrientationEvent === "undefined") {
      this.setMotion("unsupported");
      return;
    }
    const doe = window.DeviceOrientationEvent as unknown as PermissionEvent;
    if (typeof doe.requestPermission !== "function") {
      // Android / desktop: no prompt needed.
      this.listenOrientation();
      this.setMotion("granted");
      return;
    }
    this.setMotion("needs-tap");
    this.armGesture();
    // If Safari already remembers a "yes" for this site, this resolves without any prompt.
    try {
      doe
        .requestPermission()
        .then((state) => {
          if (this.destroyed || state !== "granted") return;
          this.disarmGesture();
          this.listenOrientation();
          this.setMotion("granted");
        })
        .catch(() => undefined);
    } catch {
      /* needs a gesture - the armed listeners handle it */
    }
  }

  private onResize(): void {
    window.clearTimeout(this.resizeTimer);
    this.resizeTimer = window.setTimeout(() => {
      if (this.destroyed) return;
      const dw = Math.abs(window.innerWidth - this.width);
      const dh = Math.abs(window.innerHeight - this.height);
      // Mobile browser toolbars nudge innerHeight; only rebuild for a real change.
      if (dw > 1 || dh > 120) this.rebuild();
      else this.layout();
      if (this.reducedMotion) this.draw();
    }, 160);
  }

  /* ------------------------------------------------------------------ */
  /* Frame                                                               */
  /* ------------------------------------------------------------------ */

  /** Position of the travelling highlight band (-0.25..1.25 sweeps across); -1 means none. */
  private bandPos(t: number): number {
    const start = this.formedAt - 0.35; // begins as the mark locks
    if (t < start) return -1;
    const since = t - start;
    if (since < 1.5) return -0.25 + (since / 1.5) * 1.5; // the "ignite" sweep
    const cycle = 7.5;
    const f = ((since - 1.5) % cycle) / cycle;
    return f < 0.22 ? -0.25 + (f / 0.22) * 1.5 : -1;
  }

  private step(dt: number): void {
    this.time += dt;
    const t = this.time;

    // Tilt source: the motion sensor when it is live, otherwise the finger / mouse.
    if (this.sensorLive) {
      this.tiltTarget.x = this.sensor.x;
      this.tiltTarget.y = this.sensor.y;
      // Let the baseline drift toward how the phone is held now, so a held lean fades out.
      const kb = ease(dt, 14);
      this.baseBeta += (this.rawBeta - this.baseBeta) * kb;
      this.baseGamma += (this.rawGamma - this.baseGamma) * kb;
    } else if (this.pointerActive) {
      this.tiltTarget.x = clamp((this.pointer.x / this.width - 0.5) * 2, -1, 1);
      this.tiltTarget.y = clamp((this.pointer.y / this.height - 0.5) * 2, -1, 1);
    } else {
      this.tiltTarget.x = 0;
      this.tiltTarget.y = 0;
    }
    const kTilt = ease(dt, 0.35);
    this.tilt.x += (this.tiltTarget.x - this.tilt.x) * kTilt;
    this.tilt.y += (this.tiltTarget.y - this.tilt.y) * kTilt;

    // Swipe impulses fade out; wind = slow breeze + tilt + swipe.
    const kFlick = ease(dt, 0.9);
    this.flick.x -= this.flick.x * kFlick;
    this.flick.y -= this.flick.y * kFlick;
    const gain = this.sensorLive ? 1.35 : 0.8;
    const windTargetX = Math.cos(t * 0.05) * 0.3 + this.tilt.x * gain + this.flick.x;
    const windTargetY = Math.sin(t * 0.041) * 0.24 + this.tilt.y * gain + this.flick.y;
    const kWind = ease(dt, 0.55);
    this.wind.x += (windTargetX - this.wind.x) * kWind;
    this.wind.y += (windTargetY - this.wind.y) * kWind;

    // Light vector: a slow auto orbit, pulled by tilt and by the finger.
    let lx = Math.cos(t * 0.33) * 0.9 - 0.2;
    let ly = Math.sin(t * 0.27) * 0.8 - 0.35;
    lx += this.tilt.x * 2.2;
    ly += this.tilt.y * 2.2;
    if (this.pointerActive && !this.sensorLive) {
      lx += ((this.pointer.x - (this.box.x + this.box.w / 2)) / this.width) * 3.2;
      ly += ((this.pointer.y - (this.box.y + this.box.h / 2)) / this.height) * 3.2;
    }
    const ll = Math.hypot(lx, ly) || 1;
    const kLight = ease(dt, 0.22);
    this.light.x += (lx / ll - this.light.x) * kLight;
    this.light.y += (ly / ll - this.light.y) * kLight;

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
      const speed = 0.4 + 1.0 * d.z;
      const vx = (this.wind.x * 78 + Math.sin(t * 0.21 + d.p1) * 8) * speed;
      const vy = (this.wind.y * 78 + Math.cos(t * 0.17 + d.p2) * 8) * speed;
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
        dim = Math.min(dim, 0.2 + 0.8 * smoothstep(0, FEATHER, dist));
      }
      d.dim += (dim - d.dim) * kDim;
    }

    // Mark: magnetic spring, sub-stepped so the stiff snap stays stable at any frame rate.
    const sub = Math.max(1, Math.ceil(dt / (1 / 90)));
    const h2 = dt / sub;
    const offX = this.tilt.x * 14;
    const offY = this.tilt.y * 14;
    const repelR = w < 600 ? 100 : 130;
    const repelR2 = repelR * repelR;
    const px = this.pointerActive ? this.pointer.x : -9999;
    const py = this.pointerActive ? this.pointer.y : -9999;
    const kFlash = ease(dt, 0.4);
    const kAppear = ease(dt, 0.1);

    for (let i = 0; i < this.mCount; i++) {
      const delay = this.mdelay[i] as number;
      if (t < delay) continue;
      const ph = this.mphase[i] as number;
      const age = t - delay;
      const pull = smoothstep(0, 0.38, age);
      const K = 40 + 360 * pull * pull; // weak sweep, then a hard magnetic snap
      const zeta = 0.5 + (1 - pull) * 0.25;
      const C = 2 * zeta * Math.sqrt(K);
      const tx = (this.mtx[i] as number) + offX + Math.sin(t * 0.9 + ph) * 0.4;
      const ty = (this.mty[i] as number) + offY + Math.cos(t * 0.8 + ph * 1.3) * 0.4;

      let x = this.mx[i] as number;
      let y = this.my[i] as number;
      let vx = this.mvx[i] as number;
      let vy = this.mvy[i] as number;

      for (let s = 0; s < sub; s++) {
        let ax = K * (tx - x) - C * vx;
        let ay = K * (ty - y) - C * vy;
        const rx = x - px;
        const ry = y - py;
        const r2 = rx * rx + ry * ry;
        if (r2 < repelR2 && r2 > 0.01) {
          const rd = Math.sqrt(r2);
          const f = 1 - rd / repelR;
          const F = f * f * 16000;
          ax += (rx / rd) * F;
          ay += (ry / rd) * F;
        }
        vx += ax * h2;
        vy += ay * h2;
        x += vx * h2;
        y += vy * h2;
      }

      this.mx[i] = x;
      this.my[i] = y;
      this.mvx[i] = vx;
      this.mvy[i] = vy;
      this.mappear[i] = (this.mappear[i] as number) + (1 - (this.mappear[i] as number)) * kAppear;

      let flash = this.mflash[i] as number;
      if (this.marrived[i] === 0) {
        const ex = tx - x;
        const ey = ty - y;
        if (age > 0.12 && ex * ex + ey * ey < 4 && vx * vx + vy * vy < 14400) {
          this.marrived[i] = 1;
          flash = 1; // lock-on spark
        }
      }
      this.mflash[i] = flash - flash * kFlash;
    }
  }

  private level(b: number): number {
    return Math.min(LEVELS - 1, Math.floor(clamp(b, 0, 0.999) * LEVELS));
  }

  private draw(): void {
    const ctx = this.ctx;
    const dpr = this.dpr;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    ctx.imageSmoothingEnabled = false;
    ctx.globalCompositeOperation = "source-over";
    const t = this.time;
    const Lx = this.light.x;
    const Ly = this.light.y;
    const band = this.reducedMotion ? -1 : this.bandPos(t);
    const bandOn = band > -0.5;
    const ca = 0.94;
    const sa = -0.34; // the highlight band runs on a shallow diagonal
    const flares: number[] = []; // x, y, alpha, sprite quadruples, drawn additively afterwards
    let lastAlpha = -1;

    // Dust
    for (const d of this.dust) {
      const twinkle = 0.88 + 0.12 * Math.sin(t * 0.8 + d.p1 * 3);
      const dot = d.nx * Lx + d.ny * Ly;
      const diff = dot > 0 ? dot : 0;
      const d2 = diff * diff;
      const spec = d2 * d2 * d2;
      // Scintillation: a facet snapping into the light, a narrow pulse rather than a soft sine.
      const pulse = Math.sin(t * (0.9 + (d.p2 % 1.7)) + d.p1 * 5);
      const scint = pulse > 0 ? Math.pow(pulse, 16) : 0;
      let b = 0.3 + 0.12 * diff + 0.5 * spec + 0.42 * scint;
      if (bandOn) {
        const proj = (d.x / this.width) * ca + (d.y / this.height) * sa;
        const k = (proj - (band * 0.94 - 0.05)) / 0.12;
        b += 0.55 * Math.exp(-k * k);
      }
      b *= 0.72 + 0.28 * d.z;
      const alpha = Math.min(1, (0.6 + 0.4 * d.z) * d.dim * twinkle);
      if (alpha < 0.02) continue;
      const sprite = (this.dustSprites[d.size] as HTMLCanvasElement[])[this.level(b) * VARIANTS + (d.p1 > Math.PI ? 1 : 0)] as HTMLCanvasElement;
      if (alpha !== lastAlpha) {
        ctx.globalAlpha = alpha;
        lastAlpha = alpha;
      }
      ctx.drawImage(sprite, Math.round(d.x * dpr - sprite.width / 2), Math.round(d.y * dpr - sprite.height / 2));
      if (d.flare && b > 0.88) {
        // Only the hardest flashes carry fire (sprites 1..4); most glints stay white-blue (sprite 0).
        const fire = scint > 0.55 ? 1 + Math.floor((d.p2 * 7) % FIRE_COUNT) : 0;
        flares.push(d.x, d.y, Math.min(1, (b - 0.88) * 5) * alpha * 0.85, fire);
      }
    }

    // Mark
    const bx = this.box.x;
    const by = this.box.y;
    const span = this.box.w * Math.abs(ca) + this.box.h * Math.abs(sa);
    for (let i = 0; i < this.mCount; i++) {
      const appear = this.mappear[i] as number;
      if (appear < 0.03) continue;
      const x = this.mx[i] as number;
      const y = this.my[i] as number;
      const dot = (this.mnx[i] as number) * Lx + (this.mny[i] as number) * Ly;
      const diff = dot > 0 ? dot : 0;
      const d2 = diff * diff;
      const spec = d2 * d2 * d2;
      const vx = this.mvx[i] as number;
      const vy = this.mvy[i] as number;
      const speedGlow = Math.min(1, Math.sqrt(vx * vx + vy * vy) / 520);
      const ph = this.mphase[i] as number;
      const pulse = Math.sin(t * (1.1 + (ph % 1.3)) + ph * 3);
      const scint = pulse > 0 ? Math.pow(pulse, 14) : 0;
      let b = 0.4 + 0.14 * diff + 0.62 * spec + 0.4 * scint + (this.mflash[i] as number) * 0.6 + speedGlow * 0.45;
      if (bandOn) {
        const proj = ((x - bx) * ca + (y - by) * sa) / span;
        const k = (proj - band * 0.9) / 0.085;
        b += 0.55 * Math.exp(-k * k);
      }
      // A slow per-stone shimmer so even a still mark never looks flat.
      b += 0.05 * Math.sin(t * 1.4 + ph * 2);
      const sprite = (this.markSprites[this.msize[i] as number] as HTMLCanvasElement[])[this.level(b) * VARIANTS + (i & 1)] as HTMLCanvasElement;
      if (appear !== lastAlpha) {
        ctx.globalAlpha = appear;
        lastAlpha = appear;
      }
      ctx.drawImage(sprite, Math.round(x * dpr - sprite.width / 2), Math.round(y * dpr - sprite.height / 2));
      const fk = this.mflare[i] as number;
      if (fk > 0 && b > 0.92) {
        // fk 1 = white glint; 2 and 3 may grow a fringe of fire when the flash is at its hardest.
        const fire = fk > 1 && scint > 0.5 ? 1 + ((i + fk) % FIRE_COUNT) : 0;
        flares.push(x, y, Math.min(1, (b - 0.92) * 8) * appear * 0.9, fire);
      }
    }

    // Glints: additive eight-ray flares on the brightest stones. Sprite 0 is white-blue, 1..4 carry fire.
    const sprites = this.flareSprites;
    if (sprites.length > 0 && flares.length > 0) {
      ctx.globalCompositeOperation = "lighter";
      for (let i = 0; i < flares.length; i += 4) {
        const sp = sprites[flares[i + 3] as number] as HTMLCanvasElement;
        const half = sp.width / 2;
        const fx = flares[i] as number;
        const fy = flares[i + 1] as number;
        ctx.globalAlpha = flares[i + 2] as number;
        ctx.drawImage(sp, Math.round(fx * dpr - half), Math.round(fy * dpr - half));
      }
      ctx.globalCompositeOperation = "source-over";
    }
    ctx.globalAlpha = 1;
  }

  private loop(stamp: number): void {
    if (!this.running) return;
    const now = stamp / 1000;
    const dt = this.lastStamp === 0 ? 1 / 60 : clamp(now - this.lastStamp, 0, 1 / 15);
    this.lastStamp = now;
    this.step(dt);
    this.draw();
    this.frame++;
    if (this.onLight && this.frame % 2 === 0) this.onLight(this.light.x, this.light.y);
    this.rafId = requestAnimationFrame(this.loop);
  }

  async start(): Promise<void> {
    window.addEventListener("resize", this.onResize);
    if (this.reducedMotion) {
      await this.loadFonts();
      if (this.destroyed) return;
      this.rebuild();
      this.draw();
      return;
    }

    window.addEventListener("pointermove", this.onPointerMove, { passive: true });
    window.addEventListener("pointerdown", this.onPointerDown, { passive: true });
    window.addEventListener("pointerup", this.onPointerUp, { passive: true });
    window.addEventListener("pointercancel", this.onPointerUp, { passive: true });
    this.setupOrientation();

    await this.loadFonts();
    if (this.destroyed) return;

    this.rebuild();
    this.running = true;
    this.rafId = requestAnimationFrame(this.loop);
  }

  /** Request the exact face/weight the mask uses so the glyph is measured against the real font. */
  private async loadFonts(): Promise<void> {
    const ready = Promise.all([document.fonts.load("600 16px 'Cormorant Garamond'"), document.fonts.ready]);
    // Never leave the stage empty because of a slow font request.
    await Promise.race([ready, new Promise((resolve) => window.setTimeout(resolve, 1800))]);
  }

  destroy(): void {
    this.destroyed = true;
    this.running = false;
    cancelAnimationFrame(this.rafId);
    window.clearTimeout(this.resizeTimer);
    window.removeEventListener("resize", this.onResize);
    window.removeEventListener("pointermove", this.onPointerMove);
    window.removeEventListener("pointerdown", this.onPointerDown);
    window.removeEventListener("pointerup", this.onPointerUp);
    window.removeEventListener("pointercancel", this.onPointerUp);
    window.removeEventListener("deviceorientation", this.onOrientation);
    this.disarmGesture();
  }
}
