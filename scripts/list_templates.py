#!/usr/bin/env python3
"""Print a short shortlist view of the bold HTML template catalog.

    python scripts/list_templates.py            # one line per template
    python scripts/list_templates.py coral grove  # full metadata for candidates

The full index stays the source of truth; this only avoids reading all of it
before a shortlist exists.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

INDEX = Path(__file__).resolve().parent.parent / "assets" / "bold-template-pack" / "selection-index.json"


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    templates = json.loads(INDEX.read_text(encoding="utf-8"))["templates"]
    if not argv:
        print("slug | formality | density | scheme | tagline")
        for t in templates:
            print(f"{t['slug']} | {t['formality']} | {t['density']} | {t['scheme']} | {t['tagline']}")
        return 0
    by_slug = {t["slug"]: t for t in templates}
    unknown = [slug for slug in argv if slug not in by_slug]
    if unknown:
        print(f"list_templates: unknown slug(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    print(json.dumps([by_slug[slug] for slug in argv], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
