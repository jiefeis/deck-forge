# Translate, polish or compare a deck

For a report, go straight to [read-only comparison](#read-only-comparison). For edits, keep the requested
format and use a copy. Translate an existing PowerPoint natively. Put reports and renders in fresh scratch folders.

## Local wording edits

- For specific PPTX words or boxes follow the [native targeted edit](pptx-native.md#a-targeted-edit), from baseline through final checks.
- For HTML use a [scoped patch](html-build.md#revise-within-scope). Preserve unrelated bytes, encoding and line endings.
- Check each target box against the original and preserve other text. Explain that the language scan covers
  the whole deck even with `--allow-slides`. Never broaden edits or exceptions to clear unrelated text.

## Wording and fit

Preserve title intent (question or statement), fused headings, emphasis, numbering, approved wording and
hidden originals. Match the reader's tone and vocabulary. Keep product names and parallel role labels.
Check owners, actions, dates, units, score scales, qualifiers and attribution against the original source.
Use [copy examples](../assets/design/copy-examples.md) only on request or for a specific wording problem.

Shorten the translation without dropping meaning before considering smaller type. Changing type size,
boxes or line breaks needs permission. Check bilingual pairs, CJK glyphs, punctuation, line breaks and fallback.
Verify OCR against the original pixels, including signs, decimals, small legends, symbols and units.

## Whole PowerPoint translation

Before editing run `python scripts/forge.py preflight source.pptx --out scratch/baseline` and
`python scripts/audit_pptx_structure.py manifest source.pptx --json -o scratch/before.json`.
Use the [native safeguards](pptx-native.md) for editors, scope and delivery. Record a stable slide ID map
before writing. Follow `ppt/presentation.xml` relationships through every physical page, including hidden ones.
If order or numbering shifts, record physical index, ID, hidden state, visible ordinal, displayed marker,
title and corresponding source page. Confirm with distinctive content. Keep order fallback provisional.

Match every source box to one target role. Include titles, subtitles, body, footnotes, labels, tables, captions,
diagram and image text, chart titles, axes, series and categories. Mark each as translated or document an
exact page and box exception with its reason. Shorter copy still needs complete coverage.

1. Extract once with `python scripts/translate_pptx.py extract source.pptx scratch/translation.json`.
   This covers slide text, tables and supported classic single-plot column, bar, line, scatter, pie and doughnut
   chart labels. An unsupported chart or unsafe workbook stops extraction. Report the blocking slide and shape.
2. Edit only `target` in the UTF-8 plan. Leave approved unchanged text as `null`. Where `source_runs` exists,
   one string per run can preserve emphasis and links. Keep paragraphs, fields, IDs, formatting and relationships.
   Check `manual_review`, images, SmartArt, fields, shared parts and notes separately. Report any uncovered text.
3. Apply to the exact SHA-256-bound source. Both commands require new destinations.
   `python scripts/translate_pptx.py apply source.pptx scratch/translation.json translated.pptx`
   Check all caches sharing each translated label against its embedded workbook cell. Preserve numeric data,
   date categories, formats and formulas. Check chart links, point counts and cells in the later `native-charts.json` audit.

## Verify the saved translation

For an eight-page text-only example use `{"version":1,"rules":[{"id":"translation","pages":"1-8","properties":["text"]}]}`
in `scratch/scope.json`. Substitute actual authorized physical pages and properties. Add `media-data` only
on slides owning changed charts or workbooks. Check specific fields and all other boxes against the plan.
For Chinese to English run both checks below. For English to Chinese use `zh` in both.

```sh
python scripts/forge.py verify-pptx translated.pptx --source source.pptx --allow-slides 1-8 --scope scratch/scope.json --target-language en --out scratch/qa
python scripts/audit_pptx_structure.py compare source.pptx translated.pptx --allow-slides 1-8 --map-slides id --translation-check --target-language en --strict-translation
```

Require strict ID mapping. Automatic order fallback fails strict review. Inspect matches by shape ID,
unique placeholder or conservative geometry. Resolve missing or extra boxes, changed title intent and language residue.
For justified exceptions pass `--translation-exceptions FILE` to both commands. See
`python scripts/audit_pptx_structure.py compare --help` for exact page and box rules. Reject broad,
ambiguous or unused rules. `allow_chart_terms` needs the target page, exact key such as `chart:2/series.0.name`
and full unchanged term. Read the result even on success. Other languages require separate language review.

## Read-only comparison

Identify both versions by content and SHA-256. Leave inputs untouched. Keep fixes for a separate scoped edit.
For an ordinary version comparison run `python scripts/forge.py verify-pptx target.pptx --source source.pptx --out scratch/compare`.
Without `--target-language`, its PASS covers only the checks that ran and leaves translation checks `not-run`.
For a read-only translation review, also run the strict ID-mapped check from
[Verify the saved translation](#verify-the-saved-translation) for the actual target language (`en` or `zh`)
and reviewed exceptions while keeping both inputs untouched, rendered on the same engine, and hash-verified.
Review manifests, structural and property differences and rendered evidence. A nonzero exit may signal
real differences or a tool failure. Map by ID and corroborate shifted pages with titles, content and renders.
Distinguish physical order, visible sequence, displayed numbers and hidden flags. Use `--backup-map N:M`
for each original and hidden backup. Check native dependencies and pixel equality. Recheck both input hashes.
Report differences by physical page and object, distinguishing package changes from visual changes.

## Inspect all formats

When separate renders are needed run `python scripts/render_pptx.py source.pptx scratch/source --engine auto --include-hidden`.
Use the same actual PowerPoint, WPS or LibreOffice engine for both files. Windows uses `scripts/render_pptx.ps1`.
For HTML run `python scripts/forge.py verify-html index.html --out scratch/html-qa` and test the delivered browser deck.
For PDF or mixed formats render the actual files at consistent dimensions. Map corresponding pages before comparison.
`python scripts/make_contact_sheet.py --row source=scratch/source --row target=scratch/target --output scratch/sheet.png`
aligns page images. Use `audit_rendered_pages.py` with `--allow-slides` for aligned pages or `--page-map N:M`
for explicit pairs only. Cover all remaining pages separately. Investigate renderer or font differences visually.

Read every page, hidden included. Inspect dense, changed or suspect pages full-size, all pages after shared or engine changes.
Check wraps, orphans, overlap, fills, numbers, notes, icons, logos and legends. Test color distinctions in grayscale.
Scan the entire deck for recurring defects and report all affected pages. Fix only within an authorized edit.
For proofing squiggles, disable live proofing during export or mark runs no-proof when authorized. Rerender after fixes.
Disclose missing visual verification with `--structural-only`. Repeat checks after every final write and verify
that the delivered SHA-256 matches the last audited file.
