# SPDX-License-Identifier: Apache-2.0
"""Optional LSL adapter for streams already synchronized through Lab Streaming Layer."""

from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np

from packscope.devices.base import DeviceCapabilities
from packscope.errors import ConfigurationError, OptionalDependencyError
from packscope.models import ChannelRole, ClockDomain, ClockSyncObservation, EegFrame
from packscope.privacy import ConsentScope, SessionConsent, authorize_capture


@dataclass(frozen=True, slots=True)
class LslEegConfig:
    """Stable schema required to interpret a discovered LSL EEG stream."""

    channel_names: tuple[str, ...]
    sampling_rate_hz: float
    stream_name: str | None = None
    stream_type: str = "EEG"
    source_id: str = "lsl-eeg"
    timeout_s: float = 3.0
    channel_roles: tuple[ChannelRole, ...] | None = None
    units: str = "unspecified"
    map_to_host_monotonic: bool = False

    def __post_init__(self) -> None:
        if not self.channel_names or any(not isinstance(n, str) or not n.strip() for n in self.channel_names):
            raise ConfigurationError("LslEegConfig channel_names must be non-empty strings.")
        if len({n.strip().upper() for n in self.channel_names}) != len(self.channel_names):
            raise ConfigurationError("LslEegConfig channel_names must be unique (case-insensitive).")
        if self.channel_roles is None:
            roles = tuple(ChannelRole.EEG for _ in self.channel_names)
        else:
            if len(self.channel_roles) != len(self.channel_names):
                raise ConfigurationError("LslEegConfig channel_roles must match channel_names in length.")
            roles = tuple(ChannelRole(r) for r in self.channel_roles)
        if not isinstance(self.units, str) or not self.units.strip():
            raise ConfigurationError("LslEegConfig units must be a non-empty string.")
        object.__setattr__(self, "channel_roles", roles)
        object.__setattr__(self, "units", self.units.strip())


class LslEegSource:
    """Pull raw EEG chunks from exactly one discovered LSL stream."""

    def __init__(self, config: LslEegConfig) -> None:
        self._config = config
        self._inlet: object | None = None
        self._clock_observations: list[ClockSyncObservation] = []

    @property
    def clock_observations(self) -> tuple[ClockSyncObservation, ...]:
        """Recorded LSL time_correction() observations for offline alignment."""
        return tuple(self._clock_observations)

    @property
    def capabilities(self) -> DeviceCapabilities:
        roles = self._config.channel_roles or (ChannelRole.EEG,) * len(self._config.channel_names)
        eeg_labels = {
            name.upper()
            for name, role in zip(self._config.channel_names, roles, strict=True)
            if role == ChannelRole.EEG
        }
        return DeviceCapabilities(
            source_name="lsl",
            raw_eeg=True,
            frontal_asymmetry_possible={"F3", "F4"}.issubset(eeg_labels),
            has_signal_quality=False,
            sample_rate_hz=self._config.sampling_rate_hz,
            notes=("LSL clock correction should be retained in the recording provenance.",),
        )

    def start(self, *, consent: SessionConsent | None = None, require_consent: bool = False) -> None:
        """Resolve an unambiguous stream by name or type and validate declared metadata."""
        if self._inlet is not None:
            raise ConfigurationError("The LSL source is already running.")
        authorize_capture(consent, ConsentScope.EEG_RAW, required=require_consent)
        try:
            from pylsl import StreamInlet, resolve_byprop
        except ImportError as error:
            raise OptionalDependencyError("pylsl", "lsl") from error

        property_name = "name" if self._config.stream_name else "type"
        property_value = self._config.stream_name or self._config.stream_type
        streams = resolve_byprop(property_name, property_value, timeout=self._config.timeout_s)
        if len(streams) != 1:
            raise ConfigurationError(
                f"Expected exactly one LSL stream where {property_name}='{property_value}', "
                f"found {len(streams)}. Use a unique name or isolate the network."
            )
        stream = streams[0]
        if hasattr(stream, "channel_count"):
            reported_ch = int(stream.channel_count())
            if reported_ch > 0 and reported_ch != len(self._config.channel_names):
                raise ConfigurationError(
                    f"LSL stream reports {reported_ch} channel(s), expected {len(self._config.channel_names)}."
                )
        if hasattr(stream, "nominal_srate"):
            reported_rate = float(stream.nominal_srate())
            tolerance_hz = 0.01 * self._config.sampling_rate_hz
            if reported_rate > 0 and abs(reported_rate - self._config.sampling_rate_hz) > tolerance_hz:
                raise ConfigurationError(
                    f"LSL stream reports nominal_srate={reported_rate} Hz, expected {self._config.sampling_rate_hz} Hz."
                )
        self._inlet = StreamInlet(stream, processing_flags=0)
        self._clock_observations = []

    def stop(self) -> None:
        """Drop the inlet; pylsl closes it when its reference is released."""
        self._inlet = None

    def read_frame(self, max_samples: int) -> EegFrame | None:
        """Pull an immediately available chunk without blocking the presentation loop."""
        if self._inlet is None:
            raise ConfigurationError("Call start() before reading from LSL.")
        if max_samples <= 0:
            raise ConfigurationError("max_samples must be positive.")
        samples, timestamps = self._inlet.pull_chunk(timeout=0.0, max_samples=max_samples)  # type: ignore[union-attr]
        if not samples:
            return None
        now_mono = time.monotonic()
        array = np.asarray(samples, dtype=np.float64)
        if array.ndim != 2 or array.shape[1] != len(self._config.channel_names):
            raise ConfigurationError("LSL sample width does not match configured channel_names.")

        raw_ts = np.asarray(timestamps, dtype=np.float64)
        time_corr: float | None = None
        if hasattr(self._inlet, "time_correction"):
            try:
                time_corr = float(self._inlet.time_correction(timeout=0.0))  # type: ignore[union-attr]
            except TypeError:
                time_corr = float(self._inlet.time_correction())  # type: ignore[union-attr]
            self._clock_observations.append(
                ClockSyncObservation(
                    source_clock="lsl_sender",
                    target_clock="lsl_local",
                    observed_at_monotonic_s=now_mono,
                    offset_s=time_corr,
                    method="lsl_time_correction",
                )
            )

        mapped_ts = raw_ts
        clock_domain = ClockDomain.LSL_SENDER_UNCORRECTED
        timestamp_origin = "lsl_sender_uncorrected"
        metadata: dict[str, str | int | float | bool] = {"units": self._config.units}
        if time_corr is not None:
            metadata["lsl_time_correction_s"] = time_corr

        if self._config.map_to_host_monotonic:
            try:
                from pylsl import local_clock
            except ImportError as error:
                raise OptionalDependencyError("pylsl", "lsl") from error
            if time_corr is None:
                raise ConfigurationError("Cannot map LSL timestamps to host_monotonic without time_correction().")
            host_offset = now_mono - float(local_clock())
            total_offset = time_corr + host_offset
            mapped_ts = raw_ts + total_offset
            clock_domain = ClockDomain.LSL_MAPPED
            timestamp_origin = "lsl_mapped_to_host_monotonic"
            metadata["lsl_to_host_offset_s"] = total_offset
            self._clock_observations.append(
                ClockSyncObservation(
                    source_clock="lsl_sender",
                    target_clock=ClockDomain.HOST_MONOTONIC,
                    observed_at_monotonic_s=now_mono,
                    offset_s=total_offset,
                    method="lsl_time_correction_plus_local_clock_anchor",
                )
            )

        metadata["timestamp_origin"] = timestamp_origin
        return EegFrame(
            samples=array.T,
            timestamps_monotonic_s=mapped_ts,
            channel_names=self._config.channel_names,
            sampling_rate_hz=self._config.sampling_rate_hz,
            source="lsl",
            device_id=self._config.source_id,
            metadata=metadata,
            channel_roles=self._config.channel_roles,
            units=self._config.units,
            clock_domain=clock_domain,
            raw_timestamps_s=raw_ts,
            host_received_monotonic_s=now_mono,
        )
