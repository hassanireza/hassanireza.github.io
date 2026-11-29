import { useEffect, useRef } from "react";
import { ParticleField, type Rect } from "./ParticleField";
import "./ParticleCanvas.css";

const PHONE = "(max-width: 600px)";
// Text blocks on the home page (.bar is the whole link footer; .links is display: contents on phones) that must stay readable on top of the particles.
const TEXT_SELECTOR = ".name-block, .bar";
const ZONE_PADDING = 14;

/** On phones the name, summary and link grid sit over the field; keep those areas nearly empty. */
function quietZones(): Rect[] {
  if (!window.matchMedia(PHONE).matches) return [];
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
      // Fewer particles on phones, and the R · H mark moved up into the empty
      // space above the text so it no longer sits behind the name.
      particleCount: phone ? 900 : undefined,
      labelY: phone ? 0.27 : undefined,
      getQuietZones: quietZones,
    });
    field.start();

    return () => field.destroy();
  }, []);

  return <canvas ref={canvasRef} className="particle-canvas" id="c" />;
}
