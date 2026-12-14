#!/usr/bin/env python3
"""Regression tests for scripts/export_pptx.py (synthetic deck, no renderer needed)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote, unquote

from test_audit_html_slides import ORIGINAL_HTML


ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "export_pptx.py"
NS_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

# One slide that exercises every emitter: a template edge bar (::after), a
# rounded box with an inline bold/red run, a CSS-border triangle under
# box-sizing:border-box, a table, an SVG mark, and a full-width centred line
# whose measurement slack would poke off-canvas without clamping.
DECK = """<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}
html,body{width:100%;height:100%;overflow:hidden}
.deck-stage{position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden}
.slide{position:absolute;inset:0;width:1920px;height:1080px;overflow:hidden;visibility:hidden;background:#fff;font-family:sans-serif}
.slide.active,.slide.visible{visibility:visible}
.slide::after{content:'';position:absolute;top:0;right:0;width:38px;height:1080px;background:#0E106A}
.box{position:absolute;left:100px;top:200px;width:600px;height:200px;border:2.5px solid #000;border-radius:14px;background:#FFCCFF;padding:20px;font-size:29px;line-height:1.5}
.red{color:#f00;font-weight:700}
.tri{position:absolute;left:800px;top:280px;width:0;height:0;border-top:24px solid transparent;border-bottom:24px solid transparent;border-left:38px solid #B7B7C2}
table{position:absolute;left:100px;top:500px;width:600px;border-collapse:collapse}
td,th{border:2px solid #000;padding:10px;font-size:27px}
th{background:#F1F1F4}
.foot{position:absolute;left:0;top:1020px;width:1920px;text-align:center;font-size:21px}
.reveal{opacity:0;transform:translateY(22px)}
</style></head><body><main class="deck-stage">
<section class="slide active">
  <div class="box reveal">经济品并非<b>同一件少收钱</b>，<span class="red">低价写进产品本身</span>。</div>
  <div class="tri"></div>
  <table><tr><th>指标</th><th>2018</th></tr><tr><td>收入</td><td>6.25 亿元</td></tr></table>
  <svg style="position:absolute;left:60px;top:30px" width="132" height="132" viewBox="0 0 132 132"><ellipse cx="66" cy="60" rx="20" ry="40" fill="none" stroke="#000" stroke-width="3"/></svg>
  <div class="foot">-1-</div>
</section>
</main></body></html>"""


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8")


class ExportPptxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            import playwright  # noqa: F401
            import pptx  # noqa: F401
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise unittest.SkipTest(f"dependency missing: {exc}")

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="deckforge-export-pptx-")
        self.temp = Path(self.temp_dir.name)
        self.html = self.temp / "index.html"
        self.html.write_text(DECK, encoding="utf-8")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_build_emits_native_shapes_inside_canvas(self) -> None:
        out = self.temp / "deck.pptx"
        res = run("build", str(self.html), str(out), "--font", "Test Sans")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("1 tri", res.stdout)  # the CSS triangle survived box-sizing:border-box

        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        prs = Presentation(str(out))
        self.assertEqual(len(prs.slides), 1)
        slide = prs.slides[0]
        kinds = [sh.shape_type for sh in slide.shapes]
        self.assertIn(MSO_SHAPE_TYPE.PICTURE, kinds, "svg should become a picture")
        self.assertIn(MSO_SHAPE_TYPE.TABLE, kinds)
        self.assertIn(MSO_SHAPE_TYPE.AUTO_SHAPE, kinds)

        W, H = prs.slide_width, prs.slide_height
        for sh in slide.shapes:
            self.assertGreaterEqual(sh.left, 0, f"{sh.name} pokes off the left edge")
            self.assertGreaterEqual(sh.top, 0)
            self.assertLessEqual(sh.left + sh.width, W, f"{sh.name} pokes off the right edge")
            self.assertLessEqual(sh.top + sh.height, H)

        # the ::after edge bar was emitted, flush right
        bars = [sh for sh in slide.shapes
                if sh.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE and sh.left + sh.width == W and sh.height == H]
        self.assertEqual(len(bars), 1, "template edge bar (::after) missing")

        texts = [sh for sh in slide.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        self.assertTrue(texts)
        runs = [r for sh in texts for p in sh.text_frame.paragraphs for r in p.runs]
        self.assertTrue(runs)
        for r in runs:
            rPr = r._r.find(NS_A + "rPr")
            self.assertEqual(rPr.get("lang"), "zh-CN", "runs must declare a CJK lang for 禁则")
            self.assertEqual(rPr.find(NS_A + "ea").get("typeface"), "Test Sans")
        self.assertTrue(any(r.font.bold and r.text == "同一件少收钱" for r in runs))
        red = [r for r in runs if r.text == "低价写进产品本身"]
        self.assertEqual(str(red[0].font.color.rgb), "FF0000")
        self.assertTrue(all(sh.text_frame._txBody.find(NS_A + "bodyPr").find(NS_A + "noAutofit") is not None
                            for sh in texts), "autofit must be disabled")

    def test_original_grid_has_editable_text_on_both_slides(self) -> None:
        from pptx import Presentation

        self.html.write_text(ORIGINAL_HTML, encoding="utf-8")
        out = self.temp / "grid.pptx"
        result = run("build", str(self.html), str(out), "--font", "Arial")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        slides = Presentation(out).slides
        self.assertEqual(len(slides), 2)
        for slide, expected in zip(slides, [["Alpha", "One"], ["Beta", "Two"]]):
            boxes = [s for s in slide.shapes if s.has_text_frame and s.text]
            self.assertEqual([s.text for s in boxes], expected)
            for box in boxes:
                # A hidden page can retain its strings in collapsed text boxes.
                text_run, = box.text_frame.paragraphs[0].runs
                self.assertEqual(text_run.text, box.text)
                self.assertGreater(box.width, 2 * text_run.font.size, box.text)
                self.assertGreaterEqual(box.height, text_run.font.size, box.text)

    def test_image_only_places_one_full_bleed_picture(self) -> None:
        out = self.temp / "img.pptx"
        res = run("build", str(self.html), str(out), "--image-only")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        prs = Presentation(str(out))
        shapes = list(prs.slides[0].shapes)
        self.assertEqual(len(shapes), 1)
        self.assertEqual(shapes[0].shape_type, MSO_SHAPE_TYPE.PICTURE)
        self.assertEqual((shapes[0].width, shapes[0].height), (prs.slide_width, prs.slide_height))

    def test_native_background_and_white_text(self) -> None:
        from pptx import Presentation
        from pptx.enum.dml import MSO_FILL

        self.html.write_text('<main class="deck-stage" style="background:#183048;color:white">'
                             '<section class="slide" style="background:#242638"><p>Own</p></section>'
                             '<section class="slide"><p>Inherited</p></section></main>', encoding="utf-8")
        out = self.temp / "colors.pptx"
        result = run("build", str(self.html), str(out))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        slides = Presentation(out).slides
        self.assertEqual(len(slides), 2)
        for slide, color in zip(slides, ["242638", "183048"]):
            self.assertEqual(slide.background.fill.type, MSO_FILL.SOLID)
            self.assertEqual(str(slide.background.fill.fore_color.rgb), color)
            self.assertEqual(str(slide.shapes[0].text_frame.paragraphs[0].runs[0].font.color.rgb), "FFFFFF")

    def test_inline_whitespace_and_explicit_breaks(self) -> None:
        from pptx import Presentation

        self.html.write_text('<meta charset="utf-8"><section class="slide"><p>\n  <b>Net</b> <b>sales</b> \n'
                             '<br>\n  <i>本期 </i>  <b> Q4</b>&nbsp;同比\n  </p></section>', encoding="utf-8")
        out = self.temp / "spacing.pptx"
        result = run("build", str(self.html), str(out))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(Presentation(out).slides[0].shapes[0].text, "Net sales\n本期 Q4\xa0同比")

    def test_css_whitespace_modes_match_browser_inner_text(self) -> None:
        from pptx import Presentation

        modes = ("normal", "nowrap", "pre", "pre-wrap", "pre-line")
        sample = "  <b>Net </b> \t <i> sales</i> \n \t\n  next   line"
        self.html.write_text('<section class="slide">' + "".join(
            f'<p style="white-space:{mode}">{sample}</p>' for mode in modes) +
            """<p id="oracle"></p><script>
            oracle.textContent = encodeURIComponent(JSON.stringify(Array.from(
                document.querySelectorAll('p:not(#oracle)'), p => p.innerText)));
            </script></section>""", encoding="utf-8")
        out = self.temp / "modes.pptx"
        result = run("build", str(self.html), str(out))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        texts = [sh.text for sh in Presentation(out).slides[0].shapes if sh.has_text_frame]
        expected = json.loads(unquote(texts.pop()))
        self.assertEqual(len(texts), len(modes))
        for mode, actual, browser in zip(modes, texts, expected):
            with self.subTest(mode=mode):
                self.assertEqual(actual, browser)

    def test_diff_reports_extra_and_missing_pages_and_ignores_nonpage_files(self) -> None:
        from PIL import Image

        ref, tgt = self.temp / "ref", self.temp / "tgt"
        ref.mkdir()
        tgt.mkdir()
        for folder, numbers, size in [(ref, (1, 2), (160, 90)), (tgt, (1, 3), (320, 180))]:
            for number in numbers:
                Image.new("RGB", size, "white").save(folder / f"slide-{number:03d}.png")
        (ref / "slide-cover.png").write_bytes(b"personal cover")
        result = run("diff", str(ref), str(tgt), "--json")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        rows = {r["page"]: r for r in json.loads(result.stdout)["pages"]}
        self.assertEqual(set(rows), {"slide-001.png", "slide-002.png", "slide-003.png"})
        self.assertTrue(rows["slide-002.png"]["missing"])
        self.assertTrue(rows["slide-003.png"]["extra"])
        self.assertEqual(rows["slide-001.png"]["solid_pct"], 0)
        (ref / "slide-002.png").unlink()
        extra_only = run("diff", str(ref), str(tgt))
        self.assertEqual(extra_only.returncode, 1)
        self.assertIn("EXTRA", extra_only.stdout)
        (tgt / "slide-003.png").unlink()
        self.assertEqual(run("diff", str(ref), str(tgt)).returncode, 0)

    def test_diff_rejects_changed_aspect_ratio(self) -> None:
        from PIL import Image

        ref, tgt = self.temp / "ref", self.temp / "tgt"
        ref.mkdir()
        tgt.mkdir()
        Image.new("RGB", (1920, 1080), "white").save(ref / "slide-001.png")
        for size in ((320, 181), (1920, 1081), (320, 182)):
            with self.subTest(size=size):
                Image.new("RGB", size, "white").save(tgt / "slide-001.png")
                result = run("diff", str(ref), str(tgt))
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("aspect", result.stdout.lower())

    def test_diff_accepts_renderer_rounding_in_both_directions(self) -> None:
        from PIL import Image

        ref, tgt = self.temp / "ref", self.temp / "tgt"
        for folder, size in [(ref, (1920, 1080)), (tgt, (1000, 562))]:
            folder.mkdir()
            Image.new("RGB", size, "white").save(folder / "slide-001.png")
        for a, b in ((ref, tgt), (tgt, ref)):
            with self.subTest(reference=a.name):
                result = run("diff", str(a), str(b), "--erode", "1", "--json")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout)["pages"][0]["solid_pct"], 0)

    def test_build_uses_http_for_special_filename_and_relative_image(self) -> None:
        from PIL import Image
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        image = self.temp / "相对图片 #1%.png"
        Image.new("RGB", (32, 32), "red").save(image)
        html = self.temp / "课件 #1%.html"
        html.write_text(DECK.replace('</section>',
            f'<p id="protocol">pending</p><img src="{quote(image.name)}" width="32" height="32">'
            '<script>document.getElementById("protocol").textContent=location.protocol</script>'
            '</section>'), encoding="utf-8")
        out = self.temp / "http.pptx"
        result = run("build", str(html), str(out))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        shapes = list(Presentation(str(out)).slides[0].shapes)
        self.assertIn("http:", [sh.text for sh in shapes if sh.has_text_frame])
        pictures = [sh for sh in shapes if sh.shape_type == MSO_SHAPE_TYPE.PICTURE]
        self.assertEqual(len(pictures), 2, "SVG and relative PNG should both load")
        from io import BytesIO
        self.assertEqual(Image.open(BytesIO(pictures[1].image.blob)).convert("RGB").getpixel((16, 16)),
                         (255, 0, 0), "relative image must render its red pixels, not a broken-image icon")

    def test_diff_separates_rasterisation_from_layout(self) -> None:
        from PIL import Image, ImageDraw

        ref, tgt = self.temp / "ref", self.temp / "tgt"
        ref.mkdir(); tgt.mkdir()
        base = Image.new("RGB", (400, 200), "white")
        ImageDraw.Draw(base).text((20, 20), "hello", fill="black")
        base.save(ref / "slide-001.png")
        # thin difference only: shift the text one pixel → rasterisation-class noise
        noisy = Image.new("RGB", (400, 200), "white")
        ImageDraw.Draw(noisy).text((21, 20), "hello", fill="black")
        noisy.save(tgt / "slide-001.png")
        res = run("diff", str(ref), str(tgt))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("0.000%", res.stdout)
        # a solid block that survives erosion → layout defect → exit 1
        block = noisy.copy()
        ImageDraw.Draw(block).rectangle((100, 60, 300, 160), fill="black")
        block.save(tgt / "slide-001.png")
        res = run("diff", str(ref), str(tgt))
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("<-- inspect", res.stdout)


if __name__ == "__main__":
    unittest.main()
