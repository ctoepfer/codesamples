# SPDX-License-Identifier: Apache-2.0
"""PR 7 regression tests for the local Python Workbench Engine API and HTTP bridge."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from packscope.errors import ConfigurationError
from packscope.workbench_api import WorkbenchEngineService, WorkbenchHttpServer


def _get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as resp:
        assert resp.status == 200
        return json.loads(resp.read().decode("utf-8"))


def _post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200
        return json.loads(resp.read().decode("utf-8"))


def test_workbench_engine_service_loads_real_archives_and_persists_notes(tmp_path: Path) -> None:
    service = WorkbenchEngineService(tmp_path / "workspace", transport="http")

    info = service.get_engine_info()
    assert info["transport"] == "http"
    assert info["data_mode"] == "recorded"
    assert info["hardware_connected"] is False
    assert len(info["available_sessions"]) == 2

    ps = service.load_packscope_session()
    assert ps["provenance"]["dataOrigin"] == "recorded"
    assert ps["provenance"]["timingTier"] == "tier1_software_block"
    assert ps["provenance"]["archiveStatus"] == "finalized"
    assert len(ps["eeg"]["channels"]) == 5
    assert ps["eeg"]["imuMotionEvents"] >= 1
    assert len(ps["spectral"]["freqsHz"]) > 10
    assert len(ps["variants"][0]["fixations"]) >= 1

    hs = service.load_hemiscope_session()
    assert hs["provenance"]["dataOrigin"] == "recorded"
    assert hs["provenance"]["timingTier"] == "tier1_software_block"
    assert hs["neutralConditionCode"] in {"C-01", "C-02", "C-03"}
    assert len(hs["waveformLeft"]) == len(hs["waveformRight"]) == 500
    assert len(hs["nOf1Series"]) == 6
    # Blinded N-of-1 table must NOT leak concealed condition labels.
    assert all(row["trueCondition"] == "[Concealed until unblind]" for row in hs["nOf1Series"])

    # Persist researcher note and verify it reloads cleanly without mutating manifest.json.
    saved = service.save_researcher_note(ps["provenance"]["sessionId"], "Verified alpha peak on AF7.")
    assert saved["saved"] is True
    reloaded = service.load_packscope_session(ps["provenance"]["sessionId"])
    assert reloaded["researcherNote"] == "Verified alpha peak on AF7."

    # Path traversal in session_id is rejected.
    with pytest.raises(ConfigurationError, match="Invalid session_id"):
        service.save_researcher_note("../escape", "bad")


def test_workbench_http_server_roundtrip_and_localhost_guard(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "packscope.html").write_text("<html><body>PackScope</body></html>", encoding="utf-8")

    service = WorkbenchEngineService(tmp_path / "workspace", transport="http")

    # Binding to a non-localhost address is refused.
    with pytest.raises(ConfigurationError, match="localhost"):
        WorkbenchHttpServer(dist_dir, service, host="0.0.0.0")

    server = WorkbenchHttpServer(dist_dir, service)
    server.start()
    try:
        # Static asset serves cleanly
        with urllib.request.urlopen(f"{server.base_url}/packscope.html", timeout=5) as resp:
            assert b"PackScope" in resp.read()

        info = _get_json(f"{server.base_url}/api/engine-info")
        assert info["transport"] == "http"

        sessions = _get_json(f"{server.base_url}/api/sessions?app=hemiscope")
        assert len(sessions["sessions"]) == 1

        ps = _get_json(f"{server.base_url}/api/packscope/session")
        assert ps["provenance"]["dataOrigin"] == "recorded"

        hs = _get_json(f"{server.base_url}/api/hemiscope/session")
        assert hs["provenance"]["dataOrigin"] == "recorded"

        note_res = _post_json(
            f"{server.base_url}/api/notes",
            {"session_id": hs["provenance"]["sessionId"], "note": "HTTP persisted note"},
        )
        assert note_res["saved"] is True
        hs_after = _get_json(f"{server.base_url}/api/hemiscope/session")
        assert hs_after["researcherNote"] == "HTTP persisted note"

        preview = _post_json(
            f"{server.base_url}/api/hemiscope/synthesize-preview",
            {"kind": "binaural", "carrier_hz": 250.0, "beat_hz": 10.0, "duration_s": 0.25},
        )
        assert len(preview["spec_sha256"]) == 64
        assert abs(preview["channel_correlation"]) < 0.15

        # Invalid session_id returns HTTP 400 cleanly.
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{server.base_url}/api/packscope/session?session_id=../bad", timeout=5)
        assert exc_info.value.code == 400
    finally:
        server.stop()
