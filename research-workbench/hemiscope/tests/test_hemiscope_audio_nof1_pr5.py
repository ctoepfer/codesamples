# SPDX-License-Identifier: Apache-2.0
"""PR 5 regression tests for Hemiscope stereo synthesis, blinded N-of-1 crossover, and CLI."""

from __future__ import annotations

import json
import math
import wave
from pathlib import Path

import numpy as np
import pytest

import hemiscope.cli as hemiscope_cli
from hemiscope import (
    AudioLayerSpec,
    ListeningProtocol,
    Nof1Condition,
    Nof1CrossoverStudy,
    PlaybackPreflightRecord,
    ProtocolDeviation,
    ProtocolStage,
    StageKind,
    StereoStimulusSpec,
    StimulusKind,
    SubjectiveReport,
    start_hemiscope_recording,
    synthesize_stereo,
    write_wav_pcm16,
)
from packscope.errors import ConfigurationError
from packscope.io import open_recording
from packscope.privacy import ConsentScope, SessionConsent


def _dominant_freq_hz(signal: np.ndarray, sample_rate_hz: int) -> float:
    freqs = np.fft.rfftfreq(signal.size, d=1.0 / sample_rate_hz)
    mags = np.abs(np.fft.rfft(signal))
    return float(freqs[int(np.argmax(mags))])


def _make_protocol() -> ListeningProtocol:
    return ListeningProtocol(
        protocol_id="hs-proto-v1",
        version="1.0",
        name="Standard 3-Stage",
        stages=(
            ProtocolStage("base", StageKind.BASELINE, 60.0, "closed"),
            ProtocolStage("exp", StageKind.EXPOSURE, 120.0, "closed"),
            ProtocolStage("rec", StageKind.RECOVERY, 60.0, "closed"),
        ),
    )


def _make_conditions() -> tuple[Nof1Condition, ...]:
    return (
        Nof1Condition(
            condition_code="C-01",
            condition_label="binaural_10hz_secret",
            stimulus=StereoStimulusSpec(
                stimulus_id="stim-bin",
                kind=StimulusKind.BINAURAL,
                duration_s=1.0,
                carrier_hz=250.0,
                beat_hz=10.0,
                level_dbfs=-18.0,
            ),
        ),
        Nof1Condition(
            condition_code="C-02",
            condition_label="monaural_10hz_secret",
            stimulus=StereoStimulusSpec(
                stimulus_id="stim-mon",
                kind=StimulusKind.MONAURAL,
                duration_s=1.0,
                carrier_hz=250.0,
                beat_hz=10.0,
                level_dbfs=-18.0,
            ),
        ),
        Nof1Condition(
            condition_code="C-03",
            condition_label="nonbeat_250hz_control",
            stimulus=StereoStimulusSpec(
                stimulus_id="stim-ctl",
                kind=StimulusKind.NONBEAT_CONTROL,
                duration_s=1.0,
                carrier_hz=250.0,
                beat_hz=0.0,
                level_dbfs=-18.0,
            ),
            is_control=True,
        ),
    )


def _wired_preflight(*, swapped: bool = False, speakers: bool = False) -> PlaybackPreflightRecord:
    return PlaybackPreflightRecord(
        output_device_name="USB DAC Headphones",
        connection_type="speakers" if speakers else "wired_headphones",
        left_ear_confirmed=True,
        right_ear_confirmed=True,
        swapped_detected=swapped,
        mono_crossfeed_suspected=False,
        approved_level_dbfs=-18.0,
        non_auditory_stop_verified=True,
        checked_at_utc="2026-12-13T18:00:00Z",
    )


# ===========================================================================
# R12: Deterministic 48 kHz stereo synthesis & WAV export
# ===========================================================================


def test_deterministic_synthesis_for_all_four_stimulus_kinds_and_wav_export(tmp_path: Path) -> None:
    sr = 48_000

    # 1. Binaural: distinct L/R frequencies (245 Hz vs 255 Hz) and near-zero L/R correlation.
    bin_spec = StereoStimulusSpec(
        stimulus_id="bin-10",
        kind=StimulusKind.BINAURAL,
        duration_s=1.0,
        sample_rate_hz=sr,
        carrier_hz=250.0,
        beat_hz=10.0,
        ear_assignment="left_lower",
        level_dbfs=-18.0,
        fade_in_s=0.05,
        fade_out_s=0.05,
    )
    a1 = synthesize_stereo(bin_spec)
    a2 = synthesize_stereo(bin_spec)
    assert a1.pcm_sha256 == a2.pcm_sha256
    assert not a1.samples.flags.writeable
    np.testing.assert_array_equal(a1.samples, a2.samples)
    assert math.isclose(_dominant_freq_hz(a1.samples[:, 0], sr), 245.0, abs_tol=1.5)
    assert math.isclose(_dominant_freq_hz(a1.samples[:, 1], sr), 255.0, abs_tol=1.5)
    assert abs(a1.channel_correlation) < 0.05
    # Envelope starts/ends at 0 and sustains cleanly in the middle.
    assert abs(a1.samples[0, 0]) < 1e-12 and abs(a1.samples[-1, 0]) < 1e-12
    mid_slice = a1.samples[sr // 4 : 3 * sr // 4, 0]
    assert np.max(np.abs(mid_slice)) > 0.1

    # Flipping ear_assignment swaps L/R frequencies.
    bin_swapped = StereoStimulusSpec(
        stimulus_id="bin-10-swap",
        kind=StimulusKind.BINAURAL,
        duration_s=1.0,
        sample_rate_hz=sr,
        carrier_hz=250.0,
        beat_hz=10.0,
        ear_assignment="right_lower",
    )
    a_swap = synthesize_stereo(bin_swapped)
    assert math.isclose(_dominant_freq_hz(a_swap.samples[:, 0], sr), 255.0, abs_tol=1.5)
    assert math.isclose(_dominant_freq_hz(a_swap.samples[:, 1], sr), 245.0, abs_tol=1.5)

    # 2. Monaural physical-beat: identical L/R containing both 245 Hz and 255 Hz.
    mon_spec = StereoStimulusSpec(
        stimulus_id="mon-10",
        kind=StimulusKind.MONAURAL,
        duration_s=1.0,
        sample_rate_hz=sr,
        carrier_hz=250.0,
        beat_hz=10.0,
    )
    mon = synthesize_stereo(mon_spec)
    assert math.isclose(mon.channel_correlation, 1.0, abs_tol=1e-9)
    freqs = np.fft.rfftfreq(mon.samples.shape[0], d=1.0 / sr)
    mag = np.abs(np.fft.rfft(mon.samples[:, 0]))
    assert mag[np.argmin(np.abs(freqs - 245.0))] > 100.0
    assert mag[np.argmin(np.abs(freqs - 255.0))] > 100.0

    # 3. Amplitude-modulated (sine & raised-cosine pulse): identical L/R with sidebands at 240 & 260 Hz.
    for shape in ("sine", "raised_cosine_pulse"):
        am_spec = StereoStimulusSpec(
            stimulus_id=f"am-{shape}",
            kind=StimulusKind.AMPLITUDE_MODULATED,
            duration_s=1.0,
            sample_rate_hz=sr,
            carrier_hz=250.0,
            beat_hz=10.0,
            envelope_shape=shape,
        )
        am = synthesize_stereo(am_spec)
        assert math.isclose(am.channel_correlation, 1.0, abs_tol=1e-9)
        am_mag = np.abs(np.fft.rfft(am.samples[:, 0]))
        assert am_mag[np.argmin(np.abs(freqs - 250.0))] > 100.0
        assert am_mag[np.argmin(np.abs(freqs - 260.0))] > 20.0

    # 4. Nonbeat controls (carrier_tone and silence).
    ctl = synthesize_stereo(
        StereoStimulusSpec(stimulus_id="ctl-tone", kind=StimulusKind.NONBEAT_CONTROL, duration_s=1.0, carrier_hz=250.0)
    )
    assert math.isclose(ctl.channel_correlation, 1.0, abs_tol=1e-9)
    assert math.isclose(_dominant_freq_hz(ctl.samples[:, 0], sr), 250.0, abs_tol=1.5)

    silent = synthesize_stereo(
        StereoStimulusSpec(
            stimulus_id="ctl-silence",
            kind=StimulusKind.NONBEAT_CONTROL,
            duration_s=0.5,
            nonbeat_mode="silence",
        )
    )
    np.testing.assert_array_equal(silent.samples, 0.0)

    # Atomic 16-bit stereo WAV export matches deterministic SHA-256 and WAV header.
    wav_path = tmp_path / "binaural_10hz.wav"
    sha1 = write_wav_pcm16(a1, wav_path)
    sha2 = write_wav_pcm16(a1, wav_path)
    assert sha1 == sha2
    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == sr
        assert wf.getnframes() == sr


def test_audio_layers_safety_caps_and_headroom_guards() -> None:
    pink_layer = AudioLayerSpec(layer_id="pink-bg", kind="ambient_noise", noise_color="pink", gain_dbfs=-32.0, seed=7)
    narration_meta = AudioLayerSpec(
        layer_id="guide-v1",
        kind="narration",
        gain_dbfs=-20.0,
        asset_sha256="b" * 64,
        description="Original neutral pacing cue",
    )
    spec = StereoStimulusSpec(
        stimulus_id="layered-bin",
        kind=StimulusKind.BINAURAL,
        duration_s=0.5,
        carrier_hz=250.0,
        beat_hz=8.0,
        level_dbfs=-18.0,
        layers=(pink_layer, narration_meta),
        seed=11,
    )
    out1 = synthesize_stereo(spec)
    out2 = synthesize_stereo(spec)
    assert out1.pcm_sha256 == out2.pcm_sha256
    assert out1.peak_dbfs < -3.0

    # Exceeding safety cap (-6 dBFS) is rejected upfront.
    with pytest.raises(ConfigurationError, match="safe ceiling"):
        StereoStimulusSpec(
            stimulus_id="loud",
            kind=StimulusKind.BINAURAL,
            duration_s=1.0,
            beat_hz=10.0,
            level_dbfs=-2.0,
        )

    # Combined peak exceeding -3 dBFS headroom with loud noise layer is rejected.
    hot_noise = AudioLayerSpec(layer_id="hot", kind="ambient_noise", noise_color="white", gain_dbfs=-7.0, seed=1)
    hot_spec = StereoStimulusSpec(
        stimulus_id="clip-risk",
        kind=StimulusKind.BINAURAL,
        duration_s=0.5,
        beat_hz=10.0,
        level_dbfs=-6.5,
        layers=(hot_noise,),
    )
    with pytest.raises(ConfigurationError, match="headroom"):
        synthesize_stereo(hot_spec)


# ===========================================================================
# R10 + D06: Blinded N-of-1 crossover manager, preflight, and recording
# ===========================================================================


def test_nof1_crossover_blinding_schedule_balance_and_unblinding(tmp_path: Path) -> None:
    study = Nof1CrossoverStudy.create(
        study_id="nof1-alpha",
        participant_code="SELF-01",
        protocol=_make_protocol(),
        conditions=_make_conditions(),
        blocks_per_series=3,
        seed=123,
    )
    # 3 blocks x 3 conditions = 9 balanced sessions, no consecutive repeats across block boundaries.
    assert len(study.planned_sessions) == 9
    for block in (1, 2, 3):
        block_codes = [s.condition_code for s in study.planned_sessions if s.block_index == block]
        assert sorted(block_codes) == ["C-01", "C-02", "C-03"]
    codes_seq = [s.condition_code for s in study.planned_sessions]
    assert all(a != b for a, b in zip(codes_seq, codes_seq[1:], strict=False))

    # Persist and verify schedule.json NEVER leaks concealed condition labels!
    study_dir = tmp_path / "study_alpha"
    sched_path, key_path = study.save(study_dir)
    sched_text = sched_path.read_text(encoding="utf-8")
    assert "binaural_10hz_secret" not in sched_text
    assert "monaural_10hz_secret" not in sched_text
    assert "nonbeat_250hz_control" not in sched_text
    assert "binaural_10hz_secret" in key_path.read_text(encoding="utf-8")

    # Early unblinding is blocked unless force=True.
    with pytest.raises(ConfigurationError, match="remaining"):
        study.unblind()
    early = study.unblind(force=True)
    assert early.early_unblind is True
    assert early.remaining_planned_sessions == 9

    # Free-text notes require SENSORY_FREETEXT consent.
    first = study.next_planned_session()
    assert first is not None
    no_freetext = SessionConsent.create("SELF-01", "v1", [ConsentScope.EEG_RAW, ConsentScope.DERIVED_METRICS])
    with_freetext = SessionConsent.create(
        "SELF-01",
        "v1",
        [ConsentScope.EEG_RAW, ConsentScope.DERIVED_METRICS, ConsentScope.SENSORY_FREETEXT],
    )
    with pytest.raises(ConfigurationError, match="sensory_freetext"):
        study.record_session_outcome(
            first.session_id,
            subjective_report=SubjectiveReport(
                report_id="rep-1",
                session_id=first.session_id,
                condition_code=first.condition_code,
                recorded_at_utc="2026-12-13T18:10:00Z",
                ratings={"calmness_0_10": 7.0},
                notes="Felt calm",
            ),
            consent=no_freetext,
        )

    # Complete all 9 sessions with independent subjective reports + 1 deviation.
    scores_by_code = {"C-01": 8.0, "C-02": 6.0, "C-03": 5.0}
    for idx, slot in enumerate(study.planned_sessions, 1):
        devs = (
            (
                ProtocolDeviation(
                    session_id=slot.session_id,
                    stage_id="exp",
                    reason="headset_adjustment",
                    occurred_at_monotonic_s=45.0,
                    planned_duration_s=120.0,
                    actual_duration_s=112.0,
                ),
            )
            if idx == 1
            else ()
        )
        study.record_session_outcome(
            slot.session_id,
            status="completed",
            subjective_report=SubjectiveReport(
                report_id=f"rep-{idx}",
                session_id=slot.session_id,
                condition_code=slot.condition_code,
                recorded_at_utc="2026-12-13T18:30:00Z",
                ratings={"calmness_0_10": scores_by_code[slot.condition_code] + (idx % 2) * 0.5},
                perceived_condition_guess="binaural" if slot.condition_code == "C-01" else "nonbeat_control",
                notes="ok" if idx == 1 else None,
            ),
            deviations=devs,
            consent=with_freetext if idx == 1 else None,
        )

    study.save(study_dir)
    reloaded = Nof1CrossoverStudy.load(study_dir)
    report = reloaded.unblind()
    assert report.early_unblind is False
    assert report.remaining_planned_sessions == 0
    assert report.blinding_guess_total == 9
    assert report.blinding_guess_correct == 6  # C-01 (3x binaural) + C-03 (3x nonbeat_control)
    by_code = {s.condition_code: s for s in report.condition_summaries}
    assert by_code["C-01"].condition_label == "binaural_10hz_secret"
    assert by_code["C-01"].completed_count == 3
    assert by_code["C-03"].is_control is True
    assert sum(s.deviation_count for s in report.condition_summaries) == 1


def test_hemiscope_recording_enforces_stereo_preflight_and_blinding(tmp_path: Path) -> None:
    study = Nof1CrossoverStudy.create(
        study_id="hs-rec",
        participant_code="SELF-02",
        protocol=_make_protocol(),
        conditions=_make_conditions(),
        blocks_per_series=1,
        seed=5,
    )
    binaural_slot = next(s for s in study.planned_sessions if s.condition_code == "C-01")
    consent = SessionConsent.create("SELF-02", "v1", [ConsentScope.EEG_RAW, ConsentScope.DERIVED_METRICS])

    # Speakers and swapped L/R preflights block binaural recording.
    with pytest.raises(ConfigurationError, match="Binaural condition blocked"):
        start_hemiscope_recording(
            tmp_path / "rec_speakers",
            study=study,
            session_id=binaural_slot.session_id,
            consent=consent,
            preflight=_wired_preflight(speakers=True),
        )
    with pytest.raises(ConfigurationError, match="Binaural condition blocked"):
        start_hemiscope_recording(
            tmp_path / "rec_swapped",
            study=study,
            session_id=binaural_slot.session_id,
            consent=consent,
            preflight=_wired_preflight(swapped=True),
        )

    # Cleared wired preflight opens SessionRecorder(app_name="hemiscope") without leaking label.
    rec_dir = tmp_path / "rec_ok"
    with start_hemiscope_recording(
        rec_dir,
        study=study,
        session_id=binaural_slot.session_id,
        consent=consent,
        preflight=_wired_preflight(),
    ):
        pass
    manifest_text = (rec_dir / "manifest.json").read_text(encoding="utf-8")
    assert "binaural_10hz_secret" not in manifest_text
    replayer = open_recording(rec_dir)
    assert replayer.manifest.app_name == "hemiscope"
    assert replayer.manifest.app_protocol["condition_code"] == "C-01"


def test_hemiscope_cli_end_to_end_and_packscope_domain_isolation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1. Synthesize WAV via independent hemiscope CLI
    wav_out = tmp_path / "tone.wav"
    rc = hemiscope_cli.main(
        [
            "synthesize",
            "--kind",
            "binaural",
            "--carrier-hz",
            "250",
            "--beat-hz",
            "10",
            "--duration-s",
            "0.25",
            "--output",
            str(wav_out),
        ]
    )
    assert rc == 0 and wav_out.is_file()
    synth_json = json.loads(capsys.readouterr().out)
    assert len(synth_json["wav_sha256"]) == 64

    # 2. Initialize, inspect blinded status, and force-unblind via CLI
    study_dir = tmp_path / "cli_study"
    assert (
        hemiscope_cli.main(
            [
                "init-nof1",
                "--study-dir",
                str(study_dir),
                "--study-id",
                "cli-01",
                "--participant",
                "SELF-CLI",
                "--blocks",
                "2",
                "--seed",
                "9",
                "--exposure-s",
                "10",
            ]
        )
        == 0
    )
    init_json = json.loads(capsys.readouterr().out)
    assert init_json["planned_session_count"] == 6

    assert hemiscope_cli.main(["status", "--study-dir", str(study_dir)]) == 0
    status_out = capsys.readouterr().out
    assert "binaural_10hz" not in status_out
    assert json.loads(status_out)["remaining_sessions"] == 6

    # Unblind without --force fails cleanly with exit code 2
    assert hemiscope_cli.main(["unblind", "--study-dir", str(study_dir)]) == 2
    capsys.readouterr()

    # Unblind with --force succeeds and marks early_unblind=True
    assert hemiscope_cli.main(["unblind", "--study-dir", str(study_dir), "--force"]) == 0
    unblind_json = json.loads(capsys.readouterr().out)
    assert unblind_json["early_unblind"] is True
    assert len(unblind_json["condition_summaries"]) == 3

    # 3. Architecture guardrail: hemiscope package sources must never import PackScope gaze/ROI/sensory/runner.
    hs_root = Path(hemiscope_cli.__file__).parent
    forbidden = ("packscope.gaze", "packscope.reporting", "packscope.sensory", "packscope.pipeline")
    for py_file in hs_root.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        for mod in forbidden:
            assert mod not in content, f"{py_file.name} must not import PackScope domain module {mod}"
