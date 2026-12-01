/**
 * The sound of a safe dial, for devices whose browser cannot vibrate on a drag
 * (iPhone on iOS 26.5+, desktop). It is synthesized, so there is no asset to load:
 *
 *   tick    a dry, high click as a short line passes the notch
 *   mark    a heavier click on the halfway lines
 *   detent  the lock: a low "thunk" with a metal click on top, as a star seats
 *
 * Faster turning raises the pitch and lightens each click, like a ratchet; slow turning
 * gives deliberate, weighty clicks. iOS only lets audio start from a real tap, so the
 * context is created and resumed inside the menu button's click handler (unlock()).
 * Output follows the ringer switch on iPhone, so it is silent when the phone is on silent.
 */

export type SoundKind = "tick" | "mark" | "detent";

/** Flip to false to remove the dial sound everywhere. */
const ENABLED = true;
const MASTER = 0.9;

type AudioCtor = typeof AudioContext;

let ctx: AudioContext | null = null;
let noise: AudioBuffer | null = null;
let lastPlay = 0;

function context(): AudioContext | null {
  if (!ENABLED || typeof window === "undefined") return null;
  if (ctx) return ctx;
  const Ctor: AudioCtor | undefined = window.AudioContext ?? (window as unknown as { webkitAudioContext?: AudioCtor }).webkitAudioContext;
  if (!Ctor) return null;
  try {
    ctx = new Ctor();
    // One second of white noise, reused for every click.
    noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const data = noise.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
  } catch {
    ctx = null;
  }
  return ctx;
}

/** Call from a real tap (click / touchend). Creates and resumes the audio context. */
export function unlockDialSound(): void {
  const c = context();
  if (!c) return;
  if (c.state === "suspended") void c.resume().catch(() => undefined);
}

function burst(c: AudioContext, t: number, freq: number, q: number, gain: number, decay: number): void {
  if (!noise) return;
  const src = c.createBufferSource();
  src.buffer = noise;
  const filter = c.createBiquadFilter();
  filter.type = "bandpass";
  filter.frequency.value = freq;
  filter.Q.value = q;
  const g = c.createGain();
  g.gain.setValueAtTime(gain * MASTER, t);
  g.gain.exponentialRampToValueAtTime(0.0001, t + decay);
  src.connect(filter).connect(g).connect(c.destination);
  src.start(t, Math.random() * 0.5);
  src.stop(t + decay + 0.01);
}

function tone(c: AudioContext, t: number, from: number, to: number, gain: number, decay: number): void {
  const osc = c.createOscillator();
  osc.type = "sine";
  osc.frequency.setValueAtTime(from, t);
  osc.frequency.exponentialRampToValueAtTime(to, t + decay);
  const g = c.createGain();
  g.gain.setValueAtTime(gain * MASTER, t);
  g.gain.exponentialRampToValueAtTime(0.0001, t + decay);
  osc.connect(g).connect(c.destination);
  osc.start(t);
  osc.stop(t + decay + 0.01);
}

/** speed: 0 (slow, weighty) to 1 (fast, light and high). */
export function playDialSound(kind: SoundKind, speed: number): void {
  const c = ctx;
  if (!c || c.state !== "running") return;
  const now = performance.now();
  // Detents always sound; ticks yield when they would pile up.
  if (kind !== "detent" && now - lastPlay < 14) return;
  lastPlay = now;
  const t = c.currentTime + 0.001;
  const s = Math.min(1, Math.max(0, speed));
  if (kind === "tick") {
    burst(c, t, 2300 + s * 2200, 5, 0.1 - s * 0.045, 0.012);
    tone(c, t, 1900 + s * 900, 1200, 0.025, 0.006);
  } else if (kind === "mark") {
    burst(c, t, 1500 + s * 1500, 4, 0.2 - s * 0.07, 0.022);
    tone(c, t, 700 + s * 300, 380, 0.07, 0.03);
  } else {
    // The lock seating: body, thunk, and the click of metal on top.
    tone(c, t, 150, 52, 0.42, 0.14);
    burst(c, t, 800, 2.2, 0.32, 0.05);
    burst(c, t, 3400, 7, 0.16, 0.014);
  }
}
