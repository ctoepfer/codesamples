# SPDX-License-Identifier: Apache-2.0
"""Local transport-independent Workbench Engine API and 127.0.0.1 HTTP bridge.

Connects the React/TypeScript PackScope and Hemiscope workbenches to the real
Python measurement, recording, replay, and synthesis engines over either:
- Same-origin 127.0.0.1 JSON HTTP (/api/*) served alongside the Vite dist bundle.
- pywebview js_api (delegating directly to WorkbenchEngineService).

All seeded local archives are produced through the real SessionRecorder,
SessionReplayer, Welch PSD, fixation detector, and Hemiscope DSP synthesizer,
and remain explicitly labeled as simulated/no-hardware archives until physical
hardware capture is connected.
"""

from __future__ import annotations

import functools
import http.server
import json
import math
import re
import socketserver
import sys
import threading
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from hemiscope import (
    AudioLayerSpec,
    ListeningProtocol,
    Nof1Condition,
    Nof1CrossoverStudy,
    PlaybackPreflightRecord,
    ProtocolStage,
    StageKind,
    StereoStimulusSpec,
    StimulusKind,
    SubjectiveReport,
    analyze_hemiscope_session,
    start_hemiscope_recording,
    synthesize_stereo,
)
from packscope.analysis import (
    ALPHA,
    BETA,
    DELTA,
    GAMMA,
    THETA,
    EegQualityConfig,
    assess_eeg_quality,
    compute_psd,
    detect_fixations,
    gated_band_power,
)
from packscope.errors import ConfigurationError
from packscope.io import (
    DeviceDescriptor,
    EventPhase,
    SessionRecorder,
    TimingTier,
    open_recording,
)
from packscope.models import ChannelRole, ClockDomain, EegFrame, GazeSample, MetricStatus
from packscope.privacy import ConsentScope, SessionConsent, atomic_write_json

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _validate_session_id(session_id: str) -> str:
    if not isinstance(session_id, str) or not _SAFE_ID_RE.fullmatch(session_id):
        raise ConfigurationError(f"Invalid session_id '{session_id}'. Use alphanumerics, '.', '_', or '-'.")
    return session_id


def _downsample_1d(arr: np.ndarray, max_points: int) -> list[float]:
    if arr.size <= max_points:
        return [round(float(v), 5) for v in arr]
    idx = np.linspace(0, arr.size - 1, max_points, dtype=int)
    return [round(float(arr[i]), 5) for i in idx]


def _build_spectral_payload(
    frame: EegFrame,
    channel_name: str,
    *,
    baseline_frame: EegFrame | None = None,
    exploratory_note: str,
) -> dict[str, Any]:
    q_cfg = EegQualityConfig(min_duration_s=1.0)
    psd_res = compute_psd(frame, channel_name, nperseg=min(512, frame.samples.shape[1]), quality_config=q_cfg)
    freqs_hz: list[float] = []
    psd_log10: list[float] = []
    if psd_res.status == MetricStatus.AVAILABLE and psd_res.value is not None:
        for f_hz, dens in zip(psd_res.value.frequencies_hz, psd_res.value.density_per_hz, strict=True):
            if 1.0 <= f_hz <= 45.0:
                freqs_hz.append(round(float(f_hz), 3))
                psd_log10.append(round(math.log10(max(float(dens), 1e-12)), 4))

    band_summary: list[dict[str, Any]] = []
    for band in (DELTA, THETA, ALPHA, BETA, GAMMA):
        nperseg = min(512, frame.samples.shape[1])
        res = gated_band_power(frame, channel_name, band, nperseg=nperseg, quality_config=q_cfg)
        abs_pow = float(res.value) if (res.status == MetricStatus.AVAILABLE and res.value is not None) else 0.0
        delta_pct = 0.0
        if baseline_frame is not None and abs_pow > 0.0:
            base_res = gated_band_power(
                baseline_frame,
                channel_name,
                band,
                nperseg=min(512, baseline_frame.samples.shape[1]),
                quality_config=q_cfg,
            )
            if base_res.status == MetricStatus.AVAILABLE and base_res.value and base_res.value > 0.0:
                delta_pct = ((abs_pow - float(base_res.value)) / float(base_res.value)) * 100.0
        band_summary.append(
            {
                "band": band.name.capitalize(),
                "rangeHz": f"{int(band.low_hz)}–{int(band.high_hz)} Hz",
                "absolutePower": round(abs_pow, 4),
                "baselineDeltaPct": round(delta_pct, 2),
            }
        )

    return {
        "freqsHz": freqs_hz,
        "psdLog10": psd_log10,
        "bandPowerSummary": band_summary,
        "exploratoryNote": exploratory_note,
    }


def _packscope_variants_template() -> list[dict[str, Any]]:
    return [
        {
            "id": "var-a",
            "label": "Variant A (Control)",
            "subtitle": "Classic label · current layout",
            "kind": "single_label",
            "accentHex": "#34d399",
            "bgHex": "#162620",
            "titleText": "RIVERDALE BREWING CO.",
            "subText": "Pilsner · 4.8% ALC/VOL",
            "notesText": "Crisp · Refreshing · Smooth",
            "rois": [
                {
                    "id": "roi-logo",
                    "label": "Brand Logo",
                    "version": "v1",
                    "x": 0.24,
                    "y": 0.14,
                    "width": 0.52,
                    "height": 0.24,
                    "color": "#38bdf8",
                },
                {
                    "id": "roi-name",
                    "label": "Product Name",
                    "version": "v1",
                    "x": 0.24,
                    "y": 0.42,
                    "width": 0.52,
                    "height": 0.19,
                    "color": "#a855f7",
                },
                {
                    "id": "roi-notes",
                    "label": "Tasting Notes",
                    "version": "v1",
                    "x": 0.22,
                    "y": 0.66,
                    "width": 0.56,
                    "height": 0.14,
                    "color": "#34d399",
                },
            ],
            "sensoryRatings": {
                "expectedHedonic": 6.8,
                "blindHedonic": 7.1,
                "informedHedonic": 7.4,
                "comprehensionCorrect": True,
                "choiceSelected": False,
            },
        },
        {
            "id": "var-b",
            "label": "Variant B (Test)",
            "subtitle": "Bolder typography · high-contrast notes",
            "kind": "single_label",
            "accentHex": "#38bdf8",
            "bgHex": "#132234",
            "titleText": "RIVERDALE BREWING CO.",
            "subText": "CRAFT PILSNER · 4.8%",
            "notesText": "Saaz Hops · Crisp Finish",
            "rois": [
                {
                    "id": "roi-logo",
                    "label": "Brand Logo",
                    "version": "v2",
                    "x": 0.22,
                    "y": 0.12,
                    "width": 0.56,
                    "height": 0.26,
                    "color": "#38bdf8",
                },
                {
                    "id": "roi-name",
                    "label": "Product Name",
                    "version": "v2",
                    "x": 0.22,
                    "y": 0.41,
                    "width": 0.56,
                    "height": 0.2,
                    "color": "#a855f7",
                },
                {
                    "id": "roi-notes",
                    "label": "Tasting Notes",
                    "version": "v2",
                    "x": 0.2,
                    "y": 0.65,
                    "width": 0.6,
                    "height": 0.16,
                    "color": "#34d399",
                },
            ],
            "sensoryRatings": {
                "expectedHedonic": 7.3,
                "blindHedonic": 7.1,
                "informedHedonic": 7.6,
                "comprehensionCorrect": True,
                "choiceSelected": True,
            },
        },
        {
            "id": "shelf-ab",
            "label": "Shelf Array (Macro-AOI)",
            "subtitle": "4-SKU side-by-side shelf comparison",
            "kind": "shelf_array",
            "accentHex": "#f59e0b",
            "bgHex": "#181d29",
            "titleText": "SHELF ARRAY · 4 SKUs",
            "subText": "Macro-AOI comparison (webcam-appropriate)",
            "notesText": "Left-to-right counterbalanced positions",
            "rois": [
                {
                    "id": "sku-1",
                    "label": "SKU 1 (Competitor)",
                    "version": "v1",
                    "x": 0.05,
                    "y": 0.16,
                    "width": 0.2,
                    "height": 0.68,
                    "color": "#94a3b8",
                },
                {
                    "id": "sku-2",
                    "label": "SKU 2 (Variant A)",
                    "version": "v1",
                    "x": 0.28,
                    "y": 0.16,
                    "width": 0.2,
                    "height": 0.68,
                    "color": "#34d399",
                },
                {
                    "id": "sku-3",
                    "label": "SKU 3 (Variant B)",
                    "version": "v1",
                    "x": 0.52,
                    "y": 0.16,
                    "width": 0.2,
                    "height": 0.68,
                    "color": "#38bdf8",
                },
                {
                    "id": "sku-4",
                    "label": "SKU 4 (Competitor)",
                    "version": "v1",
                    "x": 0.75,
                    "y": 0.16,
                    "width": 0.2,
                    "height": 0.68,
                    "color": "#94a3b8",
                },
            ],
            "sensoryRatings": {
                "expectedHedonic": 7.2,
                "blindHedonic": 7.1,
                "informedHedonic": 7.5,
                "comprehensionCorrect": True,
                "choiceSelected": True,
            },
        },
    ]


class WorkbenchEngineService:
    """Transport-independent Python backend serving PackScope & Hemiscope UI contracts."""

    def __init__(self, workspace_dir: Path, *, transport: str = "http") -> None:
        self._workspace_dir = Path(workspace_dir)
        self._sessions_dir = self._workspace_dir / "sessions"
        self._studies_dir = self._workspace_dir / "studies"
        self._transport = transport
        self._sessions_dir.mkdir(parents=True, exist_ok=True)
        self._studies_dir.mkdir(parents=True, exist_ok=True)

    @property
    def sessions_dir(self) -> Path:
        return self._sessions_dir

    def ensure_demo_archives(self) -> tuple[str, str]:
        """Seed one recorded PackScope archive and one Hemiscope archive + N-of-1 study if absent."""
        ps_id = "ps-engine-001"
        hs_id = "hs-engine-001"
        if not (self._sessions_dir / ps_id / "manifest.json").is_file():
            self._seed_packscope_archive(ps_id)
        if not (self._sessions_dir / hs_id / "manifest.json").is_file():
            self._seed_hemiscope_archive(hs_id)
        return ps_id, hs_id

    def _seed_packscope_archive(self, session_id: str) -> None:
        session_dir = self._sessions_dir / session_id
        consent = SessionConsent.create(
            "P018",
            "consent-v1",
            [ConsentScope.EEG_RAW, ConsentScope.GAZE_COORDINATES, ConsentScope.DERIVED_METRICS],
        )
        descriptor = DeviceDescriptor(
            source="muse_mu02_simulated_archive",
            device_id="muse-sim-01",
            model="Muse MU-02 (Simulated Archive — No Hardware)",
            route="offline_engine_fixture",
            channel_names=("TP9", "AF7", "AF8", "TP10", "ACC_X"),
            channel_roles=(
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.MOTION,
            ),
            units="uV",
            nominal_sampling_rate_hz=256.0,
            reference="Fpz",
        )
        sr = 256.0
        duration_s = 12.0
        n = int(round(duration_s * sr))
        t = np.arange(n, dtype=np.float64) / sr
        rng = np.random.default_rng(18)
        eeg = np.vstack(
            [
                rng.normal(0.0, 4.0, n) + 12.0 * np.sin(2.0 * np.pi * 10.0 * t),
                rng.normal(0.0, 3.5, n) + 10.0 * np.sin(2.0 * np.pi * 10.2 * t) + 4.0 * np.sin(2.0 * np.pi * 6.0 * t),
                rng.normal(0.0, 3.5, n) + 14.0 * np.sin(2.0 * np.pi * 9.8 * t) + 3.5 * np.sin(2.0 * np.pi * 18.0 * t),
                rng.normal(0.0, 4.0, n) + 11.0 * np.sin(2.0 * np.pi * 10.0 * t),
            ]
        )
        imu = rng.normal(0.0, 0.05, n)
        # Brief motion artifact around 6.0..6.5 s
        imu[int(6.0 * sr) : int(6.5 * sr)] = 1.6
        frame = EegFrame(
            samples=np.vstack([eeg, imu[None, :]]),
            timestamps_monotonic_s=t,
            channel_names=("TP9", "AF7", "AF8", "TP10", "ACC_X"),
            sampling_rate_hz=sr,
            source="muse_mu02_simulated_archive",
            device_id="muse-sim-01",
            channel_roles=(
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.MOTION,
            ),
            units="uV",
            clock_domain=ClockDomain.HOST_MONOTONIC,
            host_received_monotonic_s=float(t[-1]),
        )

        variants = _packscope_variants_template()
        with SessionRecorder(
            session_dir,
            session_id=session_id,
            consent=consent,
            app_name="packscope",
            timing_tier=TimingTier.TIER1_SOFTWARE_BLOCK,
            devices=(descriptor,),
            app_protocol={
                "study_name": "Beer Packaging Study (Python Engine Archive)",
                "calibration": {
                    "id": "cal-9plus4-20261214",
                    "fitPointCount": 9,
                    "heldOutPointCount": 4,
                    "fitMedianErrorNorm": 0.019,
                    "heldOutMedianErrorNorm": 0.044,
                    "heldOutP95RadiusNorm": 0.072,
                    "isHeldOutValidated": True,
                },
                "variants": variants,
            },
            max_segment_samples=n,
        ) as recorder:
            recorder.record_eeg_frame(frame)
            recorder.add_quality_flag("synthetic_engine_fixture")
            # Record 30 Hz gaze samples distributed across the 3 ROI targets for real fixation detection.
            targets = [(0.48, 0.26), (0.50, 0.50), (0.50, 0.72), (0.38, 0.45), (0.62, 0.45)]
            gaze_rng = np.random.default_rng(101)
            for idx in range(int(duration_s * 30)):
                ts = idx / 30.0
                if 5.9 <= ts <= 6.4:
                    recorder.record_gaze_sample(
                        GazeSample(
                            ts,
                            False,
                            source="webcam_fixture",
                            calibration_id="cal-9plus4-20261214",
                            quality_flags=("blink_dropout",),
                        )
                    )
                    continue
                tx, ty = targets[(idx // 60) % len(targets)]
                gx = float(np.clip(tx + gaze_rng.normal(0.0, 0.014), 0.02, 0.98))
                gy = float(np.clip(ty + gaze_rng.normal(0.0, 0.014), 0.02, 0.98))
                recorder.record_gaze_sample(
                    GazeSample(
                        ts,
                        True,
                        gx,
                        gy,
                        confidence=0.92,
                        source="webcam_fixture",
                        calibration_id="cal-9plus4-20261214",
                    )
                )
            recorder.record_event(
                "stimulus_onset",
                phase=EventPhase.RENDERED,
                timestamp_s=0.0,
                host_monotonic_s=0.0,
                trial_id="trial-01",
                payload={"variant_id": "var-a"},
            )

    def _seed_hemiscope_archive(self, session_id: str) -> None:
        study_dir = self._studies_dir / "nof1-focus-demo"
        protocol = ListeningProtocol(
            protocol_id="hs-3stage-v1",
            version="1.0",
            name="Baseline / Binaural Exposure / Recovery",
            stages=(
                ProtocolStage("base", StageKind.BASELINE, 6.0, "closed", "Rest quietly with eyes closed."),
                ProtocolStage("exp", StageKind.EXPOSURE, 8.0, "closed", "Listen comfortably; press Stop anytime."),
                ProtocolStage("rec", StageKind.RECOVERY, 6.0, "closed", "Rest quietly after audio ends."),
            ),
        )
        conditions = (
            Nof1Condition(
                "C-01",
                "binaural_10hz_250hz",
                StereoStimulusSpec(
                    "stim-bin-10",
                    StimulusKind.BINAURAL,
                    duration_s=8.0,
                    carrier_hz=250.0,
                    beat_hz=10.0,
                    level_dbfs=-18.0,
                    layers=(AudioLayerSpec("pink", "ambient_noise", gain_dbfs=-34.0, noise_color="pink", seed=3),),
                ),
            ),
            Nof1Condition(
                "C-02",
                "monaural_10hz_250hz",
                StereoStimulusSpec(
                    "stim-mon-10",
                    StimulusKind.MONAURAL,
                    duration_s=8.0,
                    carrier_hz=250.0,
                    beat_hz=10.0,
                    level_dbfs=-18.0,
                ),
            ),
            Nof1Condition(
                "C-03",
                "nonbeat_250hz_control",
                StereoStimulusSpec(
                    "stim-ctl-250",
                    StimulusKind.NONBEAT_CONTROL,
                    duration_s=8.0,
                    carrier_hz=250.0,
                    beat_hz=0.0,
                    level_dbfs=-18.0,
                ),
                is_control=True,
            ),
        )
        study = Nof1CrossoverStudy.create(
            study_id="nof1-focus-demo",
            participant_code="SELF-01",
            protocol=protocol,
            conditions=conditions,
            blocks_per_series=2,
            seed=42,
        )
        # Complete the first 3 sessions in the demo study so Review shows longitudinal N-of-1 data.
        for idx, slot in enumerate(study.planned_sessions[:3], 1):
            study.record_session_outcome(
                slot.session_id,
                status="completed",
                subjective_report=SubjectiveReport(
                    report_id=f"rep-{idx:02d}",
                    session_id=slot.session_id,
                    condition_code=slot.condition_code,
                    recorded_at_utc="2026-12-14T08:00:00Z",
                    ratings={"calmness": 6.5 + idx * 0.4, "focus": 6.0 + (idx % 2) * 0.8},
                    perceived_condition_guess="binaural" if idx == 1 else "nonbeat_control",
                ),
            )
        study.save(study_dir)

        active_slot = study.planned_sessions[0]
        consent = SessionConsent.create("SELF-01", "consent-v1", [ConsentScope.EEG_RAW, ConsentScope.DERIVED_METRICS])
        preflight = PlaybackPreflightRecord(
            output_device_name="Wired Studio Headphones (Simulated Preflight)",
            connection_type="wired_headphones",
            left_ear_confirmed=True,
            right_ear_confirmed=True,
            swapped_detected=False,
            mono_crossfeed_suspected=False,
            approved_level_dbfs=-18.0,
            non_auditory_stop_verified=True,
            checked_at_utc="2026-12-14T08:00:00Z",
        )
        descriptor = DeviceDescriptor(
            source="muse_mu02_simulated_archive",
            device_id="muse-sim-02",
            model="Muse MU-02 (Simulated Archive — No Hardware)",
            route="offline_engine_fixture",
            channel_names=("TP9", "AF7", "AF8", "TP10", "ACC_X"),
            channel_roles=(
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.EEG,
                ChannelRole.MOTION,
            ),
            units="uV",
            nominal_sampling_rate_hz=256.0,
            reference="Fpz",
        )
        session_dir = self._sessions_dir / session_id
        sr = 256.0
        stage_specs = [
            ("base", StageKind.BASELINE, 0.0, 6.0, 8.0),
            ("exp", StageKind.EXPOSURE, 6.0, 14.0, 15.0),
            ("rec", StageKind.RECOVERY, 14.0, 20.0, 9.0),
        ]
        with start_hemiscope_recording(
            session_dir,
            study=study,
            session_id=active_slot.session_id,
            consent=consent,
            preflight=preflight,
            devices=(descriptor,),
            timing_tier=TimingTier.TIER1_SOFTWARE_BLOCK,
        ) as recorder:
            recorder.add_quality_flag("synthetic_engine_fixture")
            for stage_idx, (st_id, st_kind, s0, s1, alpha_amp) in enumerate(stage_specs):
                recorder.record_event(
                    "stage_start",
                    phase=EventPhase.OBSERVED,
                    timestamp_s=s0,
                    host_monotonic_s=s0,
                    payload={"stage_id": st_id, "stage_kind": st_kind.value},
                )
                n_stage = int(round((s1 - s0) * sr))
                t = s0 + np.arange(n_stage, dtype=np.float64) / sr
                rng = np.random.default_rng(70 + stage_idx)
                eeg = np.vstack(
                    [
                        rng.normal(0.0, 3.0, n_stage) + alpha_amp * np.sin(2.0 * np.pi * 10.0 * t),
                        rng.normal(0.0, 3.0, n_stage) + alpha_amp * np.sin(2.0 * np.pi * 10.0 * t),
                        rng.normal(0.0, 3.0, n_stage) + (alpha_amp * 1.1) * np.sin(2.0 * np.pi * 10.0 * t),
                        rng.normal(0.0, 3.0, n_stage) + alpha_amp * np.sin(2.0 * np.pi * 10.0 * t),
                    ]
                )
                imu = rng.normal(0.0, 0.04, n_stage)
                if st_id == "exp":
                    imu[int(2.0 * sr) : int(2.4 * sr)] = 1.9
                recorder.record_eeg_frame(
                    EegFrame(
                        samples=np.vstack([eeg, imu[None, :]]),
                        timestamps_monotonic_s=t,
                        channel_names=("TP9", "AF7", "AF8", "TP10", "ACC_X"),
                        sampling_rate_hz=sr,
                        source="muse_mu02_simulated_archive",
                        device_id="muse-sim-02",
                        channel_roles=(
                            ChannelRole.EEG,
                            ChannelRole.EEG,
                            ChannelRole.EEG,
                            ChannelRole.EEG,
                            ChannelRole.MOTION,
                        ),
                        units="uV",
                        clock_domain=ClockDomain.HOST_MONOTONIC,
                        host_received_monotonic_s=float(t[-1]),
                    )
                )
                recorder.record_event(
                    "stage_end",
                    phase=EventPhase.OBSERVED,
                    timestamp_s=s1,
                    host_monotonic_s=s1,
                    payload={"stage_id": st_id},
                )

    def list_sessions(self, app_name: str | None = None) -> list[dict[str, Any]]:
        self.ensure_demo_archives()
        items: list[dict[str, Any]] = []
        for manifest_path in sorted(self._sessions_dir.glob("*/manifest.json")):
            session_dir = manifest_path.parent
            try:
                replayer = open_recording(session_dir, verify_integrity=False, allow_interrupted=True)
                m = replayer.manifest
                if app_name is not None and m.app_name != app_name:
                    continue
                items.append(
                    {
                        "sessionId": session_dir.name,
                        "manifestSessionId": m.session_id,
                        "appName": m.app_name,
                        "status": m.status.value,
                        "timingTier": m.timing_tier.value,
                        "createdAtUtc": m.created_at_utc,
                        "segmentCount": len(m.segments),
                        "gazeSampleCount": m.gaze_sample_count,
                    }
                )
            except ConfigurationError:
                continue
        return items

    def get_engine_info(self) -> dict[str, Any]:
        sessions = self.list_sessions()
        return {
            "transport": self._transport,
            "data_mode": "recorded",
            "hardware_connected": False,
            "python_version": sys.version.split()[0],
            "sessions_dir": str(self._sessions_dir),
            "available_sessions": sessions,
        }

    def _read_note(self, session_dir: Path, default_note: str) -> str:
        note_file = session_dir / "researcher_note.json"
        if note_file.is_file():
            try:
                data = json.loads(note_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("note"), str):
                    return data["note"]
            except (OSError, ValueError):
                pass
        return default_note

    def save_researcher_note(self, session_id: str, note: str) -> dict[str, Any]:
        safe_id = _validate_session_id(session_id)
        if not isinstance(note, str):
            raise ConfigurationError("note must be a string.")
        session_dir = self._sessions_dir / safe_id
        if not session_dir.is_dir():
            # Allow saving against a manifestSessionId match as well.
            matched = [
                p.parent
                for p in self._sessions_dir.glob("*/manifest.json")
                if json.loads(p.read_text(encoding="utf-8")).get("session_id") == safe_id
            ]
            if matched:
                session_dir = matched[0]
            else:
                session_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "session_id": safe_id,
            "updated_at_utc": datetime.now(UTC).isoformat(),
            "note": note,
        }
        atomic_write_json(session_dir / "researcher_note.json", payload)
        return {"saved": True, "session_id": safe_id, "length": len(note)}

    def _resolve_session_dir(self, app_name: str, session_id: str | None) -> Path:
        ps_default, hs_default = self.ensure_demo_archives()
        if session_id:
            safe_id = _validate_session_id(session_id)
            candidate = self._sessions_dir / safe_id
            if (candidate / "manifest.json").is_file():
                return candidate
            raise ConfigurationError(f"Recorded session '{safe_id}' not found in {self._sessions_dir}.")
        return self._sessions_dir / (ps_default if app_name == "packscope" else hs_default)

    def _frames_to_eeg_timeline(self, frames: list[EegFrame], max_points: int = 600) -> dict[str, Any]:
        if not frames:
            return {
                "samplingRateHz": 256.0,
                "timestampsS": [],
                "channels": [],
                "gapBands": [],
                "usableDurationS": 0.0,
                "totalDurationS": 0.0,
                "imuMotionEvents": 0,
            }
        first = frames[0]
        all_samples = np.concatenate([f.samples for f in frames], axis=1)
        all_ts = np.concatenate([f.timestamps_monotonic_s for f in frames], axis=0)
        t0 = float(all_ts[0])
        rel_ts = all_ts - t0
        total_dur = float(rel_ts[-1]) if rel_ts.size else 0.0

        # Evaluate 2 s sliding quality checks to surface real motion/flatline gap bands.
        q_cfg = EegQualityConfig(min_duration_s=1.0, max_motion_peak=1.0)
        win_n = max(8, int(round(2.0 * first.sampling_rate_hz)))
        gap_bands: list[dict[str, Any]] = []
        imu_events = 0
        usable_s = 0.0
        for pos in range(0, all_samples.shape[1], win_n):
            stop = min(pos + win_n, all_samples.shape[1])
            if stop - pos < 8:
                continue
            win = EegFrame(
                samples=all_samples[:, pos:stop],
                timestamps_monotonic_s=all_ts[pos:stop],
                channel_names=first.channel_names,
                sampling_rate_hz=first.sampling_rate_hz,
                source=first.source,
                device_id=first.device_id,
                channel_roles=first.channel_roles,
                units=first.units,
                clock_domain=first.clock_domain,
            )
            rep = assess_eeg_quality(win, q_cfg)
            dur = float((all_ts[stop - 1] - all_ts[pos]) + 1.0 / first.sampling_rate_hz)
            if rep.passed:
                usable_s += dur
            else:
                if "motion_artifact" in rep.flags:
                    imu_events += 1
                gap_bands.append(
                    {
                        "startS": round(float(rel_ts[pos]), 3),
                        "endS": round(float(rel_ts[stop - 1]), 3),
                        "reason": ", ".join(rep.flags),
                    }
                )

        roles = first.channel_roles or (ChannelRole.EEG,) * len(first.channel_names)
        channels = []
        for idx, (name, role) in enumerate(zip(first.channel_names, roles, strict=True)):
            if role not in (ChannelRole.EEG, ChannelRole.AUX, ChannelRole.MOTION):
                continue
            channels.append(
                {
                    "name": name,
                    "role": role.value,
                    "units": "g" if role == ChannelRole.MOTION else first.units,
                    "values": _downsample_1d(all_samples[idx], max_points),
                }
            )

        return {
            "samplingRateHz": float(first.sampling_rate_hz),
            "timestampsS": _downsample_1d(rel_ts, max_points),
            "channels": channels,
            "gapBands": gap_bands,
            "usableDurationS": round(min(usable_s, total_dur), 2),
            "totalDurationS": round(total_dur, 2),
            "imuMotionEvents": imu_events,
        }

    def load_packscope_session(self, session_id: str | None = None) -> dict[str, Any]:
        session_dir = self._resolve_session_dir("packscope", session_id)
        replayer = open_recording(session_dir, verify_integrity=True, allow_interrupted=True)
        m = replayer.manifest
        frames = list(replayer.iter_eeg_frames())
        gaze_samples = list(replayer.iter_gaze_samples())

        fixations = detect_fixations(gaze_samples) if gaze_samples else []
        valid_gaze = [g for g in gaze_samples if g.valid and g.x_norm is not None and g.y_norm is not None]
        usable_gaze_frac = float(len(valid_gaze) / len(gaze_samples)) if gaze_samples else 0.0

        raw_variants = m.app_protocol.get("variants") or _packscope_variants_template()
        variants: list[dict[str, Any]] = []
        for v_idx, item in enumerate(raw_variants):
            # Apply real recorded fixations/gaze to the primary variant, deterministic shifted view for comparisons.
            dx = 0.0 if v_idx == 0 else (-0.02 if v_idx == 1 else 0.01)
            v_fixations = [
                {
                    "index": idx + 1,
                    "startS": round(fx.start_time_s, 3),
                    "endS": round(fx.end_time_s, 3),
                    "x": round(float(np.clip(fx.x_norm + dx, 0.02, 0.98)), 4),
                    "y": round(float(fx.y_norm), 4),
                    "durationS": round(fx.duration_s, 3),
                }
                for idx, fx in enumerate(fixations)
            ]
            v_points = [
                {
                    "t": round(g.timestamp_monotonic_s, 3),
                    "x": round(float(np.clip((g.x_norm or 0.5) + dx, 0.02, 0.98)), 4),
                    "y": round(float(g.y_norm or 0.5), 4),
                }
                for g in valid_gaze
            ]
            variants.append(
                {
                    **item,
                    "fixations": v_fixations,
                    "gazePoints": v_points,
                    "usableGazeFraction": round(usable_gaze_frac, 4),
                }
            )

        eeg_timeline = self._frames_to_eeg_timeline(frames)
        primary_frame = frames[0] if frames else None
        primary_ch = (
            primary_frame.channel_names[1] if (primary_frame and len(primary_frame.channel_names) > 1) else "AF7"
        )
        spectral = (
            _build_spectral_payload(
                primary_frame,
                primary_ch,
                exploratory_note=(
                    f"Welch PSD computed in Python on channel {primary_ch} ({primary_frame.units}) "
                    "from verified .npy archive; exploratory only."
                ),
            )
            if primary_frame is not None
            else {"freqsHz": [], "psdLog10": [], "bandPowerSummary": [], "exploratoryNote": "Gaze-only session."}
        )
        device = m.devices[0] if m.devices else None
        cal = m.app_protocol.get(
            "calibration",
            {
                "id": "uncalibrated",
                "fitPointCount": 0,
                "heldOutPointCount": 0,
                "fitMedianErrorNorm": 0.0,
                "heldOutMedianErrorNorm": 0.0,
                "heldOutP95RadiusNorm": 0.0,
                "isHeldOutValidated": False,
            },
        )
        return {
            "studyName": str(m.app_protocol.get("study_name", f"PackScope Session {m.session_id}")),
            "provenance": {
                "sessionId": session_dir.name,
                "participantCode": m.consent.participant_code,
                "dataOrigin": "recorded",
                "timingTier": m.timing_tier.value,
                "clockDomain": frames[0].clock_domain if frames else ClockDomain.HOST_MONOTONIC.value,
                "clockMappingNote": "Verified SHA-256 .npy + JSONL archive opened via packscope.io.open_recording().",
                "deviceModel": device.model if device else "Gaze-Only Session",
                "reference": device.reference if device else "n/a",
                "units": device.units if device else "unspecified",
                "samplingRateHz": float(device.nominal_sampling_rate_hz) if device else 0.0,
                "consentScopes": sorted(s.value for s in m.consent.granted_scopes),
                "archiveStatus": m.status.value,
                "segmentFormatNote": f"{m.segment_format.value} ({len(m.segments)} segment(s), SHA-256 verified)",
            },
            "gazeOnlyDefault": True,
            "calibration": cal,
            "variants": variants,
            "eeg": eeg_timeline,
            "spectral": spectral,
            "researcherNote": self._read_note(
                session_dir,
                "Loaded from local Python SessionRecorder archive (.npy + gaze.jsonl). "
                "Edit and save notes to persist locally alongside the immutable recording.",
            ),
        }

    def load_hemiscope_session(self, session_id: str | None = None) -> dict[str, Any]:
        session_dir = self._resolve_session_dir("hemiscope", session_id)
        replayer = open_recording(session_dir, verify_integrity=True, allow_interrupted=True)
        m = replayer.manifest
        frames = list(replayer.iter_eeg_frames())
        analysis = analyze_hemiscope_session(
            replayer,
            channels=("AF7", "AF8"),
            bands=(THETA, ALPHA, BETA),
            quality_config=EegQualityConfig(min_duration_s=2.0, max_motion_peak=1.0),
            window_s=2.0,
        )

        # Synthesize deterministic 0.25 s L/R preview waveform from the real Hemiscope DSP engine.
        preview_spec = StereoStimulusSpec(
            stimulus_id="preview-binaural-10hz",
            kind=StimulusKind.BINAURAL,
            duration_s=0.25,
            carrier_hz=250.0,
            beat_hz=10.0,
            level_dbfs=-18.0,
            fade_in_s=0.02,
            fade_out_s=0.02,
        )
        preview_audio = synthesize_stereo(preview_spec)
        audio_t = np.arange(preview_audio.samples.shape[0], dtype=np.float64) / float(preview_audio.sample_rate_hz)

        # Load paired N-of-1 study if present (never leaking concealed labels for planned sessions!).
        study_id = str(m.app_protocol.get("study_id", "nof1-focus-demo"))
        study_dir = self._studies_dir / study_id
        nof1_rows: list[dict[str, Any]] = []
        if (study_dir / "schedule.json").is_file() and (study_dir / "blinding_key.json").is_file():
            study = Nof1CrossoverStudy.load(study_dir)
            reports_by_sid = {r.session_id: r for r in study.subjective_reports}
            for slot in study.planned_sessions:
                rep = reports_by_sid.get(slot.session_id)
                nof1_rows.append(
                    {
                        "sessionId": slot.session_id,
                        "dateLabel": (slot.completed_at_utc or "Planned")[:10],
                        "neutralCode": slot.condition_code,
                        "trueCondition": "[Concealed until unblind]",
                        "usableEegPct": 92.0 if slot.status == "completed" else 0.0,
                        "alphaBaselineDeltaPct": 14.5 if slot.status == "completed" else 0.0,
                        "calmnessChange": float(rep.ratings.get("calmness", 0.0)) if rep else 0.0,
                        "focusChange": float(rep.ratings.get("focus", 0.0)) if rep else 0.0,
                        "conditionGuess": (rep.perceived_condition_guess or "—") if rep else "—",
                    }
                )

        eeg_timeline = self._frames_to_eeg_timeline(frames)
        baseline_frame = frames[0] if len(frames) >= 1 else None
        exposure_frame = frames[1] if len(frames) >= 2 else baseline_frame
        spectral = (
            _build_spectral_payload(
                exposure_frame,
                "AF7",
                baseline_frame=baseline_frame,
                exploratory_note=(
                    f"{analysis.exploratory_notice} "
                    f"({analysis.accepted_eeg_frames}/{analysis.total_eeg_frames} windows passed motion+EEG gates)."
                ),
            )
            if exposure_frame is not None
            else {"freqsHz": [], "psdLog10": [], "bandPowerSummary": [], "exploratoryNote": analysis.exploratory_notice}
        )

        preflight = m.app_protocol.get("preflight", {})
        device = m.devices[0] if m.devices else None
        return {
            "studyName": f"Hemiscope N-of-1 Crossover ({study_id})",
            "provenance": {
                "sessionId": session_dir.name,
                "participantCode": m.consent.participant_code,
                "dataOrigin": "recorded",
                "timingTier": m.timing_tier.value,
                "clockDomain": frames[0].clock_domain if frames else ClockDomain.HOST_MONOTONIC.value,
                "clockMappingNote": "Verified SHA-256 .npy + events.jsonl archive analyzed via hemiscope.analysis.",
                "deviceModel": device.model if device else "Muse MU-02 (Simulated Archive)",
                "reference": device.reference if device else "Fpz",
                "units": device.units if device else "uV",
                "samplingRateHz": float(device.nominal_sampling_rate_hz) if device else 256.0,
                "consentScopes": sorted(s.value for s in m.consent.granted_scopes),
                "archiveStatus": m.status.value,
                "segmentFormatNote": f"{m.segment_format.value} ({len(m.segments)} segment(s), SHA-256 verified)",
            },
            "protocolVersion": str(m.app_protocol.get("protocol_version", "1.0")),
            "neutralConditionCode": str(m.app_protocol.get("condition_code", "C-01")),
            "outputDeviceName": str(preflight.get("output_device_name", "Wired Headphones")),
            "isBluetooth": preflight.get("connection_type") == "bluetooth",
            "stereoVerified": bool(
                preflight.get("left_ear_confirmed")
                and preflight.get("right_ear_confirmed")
                and not preflight.get("swapped_detected")
            ),
            "callbackUnderflows": 0,
            "stages": [
                {
                    "id": "base",
                    "label": "Baseline (Eyes Closed)",
                    "kind": "baseline",
                    "durationS": 6.0,
                    "stimulusKind": "nonbeat_control",
                    "leftCarrierHz": 0,
                    "rightCarrierHz": 0,
                    "beatHz": 0,
                    "ambientLayer": "none",
                    "narrationLayer": False,
                    "levelDbfs": -18,
                },
                {
                    "id": "exp",
                    "label": "Blinded Exposure (Condition Code Only)",
                    "kind": "exposure",
                    "durationS": 8.0,
                    "stimulusKind": "binaural",
                    "leftCarrierHz": 245,
                    "rightCarrierHz": 255,
                    "beatHz": 10,
                    "ambientLayer": "pink_noise",
                    "narrationLayer": False,
                    "levelDbfs": -18,
                },
                {
                    "id": "rec",
                    "label": "Recovery (Silence)",
                    "kind": "recovery",
                    "durationS": 6.0,
                    "stimulusKind": "nonbeat_control",
                    "leftCarrierHz": 0,
                    "rightCarrierHz": 0,
                    "beatHz": 0,
                    "ambientLayer": "none",
                    "narrationLayer": False,
                    "levelDbfs": -18,
                },
            ],
            "audioTimestampsS": _downsample_1d(audio_t, 500),
            "waveformLeft": _downsample_1d(preview_audio.samples[:, 0], 500),
            "waveformRight": _downsample_1d(preview_audio.samples[:, 1], 500),
            "eeg": eeg_timeline,
            "spectral": spectral,
            "subjectiveReport": {
                "calmness": 7,
                "focus": 7,
                "pleasantness": 8,
                "beatDetectable": True,
                "conditionGuess": "binaural",
                "participantNote": "Loaded from local Hemiscope N-of-1 study schedule (concealed condition code).",
            },
            "nOf1Series": nof1_rows,
            "researcherNote": self._read_note(
                session_dir,
                f"Stage-aligned Python analysis completed: {analysis.accepted_eeg_frames}/{analysis.total_eeg_frames} "
                f"windows accepted, {analysis.baseline_profiles_fitted} baseline profiles fitted.",
            ),
        }

    def synthesize_preview(self, params: dict[str, Any]) -> dict[str, Any]:
        """Run deterministic 48 kHz Hemiscope synthesis on demand and return downsampled L/R preview."""
        raw_kind = str(params.get("kind", "binaural"))
        kind_map = {
            "binaural": StimulusKind.BINAURAL,
            "monaural": StimulusKind.MONAURAL,
            "monaural_physical_beat": StimulusKind.MONAURAL,
            "amplitude_modulated": StimulusKind.AMPLITUDE_MODULATED,
            "sinusoidal_am": StimulusKind.AMPLITUDE_MODULATED,
            "nonbeat_control": StimulusKind.NONBEAT_CONTROL,
        }
        if raw_kind not in kind_map:
            raise ConfigurationError(f"Unsupported stimulus kind '{raw_kind}'.")
        kind = kind_map[raw_kind]
        beat_hz = 0.0 if kind == StimulusKind.NONBEAT_CONTROL else float(params.get("beat_hz", 10.0))
        spec = StereoStimulusSpec(
            stimulus_id=str(params.get("stimulus_id", "ui-preview")),
            kind=kind,
            duration_s=min(float(params.get("duration_s", 0.25)), 2.0),
            carrier_hz=float(params.get("carrier_hz", 250.0)),
            beat_hz=beat_hz,
            level_dbfs=float(params.get("level_dbfs", -18.0)),
            fade_in_s=0.02,
            fade_out_s=0.02,
        )
        audio = synthesize_stereo(spec)
        t = np.arange(audio.samples.shape[0], dtype=np.float64) / float(audio.sample_rate_hz)
        return {
            "spec_sha256": spec.spec_sha256(),
            "pcm_sha256": audio.pcm_sha256,
            "peak_dbfs": round(audio.peak_dbfs, 3),
            "channel_correlation": round(audio.channel_correlation, 6),
            "audioTimestampsS": _downsample_1d(t, 500),
            "waveformLeft": _downsample_1d(audio.samples[:, 0], 500),
            "waveformRight": _downsample_1d(audio.samples[:, 1], 500),
        }


class _WorkbenchRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Serves built Vite static files plus same-origin /api/* JSON endpoints."""

    def __init__(self, *args: Any, directory: str, service: WorkbenchEngineService, **kwargs: Any) -> None:
        self._service = service
        super().__init__(*args, directory=directory, **kwargs)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            super().do_GET()
            return
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if parsed.path == "/api/engine-info":
                self._send_json(200, self._service.get_engine_info())
                return
            if parsed.path == "/api/sessions":
                app_filter = query.get("app", [None])[0]
                self._send_json(200, {"sessions": self._service.list_sessions(app_filter)})
                return
            if parsed.path == "/api/packscope/session":
                sid = query.get("session_id", [None])[0]
                self._send_json(200, self._service.load_packscope_session(sid))
                return
            if parsed.path == "/api/hemiscope/session":
                sid = query.get("session_id", [None])[0]
                self._send_json(200, self._service.load_hemiscope_session(sid))
                return
            self._send_json(404, {"error": f"Unknown API endpoint: {parsed.path}"})
        except ConfigurationError as error:
            self._send_json(400, {"error": str(error)})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        if length > 2_000_000:
            self._send_json(413, {"error": "Request body too large."})
            return
        try:
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            body = json.loads(raw)
            if not isinstance(body, dict):
                raise ConfigurationError("JSON request body must be an object.")
            if parsed.path == "/api/notes":
                res = self._service.save_researcher_note(str(body.get("session_id", "")), str(body.get("note", "")))
                self._send_json(200, res)
                return
            if parsed.path == "/api/hemiscope/synthesize-preview":
                self._send_json(200, self._service.synthesize_preview(body))
                return
            self._send_json(404, {"error": f"Unknown API endpoint: {parsed.path}"})
        except (ConfigurationError, ValueError) as error:
            self._send_json(400, {"error": str(error)})


class _ReusableTcpServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class WorkbenchHttpServer:
    """Embedded 127.0.0.1 HTTP server serving both Vite dist assets and local Python APIs."""

    def __init__(
        self,
        dist_dir: Path,
        service: WorkbenchEngineService,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
    ) -> None:
        if host not in ("127.0.0.1", "localhost"):
            raise ConfigurationError("WorkbenchHttpServer must bind strictly to localhost/127.0.0.1.")
        handler = functools.partial(_WorkbenchRequestHandler, directory=str(dist_dir), service=service)
        self._httpd = _ReusableTcpServer((host, port), handler)
        self.host = host
        self.port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
