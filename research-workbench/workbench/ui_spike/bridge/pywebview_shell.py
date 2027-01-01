# SPDX-License-Identifier: Apache-2.0
"""Initial pywebview desktop-shell candidate backed by WorkbenchEngineService.

Demonstrates the narrow, transport-independent bridge between the React/TypeScript
workbench UI and the local Python measurement/recording/synthesis engine.
Tauri 2 remains an open longer-term deployment candidate (migration cost not assumed free).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

_PROJECTS_ROOT = Path(__file__).resolve().parents[3]
for _project, _package in (("packscope", "packscope"), ("hemiscope", "hemiscope"), ("workbench", "research_workbench")):
    _src = _PROJECTS_ROOT / _project / "src"
    if (_src / _package).is_dir() and str(_src) not in sys.path:
        sys.path.insert(0, str(_src))

from research_workbench.api import WorkbenchEngineService


class WorkbenchPythonApi:
    """Thin pywebview js_api adapter delegating directly to WorkbenchEngineService."""

    def __init__(self, app_name: str, workspace_dir: Path) -> None:
        self._app_name = app_name
        self._service = WorkbenchEngineService(workspace_dir, transport="pywebview")

    def get_engine_info(self) -> dict[str, Any]:
        return self._service.get_engine_info()

    def list_sessions(self, app_id: str | None = None) -> list[dict[str, Any]]:
        return self._service.list_sessions(app_id)

    def load_packscope_session(self, session_id: str | None = None) -> dict[str, Any]:
        return self._service.load_packscope_session(session_id)

    def load_hemiscope_session(self, session_id: str | None = None) -> dict[str, Any]:
        return self._service.load_hemiscope_session(session_id)

    def save_researcher_note(self, session_id: str, note: str) -> dict[str, Any]:
        return self._service.save_researcher_note(session_id, note)


def main() -> int:
    default_workspace = Path(
        os.environ.get(
            "PACKSCOPE_WORKBENCH_DIR",
            str(Path.home() / ".local" / "share" / "packscope-workbench" / "workspace"),
        )
    )
    parser = argparse.ArgumentParser(description="Launch PackScope or Hemiscope UI in pywebview.")
    parser.add_argument("--app", choices=("packscope", "hemiscope"), default="packscope")
    parser.add_argument("--url", help="Optional Vite dev server URL (e.g. http://localhost:5173/packscope.html)")
    parser.add_argument("--workspace", type=Path, default=default_workspace)
    args = parser.parse_args()

    try:
        import webview
    except ImportError:
        print("pywebview is not installed. Run: python -m pip install pywebview", file=sys.stderr)
        return 2

    dist_dir = Path(__file__).resolve().parents[1] / "dist"
    target = args.url or str((dist_dir / f"{args.app}.html").resolve())
    if not args.url and not Path(target).is_file():
        print(f"Built bundle not found at {target}. Run 'npm run build' first or pass --url.", file=sys.stderr)
        return 2

    title = (
        "PackScope — Visual & Sensory Research Workbench"
        if args.app == "packscope"
        else "Hemiscope — Auditory & EEG Research Workbench"
    )
    api = WorkbenchPythonApi(args.app, args.workspace)
    webview.create_window(title, url=target, js_api=api, width=1600, height=980, min_size=(1024, 680))
    webview.start(debug=bool(args.url))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
