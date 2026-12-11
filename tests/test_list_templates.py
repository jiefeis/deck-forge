#!/usr/bin/env python3
"""Regression test for scripts/list_templates.py (standalone or pytest)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "list_templates.py"
INDEX = ROOT / "assets" / "bold-template-pack" / "selection-index.json"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], capture_output=True,
                          text=True, encoding="utf-8")


def test_short_view_lists_every_template_compactly() -> None:
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    result = run()
    assert result.returncode == 0, result.stderr
    lines = result.stdout.strip().splitlines()
    assert len(lines) == index["template_count"] + 1
    assert {line.split(" | ")[0] for line in lines[1:]} == {t["slug"] for t in index["templates"]}
    assert len(result.stdout.encode("utf-8")) < INDEX.stat().st_size / 2


def test_candidate_metadata_and_unknown_slug() -> None:
    result = run("coral")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)[0]["slug"] == "coral"
    assert run("coral", "no-such-template").returncode == 2


if __name__ == "__main__":
    test_short_view_lists_every_template_compactly()
    test_candidate_metadata_and_unknown_slug()
    print("RESULT: all passed")
