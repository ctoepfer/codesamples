# SPDX-License-Identifier: Apache-2.0
"""PR 3 regression tests for F03 (clocks), F05 (spectral/baseline), and F06 (consent)."""

from __future__ import annotations

import math
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

from packscope.analysis import (
    ALPHA,
    DELTA,
    GAMMA,
    BaselineProfile,
    FrequencyBand,
    PsdEstimate,
    band_power,
    beta_to_theta_power_ratio,
    compute_psd,
    fit_baseline_profile,
    frontal_alpha_asymmetry,
    gated_band_power,
    normalize_against_baseline,
    robust_z_score,
)
from packscope.devices.arduino_serial import ArduinoBrainSerialConfig, ArduinoBrainSerialSource
from packscope.devices.brainflow import BrainFlowConfig, BrainFlowEegSource
from packscope.devices.lsl import LslEegConfig, LslEegSource
from packscope.devices.muse import MuseMu02Config, MuseMu02Source
from packscope.devices.thinkgear_serial import ThinkGearSerialConfig, ThinkGearSerialSource
from packscope.errors import ConfigurationError
from packscope.io.logs import read_eeg_log
from packscope.io.serialization import ExportMetadata, dumps, from_dict, loads, to_dict
from packscope.models import (
    ChannelRole,
    ClockDomain,
    EegFrame,
    GazeSample,
    MetricResult,
    MetricStatus,
)
from packscope.pipeline.runner import SessionRunner
from packscope.privacy import ConsentScope, SessionConsent, authorize_capture
from packscope.testing.synthetic import generate_eeg_frames, generate_gaze_samples


# ---------------------------------------------------------------------------
# Helpers for mocked BrainFlow / LSL / Serial drivers
# ---------------------------------------------------------------------------


def _install_fake_brainflow(
    monkeypatch: pytest.MonkeyPatch,
    chunks: list[np.ndarray],
    *,
    timestamp_channel: int | None = 5,
    eeg_rows: list[int] | None = None,
    eeg_names: list[str] | None = None,
    sampling_rate: int = 256,
) -> dict[str, int]:
    """Install a lightweight fake brainflow module that tracks start_stream calls."""
    calls = {"prepare": 0, "start": 0}
    rows = eeg_rows if eeg_rows is not None else [1, 2, 3, 4]
    names = eeg_names if eeg_names is not None else ["TP9", "AF7", "AF8", "TP10"]
    queue = list(chunks)

    class FakeBoardIds:
        SYNTHETIC_BOARD = SimpleNamespace(value=1)
        MUSE_2016_BOARD = SimpleNamespace(value=21)

    class FakeParams:
        def __init__(self) -> None:
            self.serial_port = ""
            self.mac_address = ""
            self.ip_address = ""
            self.ip_port = 0
            self.timeout = 0
            self.serial_number = ""

    class FakeBoardShim:
        def __init__(self, board_id: int, params: FakeParams) -> None:
            self.board_id = board_id
            self.params = params

        @staticmethod
        def get_eeg_channels(board_id: int) -> list[int]:
            return list(rows)

        @staticmethod
        def get_eeg_names(board_id: int) -> list[str]:
            return list(names)

        @staticmethod
        def get_sampling_rate(board_id: int) -> int:
            return sampling_rate

        @staticmethod
        def get_timestamp_channel(board_id: int) -> int:
            if timestamp_channel is None:
                raise RuntimeError("No timestamp channel on fake board")
            return timestamp_channel

        def prepare_session(self) -> None:
            calls["prepare"] += 1

        def start_stream(self) -> None:
            calls["start"] += 1

        def get_board_data_count(self) -> int:
            return int(queue[0].shape[1]) if queue else 0

        def get_board_data(self, max_samples: int) -> np.ndarray:
            if not queue:
                return np.empty((max(rows) + 2, 0), dtype=np.float64)
            return queue.pop(0)

        def stop_stream(self) -> None:
            pass

        def release_session(self) -> None:
            pass

    bf_pkg = ModuleType("brainflow")
    bf_shim = ModuleType("brainflow.board_shim")
    bf_shim.BoardIds = FakeBoardIds  # type: ignore[attr-defined]
    bf_shim.BoardShim = FakeBoardShim  # type: ignore[attr-defined]
    bf_shim.BrainFlowInputParams = FakeParams  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "brainflow", bf_pkg)
    monkeypatch.setitem(sys.modules, "brainflow.board_shim", bf_shim)
    return calls


def _install_fake_pylsl(
    monkeypatch: pytest.MonkeyPatch,
    chunks: list[tuple[list[list[float]], list[float]]],
    *,
    channel_count: int = 2,
    nominal_srate: float = 250.0,
    time_correction_s: float = -0.015,
) -> dict[str, int]:
    """Install a lightweight fake pylsl module with configurable metadata and clock offset."""
    calls = {"resolve": 0, "inlet": 0}
    queue = list(chunks)

    class FakeStreamInfo:
        def channel_count(self) -> int:
            return channel_count

        def nominal_srate(self) -> float:
            return nominal_srate

    class FakeStreamInlet:
        def __init__(self, stream: FakeStreamInfo, processing_flags: int = 0) -> None:
            calls["inlet"] += 1
            self.processing_flags = processing_flags

        def time_correction(self, timeout: float = 0.0) -> float:
            return time_correction_s

        def pull_chunk(self, timeout: float = 0.0, max_samples: int = 256) -> tuple[list[list[float]], list[float]]:
            if not queue:
                return [], []
            return queue.pop(0)

    def fake_resolve(prop: str, value: str, timeout: float = 3.0) -> list[FakeStreamInfo]:
        calls["resolve"] += 1
        return [FakeStreamInfo()]

    mod = ModuleType("pylsl")
    mod.StreamInlet = FakeStreamInlet  # type: ignore[attr-defined]
    mod.resolve_byprop = fake_resolve  # type: ignore[attr-defined]
    mod.local_clock = lambda: 100.0  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pylsl", mod)
    return calls


def _install_fake_pyserial(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Install a fake pyserial module that records whether Serial() was opened."""
    calls = {"opened": 0}

    class FakeSerial:
        def __init__(self, port: str, baud: int, timeout: float = 0.0) -> None:
            calls["opened"] += 1
            self.in_waiting = 0

        def read(self, n: int) -> bytes:
            return b""

        def close(self) -> None:
            pass

    mod = ModuleType("serial")
    mod.Serial = FakeSerial  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "serial", mod)
    return calls


# ===========================================================================
# F03: Clock domains, raw timestamp preservation, drift logs, and join guards
# ===========================================================================


def test_brainflow_preserves_raw_timestamps_and_logs_clock_observations(monkeypatch: pytest.MonkeyPatch) -> None:
    n = 16
    raw_wall_1 = 1_700_000_000.0 + np.arange(n, dtype=np.float64) / 256.0
    raw_wall_2 = raw_wall_1[-1] + (np.arange(1, n + 1, dtype=np.float64) / 256.0)
    block1 = np.zeros((6, n), dtype=np.float64)
    block1[1:5, :] = 10.0
    block1[5, :] = raw_wall_1
    block2 = np.zeros((6, n), dtype=np.float64)
    block2[1:5, :] = 12.0
    block2[5, :] = raw_wall_2
    _install_fake_brainflow(monkeypatch, [block1, block2])

    source = BrainFlowEegSource(
        BrainFlowConfig(
            board_id="SYNTHETIC_BOARD",
            channel_labels={1: "TP9", 2: "AF7", 3: "AF8", 4: "TP10"},
            units="uV",
        )
    )
    source.start()
    f1 = source.read_frame(n)
    f2 = source.read_frame(n)
    source.stop()

    assert f1 is not None and f2 is not None
    assert f1.clock_domain == ClockDomain.BRAINFLOW_WALL_MAPPED
    assert f1.raw_timestamps_s is not None
    assert not f1.raw_timestamps_s.flags.writeable
    np.testing.assert_allclose(f1.raw_timestamps_s, raw_wall_1)
    assert f1.host_received_monotonic_s is not None
    assert f2.start_time_s > f1.end_time_s
    # One startup observation plus one drift observation per wall-clock frame read.
    assert len(source.clock_observations) >= 3
    assert source.clock_observations[0].source_clock == "brainflow_wallclock"
    assert source.clock_observations[0].target_clock == ClockDomain.HOST_MONOTONIC.value


def test_brainflow_host_estimate_fallback_is_non_overlapping_and_flagged(monkeypatch: pytest.MonkeyPatch) -> None:
    n = 16
    block1 = np.ones((6, n), dtype=np.float64)
    block1[5, :] = 0.0  # Unpopulated BrainFlow timestamp row
    block2 = np.ones((6, n), dtype=np.float64) * 2.0
    block2[5, :] = 0.0
    _install_fake_brainflow(monkeypatch, [block1, block2], timestamp_channel=5)

    source = BrainFlowEegSource(BrainFlowConfig(board_id="SYNTHETIC_BOARD", channel_labels={1: "F3", 2: "F4"}))
    source.start()
    f1 = source.read_frame(n)
    f2 = source.read_frame(n)
    source.stop()

    assert f1 is not None and f2 is not None
    assert f1.clock_domain == ClockDomain.HOST_ESTIMATE
    assert f2.clock_domain == ClockDomain.HOST_ESTIMATE
    assert "clock_reconstructed_from_host" in f1.quality_flags
    assert f1.raw_timestamps_s is not None
    np.testing.assert_allclose(f1.raw_timestamps_s, 0.0)
    assert f2.start_time_s > f1.end_time_s


def test_lsl_stream_metadata_validation_and_clock_domains(monkeypatch: pytest.MonkeyPatch) -> None:
    # Reject mismatched channel_count
    _install_fake_pylsl(monkeypatch, [], channel_count=4, nominal_srate=250.0)
    bad_ch = LslEegSource(LslEegConfig(channel_names=("F3", "F4"), sampling_rate_hz=250.0))
    with pytest.raises(ConfigurationError, match="channel"):
        bad_ch.start()

    # Reject mismatched nominal_srate
    _install_fake_pylsl(monkeypatch, [], channel_count=2, nominal_srate=512.0)
    bad_rate = LslEegSource(LslEegConfig(channel_names=("F3", "F4"), sampling_rate_hz=250.0))
    with pytest.raises(ConfigurationError, match="nominal_srate"):
        bad_rate.start()

    # Default LSL mode preserves sender timestamps and marks LSL_SENDER_UNCORRECTED
    raw_ts = [100.0, 100.004, 100.008, 100.012]
    samples = [[1.0, 2.0], [1.1, 2.1], [1.2, 2.2], [1.3, 2.3]]
    _install_fake_pylsl(monkeypatch, [(samples, raw_ts)], channel_count=2, nominal_srate=250.0, time_correction_s=0.025)
    src_uncorrected = LslEegSource(LslEegConfig(channel_names=("F3", "F4"), sampling_rate_hz=250.0))
    src_uncorrected.start()
    f_uncorrected = src_uncorrected.read_frame(16)
    assert f_uncorrected is not None
    assert f_uncorrected.clock_domain == ClockDomain.LSL_SENDER_UNCORRECTED
    np.testing.assert_allclose(f_uncorrected.timestamps_monotonic_s, raw_ts)
    assert f_uncorrected.raw_timestamps_s is not None
    np.testing.assert_allclose(f_uncorrected.raw_timestamps_s, raw_ts)
    assert len(src_uncorrected.clock_observations) == 1
    assert math.isclose(src_uncorrected.clock_observations[0].offset_s, 0.025)

    # Mapped LSL mode applies time_correction + local_clock anchor and marks LSL_MAPPED
    _install_fake_pylsl(monkeypatch, [(samples, raw_ts)], channel_count=2, nominal_srate=250.0, time_correction_s=0.025)
    src_mapped = LslEegSource(
        LslEegConfig(channel_names=("F3", "F4"), sampling_rate_hz=250.0, map_to_host_monotonic=True)
    )
    src_mapped.start()
    f_mapped = src_mapped.read_frame(16)
    assert f_mapped is not None
    assert f_mapped.clock_domain == ClockDomain.LSL_MAPPED
    expected_offset = float(f_mapped.metadata["lsl_to_host_offset_s"])
    np.testing.assert_allclose(f_mapped.timestamps_monotonic_s, np.asarray(raw_ts) + expected_offset)
    assert f_mapped.raw_timestamps_s is not None
    np.testing.assert_allclose(f_mapped.raw_timestamps_s, raw_ts)
    assert len(src_mapped.clock_observations) == 2
    assert src_mapped.clock_observations[1].target_clock == ClockDomain.HOST_MONOTONIC.value


def test_session_runner_refuses_unmapped_cross_clock_join_and_allows_mapped() -> None:
    eeg_base = next(generate_eeg_frames(duration_s=2.0))
    gaze = list(generate_gaze_samples(duration_s=2.0))

    uncorrected_eeg = replace(eeg_base, clock_domain=ClockDomain.LSL_SENDER_UNCORRECTED)
    runner = SessionRunner()
    with pytest.raises(ConfigurationError, match="cross-clock join"):
        runner.run([uncorrected_eeg], gaze)

    # Mapped clocks (LSL_MAPPED, BRAINFLOW_WALL_MAPPED, HOST_ESTIMATE) are compatible with HOST_MONOTONIC gaze.
    for domain in (ClockDomain.LSL_MAPPED, ClockDomain.BRAINFLOW_WALL_MAPPED, ClockDomain.HOST_ESTIMATE):
        mapped_eeg = replace(eeg_base, clock_domain=domain)
        summary = runner.run([mapped_eeg], gaze)
        assert summary.eeg_frame_count == 1
        assert summary.gaze_sample_count == len(gaze)


def test_clock_fields_serialization_roundtrip_legacy_compat_and_log_windowing(tmp_path: Path) -> None:
    frame = next(generate_eeg_frames(duration_s=2.0))
    raw_ts = frame.timestamps_monotonic_s + 1_700_000_000.0
    enriched = replace(
        frame,
        clock_domain=ClockDomain.BRAINFLOW_WALL_MAPPED,
        raw_timestamps_s=raw_ts,
        host_received_monotonic_s=42.5,
    )
    meta = ExportMetadata("a" * 64, "0.1.0", (), None, ("eeg_raw",))
    restored = loads(dumps(enriched, meta))
    assert isinstance(restored, EegFrame)
    assert restored.clock_domain == ClockDomain.BRAINFLOW_WALL_MAPPED
    assert restored.host_received_monotonic_s == 42.5
    assert restored.raw_timestamps_s is not None
    np.testing.assert_allclose(restored.raw_timestamps_s, raw_ts)

    # Legacy v1 envelope without clock_domain / raw_timestamps_s / host_received_monotonic_s loads cleanly.
    legacy_env = to_dict(frame, meta)
    legacy_env["data"].pop("clock_domain", None)
    legacy_env["data"].pop("raw_timestamps_s", None)
    legacy_env["data"].pop("host_received_monotonic_s", None)
    legacy_restored = from_dict(legacy_env)
    assert isinstance(legacy_restored, EegFrame)
    assert legacy_restored.clock_domain == ClockDomain.HOST_MONOTONIC
    assert legacy_restored.raw_timestamps_s is None

    # read_eeg_log slices raw_timestamps_s consistently across windows.
    log_path = tmp_path / "eeg_with_raw_ts.json"
    log_path.write_text(dumps(enriched, meta), encoding="utf-8")
    windows = read_eeg_log(log_path, window_s=1.0)
    assert len(windows) == 2
    for win in windows:
        assert win.raw_timestamps_s is not None
        assert win.raw_timestamps_s.size == win.samples.shape[1]


# ===========================================================================
# F05: Full PSD, quality-gated band power, nperseg forwarding, and baseline.py
# ===========================================================================


def test_compute_psd_and_gated_band_power_enforce_quality_and_provenance() -> None:
    frame = replace(next(generate_eeg_frames(duration_s=4.0, sampling_rate_hz=256.0)), units="uV")
    psd_res = compute_psd(frame, "F3", nperseg=512)
    assert psd_res.status == MetricStatus.AVAILABLE
    assert isinstance(psd_res.value, PsdEstimate)
    assert psd_res.value.nperseg == 512
    assert math.isclose(psd_res.value.frequency_resolution_hz, 0.5)
    assert psd_res.value.units == "uV"
    assert len(psd_res.value.frequencies_hz) == len(psd_res.value.density_per_hz) > 10

    # Poor-quality frame is blocked when quality gate is enabled, but allowed when explicitly disabled.
    flagged = replace(frame, quality_flags=("saturation",))
    blocked_psd = compute_psd(flagged, "F3")
    assert blocked_psd.status == MetricStatus.FAILED_QUALITY_GATE
    ungated_psd = compute_psd(flagged, "F3", apply_quality_gate=False)
    assert ungated_psd.status == MetricStatus.AVAILABLE

    # Gated band power enforces quality gate and returns absolute, log, and relative power.
    assert gated_band_power(flagged, "F3", ALPHA).status == MetricStatus.FAILED_QUALITY_GATE
    total_band = FrequencyBand("total", 1.0, 45.0)
    alpha_res = gated_band_power(frame, "F3", ALPHA, nperseg=512, relative_total_band=total_band)
    assert alpha_res.status == MetricStatus.AVAILABLE
    assert alpha_res.value is not None and alpha_res.value > 0.0
    assert math.isclose(alpha_res.details["log_power"], math.log(alpha_res.value))
    assert 0.0 < float(alpha_res.details["relative_power"]) <= 1.0
    assert alpha_res.details["nperseg"] == 512
    assert math.isclose(float(alpha_res.details["frequency_resolution_hz"]), 0.5)
    assert alpha_res.details["units"] == "uV"

    # DELTA and GAMMA standard bands are available.
    assert gated_band_power(frame, "F3", DELTA).status == MetricStatus.AVAILABLE
    assert gated_band_power(frame, "F3", GAMMA).status == MetricStatus.AVAILABLE


def test_nperseg_validation_and_forwarding_in_spectral_metrics() -> None:
    frame = replace(next(generate_eeg_frames(duration_s=4.0, sampling_rate_hz=256.0)), units="uV")
    # Reject bool nperseg (isinstance(True, int) is True in Python).
    assert band_power(frame, "F3", ALPHA, nperseg=True).status == MetricStatus.INVALID_INPUT  # type: ignore[arg-type]
    assert compute_psd(frame, "F3", nperseg=True).status == MetricStatus.INVALID_INPUT  # type: ignore[arg-type]

    faa = frontal_alpha_asymmetry(frame, nperseg=512)
    assert faa.status == MetricStatus.AVAILABLE
    assert faa.details["nperseg"] == 512
    assert math.isclose(float(faa.details["frequency_resolution_hz"]), 0.5)
    assert faa.details["units"] == "uV"

    ratio = beta_to_theta_power_ratio(frame, "F3", nperseg=512)
    assert ratio.status == MetricStatus.AVAILABLE
    assert ratio.details["nperseg"] == 512
    assert math.isclose(float(ratio.details["frequency_resolution_hz"]), 0.5)
    assert ratio.details["units"] == "uV"

    # AUX channel is rejected by compute_psd even when the frame passes EEG quality checks.
    mixed_roles = tuple(ChannelRole.AUX if ch == "F3" else ChannelRole.EEG for ch in frame.channel_names)
    aux_frame = replace(frame, channel_roles=mixed_roles)
    assert compute_psd(aux_frame, "F3").status == MetricStatus.INVALID_INPUT


def test_baseline_profile_and_robust_z_score_behaviors() -> None:
    # Valid robust_z_score with NaN/Inf values dropped and accounted for.
    res = robust_z_score(13.0, [10.0, 11.0, 12.0, 13.0, float("nan"), float("inf")])
    assert res.status == MetricStatus.AVAILABLE
    assert res.details["baseline_n"] == 4
    assert res.details["dropped_nonfinite_count"] == 2
    expected_z = (13.0 - 11.5) / (1.4826 * 1.0)
    assert res.value is not None and math.isclose(res.value, expected_z, rel_tol=1e-9)

    # Degenerate baselines rejected cleanly.
    assert robust_z_score(1.0, [1.0, 2.0]).status == MetricStatus.INVALID_INPUT
    assert robust_z_score(1.0, [5.0, 5.0, 5.0, 5.0]).status == MetricStatus.INVALID_INPUT
    assert robust_z_score(float("nan"), [1.0, 2.0, 3.0]).status == MetricStatus.INVALID_INPUT
    assert robust_z_score(True, [1.0, 2.0, 3.0]).status == MetricStatus.INVALID_INPUT  # type: ignore[arg-type]

    # Reusable BaselineProfile workflow.
    fitted = fit_baseline_profile(
        [10.0, 11.0, 12.0, 13.0, np.nan],
        metric_name="alpha_power:AF7",
        condition_label="rest",
    )
    assert fitted.status == MetricStatus.AVAILABLE
    assert isinstance(fitted.value, BaselineProfile)
    assert fitted.value.sample_count == 4
    assert fitted.value.dropped_nonfinite_count == 1

    normed = normalize_against_baseline(13.0, fitted.value)
    assert normed.status == MetricStatus.AVAILABLE
    assert normed.value is not None and math.isclose(normed.value, expected_z, rel_tol=1e-9)
    assert normed.details["condition_label"] == "rest"
    assert normed.details["metric_name"] == "alpha_power:AF7"

    assert fit_baseline_profile([2.0, 2.0, 2.0], metric_name="alpha").status == MetricStatus.INVALID_INPUT
    assert normalize_against_baseline(float("inf"), fitted.value).status == MetricStatus.INVALID_INPUT


# ===========================================================================
# F06: End-to-end consent enforcement at acquisition, runner, and export
# ===========================================================================


def test_authorize_capture_and_revocation() -> None:
    authorize_capture(None, ConsentScope.EEG_RAW, required=False)
    with pytest.raises(ConfigurationError, match="Affirmative SessionConsent"):
        authorize_capture(None, ConsentScope.EEG_RAW, required=True)
    with pytest.raises(ConfigurationError, match="SessionConsent"):
        authorize_capture("not-consent", ConsentScope.EEG_RAW, required=False)  # type: ignore[arg-type]

    consent = SessionConsent.create("P01", "v1", [ConsentScope.EEG_RAW, ConsentScope.DERIVED_METRICS])
    authorize_capture(consent, ConsentScope.EEG_RAW, required=True)

    revoked = replace(consent, granted_scopes=frozenset({ConsentScope.DERIVED_METRICS}))
    with pytest.raises(ConfigurationError, match="eeg_raw"):
        authorize_capture(revoked, ConsentScope.EEG_RAW, required=False)


def test_all_device_sources_enforce_consent_before_hardware_access(monkeypatch: pytest.MonkeyPatch) -> None:
    bf_calls = _install_fake_brainflow(monkeypatch, [])
    lsl_calls = _install_fake_pylsl(monkeypatch, [])
    serial_calls = _install_fake_pyserial(monkeypatch)

    gaze_only = SessionConsent.create("P01", "v1", [ConsentScope.GAZE_COORDINATES])
    eeg_consent = SessionConsent.create("P01", "v1", [ConsentScope.EEG_RAW])
    derived_consent = SessionConsent.create("P01", "v1", [ConsentScope.DERIVED_METRICS])

    # 1. BrainFlow
    bf = BrainFlowEegSource(BrainFlowConfig(board_id="SYNTHETIC_BOARD", channel_labels={1: "TP9"}))
    with pytest.raises(ConfigurationError):
        bf.start(require_consent=True)
    with pytest.raises(ConfigurationError, match="eeg_raw"):
        bf.start(consent=gaze_only, require_consent=True)
    assert bf_calls["prepare"] == 0 and bf_calls["start"] == 0
    bf.start(consent=eeg_consent, require_consent=True)
    assert bf_calls["start"] == 1
    bf.stop()

    # 2. Muse MU-02
    muse = MuseMu02Source(MuseMu02Config())
    with pytest.raises(ConfigurationError):
        muse.start(require_consent=True)
    with pytest.raises(ConfigurationError, match="eeg_raw"):
        muse.start(consent=gaze_only, require_consent=True)
    assert bf_calls["start"] == 1
    muse.start(consent=eeg_consent, require_consent=True)
    assert bf_calls["start"] == 2
    muse.stop()

    # 3. LSL
    lsl = LslEegSource(LslEegConfig(channel_names=("F3", "F4"), sampling_rate_hz=250.0))
    with pytest.raises(ConfigurationError):
        lsl.start(require_consent=True)
    with pytest.raises(ConfigurationError, match="eeg_raw"):
        lsl.start(consent=gaze_only, require_consent=True)
    assert lsl_calls["resolve"] == 0
    lsl.start(consent=eeg_consent, require_consent=True)
    assert lsl_calls["inlet"] == 1
    lsl.stop()

    # 4. ThinkGear serial
    tg = ThinkGearSerialSource(ThinkGearSerialConfig(port="/dev/ttyUSB0"))
    with pytest.raises(ConfigurationError):
        tg.start(require_consent=True)
    with pytest.raises(ConfigurationError, match="eeg_raw"):
        tg.start(consent=gaze_only, require_consent=True)
    assert serial_calls["opened"] == 0
    tg.start(consent=eeg_consent, require_consent=True)
    assert serial_calls["opened"] == 1
    tg.stop()

    # 5. Arduino serial (derived band snapshots only)
    arduino = ArduinoBrainSerialSource(ArduinoBrainSerialConfig(port="/dev/ttyACM0"))
    with pytest.raises(ConfigurationError):
        arduino.start(require_consent=True)
    with pytest.raises(ConfigurationError, match="derived_metrics"):
        arduino.start(consent=gaze_only, require_consent=True)
    assert serial_calls["opened"] == 1
    arduino.start(consent=derived_consent, require_consent=True)
    assert serial_calls["opened"] == 2
    arduino.stop()


def test_session_runner_and_serialization_enforce_consent_scopes() -> None:
    eeg = [next(generate_eeg_frames(duration_s=2.0))]
    gaze = list(generate_gaze_samples(duration_s=2.0))
    runner = SessionRunner()

    gaze_only_consent = SessionConsent.create("P01", "v1", [ConsentScope.GAZE_COORDINATES])
    eeg_only_consent = SessionConsent.create("P01", "v1", [ConsentScope.EEG_RAW])
    full_consent = SessionConsent.create("P01", "v1", [ConsentScope.EEG_RAW, ConsentScope.GAZE_COORDINATES])

    # Gaze-only session passes with gaze consent alone; EEG fails without EEG_RAW.
    assert runner.run((), gaze, consent=gaze_only_consent, require_consent=True).gaze_sample_count == len(gaze)
    with pytest.raises(ConfigurationError, match="eeg_raw"):
        runner.run(eeg, gaze, consent=gaze_only_consent, require_consent=True)
    with pytest.raises(ConfigurationError, match="gaze_coordinates"):
        runner.run(eeg, gaze, consent=eeg_only_consent, require_consent=True)
    assert runner.run(eeg, gaze, consent=full_consent, require_consent=True).eeg_frame_count == 1

    # Export serialization rejects unauthorized scopes and accepts authorized scopes.
    no_scope = ExportMetadata("a" * 64, "0.1.0", (), None, ())
    derived_meta = ExportMetadata("a" * 64, "0.1.0", (), None, ("derived_metrics",))
    agg_meta = ExportMetadata("a" * 64, "0.1.0", (), None, ("aggregated_export",))
    eeg_meta = ExportMetadata("a" * 64, "0.1.0", (), None, ("eeg_raw",))
    gaze_meta = ExportMetadata("a" * 64, "0.1.0", (), "cal-1", ("gaze_coordinates",))

    with pytest.raises(ConfigurationError, match="eeg_raw"):
        dumps(eeg[0], derived_meta)
    assert isinstance(loads(dumps(eeg[0], eeg_meta)), EegFrame)

    sample = GazeSample(0.5, True, 0.5, 0.5, calibration_id="cal-1")
    with pytest.raises(ConfigurationError, match="gaze_coordinates"):
        dumps(sample, ExportMetadata("a" * 64, "0.1.0", (), "cal-1", ("derived_metrics",)))
    assert isinstance(loads(dumps(sample, gaze_meta)), GazeSample)

    metric = MetricResult("alpha", MetricStatus.AVAILABLE, 1.25)
    with pytest.raises(ConfigurationError, match="derived_metrics"):
        dumps(metric, no_scope)
    assert isinstance(loads(dumps(metric, derived_meta)), MetricResult)
    assert isinstance(loads(dumps(metric, agg_meta)), MetricResult)
