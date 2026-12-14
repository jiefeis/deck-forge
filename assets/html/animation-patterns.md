# Animation Patterns Reference

Optional ideas for requested motion or a specific browser interaction. Follow the
user's preferences and brand. Honor reduced motion and keep the content readable
when animations are disabled.

## Contents

- Effect-to-feeling guide
- Entrance animations
- Background effects
- Interactive effects
- Static exports
- Troubleshooting

## Effect-to-Feeling Guide

| Feeling | Animations | Visual Cues |
|---------|-----------|-------------|
| **Dramatic / Cinematic** | Slow fade-ins (1-1.5s), large scale transitions (0.9 to 1), parallax scrolling | Dark backgrounds, spotlight effects, full-bleed images |
| **Techy / Futuristic** | Neon glow (box-shadow), glitch/scramble text, grid reveals | Particle systems (canvas), grid patterns, monospace accents, cyan/magenta/electric blue |
| **Playful / Friendly** | Bouncy easing (spring physics), floating/bobbing | Rounded corners, pastel/bright colors, hand-drawn elements |
| **Professional / Corporate** | Subtle fast animations (200-300ms), clean slides | Navy/slate/charcoal, precise spacing, data visualization focus |
| **Calm / Minimal** | Very slow subtle motion, gentle fades | High whitespace, muted palette, serif typography, generous padding |
| **Editorial / Magazine** | Staggered text reveals, image-text interplay | Strong type hierarchy, pull quotes, grid-breaking layouts, serif headlines + sans body |

## Entrance Animations

These examples use `.visible` for the active slide. Supply the matching final
state for any custom effect, including the blur filter.

```css
/* Fade + Slide Up (most versatile) */
.reveal {
    opacity: 0;
    transform: translateY(30px);
    transition: opacity 0.6s var(--ease-out-expo),
                transform 0.6s var(--ease-out-expo);
}
.visible .reveal {
    opacity: 1;
    transform: translateY(0);
}

/* Scale In */
.reveal-scale {
    opacity: 0;
    transform: scale(0.9);
    transition: opacity 0.6s, transform 0.6s var(--ease-out-expo);
}

/* Slide from Left */
.reveal-left {
    opacity: 0;
    transform: translateX(-50px);
    transition: opacity 0.6s, transform 0.6s var(--ease-out-expo);
}

/* Blur In */
.reveal-blur {
    opacity: 0;
    filter: blur(10px);
    transition: opacity 0.8s, filter 0.8s var(--ease-out-expo);
}

.visible .reveal-scale,
.visible .reveal-left,
.visible .reveal-blur {
    opacity: 1;
    transform: none;
    filter: none;
}
```

## Background Effects

```css
/* Gradient Mesh — layered radial gradients for depth */
.gradient-bg {
    background:
        radial-gradient(ellipse at 20% 80%, rgba(120, 0, 255, 0.3) 0%, transparent 50%),
        radial-gradient(ellipse at 80% 20%, rgba(0, 255, 200, 0.2) 0%, transparent 50%),
        var(--bg-primary);
}

/* Noise Texture — inline SVG for grain */
.noise-bg {
    background-image: url("data:image/svg+xml,..."); /* Inline SVG noise */
}

/* Grid Pattern — subtle structural lines */
.grid-bg {
    background-image:
        linear-gradient(rgba(255,255,255,0.03) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,0.03) 1px, transparent 1px);
    background-size: 50px 50px;
}
```

## Interactive Effects

Hover and cursor effects can help a browser presentation. Make essential
information accessible by keyboard and visible in a static capture.

## Static exports

The [HTML guide](../../tracks/html-build.md) covers the full export contract.
Keep layout transforms on a wrapper separate from entrance effects.

- **HTML audit and PDF.** CSS animation and transition durations and delays go
  to zero. On the active slide, the tools force opacity and visibility and clear
  transforms on descendants matching `[class*="reveal"]`, `[data-reveal]`,
  `[data-anim]`, `.fade-in`, `.animate` or `.anim`. A blur filter, custom hidden
  state or click-dependent chart may still obscure content.
- **PPTX companion.** The exporter disables transitions and animations, switches
  only `active` and `visible` on slides, and forces opacity and transform only on
  `.reveal`. Hide controls separately for this export. Ensure every page is complete
  without clicks or a controller callback. Verify the rendered PPTX separately,
  including any requested full-slide images.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Fonts not loading | Check font paths, family names and actual glyph coverage |
| Animations not triggering | Check that the active slide matches the effect's final-state selector |
| Mobile issues | Check the full composition at smaller sizes and simplify effects if needed |
| Performance issues | Use `will-change` sparingly; prefer `transform`/`opacity` animations; throttle scroll handlers |
