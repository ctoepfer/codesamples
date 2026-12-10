# SPDX-License-Identifier: Apache-2.0
"""Muse MU-02 adapter tests using an in-process BrainFlow stand-in (no hardware, no BLE)."""

from __future__ import annotations

import enum
import sys
import types

import numpy as np
import pytest

from packscope.analysis import frontal_alpha_asymmetry
from packscope.devices import EegSource, MuseMu02Config, MuseMu02Source, muse_mu02_lsl_config
from packscope.errors import ConfigurationError, OptionalDependencyError
from packscope.models import MetricStatus

SAMPLE_RATE = 256
# BrainFlow's Muse 2016 layout: row 0 package counter, rows 1-4 EEG, then timestamp.
EEG_ROWS = [1, 2, 3, 4]
TIMESTAMP_ROW = 5


class _FakeBoardIds(enum.Enum):
    MUSE_2016_BOARD = 41
    MUSE_2016_BLED_BOARD = 42


def _install_fake_brainflow(
    monkeypatch: pytest.MonkeyPatch,
    *,
    eeg_names: str = "TP9,AF7,AF8,TP10",
    data: np.ndarray | None = None,
) -> dict[str, object]:
    record: dict[str, object] = {}

    class FakeParams:
        pass

    class FakeBoardShim:
        def __init__(self, board_id: int, params: FakeParams) -> None:
            record["board_id"] = board_id
            record["params"] = vars(params).copy()
            self._data = data

        @staticmethod
        def get_eeg_channels(board_id: int) -> list[int]:
            return list(EEG_ROWS)

        @staticmethod
        def get_eeg_names(board_id: int) -> list[str]:
            return eeg_names.split(",") if eeg_names else []

        @staticmethod
        def get_timestamp_channel(board_id: int) -> int:
            return TIMESTAMP_ROW

        @staticmethod
        def get_sampling_rate(board_id: int) -> int:
            return SAMPLE_RATE

        def prepare_session(self) -> None:
            record["prepared"] = True

        def start_stream(self) -> None:
            record["streaming"] = True

        def stop_stream(self) -> None:
            record["streaming"] = False

        def release_session(self) -> None:
            record["released"] = True

        def get_board_data_count(self) -> int:
            return 0 if self._data is None else self._data.shape[1]

        def get_board_data(self, count: int) -> np.ndarray:
            assert self._data is not None
            return self._data[:, :count]

    board_shim = types.ModuleType("brainflow.board_shim")
    board_shim.BoardIds = _FakeBoardIds  # type: ignore[attr-defined]
    board_shim.BoardShim = FakeBoardShim  # type: ignore[attr-defined]
    board_shim.BrainFlowInputParams = FakeParams  # type: ignore[attr-defined]
    package = types.ModuleType("brainflow")
    package.board_shim = board_shim  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "brainflow", package)
    monkeypatch.setitem(sys.modules, "brainflow.board_shim", board_shim)
    return record


def _board_data(seconds: float = 4.0, af8_gain: float = 2.0) -> np.ndarray:
    count = int(seconds * SAMPLE_RATE)
    t = np.arange(count) / SAMPLE_RATE
    rng = np.random.default_rng(7)
    data = np.zeros((TIMESTAMP_ROW + 1, count))
    data[0] = np.arange(count) % 256
    base = 20.0 * np.sin(2 * np.pi * 10 * t)
    for row, gain in zip(EEG_ROWS, (1.0, 1.0, af8_gain, 1.0), strict=True):
        data[row] = gain * base + rng.normal(0.0, 1.0, count)
    data[TIMESTAMP_ROW] = 1_700_000_000.0 + t
    return data


def test_source_satisfies_eeg_protocol_and_declares_no_f3_f4() -> None:
    source = MuseMu02Source()
    assert isinstance(source, EegSource)
    capabilities = source.capabilities
    assert capabilities.raw_eeg is True
    assert capabilities.frontal_asymmetry_possible is False
    assert capabilities.sample_rate_hz == 256.0
    assert any("AF7/AF8" in note for note in capabilities.notes)


def test_native_ble_frame_is_labelled_with_fixed_montage(monkeypatch: pytest.MonkeyPatch) -> None:
    record = _install_fake_brainflow(monkeypatch, data=_board_data())
    source = MuseMu02Source(MuseMu02Config(device_name="Muse-1A2B"))
    source.start()
    try:
        frame = source.read_frame(max_samples=2_000)
    finally:
        source.stop()

    assert record["board_id"] == 41
    assert record["params"]["serial_number"] == "Muse-1A2B"
    assert record["released"] is True
    assert frame is not None
    assert frame.channel_names == ("TP9", "AF7", "AF8", "TP10")
    assert frame.samples.shape == (4, 1024)
    assert frame.sampling_rate_hz == 256.0
    assert frame.source == "muse_mu02"
    assert frame.units == "uV"
    assert frame.channel_roles is not None and all(r.value == "eeg" for r in frame.channel_roles)
    assert frame.metadata["reference"] == "Fpz"
    assert frame.metadata["connection"] == "native_ble"
    assert frame.metadata["timestamp_origin"] == "brainflow_wallclock_mapped_to_monotonic"


def test_bled112_uses_dongle_board_and_requires_serial_port(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ConfigurationError, match="serial_port"):
        MuseMu02Config(connection="bled112")

    record = _install_fake_brainflow(monkeypatch)
    source = MuseMu02Source(MuseMu02Config(connection="bled112", serial_port="/dev/ttyACM0"))
    source.start()
    source.stop()
    assert record["board_id"] == 42
    assert record["params"]["serial_port"] == "/dev/ttyACM0"


def test_refuses_unexpected_channel_layout(monkeypatch: pytest.MonkeyPatch) -> None:
    record = _install_fake_brainflow(monkeypatch, eeg_names="AF7,TP9,AF8,TP10")
    with pytest.raises(ConfigurationError, match="Refusing to guess"):
        MuseMu02Source().start()
    assert "prepared" not in record


def test_missing_brainflow_raises_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "brainflow", None)
    monkeypatch.setitem(sys.modules, "brainflow.board_shim", None)
    with pytest.raises(OptionalDependencyError, match=r"packscope\[brainflow\]"):
        MuseMu02Source().start()


def test_read_before_start_and_double_start(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_brainflow(monkeypatch)
    source = MuseMu02Source()
    with pytest.raises(ConfigurationError, match="start"):
        source.read_frame(10)
    source.start()
    with pytest.raises(ConfigurationError, match="already running"):
        source.start()
    assert source.read_frame(10) is None
    source.stop()
    source.stop()  # idempotent


def test_default_faa_is_unavailable_but_explicit_af7_af8_is_labelled(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_brainflow(monkeypatch, data=_board_data(af8_gain=2.0))
    source = MuseMu02Source()
    source.start()
    try:
        frame = source.read_frame(max_samples=2_000)
    finally:
        source.stop()
    assert frame is not None

    assert frontal_alpha_asymmetry(frame).status == MetricStatus.INSUFFICIENT_CHANNELS

    lateral = frontal_alpha_asymmetry(frame, left_channel="AF7", right_channel="AF8")
    assert lateral.status == MetricStatus.AVAILABLE
    assert lateral.details["left_channel"] == "AF7"
    assert lateral.details["right_channel"] == "AF8"
    # AF8 carries twice the alpha amplitude, so ln(power ratio) is about ln(4).
    assert lateral.value == pytest.approx(np.log(4.0), abs=0.1)


def test_lsl_config_matches_muselsl_schema() -> None:
    config = muse_mu02_lsl_config(stream_name="Muse-1A2B")
    assert config.channel_names == ("TP9", "AF7", "AF8", "TP10", "Right AUX")
    assert config.sampling_rate_hz == 256.0
    assert config.stream_name == "Muse-1A2B"
    assert muse_mu02_lsl_config(include_aux=False).channel_names == ("TP9", "AF7", "AF8", "TP10")
