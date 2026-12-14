# Author or edit native PowerPoint

Deliver an editable `.pptx`. Preserve the native package. For any existing source start with steps 1–2.

## A targeted edit

1. Freeze the source and work on a copy with an explicit output path. Before any edit run both commands.
   - `python scripts/forge.py preflight before.pptx --out baseline`
   - `python scripts/audit_pptx_structure.py manifest before.pptx --json -o baseline/before.json`
2. Use the hash, counts, order and hidden flags. Physical order follows `ppt/presentation.xml` relationships.
   Ignore slide filenames for numbering. Locate the stable slide ID, shape ID, original runs and numbering policy.
   Before changing numbers, editing shifted pages or using an unfamiliar editor, see the relevant section below.
3. Freeze both physical pages and properties. For a title on physical page 3, save this as `scope.json`.
   `{"version":1,"rules":[{"id":"title","pages":"3","properties":["text"]}]}`
   Edit only the specified runs. Preserve unrelated styles, geometry, charts, notes, timing, links and hidden state.
4. After the final write run the comparison, substituting actual pages and the applicable options below.
   `python scripts/forge.py verify-pptx after.pptx --source before.pptx --allow-slides 3 --scope scope.json --out qa-native`
   Compare both manifests by shape ID and check the changed runs and every other box on that page.
   A `text` rule covers the whole page. Without `--scope`, a page list skips property checks.
5. Complete [final checks](#final-checks), including page numbers, every rendered page and delivery hashes.

## When scope or sources need more detail

- For hidden, inserted, renumbered, reordered or cross-deck pages, map physical page, stable ID, hidden state,
  visible ordinal, displayed marker, title and mother page separately. Prove matches by content. Keep hidden
  pages in the manifest and QA even if the mother draft covers only visible pages. Remap after source changes.
- When sources divide authority or conflict, record a source matrix. Typically the current PPTX owns
  package state and live edits, the mother draft owns claims and sequence, and the case supplies evidence.
  Use the template's composition, type, density and narrative rhythm. Exclude its sample claims.
  Map every required block, reason, analogy, exhibit and conclusion to visible elements in the final deck.
- Scope only approved properties. Options include `text`, `typography`, `color`, `background`, `geometry`,
  `shape-tree`, `relationships`, `media-data`, `notes`, `timing`, `hidden`, `order` and `other`. For authorized
  insertions use `target_pages` or `target_slide_ids` with `order`. Account for shifted originals too.
- Prefer slide-local changes. Shared master, layout, theme or canvas edits need explicit authorization
  and separate verification. Shared changes fail the property audit. Never widen scope or use `--allow-shared` to pass.
- Before changing page numbers run `python scripts/audit_pptx_page_numbers.py before.pptx --mode auto --numbering physical`.
  Use the actual policy. Check direct footer text, `slidenum` fields and slide, layout and master placeholders.
  If a single-page request affects inherited numbering, explain the impact and get an explicit decision first.

## New slides, redesigns and merges

Start blank without a source. With a template, inventory its actual masters, theme, layouts on each master, layouts in use,
placeholder roles and dimensions, page types and shared media. Match each new page to its native layout and purpose.
Follow confirmed typography, spacing, density and design choices. Let the evidence drive original work when open.
Before adding, filling or merging, run `python scripts/audit_pptx_typography.py before.pptx --include-hidden`
on each existing input. Compare same-role variation, script faces, theme and incoming fonts. Resolve conflicts
or report the proposed treatment before writing. Recheck those roles afterward.

Use editable paragraphs, tables, workbook-backed charts and connected shapes where recipients need them.
For complex diagrams map exact node wording, shared paths, directed branches, scale and return edges.
Draw the relationships. Have an independent reviewer trace each connection both ways against the raw source
and final render, or take a fresh separate second pass. [Diagram recipes](../assets/design/consulting-diagrams.md) are optional.
Clone shapes and groups with fresh IDs. Carry image, chart, OLE and VML relationships and content types.
Check `sldNum`, footer and date placeholders separately. Remove slides only when authorized, updating both
`sldIdLst` and relationships on the copy. Keep required layouts, masters, theme and dependencies. Reopen and verify.

## Changing native charts

Run `python scripts/native_charts.py inspect before.pptx` for physical pages, shape IDs, fields, formulas and workbook status.
For existing column, bar, line or scatter points, use exact old values and JSON numbers for numeric edits in `edits.json`.
`{"edits":[{"page":1,"shape_id":"2","field":"series.0.category.0","from":"East","to":"Eastern region"}]}`
Run `python scripts/native_charts.py apply before.pptx edits.json after.pptx` to a new file.
Reinspect, run `python scripts/native_charts.py audit after.pptx --json` and open Edit Data where available.
Verify formulas, all linked caches, embedded cells, type, formatting and untouched values. Report rejected
fields or unsafe sources. Never flatten or change only a cache. Grant `media-data` only to owning slides,
adding `text` only for authorized slide text. Check field-level readback against the plan.

## When an editor rewrites the package

Qualify unfamiliar editors with a no-op round trip on scratch before editing. Compare IDs, order, hidden flags,
notes, shared parts and relationships by resolved type, mode and content. If these drift, retain that output
only as a candidate. Rebase permitted work onto the original package even when other pages look identical.
For a directly formatted tree with all dependencies already on the original target slide, use
`python scripts/transplant_pptx_slides.py before.pptx candidate.pptx after.pptx --pages 3 --component shape-tree`.
Prove identity with stable ID plus title or a unique exact title. For shifted pages replace `--pages` with
reviewed `--map SOURCE:CANDIDATE` pairs. Use paired title assertions for intentional title changes.
Stop on uncertain dependencies, inheritance or old ID bindings. Use a dependency-aware editor instead.
Require equal same-engine pixels on the candidate and rebased targets, then rerun all baseline checks.

## Final checks

Use the comparison above for edits. For a new deck run `python scripts/forge.py verify-pptx after.pptx --out qa-new`.
Add `--numbering` with the actual policy, `--expect-font ROLE=FONT,SIZE,BOLD` for confirmed roles and
`--backup-map N:M` to the comparison for each original and hidden backup.
The standalone equivalent is `python scripts/audit_pptx_page_numbers.py after.pptx --mode auto --numbering physical`
(`physical`, `visible` or `none`). Use `--mode native` for inherited fields. Check missing, duplicate and offset markers
against actual renders. The sequence check starts at one. Document unsupported offsets and verify them separately.
Check structure, property, chart, typography, backup and pixel results individually. Resolve unused scope rules.
For changed order use `audit_rendered_pages.py` with proven `--page-map N:M` pairs. Only listed pairs are checked.
Cover every retained page and inspect additions. Verify backup dependencies and pixel identity on backups and protected hidden pages.

Inspect every visible and hidden page using the same actual engine for both decks. Keep hidden renders in scratch.
Review changed, dense or suspect pages full-size, and the entire deck full-size after master, layout, theme or renderer changes.
Check fonts, wraps, proofing marks, icons, backgrounds, charts and numbers. Scan recurring defects across all pages,
report the full affected set and repair only within scope. Test requested paragraph, cell or series edits on a copy.
Disclose missing visuals with `--structural-only` even on PASS. Recheck the live SHA-256 before replacement.
If changed, retain the candidate, remap on a fresh baseline and repeat edits and QA. Verify delivery SHA-256 against
the audited file. Rerun checks on the final path after a mismatch or later save.
