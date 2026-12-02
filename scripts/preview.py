"""Local live-preview server for Bionic Writing Lab.

Rebuilds the static site whenever a source file changes and serves the
result over HTTP, so you can write and see the rendered page update on
refresh. Drafts are included by default so unfinished work is visible
locally without shipping it to the public build.

Standard library only -- no extra dependencies.

Usage:
    python scripts/preview.py                 # serve drafts at http://localhost:8000
    python scripts/preview.py --port 4000
    python scripts/preview.py --public        # mirror the public build (no drafts)
    python scripts/preview.py --proposal plan.json
                                              # the public site as if the plan were approved
    python scripts/preview.py --no-browser
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import socketserver
import sys
import threading
import time
import webbrowser
from pathlib import Path

# Ensure sibling modules import cleanly regardless of working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from publication_lib import (  # noqa: E402
    CONCEPTS_DIR,
    CONTENT_DIR,
    PATHS_DIR,
    PUBLICATIONS_DIR,
    ROOT,
    SITE_DIR,
    apply_release_proposal,
    filter_publications_for_build,
    load_publications,
    site_output_dir,
)

WATCH_DIRS = [CONTENT_DIR, PUBLICATIONS_DIR, PATHS_DIR, CONCEPTS_DIR, SITE_DIR]
WATCH_FILES: list[Path] = []
POLL_SECONDS = 1.0


def source_signature() -> tuple[int, float]:
    """A cheap fingerprint of all watched source files (count + newest mtime)."""
    count = 0
    newest = 0.0
    for directory in WATCH_DIRS:
        if not directory.exists():
            continue
        for path in directory.rglob("*"):
            if path.is_file():
                count += 1
                mtime = path.stat().st_mtime
                if mtime > newest:
                    newest = mtime
    for path in WATCH_FILES:
        if path.is_file():
            count += 1
            newest = max(newest, path.stat().st_mtime)
    return count, newest


def run_build(*, include_downloads: bool) -> bool:
    """Rebuild the site in-process. Returns True on success."""
    # Import lazily so a syntax error in build_site doesn't kill the watcher.
    import importlib

    import build_site

    importlib.reload(build_site)
    try:
        return build_site.render_site(include_downloads=include_downloads) == 0
    except Exception as exc:  # pragma: no cover - defensive: keep server alive
        print(f"[preview] build error: {exc}", file=sys.stderr)
        return False


def watch_loop(stop: threading.Event, last: tuple[int, float], include_downloads: bool) -> None:
    while not stop.is_set():
        current = source_signature()
        if current != last:
            print("[preview] change detected -- rebuilding...")
            ok = run_build(include_downloads=include_downloads)
            if ok:
                print("[preview] build OK")
            last = current
        stop.wait(POLL_SECONDS)


class PreviewHandler(http.server.SimpleHTTPRequestHandler):
    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        page = Path(self.directory) / "404.html"
        if code != 404 or not page.is_file():
            super().send_error(code, message, explain)
            return
        body = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


def serve(port: int, output: Path) -> socketserver.TCPServer:
    handler = functools.partial(
        PreviewHandler,
        directory=str(output),
    )
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


def main() -> int:
    parser = argparse.ArgumentParser(description="Live preview server for Bionic Writing Lab.")
    parser.add_argument("--port", type=int, default=8000, help="Port to serve on (default 8000)")
    parser.add_argument(
        "--public",
        action="store_true",
        help="Build exactly what ships publicly (exclude drafts)",
    )
    parser.add_argument(
        "--proposal",
        type=Path,
        metavar="FILE",
        help="Build the public site as if the IDs in this JSON plan were approved (writes dist/proposal/)",
    )
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser tab")
    parser.add_argument("--publication", help="Open a publication by its manifest ID")
    parser.add_argument("--with-downloads", action="store_true", help="Also regenerate document exports")
    args = parser.parse_args()

    # Drafts visible locally unless --public or --proposal is requested.
    if args.public and args.proposal:
        parser.error("--public and --proposal are different builds; choose one")
    os.environ["INCLUDE_DRAFTS"] = "" if (args.public or args.proposal) else "1"
    os.environ.pop("RELEASE_PROPOSAL", None)
    if args.proposal:
        if not args.proposal.is_file():
            parser.error(f"proposal not found: {args.proposal}")
        os.environ["RELEASE_PROPOSAL"] = str(args.proposal.resolve())
        WATCH_FILES.append(args.proposal.resolve())
    route = "/"
    if args.publication:
        candidates = load_publications()
        apply_release_proposal(candidates, [], [])
        visible = filter_publications_for_build(candidates)
        target = next((work for work in visible if work.get("id") == args.publication), None)
        if target is None:
            parser.error(f"publication '{args.publication}' is unavailable in this build mode")
        route = target["_route"]

    print(f"[preview] root: {ROOT}")
    if args.proposal:
        print(f"[preview] proposal: {args.proposal} (rendered as if approved; nothing is changed)")
    else:
        print(f"[preview] drafts: {'excluded (public mode)' if args.public else 'included'}")
    include_downloads = args.public or bool(args.proposal) or args.with_downloads
    initial_signature = source_signature()
    if not run_build(include_downloads=include_downloads):
        print("[preview] initial build failed -- fix the errors above, then save to retry.")
    output = site_output_dir()
    output.mkdir(parents=True, exist_ok=True)

    httpd = serve(args.port, output)
    url = f"http://127.0.0.1:{httpd.server_address[1]}{route}"
    print(f"[preview] serving {output} at {url}")
    print("[preview] watching for changes -- press Ctrl+C to stop")
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    stop = threading.Event()
    watcher = threading.Thread(target=watch_loop, args=(stop, initial_signature, include_downloads), daemon=True)
    watcher.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[preview] shutting down")
    finally:
        stop.set()
        httpd.shutdown()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
