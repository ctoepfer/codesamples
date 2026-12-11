# SPDX-License-Identifier: Apache-2.0
"""Optional BrainFlow adapter for OpenBCI and other BrainFlow-supported boards."""

from __future__ import annotations

import time
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

from packscope.devices.base import DeviceCapabilities
from packscope.errors import ConfigurationError, OptionalDependencyError
from packscope.models import ChannelRole, ClockDomain, ClockSyncObservation, EegFrame
from packscope.privacy import ConsentScope, SessionConsent, authorize_capture


@dataclass(frozen=True, slots=True)
class BrainFlowConfig:
    """Connection settings passed to BrainFlow without importing it at package import time.

    channel_index_mode:
        ``"board_row"`` (default): keys in ``channel_labels`` are BrainFlow board data-row
        indices returned by ``BoardShim.get_eeg_channels(board_id)`` (e.g. rows ``1..8`` on
        Cyton, because row ``0`` is the package counter).
        ``"eeg_ordinal"``: keys in ``channel_labels`` are 0-based ordinal positions within
        ``BoardShim.get_eeg_channels(board_id)`` (e.g. ``0`` = first EEG channel, ``1`` =
        second EEG channel).
    """

    board_id: str
    serial_port: str | None = None
    mac_address: str | None = None
    ip_address: str | None = None
    ip_port: int | None = None
    timeout_s: int = 15
    channel_labels: dict[int, str] = field(default_factory=dict)
    device_id: str = "brainflow-device"
    serial_number: str | None = None
    channel_index_mode: Literal["board_row", "eeg_ordinal"] = "board_row"
    units: str = "unspecified"

    def __post_init__(self) -> None:
        if self.channel_index_mode not in ("board_row", "eeg_ordinal"):
            raise ConfigurationError(
                f"Unknown channel_index_mode '{self.channel_index_mode}'. Use 'board_row' or 'eeg_ordinal'."
            )
        if not isinstance(self.units, str) or not self.units.strip():
            raise ConfigurationError("units must be a non-empty string.")
        cleaned: dict[int, str] = {}
        seen_upper: set[str] = set()
        for key, label in self.channel_labels.items():
            if type(key) is not int or key < 0:
                raise ConfigurationError(f"Channel index must be a non-negative integer, got {key!r}.")
            if not isinstance(label, str) or not label.strip():
                raise ConfigurationError(f"Channel label for index {key} must be a non-empty string.")
            canonical = label.strip().upper()
            if canonical in seen_upper:
                raise ConfigurationError(f"Duplicate channel label '{label.strip()}' in BrainFlowConfig.")
            seen_upper.add(canonical)
            cleaned[key] = label.strip()
        object.__setattr__(self, "channel_labels", cleaned)
        object.__setattr__(self, "units", self.units.strip())


class BrainFlowEegSource:
    """Acquire raw EEG blocks and normalized metadata from a BrainFlow board.

    The caller must supply physical channel labels for location-dependent analyses.
    No channel index is ever silently treated as F3 or F4.
    """

    def __init__(self, config: BrainFlowConfig) -> None:
        self._config = config
        self._board: Any | None = None
        self._board_id: int | None = None
        self._clock_offset_s: float | None = None
        self._sampling_rate_hz: float | None = None
        self._eeg_channels: tuple[int, ...] | None = None
        self._resolved_channel_names: tuple[str, ...] | None = None
        self._clock_observations: list[ClockSyncObservation] = []
        self._last_frame_end_s: float | None = None

    @property
    def clock_observations(self) -> tuple[ClockSyncObservation, ...]:
        """Recorded wall-to-monotonic clock observations for offline drift auditing."""
        return tuple(self._clock_observations)

    @property
    def capabilities(self) -> DeviceCapabilities:
        if self._resolved_channel_names is None:
            return DeviceCapabilities(
                source_name="brainflow",
                raw_eeg=True,
                frontal_asymmetry_possible=False,
                has_signal_quality=False,
                sample_rate_hz=self._sampling_rate_hz,
                notes=(
                    "Channel locations must be explicitly mapped in BrainFlowConfig.",
                    "Start the source to verify mapped EEG channels against board metadata before relying on "
                    "frontal_asymmetry_possible.",
                ),
            )
        labels = {name.upper() for name in self._resolved_channel_names}
        return DeviceCapabilities(
            source_name="brainflow",
            raw_eeg=True,
            frontal_asymmetry_possible={"F3", "F4"}.issubset(labels),
            has_signal_quality=False,
            sample_rate_hz=self._sampling_rate_hz,
            notes=("Channel locations verified against BrainFlow board EEG rows.",),
        )

    def _resolve_channel_names(self, eeg_channels: list[int]) -> tuple[str, ...]:
        if not eeg_channels:
            raise ConfigurationError("The configured BrainFlow board has no EEG channels.")
        if self._config.channel_index_mode == "board_row":
            valid_rows = set(eeg_channels)
            invalid = sorted(set(self._config.channel_labels) - valid_rows)
            if invalid:
                raise ConfigurationError(
                    f"Configured board_row channel_labels {invalid} are not EEG rows for {self._config.board_id} "
                    f"(valid EEG board rows: {eeg_channels}). Use board row indices or set "
                    "channel_index_mode='eeg_ordinal'."
                )
            names = tuple(self._config.channel_labels.get(row, f"EEG_{row}") for row in eeg_channels)
        else:
            invalid = sorted(idx for idx in self._config.channel_labels if not 0 <= idx < len(eeg_channels))
            if invalid:
                raise ConfigurationError(
                    f"Configured eeg_ordinal channel_labels {invalid} are out of range for {self._config.board_id} "
                    f"({len(eeg_channels)} EEG channels: 0..{len(eeg_channels) - 1})."
                )
            names = tuple(
                self._config.channel_labels.get(ordinal, f"EEG_{row}") for ordinal, row in enumerate(eeg_channels)
            )
        if len({name.upper() for name in names}) != len(names):
            raise ConfigurationError(
                f"Resolved BrainFlow channel names are not unique: {names}. Avoid colliding with default 'EEG_<row>' "
                "labels."
            )
        return names

    def start(self, *, consent: SessionConsent | None = None, require_consent: bool = False) -> None:
        """Connect to the board and begin buffered acquisition."""
        if self._board is not None:
            raise ConfigurationError("The BrainFlow source is already running.")
        authorize_capture(consent, ConsentScope.EEG_RAW, required=require_consent)
        try:
            from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams
        except ImportError as error:
            raise OptionalDependencyError("brainflow", "brainflow") from error

        try:
            board_identifier = getattr(BoardIds, self._config.board_id)
            board_id = int(board_identifier.value)
        except AttributeError as error:
            raise ConfigurationError(
                f"Unknown BrainFlow board_id '{self._config.board_id}'. "
                "Use a BoardIds enum member such as 'CYTON_BOARD'."
            ) from error

        eeg_channels = list(BoardShim.get_eeg_channels(board_id))
        resolved_names = self._resolve_channel_names(eeg_channels)

        parameters = BrainFlowInputParams()
        for name in ("serial_port", "mac_address", "serial_number", "ip_address", "ip_port", "timeout"):
            configured_name = "timeout_s" if name == "timeout" else name
            value = getattr(self._config, configured_name)
            if value is not None:
                setattr(parameters, name, value)

        board = BoardShim(board_id, parameters)
        try:
            board.prepare_session()
            board.start_stream()
        except Exception:
            with suppress(Exception):
                board.release_session()
            raise

        self._board = board
        self._board_id = board_id
        self._eeg_channels = tuple(eeg_channels)
        self._resolved_channel_names = resolved_names
        self._sampling_rate_hz = float(BoardShim.get_sampling_rate(board_id))
        # BrainFlow timestamps are wall-clock seconds. Anchor them to the local
        # monotonic domain and preserve paired observations for drift auditing.
        now_mono = time.monotonic()
        self._clock_offset_s = now_mono - time.time()
        self._clock_observations = [
            ClockSyncObservation(
                source_clock="brainflow_wallclock",
                target_clock=ClockDomain.HOST_MONOTONIC,
                observed_at_monotonic_s=now_mono,
                offset_s=self._clock_offset_s,
                method="startup_wall_monotonic_anchor",
            )
        ]
        self._last_frame_end_s = None

    def stop(self) -> None:
        """Stop acquisition and release the native board session."""
        if self._board is None:
            return
        try:
            self._board.stop_stream()
        finally:
            self._board.release_session()
            self._board = None
            self._board_id = None
            self._sampling_rate_hz = None
            self._clock_offset_s = None
            self._eeg_channels = None
            self._resolved_channel_names = None
            self._last_frame_end_s = None

    def read_frame(self, max_samples: int) -> EegFrame | None:
        """Return up to max_samples currently buffered by BrainFlow."""
        if (
            self._board is None
            or self._board_id is None
            or self._sampling_rate_hz is None
            or self._eeg_channels is None
            or self._resolved_channel_names is None
        ):
            raise ConfigurationError("Call start() before reading from BrainFlow.")
        if max_samples <= 0:
            raise ConfigurationError("max_samples must be positive.")

        from brainflow.board_shim import BoardShim

        available = self._board.get_board_data_count()
        if available <= 0:
            return None
        data = self._board.get_board_data(min(max_samples, available))
        timestamp_channel = BoardShim.get_timestamp_channel(self._board_id)

        samples = np.asarray(data[list(self._eeg_channels), :], dtype=np.float64)
        wall_timestamps = np.asarray(data[timestamp_channel, :], dtype=np.float64)
        now_mono = time.monotonic()
        live_offset = now_mono - time.time()
        assert self._clock_offset_s is not None
        drift_s = live_offset - self._clock_offset_s
        self._clock_observations.append(
            ClockSyncObservation(
                source_clock="brainflow_wallclock",
                target_clock=ClockDomain.HOST_MONOTONIC,
                observed_at_monotonic_s=now_mono,
                offset_s=live_offset,
                method="read_wall_monotonic_sample",
                residual_s=drift_s,
            )
        )
        quality_flags: tuple[str, ...] = ()
        if np.any(wall_timestamps <= 0.0):
            # Some boards may not populate a timestamp row. Retain raw values and
            # synthesize non-overlapping host monotonic timing explicitly.
            step = 1.0 / self._sampling_rate_hz
            timestamps = now_mono - np.arange(samples.shape[1] - 1, -1, -1) * step
            if self._last_frame_end_s is not None and float(timestamps[0]) <= self._last_frame_end_s:
                shift = (self._last_frame_end_s + step) - float(timestamps[0])
                timestamps = timestamps + shift
            timestamp_origin = "host_estimate"
            clock_domain = ClockDomain.HOST_ESTIMATE
            quality_flags = ("clock_reconstructed_from_host",)
        else:
            timestamps = wall_timestamps + float(self._clock_offset_s)
            timestamp_origin = "brainflow_wallclock_mapped_to_monotonic"
            clock_domain = ClockDomain.BRAINFLOW_WALL_MAPPED

        self._last_frame_end_s = float(timestamps[-1])
        return EegFrame(
            samples=samples,
            timestamps_monotonic_s=timestamps,
            channel_names=self._resolved_channel_names,
            sampling_rate_hz=self._sampling_rate_hz,
            source="brainflow",
            device_id=self._config.device_id,
            quality_flags=quality_flags,
            metadata={
                "timestamp_origin": timestamp_origin,
                "board_id": self._config.board_id,
                "units": self._config.units,
                "channel_index_mode": self._config.channel_index_mode,
                "clock_offset_s": float(self._clock_offset_s),
                "clock_drift_s": float(drift_s),
            },
            channel_roles=(ChannelRole.EEG,) * len(self._resolved_channel_names),
            units=self._config.units,
            clock_domain=clock_domain,
            raw_timestamps_s=wall_timestamps,
            host_received_monotonic_s=now_mono,
        )
