#!/usr/bin/env python3
"""
Regression tests for scripts/edit_texts.py.

Focus: the lxml round-trip must NOT corrupt the deck. These guard the concerns
that a full re-serialize could change inline <script>/<style> content, alter
URLs, drop slides, or touch text the user didn't edit.

Run standalone (no pytest needed):   python tests/test_edit_texts.py
Or under pytest if installed:         python -m pytest tests/
"""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True  # keep the skill dir clean (no scripts/__pycache__)

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("edit_texts", ROOT / "scripts" / "edit_texts.py")
ET = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ET)

# A deck that exercises the tricky bits: an inline <script> with `<` and `&&`,
# a <style> with a `>` child selector, a font URL with `&`, accent <span>/<em>,
# a mixed number+unit leaf, a visible .deck-controls bar, and CJK text.
SAMPLE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=A:wght@400&family=B&display=swap" rel="stylesheet">
<style>.a > .b{color:red}.slide.active{display:flex}</style>
</head><body>
<div class="deck-viewport"><main class="deck-stage" id="deckStage">
  <section class="slide cover active">
    <h1>让增长<br><em>有迹可循</em></h1>
    <p class="sub">原始副标题</p>
    <div class="big">63<span class="unit">%</span></div>
  </section>
  <section class="slide">
    <h2>第二页</h2>
    <ul><li>要点一</li><li>要点二</li></ul>
    <div class="foot"><span>LUMEN</span><span class="pageno">02</span></div>
  </section>
</main></div>
<div class="deck-controls"><button>prev</button><button>next</button></div>
<script>
class P{constructor(){this.n=document.querySelectorAll('.slide').length;}
go(i){for(let k=0;k<this.n;k++){if(k<i&&i>0){}}}}
window.presentation=new P();
</script>
</body></html>
"""

FAILS: list[str] = []


def check(cond, msg):
    if cond:
        print(f"  PASS  {msg}")
    else:
        print(f"  FAIL  {msg}")
        FAILS.append(msg)


def write(tmp: Path, name: str, text: str) -> Path:
    p = tmp / name
    p.write_text(text, encoding="utf-8")
    return p


def run():
    tmp = Path(tempfile.mkdtemp(prefix="deckforge-test-")).resolve()
    html = write(tmp, "deck.html", SAMPLE)
    texts = tmp / "deck.texts.md"

    # --- extract -----------------------------------------------------------
    ET.extract(html, texts)
    txt = texts.read_text(encoding="utf-8")
    html_after_extract = html.read_text(encoding="utf-8")

    check("有迹可循" in txt, "extract: captures CJK + inline-tag leaf")
    check(txt.count("<!-- deck-forge:id=s01") >= 3, "extract: per-slide ids assigned (slide 1)")
    check('data-text-id="s01t01"' in html_after_extract, "extract: stamps ids into HTML")
    check((tmp / "deck.html.bak").exists(), "extract: writes a .bak backup by default")
    # guard the phantom-id regression: the header/comments must not parse as ids,
    # and every parsed id must really exist in the stamped HTML.
    parsed = ET._parse_texts(txt)
    check("..." not in parsed and all("deck-forge" not in k for k in parsed),
          "extract: header text not mis-parsed as a phantom id")
    check(all(f'data-text-id="{k}"' in html_after_extract for k in parsed),
          "extract: every parsed id exists in the HTML")
    # extract must not duplicate accent spans as their own ids
    check(txt.count("有迹可循") == 1,
          "extract: inline accent not captured as a separate id")

    # lxml re-serialize must preserve script/style/url integrity
    check("window.presentation=new P()" in html_after_extract,
          "round-trip: inline <script> body preserved")
    check("k<i" in html_after_extract, "round-trip: '<' inside <script> not corrupted")
    check(".a > .b{color:red}" in html_after_extract,
          "round-trip: '>' selector inside <style> preserved")
    check("fonts.googleapis.com/css2?family=A" in html_after_extract,
          "round-trip: font URL host/path preserved")
    check(html_after_extract.count('class="slide') == 2,
          "round-trip: no slides dropped/added")

    # --- apply edits -------------------------------------------------------
    # change cover title (keep inline tags), subtitle, and the number-in-mixed-leaf
    new = txt
    new = new.replace("让增长<br><em>有迹可循</em>", "把钱<br><em>花在刀刃上</em>")
    new = new.replace("原始副标题", "改过的副标题")
    new = new.replace('63<span class="unit">%</span>', '72<span class="unit">%</span>')
    texts.write_text(new, encoding="utf-8")

    out = tmp / "deck.out.html"
    ET.apply(html, texts, out)
    res = out.read_text(encoding="utf-8")

    check("花在刀刃上" in res and "<em>花在刀刃上</em>" in res,
          "apply: edited title written back WITH inline <em> preserved")
    check("有迹可循" not in res, "apply: old title text fully replaced")
    check("改过的副标题" in res, "apply: subtitle changed")
    check('72<span class="unit">%</span>' in res,
          "apply: mixed number+unit leaf changed, unit span kept")
    # untouched text must remain
    check("第二页" in res and "要点一" in res, "apply: untouched slides unchanged")
    # script/style still intact after apply too
    check("window.presentation=new P()" in res, "apply: <script> still intact")
    check(".slide.active{display:flex}" in res, "apply: <style> still intact")

    # --- idempotency: applying the same texts again changes nothing --------
    out2 = tmp / "deck.out2.html"
    ET.apply(out, texts, out2)
    check(out.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8"),
          "apply: idempotent (re-apply is a no-op)")

    # --- re-extract after a structural edit: no duplicate ids, no misalign --
    html2 = write(tmp, "deck2.html", SAMPLE)
    texts2 = tmp / "deck2.texts.md"
    ET.extract(html2, texts2, backup=False)
    stamped = html2.read_text(encoding="utf-8")
    # insert a fresh leaf between the first and second stamped paragraphs
    stamped = stamped.replace('<p class="sub"',
                              '<p class="inserted">插入段</p><p class="sub"', 1)
    html2.write_text(stamped, encoding="utf-8")
    ET.extract(html2, texts2, backup=False)
    ids = re.findall(r'data-text-id="([^"]+)"', html2.read_text(encoding="utf-8"))
    check(len(ids) == len(set(ids)),
          "re-extract: no duplicate data-text-id after inserting a leaf")
    parsed2 = ET._parse_texts(texts2.read_text(encoding="utf-8"))
    check(parsed2.get("s01t02") == "原始副标题",
          "re-extract: existing id still maps to its original text")
    new_ids = [k for k, v in parsed2.items() if v == "插入段"]
    check(len(new_ids) == 1 and new_ids[0] not in ("s01t01", "s01t02", "s01t03"),
          "re-extract: inserted leaf gets a fresh non-conflicting id")

    # --- apply with a missing id: abort before writing anything -------------
    texts.write_text(new + "\n<!-- deck-forge:id=zz99 -->\n没有这个块\n",
                     encoding="utf-8")
    code = 0
    try:
        ET.apply(html, texts, tmp / "deck.out3.html", backup=False)
    except SystemExit as e:
        code = e.code
    check(code == 2, "apply: exits 2 when an edit references a missing id")
    check(not (tmp / "deck.out3.html").exists(),
          "apply: no partial output written on a missing id")

    source = '<section class="slide"><p data-text-id="a">old</p></section>'
    edit = "<!-- deck-forge:id=a -->\nnew\n"
    missing = edit + "<!-- deck-forge:id=missing -->\none\n"

    def rejected(label, *args, deck=source, copy=edit, ids=()):
        with tempfile.TemporaryDirectory(dir=tmp) as folder:
            root = Path(folder)
            original = write(root, "d.html", deck)
            write(root, "d.html.bak", "first backup")
            write(root, "out.html", "previous output")
            write(root, "t.md", copy)
            (root / "alias").hardlink_to(original)
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            result = subprocess.run([sys.executable, "-B", "-X", "utf8", ET.__file__, *args],
                                    cwd=root, capture_output=True, encoding="utf-8")
            check(result.returncode == 2 and all(i in result.stderr for i in ids)
                  and before == {p.name: p.read_bytes() for p in root.iterdir()}, label)

    rejected("apply: missing id leaves HTML and backup alone", "apply", "d.html", "t.md",
             copy=missing, ids=("missing",))
    rejected("apply: report all missing ids and preserve existing output",
             "apply", "d.html", "t.md", "out.html",
             copy=missing + "<!-- deck-forge:id=other -->\ntwo", ids=("missing", "other"))
    rejected("apply: duplicate marker aborts without writes", "apply", "d.html", "t.md",
             copy=edit + edit, ids=("duplicate", "a"))
    rejected("apply: duplicate HTML id aborts without writes", "apply", "d.html", "t.md",
             deck=source * 2, ids=("duplicate", "a"))
    rejected("extract: duplicate HTML id aborts without writes", "extract", "d.html", "t.md",
             deck=source * 2, ids=("duplicate", "a"))
    for args in (("extract", "d.html", "d.html"), ("extract", "d.html", "alias"),
                 ("extract", "d.html", "d.html.bak"), ("extract", "d.html", "d.html.bak.1"),
                 ("apply", "d.html", "alias"), ("apply", "d.html", "t.md", "t.md"),
                 ("apply", "d.html", "t.md", "d.html.bak")):
        rejected("collision leaves all files intact: " + " ".join(args), *args)

    first = (tmp / "deck.html.bak").read_bytes()
    stamped_bytes = html.read_bytes()
    texts.write_text(new, encoding="utf-8")
    ET.apply(html, texts, html)
    second = tmp / "deck.html.bak.1"
    check((tmp / "deck.html.bak").read_bytes() == first and second.is_file()
          and second.read_bytes() == stamped_bytes and html.read_bytes() == out.read_bytes(),
          "apply: repeated backup preserves .bak and saves the previous HTML to .bak.1")

    for target in (html, texts):
        target.write_text(source if target == html else "saved copy", encoding="utf-8")
        previous = target.read_bytes()
        names = set(tmp.iterdir())
        replace = os.replace

        def locked(src, dst):
            if Path(dst) == target:
                assert Path(src).parent == target.parent
                raise PermissionError("destination locked")
            return replace(src, dst)

        with patch.object(os, "replace", locked):
            try:
                ET.extract(html, texts, backup=False)
            except PermissionError:
                check(target.read_bytes() == previous and set(tmp.iterdir()) == names,
                      f"extract: failed replacement leaves {target.name} intact and no temp file")
            else:
                check(False, f"extract: bypassed atomic replacement of {target.name}")

    # --- HTML comment inside a leaf: text after the comment survives --------
    html3 = write(tmp, "deck3.html",
                  SAMPLE.replace('<p class="sub">原始副标题</p>',
                                 '<p class="sub">前段 <!-- note --> 后段</p>'))
    texts3 = tmp / "deck3.texts.md"
    ET.extract(html3, texts3, backup=False)
    check("后段" in texts3.read_text(encoding="utf-8"),
          "extract: text after an HTML comment not dropped")

    literal = write(tmp, "entities.html", '<section class="slide"><p>Use &lt;summary&gt; &amp; '
                    '<!-- note -->&lt;tail&gt; <strong>bold &amp; plain</strong> &lt;end&gt;</p></section>')
    companion = literal.with_suffix(".md")
    ET.extract(literal, companion, backup=False)
    fragment = companion.read_text(encoding="utf-8").replace("Use ", "Take ")
    companion.write_text(fragment, encoding="utf-8")
    ET.apply(literal, companion, literal, backup=False)
    para = ET._parse_document(literal).xpath("//p")[0]
    check(para.text_content() == "Take <summary> & <tail> bold & plain <end>",
          "round-trip: literal entities in plain text and comment tails survive unrelated edits")
    check([child.tag for child in para] == ["strong"], "round-trip: only real inline markup becomes elements")

    # --- body line starting with '## ' round-trips intact -------------------
    html4 = write(tmp, "deck4.html",
                  SAMPLE.replace("<li>要点一</li>", "<li>## 标题写法</li>"))
    texts4 = tmp / "deck4.texts.md"
    ET.extract(html4, texts4, backup=False)
    parsed4 = ET._parse_texts(texts4.read_text(encoding="utf-8"))
    check(any(v == "## 标题写法" for v in parsed4.values()),
          "parse: body line starting with '## ' kept (only '## Slide N' stripped)")
    ET.apply(html4, texts4, html4, backup=False)
    check("## 标题写法" in html4.read_text(encoding="utf-8"),
          "round-trip: '## ' body line survives an unedited apply")

    # --- nested container inside inline wrapper (div > a > div) -------------
    nested = write(tmp, "nested.html",
                   '<section class="slide"><div><a href="#"><div>Details</div></a></div>'
                   '<p>Separate</p></section>')
    nested_md = nested.with_suffix(".texts.md")
    ET.extract(nested, nested_md, backup=False)
    nested_ids = ET._parse_texts(nested_md.read_text(encoding="utf-8"))
    check(len(nested_ids) == 2 and sorted(nested_ids.values()) == ["Details", "Separate"],
          "extract: skips outer container wrapping nested block via inline tag")
    nested_md.write_text(
        nested_md.read_text(encoding="utf-8").replace("Details", "Updated").replace("Separate", "Changed"),
        encoding="utf-8",
    )
    ET.apply(nested, nested_md, nested, backup=False)
    reopened = ET._parse_document(nested)
    inner_div = reopened.xpath("//a/div")[0]
    check(inner_div.text_content() == "Updated" and reopened.xpath("//p")[0].text_content() == "Changed"
          and inner_div.get("data-text-id") in nested_ids,
          "apply: nested block round-trip writes every edit and keeps ids valid")
    ET.apply(nested, nested_md, nested, backup=False)  # second apply stays valid

    # inline wrappers containing non-container tags or pre-stamped inline ids stay extractable
    inline_deep = write(tmp, "inline-deep.html",
                        '<section class="slide">'
                        '<p>Year <span><time>2026</time></span></p>'
                        '<p><a href="#"><img src="x.png">Caption</a></p>'
                        '<figcaption><strong data-text-id="note-1">Alpha</strong>'
                        '<span data-text-id="note-2">Beta</span></figcaption>'
                        '<p>Hello <span data-text-id="inline-x">world</span>!</p>'
                        '</section>')
    inline_md = inline_deep.with_suffix(".texts.md")
    ET.extract(inline_deep, inline_md, backup=False)
    inline_parsed = ET._parse_texts(inline_md.read_text(encoding="utf-8"))
    check(len(inline_parsed) == 4
          and any("2026" in v for v in inline_parsed.values())
          and any("Caption" in v for v in inline_parsed.values())
          and any("Alpha" in v and "Beta" in v for v in inline_parsed.values())
          and any("Hello" in v and "world" in v for v in inline_parsed.values()),
          "extract: keeps inline wrappers with <time>, <img>, and pre-stamped inline ids")
    inline_md.write_text(
        inline_md.read_text(encoding="utf-8").replace("2026", "2027").replace("Beta", "Gamma").replace("world", "deck"),
        encoding="utf-8",
    )
    ET.apply(inline_deep, inline_md, inline_deep, backup=False)
    inline_after = ET._parse_document(inline_deep)
    check(inline_after.xpath("//time")[0].text == "2027"
          and inline_after.xpath("//*[@data-text-id='note-2']")[0].text == "Gamma"
          and inline_after.xpath("//*[@data-text-id='inline-x']")[0].text == "deck",
          "apply: deep inline tags and pre-stamped inline children round-trip intact")

    # bundled example consulting-visuals must not lose its caption/equation blocks
    example_src = ROOT / "examples" / "consulting-visuals" / "index.html"
    if example_src.is_file():
        ex_html = tmp / "consulting-visuals.html"
        ex_html.write_bytes(example_src.read_bytes())
        ex_md = tmp / "consulting-visuals.texts.md"
        ET.extract(ex_html, ex_md, backup=False)
        ex_parsed = ET._parse_texts(ex_md.read_text(encoding="utf-8"))
        ex_blob = "\n".join(ex_parsed.values())
        check(len(ex_parsed) == 32
              and "AI 概念图 · 非真实工厂或客户案例" in ex_blob
              and "100 − 12 − 8 + 5 = 85" in ex_blob,
              "extract: consulting-visuals preserves all 32 editable blocks including captions and equations")

    # legacy pre-stamped overlapping targets must abort before touching HTML or backups
    overlap = write(tmp, "overlap.html",
                    '<section class="slide"><div data-text-id="s01t01"><a href="#">'
                    '<div data-text-id="s01t02">Details</div></a></div>'
                    '<p data-text-id="s01t03">Separate</p></section>')
    overlap_bak = write(tmp, "overlap.html.bak", "original backup")
    overlap_md = write(tmp, "overlap.texts.md",
                       "<!-- deck-forge:id=s01t01 -->\n<a href=\"#\"><div>Details</div></a>\n\n"
                       "<!-- deck-forge:id=s01t02 -->\nUpdated\n\n"
                       "<!-- deck-forge:id=s01t03 -->\nChanged\n")
    overlap_before = overlap.read_bytes()
    overlap_code = 0
    try:
        ET.apply(overlap, overlap_md, overlap, backup=True)
    except SystemExit as e:
        overlap_code = e.code
    check(overlap_code == 2 and overlap.read_bytes() == overlap_before
          and overlap_bak.read_bytes() == b"original backup"
          and not (tmp / "overlap.html.bak.1").exists(),
          "apply: rejects overlapping nested data-text-id targets before writing or backing up")

    # --- CLI dispatch: extract/apply via main(), --no-backup honored --------
    html5 = write(tmp, "deck5.html", SAMPLE)
    script = str(ROOT / "scripts" / "edit_texts.py")
    r = subprocess.run([sys.executable, "-X", "utf8", script,
                        "extract", str(html5), "--no-backup"],
                       capture_output=True, text=True)
    check(r.returncode == 0, "cli: extract exits 0")
    check(not (tmp / "deck5.html.bak").exists(), "cli: --no-backup skips backup")
    check((tmp / "deck5.texts.md").exists(), "cli: extract writes default texts path")
    r = subprocess.run([sys.executable, "-X", "utf8", script,
                        "apply", str(html5), str(tmp / "deck5.texts.md"),
                        "--no-backup"],
                       capture_output=True, text=True)
    check(r.returncode == 0, "cli: apply exits 0 when all ids resolve")

    import shutil
    shutil.rmtree(tmp, ignore_errors=True)   # don't leave test artifacts in %TEMP%

    print()
    if FAILS:
        print(f"RESULT: {len(FAILS)} FAILED")
        sys.exit(1)
    print("RESULT: all passed")


# pytest entry point
def test_round_trip():
    run()


if __name__ == "__main__":
    run()
