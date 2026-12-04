import { useCallback, useEffect, useRef, useState } from "react";
import ParticleCanvas from "../../components/ParticleField/ParticleCanvas";
import AstrolabeMenu, { type DialItem } from "../../components/AstrolabeMenu/AstrolabeMenu";
import type { MotionState } from "../../components/ParticleField/ParticleField";
import "./Home.css";

/** Order matters: it is the order of the stars around the dial. */
const DESTINATIONS: DialItem[] = [
  { label: "Portfolio", to: "/portfolio", note: "Interfaces, and films made of code and light." },
  { label: "The Descent", to: "/descent", note: "A fall into the dark, driven by scroll." },
  { label: "My Journey", to: "/journey", note: "The road to full-stack Python." },
  { label: "The Gambit", to: "/gambit", note: "Game theory, played as games." },
  { label: "GitHub", to: "https://github.com/hassanireza", note: "The source code, open on GitHub.", external: true },
  { label: "Brand", to: "/branding", note: "The visual language behind this site." },
  { label: "Contact", to: "/contact", note: "Write to me." },
];

export default function Home() {
  const nameRef = useRef<HTMLHeadingElement>(null);
  const [motion, setMotion] = useState<MotionState>("unsupported");

  useEffect(() => {
    document.documentElement.classList.add("home-fullscreen");
    document.body.classList.add("home-fullscreen");
    return () => {
      document.documentElement.classList.remove("home-fullscreen");
      document.body.classList.remove("home-fullscreen");
    };
  }, []);

  // The light that glides over the diamond particles also glides over the name.
  const handleLight = useCallback((lx: number) => {
    nameRef.current?.style.setProperty("--sheen", `${(50 + lx * 58).toFixed(1)}%`);
  }, []);

  return (
    <>
      <ParticleCanvas onMotionState={setMotion} onLight={handleLight} />

      <div className="ui">
        {/* iOS only lets a page read tilt after a tap and a system "Allow". This says why. */}
        {motion === "needs-tap" && (
          <p className="motion-cue">Tap once and allow motion, then tilt to move the light.</p>
        )}

        <div className="identity">
          <div className="name-block">
            <h1 className="name" ref={nameRef}>
              Reza Hassani
            </h1>
            <p className="role">
              <span>Frontend Developer</span>
              <span className="role-sep" aria-hidden="true">&nbsp;&middot;&nbsp;</span>
              <span>Creative Technologist</span>
            </p>
            <p className="summary">
              Interfaces and films, made of code and light. React, Python, Django and the spaces between.
            </p>
          </div>
        </div>
      </div>

      <AstrolabeMenu items={DESTINATIONS} />
    </>
  );
}
