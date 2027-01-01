# SPDX-License-Identifier: Apache-2.0
"""Regression tests for F01 (BrainFlow mapping/units), F02 (serial transports), and F04 (EegFrame/roles)."""

from __future__ import annotations

import enum
import json
import sys
import types
from pathlib import Path

import numpy as np
import pytest

from packscope.analysis.quality import EegQualityConfig, assess_eeg_quality
from packscope.analysis.spectral import ALPHA, band_power, frontal_alpha_asymmetry
from packscope.devices.arduino_serial import ArduinoBrainSerialConfig, ArduinoBrainSerialSource
from packscope.devices.brainflow import BrainFlowConfig, BrainFlowEegSource
from packscope.devices.lsl import LslEegConfig, LslEegSource
from packscope.devices.muse import muse_mu02_lsl_config
from packscope.devices.thinkgear_serial import ThinkGearSerialConfig, ThinkGearSerialSource
from packscope.errors import ConfigurationError
from packscope.io.logs import read_eeg_log
from packscope.io.serialization import ExportMetadata, dumps, loads
from packscope.models import ChannelRole, EegFrame, MetricStatus


class _CytonBoardIds(enum.Enum):
    CYTON_BOARD = 0


def _install_fake_cyton(
    monkeypatch: pytest.MonkeyPatch,
    *,
    eeg_rows: list[int] | None = None,
    seconds: float = 4.0,
) -> dict[str, object]:
    """Install a BrainFlow Cyton stand-in with row 0 = package num and rows 1..8 = EEG."""
    rows = [1, 2, 3, 4, 5, 6, 7, 8] if eeg_rows is None else list(eeg_rows)
    fs = 250
    ts_row = 22
    count = int(seconds * fs)
    t = np.arange(count, dtype=np.float64) / fs
    data = np.zeros((24, count), dtype=np.float64)
    data[0, :] = np.arange(count) % 256  # package counter (NOT EEG)
    for idx, row in enumerate(rows):
        # Distinct 10 Hz alpha amplitude per EEG row so channel identity is verifiable.
        gain = float(idx + 1)
        data[row, :] = gain * 10.0 * np.sin(2.0 * np.pi * 10.0 * t)
    data[ts_row, :] = 1_700_000_000.0 + t

    record: dict[str, object] = {}

    class FakeParams:
        pass

    class FakeBoardShim:
        def __init__(self, board_id: int, params: FakeParams) -> None:
            record["board_id"] = board_id
            self._data = data

        @staticmethod
        def get_eeg_channels(board_id: int) -> list[int]:
            return list(rows)

        @staticmethod
        def get_timestamp_channel(board_id: int) -> int:
            return ts_row

        @staticmethod
        def get_sampling_rate(board_id: int) -> int:
            return fs

        def prepare_session(self) -> None:
            record["prepared"] = True

        def start_stream(self) -> None:
            record["streaming"] = True

        def stop_stream(self) -> None:
            record["streaming"] = False

        def release_session(self) -> None:
            record["released"] = True

        def get_board_data_count(self) -> int:
            return self._data.shape[1]

        def get_board_data(self, n: int) -> np.ndarray:
            return self._data[:, :n]

    bs_mod = types.ModuleType("brainflow.board_shim")
    bs_mod.BoardIds = _CytonBoardIds  # type: ignore[attr-defined]
    bs_mod.BoardShim = FakeBoardShim  # type: ignore[attr-defined]
    bs_mod.BrainFlowInputParams = FakeParams  # type: ignore[attr-defined]
    bf_pkg = types.ModuleType("brainflow")
    bf_pkg.board_shim = bs_mod  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "brainflow", bf_pkg)
    monkeypatch.setitem(sys.modules, "brainflow.board_shim", bs_mod)
    return record


# --- F01: BrainFlow Cyton row semantics, validation, units, and capabilities ---


def test_f01_cyton_board_row_rejects_package_counter_row_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    record = _install_fake_cyton(monkeypatch)
    source = BrainFlowEegSource(
        BrainFlowConfig(
            board_id="CYTON_BOARD",
            serial_port="/dev/ttyUSB0",
            channel_labels={0: "F3", 1: "F4"},
            channel_index_mode="board_row",
        )
    )
    # Before start(), capabilities must not claim verified F3/F4 availability.
    assert source.capabilities.frontal_asymmetry_possible is False

    with pytest.raises(ConfigurationError, match=r"not EEG rows.*CYTON_BOARD"):
        source.start()
    assert "prepared" not in record


def test_f01_cyton_board_row_and_eeg_ordinal_map_exact_channels_and_units(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_cyton(monkeypatch)

    # 1. Explicit board_row mode: Cyton EEG rows 1 and 2 carry gains 1.0 and 2.0 -> FAA ~= ln(4).
    row_source = BrainFlowEegSource(
        BrainFlowConfig(
            board_id="CYTON_BOARD",
            serial_port="/dev/ttyUSB0",
            channel_labels={1: "F3", 2: "F4"},
            channel_index_mode="board_row",
            units="uV",
        )
    )
    assert row_source.capabilities.frontal_asymmetry_possible is False
    row_source.start()
    try:
        assert row_source.capabilities.frontal_asymmetry_possible is True
        frame = row_source.read_frame(2_000)
    finally:
        row_source.stop()
    assert row_source.capabilities.frontal_asymmetry_possible is False

    assert frame is not None
    assert frame.channel_names[:2] == ("F3", "F4")
    assert frame.units == "uV"
    assert frame.metadata["units"] == "uV"
    assert frame.metadata["channel_index_mode"] == "board_row"
    assert frame.channel_roles == (ChannelRole.EEG,) * 8
    faa_row = frontal_alpha_asymmetry(frame)
    assert faa_row.status == MetricStatus.AVAILABLE
    assert faa_row.value == pytest.approx(np.log(4.0), abs=0.05)

    # 2. Explicit eeg_ordinal mode: ordinals 0 and 1 map to Cyton EEG rows 1 and 2.
    ord_source = BrainFlowEegSource(
        BrainFlowConfig(
            board_id="CYTON_BOARD",
            serial_port="/dev/ttyUSB0",
            channel_labels={0: "F3", 1: "F4"},
            channel_index_mode="eeg_ordinal",
            units="uV",
        )
    )
    ord_source.start()
    try:
        assert ord_source.capabilities.frontal_asymmetry_possible is True
        ord_frame = ord_source.read_frame(2_000)
    finally:
        ord_source.stop()

    assert ord_frame is not None
    assert ord_frame.channel_names[:2] == ("F3", "F4")
    np.testing.assert_array_equal(ord_frame.samples, frame.samples)


def test_f01_brainflow_rejects_duplicate_and_out_of_range_mappings(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_cyton(monkeypatch)
    with pytest.raises(ConfigurationError, match="Duplicate channel label"):
        BrainFlowConfig(board_id="CYTON_BOARD", channel_labels={1: "F3", 2: "f3"})
    with pytest.raises(ConfigurationError, match="non-negative integer"):
        BrainFlowConfig(board_id="CYTON_BOARD", channel_labels={-1: "F3"})
    with pytest.raises(ConfigurationError, match="non-negative integer"):
        BrainFlowConfig(board_id="CYTON_BOARD", channel_labels={True: "F3"})  # type: ignore[dict-item]
    with pytest.raises(ConfigurationError, match="units"):
        BrainFlowConfig(board_id="CYTON_BOARD", units="   ")

    # Out-of-range ordinal fails at start().
    bad_ord = BrainFlowEegSource(
        BrainFlowConfig(board_id="CYTON_BOARD", channel_labels={8: "F3"}, channel_index_mode="eeg_ordinal")
    )
    with pytest.raises(ConfigurationError, match="out of range"):
        bad_ord.start()

    # Label colliding with auto-generated EEG_<row> name fails at start().
    colliding = BrainFlowEegSource(
        BrainFlowConfig(board_id="CYTON_BOARD", channel_labels={1: "EEG_2"}, channel_index_mode="board_row")
    )
    with pytest.raises(ConfigurationError, match="not unique"):
        colliding.start()


# --- F02: ThinkGear raw packets & Arduino partial-line accumulator ---


def _tg_packet(payload: bytes) -> bytes:
    return bytes((0xAA, 0xAA, len(payload))) + payload + bytes(((~sum(payload)) & 0xFF,))


def test_f02_thinkgear_serial_exposes_raw_wave_packets_across_split_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    # Raw wave signed int16 = -512 (0xFE00) + one band packet, split across chunks with a bad packet between.
    raw_pkt = _tg_packet(bytes((0x80, 0x02, 0xFE, 0x00)))
    corrupt = b"\xaa\xaa\x02\x04\x44\x00"
    bands = b"".join(v.to_bytes(3, "big") for v in range(1, 9))
    band_pkt = _tg_packet(bytes((0x02, 0, 0x83, 24)) + bands)
    stream = raw_pkt + corrupt + band_pkt
    chunks = [stream[:4], stream[4:11], stream[11:]]

    class FakePort:
        def __init__(self, port: str, baud: int, timeout: float = 0.0) -> None:
            self._queue = list(chunks)
            self._current = bytearray()

        @property
        def in_waiting(self) -> int:
            if not self._current and self._queue:
                self._current.extend(self._queue.pop(0))
            return len(self._current)

        def read(self, n: int) -> bytes:
            out = bytes(self._current[:n])
            del self._current[:n]
            return out

        def close(self) -> None:
            pass

    serial_mod = types.ModuleType("serial")
    serial_mod.Serial = FakePort  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "serial", serial_mod)

    source = ThinkGearSerialSource(ThinkGearSerialConfig(port="/dev/ttyUSB0"))
    # ThinkGear serial exposes host-receipt raw-wave packets, NOT timestamped EegFrame blocks.
    assert source.capabilities.raw_eeg is False
    assert source.capabilities.raw_wave_packets is True
    source.start()
    try:
        packets = []
        for _ in range(len(chunks)):
            packets.extend(source.read_packets())
    finally:
        source.stop()

    assert len(packets) == 2
    assert packets[0].raw_wave == -512
    assert packets[0].as_band_snapshot("tg") is None
    assert packets[1].band_powers["delta"] == 1.0
    assert packets[1].as_band_snapshot("tg") is not None


@pytest.mark.parametrize("use_readline_only", [False, True])
def test_f02_arduino_serial_accumulates_partial_lines_and_handles_reconnect(
    monkeypatch: pytest.MonkeyPatch, use_readline_only: bool
) -> None:
    chunks = [
        b"0,51,40,1,2",
        b",3,4,5,6,7,8\r\n",
        b"BOOT BANNER\n",
        b"\xff\xfe\n",
        b"0,60,70,10,20,30,40,50,60,70,80\n0,10,20,1,1,1,1,1,1,1,1\n",
        b"0,99,99,1,2",  # trailing partial line left at stop()
    ]

    if use_readline_only:
        class FakePort:
            def __init__(self, port: str, baud: int, timeout: float = 0.0) -> None:
                self._chunks = list(chunks)

            def readline(self) -> bytes:
                return self._chunks.pop(0) if self._chunks else b""

            def close(self) -> None:
                pass
    else:
        class FakePort:
            def __init__(self, port: str, baud: int, timeout: float = 0.0) -> None:
                self._chunks = list(chunks)

            @property
            def in_waiting(self) -> int:
                return len(self._chunks[0]) if self._chunks else 0

            def read(self, n: int) -> bytes:
                if not self._chunks:
                    return b""
                chunk = self._chunks.pop(0)
                return chunk

            def close(self) -> None:
                pass

    serial_mod = types.ModuleType("serial")
    serial_mod.Serial = FakePort  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "serial", serial_mod)

    source = ArduinoBrainSerialSource(ArduinoBrainSerialConfig(port="/dev/ttyACM0"))
    source.start()
    try:
        # Poll 1: partial chunk buffered, not rejected!
        assert source.read_snapshot() is None
        assert source.lines_rejected == 0
        # Poll 2: remainder completes the first valid line.
        first = source.read_snapshot()
        assert first is not None
        assert first.attention == 51
        assert first.bands["mid_gamma"] == 8.0
        # Poll 3: boot banner rejected without poisoning next lines.
        assert source.read_snapshot() is None
        assert source.lines_rejected == 1
        # Poll 4: non-ASCII garbage rejected and counted.
        assert source.read_snapshot() is None
        assert source.lines_rejected == 2
        # Polls 5 & 6: two lines delivered in one chunk both decode cleanly.
        second = source.read_snapshot()
        third = source.read_snapshot()
        assert second is not None and second.attention == 60
        assert third is not None and third.attention == 10
        # Poll 7: trailing partial line does not decode or reject.
        assert source.read_snapshot() is None
        assert source.lines_decoded == 3
        assert source.lines_rejected == 2
    finally:
        source.stop()

    # After reconnect, partial buffer from prior session was cleared.
    chunks[:] = [b"0,55,44,1,2,3,4,5,6,7,8\n"]
    source.start()
    try:
        reconnected = source.read_snapshot()
        assert reconnected is not None and reconnected.attention == 55
    finally:
        source.stop()


# --- F04: EegFrame invariants, channel roles, immutability, Muse AUX, serialization ---


def test_f04_eeg_frame_rejects_duplicate_names_and_enforces_immutability() -> None:
    t = np.arange(16, dtype=np.float64) / 256.0
    samples = np.ones((2, 16), dtype=np.float64)

    with pytest.raises(ValueError, match="unique"):
        EegFrame(samples, t, ("AF7", "AF7"), 256.0, "test", "d1")
    with pytest.raises(ValueError, match="unique"):
        EegFrame(samples, t, ("AF7", "af7"), 256.0, "test", "d1")
    with pytest.raises(ValueError, match="non-empty"):
        EegFrame(samples, t, ("AF7", "   "), 256.0, "test", "d1")
    with pytest.raises(ValueError, match="channel_roles"):
        EegFrame(samples, t, ("AF7", "AF8"), 256.0, "test", "d1", channel_roles=(ChannelRole.EEG,))
    with pytest.raises(ValueError, match="units"):
        EegFrame(samples, t, ("AF7", "AF8"), 256.0, "test", "d1", units=" ")

    frame = EegFrame(samples, t, ("AF7", "AF8"), 256.0, "test", "d1", units="uV")
    # Mutating caller arrays must not affect the frozen EegFrame.
    samples[0, 0] = 999_999.0
    t[0] = 999_999.0
    assert frame.samples[0, 0] == 1.0
    assert frame.timestamps_monotonic_s[0] == 0.0
    # In-place mutation of frame arrays raises ValueError.
    with pytest.raises(ValueError, match="read-only"):
        frame.samples[0, 0] = 5.0
    with pytest.raises(ValueError, match="read-only"):
        frame.timestamps_monotonic_s[0] = 5.0


def test_f04_muse_lsl_flat_aux_does_not_poison_eeg_quality_or_faa(monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = muse_mu02_lsl_config(include_aux=True)
    assert cfg.channel_roles == (
        ChannelRole.EEG,
        ChannelRole.EEG,
        ChannelRole.EEG,
        ChannelRole.EEG,
        ChannelRole.AUX,
    )
    assert cfg.units == "uV"

    # Simulate LSL pulling 4 clean 10 Hz EEG channels + 1 flat zero Right AUX channel.
    n = 512
    t = np.arange(n, dtype=np.float64) / 256.0
    eeg4 = [
        10.0 * np.sin(2.0 * np.pi * 10.0 * t),  # TP9
        10.0 * np.sin(2.0 * np.pi * 10.0 * t),  # AF7
        20.0 * np.sin(2.0 * np.pi * 10.0 * t),  # AF8 (2x amp -> ln(4))
        10.0 * np.sin(2.0 * np.pi * 10.0 * t),  # TP10
    ]
    aux_flat = np.zeros(n, dtype=np.float64)
    chunk_samples = np.column_stack([*eeg4, aux_flat]).tolist()
    chunk_ts = t.tolist()

    class FakeInlet:
        def __init__(self, stream_info: object, processing_flags: int = 0) -> None:
            pass

        def pull_chunk(self, timeout: float = 0.0, max_samples: int = 512) -> tuple[list[list[float]], list[float]]:
            return chunk_samples, chunk_ts

    pylsl_mod = types.ModuleType("pylsl")
    pylsl_mod.StreamInlet = FakeInlet  # type: ignore[attr-defined]
    pylsl_mod.resolve_byprop = lambda prop, val, timeout=3.0: [object()]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pylsl", pylsl_mod)

    source = LslEegSource(cfg)
    assert source.capabilities.frontal_asymmetry_possible is False
    source.start()
    try:
        frame = source.read_frame(512)
    finally:
        source.stop()

    assert frame is not None
    assert frame.units == "uV"
    assert frame.channel_roles == cfg.channel_roles
    # Flat Right AUX must NOT reject the 4 valid EEG channels.
    quality = assess_eeg_quality(frame, EegQualityConfig(min_duration_s=2.0))
    assert quality.passed is True
    assert quality.flags == ()

    faa = frontal_alpha_asymmetry(frame, left_channel="AF7", right_channel="AF8")
    assert faa.status == MetricStatus.AVAILABLE
    assert faa.value == pytest.approx(np.log(4.0), abs=0.05)

    # Requesting EEG band_power on an AUX channel is refused explicitly.
    aux_bp = band_power(frame, "Right AUX", ALPHA)
    assert aux_bp.status == MetricStatus.INVALID_INPUT
    assert "aux" in str(aux_bp.reason).lower()

    # A frame containing ONLY non-EEG channels must fail quality gates.
    aux_only = EegFrame(
        samples=np.ones((1, n)),
        timestamps_monotonic_s=t,
        channel_names=("Right AUX",),
        sampling_rate_hz=256.0,
        source="lsl",
        device_id="d1",
        channel_roles=(ChannelRole.AUX,),
    )
    aux_only_q = assess_eeg_quality(aux_only)
    assert aux_only_q.passed is False
    assert "no_eeg_channels" in aux_only_q.flags


def test_f04_lsl_capabilities_ignore_non_eeg_f3_f4_and_serialization_roundtrips(tmp_path: Path) -> None:
    cfg = LslEegConfig(
        channel_names=("F3", "F4"),
        sampling_rate_hz=256.0,
        channel_roles=(ChannelRole.AUX, ChannelRole.EEG),
        units="uV",
    )
    assert LslEegSource(cfg).capabilities.frontal_asymmetry_possible is False

    t = np.arange(16, dtype=np.float64) / 256.0
    frame = EegFrame(
        samples=np.vstack([np.sin(t), np.zeros_like(t)]),
        timestamps_monotonic_s=t,
        channel_names=("AF7", "Right AUX"),
        sampling_rate_hz=256.0,
        source="lsl",
        device_id="muse-lsl",
        channel_roles=(ChannelRole.EEG, ChannelRole.AUX),
        units="uV",
    )
    meta = ExportMetadata("a" * 64, "0.1.0", (), None, ("eeg_raw",))
    text = dumps(frame, meta)
    restored = loads(text)
    assert isinstance(restored, EegFrame)
    assert restored.channel_roles == (ChannelRole.EEG, ChannelRole.AUX)
    assert restored.units == "uV"
    assert dumps(restored, meta) == text

    # Legacy v1 JSON without channel_roles/units still deserializes cleanly with defaults.
    legacy = json.loads(text)
    del legacy["data"]["channel_roles"]
    del legacy["data"]["units"]
    legacy_restored = loads(json.dumps(legacy))
    assert isinstance(legacy_restored, EegFrame)
    assert legacy_restored.channel_roles == (ChannelRole.EEG, ChannelRole.EEG)
    assert legacy_restored.units == "unspecified"

    # read_eeg_log also preserves channel_roles and units from raw JSON dicts.
    log_path = tmp_path / "eeg.json"
    log_path.write_text(text, encoding="utf-8")
    loaded = read_eeg_log(log_path, window_s=1.0)
    assert len(loaded) == 1
    assert loaded[0].channel_roles == (ChannelRole.EEG, ChannelRole.AUX)
    assert loaded[0].units == "uV"

    # Invalid serialized channel_roles / units fail with ConfigurationError.
    bad_role = json.loads(text)
    bad_role["data"]["channel_roles"] = ["eeg", "bogus_role"]
    with pytest.raises(ConfigurationError):
        loads(json.dumps(bad_role))


def test_pr1_self_review_brainflow_default_units_multiboard_and_metadata_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    # Generic BrainFlowConfig defaults to explicit 'unspecified' units rather than assuming microvolts.
    assert BrainFlowConfig(board_id="CYTON_BOARD").units == "unspecified"

    # Verify non-8-channel board rows (e.g. 16-channel Cyton+Daisy or non-contiguous rows).
    _install_fake_cyton(monkeypatch, eeg_rows=[1, 2, 3, 4, 9, 10, 11, 12])
    source = BrainFlowEegSource(
        BrainFlowConfig(
            board_id="CYTON_BOARD",
            channel_labels={4: "F3", 5: "F4"},
            channel_index_mode="eeg_ordinal",
        )
    )
    source.start()
    try:
        frame = source.read_frame(500)
    finally:
        source.stop()
    assert frame is not None
    assert frame.units == "unspecified"
    assert frame.channel_names[4:6] == ("F3", "F4")

    # EegFrame defensively copies metadata so caller dict mutations do not leak into the frame.
    caller_meta = {"session": "s1"}
    t = np.arange(8, dtype=np.float64) / 256.0
    isolated = EegFrame(np.ones((1, 8)), t, ("TP9",), 256.0, "test", "d1", metadata=caller_meta)
    caller_meta["session"] = "mutated"
    assert isolated.metadata["session"] == "s1"


def test_pr1_self_review_arduino_buffer_overflow_recovers_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    chunks = [
        b"X" * 120,  # exceeds max_buffer_bytes=64 with no newline
        b"Y" * 40 + b"\n0,42,33,1,2,3,4,5,6,7,8\n",  # terminates overlong line, followed by valid line
    ]

    class FakePort:
        def __init__(self, port: str, baud: int, timeout: float = 0.0) -> None:
            self._chunks = list(chunks)

        @property
        def in_waiting(self) -> int:
            return len(self._chunks[0]) if self._chunks else 0

        def read(self, n: int) -> bytes:
            return self._chunks.pop(0) if self._chunks else b""

        def close(self) -> None:
            pass

    serial_mod = types.ModuleType("serial")
    serial_mod.Serial = FakePort  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "serial", serial_mod)

    source = ArduinoBrainSerialSource(ArduinoBrainSerialConfig(port="/dev/ttyACM0", max_buffer_bytes=64))
    source.start()
    try:
        assert source.read_snapshot() is None
        assert source.lines_rejected == 1
        # Next poll finishes discarding the overlong line and decodes the clean line immediately after it.
        recovered = source.read_snapshot()
        assert recovered is not None
        assert recovered.attention == 42
        assert source.lines_decoded == 1
        assert source.lines_rejected == 1
    finally:
        source.stop()


def test_audio_diagnostics_envelope_sustain_isolation_and_safety_cap() -> None:
    import importlib.util

    diag_path = Path(__file__).resolve().parents[1] / "examples" / "diagnostics" / "audio_diagnostics.py"
    spec = importlib.util.spec_from_file_location("audio_diagnostics", diag_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    fs = 48_000
    env = mod.raised_cosine_envelope(fs, fs, ramp_s=0.05)
    assert env[0] == pytest.approx(0.0, abs=1e-12)
    assert env[-1] == pytest.approx(0.0, abs=1e-12)
    # Mid-tone sustain must be flat 1.0 (catching the prior sin(pi*1.0)==0 bug).
    assert np.allclose(env[int(0.1 * fs) : int(0.9 * fs)], 1.0)

    left = mod.synthesize_stereo_tone("left_only", duration_s=0.5, sample_rate_hz=fs, amplitude=0.06)
    right = mod.synthesize_stereo_tone("right_only", duration_s=0.5, sample_rate_hz=fs, amplitude=0.06)
    binaural = mod.synthesize_stereo_tone("binaural", duration_s=1.0, sample_rate_hz=fs, carrier_hz=400.0, beat_hz=7.0)
    monaural = mod.synthesize_stereo_tone("monaural", duration_s=0.5, sample_rate_hz=fs, amplitude=0.06)

    assert left.shape == (24_000, 2)
    assert float(np.max(np.abs(left[:, 0]))) == pytest.approx(0.06, abs=1e-3)
    assert float(np.max(np.abs(left[:, 1]))) == 0.0
    assert float(np.max(np.abs(right[:, 0]))) == 0.0
    assert float(np.max(np.abs(right[:, 1]))) == pytest.approx(0.06, abs=1e-3)
    np.testing.assert_array_equal(monaural[:, 0], monaural[:, 1])

    # Verify binaural spectral peaks sit at 400 Hz (L) and 407 Hz (R).
    freqs = np.fft.rfftfreq(binaural.shape[0], 1.0 / fs)
    peak_l = freqs[int(np.argmax(np.abs(np.fft.rfft(binaural[:, 0]))))]
    peak_r = freqs[int(np.argmax(np.abs(np.fft.rfft(binaural[:, 1]))))]
    assert peak_l == pytest.approx(400.0, abs=1.0)
    assert peak_r == pytest.approx(407.0, abs=1.0)

    # Hard hearing-safety cap rejects excessive digital amplitudes.
    with pytest.raises(ValueError, match="hearing safety"):
        mod.synthesize_stereo_tone("binaural", amplitude=0.5)
