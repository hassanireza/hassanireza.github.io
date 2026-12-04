import { useEffect, useRef } from "react";
import { ParticleField, type MotionState, type Rect } from "./ParticleField";
import "./ParticleCanvas.css";

const PHONE = "(max-width: 600px)";
// Blocks the dust fades around so text stays readable.
const TEXT_SELECTOR = ".name-block, .dial-trigger-wrap, .motion-cue";
const ZONE_PADDING = 8;

/** Where text sits; dust fades out softly around these rects (no hard edges). */
function textZones(): Rect[] {
  return Array.from(document.querySelectorAll<HTMLElement>(TEXT_SELECTOR))
    .map((el) => el.getBoundingClientRect())
    .filter((r) => r.width > 0 && r.height > 0)
    .map((r) => ({
      left: r.left - ZONE_PADDING,
      top: r.top - ZONE_PADDING,
      right: r.right + ZONE_PADDING,
      bottom: r.bottom + ZONE_PADDING,
    }));
}

interface Props {
  /** Reports the motion-sensor state so the page can show a one-time "tap, then tilt" cue on iOS. */
  onMotionState?: (state: MotionState) => void;
  /** Light direction (-1..1), about 30x per second, for the diamond sheen on the name. */
  onLight?: (lx: number, ly: number) => void;
}

export default function ParticleCanvas({ onMotionState, onLight }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  // Keep the latest callbacks without re-creating the field (and replaying the intro) on re-render.
  const motionCb = useRef(onMotionState);
  const lightCb = useRef(onLight);
  motionCb.current = onMotionState;
  lightCb.current = onLight;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const phone = window.matchMedia(PHONE).matches;
    const field = new ParticleField(canvas, {
      // On phones the mark spans most of the width and sits above the name.
      fontSizeFactor: phone ? 0.42 : 0.3,
      maxWidthFactor: phone ? 0.84 : 0.5,
      labelY: phone ? 0.34 : 0.42,
      getQuietZones: textZones,
      onMotionState: (s) => motionCb.current?.(s),
      onLight: (x, y) => lightCb.current?.(x, y),
    });
    void field.start();

    return () => field.destroy();
  }, []);

  return <canvas ref={canvasRef} className="particle-canvas" id="c" aria-hidden="true" />;
}
