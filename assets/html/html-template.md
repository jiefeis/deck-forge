# HTML Presentation Template

This optional starter pairs with [viewport-base.css](viewport-base.css) to meet the
[HTML guide's export contract](../../tracks/html-build.md). It scales a 1920×1080 stage
to fit the window. Custom layouts and controllers can meet the same contract.

## Contents

- Base HTML structure
- Controller behavior and optional controls
- Inline editing implementation
- Reserved chrome class names
- Image pipeline
- Code quality and file structure

## Base HTML Structure

For this example, place the stylesheet beside the HTML file or embed its rules for
a self-contained file. Replace sample text and font choices with the actual content
and available, licensed fonts. Keep all `.slide` elements in document order.

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Presentation Title</title>

    <link rel="stylesheet" href="viewport-base.css">

    <style>
        /* ===========================================
           CSS CUSTOM PROPERTIES (THEME)
           Change these to change the whole look
           =========================================== */
        :root {
            /* Example colors */
            --bg-primary: #0a0f1c;
            --bg-secondary: #111827;
            --text-primary: #ffffff;
            --text-secondary: #9ca3af;
            --accent: #00ffcc;
            --accent-glow: rgba(0, 255, 204, 0.3);

            /* Typography — authored at 1920×1080 stage size */
            --font-display: 'Clash Display', sans-serif;
            --font-body: 'Satoshi', sans-serif;
            --title-size: 112px;
            --subtitle-size: 34px;
            --body-size: 28px;

            /* Spacing — authored at 1920×1080 stage size */
            --slide-padding: 72px;
            --content-gap: 32px;

            /* Animation */
            --ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1);
            --duration-normal: 0.6s;
        }

        /* ===========================================
           BASE STYLES
           =========================================== */
        * { margin: 0; padding: 0; box-sizing: border-box; }

        /* ===========================================
           ANIMATIONS
           Trigger via .visible class on the active slide
           =========================================== */
        .reveal {
            opacity: 0;
            transform: translateY(30px);
            transition: opacity var(--duration-normal) var(--ease-out-expo),
                        transform var(--duration-normal) var(--ease-out-expo);
        }

        .slide.visible .reveal {
            opacity: 1;
            transform: translateY(0);
        }

        /* Stagger children for sequential reveal */
        .reveal:nth-child(1) { transition-delay: 0.1s; }
        .reveal:nth-child(2) { transition-delay: 0.2s; }
        .reveal:nth-child(3) { transition-delay: 0.3s; }
        .reveal:nth-child(4) { transition-delay: 0.4s; }

        /* ... preset-specific styles ... */
    </style>
</head>
<body>
    <div class="deck-viewport">
        <main class="deck-stage" id="deckStage">
            <section class="slide title-slide active">
                <h1 class="reveal">Presentation Title</h1>
                <p class="reveal">Subtitle or author</p>
            </section>

            <section class="slide">
                <div class="slide-content">
                    <h2 class="reveal">Slide Title</h2>
                    <p class="reveal">Content...</p>
                </div>
            </section>

            <!-- More slides... -->
        </main>
    </div>

    <script>
        /* ===========================================
           SLIDE PRESENTATION CONTROLLER
           =========================================== */
        class SlidePresentation {
            constructor() {
                this.slides = document.querySelectorAll('.slide');
                this.currentSlide = 0;
                this.stage = document.getElementById('deckStage');
                this.setupStageScale();
                this.setupKeyboardNav();
                this.setupTouchNav();
                this.showSlide(0);
            }

            setupStageScale() {
                const scale = () => {
                    const chrome = document.querySelector('.deck-controls');
                    const reserve = chrome && getComputedStyle(chrome).display !== 'none' ? Math.ceil(chrome.getBoundingClientRect().height) + 28 : 0;
                    const availableHeight = Math.max(1, window.innerHeight - reserve);
                    const factor = Math.min(window.innerWidth / 1920, availableHeight / 1080);
                    const x = (window.innerWidth - 1920 * factor) / 2;
                    const y = (availableHeight - 1080 * factor) / 2;
                    this.stage.style.transform = `translate(${x}px, ${y}px) scale(${factor})`;
                };
                scale();
                window.addEventListener('resize', scale);
            }

            setupKeyboardNav() {
                // Preserve native control/editing input; then implement deck shortcuts.
                window.addEventListener('keydown', (e) => {
                    if (e.defaultPrevented || e.isComposing || e.altKey || e.ctrlKey || e.metaKey) return;
                    const navShortcut = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End'].includes(e.key)
                        && e.target.closest?.('.deck-controls button#prev,.deck-controls button#next');
                    if (e.target.closest?.('button,a,input,textarea,select,[contenteditable],[role="button"],[role="textbox"],[role="slider"]') && !navShortcut) return;
                    const actions = {ArrowRight: 1, ArrowDown: 1, PageDown: 1, " ": 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1};
                    if (e.key in actions) { e.preventDefault(); this.showSlide(this.currentSlide + actions[e.key]); }
                    else if (e.key === "Home" || e.key === "End") { e.preventDefault(); this.showSlide(e.key === "Home" ? 0 : this.slides.length - 1); }
                });
            }

            setupTouchNav() {
                // Touch/swipe support for mobile
            }

            showSlide(index) {
                this.currentSlide = Math.max(0, Math.min(index, this.slides.length - 1));
                this.slides.forEach((slide, i) => {
                    slide.classList.toggle('active', i === this.currentSlide);
                    slide.classList.toggle('visible', i === this.currentSlide);
                });
            }
        }

        new SlidePresentation();
    </script>
</body>
</html>
```

## Controller behavior and optional controls

The sample `SlidePresentation` class scales `#deckStage` and switches `active` and
`visible` on the current slide. The wrappers and class implementation are local
to this example. The exporters enumerate `.slide` elements. For compatibility
with both PDF and PPTX, let `.slide.active` or `.slide.visible` alone show the
complete target page at (0, 0) in a 1920×1080 capture.

- The sample supports arrows, PageUp/PageDown, Home/End and background Space.
  `setupTouchNav()` is a stub. Add swipe or wheel input only if useful for the
  browser experience. Static exports need a complete view without interaction.
- Keep viewer controls clear of the slide at large and small window sizes.
  This scaler reserves space for visible `.deck-controls`. If adding controls,
  wire their actions, mark unavailable actions at the first and last slides
  and expose any page count as a polite live status.
- Preserve keyboard focus, native Enter/Space activation and text editing.
  The sample skips handled events, IME composition, Alt/Ctrl/Meta shortcuts
  and interactive targets, with one exception. Focused `.deck-controls button#prev`
  and `button#next` inside the same controls still accept arrows, PageUp/PageDown
  and Home/End after a click. Test these behaviors with the actual controls.
- For a PPTX companion, hide controls separately at capture time and check
  the stage still fills the viewport. The companion exporter does not apply
  the PDF exporter's stage reset or control filters.

## Inline Editing Implementation

Add click-to-edit only on explicit request. The [HTML build guide](../../tracks/html-build.md)
also describes a separate Markdown round-trip for supported text leaves. The snippets
below illustrate a toggle only. Supply the `editor` object, editable fields, persistence
and a save or export action if implementing this feature.

If that save/export collects text from more than one slide, it must not read it by on-screen visibility. Inactive slides are hidden with `visibility:hidden` (`viewport-base.css`), and `element.innerText` returns `''` for a `visibility:hidden` element, so an `innerText` harvest run from slide 1 collects empty strings for the other slides and silently blanks them on save — a data-loss bug a computed-style check will not catch. Read from the editor's own data model, or use `textContent` over every slide regardless of active state; `textContent` keeps the text under any CSS hiding but drops the line breaks `innerText` would give, so preserve newline semantics for multi-line fields. Acceptance: after saving an edit made on slide 1, reopen the actually-written file (not the live DOM or `localStorage`, which can mask a file that never updated) and confirm slide 1's new text is present and slides 2..N are intact; a cancelled or failed save must not report success, and a downloaded copy must be labelled an export, not the saved source.

**Optional hover pattern.** With `.edit-hotzone:hover ~ .edit-toggle`, leaving the
hotzone can hide the button before the pointer reaches it. This example gives the
pointer 400 ms to cross the gap. Other timings and a persistent button also work.
Make the control visible on keyboard focus and usable without hover. If adding a
shortcut, preserve the same keyboard and composition behavior as navigation.

HTML:
```html
<div class="edit-hotzone"></div>
<button class="edit-toggle" id="editToggle" aria-label="Edit mode" title="Edit mode (E)">✏️</button>
```

CSS for the example

```css
/* Keep the toggle available while the pointer moves from the hotzone. */
.edit-hotzone {
    position: fixed; top: 0; left: 0;
    width: 80px; height: 80px;
    z-index: 10000;
    cursor: pointer;
}
.edit-toggle {
    position: fixed; top: 16px; left: 16px;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.3s ease;
    z-index: 10001;
}
.edit-toggle:focus-visible,
.edit-toggle.show,
.edit-toggle.active {
    opacity: 1;
    pointer-events: auto;
}
```

JavaScript for the example
```javascript
// 1. Click handler on the toggle button
document.getElementById('editToggle').addEventListener('click', () => {
    editor.toggleEditMode();
});

// 2. Hotzone hover with 400ms grace period
const hotzone = document.querySelector('.edit-hotzone');
const editToggle = document.getElementById('editToggle');
let hideTimeout = null;

hotzone.addEventListener('mouseenter', () => {
    clearTimeout(hideTimeout);
    editToggle.classList.add('show');
});
hotzone.addEventListener('mouseleave', () => {
    hideTimeout = setTimeout(() => {
        if (!editor.isActive) editToggle.classList.remove('show');
    }, 400);
});
editToggle.addEventListener('mouseenter', () => {
    clearTimeout(hideTimeout);
});
editToggle.addEventListener('mouseleave', () => {
    hideTimeout = setTimeout(() => {
        if (!editor.isActive) editToggle.classList.remove('show');
    }, 400);
});

// 3. Hotzone direct click
hotzone.addEventListener('click', () => {
    editor.toggleEditMode();
});

// 4. Optional E shortcut. Preserve text entry, composition and native controls.
document.addEventListener('keydown', (e) => {
    if (e.defaultPrevented || e.isComposing || e.repeat || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target.closest?.('button,a,input,textarea,select,[contenteditable],[role="button"],[role="textbox"],[role="slider"]')) return;
    if (e.key === 'e' || e.key === 'E') editor.toggleEditMode();
});
```

## Reserved Chrome Class Names

The HTML audit and `scripts/export_pdf.py` hide these selectors with
`display:none !important`. Each name applies independently, even inside a slide.

- Classes: `.deck-controls`, `.deck-control`, `.deck-nav`, `.deck-navigation`, `.deck-progress`, `.progress`, `.progress-bar`, `.slide-nav`, `.slide-counter`, `.page-counter`, `.nav-dots`, `.edit-toggle`, `.edit-hotzone`, `.edit-mode-banner`, `.boot-check`, `.no-export`, `.no-print`
- Attribute: `[data-export-hide]`

Reserve these names for controls and content to omit from audit and PDF captures.
A KPI bar named `.progress-bar` or a poster trim named `.progress` silently disappears.
Choose a name such as `.poster-trim` for visible content. Use `[data-export-hide]`
or `.no-export` for additional exclusions. Check PPTX captures separately, including
`--image-only`. See [animation patterns](animation-patterns.md) for reveal selectors
whose transforms can also change on export.

## Image Pipeline (For Planned Visuals)

Use these examples when a page needs supplied, sourced or generated images.
For help with sourcing, provenance or annotations, consult the optional
[visual evidence guide](../design/visual-evidence.md).

**Dependency:** `pip install Pillow`

### Image Processing

```python
from PIL import Image, ImageDraw

# Circular crop (for logos on modern/clean styles)
def crop_circle(input_path, output_path):
    img = Image.open(input_path).convert('RGBA')
    w, h = img.size
    size = min(w, h)
    left, top = (w - size) // 2, (h - size) // 2
    img = img.crop((left, top, left + size, top + size))
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
    img.putalpha(mask)
    img.save(output_path, 'PNG')

# Resize for the authored display box without destroying text/chart detail.
# Never upscale. Use lossless=True for charts, UI, and text screenshots.
def resize_for_display(input_path, output_path, display_w, display_h,
                       export_scale=2, lossless=True):
    img = Image.open(input_path)
    target = (int(display_w * export_scale), int(display_h * export_scale))
    if img.width > target[0] or img.height > target[1]:
        img.thumbnail(target, Image.LANCZOS)
    if lossless:
        img.save(output_path, "PNG", optimize=True)
    else:
        img.convert("RGB").save(
            output_path, "JPEG", quality=92, subsampling=0, optimize=True
        )
```

| Situation | Operation |
|-----------|-----------|
| Chart, UI, or text screenshot | Crop first; preserve at least 2× its authored display box and save lossless PNG |
| Photo | Resize to about 2× its authored display box; JPEG quality 92/subsampling 0 is acceptable |
| Logo | Prefer original SVG or transparent PNG; never enlarge a small raster logo |
| Wrong aspect ratio | Crop intentionally before resizing; keep the subject/data region visible |

Do not resize based on file size alone. A 1MB chart can need more pixels than a
10MB photo because thin lines and text must survive the final 2× PDF capture.

Save processed images separately, for example with a `_processed` suffix. Never overwrite originals.

### Image Placement

Use relative local assets for a folder delivery; embed assets for a requested
single HTML file. Keep source/license notices available in either form:

```html
<img src="assets/logo_round.png" alt="Logo" class="slide-image logo">
<img src="assets/screenshot.png" alt="Screenshot" class="slide-image screenshot">
```

```css
.slide-image {
    max-width: 100%;
    max-height: 400px; /* Example size on this 1920×1080 stage */
    object-fit: contain;
    border-radius: 8px;
}
.slide-image.screenshot {
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 12px;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
}
.slide-image.logo {
    max-height: 200px;
}
```

Adapt borders and shadows to the design. Reuse an image when it helps the reader
compare details, recognize a subject or follow a sequence.

**Placement patterns:** Logo centered on title slide. Screenshots in two-column layouts with text. Full-bleed images as slide backgrounds with text overlay (use sparingly).

---

## Code Quality

Comment on non-obvious layout, export or interaction choices.

**Accessibility:**
- Semantic HTML (`<section>`, `<nav>`, `<main>`)
- Keyboard navigation works fully
- ARIA labels where needed
- Respect `prefers-reduced-motion`. The starter shortens durations. Check delays and
  any custom effects as well. Test browser printing separately if requested.

## File Structure

For a single-file delivery, embed styles, scripts, fonts and other required assets
in `presentation.html`. A folder delivery can use relative files, for example

```
presentation.html
assets/              # Local images, fonts, CSS or JS
```

Multiple presentations in one project can use separate asset folders.
```
[name].html
[name]-assets/
```
