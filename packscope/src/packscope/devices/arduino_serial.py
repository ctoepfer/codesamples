# SPDX-License-Identifier: Apache-2.0
"""Optional pyserial source for an Arduino emitting Arduino Brain readCSV() lines."""

from __future__ import annotations

from dataclasses import dataclass

from packscope.devices.arduino_csv import ArduinoBrainCsvDecoder
from packscope.devices.base import BandPowerSnapshot, DeviceCapabilities
from packscope.errors import ConfigurationError, DeviceProtocolError, OptionalDependencyError
from packscope.privacy import ConsentScope, SessionConsent, authorize_capture


@dataclass(frozen=True, slots=True)
class ArduinoBrainSerialConfig:
    """USB serial settings for a user-controlled Arduino Brain sketch."""

    port: str
    baud_rate: int = 9_600
    device_id: str = "mindflex-arduino"
    read_size: int = 4_096
    max_buffer_bytes: int = 8_192


class ArduinoBrainSerialSource:
    """Read MindFlex values from a transparent Arduino CSV bridge over USB serial."""

    def __init__(self, config: ArduinoBrainSerialConfig) -> None:
        if config.baud_rate <= 0 or config.read_size <= 0 or config.max_buffer_bytes <= 0:
            raise ConfigurationError("baud_rate, read_size, and max_buffer_bytes must be positive.")
        self._config = config
        self._serial: object | None = None
        self._decoder = ArduinoBrainCsvDecoder(device_id=config.device_id)
        self._buffer = bytearray()
        self._discarding_overlong_line = False

    @property
    def lines_decoded(self) -> int:
        """Total valid Arduino Brain CSV lines decoded by this source."""
        return self._decoder.lines_decoded

    @property
    def lines_rejected(self) -> int:
        """Total complete malformed lines rejected by this source."""
        return self._decoder.lines_rejected

    @property
    def capabilities(self) -> DeviceCapabilities:
        return DeviceCapabilities(
            source_name="arduino_brain_csv",
            raw_eeg=False,
            frontal_asymmetry_possible=False,
            has_signal_quality=True,
            sample_rate_hz=1.0,
            notes=(
                "Receives relative ThinkGear band values emitted by the Arduino Brain library.",
                "The bridge does not provide bilateral raw EEG or F3/F4 asymmetry.",
            ),
        )

    def start(self, *, consent: SessionConsent | None = None, require_consent: bool = False) -> None:
        """Verify derived-metrics consent and open the USB serial port for polling."""
        if self._serial is not None:
            raise ConfigurationError("The Arduino serial source is already running.")
        authorize_capture(consent, ConsentScope.DERIVED_METRICS, required=require_consent)
        try:
            import serial
        except ImportError as error:
            raise OptionalDependencyError("pyserial", "serial") from error
        self._serial = serial.Serial(self._config.port, self._config.baud_rate, timeout=0.0)
        self._buffer.clear()
        self._discarding_overlong_line = False

    def stop(self) -> None:
        """Close the USB serial port and clear any partial-line buffer."""
        if self._serial is not None:
            try:
                self._serial.close()  # type: ignore[union-attr]
            finally:
                self._serial = None
                self._buffer.clear()
                self._discarding_overlong_line = False

    def _fill_buffer(self) -> None:
        assert self._serial is not None
        if hasattr(self._serial, "read"):
            waiting = getattr(self._serial, "in_waiting", None)
            if isinstance(waiting, int):
                chunk = self._serial.read(min(waiting, self._config.read_size)) if waiting > 0 else b""
            else:
                chunk = self._serial.read(self._config.read_size)
        else:
            chunk = self._serial.readline()  # type: ignore[union-attr]
        if chunk:
            self._buffer.extend(chunk)

    def read_snapshot(self) -> BandPowerSnapshot | None:
        """Decode one complete newline-terminated line, preserving partial chunks across polls."""
        if self._serial is None:
            raise ConfigurationError("Call start() before reading from Arduino serial.")
        self._fill_buffer()
        while True:
            newline_at = self._buffer.find(b"\n")
            if self._discarding_overlong_line:
                if newline_at < 0:
                    self._buffer.clear()
                    return None
                del self._buffer[: newline_at + 1]
                self._discarding_overlong_line = False
                continue
            if newline_at < 0:
                if len(self._buffer) > self._config.max_buffer_bytes:
                    self._buffer.clear()
                    self._discarding_overlong_line = True
                    self._decoder.lines_rejected += 1
                return None
            raw_line = bytes(self._buffer[: newline_at + 1])
            del self._buffer[: newline_at + 1]
            if len(raw_line) > self._config.max_buffer_bytes:
                self._decoder.lines_rejected += 1
                return None
            if not raw_line.strip():
                continue
            try:
                return self._decoder.decode_line(raw_line)
            except UnicodeDecodeError:
                self._decoder.lines_rejected += 1
                return None
            except DeviceProtocolError:
                # Serial reconnect banners and interrupted writes are expected in hobby
                # hardware. The decoder count records the failure while keeping valid
                # lines queued behind it intact.
                return None
