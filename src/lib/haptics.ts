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
 *      tap on a control that has a <TapSwitch> over it, and nothing for drags,
 *      timers or anything after an await.
 *
 * So `tick()` below plays on Android and on iOS up to 26.4. On newer iOS it is a
 * silent no-op by design, and the UI must put a TapSwitch under every control
 * that should tick when tapped.
 */

export type HapticKind = "tick" | "mark" | "detent" | "tap";

// Short pulses: Android motors ignore very short ones, so these are the shortest that still read as crisp.
const ANDROID: Record<HapticKind, number> = { tick: 6, mark: 11, detent: 20, tap: 12 };

// Pulses closer together than this blur into one buzz on a phone motor.
const MIN_GAP_MS = 34;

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

  tick(kind: HapticKind = "tick"): void {
    const now = performance.now();
    // Detents and taps always win; the lighter ticks yield to whatever just played.
    if ((kind === "tick" || kind === "mark") && now - last < MIN_GAP_MS) return;
    last = now;
    try {
      if (scriptedSwitchWorks) {
        scriptedSwitchTick();
      } else if (!isIOS && typeof navigator !== "undefined" && typeof navigator.vibrate === "function") {
        // Chrome refuses (and logs a warning) until the page has had a tap.
        if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return;
        navigator.vibrate(ANDROID[kind]);
      }
    } catch {
      /* feedback is never worth an exception */
    }
  },
};
