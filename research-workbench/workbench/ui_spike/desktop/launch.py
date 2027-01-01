#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Desktop launcher for PackScope and Hemiscope workbenches on Pop!_OS.

Serves the locally built Vite bundle AND the local Python Workbench Engine API
(/api/*) over 127.0.0.1 on an ephemeral port, then opens a native GTK 4 +
WebKit 6.0 window (falling back to pywebview or xdg-open).
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import socketserver
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

APP_META = {
    "packscope": {
        "title": "PackScope — Visual & Sensory Research Workbench",
        "app_id": "org.packscope.workbench",
        "html": "packscope.html",
    },
    "hemiscope": {
        "title": "Hemiscope — Auditory & EEG Research Workbench",
        "app_id": "org.hemiscope.workbench",
        "html": "hemiscope.html",
    },
}


def _bootstrap_python_src() -> None:
    """Ensure bundled or repository src/ is importable before loading the engine API."""
    here = Path(__file__).resolve().parent
    candidates = [(here / "src", "research_workbench")]  # Installed: all packages share one src/
    if len(here.parents) > 2:  # In-repo: sibling projects under research-workbench/
        root = here.parents[2]
        candidates += [
            (root / "packscope" / "src", "packscope"),
            (root / "hemiscope" / "src", "hemiscope"),
            (root / "workbench" / "src", "research_workbench"),
        ]
    for path, package in candidates:
        if (path / package).is_dir() and str(path) not in sys.path:
            sys.path.insert(0, str(path))


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


class _StaticDistServer:
    def __init__(self, dist_dir: Path) -> None:
        handler = functools.partial(_QuietHandler, directory=str(dist_dir))
        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
        self.port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


def _create_server(dist_dir: Path, workspace_dir: Path) -> Any:
    _bootstrap_python_src()
    try:
        from research_workbench.api import WorkbenchEngineService, WorkbenchHttpServer

        service = WorkbenchEngineService(workspace_dir, transport="http")
        return WorkbenchHttpServer(dist_dir, service)
    except Exception as error:
        print(f"Note: Python engine unavailable ({error}); serving static synthetic UI.", file=sys.stderr)
        return _StaticDistServer(dist_dir)


def _launch_gtk4_webkit(url: str, title: str, app_id: str) -> bool:
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("WebKit", "6.0")
        from gi.repository import Gtk, WebKit
    except Exception:
        return False

    class WorkbenchApp(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(application_id=app_id)

        def do_activate(self) -> None:
            settings = Gtk.Settings.get_default()
            if settings is not None:
                settings.set_property("gtk-application-prefer-dark-theme", True)
            win = Gtk.ApplicationWindow(application=self, title=title)
            win.set_default_size(1600, 980)
            webview = WebKit.WebView()
            webview.load_uri(url)
            win.set_child(webview)
            win.present()

    app = WorkbenchApp()
    app.run(None)
    return True


def _launch_pywebview(url: str, title: str) -> bool:
    try:
        import webview
    except ImportError:
        return False
    webview.create_window(title, url=url, width=1600, height=980, min_size=(1024, 680))
    webview.start()
    return True


def main() -> int:
    default_workspace = Path(
        os.environ.get(
            "PACKSCOPE_WORKBENCH_DIR",
            str(Path.home() / ".local" / "share" / "packscope-workbench" / "workspace"),
        )
    )
    parser = argparse.ArgumentParser(description="Launch PackScope or Hemiscope desktop workbench.")
    parser.add_argument("app", choices=("packscope", "hemiscope"))
    parser.add_argument(
        "--dist",
        type=Path,
        default=Path(__file__).resolve().parent / "dist",
        help="Path to built Vite dist directory",
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=default_workspace,
        help="Local directory storing recorded sessions and N-of-1 studies",
    )
    args = parser.parse_args()

    meta = APP_META[args.app]
    entry = args.dist / meta["html"]
    if not entry.is_file():
        print(f"Built UI entry not found: {entry}", file=sys.stderr)
        return 2

    server = _create_server(args.dist, args.workspace)
    server.start()
    url = f"{server.base_url}/{meta['html']}"
    try:
        if _launch_gtk4_webkit(url, meta["title"], meta["app_id"]):
            return 0
        if _launch_pywebview(url, meta["title"]):
            return 0
        subprocess.run(["xdg-open", url], check=False)
        print(f"Opened {url} in default browser. Press Ctrl+C to stop local server.")
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
