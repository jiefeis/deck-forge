#!/usr/bin/env python3
"""Round-trip editable HTML deck copy through one Markdown file.

``extract`` assigns stable ``data-text-id`` values to editable text leaves and
writes their inner HTML to a Markdown companion. ``apply`` reads that companion
and rejects duplicate or unknown IDs before writing. In-place writes create
``.bak``, ``.bak.1``, ... backups unless ``--no-backup`` is used.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from html import escape
import os
import re
import shutil
import sys
from pathlib import Path
from typing import NoReturn, Sequence
from uuid import uuid4

try:
    from lxml import etree
    from lxml import html as lhtml
except ImportError:
    sys.exit("edit_texts: lxml required. Run: pip install lxml")


MARKER = "deck-forge:id="
MARKER_RE = re.compile(r"<!--\s*deck-forge:id=(\S+)\s*-->")
SLIDE_SECTION_RE = re.compile(r"^## Slide \d+ - .+$")
INLINE_TAGS = frozenset(
    {
        "a", "abbr", "b", "br", "code", "del", "em", "i", "ins", "mark",
        "q", "s", "small", "span", "strong", "sub", "sup", "u", "wbr",
    }
)
TEXT_CONTAINER_TAGS = frozenset(
    {
        "blockquote", "caption", "dd", "div", "dt", "figcaption", "h1", "h2",
        "h3", "h4", "h5", "h6", "label", "li", "p", "td", "th",
    }
)


def _fail(message: str) -> NoReturn:
    print(f"edit_texts: {message}", file=sys.stderr)
    raise SystemExit(2)


def _same_file(a: Path, b: Path) -> bool:
    return a.resolve() == b.resolve() or (a.exists() and b.exists() and a.samefile(b))


def _check_paths(html: Path, texts: Path, output: Path | None = None) -> None:
    if _same_file(texts, html) or (output is not None and _same_file(texts, output)):
        _fail(f"texts file conflicts with the HTML input or output: {texts}")
    target = (output or texts).resolve()
    backup = html.with_suffix(html.suffix + ".bak")

    def numbered(path: Path) -> bool:
        return path.suffix[1:].isdigit() and path.with_suffix("") == backup

    if _same_file(target, backup) or numbered(target) or (
            target.exists() and target.stat().st_nlink > 1 and any(
                numbered(p) and _same_file(p, target) for p in backup.parent.iterdir())):
        _fail(f"output conflicts with an HTML backup: {target}")


@contextmanager
def _temporary_for(path: Path):
    temporary = path.parent / f".edit-texts-{uuid4().hex}.tmp"
    temporary.touch(mode=0o600, exist_ok=False)
    try:
        yield temporary
    finally:
        temporary.unlink(missing_ok=True)


def _make_backup(path: Path) -> Path:
    base = path.with_suffix(path.suffix + ".bak")
    with _temporary_for(path) as temporary:
        # Copy bytes only: inheriting a Windows read-only flag would block unlink.
        shutil.copyfile(path, temporary)
        destination = base
        number = 0
        while True:
            try:
                os.link(temporary, destination)
                return destination
            except FileExistsError:
                number += 1
                destination = base.with_name(f"{base.name}.{number}")


def _write_atomic(path: Path, content: str) -> None:
    with _temporary_for(path) as temporary:
        temporary.write_text(content, encoding="utf-8")
        if os.name != "nt" and path.exists():
            shutil.copymode(path, temporary)
        temporary.replace(path)


def _parse_document(path: Path):
    return lhtml.document_fromstring(path.read_text(encoding="utf-8"))


def _write_document(document, path: Path) -> None:
    rendered = lhtml.tostring(
        document,
        encoding="unicode",
        doctype="<!DOCTYPE html>",
    )
    _write_atomic(path, rendered)


def _inner_html(element) -> str:
    fragments: list[str] = [escape(element.text or "", quote=False)]
    for child in element:
        if isinstance(child, etree._Comment):
            fragments.append(escape(child.tail or "", quote=False))
        else:
            fragments.append(lhtml.tostring(child, encoding="unicode"))
    return "".join(fragments).strip()


def _replace_inner_html(element, value: str) -> None:
    for child in list(element):
        element.remove(child)
    wrapper = lhtml.fragment_fromstring(value, create_parent="deckforge-fragment")
    element.text = wrapper.text
    for child in list(wrapper):
        wrapper.remove(child)
        element.append(child)


def _is_editable_leaf(element) -> bool:
    if not isinstance(element.tag, str) or element.tag.casefold() not in TEXT_CONTAINER_TAGS:
        return False
    if not "".join(element.itertext()).strip():
        return False
    if not all(
        not isinstance(child.tag, str) or child.tag.casefold() in INLINE_TAGS
        for child in element
    ):
        return False
    return not any(
        isinstance(node.tag, str) and node.tag.casefold() in TEXT_CONTAINER_TAGS
        for node in element.iter()
        if node is not element
    )


def _slide_nodes(document) -> list[object]:
    return document.xpath(
        "//*[contains(concat(' ', normalize-space(@class), ' '), ' slide ')]"
    )


def _next_text_id(slide_number: int, ordinal: int, used: set[str]) -> tuple[str, int]:
    candidate_ordinal = ordinal
    while True:
        candidate = f"s{slide_number:02d}t{candidate_ordinal:02d}"
        if candidate not in used:
            return candidate, candidate_ordinal
        candidate_ordinal += 1


def extract(html_path: Path, texts_path: Path, backup: bool = True) -> None:
    html_path, texts_path = html_path.resolve(), texts_path.resolve()
    _check_paths(html_path, texts_path)
    document = _parse_document(html_path)
    used_ids = set(_elements_by_text_id(document))
    output = [
        f"# Editable text - {html_path.stem}",
        "# Edit content below each marker. Keep marker comments unchanged.",
        "# Inline HTML such as <em>, <span>, and <br> is preserved.",
        "",
    ]
    count = 0

    for slide_number, slide in enumerate(_slide_nodes(document), 1):
        classes = [part for part in (slide.get("class") or "").split() if part != "slide"]
        label = " ".join(classes) or f"slide {slide_number}"
        output.append(f"## Slide {slide_number} - {label}")
        ordinal = 0
        for element in slide.iter():
            if element is slide or not _is_editable_leaf(element):
                continue
            ordinal += 1
            text_id = element.get("data-text-id")
            if not text_id:
                text_id, ordinal = _next_text_id(slide_number, ordinal, used_ids)
                element.set("data-text-id", text_id)
            used_ids.add(text_id)
            output.extend(
                [
                    f"<!-- {MARKER}{text_id} -->",
                    _inner_html(element),
                    "",
                ]
            )
            count += 1
        output.append("")

    if backup:
        print(f"  Backup: {_make_backup(html_path)}")
    _write_document(document, html_path)
    _write_atomic(texts_path, "\n".join(output))
    print(f"  Extracted {count} editable strings -> {texts_path}")
    print(f"  Stamped data-text-id into {html_path} (re-saved).")


def _clean_text_block(block: str) -> str:
    lines = [line for line in block.splitlines() if not SLIDE_SECTION_RE.match(line)]
    return "\n".join(lines).strip()


def _parse_texts(text: str) -> dict[str, str]:
    matches = list(MARKER_RE.finditer(text))
    result: dict[str, str] = {}
    duplicates: set[str] = set()
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        text_id = match.group(1)
        if text_id in result:
            duplicates.add(text_id)
            continue
        result[text_id] = _clean_text_block(text[match.end():end])
    if duplicates:
        _fail("duplicate markers in texts file: " + ", ".join(sorted(duplicates)))
    return result


def _elements_by_text_id(document) -> dict[str, object]:
    result: dict[str, object] = {}
    duplicates: set[str] = set()
    for element in document.xpath("//*[@data-text-id]"):
        text_id = element.get("data-text-id")
        if text_id in result:
            duplicates.add(text_id)
            continue
        result[text_id] = element
    if duplicates:
        _fail("duplicate data-text-id in HTML: " + ", ".join(sorted(duplicates)))
    return result


def apply(
    html_path: Path,
    texts_path: Path,
    out_path: Path,
    backup: bool = True,
) -> None:
    html_path, out_path = html_path.resolve(), out_path.resolve()
    _check_paths(html_path, texts_path, out_path)
    document = _parse_document(html_path)
    requested = _parse_texts(texts_path.read_text(encoding="utf-8"))
    elements = _elements_by_text_id(document)
    missing = requested.keys() - elements.keys()
    if missing:
        _fail("IDs not found in HTML: " + ", ".join(sorted(missing)))
    targeted = {elements[text_id]: text_id for text_id in requested}
    overlapping = sorted(
        text_id for element, text_id in targeted.items()
        if any(ancestor in targeted for ancestor in element.iterancestors())
    )
    if overlapping:
        _fail("overlapping nested data-text-id targets: " + ", ".join(overlapping))

    changed = 0
    for text_id, replacement in requested.items():
        element = elements[text_id]
        if _inner_html(element) != replacement:
            _replace_inner_html(element, replacement)
            changed += 1

    if backup and _same_file(out_path, html_path):
        print(f"  Backup: {_make_backup(html_path)}")
    _write_document(document, out_path)
    print(f"  Applied {changed} change(s) -> {out_path}")
    print("  Now re-run: export_pdf.py <deck.html>")


def _existing_file(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file not found: {path}")
    return path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    extract_parser = commands.add_parser("extract", help="write editable copy to Markdown")
    extract_parser.add_argument("html", type=_existing_file)
    extract_parser.add_argument("texts", nargs="?", type=Path)
    extract_parser.add_argument("--no-backup", action="store_true")

    apply_parser = commands.add_parser("apply", help="apply Markdown copy to HTML")
    apply_parser.add_argument("html", type=_existing_file)
    apply_parser.add_argument("texts", type=_existing_file)
    apply_parser.add_argument("output", nargs="?", type=Path)
    apply_parser.add_argument("--no-backup", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    # Printed paths may contain non-ASCII; never let a cp1252/cp936 console
    # pipe kill the run with UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    if args.command == "extract":
        texts_path = (
            args.texts.expanduser().resolve()
            if args.texts is not None
            else args.html.with_suffix(".texts.md")
        )
        extract(args.html, texts_path, backup=not args.no_backup)
    else:
        output = (
            args.output.expanduser().resolve()
            if args.output is not None
            else args.html
        )
        apply(args.html, args.texts, output, backup=not args.no_backup)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
