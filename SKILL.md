---
name: deck-forge
description: >-
  Build HTML/PDF slide decks, author or edit native PowerPoint presentations,
  translate or polish slide copy, compare versions and verify saved decks.
  Use for 做PPT、做成幻灯片、HTML 演示、改 PPT、套用原母版、翻译 PPT 和逐页核查.
---

# Deck Forge

Start with what the recipient needs to present or edit. Open the relevant guide first.

- [HTML and PDF](tracks/html-build.md) for web decks, scoped revisions, exports and optional PPTX companions.
- [Native PowerPoint](tracks/pptx-native.md) for named changes, editable objects or real masters.
- [Translation and QA](tracks/translate-and-qa.md) for in-layout language work and read-only comparisons.

Preserve a named PPTX edit as native. If the source's role is unclear, ask before extracting or editing
whether to retain editable PowerPoint or reuse its content for HTML/PDF and lose native editability.
With a clear brief, proceed directly. Create an original design from the content. Honor requested outlines,
options, templates and brand decisions. Open design references only on request or for a specific problem.

Record inputs, requested outputs and permitted changes. Preserve approved wording and blanks.
Follow the latest user decisions. Treat suggestions as proposals. Revisit affected claims after corrections.
Resolve conflicting sources by role. Trace claims, quotes and numbers to source passages. Check subject,
unit, period, attribution and qualifiers. Ask for essential missing facts or mark them provisional.
Label examples. Keep fill-in fields editable where supported and explain the limits of static output.

Run commands from this folder with quoted project paths. Keep evidence separate. Comparisons leave inputs intact.
Before revising, run `python scripts/forge.py preflight SOURCE --out NEW_QA_DIR` and work on a copy.
It records the environment, page count and named file's SHA-256. Leave editors with unsaved changes open.
Before authorized replacement, recheck the live hash. If changed, keep the candidate, rebase and reverify.

After the final write, recheck facts, inspect every rendered page and test requested interactions or edits.
Match the delivered hash to the audited file. Any later save or mismatch requires fresh checks.
Report path, page count, editing limits and incomplete verification.
