# SPDX-License-Identifier: Apache-2.0
"""Optional pyserial source for direct MindFlex and ThinkGear-compatible streams."""

from __future__ import annotations

from dataclasses import dataclass

from packscope.devices.base import BandPowerSnapshot, DeviceCapabilities
from packscope.devices.thinkgear import ThinkGearPacket, ThinkGearParser
from packscope.errors import ConfigurationError, OptionalDependencyError
from packscope.privacy import ConsentScope, SessionConsent, authorize_capture


@dataclass(frozen=True, slots=True)
class ThinkGearSerialConfig:
    """Serial transport configuration; verify the baud rate for the hardware modification."""

    port: str
    baud_rate: int = 57_600
    device_id: str = "thinkgear-serial"
    read_size: int = 4_096


class ThinkGearSerialSource:
    """Read a direct ThinkGear byte stream without bundling a vendor SDK."""

    def __init__(self, config: ThinkGearSerialConfig) -> None:
        if config.baud_rate <= 0 or config.read_size <= 0:
            raise ConfigurationError("baud_rate and read_size must be positive.")
        self._config = config
        self._serial: object | None = None
        self._parser = ThinkGearParser()

    @property
    def capabilities(self) -> DeviceCapabilities:
        return DeviceCapabilities(
            source_name="thinkgear_serial",
            raw_eeg=False,
            frontal_asymmetry_possible=False,
            has_signal_quality=True,
            sample_rate_hz=None,
            notes=(
                "Single-channel ThinkGear data cannot produce bilateral F3/F4 alpha asymmetry.",
                "Does not emit timestamped multichannel EegFrame blocks (raw_eeg=False); single-channel raw_wave "
                "integers (when emitted by hardware) are exposed via read_packets() with host receipt time only.",
                "read_snapshots() returns device-supplied relative band-power snapshots only.",
            ),
            raw_wave_packets=True,
        )

    def start(self, *, consent: SessionConsent | None = None, require_consent: bool = False) -> None:
        """Verify EEG consent and open the serial port with a short polling timeout."""
        if self._serial is not None:
            raise ConfigurationError("The ThinkGear serial source is already running.")
        authorize_capture(consent, ConsentScope.EEG_RAW, required=require_consent)
        try:
            import serial
        except ImportError as error:
            raise OptionalDependencyError("pyserial", "serial") from error
        self._serial = serial.Serial(self._config.port, self._config.baud_rate, timeout=0.0)

    def stop(self) -> None:
        """Close the serial port if it was opened and reset framing state."""
        if self._serial is not None:
            try:
                self._serial.close()  # type: ignore[union-attr]
            finally:
                self._serial = None
                self._parser = ThinkGearParser()

    def read_packets(self) -> list[ThinkGearPacket]:
        """Return every newly decoded packet, including single-channel raw-wave packets."""
        if self._serial is None:
            raise ConfigurationError("Call start() before reading from ThinkGear serial.")
        waiting = int(self._serial.in_waiting)  # type: ignore[union-attr]
        if waiting == 0:
            return []
        return self._parser.feed(self._serial.read(min(waiting, self._config.read_size)))  # type: ignore[union-attr]

    def read_snapshots(self) -> list[BandPowerSnapshot]:
        """Return each newly decoded band snapshot; raw-wave-only packets are omitted."""
        packets = self.read_packets()
        return [
            snapshot for packet in packets if (snapshot := packet.as_band_snapshot(self._config.device_id)) is not None
        ]
