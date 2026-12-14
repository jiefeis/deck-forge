"""Exercise the public verification commands with native and HTML decks."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import xml.etree.ElementTree as ET

from PIL import Image
from pptx import Presentation
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches

from test_audit_html_slides import ORIGINAL_HTML


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import forge


class VerifyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/forge.py"), *map(str, args), "--json"],
            cwd=self.root, capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=120)

    def sources(self):
        source, target = self.root / "原始.pptx", self.root / "修改.pptx"
        deck = Presentation()
        boxes = []
        for text in ("Sales", "Protected"):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1))
            box.text = text
            boxes.append(box)
        deck.save(source)
        boxes[0].text = "全面赋能"
        deck.save(target)
        return source, target

    def verify_new_deck(self, deck, *images):
        target, output = self.root / "new.pptx", self.root / "qa"
        deck.save(target)

        def render(qa, name, path, engine, manifest):
            folder = qa.directory / name
            folder.mkdir()
            self.assertEqual(len(manifest["slides"]), len(images))
            for page, image in enumerate(images, 1):
                image.save(folder / f"slide-{page:03}.png")
            return "powerpoint"

        stdout = io.StringIO()
        with patch.object(forge, "render", render), contextlib.redirect_stdout(stdout):
            code = forge.main(["verify-pptx", str(target), "--out", str(output), "--json"])
        self.assertEqual(code, 0, stdout.getvalue())
        report = json.loads((output / "report.json").read_bytes())
        self.assertEqual(report, json.loads(stdout.getvalue()))
        self.assertEqual(report["status"], "PASS")
        return report["warnings"]

    def test_new_deck_blank_render_with_text_warns(self):
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_textbox(0, 0, Inches(4), Inches(1)).text = "Sales"
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_table(1, 1, 0, 0, Inches(4), Inches(1)).table.cell(0, 0).text = "Total"
        warnings = self.verify_new_deck(deck, Image.new("RGB", (8, 8), "white"),
                                        Image.new("RGB", (8, 8), "black"))
        for page, coverage in ((1, "near-white-coverage"), (2, "near-black-coverage")):
            with self.subTest(page=page):
                self.assertEqual({w["check"] for w in warnings if w["deck"] == "target" and w["slide"] == page},
                                 {"blank-render-with-text", coverage, "low-variance-coverage"})

    def test_new_deck_solid_transition_is_advisory(self):
        deck = Presentation()
        deck.slides.add_slide(deck.slide_layouts[6])
        warnings = self.verify_new_deck(deck, Image.new("RGB", (8, 8), "navy"))
        self.assertEqual([w["check"] for w in warnings], ["low-variance-coverage"])

    def test_new_deck_multicolour_render_is_not_blank(self):
        deck = Presentation()
        for text in ("Sales", "Costs"):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            slide.shapes.add_textbox(0, 0, Inches(4), Inches(1)).text = text
        normal = Image.new("RGB", (8, 8), "white")
        normal.paste("navy", (0, 0, 4, 8))
        # Red and this shade of green both have luminance 76.
        equal_luminance = Image.new("RGB", (8, 8), "red")
        equal_luminance.paste((0, 130, 0), (0, 0, 4, 8))
        warnings = self.verify_new_deck(deck, normal, equal_luminance)
        self.assertEqual([(w["slide"], w["check"]) for w in warnings], [(2, "low-variance-coverage")])

    def test_scope_resolves_slide_ids_and_flags_copy(self):
        source, target = self.sources()
        scope = self.root / "scope.json"
        scope.write_text(json.dumps({"version": 1, "rules": [
            {"id": "revise-title", "pages": "1", "properties": ["text"]}]}))
        result = self.invoke("verify-pptx", target, "--source", source, "--scope", scope,
                             "--structural-only", "--out", "qa")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        statuses = {c["check"]: c["status"] for c in report["checks"]}
        self.assertEqual(statuses["structure"], "PASS")
        self.assertEqual(statuses["properties"], "PASS")
        self.assertEqual(statuses["visual"], "NOT_REQUESTED")
        self.assertIn({"slide": 1, "check": "copy-review", "detail": "全面赋能"}, report["warnings"])
        self.assertEqual(json.loads((self.root / "qa/report.json").read_text(encoding="utf-8")), report)
        # A new run may not overwrite an earlier evidence directory.
        repeated = self.invoke("verify-pptx", target, "--structural-only", "--out", "qa")
        self.assertNotEqual(repeated.returncode, 0)

    def test_no_permission_to_change_other_slides(self):
        source, target = self.sources()
        result = self.invoke("verify-pptx", target, "--source", source, "--allow-slides", "2",
                             "--structural-only", "--out", "qa")
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertIn(("structure", "FAIL"), [(c["check"], c["status"]) for c in report["checks"]])
        invalid = self.invoke("verify-pptx", target, "--target-language", "en", "--structural-only")
        self.assertEqual(invalid.returncode, 2)

    def test_text_only_scope_rejects_autofit_change_on_same_page(self):
        source, target = self.sources()
        deck = Presentation(target)
        deck.slides[0].shapes[0].text_frame.auto_size = MSO_AUTO_SIZE.NONE
        deck.save(target)
        scope = self.root / "scope.json"
        scope.write_text('{"version":1,"rules":[{"id":"title","pages":"1","properties":["text"]}]}')
        result = self.invoke("verify-pptx", target, "--source", source, "--scope", scope,
                             "--structural-only", "--out", "qa")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads((self.root / "qa/properties.json").read_bytes())
        self.assertEqual({c["property"]: c["authorized"] for c in report["changes"]},
                         {"text": True, "geometry": False})

    def test_text_only_scope_accepts_empty_drawing_properties(self):
        source, target = self.sources()
        scope = self.root / "scope.json"
        scope.write_text('{"version":1,"rules":[{"id":"title","pages":"1","properties":["text"]}]}')
        for tag in ("rPr", "endParaRPr", "pPr"):
            with self.subTest(tag=tag):
                deck = Presentation(source)
                paragraph = deck.slides[0].shapes[0].text_frame.paragraphs[0]
                run = paragraph.runs[0]
                run.text = "Revised title"
                if tag == "rPr":
                    run._r.get_or_add_rPr()
                elif tag == "pPr":
                    paragraph._p.get_or_add_pPr()
                else:
                    paragraph._p.append(OxmlElement("a:endParaRPr"))
                deck.save(target)
                result = self.invoke("verify-pptx", target, "--source", source, "--scope", scope,
                                     "--structural-only", "--out", tag)
                changes = json.loads((self.root / tag / "properties.json").read_bytes())["changes"]
                self.assertEqual({c["property"] for c in changes}, {"text"})
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_picture_content_type_and_slide_relationship_references(self):
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        png = self.root / "image.png"
        Image.new("RGB", (2, 2)).save(png)
        picture = slide.shapes.add_picture(str(png), 0, 0)
        rid = picture._element.blip_rId.encode()
        picture.click_action.hyperlink.address = "https://example.invalid/image"
        hyperlink_id = picture._element.xpath(".//a:hlinkClick")[0].rId.encode()
        source = self.root / "image.pptx"
        deck.save(source)
        with zipfile.ZipFile(source) as archive:
            parts = {name: archive.read(name) for name in archive.namelist()}
        types = "[Content_Types].xml"
        slide_part = "ppt/slides/slide1.xml"
        rels = "ppt/slides/_rels/slide1.xml.rels"
        image_ref = b'r:embed="' + rid + b'"'
        link_ref = b'r:id="' + hyperlink_id + b'"'
        # The SVG image and its raster fallback have independent relationships and types.
        parts["ppt/media/vector.svg"] = b'<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"/>'
        blip = b'<a:blip ' + image_ref
        self.assertIn(blip + b'/>', parts[slide_part])
        parts[slide_part] = parts[slide_part].replace(blip + b'/>', blip + b'>'
            b'<a:extLst><a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
            b'<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" '
            b'r:embed="svg"/></a:ext></a:extLst></a:blip>')
        parts[rels] = parts[rels].replace(b'</Relationships>', b'<Relationship Id="svg" '
            b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            b'Target="../media/vector.svg"/></Relationships>')
        parts[types] = parts[types].replace(b'</Types>', b'<Default Extension="SvG" ContentType="image/svg+xml"/></Types>')
        for name, part, old, new, code in (
            ("no-png-type", types, b'Extension="png"', b'Extension="unused"', "missing-content-type"),
            ("no-embed", slide_part, image_ref, b'r:embed="absent"', "missing-slide-reference"),
            ("no-link", slide_part, image_ref, b'r:link="absent"', "missing-slide-reference"),
            ("no-id", slide_part, link_ref, b'r:id="absent"', "missing-slide-reference"),
            ("empty-slide-jump", slide_part, link_ref, b'r:id="" action="ppaction://hlinksldjump"', "missing-slide-reference"),
            ("wrong-image-rel", rels, b'/image"', b'/hyperlink"', "invalid-image-relationship"),
            ("no-image-target", rels, b'../media/image1.png', b'../media/absent.png', "missing-relationship-target"),
            ("binary-image", types, b'</Types>',
             b'<Override PartName="/ppt/media/image1.png" ContentType="application/octet-stream"/></Types>',
             "invalid-image-content-type"),
            ("external-embed", rels, b'Target="../media/image1.png"',
             b'TargetMode="External" Target="https://example.invalid/image.png"', "invalid-embed-target-mode"),
            ("binary-svg", types, b'"image/svg+xml"', b'"application/octet-stream"', "invalid-image-content-type"),
            ("wrong-svg-rel", rels, b'/image" Target="../media/vector.svg"', b'/hyperlink" Target="../media/vector.svg"',
             "invalid-image-relationship"),
            ("conflicting-override", types, b'</Types>',
             b'<Override PartName="/ppt/media/image1.png" ContentType="image/png"/>'
             b'<Override PartName="/PPT/Media/Image1.PNG" ContentType="image/jpeg"/></Types>',
             "conflicting-content-type"),
            ("conflicting-default", types, b'</Types>',
             b'<Default Extension="PNG" ContentType="image/jpeg"/></Types>', "conflicting-content-type"),
        ):
            with self.subTest(name=name):
                self.assertIn(old, parts[part])
                path = self.root / (name + ".pptx")
                with zipfile.ZipFile(path, "w") as archive:
                    for key, data in parts.items():
                        archive.writestr(key, data.replace(old, new) if key == part else data)
                result = self.invoke("verify-pptx", path, "--structural-only", "--out", name)
                manifest = json.loads((self.root / name / "manifest.json").read_bytes())
                self.assertIn(code, {w["code"] for w in manifest["integrity_warnings"]})
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

        # Override-only media and an action-only hyperlink need no Default or relationship ID, respectively.
        override = parts[types].replace(b'<Default Extension="png"', b'<Override PartName="/PPT/Media/Image1.PNG"')
        self.assertNotEqual(override, parts[types])
        with zipfile.ZipFile(source, "w") as archive:
            for key, data in parts.items():
                if key == types:
                    data = override
                elif key == slide_part:
                    data = data.replace(link_ref, b'r:id="" action="ppaction://hlinkshowjump?jump=nextslide"')
                archive.writestr(key, data)
        result = self.invoke("verify-pptx", source, "--structural-only", "--out", "override")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_delivery_manifest_rejects_broken_packages(self):
        source, _ = self.sources()
        with zipfile.ZipFile(source) as archive:
            parts = {n: archive.read(n) for n in archive.namelist()}
        p = "ppt/presentation.xml"
        def no_slides(data):
            tree = ET.fromstring(data)
            tree.find("{*}sldIdLst").clear()
            return ET.tostring(tree)
        def missing_image(data):
            tree = ET.fromstring(data)
            ET.SubElement(tree, tree[0].tag, Id="extra", Target="../media/missing.png",
                          Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image")
            return ET.tostring(tree)
        for name, part, replacement in (
            ("missing-root-rels", "_rels/.rels", None),
            ("missing-office-document", "_rels/.rels", lambda d: d.replace(b"/officeDocument\"", b"/other\"")),
            ("main-type", "[Content_Types].xml", lambda d: d.replace(b"presentation.main+xml", b"other+xml")),
            ("missing-image", "ppt/slides/_rels/slide1.xml.rels", missing_image),
            ("zero-slides", p, no_slides),
            ("slide-root", "ppt/slides/slide1.xml", lambda d: d.replace(b"p:sld", b"p:other")),
            ("presentation-root", p, lambda d: d.replace(b"p:presentation", b"p:other")),
        ):
            with self.subTest(name=name):
                broken = self.root / (name + ".pptx")
                with zipfile.ZipFile(broken, "w") as output:
                    for n, data in parts.items():
                        if n != part:
                            output.writestr(n, data)
                        elif replacement is not None:
                            output.writestr(n, replacement(data))
                result = self.invoke("verify-pptx", broken, "--structural-only", "--out", name)
                self.assertEqual(result.returncode, 1, result.stderr)
                checks = {c["check"]: c["status"] for c in json.loads(result.stdout)["checks"]}
                self.assertEqual(checks["manifest"], "FAIL")
                self.assertFalse(json.loads((self.root / name / "manifest.json").read_bytes())["integrity_ok"])

    def test_verify_original_html_grid(self):
        html = self.root / "grid.html"
        html.write_text(ORIGINAL_HTML, encoding="utf-8")
        result = self.invoke("verify-html", html, "--expect-slides", "2", "--out", "qa")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "PASS")
        pages = sorted((self.root / "qa/target").glob("slide-*.png"))
        self.assertEqual([p.name for p in pages], ["slide-001.png", "slide-002.png"])

    def test_html_protected_markup_even_when_pixels_match(self):
        src, dest = self.root / "original.html", self.root / "edited.html"
        html = """<!doctype html><meta charset="utf-8"><style>
        *{margin:0}.deck-stage{width:1920px;height:1080px;position:absolute;top:0;left:0}
        .slide{position:absolute;inset:0;width:1920px;height:1080px;background:white;
        visibility:hidden}.slide.active,.slide.visible{visibility:visible}</style>
        <main class="deck-stage"><section class="slide active"><h1>标题</h1></section>
        <section class="slide"><h1>第二页</h1></section></main>"""
        src.write_text(html, encoding="utf-8")
        dest.write_text(html.replace("标题", "关键抓手").replace('class="slide"><h1>', 'class="slide" data-x="1"><h1>'), encoding="utf-8")
        result = self.invoke("verify-html", dest, "--source", src, "--allow-slides", "1",
                             "--expect-slides", "2", "--out", "qa")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        checks = {c["check"]: c for c in report["checks"]}
        self.assertEqual(checks["slide-markup"]["outside_scope"], [2])
        self.assertEqual(checks["contact-sheet"]["status"], "PASS")
        self.assertTrue((self.root / "qa/contact-sheet.png").is_file())
        self.assertIn({"slide": 1, "check": "copy-review", "detail": "关键抓手"}, report["warnings"])


if __name__ == "__main__":
    unittest.main()
