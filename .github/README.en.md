# Deck Forge

English | [中文](README.md)

[![CI](https://github.com/jiefeis/deck-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/jiefeis/deck-forge/actions/workflows/ci.yml)

**Help coding agents such as Claude Code and Codex build presentations, check facts and inspect every page before delivery.**

With a clear brief, Deck Forge v1.1.0 starts an original design directly from the supplied content. It respects your brand, style or chosen template. Ask for an outline review or alternative designs when you want them. For an existing PPTX, the agent preserves native structure and changes only what you authorize.

## Contents

- Where deliveries actually fail, and what the skill does about it
- Three operating modes
- What a generation run looks like
- Installation
- Dependencies
- Example prompts
- Audit and export tools
- Repository layout
- Limitations and license

## Where deliveries actually fail, and what the skill does about it

| Failure | What Deck Forge does | Where the rule lives |
| --- | --- | --- |
| **Invented content** to fill empty slots | Trace each claim to its source. Ask for essential missing facts or mark the affected content provisional. Preserve agreed blanks | [`tracks/html-build.md`](../tracks/html-build.md) |
| **Stacked text** with everything in bold | Use the content to show grouping, sequence, comparison or handoff. Keep exact wording or tables when readers need to look things up | [`tracks/html-build.md`](../tracks/html-build.md) |
| **Misleading visuals** that present a concept as evidence | Verify photos and screenshots, label generated concepts and compute chart geometry from source values | [`tracks/html-build.md`](../tracks/html-build.md) |
| **Vague copy** that obscures the facts | Adapt wording to the audience within scope, preserving meaning and qualifications. Consult examples of client-facing diagnoses and proposals as needed | [`tracks/translate-and-qa.md`](../tracks/translate-and-qa.md) |
| **Damaged originals** with lost slide order, hidden pages or master relationships | Edit a copy within the authorized slides and properties. Compare structural manifests, check property allowlists, inspect individual objects and compare hidden backups where applicable | [`tracks/pptx-native.md`](../tracks/pptx-native.md) |
| **Unseen output** delivered on test results alone | Check HTML for clipping, offstage text, font issues and blank pages. Verify lossless PDF captures and render PPTX in the target application. Inspect every final page | [`scripts/audit_html_slides.py`](../scripts/audit_html_slides.py), [`tracks/translate-and-qa.md`](../tracks/translate-and-qa.md) |

Translation, page numbers, and typography — small things that break often — each get a full-deck audit: translation builds a source-to-target mapping and checks text-box completeness, page numbers are inspected down to layouts and masters, and typography resolves Latin / East Asian fonts, size, bold, and inheritance.

## Three operating modes

| Mode | Use it for | Deliverable |
| --- | --- | --- |
| Generate | Create a new presentation from notes, documents, images or a topic | As requested, 1920×1080 HTML, lossless PDF or a PPTX companion. Supported text and tables are editable in the companion. SVG charts become pictures |
| Native edit | Author native slides from scratch or extend, reformat, translate, polish or repair an existing PPTX on its own masters, layouts and theme | Native PPTX with preserved structure |
| Audit / compare | Compare versions, order, translation, typography, numbering, or renders | Read-only report; source files remain unchanged |

```mermaid
flowchart LR
    A[Materials or PPTX] --> B{Choose a mode}
    B -->|Generate| C[Design with real content → build 16:9 HTML]
    C --> D[Audit + inspect every page → deliver HTML / PDF, optionally build an editable PPTX companion]
    B -->|Native edit| E[Freeze slide and property scope]
    E --> F[Native PPTX change]
    F --> G[Structure + property + pixel gates]
    B -->|Audit| H[Read-only manifests and differences]
```

Use Native edit to retain editable PowerPoint objects or existing masters. Choose Generate when a PPTX supplies material for HTML or PDF. For a read-only comparison, use Audit. Clarify the source's role or delivery format when ambiguity affects what the recipient can edit.

## What a generation run looks like

1. **Start with the material.** Proceed directly on a clear brief. Check sources, units, periods and qualifications. Let the evidence guide the page count.
2. **Design with real content.** Try a page that tests the design and refine the argument as the layout develops. Share an outline first if requested. Ask for a decision when a key conclusion is unresolved.
3. **Explore on request.** The 12 style presets and 34 HTML templates are optional. Go straight to a named template. When you ask for a comparison, the agent provides the number of previews you request. Storyline, imagery and copy references are available as needed.
4. **Build the HTML.** Use a custom layout or the optional starter. Add a controller as needed. At capture, each `.slide` must display on its own in a complete, stable state filling the 1920×1080 viewport. Embed required assets for single-file delivery or ship them alongside the HTML.
5. **Check the deliverables.** Audit and inspect every rendered page and test the requested interactions. Export PDF or a PPTX companion on request. Check each final file separately, including the promised editing capabilities.

**Optional text edits.** Use `edit_texts.py` on a copy only when a full HTML rewrite is authorized. It extracts supported text leaves such as headings, paragraphs and table cells from static HTML into Markdown. Extraction itself adds IDs and rewrites the HTML. After applying changes, check coverage, verify again and rebuild requested exports. Patch scoped edits in place within the authorized regions of the copy.

Start with [`SKILL.md`](../SKILL.md). The HTML export contract and verification steps are in [`tracks/html-build.md`](../tracks/html-build.md).

## Installation

Download **deck-forge.zip** from the [latest release](https://github.com/jiefeis/deck-forge/releases/latest). Extract the single `deck-forge/` directory into your agent’s skills directory, or upload the ZIP where a skill archive is accepted. For a development checkout with tests and examples, use Git.

### Codex

```powershell
git clone https://github.com/jiefeis/deck-forge.git "$env:USERPROFILE\.agents\skills\deck-forge"
```

### Claude Code

```bash
git clone https://github.com/jiefeis/deck-forge.git ~/.claude/skills/deck-forge
```

Agents with GitHub skill installation can install the repository root directly. The standard entry point is [`SKILL.md`](../SKILL.md).

If you download the GitHub ZIP instead, the extracted folder is named `deck-forge-main`; rename it to `deck-forge` — the skill name must match the directory name.

## Dependencies

```bash
pip install playwright img2pdf lxml python-pptx Pillow
python -m playwright install chromium
python scripts/check_env.py
```

`export_pptx.py diff` additionally needs `numpy`. For native rendering on Windows, install PowerPoint or WPS. The LibreOffice backend on Linux, macOS and Windows requires LibreOffice and `pip install pypdfium2`. Most OOXML auditors use only the Python standard library; Pillow powers pixel audits and contact sheets.

## Example prompts

```text
Use deck-forge to turn these meeting notes into a 16:9 consulting deck in our brand colors. Deliver HTML and a lossless PDF.
```

```text
Use deck-forge on this page: the text is stacked. Identify the belonging and sequence relationships first, then decide how to draw them — do not split it into more cards.
```

```text
Use deck-forge's client proposal examples to make the wording in this deck more concrete. Keep the layout and facts unchanged.
```

```text
Use deck-forge to restyle slides 5 and 8 using the reference slides' palette and typography.
Only background, color, and typography may change. Preserve every other slide and all object positions.
```

```text
Use deck-forge to compare the Chinese and English PPTX page by page.
Check translation completeness, box fit, and overflow. Treat the Chinese deck as the source of truth and edit English text boxes only.
```

```text
Use deck-forge to turn the HTML deck it just generated into a PPTX I can edit.
```

## Audit and export tools

```bash
# Optional HTML template exploration. List the catalog or get full metadata by slug.
python scripts/list_templates.py
python scripts/list_templates.py coral grove

# Preflight records the source. Verification writes reports, renders and contact sheets to new directories.
python scripts/forge.py preflight before.pptx --out baseline
python scripts/forge.py verify-html deck/index.html --out html-qa
python scripts/forge.py verify-pptx after.pptx --source before.pptx --scope scope.json --out native-qa
python scripts/native_charts.py inspect before.pptx
python scripts/native_charts.py apply before.pptx chart-edits.json after.pptx

# Fill the target strings in the exported plan, then apply it to the same presentation.
python scripts/translate_pptx.py extract before.pptx translation.json
python scripts/translate_pptx.py apply before.pptx translation.json translated.pptx

# Generated HTML deck: pre-export audit, lossless PDF, editable PPTX, text round-trip
python scripts/audit_html_slides.py deck/index.html
python scripts/export_pdf.py deck/index.html deck/deck.pdf
python scripts/export_pptx.py build deck/index.html deck/deck.pptx

# Only on a copy approved for a full rewrite. Keep Markdown IDs intact, then verify and export again.
python scripts/edit_texts.py extract deck/index.html
python scripts/edit_texts.py apply deck/index.html deck/index.texts.md

# Native PPTX: true order, hidden slides, shared parts, translation structure
python scripts/audit_pptx_structure.py manifest deck.pptx
python scripts/audit_pptx_structure.py compare before.pptx after.pptx

# Property-level minimal change, hidden-backup identity, page numbers, typography
python scripts/audit_pptx_properties.py before.pptx after.pptx --scope scope.json
python scripts/audit_pptx_backups.py source.pptx final.pptx --map 3:50
python scripts/audit_pptx_page_numbers.py deck.pptx
python scripts/audit_pptx_typography.py deck.pptx

# From a source checkout
python scripts/run_self_checks.py
python tools/package_skill.py --ref HEAD --output deck-forge.zip
```

## Repository layout

```text
SKILL.md                 Choose the first guide for the requested deliverable
agents/                  Display name, description and default prompt for agent clients
tracks/                  HTML authoring, native PPTX editing, translation and verification
assets/                  Optional HTML starter, design references, presets and templates
scripts/                 Generation, native chart editing, rendering and audits

Development checkout
examples/                 Four complete reference projects
tests/ and evals/         Executable regressions and behavioral scenarios
tools/package_skill.py    Build a runtime ZIP from a Git commit
```

## Limitations and license

- PowerPoint, WPS, and LibreOffice may substitute fonts differently, so final rendering in the target application is still required.
- Screenshot PDFs are crisp but their body text is generally not selectable; to change words, go back to the HTML or export a PPTX with `export_pptx.py`.
- `evals/` are maintainer-run behavioral probes, not CI; the skill's actual effect on agent behavior has not been independently measured, and one case does not establish a general effect.
- Deck Forge does not grant redistribution rights for user-provided images, fonts, or client materials.

Deck Forge is released under the [MIT License](../LICENSE). See [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) for bundled MIT components and attribution.
