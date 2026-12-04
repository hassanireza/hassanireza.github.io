<div align="center">

<img src="docs/diagrams/banner.svg" alt="Reza Hassani, Portfolio, React and TypeScript single page application" width="100%" />

<br />

[![Live Site](https://img.shields.io/badge/LIVE-hassanireza.github.io-e6e3da?style=flat-square&labelColor=08090b)](https://hassanireza.github.io/)
[![Stack](https://img.shields.io/badge/STACK-React_19_·_TypeScript-e6e3da?style=flat-square&labelColor=08090b)](#stack)
[![Brand](https://img.shields.io/badge/BRAND-Abyssal_Liturgy-7c8891?style=flat-square&labelColor=08090b)](https://hassanireza.github.io/branding)
[![License](https://img.shields.io/badge/LICENSE-Personal,_view_only-565f64?style=flat-square&labelColor=08090b)](#license)

</div>

<br />

This is the source of my personal site: a single, fully typed React application carrying my portfolio, my brand system, an interactive career roadmap, and a Creative Coding studio of films rendered entirely from code, and a running record of what I'm learning, all under one design language. It's a private project, not open for contribution, kept here as a working reference for myself and a public demonstration of how I like to build.

**Live site:** [hassanireza.github.io](https://hassanireza.github.io/)
**Brand system:** [Abyssal Liturgy](https://hassanireza.github.io/branding)

---

## What's here

One design language, several distinct experiences, all in one app.

**The site**

- `/`<br>Landing page with a canvas-based particle field
- `/portfolio`<br>Editorial work index, grouped by discipline
- `/branding`<br>The Abyssal Liturgy brand system, in full
- `/contact`<br>Contact form, Cloudflare Turnstile verified

**Career and learning**

- `/descent`<br>The Descent, a scroll-driven career retrospective
- `/journey`<br>My Journey, a self-graded skill tree and progress tracker
- `/journey/roadmap`<br>Phase-by-phase roadmap and achievements
- `/journey/cheatsheets`<br>Catalog of long-form reference guides
- `/journey/cheatsheets/:slug`<br>A single reference guide

**Fallback**

- `*`<br>Branded 404, catch-all for unmatched paths

<div align="center">
  <img src="docs/diagrams/architecture.svg" alt="Architecture diagram showing main.tsx rendering App.tsx, which routes to Home, Portfolio, Contact, Branding, Descent, Journey and NotFound, each with its supporting components" width="100%" />
</div>

### Inside `/portfolio`

- **Editorial index:** work grouped by discipline, with rows that always fill the grid for any project count
- **Creative Coding:** each generative piece opens a studio with its video beside syntax-highlighted source
- **Page map:** a searchable map of the whole page

<div align="center">
  <img src="docs/diagrams/portfolio.svg" alt="Anatomy of the portfolio page: an editorial index grouped by discipline, a Creative Coding studio with video beside Monaco source code, and a searchable page map" width="100%" />
</div>

---

## Brand system: Abyssal Liturgy

Every surface across every route draws from a single named system: **Abyssal Liturgy**. Near-monochrome, restrained, one light source per surface; everything else is allowed to stay dark. The full brandbook (palette, type scale, logo marks, motion language, and usage guidance) is published at [hassanireza.github.io/branding](https://hassanireza.github.io/branding); the tokens that implement it in code live in `src/styles/tokens.css`.

<div align="center">
  <img src="docs/diagrams/palette.svg" alt="Abyssal Liturgy palette: eight cool neutrals, a four-step diamond ramp and four fire colours" width="100%" />
</div>

| Token | Hex | Role |
|---|---|---|
| Void | `#08090b` | Primary background, every page |
| Charcoal | `#0d1013` | Secondary surface, layered panels |
| Deep Charcoal | `#12161a` | Tertiary depth, nested surfaces |
| Bone | `#e6e3da` | Primary text, the only true highlight |
| Fog | `#9aa3a8` | Secondary text, supporting copy |
| Ash | `#7f8589` | Tertiary text, labels, timestamps (lifted from `#565f64` for WCAG AA) |
| Oxidized Silver | `#7c8891` | Accent, hover and active states |
| Bright Silver | `#c9cfd2` | Accent peak, rare emphasis only |
| Diamond Deep | `#5d7f9a` | The dark side of a facet: hairlines, ticks, stone shadow; graphics only, never text |
| Diamond | `#94bcd8` | The stone body: home particles, dial rings and stars |
| Diamond Light | `#cfe6f5` | A facet catching the light: active star, the sheen across the name |
| Diamond Peak | `#f4fbff` | Flashes only; the one token allowed to out-shine Bone, for a single frame |
| Fire Cyan / Violet / Rose / Amber | `#6ee8ff` `#b096ff` `#ff96d6` `#ffd68c` | Dispersion fringe on the hardest glints; never a fill, never text |

**Diamond** is the one cold light in the system, reserved for the home page's R · H mark and its astrolabe menu. It shares the silvers' hue (about 235 to 245) but is lighter and slightly bluer, so it reads as light through a stone, not as metal. It is deliberately *not* glass. Glass is soft: a green or blue tint, a low refractive index (about 1.5), smooth round highlights. A diamond is near-colourless, hard-edged and high contrast (index about 2.42, so most light is thrown back out): mostly dark, then a facet snaps to near-white. That is modelled directly on the home page:

- **Cut.** Every particle is a six-facet stone, each facet shaded to its own tone, not a smooth bead.
- **Scintillation.** Stones flash on and off individually with a narrow power-curve pulse, not a soft sine.
- **Fire.** Diamond disperses light about three times more than glass. Only the hardest flashes grow a thin cyan, violet, rose or amber fringe on an eight-ray glint.
- **Light, not paint.** Diamond is only ever light (stones, hairlines, a passing sheen), never a flat fill or body text.

Type follows the same restraint: **Cormorant Garamond**, italic, for display; **Jost** for body copy; **JetBrains Mono** for annotation, labels, and anything read as a field note rather than prose. Every route carries its own tab icon, drawn from the same mark system, so the browser tab itself reflects the mood of the page you're on.

---

## Stack

<div align="center">
  <img src="docs/diagrams/stack.svg" alt="Radial stack map, React and TypeScript at the core, with Vite, React Router, GSAP, Monaco Editor, plain CSS, oxlint, Turnstile, and Formspree around it" width="100%" />
</div>

- **React 19** with **TypeScript**, strict mode
- **React Router 7**, including nested routes for The Descent and My Journey
- **Vite**, for both development and the production build
- **GSAP**, driving the scroll physics and motion inside The Descent
- **Monaco Editor**, trimmed to a read-only source viewer and loaded on demand when a Creative Coding piece's code is opened
- **oxlint** for linting
- Plain CSS per component and page: no CSS-in-JS, no utility framework, a single shared token file
- **Cloudflare Turnstile** for bot-resistant form verification, submitted through **Formspree**

No global state library. State is local to each page (`useState` and `useEffect`), which is enough for a site of this scope. That's a decision, not an omission.

---

## Routing on a static host

GitHub Pages has no server-side routing, so a direct link or hard refresh on a nested path like `/journey/roadmap` would 404 on a naive static deploy. This site handles that with the established `rafgraph/spa-github-pages` pattern: a small redirect shim encodes the intended path into a query string, and an inline script restores it with `history.replaceState` before React Router ever mounts. From the outside, it's instant and invisible; the only page a visitor actually sees for a broken link is the branded 404 itself.

<div align="center">
  <img src="docs/diagrams/spa-routing.svg" alt="Sequence diagram, direct visit to a nested path served a 404, redirected through a query string, restored and matched by React Router" width="100%" />
</div>

---

## License

Personal project. Source is public for reference only. Portfolio content, copy, and imagery are not licensed for reuse.
