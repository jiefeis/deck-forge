#!/usr/bin/env python3
"""
export_pdf.py - Export a deck-forge HTML presentation to a crisp, screenshot PDF.

Windows-friendly Python port of frontend-slides' bash exporter, hardened for
fidelity AND generality (it should not depend on a specific deck's internals):

  - Crisp: renders each slide at a 2x device scale (default) -> supersampled,
    sharp text, and embeds the PNGs LOSSLESSLY with img2pdf (FlateDecode). The
    old Pillow path JPEG-compressed every page (DCTDecode), which mushed text.
  - No chrome leaks: before capture it injects a stylesheet that (a) normalizes
    the `.deck-stage` to a native 1:1 position (transform/offset removed) so the
    clip is always exactly the 1920x1080 stage, and (b) HIDES presentation chrome
    (control bars, progress bars, nav, edit toggles, anything marked
    data-export-hide / .no-export / .no-print) so it never screenshots into PDF.
  - Mechanism-agnostic activation: to show one slide it calls the deck's own
    controller if present (goToSlide/goTo/showSlide/show/select), toggles every
    common "active" class, and clears leftover inline display so a deck's own
    `.slide.active{display:...}` rule wins - covering class-, controller-,
    visibility-, and display-based decks.

The screenshot directory and browser are cleaned up after export. If PNG
rollback fails, the error names the retained backup directory. The served URL
is percent-encoded so filenames with spaces / CJK / # / ? work.

Fail-closed on degraded rendering: uncaught JavaScript errors, failed asset
or data requests (except cancellations), and errored FontFace loads abort the export by default
(--ignore-resource-errors downgrades this to a warning). --require-font
asserts a specific family actually resolved before anything is captured.

Usage:
    python export_pdf.py <input.html> [output.pdf] [--scale N] [--compact]
                         [--browser-executable PATH] [--require-font FAMILY]... [--keep-pngs DIR]
                         [--ignore-resource-errors]
      --scale N       device scale factor (default 2; sharper + bigger file)
      --compact       shortcut for --scale 1 (about half the size, still lossless)
      --browser-executable PATH
                      use an existing Chromium/Chrome executable when the
                      installed Playwright package expects a different cache
                      revision
      --require-font  assert this font family resolved (repeatable)
      --keep-pngs DIR also save the per-slide PNGs (slide-NNN.png) into DIR for
                      v1/v2 comparison via make_contact_sheet.py /
                      audit_rendered_pages.py. Re-export replaces only unchanged
                      pages recorded in DIR/.deck-forge-pngs.json.
                      This local manifest detects accidental mixing and can be deliberately forged.
      --ignore-resource-errors  report script, font and asset failures but export anyway

Requires: pip install playwright img2pdf  +  python -m playwright install chromium
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import http.server
import json
import os
import re
import shutil
import socketserver
import sys
import threading
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from _pptx_common import file_sha256

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("export_pdf: Playwright required. Run: pip install playwright "
             "&& python -m playwright install chromium")

try:
    import img2pdf
except ImportError:
    sys.exit("export_pdf: img2pdf required (lossless PDF embedding). "
             "Run: pip install img2pdf")

# Injected before any capture: pin the stage to native 1:1 and hide chrome.
# The hide list below is a contract: reserved chrome class names, documented in
# assets/html/html-template.md. Slide-internal design elements must not use these names.
EXPORT_CSS = """
/* deck-forge export: pin stage to native 1:1 so the clip is exactly the stage */
.deck-stage{transform:none!important;left:0!important;top:0!important;margin:0!important;}
/* deck-forge export: never screenshot presentation chrome into the PDF */
.deck-controls,.deck-control,.deck-nav,.deck-navigation,.deck-progress,
.progress,.progress-bar,.slide-nav,.slide-counter,.page-counter,.nav-dots,
.edit-toggle,.edit-hotzone,.edit-mode-banner,.boot-check,
[data-export-hide],.no-export,.no-print{display:none!important;visibility:hidden!important;}
/* deck-forge export: kill transitions/animations so every capture is at final
   state, regardless of the deck's own duration/delay parameters */
*,*::before,*::after{transition-duration:0s!important;transition-delay:0s!important;animation-duration:0s!important;animation-delay:0s!important;}
"""

# Show exactly one slide, mechanism-agnostically.
_ACTIVATE_JS = r"""
(index) => {
  const ACTIVE = ['active','visible','current','is-active','is-current','selected','shown'];
  const slides = Array.from(document.querySelectorAll('.slide'));
  slides.forEach((s, i) => {
    const on = i === index;
    ACTIVE.forEach(c => s.classList.toggle(c, on));
    s.style.removeProperty('display');           // let deck's own .active{display:...} win
    s.style.visibility = on ? 'visible' : 'hidden';
    s.style.opacity    = on ? '1' : '0';
  });
  const ctrl = window.presentation || window.deck || window.Deck || window.app;
  for (const m of ['goToSlide','goTo','showSlide','show','select']) {
    if (ctrl && typeof ctrl[m] === 'function') { try { ctrl[m](index); } catch (e) {} break; }
  }
}
"""

# document.fonts.check() returns true for families with NO registered FontFace
# (the spec treats them as system fonts), so it cannot assert availability.
# Metrics can: a family that fails to resolve falls to the browser's
# last-resort font — the same place a guaranteed-nonexistent family lands —
# so equal probe widths mean the family did not load. (Comparing serif vs
# monospace fallbacks does NOT work: Playwright's bundled Chromium maps both
# generics to one last-resort font on Windows.)
_FONT_AVAILABLE_JS = r"""
(family) => {
  const GENERIC = ['serif', 'sans-serif', 'monospace', 'cursive', 'fantasy',
                   'system-ui', 'ui-serif', 'ui-sans-serif', 'ui-monospace',
                   'ui-rounded', 'math'];
  if (GENERIC.includes(family.trim().toLowerCase())) return true;
  const measure = (name) => {
    const s = document.createElement('span');
    s.style.cssText = 'position:absolute;left:-99999px;top:0;' +
                      'visibility:hidden;font-size:64px;white-space:pre';
    s.style.fontFamily = name;
    s.textContent = 'mmmmmwwwwwiiiii10101';
    document.body.appendChild(s);
    const w = s.getBoundingClientRect().width;
    s.remove();
    return w;
  };
  return measure(JSON.stringify(family)) !== measure('"__deckforge_nonexistent__"');
}
"""

# Force load-in animations to their final state (triggers don't fire in a
# headless single-shot capture).
_FORCE_REVEAL_JS = r"""
(index) => {
  const cur = document.querySelectorAll('.slide')[index];
  if (!cur) return;
  cur.querySelectorAll('[class*="reveal"],[data-reveal],[data-anim],.fade-in,.animate,.anim').forEach(el => {
    el.classList.add('revealed','is-visible','in-view','show');
    el.style.opacity = '1';
    el.style.transform = 'none';
    el.style.visibility = 'visible';
  });
}
"""


def _start_server(serve_dir: Path):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(serve_dir), **kw)

        def log_message(self, *a):
            pass

    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def resolve_browser_executable(raw: str | None) -> Path | None:
    """Resolve an explicit or shared browser path before Playwright launches."""
    raw = raw or os.environ.get("DECK_FORGE_BROWSER_EXECUTABLE")
    if not raw:
        return None
    path = Path(raw).expanduser().resolve()
    if not path.is_file():
        sys.exit("deck-forge: --browser-executable is not a file "
                 "(or DECK_FORGE_BROWSER_EXECUTABLE): "
                 f"{path}")
    return path


def _proxy_launch_args() -> dict:
    """Chromium does not honour HTTPS_PROXY/HTTP_PROXY the way urllib does. On a
    proxied machine Python reaches a webfont CDN and the browser does not, so the
    export fails on resource errors that read like a dead network.

    `bypass` is not optional. Playwright adds Chromium's `<-loopback>` rule --
    which forces loopback THROUGH the proxy -- unless the bypass list names a
    loopback host, and this deck is served from a local 127.0.0.1 server."""
    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        server = os.environ.get(name)
        if server:
            raw = os.environ.get("NO_PROXY") or os.environ.get("no_proxy") or ""
            hosts = [h.strip() for h in raw.split(",") if h.strip()]
            hosts += [h for h in ("localhost", "127.0.0.1", "::1")
                      if h not in hosts]
            return {"proxy": {"server": server, "bypass": ",".join(hosts)}}
    return {}


def launch_chromium(p, browser_executable: Path | None):
    """Launch a browser: explicit path first, else Playwright's managed
    Chromium, else the system Chrome/Edge via Playwright channels."""
    proxy = _proxy_launch_args()
    if browser_executable is not None:
        return p.chromium.launch(executable_path=str(browser_executable), **proxy)
    try:
        return p.chromium.launch(**proxy)
    except Exception as first:
        for channel in ("chrome", "msedge"):
            try:
                return p.chromium.launch(channel=channel, **proxy)
            except Exception:
                pass
        # A malformed proxy value fails every launch too, so do not let the
        # message blame a browser that is present and healthy.
        hint = (f" A proxy is in use ({proxy['proxy']['server']!r} from "
                "HTTPS_PROXY/HTTP_PROXY); unset it to rule it out."
                if proxy else "")
        sys.exit("deck-forge: could not launch a browser (managed Chromium "
                 "missing and no system Chrome/Edge found). Run `python -m "
                 "playwright install chromium`, or pass --browser-executable "
                 "/ set DECK_FORGE_BROWSER_EXECUTABLE to an existing "
                 f"Chrome/Edge/Chromium binary.{hint} Last error: {first}")


def _flush_resource_failures(failures: list[str], ignore: bool) -> None:
    """Fail closed on font/asset problems; --ignore-resource-errors downgrades."""
    if not failures:
        return
    label = "WARNING (ignored)" if ignore else "ERROR"
    for failure in dict.fromkeys(failures):          # de-duped, order kept
        print(f"  {label}: {failure}")
    if not ignore:
        sys.exit("export_pdf: the failures above would produce a silently "
                 "degraded PDF (fallback fonts / missing assets). Fix them or "
                 "rerun with --ignore-resource-errors.")
    failures.clear()


def track_page_errors(page) -> list[str]:
    """Collect script errors and failed content dependencies from navigation onward."""
    errors: list[str] = []
    tracked = {"script", "fetch", "xhr", "stylesheet", "font", "image", "media"}

    def request_failed(req):
        if req.resource_type in tracked and "ERR_ABORTED" not in str(req.failure):
            errors.append(f"request failed: [{req.resource_type}] {req.url} ({req.failure})")

    def response_received(resp):
        if resp.status >= 400 and resp.request.resource_type in tracked:
            errors.append(f"HTTP {resp.status}: [{resp.request.resource_type}] {resp.url}")

    page.on("pageerror", lambda error: errors.append(f"JavaScript error: {error}"))
    page.on("requestfailed", request_failed)
    page.on("response", response_received)
    return errors


def _capture(port: int, html_name: str, tmp: Path, scale: int,
             require_fonts: tuple[str, ...] = (),
             ignore_resource_errors: bool = False,
             browser_executable: Path | None = None) -> list[str]:
    """Screenshot every slide; returns the PNG paths. Browser always closed."""
    W, H = 1920, 1080
    shots: list[str] = []
    with sync_playwright() as p:
        browser = launch_chromium(p, browser_executable)
        try:
            page = browser.new_page(viewport={"width": W, "height": H},
                                    device_scale_factor=scale)
            failures = track_page_errors(page)
            page.goto(f"http://127.0.0.1:{port}/{quote(html_name)}",
                      wait_until="networkidle")
            page.add_style_tag(content=EXPORT_CSS)
            page.evaluate("() => document.fonts.ready")
            page.wait_for_timeout(1200)

            # fonts.ready resolving does NOT mean the fonts loaded — a 404'd or
            # corrupt FontFace still resolves it and the page silently renders
            # with fallback fonts, changing metrics and line breaks.
            failures.extend(page.evaluate(
                "() => [...document.fonts]"
                ".filter(f => f.status === 'error')"
                ".map(f => `font failed to load: ${f.family} ${f.style} ${f.weight}`)"))
            for family in require_fonts:
                if not page.evaluate(_FONT_AVAILABLE_JS, family):
                    failures.append(f"required font not available: {family}")
            _flush_resource_failures(failures, ignore_resource_errors)

            count = page.evaluate("() => document.querySelectorAll('.slide').length")
            if not count:
                sys.exit("export_pdf: 0 slides found. Decks must use "
                         "<section class=\"slide\"> / <div class=\"slide\">.")
            print(f"  Found {count} slides (capturing at {W*scale}x{H*scale})")

            for i in range(count):
                page.evaluate(_ACTIVATE_JS, i)
                page.wait_for_timeout(350)
                page.evaluate(_FORCE_REVEAL_JS, i)
                page.wait_for_timeout(150)
                shot = tmp / f"slide-{i + 1:03d}.png"
                page.screenshot(path=str(shot),
                                clip={"x": 0, "y": 0, "width": W, "height": H})
                shots.append(str(shot))
                print(f"  Captured slide {i + 1}/{count}")
            # Slide activation can trigger lazy per-slide asset loads; give
            # in-flight requests a moment to fail before the final check (a
            # stall longer than this can still slip through — the audit
            # script's broken-image check is the second line of defense).
            page.wait_for_timeout(250)
            _flush_resource_failures(failures, ignore_resource_errors)
        finally:
            browser.close()
    return shots


_PNG_MANIFEST = ".deck-forge-pngs.json"
_PNG_RECOVERY = ".deck-forge-png-recovery"
# Exactly the positive page numbers emitted by f"slide-{page:03d}.png".
_PNG_NAME = re.compile(r"slide-(?:00[1-9]|0[1-9][0-9]|[1-9][0-9]{2,})\.png")


def _owned_png_outputs(directory: Path) -> dict[Path, str]:
    if not directory.exists():
        return {}
    manifest = directory / _PNG_MANIFEST
    advice = "Choose a new or empty directory, or remove the conflicting files."
    hashes = {}
    owned = {}
    if manifest.is_symlink() or manifest.exists():
        if not manifest.is_file() or manifest.is_symlink():
            raise ValueError(f"export_pdf: invalid PNG manifest: {manifest}. {advice}")
        try:
            data = manifest.read_bytes()
            hashes = json.loads(data.decode("utf-8"))
        except ValueError as exc:
            raise ValueError(f"export_pdf: invalid PNG manifest: {manifest}. {advice}") from exc
        if not isinstance(hashes, dict) or not all(
                _PNG_NAME.fullmatch(name) and isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest)
                for name, digest in hashes.items()):
            raise ValueError(f"export_pdf: invalid PNG manifest: {manifest}. {advice}")
        owned[manifest] = hashlib.sha256(data).hexdigest()
    for page in directory.iterdir():
        if _PNG_NAME.fullmatch(os.path.normcase(page.name)):
            if (page.name not in hashes or page.is_symlink() or not page.is_file()
                    or file_sha256(page) != hashes[page.name]):
                raise ValueError(f"export_pdf: unowned or changed PNG: {page}. {advice}")
            owned[page] = hashes[page.name]
    return owned


@contextmanager
def _publish_pngs(directory: Path | None, shots: list[str]):
    if directory is None:
        yield
        return
    try:
        directory.mkdir(parents=True)
        created_directory = True
    except FileExistsError:
        created_directory = False
    stage = directory / _PNG_RECOVERY
    try:
        stage.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise FileExistsError(f"export_pdf: PNG publication or recovery already pending: {stage}") from exc
    with ExitStack() as cleanup:
        cleanup.callback(shutil.rmtree, stage)
        rollback = ExitStack()

        def restore(old: Path, moved: Path) -> None:
            # A move still awaiting verification may contain an editor's last save.
            if not os.path.lexists(moved):
                shutil.copy2(stage / old.name, moved)
            try:
                os.link(moved, old)
            except FileExistsError as exc:
                raise FileExistsError(f"export_pdf: PNG rollback destination is in use: {old}") from exc
            moved.unlink()

        def withdraw(target: Path, digest: str) -> None:
            # shortcut: assumes no external process writes through an already-open FILE_SHARE_DELETE handle across rename/hash/unlink; upgrade to OS exclusive file locks only if concurrent live-handle editors become a supported workflow.
            # Take the public name out of play before checking what we'd delete.
            try:
                preserved = target.replace(stage / f"preserved-{target.name}")
            except FileNotFoundError:
                return
            if preserved.is_symlink() or not preserved.is_file() or file_sha256(preserved) != digest:
                raise ValueError(f"Changed file preserved at {preserved}")
            preserved.unlink()

        def publish(target: Path, digest: str) -> None:
            try:
                os.link(staged, target)
            except FileExistsError as exc:
                raise FileExistsError(f"export_pdf: PNG destination is already in use: {target}") from exc
            rollback.callback(withdraw, target, digest)
            staged.unlink()

        try:
            probe_src, probe_dst = stage / ".link-probe", stage / ".link-probe-dst"
            probe_src.write_bytes(b"")
            try:
                os.link(probe_src, probe_dst)
            except OSError as exc:
                raise OSError(
                    f"export_pdf: --keep-pngs requires hardlink support in {directory}; "
                    f"choose a directory on a filesystem that supports hardlinks: {exc}"
                ) from exc
            finally:
                probe_dst.unlink(missing_ok=True)
                probe_src.unlink(missing_ok=True)
            owned = _owned_png_outputs(directory)
            for old, digest in owned.items():
                backup = shutil.copy2(old, stage / old.name)
                if file_sha256(backup) != digest:
                    raise ValueError(f"export_pdf: changed while backing up: {old}")
            for old, digest in owned.items():
                moved = old.replace(stage / f"moved-{old.name}")
                rollback.callback(restore, old, moved)
                if moved.is_symlink() or not moved.is_file() or file_sha256(moved) != digest:
                    raise ValueError(f"export_pdf: changed during PNG publication: {old}")
                moved.unlink()
            hashes = {}
            staged = stage / "new"
            for shot in shots:
                target = directory / Path(shot).name
                shutil.copy2(shot, staged)
                hashes[target.name] = file_sha256(staged)
                publish(target, hashes[target.name])
            manifest = directory / _PNG_MANIFEST
            staged.write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
            publish(manifest, file_sha256(staged))
            yield  # Commit this evidence only once the PDF itself has been replaced.
        except BaseException:
            try:
                rollback.close()
            except BaseException as exc:
                cleanup.pop_all()
                raise RuntimeError(
                    f"export_pdf: PNG rollback incomplete. {exc}. Recover backups in {stage}") from exc
            cleanup.close()
            if created_directory:
                try:
                    directory.rmdir()
                except OSError as exc:
                    print(f"  WARNING: could not remove PNG directory {directory}: {exc}", file=sys.stderr)
            raise


def export(input_html: Path, output_pdf: Path, scale: int,
           require_fonts: tuple[str, ...] = (),
           ignore_resource_errors: bool = False,
           keep_pngs: Path | None = None,
           browser_executable: Path | None = None) -> None:
    W, H = 1920, 1080
    if input_html.resolve() == output_pdf.resolve() or (
            output_pdf.exists() and input_html.samefile(output_pdf)):
        sys.exit("export_pdf: input HTML and output PDF must be different files")

    import pikepdf  # img2pdf dependency
    if keep_pngs is not None:
        stage = keep_pngs / _PNG_RECOVERY
        if os.path.lexists(stage):
            raise FileExistsError(f"export_pdf: PNG publication or recovery already pending: {stage}")
        target = output_pdf.resolve()
        name = os.path.normcase(target.name)
        if target.parent == keep_pngs.resolve() and (name == _PNG_MANIFEST or _PNG_NAME.fullmatch(name)):
            raise ValueError(f"export_pdf: PDF destination conflicts with PNG evidence: {target}")
        _owned_png_outputs(keep_pngs)  # Reject conflicts before capture or any output writes.
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as cleanup:
        # tempfile.mkdtemp retries PermissionError as a name collision on Windows.
        while True:
            tmp = output_pdf.parent / f"deckforge-{uuid4().hex}"
            try:
                tmp.mkdir(mode=0o700)
                break
            except FileExistsError:
                continue
            except PermissionError as exc:
                raise PermissionError(f"export_pdf: cannot stage PDF for {output_pdf}: {exc}") from exc
        cleanup.callback(shutil.rmtree, tmp)
        httpd, port = _start_server(input_html.parent)
        try:
            shots = _capture(port, input_html.name, tmp, scale,
                             require_fonts, ignore_resource_errors, browser_executable)
        finally:
            httpd.shutdown()
            httpd.server_close()

        print("  Assembling PDF (lossless)...")
        layout = img2pdf.get_layout_fun(
            (img2pdf.in_to_pt(W / 96.0), img2pdf.in_to_pt(H / 96.0)))
        candidate = tmp / "candidate.pdf"
        candidate.write_bytes(img2pdf.convert(shots, layout_fun=layout))
        with pikepdf.Pdf.open(candidate, attempt_recovery=False) as pdf:
            if not shots or len(pdf.pages) != len(shots):
                raise ValueError(f"export_pdf: expected {len(shots)} pages, found {len(pdf.pages)}")
        with _publish_pngs(keep_pngs, shots):
            candidate.replace(output_pdf)

    if keep_pngs is not None:
        print(f"  Kept {len(shots)} per-slide PNGs in {keep_pngs} "
              "(compare versions with make_contact_sheet.py / audit_rendered_pages.py)")
    size_mb = output_pdf.stat().st_size / (1024 * 1024)
    print(f"\n  OK  PDF saved: {output_pdf}  ({size_mb:.1f} MB)")
    print("  Note: animations are captured at their final state (static export).")


def main() -> None:
    # Failure details can echo font family names and CJK paths; never let a
    # cp936 console pipe kill the export with UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description="Export an HTML deck to a crisp screenshot PDF.")
    ap.add_argument("input_html")
    ap.add_argument("output_pdf", nargs="?")
    size = ap.add_mutually_exclusive_group()
    size.add_argument("--scale", type=int, default=2,
                      help="device scale factor (default 2; sharper + larger)")
    size.add_argument("--compact", action="store_true",
                      help="shortcut for --scale 1 (smaller file, still lossless)")
    ap.add_argument("--browser-executable", metavar="PATH",
                    help="use an existing Chromium/Chrome executable instead of "
                         "Playwright's managed browser")
    ap.add_argument("--require-font", action="append", default=[],
                    metavar="FAMILY",
                    help="assert this font family resolved before capturing "
                         "(repeatable)")
    ap.add_argument("--keep-pngs", metavar="DIR",
                    help="also save the per-slide PNGs (slide-NNN.png) into DIR")
    ap.add_argument("--ignore-resource-errors", action="store_true",
                    help="report script, font and asset failures but export anyway")
    args = ap.parse_args()

    input_html = Path(args.input_html).resolve()
    if not input_html.is_file():
        sys.exit(f"export_pdf: file not found: {input_html}")
    output_pdf = (Path(args.output_pdf).resolve() if args.output_pdf
                  else input_html.with_suffix(".pdf"))
    scale = 1 if args.compact else max(1, args.scale)

    browser_executable = resolve_browser_executable(args.browser_executable)

    keep_pngs = Path(args.keep_pngs).resolve() if args.keep_pngs else None
    if keep_pngs is not None and keep_pngs.exists() and not keep_pngs.is_dir():
        sys.exit(f"export_pdf: --keep-pngs target is not a directory: {keep_pngs}")

    print(f"Exporting {input_html.name} -> {output_pdf.name} (scale {scale})")
    export(input_html, output_pdf, scale,
           require_fonts=tuple(args.require_font),
           ignore_resource_errors=args.ignore_resource_errors,
           keep_pngs=keep_pngs,
           browser_executable=browser_executable)


if __name__ == "__main__":
    main()
