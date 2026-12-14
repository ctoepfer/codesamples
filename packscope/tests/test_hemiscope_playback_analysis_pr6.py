# SPDX-License-Identifier: Apache-2.0
"""PR 6 regression tests for motion-assisted quality, safe playback, and stage-aligned analysis."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from hemiscope import (
    DryRunAudioBackend,
    PlaybackPreflightRecord,
    PlaybackSafetyConfig,
    SafeAudioPlayer,
    StageKind,
    StereoStimulusSpec,
    StimulusKind,
    analyze_hemiscope_session,
    synthesize_stereo,
)
from packscope.analysis import ALPHA, BETA, THETA, EegQualityConfig, assess_eeg_quality, is_frame_stale
from packscope.errors import ConfigurationError
from packscope.io import EventPhase, SessionRecorder, TimingTier, open_recording
from packscope.models import ChannelRole, ClockDomain, EegFrame
from packscope.privacy import ConsentScope, SessionConsent


def _preflight(
    *,
    connection_type: str = "wired_headphones",
    approved_level_dbfs: float = -18.0,
    non_auditory_stop_verified: bool = True,
    bluetooth_warning_acknowledged: bool = False,
    swapped: bool = False,
) -> PlaybackPreflightRecord:
    return PlaybackPreflightRecord(
        output_device_name="Test DAC",
        connection_type=connection_type,  # type: ignore[arg-type]
        left_ear_confirmed=True,
        right_ear_confirmed=True,
        swapped_detected=swapped,
        mono_crossfeed_suspected=False,
        approved_level_dbfs=approved_level_dbfs,
        non_auditory_stop_verified=non_auditory_stop_verified,
        checked_at_utc="2026-12-13T20:00:00Z",
        bluetooth_warning_acknowledged=bluetooth_warning_acknowledged,
    )


def _muse_with_imu_frame(
    *,
    start_s: float,
    duration_s: float,
    alpha_amp: float,
    motion_spike: float = 0.0,
    seed: int = 0,
    clock_domain: ClockDomain = ClockDomain.HOST_MONOTONIC,
) -> EegFrame:
    sr = 256.0
    n = int(round(duration_s * sr))
    t = start_s + np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)
    base_noise = rng.normal(0.0, 2.0, size=(4, n))
    alpha_wave = alpha_amp * np.sin(2.0 * np.pi * 10.0 * t)
    theta_wave = 3.0 * np.sin(2.0 * np.pi * 6.0 * t)
    eeg = base_noise + alpha_wave[None, :] + theta_wave[None, :]
    imu = np.zeros(n, dtype=np.float64)
    if motion_spike > 0.0:
        imu[n // 3 : n // 3 + 40] = motion_spike
    samples = np.vstack([eeg, imu[None, :]])
    return EegFrame(
        samples=samples,
        timestamps_monotonic_s=t,
        channel_names=("TP9", "AF7", "AF8", "TP10", "ACC_X"),
        sampling_rate_hz=sr,
        source="muse_mu02",
        device_id="muse-test",
        channel_roles=(
            ChannelRole.EEG,
            ChannelRole.EEG,
            ChannelRole.EEG,
            ChannelRole.EEG,
            ChannelRole.MOTION,
        ),
        units="uV",
        clock_domain=clock_domain,
        host_received_monotonic_s=float(t[-1]),
    )


# ===========================================================================
# R06: Per-channel quality masks, motion-assisted artifact gating, freshness
# ===========================================================================


def test_per_channel_flags_motion_artifact_gating_and_freshness() -> None:
    clean = _muse_with_imu_frame(start_s=0.0, duration_s=2.0, alpha_amp=5.0, motion_spike=0.0, seed=1)
    # Flatline ACC_X (MOTION role) must NOT trigger flatline_channel when motion thresholds are off.
    rep_clean = assess_eeg_quality(clean, EegQualityConfig(min_duration_s=2.0))
    assert rep_clean.passed is True
    assert rep_clean.per_channel_flags == {}

    # Flatlining one EEG channel isolates that channel in per_channel_flags.
    flat_samples = clean.samples.copy()
    flat_samples[1, :] = 0.0  # AF7 flatlined
    flat_frame = replace(clean, samples=flat_samples)
    rep_flat = assess_eeg_quality(flat_frame)
    assert not rep_flat.passed
    assert "flatline_channel" in rep_flat.flags
    assert rep_flat.per_channel_flags == {"AF7": ("flatline_channel",)}

    # Motion spike on ACC_X triggers motion_artifact only when motion threshold is configured.
    jerky = _muse_with_imu_frame(start_s=2.0, duration_s=2.0, alpha_amp=5.0, motion_spike=1.8, seed=2)
    assert assess_eeg_quality(jerky).passed is True
    motion_cfg = EegQualityConfig(min_duration_s=2.0, max_motion_peak=0.8)
    rep_motion = assess_eeg_quality(jerky, motion_cfg)
    assert not rep_motion.passed
    assert "motion_artifact" in rep_motion.flags
    assert rep_motion.per_channel_flags == {"ACC_X": ("motion_artifact",)}

    # Freshness check catches stale frames.
    assert is_frame_stale(clean, now_monotonic_s=2.2, max_age_s=0.5) is False
    assert is_frame_stale(clean, now_monotonic_s=4.0, max_age_s=0.5) is True
    with pytest.raises(ValueError):
        is_frame_stale(clean, now_monotonic_s=3.0, max_age_s=-1.0)


# ===========================================================================
# R13: Safe open-loop playback controller, preflight, stop override & audit
# ===========================================================================


def test_safe_audio_player_preflight_level_cap_and_underrun_audit(tmp_path: Path) -> None:
    bin_audio = synthesize_stereo(
        StereoStimulusSpec(
            stimulus_id="bin-10",
            kind=StimulusKind.BINAURAL,
            duration_s=0.1,
            carrier_hz=250.0,
            beat_hz=10.0,
            level_dbfs=-18.0,
            fade_in_s=0.01,
            fade_out_s=0.01,
        )
    )
    player = SafeAudioPlayer(DryRunAudioBackend(simulated_underrun_blocks={1}))

    # Blocks unverified stop, unacknowledged Bluetooth, binaural over speakers, and exceeding approved level.
    with pytest.raises(ConfigurationError, match="non-auditory stop"):
        player.play(bin_audio, preflight=_preflight(non_auditory_stop_verified=False))
    with pytest.raises(ConfigurationError, match="Bluetooth"):
        player.play(bin_audio, preflight=_preflight(connection_type="bluetooth", bluetooth_warning_acknowledged=False))
    with pytest.raises(ConfigurationError, match="Binaural playback blocked"):
        player.play(bin_audio, preflight=_preflight(connection_type="speakers"))
    with pytest.raises(ConfigurationError, match="approved"):
        player.play(bin_audio, preflight=_preflight(approved_level_dbfs=-24.0))

    # Cleared playback records planned/requested/rendered/observed events and flags underrun.
    consent = SessionConsent.create("P10", "v1", [ConsentScope.EEG_RAW, ConsentScope.DERIVED_METRICS])
    rec_dir = tmp_path / "playback_rec"
    with SessionRecorder(rec_dir, session_id="pb-01", consent=consent, app_name="hemiscope") as recorder:
        audit = player.play(
            bin_audio,
            preflight=_preflight(connection_type="bluetooth", bluetooth_warning_acknowledged=True),
            recorder=recorder,
            stage_id="exposure",
            trial_id="t-01",
        )
    assert audit.underrun_count == 1
    assert audit.stopped_early is False
    assert "audio_underrun" in audit.quality_flags
    assert "bluetooth_route_tier1_warning" in audit.quality_flags
    assert audit.actual_rendered_frames == bin_audio.samples.shape[0]

    replayer = open_recording(rec_dir)
    phases = [e.phase for e in replayer.iter_events()]
    assert phases == [EventPhase.PLANNED, EventPhase.REQUESTED, EventPhase.RENDERED, EventPhase.OBSERVED]
    assert "audio_underrun" in replayer.manifest.quality_flags


def test_safe_audio_player_stop_override_fades_out_and_logs_deviation(tmp_path: Path) -> None:
    audio = synthesize_stereo(
        StereoStimulusSpec(
            stimulus_id="long-tone",
            kind=StimulusKind.NONBEAT_CONTROL,
            duration_s=0.5,
            carrier_hz=250.0,
            level_dbfs=-18.0,
            fade_in_s=0.01,
            fade_out_s=0.01,
        )
    )
    player_holder: list[SafeAudioPlayer] = []

    def stop_on_block_2(block_idx: int, chunk: np.ndarray) -> None:
        if block_idx == 2:
            player_holder[0].request_stop("participant_discomfort")

    backend = DryRunAudioBackend(on_block=stop_on_block_2)
    safety = PlaybackSafetyConfig(fade_out_on_stop_s=0.02, block_size_frames=1024)
    player = SafeAudioPlayer(backend=backend, safety=safety)
    player_holder.append(player)

    consent = SessionConsent.create("P11", "v1", [ConsentScope.DERIVED_METRICS])
    rec_dir = tmp_path / "stop_rec"
    with SessionRecorder(rec_dir, session_id="stop-01", consent=consent, app_name="hemiscope") as recorder:
        audit = player.play(audio, preflight=_preflight(), recorder=recorder, stage_id="exposure")

    assert audit.stopped_early is True
    assert audit.stop_reason == "participant_discomfort"
    assert audit.actual_rendered_frames < audio.samples.shape[0]
    assert "stopped_early" in audit.quality_flags
    assert audit.deviation is not None
    assert audit.deviation.participant_stopped is True
    assert audit.deviation.reason == "participant_discomfort"
    # Final block faded smoothly down to zero (no abrupt click).
    assert np.max(np.abs(backend.rendered_blocks[-1][-1])) < 1e-4

    replayer = open_recording(rec_dir)
    event_types = [e.event_type for e in replayer.iter_events()]
    assert "audio_playback_stopped" in event_types


# ===========================================================================
# Stage-aligned Hemiscope session analysis & cross-clock guard
# ===========================================================================


def test_stage_aligned_hemiscope_analysis_with_motion_rejection_and_baseline_z(tmp_path: Path) -> None:
    consent = SessionConsent.create("P12", "v1", [ConsentScope.EEG_RAW, ConsentScope.DERIVED_METRICS])
    rec_dir = tmp_path / "hemiscope_stage_session"

    # Build 4 x 2s baseline windows (alpha=4..6 uV), 4 x 2s exposure windows (alpha=18 uV, 1 with motion spike),
    # and 3 x 2s recovery windows (alpha=5 uV).
    with SessionRecorder(
        rec_dir,
        session_id="hs-stage-01",
        consent=consent,
        app_name="hemiscope",
        app_protocol={"condition_code": "C-01"},
        max_segment_samples=256 * 30,
    ) as recorder:
        # Baseline: 0..8 s
        recorder.record_event(
            "stage_start",
            phase=EventPhase.OBSERVED,
            timestamp_s=0.0,
            host_monotonic_s=0.0,
            payload={"stage_id": "base", "stage_kind": StageKind.BASELINE.value},
        )
        for i, amp in enumerate((4.0, 5.0, 6.0, 5.5)):
            recorder.record_eeg_frame(_muse_with_imu_frame(start_s=i * 2.0, duration_s=2.0, alpha_amp=amp, seed=i + 1))
        recorder.record_event(
            "stage_end",
            phase=EventPhase.OBSERVED,
            timestamp_s=8.0,
            host_monotonic_s=8.0,
            payload={"stage_id": "base"},
        )

        # Exposure: 8..16 s (window index 1 carries a motion spike on ACC_X)
        recorder.record_event(
            "stage_start",
            phase=EventPhase.OBSERVED,
            timestamp_s=8.0,
            host_monotonic_s=8.0,
            payload={"stage_id": "exp", "stage_kind": StageKind.EXPOSURE.value},
        )
        for i in range(4):
            spike = 2.5 if i == 1 else 0.0
            frame = _muse_with_imu_frame(
                start_s=8.0 + i * 2.0,
                duration_s=2.0,
                alpha_amp=18.0,
                motion_spike=spike,
                seed=20 + i,
            )
            recorder.record_eeg_frame(frame)
        recorder.record_event(
            "stage_end",
            phase=EventPhase.OBSERVED,
            timestamp_s=16.0,
            host_monotonic_s=16.0,
            payload={"stage_id": "exp"},
        )

        # Recovery: 16..22 s
        recorder.record_event(
            "stage_start",
            phase=EventPhase.OBSERVED,
            timestamp_s=16.0,
            host_monotonic_s=16.0,
            payload={"stage_id": "rec", "stage_kind": StageKind.RECOVERY.value},
        )
        for i in range(3):
            recorder.record_eeg_frame(
                _muse_with_imu_frame(start_s=16.0 + i * 2.0, duration_s=2.0, alpha_amp=5.0, seed=40 + i)
            )
        recorder.record_event(
            "stage_end",
            phase=EventPhase.OBSERVED,
            timestamp_s=22.0,
            host_monotonic_s=22.0,
            payload={"stage_id": "rec"},
        )

    replayer = open_recording(rec_dir)
    q_cfg = EegQualityConfig(min_duration_s=2.0, max_motion_peak=1.0)
    analysis = analyze_hemiscope_session(
        replayer,
        channels=("AF7", "AF8"),
        bands=(THETA, ALPHA, BETA),
        quality_config=q_cfg,
        window_s=2.0,
        nperseg=512,
    )

    assert analysis.timing_tier == TimingTier.TIER1_SOFTWARE_BLOCK
    assert analysis.condition_code == "C-01"
    assert analysis.total_eeg_frames == 11
    assert analysis.rejected_eeg_frames == 1
    assert analysis.accepted_eeg_frames == 10
    assert analysis.baseline_profiles_fitted == 6  # 2 channels x 3 bands

    by_key = {(s.stage_id, s.channel_name, s.band_name): s for s in analysis.summaries}
    exp_af7_alpha = by_key[("exp", "AF7", "alpha")]
    rec_af7_alpha = by_key[("rec", "AF7", "alpha")]
    assert exp_af7_alpha.accepted_window_count == 3
    assert exp_af7_alpha.rejected_window_count == 1
    assert "motion_artifact" in exp_af7_alpha.rejection_flags
    assert exp_af7_alpha.baseline_z_median is not None and exp_af7_alpha.baseline_z_median > 3.0
    assert rec_af7_alpha.baseline_z_median is not None and abs(rec_af7_alpha.baseline_z_median) < 2.0


def test_stage_aligned_analysis_refuses_unmapped_cross_clock_join(tmp_path: Path) -> None:
    consent = SessionConsent.create("P13", "v1", [ConsentScope.EEG_RAW])
    rec_dir = tmp_path / "bad_clock_session"
    with SessionRecorder(rec_dir, session_id="bad-clk", consent=consent, app_name="hemiscope") as recorder:
        recorder.record_event(
            "stage_start",
            phase=EventPhase.OBSERVED,
            timestamp_s=0.0,
            host_monotonic_s=0.0,
            clock_domain=ClockDomain.HOST_MONOTONIC,
            payload={"stage_id": "base", "stage_kind": StageKind.BASELINE.value},
        )
        recorder.record_eeg_frame(
            _muse_with_imu_frame(
                start_s=0.0,
                duration_s=2.0,
                alpha_amp=5.0,
                clock_domain=ClockDomain.LSL_SENDER_UNCORRECTED,
            )
        )
        recorder.record_event(
            "stage_end",
            phase=EventPhase.OBSERVED,
            timestamp_s=2.0,
            host_monotonic_s=2.0,
            clock_domain=ClockDomain.HOST_MONOTONIC,
            payload={"stage_id": "base"},
        )

    replayer = open_recording(rec_dir)
    with pytest.raises(ConfigurationError, match="cross-clock"):
        analyze_hemiscope_session(replayer)
