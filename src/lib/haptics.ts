/**
 * Haptics for the web, honest about what each platform allows (December 2026).
 *
 *  Android (Chromium): navigator.vibrate(). Any pattern, any moment, once the
 *  page has been tapped. This is where per-notch dial ticks are possible.
 *
 *  iPhone (Safari, and every other iOS browser, which is WebKit): there is no
 *  Vibration API. The only haptic a page can reach is the system tick of a
 *  native <input type="checkbox" switch> (Safari 17.4+). Two regimes:
 *    - iOS 17.4 to 26.4: a script may click a hidden label to play it.
 *    - iOS 26.5 and later: WebKit also requires a TRUSTED event, so a click
 *      forwarded from script is ignored. The tick only plays when the user's
 *      own tap lands on a label for the switch. That means: one tick per real
 *      tap on a control that has a <TapSwitch> over it, and nothing from timers or
 *      anything after an await. The one exception is a finger that starts ON a
 *      native switch and drags: WebKit tracks it and ticks on each thumb flip (see
 *      dragTick.ts), which is how the dial ticks while turning.
 *
 * So `tick()` below plays on Android and on iOS up to 26.4. On newer iOS it is a
 * silent no-op by design, and the UI must put a TapSwitch under every control
 * that should tick when tapped.
 */

export type HapticKind = "tick" | "mark" | "detent" | "tap";

// Pulse lengths in ms as [slow, fast]. The three dial kinds are meant to be told apart by touch:
//   tick    a light click for each of the 5 lines either side of the halfway line
//   mark    a firmer click on the halfway line
//   detent  a heavy thud as a star seats (never shortened, so it always lands)
// Slow turning gets deliberate clicks; fast turning gets shorter ones the motor can still separate.
const ANDROID: Record<HapticKind, [number, number]> = { tick: [10, 6], mark: [17, 11], detent: [30, 30], tap: [12, 12] };

// Pulses closer together than this blur into one buzz on a phone motor. Shrinks with speed.
// Light ticks yield first; the halfway mark yields only to a very recent pulse; stars and taps never yield.
const GAP_SLOW_MS = 34;
const GAP_FAST_MS = 24;
const MARK_GAP_MS = 14;

const ua = typeof navigator === "undefined" ? "" : navigator.userAgent;
const isIOS =
  /iP(hone|ad|od)/.test(ua) || (typeof navigator !== "undefined" && navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

/** Safari's version tracks the iOS version (26.5 is iOS 26.5); the "OS x_y" in the UA is frozen, so ignore it. */
function iosVersion(): number {
  const m = /Version\/(\d+)\.(\d+)/.exec(ua);
  return m ? Number(m[1]) + Number(m[2]) / 100 : NaN;
}

const v = iosVersion();
/** True where a script-clicked switch label still plays the system tick (iOS 17.4 to 26.4). */
const scriptedSwitchWorks = isIOS && v >= 17.04 && v < 26.05;

let switchLabel: HTMLLabelElement | null = null;

function scriptedSwitchTick(): void {
  if (!switchLabel) {
    const label = document.createElement("label");
    label.setAttribute("aria-hidden", "true");
    label.style.cssText = "position:fixed;left:-100px;top:-100px;width:1px;height:1px;opacity:0;pointer-events:none;";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.setAttribute("switch", "");
    input.tabIndex = -1;
    label.appendChild(input);
    document.body.appendChild(label);
    switchLabel = label;
  }
  switchLabel.click();
}

let last = 0;

export const haptics = {
  /** True when this device can be reached by tick() at all (Android, or iOS before 26.5). */
  get scripted(): boolean {
    return scriptedSwitchWorks || (typeof navigator !== "undefined" && typeof navigator.vibrate === "function" && !isIOS);
  },

  /** True on iOS 26.5+, where only a real tap on a TapSwitch can tick. */
  get tapOnly(): boolean {
    return isIOS && !scriptedSwitchWorks;
  },

  /** speed: 0 (slow) to 1 (fast), the dial's angular speed, so clicks tighten as it spins up. */
  tick(kind: HapticKind = "tick", speed = 0): void {
    const now = performance.now();
    const k = Math.min(1, Math.max(0, speed));
    // Detents and taps always win; the lighter ticks yield to whatever just played.
    const gap = kind === "tick" ? GAP_SLOW_MS + (GAP_FAST_MS - GAP_SLOW_MS) * k : kind === "mark" ? MARK_GAP_MS : 0;
    if (gap > 0 && now - last < gap) return;
    last = now;
    try {
      if (scriptedSwitchWorks) {
        scriptedSwitchTick();
      } else if (!isIOS && typeof navigator !== "undefined" && typeof navigator.vibrate === "function") {
        // Chrome refuses (and logs a warning) until the page has had a tap.
        if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return;
        const [slow, fast] = ANDROID[kind];
        navigator.vibrate(Math.round(slow + (fast - slow) * k));
      }
    } catch {
      /* feedback is never worth an exception */
    }
  },
};
