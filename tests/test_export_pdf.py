#!/usr/bin/env python3
"""Integration smoke tests for scripts/export_pdf.py."""

from __future__ import annotations

import errno
import hashlib
import http.server
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from test_audit_html_slides import ORIGINAL_HTML


ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "export_pdf.py"


HTML = """<!doctype html>
<html><head><meta charset="utf-8"><style>
html,body{margin:0;width:100%;height:100%;overflow:hidden}
.deck-stage{position:absolute;width:1920px;height:1080px}
.slide{position:absolute;inset:0;width:1920px;height:1080px;visibility:hidden}
.slide.active,.slide.visible{visibility:visible}
.reveal{opacity:0;transform:translateY(20px)}
.deck-controls{position:fixed;inset:0;background:#ff00ff}
</style></head><body><main class="deck-stage">
<section class="slide active"><h1 class="reveal">第一页</h1></section>
<section class="slide"><h1 class="reveal">Second page</h1></section>
</main><div class="deck-controls">MUST HIDE</div></body></html>"""


class ExportPdfTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="deckforge-export-test-")
        self.temp = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def export_fixture(self, colors, pngs=None):
        """Publish real PDF and PNG bytes; only the browser capture is stubbed."""
        from PIL import Image
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import export_pdf
        finally:
            sys.path.pop(0)
        shots = []
        for index, color in enumerate(colors, 1):
            shot = self.temp / f"slide-{index:03d}.png"
            Image.new("RGB", (16, 9), color).save(shot)
            shots.append(str(shot))
        html, pdf = self.temp / "deck.html", self.temp / "deck.pdf"
        pngs = pngs or self.temp / "pngs"
        html.write_text(HTML, encoding="utf-8")
        with patch.object(export_pdf, "_capture", return_value=shots):
            export_pdf.export(html, pdf, 1, keep_pngs=pngs)
        return pdf, pngs

    def run_export(self, html: Path, pdf: Path,
                   *extra: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        browser_args = ([] if not env.get("DECK_FORGE_TEST_BROWSER_EXECUTABLE")
                        else ["--browser-executable",
                              env["DECK_FORGE_TEST_BROWSER_EXECUTABLE"]])
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), str(html), str(pdf),
             "--compact", *browser_args, *extra],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=env, timeout=90, check=False,
        )

    def test_lossless_two_page_export_with_cjk_path(self) -> None:
        html = self.temp / "演示 deck.html"
        pdf = self.temp / "演示 deck.pdf"
        html.write_text(HTML, encoding="utf-8")
        result = self.run_export(html, pdf)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = pdf.read_bytes()
        self.assertGreater(len(data), 20_000)
        self.assertNotIn(b"/DCTDecode", data)
        self.assertIn(b"/FlateDecode", data)
        pages = len(re.findall(rb"/Type\s*/Page\b", data))
        self.assertEqual(pages, 2)

    def test_original_grid_compact_pdf_matches_kept_pages(self) -> None:
        import pikepdf
        from PIL import Image

        html, pdf, pngs = self.temp / "grid.html", self.temp / "grid.pdf", self.temp / "pngs"
        html.write_text(ORIGINAL_HTML, encoding="utf-8")
        result = self.run_export(html, pdf, "--keep-pngs", str(pngs))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with pikepdf.Pdf.open(pdf) as document:
            self.assertEqual(len(document.pages), 2)
            for number, color in enumerate([(0, 0, 128), (0, 128, 128)], 1):
                page = document.pages[number - 1]
                self.assertEqual(tuple(page.mediabox), (0, 0, 1440, 810))
                image, = page.Resources.XObject.values()
                bitmap = pikepdf.PdfImage(image)
                self.assertEqual(bitmap.filters, ["/FlateDecode"])
                with Image.open(pngs / f"slide-{number:03d}.png") as png:
                    rgb = png.convert("RGB")
                self.assertEqual(rgb.size, (1920, 1080))
                self.assertEqual(rgb.getpixel((1800, 540)), color)
                with bitmap.as_pil_image() as embedded:
                    self.assertEqual(embedded.convert("RGB"), rgb)

    def test_export_hides_marked_and_reserved_chrome_only(self) -> None:
        from PIL import Image

        html, pdf, pngs = self.temp / "chrome.html", self.temp / "chrome.pdf", self.temp / "pngs"
        html.write_text("""<!doctype html><style>
            .slide,nav{position:fixed;inset:0}
            .project-progress{height:100%;background:teal}
            nav{background:magenta;width:50%}
            .progress{left:50%}
            </style><article class="slide active"><div class="project-progress">Results</div></article>
            <nav data-export-hide>Previous</nav><nav class="progress">Next</nav>""", encoding="utf-8")
        result = self.run_export(html, pdf, "--keep-pngs", str(pngs))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with Image.open(pngs / "slide-001.png") as png:
            rgb = png.convert("RGB")
            for x in (480, 1440):
                self.assertEqual(rgb.getpixel((x, 540)), (0, 128, 128))

    def test_zero_slide_input_fails(self) -> None:
        html = self.temp / "empty.html"
        pdf = self.temp / "empty.pdf"
        html.write_text("<!doctype html><html><body>none</body></html>", encoding="utf-8")
        result = self.run_export(html, pdf)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("0 slides found", result.stdout + result.stderr)
        self.assertFalse(pdf.exists())

    def test_failed_reexport_preserves_previous_pdf_and_evidence(self) -> None:
        from PIL import Image
        sys.path.insert(0, str(SCRIPT.parent))
        self.addCleanup(sys.path.pop, 0)
        import export_pdf

        html, pdf, pngs = self.temp / "deck.html", self.temp / "deck.pdf", self.temp / "pngs"
        html.write_text(HTML, encoding="utf-8")
        self.export_fixture(["blue", "green"])
        old_pdf = pdf.read_bytes()
        (pngs / "slide-cover.png").write_bytes(b"user cover")
        previous = {p.name: p.read_bytes() for p in pngs.iterdir()}
        new_page = self.temp / "slide-001.png"
        Image.new("RGB", (16, 9), "red").save(new_page)
        with patch.object(export_pdf, "_capture", return_value=[str(new_page)]):
            for mode in ("conversion error", "invalid PDF", "wrong page count", "publish error"):
                with self.subTest(mode=mode):
                    if mode == "conversion error":
                        failure = patch.object(export_pdf.img2pdf, "convert", side_effect=OSError("conversion"))
                    elif mode == "invalid PDF":
                        failure = patch.object(export_pdf.img2pdf, "convert", return_value=b"incomplete")
                    elif mode == "wrong page count":
                        wrong = export_pdf.img2pdf.convert([str(new_page)] * 2)
                        failure = patch.object(export_pdf.img2pdf, "convert", return_value=wrong)
                    else:
                        replace = os.replace
                        def fail_final_publish(src, dst):
                            if Path(dst) == pdf:
                                raise PermissionError("locked destination")
                            return replace(src, dst)
                        failure = patch.object(os, "replace", side_effect=fail_final_publish)
                    with failure, self.assertRaises(Exception):
                        export_pdf.export(html, pdf, 1, keep_pngs=pngs)
                    self.assertEqual(pdf.read_bytes(), old_pdf)
                    self.assertEqual({p.name: p.read_bytes() for p in pngs.iterdir()}, previous)

    def test_failed_rollback_with_one_new_page_locked(self) -> None:
        self.check_locked_rollback(1)

    def test_failed_rollback_with_two_new_pages_locked(self) -> None:
        self.check_locked_rollback(2)

    def check_locked_rollback(self, locked_count) -> None:
        pdf, pngs = self.export_fixture(["blue", "green"])
        old_pdf = pdf.read_bytes()
        previous = {p.name: p.read_bytes() for p in pngs.iterdir()}
        locked = {pngs / f"slide-{i:03d}.png" for i in range(1, locked_count + 1)}
        replace, unlink = os.replace, os.unlink
        rollback_started = False

        def locked_replace(src, dst):
            nonlocal rollback_started
            if Path(dst) == pdf:
                rollback_started = True
                raise PermissionError("old PDF is open")
            if rollback_started and (Path(src) in locked or Path(dst) in locked):
                raise PermissionError("new PNG is open")
            return replace(src, dst)

        def locked_unlink(path, *args, **kwargs):
            if rollback_started and Path(path) in locked:
                raise PermissionError("new PNG is open")
            return unlink(path, *args, **kwargs)

        with patch.object(os, "replace", locked_replace), patch.object(os, "unlink", locked_unlink):
            with self.assertRaises(RuntimeError) as error:
                self.export_fixture(["red", "yellow"])
        self.assertTrue(rollback_started)
        self.assertEqual(pdf.read_bytes(), old_pdf)
        recovery = Path(str(error.exception).split("backups in ")[-1])
        for name, contents in previous.items():
            self.assertEqual((recovery / name).read_bytes(), contents, name)
        self.assertEqual(recovery.parent, pngs)
        with self.assertRaisesRegex(FileExistsError, "recovery already pending"):
            self.export_fixture(["red"])

    def test_rollback_preserves_editor_save_on_reexport(self) -> None:
        self.check_save_before_rollback("slide-001.png", reexport=True)

    def test_rollback_preserves_editor_save_on_first_export(self) -> None:
        self.check_save_before_rollback("slide-001.png", reexport=False)

    def test_rollback_preserves_edited_manifest(self) -> None:
        self.check_save_before_rollback(".deck-forge-pngs.json", reexport=True)

    def check_save_before_rollback(self, name, *, reexport) -> None:
        pdf, pngs = self.temp / "deck.pdf", self.temp / "pngs"
        if reexport:
            self.export_fixture(["blue", "green"])
        old_pdf = pdf.read_bytes() if reexport else None
        previous = {p.name: p.read_bytes() for p in pngs.iterdir()} if reexport else {}
        saved = b"editor saved after publication"
        replace = os.replace

        def save_then_fail(src, dst):
            if Path(dst) == pdf:
                edited = pngs / name
                self.assertTrue(edited.is_file())
                self.assertNotEqual(edited.read_bytes(), previous.get(name))
                edited.write_bytes(saved)
                raise PermissionError("PDF destination locked")
            return replace(src, dst)

        with patch.object(os, "replace", save_then_fail), self.assertRaises(RuntimeError) as error:
            self.export_fixture(["red", "yellow"])
        self.assertEqual(pdf.read_bytes() if pdf.exists() else None, old_pdf)
        recovery = Path(str(error.exception).split("backups in ")[-1])
        self.assertEqual(recovery.parent, pngs)
        self.assertEqual({p.name: p.read_bytes() for p in pngs.iterdir() if p != recovery}, previous)
        for old_name, contents in previous.items():
            self.assertEqual((recovery / old_name).read_bytes(), contents, old_name)
        preserved = recovery / f"preserved-{name}"
        self.assertIn(str(preserved), str(error.exception))
        self.assertEqual(preserved.read_bytes(), saved)
        with self.assertRaisesRegex(FileExistsError, "recovery already pending"):
            self.export_fixture(["red"])

    def test_concurrent_save_wins_at_publication_and_restore(self) -> None:
        for phase in ("publish", "restore"):
            for name in ("slide-001.png", ".deck-forge-pngs.json"):
                with self.subTest(phase=phase, name=name):
                    pdf, pngs = self.export_fixture(["blue"], self.temp / phase / name)
                    old_pdf = pdf.read_bytes()
                    previous = {p.name: p.read_bytes() for p in pngs.iterdir()}
                    target = pngs / name
                    replace, link = os.replace, os.link

                    def place(operation, src, dst):
                        if Path(dst) == pdf:
                            raise PermissionError("PDF destination locked")
                        if Path(dst) == target and Path(src).name == (
                                "new" if phase == "publish" else f"moved-{name}"):
                            with target.open("xb") as saved:
                                saved.write(b"concurrent save")
                        return operation(src, dst)

                    # Inject the save at the actual OS call, after any existence checks.
                    with patch.object(os, "replace", lambda s, d: place(replace, s, d)), \
                            patch.object(os, "link", lambda s, d: place(link, s, d)), \
                            self.assertRaises((OSError, RuntimeError)) as error:
                        self.export_fixture(["red"], pngs)
                    self.assertEqual(target.read_bytes(), b"concurrent save")
                    self.assertEqual(pdf.read_bytes(), old_pdf)
                    self.assertIsInstance(error.exception, RuntimeError)
                    self.assertIsInstance(error.exception.__cause__, FileExistsError)
                    recovery = pngs / ".deck-forge-png-recovery"
                    self.assertIn(str(recovery), str(error.exception))
                    for old_name, contents in previous.items():
                        self.assertEqual((recovery / old_name).read_bytes(), contents)
                    if phase == "restore":
                        self.assertEqual((recovery / f"moved-{name}").read_bytes(), previous[name])

    def test_unsupported_hardlinks_abort_before_moving_existing_pngs(self) -> None:
        pdf, pngs = self.export_fixture(["blue", "green"])
        old_pdf = pdf.read_bytes()
        previous = {p.name: p.read_bytes() for p in pngs.iterdir()}

        def deny_link(src, dst):
            raise OSError(errno.ENOTSUP if hasattr(errno, "ENOTSUP") else errno.EPERM,
                          "hardlinks not supported", str(src), None, str(dst))

        with patch.object(os, "link", deny_link), self.assertRaisesRegex(OSError, "hardlink"):
            self.export_fixture(["red"], pngs)
        self.assertEqual(pdf.read_bytes(), old_pdf)
        self.assertEqual({p.name: p.read_bytes() for p in pngs.iterdir()}, previous)
        self.assertFalse((pngs / ".deck-forge-png-recovery").exists())

    def test_locked_new_directory_does_not_mask_pdf_failure(self) -> None:
        pdf, pngs = self.temp / "deck.pdf", self.temp / "pngs"
        replace, rmdir = os.replace, Path.rmdir

        def fail_publish(src, dst):
            if Path(dst) == pdf:
                raise PermissionError("PDF destination locked")
            return replace(src, dst)

        def locked_directory(path):
            if path == pngs:
                self.assertEqual(list(path.iterdir()), [])
                raise PermissionError("WinError 32: directory in use")
            return rmdir(path)

        with patch.object(os, "replace", fail_publish), patch.object(Path, "rmdir", locked_directory), \
                patch.object(sys, "stderr", new_callable=io.StringIO) as warnings, \
                self.assertRaisesRegex(PermissionError, "PDF destination locked"):
            self.export_fixture(["blue"])
        self.assertIn("WinError 32", warnings.getvalue())

    def test_unrelated_file_in_new_directory_does_not_mask_pdf_failure(self) -> None:
        pdf, pngs = self.temp / "deck.pdf", self.temp / "pngs"
        note = pngs / "notes.txt"
        replace = os.replace

        def fail_publish(src, dst):
            if Path(dst) == pdf:
                note.write_bytes(b"user notes")
                raise PermissionError("PDF destination locked")
            return replace(src, dst)

        with patch.object(os, "replace", fail_publish), self.assertRaisesRegex(
                PermissionError, "PDF destination locked"):
            self.export_fixture(["blue"])
        self.assertEqual(list(pngs.iterdir()), [note])
        self.assertEqual(note.read_bytes(), b"user notes")

    def test_editor_save_during_move_aborts_and_preserves_changed_bytes(self) -> None:
        pdf, pngs = self.export_fixture(["blue", "green"])
        old_pdf = pdf.read_bytes()
        previous = {p.name: p.read_bytes() for p in pngs.iterdir()}
        edited = pngs / "slide-002.png"
        previous[edited.name] = b"editor saved during publication"
        replace = os.replace

        def editor_save(src, dst):
            if Path(src) == edited:
                edited.write_bytes(previous[edited.name])
            return replace(src, dst)

        with patch.object(os, "replace", editor_save), self.assertRaisesRegex(ValueError, edited.name):
            self.export_fixture(["red"])
        self.assertEqual(pdf.read_bytes(), old_pdf)
        self.assertEqual({p.name: p.read_bytes() for p in pngs.iterdir()}, previous)

    def test_existing_evidence_under_readonly_parent_supports_reexport(self) -> None:
        parent = self.temp / "shared"
        pngs = parent / "evidence"
        pngs.mkdir(parents=True)
        mkdir = os.mkdir

        def deny_new_sibling(path, *args, **kwargs):
            if Path(path).parent == parent and not Path(path).exists():
                raise PermissionError("cannot create a sibling under the read-only parent")
            return mkdir(path, *args, **kwargs)

        with patch.object(os, "mkdir", deny_new_sibling):
            self.export_fixture(["blue", "green"], pngs)
            pdf, _ = self.export_fixture(["red"], pngs)
        self.assertTrue(pdf.is_file())
        self.assertEqual({p.name for p in pngs.iterdir()}, {"slide-001.png", ".deck-forge-pngs.json"})

    def test_unowned_and_modified_numeric_pages_abort_before_capture(self) -> None:
        pdf, pngs = self.temp / "deck.pdf", self.temp / "pngs"
        pdf.write_bytes(b"original")
        pngs.mkdir()
        for name in ("slide-999.png", "slide-001.png"):
            with self.subTest(name=name):
                if name == "slide-001.png":
                    self.export_fixture(["blue"])
                conflict = pngs / name
                conflict.write_bytes(b"hand-edited")
                old_pdf = pdf.read_bytes()
                before = {p.name: p.read_bytes() for p in pngs.iterdir()}
                html = self.temp / "deck.html"
                html.write_text(HTML, encoding="utf-8")
                result = self.run_export(html, pdf, "--keep-pngs", str(pngs))
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(name, result.stderr)
                self.assertRegex(result.stderr, "empty|new directory")
                self.assertNotIn("Captured slide", result.stdout)
                self.assertEqual(pdf.read_bytes(), old_pdf)
                self.assertEqual({p.name: p.read_bytes() for p in pngs.iterdir()}, before)
            conflict.unlink(missing_ok=True)

    def test_unwritable_pdf_staging_fails_on_first_attempt(self) -> None:
        sys.path.insert(0, str(SCRIPT.parent))
        self.addCleanup(sys.path.pop, 0)
        import export_pdf

        html, pdf = self.temp / "deck.html", self.temp / "deck.pdf"
        html.write_text(HTML, encoding="utf-8")
        pdf.write_bytes(b"previous PDF")
        mkdir = os.mkdir
        attempts = []

        def deny_child(path, *args, **kwargs):
            if Path(path).parent == self.temp:
                attempts.append(path)
                raise PermissionError(13, "access denied", str(path))
            return mkdir(path, *args, **kwargs)

        # Bound the old Windows tempfile retry loop so the regression stays fast.
        with patch.object(os, "mkdir", deny_child), patch.object(tempfile, "TMP_MAX", 3):
            with self.assertRaises(OSError) as error:
                export_pdf.export(html, pdf, 1)
        self.assertEqual(len(attempts), 1)
        self.assertIsInstance(error.exception, PermissionError)
        self.assertIn(str(self.temp), str(error.exception))
        self.assertEqual(pdf.read_bytes(), b"previous PDF")

    def test_refuses_to_replace_input_html(self) -> None:
        html = self.temp / "deck.html"
        html.write_text(HTML, encoding="utf-8")
        result = self.run_export(html, html)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(html.read_text(encoding="utf-8"), HTML)

    def test_pdf_reports_script_and_data_errors_unless_ignored(self) -> None:
        html = self.temp / "deck.html"
        for script, expected in [("fetch('missing.json')", "missing.json"),
                                 ("throw Error('startup failed')", "startup failed")]:
            with self.subTest(script=script):
                pdf = self.temp / f"{expected}.pdf"
                html.write_text(HTML + f"<script>{script}</script>", encoding="utf-8")
                failed = self.run_export(html, pdf)
                self.assertNotEqual(failed.returncode, 0)
                self.assertFalse(pdf.exists())
                ignored = self.run_export(html, pdf, "--ignore-resource-errors")
                self.assertEqual(ignored.returncode, 0, ignored.stdout + ignored.stderr)
                self.assertTrue(pdf.exists())
                for result in (failed, ignored):
                    self.assertIn(expected, result.stdout)

    def test_cancelled_fetch_with_successful_replacement_passes_audit_and_pdf(self) -> None:
        replaced = threading.Event()

        class DataServer(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                if self.path == "/pending":
                    self.wfile.write(b"{")
                    replaced.wait(10)  # keep the first response in flight until aborted
                else:
                    self.wfile.write(b"Final data loaded")
                    replaced.set()

            def log_message(self, *args):
                pass

        html, pdf = self.temp / "cancel.html", self.temp / "cancel.pdf"
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), DataServer) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}"
            html.write_text(HTML + f"""<script>(async () => {{
                const controller = new AbortController();
                const pending = await fetch('{url}/pending', {{signal: controller.signal}});
                await pending.body.getReader().read();
                controller.abort();
                const final = await fetch('{url}/final');
                document.querySelector('h1').textContent = await final.text();
            }})()</script>""", encoding="utf-8")
            try:
                for command in ("audit", "pdf"):
                    with self.subTest(command=command):
                        replaced.clear()
                        if command == "pdf":
                            result = self.run_export(html, pdf)
                        else:
                            result = subprocess.run(
                                [sys.executable, "-B", str(SCRIPT.with_name("audit_html_slides.py")), str(html)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
                        self.assertTrue(replaced.is_set(), result.stdout + result.stderr)
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            finally:
                replaced.set()
                server.shutdown()

    def test_invalid_browser_executable_fails_before_export(self) -> None:
        html = self.temp / "deck.html"
        pdf = self.temp / "deck.pdf"
        html.write_text(HTML, encoding="utf-8")
        result = self.run_export(
            html, pdf, "--browser-executable", str(self.temp / "missing.exe"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--browser-executable is not a file",
                      result.stdout + result.stderr)
        self.assertFalse(pdf.exists())

    def test_keep_pngs_saves_captures_hides_chrome_purges_stale(self) -> None:
        html = self.temp / "deck.html"
        pdf = self.temp / "deck.pdf"
        pngs = self.temp / "pngs"
        pngs.mkdir()
        self.export_fixture(["blue", "green", "red"])
        stale = pngs / "slide-003.png"
        protected = ["slide-cover.png", "slide-01.png", "slide-0001.png", "slide-000.png"]
        for name in protected:
            (pngs / name).write_bytes(b"user image")
        html.write_text(HTML, encoding="utf-8")
        result = self.run_export(html, pdf, "--keep-pngs", str(pngs))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sorted(p.name for p in pngs.glob("*.png")),
                         sorted(["slide-001.png", "slide-002.png", *protected]))
        for name in protected:
            self.assertEqual((pngs / name).read_bytes(), b"user image")
        self.assertFalse(stale.exists())
        expected = {name: hashlib.sha256((pngs / name).read_bytes()).hexdigest()
                    for name in ("slide-001.png", "slide-002.png")}
        self.assertEqual(json.loads((pngs / ".deck-forge-pngs.json").read_text("utf-8")), expected)

        # Direct chrome-hiding assertion: .deck-controls is a full-viewport
        # magenta overlay in the fixture; if EXPORT_CSS failed to hide it,
        # every captured pixel would be #ff00ff.
        from PIL import Image
        with Image.open(pngs / "slide-001.png") as img:
            rgb = img.convert("RGB")
            samples = [rgb.getpixel((x, y))
                       for x in (10, 960, 1900) for y in (10, 540, 1070)]
        self.assertNotIn((255, 0, 255), samples,
                         "presentation chrome leaked into the capture")

    def test_require_font_fails_when_family_unresolved(self) -> None:
        html = self.temp / "deck.html"
        pdf = self.temp / "deck.pdf"
        html.write_text(HTML, encoding="utf-8")
        result = self.run_export(html, pdf,
                                 "--require-font", "DeckForge-No-Such-Font")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("required font not available",
                      result.stdout + result.stderr)
        self.assertFalse(pdf.exists())

    def test_missing_asset_fails_closed_unless_ignored(self) -> None:
        broken = HTML.replace(
            '<section class="slide active"><h1 class="reveal">第一页</h1></section>',
            '<section class="slide active"><h1 class="reveal">第一页</h1>'
            '<img src="missing-asset.png"></section>')
        html = self.temp / "broken.html"
        pdf = self.temp / "broken.pdf"
        html.write_text(broken, encoding="utf-8")

        result = self.run_export(html, pdf)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing-asset.png", result.stdout + result.stderr)
        self.assertFalse(pdf.exists())

        ignored = self.run_export(html, pdf, "--ignore-resource-errors")
        self.assertEqual(ignored.returncode, 0, ignored.stdout + ignored.stderr)
        self.assertIn("WARNING (ignored)", ignored.stdout)
        self.assertTrue(pdf.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
