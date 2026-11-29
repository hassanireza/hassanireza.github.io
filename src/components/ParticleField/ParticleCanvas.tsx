import { useEffect, useRef } from "react";
import { ParticleField, type Rect } from "./ParticleField";
import "./ParticleCanvas.css";

const PHONE = "(max-width: 600px)";
// Text blocks on the home page. .bar is the whole link footer (.links is
// display: contents on phones, so it has no box of its own).
const TEXT_SELECTOR = ".name-block, .bar";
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

export default function ParticleCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const phone = window.matchMedia(PHONE).matches;
    const field = new ParticleField(canvas, {
      // On phones the mark is larger and sits in the empty space above the text.
      fontSizeFactor: phone ? 0.3 : undefined,
      labelY: phone ? 0.27 : undefined,
      getQuietZones: textZones,
    });
    field.start();

    return () => field.destroy();
  }, []);

  return <canvas ref={canvasRef} className="particle-canvas" id="c" />;
}
