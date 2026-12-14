# Build, revise or export an HTML deck

Default to original design. Test it on real content and refine the story as you build. Honor a chosen style,
brand or template. Offer the requested number of options when asked. Share an outline on request or
when a central conclusion needs a decision. Otherwise check the argument as you work.

- Match the reader's task. A table can support lookup, a case can teach a skill, and a diagram can show a loop.
  Check that the titles tell the argument and each exhibit supports its claim. Keep qualifiers next to numbers.
  Ask for missing KPIs, show explicit placeholders or explain a shorter deck. Never invent facts or pad to length.
- Only when repurposing a PPTX, run `python scripts/extract_pptx.py source.pptx scratch/input --visible-only`.
  Record and exclude hidden slides. For real masters, maintainable data or frequent paragraph edits, go [native](pptx-native.md).
- Map node wording, shared paths, directed branches and return edges as you draw. Use comparable scales.
  Have a reviewer trace complex diagrams against the raw source and final render, or do a fresh second pass.
- Use attributable evidence. Label generated illustrations. Check OCR, axes, dates, units and footnotes against
  the original pixels. Show unresolved uncertainty. Pair color with labels or patterns. Keep internal paths and recipe names off slides.

## Seven rules for capture

1. Put every page in order in the ordinary document DOM before capture. Use one non-nested `.slide` per page,
   on any tag. Show the first page on normal load. Keep all pages mounted.
2. At a 1920 × 1080 viewport, only the active page shows. Its border box starts at (0, 0) and fills 1920 × 1080.
   Capture crops there. Choose your own CSS, SVG, motion, scaling and JS. Keep smaller screens readable.
3. For PPTX compatibility, let `.slide.active` or `.slide.visible` alone show the page and hide the others.
   The companion toggles only these classes. Avoid conflicting inline state or required callbacks.
   HTML/PDF alone can use another tested switch. No controller or stage wrapper is required.
4. Settle all text and charts by capture, including a meaningful static view of interactions. No clicks or
   unfinished animations should be needed. Audit and PDF zero durations and delays and reset `.deck-stage`.
   Keep layout transforms outside `[class*="reveal"]`, `[data-reveal]`, `[data-anim]`, `.fade-in`, `.animate` and `.anim`.
5. Keep controls clear of content. Audit and PDF hide each selector below, even on body copy.
   Mark custom controls with `[data-export-hide]`. Hide and check controls separately for both PPTX modes.
   `.deck-controls, .deck-control, .deck-nav, .deck-navigation, .deck-progress, .progress, .progress-bar,`
   `.slide-nav, .slide-counter, .page-counter, .nav-dots, .edit-toggle, .edit-hotzone, .edit-mode-banner,`
   `.boot-check, .no-export, .no-print, [data-export-hide]`
6. Load fonts, data, images and scripts from the entry folder or declared dependencies. Embed assets for
   single-file delivery. Every page needs visible content, with text clear of clipping and stage edges.
7. **Editable companion only.** Put editable text in separate child elements with simple inline styling.
   Bare text at the slide root or beside blocks can disappear. Use regular HTML tables and solid backgrounds.
   SVG, images, canvas and video become pictures. Reserve `data-x2p` for the converter.

## Revise within scope

For pure export, leave the HTML intact and report exact missing asset paths. For edits, preflight and freeze
the source bytes and hash. Patch only authorized pages and properties. Preserve unrelated bytes, motion,
encoding and line endings. Check the raw diff including shared CSS, JS and dependencies.
For equal page counts, replace 3 with the approved pages and run
`python scripts/forge.py verify-html after.html --source before.html --allow-slides 3 --out qa-revision`.
Check every affected page and interaction. Runtime markup hashes and pixels miss untriggered behavior.

## Verify and deliver only requested formats

Run `python scripts/forge.py verify-html index.html --out qa-html`. Add `--expect-slides N` when known
and `--require-font FAMILY` for specified fonts. Review every image in `qa-html/target` against the content.
Inspect overlap, empty space and copy warnings in context. Limit intentional bleed or mask exceptions to
unique snippets after visual review. Resolve resource failures before sign-off. Diagnose with `python scripts/check_env.py`
or `python scripts/audit_html_slides.py --help`. Select installed Chromium, Chrome or Edge with `--browser-executable`.

**HTML.** Open the delivery in a browser at desktop and smaller sizes. Visit every page. Check crops,
footers, CJK glyphs and breaks, focus and navigation boundaries. After clicking a navigation button, test
arrow shortcuts and native Enter/Space activation. Protect inputs, links, editable regions, modified keys
and IME composition. Test requested interactions. Ship and verify all relative assets and licensed fonts.
Disclose remaining network or font requirements. HTML-only delivery ends here.

**PDF.** Run `python scripts/export_pdf.py index.html slides.pdf --keep-pngs qa-pdf` with a fresh PNG folder.
Only unchanged pages recorded in `.deck-forge-pngs.json` can be replaced. Other numbered page files block export.
Repeat required font checks. `--compact` lowers resolution. Reopen the static PDF, check page count,
1440 × 810 pt dimensions and lossless images (`/FlateDecode`, no `/DCTDecode`), and inspect every page.
**Both.** Verify and deliver the HTML with its assets alongside the PDF.

**Optional PPTX companion.** Run `python scripts/export_pptx.py build index.html slides.pptx` with python-pptx.
`--font` sets one face for all runs. Complex text can fragment. Use `--image-only` only for requested full-slide pictures.
Run `python scripts/render_pptx.py slides.pptx qa-pptx` then `python scripts/export_pptx.py diff qa-html/target qa-pptx`.
Inspect every rendered page and difference at presentation size. Check for repeated pages and missing content,
then test requested text or table edits on a copy. The diff needs NumPy. Check fonts and assets independently.

**Authorized whole-document copy changes only.** `python scripts/edit_texts.py extract index.html` rewrites
the UTF-8 copy with IDs, backs it up by default and extracts supported static leaves. Keep all markers.
Run `python scripts/edit_texts.py apply index.html index.texts.md`. Look for omitted IDs and recheck all pages and glyphs.
Compare aligned captures with `audit_rendered_pages.py --allow-slides` and `make_contact_sheet.py` as needed.

## Optional references

Open only on request or for a specific problem. Go straight to a named [preset](../assets/html/style-presets.md)
or Bold recipe. To browse use `python scripts/list_templates.py` or the [index](../assets/bold-template-pack/selection-index.json).
Compare candidate previews only as needed and read the chosen `templates/<slug>/design.md` inside the pack.
For implementation see [layouts](../assets/html/layouts.md), [starter HTML](../assets/html/html-template.md),
[stage CSS](../assets/html/viewport-base.css) or [motion](../assets/html/animation-patterns.md).
For content see [storyline](../assets/design/storyline.md), [evidence](../assets/design/visual-evidence.md),
[diagrams](../assets/design/consulting-diagrams.md), [text to visual](../assets/design/text-to-visual.md) or [copy](../assets/design/copy-examples.md).
