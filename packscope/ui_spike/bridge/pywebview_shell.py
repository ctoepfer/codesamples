# SPDX-License-Identifier: Apache-2.0
"""Initial pywebview desktop-shell candidate for the D09 frontend spike.

Demonstrates the narrow, transport-independent bridge between the React/TypeScript
workbench UI and a local Python measurement engine without requiring hardware.
Tauri 2 remains an open longer-term deployment candidate (migration cost not assumed free).

Usage:
    # 1. Build the frontend bundle:
    cd packscope/ui_spike && npm install && npm run build

    # 2. Run PackScope or Hemiscope standalone in pywebview:
    python -m pip install pywebview
    python bridge/pywebview_shell.py --app packscope
    python bridge/pywebview_shell.py --app hemiscope
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any


class WorkbenchPythonApi:
    """Narrow bridge API mirroring src/engine/contract.ts (WorkbenchEngine).

    In this D09 spike, methods return deterministic metadata/acknowledgements so the
    UI transport contract can be exercised end-to-end before live hardware wiring.
    """

    def __init__(self, app_name: str) -> None:
        self._app_name = app_name
        self._notes: dict[str, str] = {}

    def get_engine_info(self) -> dict[str, Any]:
        return {
            "transport": "pywebview",
            "app": self._app_name,
            "data_mode": "synthetic",
            "timing_tier": "tier1_software_block",
            "python_version": sys.version.split()[0],
            "hardware_connected": False,
        }

    def save_researcher_note(self, session_id: str, note: str) -> dict[str, Any]:
        self._notes[session_id] = note
        return {"saved": True, "session_id": session_id, "length": len(note)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch PackScope or Hemiscope UI spike in pywebview.")
    parser.add_argument("--app", choices=("packscope", "hemiscope"), default="packscope")
    parser.add_argument("--url", help="Optional Vite dev server URL (e.g. http://localhost:5173/packscope.html)")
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
        "PackScope — Visual & Sensory Research Workbench (Synthetic)"
        if args.app == "packscope"
        else "Hemiscope — Auditory & EEG Research Workbench (Synthetic)"
    )
    api = WorkbenchPythonApi(args.app)
    webview.create_window(title, url=target, js_api=api, width=1440, height=900, min_size=(1024, 680))
    webview.start(debug=bool(args.url))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
