# SPDX-License-Identifier: Apache-2.0
"""PR 4 regression tests for crash-recoverable recording, timing-tier guards, and replay."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from packscope.errors import ConfigurationError
from packscope.io import (
    DeviceDescriptor,
    EventPhase,
    PhysicalTimingQualification,
    RecordingManifest,
    RecordingStatus,
    SegmentFormat,
    SessionRecorder,
    TimingTier,
    open_recording,
    recover_recording,
)
from packscope.models import ChannelRole, ClockDomain, ClockSyncObservation, GazeSample
from packscope.pipeline.runner import SessionRunner
from packscope.privacy import ConsentScope, SessionConsent
from packscope.reporting.roi import NormalizedRect, RegionOfInterest
from packscope.testing.synthetic import generate_eeg_frames, generate_gaze_samples


def _full_consent() -> SessionConsent:
    return SessionConsent.create(
        "P014",
        "consent-v2",
        [ConsentScope.EEG_RAW, ConsentScope.GAZE_COORDINATES, ConsentScope.DERIVED_METRICS],
    )


def _muse_descriptor() -> DeviceDescriptor:
    return DeviceDescriptor(
        source="muse_mu02",
        device_id="muse-01",
        model="MU-02",
        route="native_ble",
        channel_names=("TP9", "AF7", "AF8", "TP10"),
        channel_roles=(ChannelRole.EEG,) * 4,
        units="uV",
        nominal_sampling_rate_hz=256.0,
        reference="Fpz",
    )


def test_full_recording_replay_is_bit_exact_and_deterministic(tmp_path: Path) -> None:
    session_dir = tmp_path / "session_packscope_01"
    consent = _full_consent()
    frame1 = next(generate_eeg_frames(duration_s=2.0, sampling_rate_hz=256.0, seed=7))
    raw_ts_1 = frame1.timestamps_monotonic_s + 1_700_000_000.0
    frame1 = replace(
        frame1,
        units="uV",
        clock_domain=ClockDomain.BRAINFLOW_WALL_MAPPED,
        raw_timestamps_s=raw_ts_1,
        host_received_monotonic_s=10.5,
    )
    # Second contiguous frame directly after frame1
    step = 1.0 / 256.0
    ts2 = frame1.end_time_s + step + np.arange(frame1.samples.shape[1], dtype=np.float64) * step
    frame2 = replace(
        frame1,
        samples=frame1.samples * 1.15,
        timestamps_monotonic_s=ts2,
        raw_timestamps_s=ts2 + 1_700_000_000.0,
        host_received_monotonic_s=12.5,
    )
    gaze = list(generate_gaze_samples(duration_s=4.0))
    rois = (RegionOfInterest("brand", "Brand Logo", NormalizedRect(0.2, 0.2, 0.6, 0.6), "can-a", "v1"),)

    obs = ClockSyncObservation(
        source_clock="brainflow_wallclock",
        target_clock=ClockDomain.HOST_MONOTONIC,
        observed_at_monotonic_s=10.5,
        offset_s=-1_699_999_990.0,
        method="read_wall_monotonic_sample",
        residual_s=0.0004,
    )

    with SessionRecorder(
        session_dir,
        session_id="ps-001",
        consent=consent,
        app_name="packscope",
        devices=(_muse_descriptor(),),
        app_protocol={"study": "pilsner-shelf", "variant_order": ["A", "B"]},
        max_segment_samples=frame1.samples.shape[1],
    ) as recorder:
        seg1 = recorder.record_eeg_frame(frame1)
        seg2 = recorder.record_eeg_frame(frame2)
        assert seg1 is not None and seg1.close_reason == "chunk_limit"
        assert seg2 is not None and seg2.close_reason == "chunk_limit"

        for sample in gaze:
            recorder.record_gaze_sample(sample)

        recorder.record_event(
            "stimulus_onset",
            phase=EventPhase.RENDERED,
            timestamp_s=0.0,
            host_monotonic_s=0.0,
            trial_id="trial-01",
            payload={"variant": "A", "opacity": 1.0},
        )
        recorder.record_clock_observation(obs)
        recorder.add_quality_flag("dry_electrode_exploratory")

        report_file = session_dir / "summary.txt"
        report_file.write_text("exploratory summary\n", encoding="utf-8")
        recorder.register_derivative("summary.txt", kind="text_summary", notes="offline check")

    replayer = open_recording(session_dir)
    manifest = replayer.manifest
    assert manifest.status == RecordingStatus.FINALIZED
    assert manifest.segment_format == SegmentFormat.NPY_CHUNKED
    assert manifest.timing_tier == TimingTier.TIER1_SOFTWARE_BLOCK
    assert manifest.event_count == 2
    assert manifest.clock_observation_count == 1
    assert manifest.gaze_sample_count == len(gaze)
    assert manifest.app_protocol == {"study": "pilsner-shelf", "variant_order": ["A", "B"]}
    assert manifest.quality_flags == ("dry_electrode_exploratory",)
    assert len(manifest.derivatives) == 1
    assert len(manifest.segments) == 2

    replayed_frames = list(replayer.iter_eeg_frames())
    assert len(replayed_frames) == 2
    np.testing.assert_array_equal(replayed_frames[0].samples, frame1.samples)
    np.testing.assert_array_equal(replayed_frames[0].timestamps_monotonic_s, frame1.timestamps_monotonic_s)
    assert replayed_frames[0].raw_timestamps_s is not None
    np.testing.assert_array_equal(replayed_frames[0].raw_timestamps_s, raw_ts_1)
    assert not replayed_frames[0].samples.flags.writeable
    np.testing.assert_array_equal(replayed_frames[1].samples, frame2.samples)

    replayed_gaze = list(replayer.iter_gaze_samples())
    assert replayed_gaze == gaze

    events = list(replayer.iter_events())
    assert len(events) == 2
    assert events[0].event_type == "stimulus_onset"
    assert events[0].phase == EventPhase.RENDERED
    assert events[0].trial_id == "trial-01"
    assert events[0].payload == {"variant": "A", "opacity": 1.0}

    clock_obs = list(replayer.iter_clock_observations())
    assert clock_obs == [obs]

    # Deterministic SessionRunner replay produces identical analysis outputs.
    runner = SessionRunner()
    direct_summary = runner.run([frame1, frame2], gaze, rois)
    replay_summary = runner.run(replayed_frames, replayed_gaze, rois)
    assert replay_summary.eeg_frame_count == direct_summary.eeg_frame_count
    assert replay_summary.gaze_sample_count == direct_summary.gaze_sample_count
    assert replay_summary.faa_metrics == direct_summary.faa_metrics
    assert replay_summary.psd_metrics == direct_summary.psd_metrics
    assert replay_summary.gaze_exposure == direct_summary.gaze_exposure


def test_segment_splitting_on_gap_and_config_change_and_overlap_rejection(tmp_path: Path) -> None:
    session_dir = tmp_path / "session_splits"
    frame = replace(next(generate_eeg_frames(duration_s=1.0, sampling_rate_hz=256.0)), units="uV")
    # Frame after a 2-second gap -> triggers close_reason="gap"
    gap_ts = frame.timestamps_monotonic_s + 3.0
    gap_frame = replace(frame, timestamps_monotonic_s=gap_ts)
    # Frame with different quality flag immediately after gap_frame -> triggers close_reason="config_change"
    step = 1.0 / 256.0
    next_ts = gap_frame.end_time_s + step + np.arange(frame.samples.shape[1], dtype=np.float64) * step
    flagged_frame = replace(frame, timestamps_monotonic_s=next_ts, quality_flags=("motion_spike",))

    recorder = SessionRecorder(
        session_dir,
        session_id="hs-001",
        consent=_full_consent(),
        app_name="hemiscope",
        max_segment_samples=10_000,
        max_gap_s=0.25,
    )
    assert recorder.record_eeg_frame(frame) is None
    seg_gap = recorder.record_eeg_frame(gap_frame)
    assert seg_gap is not None and seg_gap.close_reason == "gap"

    seg_cfg = recorder.record_eeg_frame(flagged_frame)
    assert seg_cfg is not None and seg_cfg.close_reason == "config_change"

    # Overlapping frame in the same stream is rejected cleanly.
    with pytest.raises(ConfigurationError, match="non-overlapping"):
        recorder.record_eeg_frame(gap_frame)

    manifest = recorder.finalize()
    assert [s.close_reason for s in manifest.segments] == ["gap", "config_change", "finalized"]


def test_consent_enforcement_and_gaze_only_recording(tmp_path: Path) -> None:
    gaze_only = SessionConsent.create("P02", "v1", [ConsentScope.GAZE_COORDINATES])
    eeg_only = SessionConsent.create("P03", "v1", [ConsentScope.EEG_RAW])
    frame = next(generate_eeg_frames(duration_s=1.0))
    sample = GazeSample(0.25, True, 0.4, 0.6, calibration_id="cal-9pt")

    # Gaze-only session blocks EEG recording before touching segments/
    dir_gaze = tmp_path / "gaze_only"
    with SessionRecorder(dir_gaze, session_id="gaze-01", consent=gaze_only) as rec:
        with pytest.raises(ConfigurationError, match="eeg_raw"):
            rec.record_eeg_frame(frame)
        rec.record_gaze_sample(sample)
    replayer = open_recording(dir_gaze)
    assert replayer.manifest.segments == ()
    assert list(replayer.iter_gaze_samples()) == [sample]

    # EEG-only session blocks gaze recording before creating gaze.jsonl
    dir_eeg = tmp_path / "eeg_only"
    with SessionRecorder(dir_eeg, session_id="eeg-01", consent=eeg_only) as rec:
        with pytest.raises(ConfigurationError, match="gaze_coordinates"):
            rec.record_gaze_sample(sample)
        rec.record_eeg_frame(frame)
    assert not (dir_eeg / "gaze.jsonl").exists()


def test_tier1_vs_tier2_timing_qualification_guardrails(tmp_path: Path) -> None:
    consent = _full_consent()
    qual = PhysicalTimingQualification(
        probe_method="audio_electrical_loopback",
        route_description="USB-DAC-48kHz-wired-headphones",
        measured_at_utc="2026-12-11T10:00:00Z",
        mean_bias_ms=11.4,
        jitter_sd_ms=0.6,
        p95_abs_error_ms=1.2,
        p99_abs_error_ms=1.8,
    )

    # Tier 2 without physical qualification is rejected.
    with pytest.raises(ConfigurationError, match="PhysicalTimingQualification"):
        SessionRecorder(
            tmp_path / "bad_tier2",
            session_id="t2-missing",
            consent=consent,
            timing_tier=TimingTier.TIER2_HARDWARE_VERIFIED,
        )

    # Tier 1 with attached Tier 2 qualification is rejected.
    with pytest.raises(ConfigurationError, match="Tier 1"):
        SessionRecorder(
            tmp_path / "bad_tier1",
            session_id="t1-extra",
            consent=consent,
            timing_tier=TimingTier.TIER1_SOFTWARE_BLOCK,
            timing_qualification=qual,
        )

    # Tier 1 recording refuses Tier 2 endpoint guard on replay.
    tier1_dir = tmp_path / "tier1_ok"
    with SessionRecorder(tier1_dir, session_id="t1-01", consent=consent):
        pass
    t1_replay = open_recording(tier1_dir)
    t1_replay.require_timing_tier(TimingTier.TIER1_SOFTWARE_BLOCK)
    with pytest.raises(ConfigurationError, match="Tier 2"):
        t1_replay.require_timing_tier(TimingTier.TIER2_HARDWARE_VERIFIED)

    # Tier 2 recording with qualification satisfies Tier 2 guard and round-trips cleanly.
    tier2_dir = tmp_path / "tier2_ok"
    with SessionRecorder(
        tier2_dir,
        session_id="t2-01",
        consent=consent,
        app_name="hemiscope",
        timing_tier=TimingTier.TIER2_HARDWARE_VERIFIED,
        timing_qualification=qual,
    ):
        pass
    t2_replay = open_recording(tier2_dir)
    t2_replay.require_timing_tier(TimingTier.TIER2_HARDWARE_VERIFIED)
    assert t2_replay.manifest.timing_qualification == qual


def test_crash_recovery_truncation_tamper_and_disk_full_safety(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    consent = _full_consent()
    frame = next(generate_eeg_frames(duration_s=1.0, sampling_rate_hz=256.0))

    # 1. Context-manager exception marks INTERRUPTED, never FINALIZED.
    interrupted_dir = tmp_path / "interrupted_session"
    with pytest.raises(RuntimeError, match="simulated crash"):
        with SessionRecorder(interrupted_dir, session_id="int-01", consent=consent) as rec:
            rec.record_eeg_frame(frame)
            raise RuntimeError("simulated crash")

    with pytest.raises(ConfigurationError, match="interrupted"):
        open_recording(interrupted_dir)
    partial = open_recording(interrupted_dir, allow_interrupted=True)
    assert partial.manifest.status == RecordingStatus.INTERRUPTED
    assert "simulated crash" in (partial.manifest.interruption_reason or "")
    assert len(list(partial.iter_eeg_frames())) == 1

    # 2. Abrupt crash (unclosed RECORDING + orphaned .tmp + truncated trailing JSONL lines)
    crashed_dir = tmp_path / "crashed_session"
    rec = SessionRecorder(crashed_dir, session_id="crash-01", consent=consent, max_segment_samples=256)
    rec.record_eeg_frame(frame)  # Committed segment 1
    rec.record_gaze_sample(GazeSample(0.1, True, 0.5, 0.5, calibration_id="c1"))
    rec.record_event("block_start", timestamp_s=0.0, host_monotonic_s=0.0)
    # Simulate abrupt kill without finalize(): close raw handles and inject partial writes + leftover .tmp
    rec._close_handles()
    (crashed_dir / "segments" / "partial.tmp").write_bytes(b"half-written")
    with (crashed_dir / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"event_id": "evt_000002", "broken": ')
    with (crashed_dir / "gaze.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"timestamp_monotonic_s": 0.2, "valid": tru')

    report = recover_recording(crashed_dir, clean_temp_files=True)
    assert not report.is_clean
    assert report.original_status == RecordingStatus.RECORDING
    assert report.valid_segment_ids == ("eeg_000001",)
    assert report.corrupted_segments == {}
    assert report.orphaned_temp_files == ("segments/partial.tmp",)
    assert not (crashed_dir / "segments" / "partial.tmp").exists()
    assert report.valid_event_lines == 1 and report.truncated_event_lines == 1
    assert report.valid_gaze_lines == 1 and report.truncated_gaze_lines == 1
    # Recovery must NEVER auto-finalize a crashed recording.
    raw_manifest = json.loads((crashed_dir / "manifest.json").read_text(encoding="utf-8"))
    assert raw_manifest["status"] == RecordingStatus.RECORDING.value

    # 3. Tampered / truncated .npy segment is detected both by SHA-256 and by .npy header without SHA-256.
    tamper_dir = tmp_path / "tamper_session"
    with SessionRecorder(tamper_dir, session_id="tamper-01", consent=consent) as r_ok:
        r_ok.record_eeg_frame(frame)
    seg_path = tamper_dir / "segments" / "eeg_000001.samples.npy"
    # Truncate by 1 full sample across all channels (channels * 8 bytes)
    raw_bytes = seg_path.read_bytes()
    seg_path.write_bytes(raw_bytes[: -(frame.samples.shape[0] * 8)])

    with pytest.raises(ConfigurationError, match="SHA-256"):
        open_recording(tamper_dir, verify_integrity=True)
    # Even with verify_integrity=False, .npy self-describing header catches full-sample truncation!
    replayer_no_sha = open_recording(tamper_dir, verify_integrity=False)
    with pytest.raises(ConfigurationError, match="Corrupted or unreadable .npy"):
        list(replayer_no_sha.iter_eeg_frames())
    tamper_report = recover_recording(tamper_dir)
    assert "eeg_000001" in tamper_report.corrupted_segments

    # 4. Simulated disk-full / os.replace failure cleans .tmp and preserves prior manifest.
    disk_dir = tmp_path / "disk_full"
    r_disk = SessionRecorder(disk_dir, session_id="disk-01", consent=consent, max_segment_samples=10_000)
    r_disk.record_eeg_frame(frame)
    manifest_before = (disk_dir / "manifest.json").read_text(encoding="utf-8")

    def fail_replace(*args: object) -> None:
        raise OSError("No space left on device")

    monkeypatch.setattr("packscope.io.recording.os.replace", fail_replace)
    with pytest.raises(OSError, match="No space left"):
        r_disk.flush_eeg_segment()
    assert (disk_dir / "manifest.json").read_text(encoding="utf-8") == manifest_before
    assert list((disk_dir / "segments").glob("*.tmp")) == []
    monkeypatch.undo()
    r_disk.abort("disk_full")


def test_archive_guards_against_overwrite_and_path_traversal(tmp_path: Path) -> None:
    consent = _full_consent()
    session_dir = tmp_path / "immutable_archive"
    with SessionRecorder(session_dir, session_id="arch-01", consent=consent) as rec:
        # Path traversal in register_derivative is rejected.
        outside = tmp_path / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        with pytest.raises(ConfigurationError, match="escapes"):
            rec.register_derivative("../outside.txt", kind="escape")

    # Refusing to overwrite an existing recording directory.
    with pytest.raises(ConfigurationError, match="existing recording manifest"):
        SessionRecorder(session_dir, session_id="arch-02", consent=consent)

    # Path traversal injected directly into manifest.json is rejected on open.
    manifest_path = session_dir / "manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["events_file"] = "../outside.txt"
    data["events_sha256"] = None
    manifest_path.write_text(json.dumps(data), encoding="utf-8")
    replayer = open_recording(session_dir, verify_integrity=False)
    with pytest.raises(ConfigurationError, match="escapes"):
        list(replayer.iter_events())

    # NaN in app_protocol is rejected.
    with pytest.raises(ConfigurationError, match="finite"):
        RecordingManifest(
            session_id="nan-01",
            app_name="hemiscope",
            software_version="0.1.0",
            created_at_utc="2026-12-11T10:00:00Z",
            consent=consent,
            status=RecordingStatus.RECORDING,
            timing_tier=TimingTier.TIER1_SOFTWARE_BLOCK,
            app_protocol={"bad": math.nan},
        )
