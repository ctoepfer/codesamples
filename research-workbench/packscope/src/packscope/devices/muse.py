# SPDX-License-Identifier: Apache-2.0
"""Interaxon Muse MU-02 (Muse 2016) headband support via BrainFlow or muselsl/LSL.

The MU-02 has a fixed, hardware-defined montage: four dry EEG electrodes at
TP9, AF7, AF8, and TP10 (10-20 extended positions), referenced to Fpz, sampled
at 256 Hz. Because the montage cannot be rearranged, this adapter supplies the
electrode labels itself, but it still verifies them against BrainFlow's own
board description so a library change cannot silently reorder channels.

The headband has no F3 or F4 electrode. AF7/AF8 are lateral-frontal sites, so
an AF7/AF8 alpha asymmetry is a different convention from F3/F4 FAA and must be
requested explicitly and reported under its own channel labels.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Literal

from packscope.devices.base import DeviceCapabilities
from packscope.devices.brainflow import BrainFlowConfig, BrainFlowEegSource
from packscope.devices.lsl import LslEegConfig
from packscope.errors import ConfigurationError, OptionalDependencyError
from packscope.models import ChannelRole, EegFrame
from packscope.privacy import ConsentScope, SessionConsent, authorize_capture

MUSE_MU02_CHANNELS: tuple[str, ...] = ("TP9", "AF7", "AF8", "TP10")
MUSE_MU02_SAMPLING_RATE_HZ = 256.0
MUSE_MU02_REFERENCE = "Fpz"
# muselsl publishes the four EEG channels plus an optional auxiliary input.
MUSE_LSL_CHANNELS: tuple[str, ...] = (*MUSE_MU02_CHANNELS, "Right AUX")

_BOARD_IDS = {
    "native_ble": "MUSE_2016_BOARD",
    "bled112": "MUSE_2016_BLED_BOARD",
}

_CAPABILITY_NOTES = (
    "Fixed dry-electrode montage TP9/AF7/AF8/TP10 referenced to Fpz; labels are hardware-defined.",
    "No F3/F4 electrodes: the F3/F4 FAA convention is unavailable.",
    "AF7/AF8 asymmetry is a distinct lateral-frontal convention; request it explicitly with "
    "frontal_alpha_asymmetry(frame, left_channel='AF7', right_channel='AF8') and report it as such.",
    "Dry electrodes are sensitive to fit, hair, and movement; BrainFlow exposes no impedance values.",
)


@dataclass(frozen=True, slots=True)
class MuseMu02Config:
    """Connection settings for a Muse MU-02 headband through BrainFlow.

    connection:
        ``"native_ble"`` uses the host's Bluetooth LE adapter (BrainFlow ``MUSE_2016_BOARD``).
        ``"bled112"`` uses a Silicon Labs BLED112 dongle (``MUSE_2016_BLED_BOARD``) and
        requires ``serial_port``.
    device_name:
        Optional advertised name such as ``"Muse-1A2B"``, used to select one headband
        when several are in range. Passed to BrainFlow as ``serial_number``.
    """

    connection: Literal["native_ble", "bled112"] = "native_ble"
    serial_port: str | None = None
    mac_address: str | None = None
    device_name: str | None = None
    timeout_s: int = 15
    device_id: str = "muse-mu02"

    def __post_init__(self) -> None:
        if self.connection not in _BOARD_IDS:
            raise ConfigurationError(f"Unknown Muse connection '{self.connection}'. Use 'native_ble' or 'bled112'.")
        if self.connection == "bled112" and not self.serial_port:
            raise ConfigurationError("The BLED112 dongle connection requires serial_port, e.g. '/dev/ttyACM0'.")
        if self.timeout_s <= 0:
            raise ConfigurationError("timeout_s must be positive.")

    @property
    def board_id(self) -> str:
        """The BrainFlow BoardIds member used for this connection type."""
        return _BOARD_IDS[self.connection]


class MuseMu02Source:
    """Acquire raw, labelled TP9/AF7/AF8/TP10 EEG frames from a Muse MU-02."""

    def __init__(self, config: MuseMu02Config | None = None) -> None:
        self._config = config or MuseMu02Config()
        self._inner: BrainFlowEegSource | None = None

    @property
    def capabilities(self) -> DeviceCapabilities:
        return DeviceCapabilities(
            source_name="muse_mu02",
            raw_eeg=True,
            frontal_asymmetry_possible=False,
            has_signal_quality=False,
            sample_rate_hz=MUSE_MU02_SAMPLING_RATE_HZ,
            notes=_CAPABILITY_NOTES,
        )

    def start(self, *, consent: SessionConsent | None = None, require_consent: bool = False) -> None:
        """Verify consent and BrainFlow's Muse channel layout, then connect and begin streaming."""
        if self._inner is not None:
            raise ConfigurationError("The Muse MU-02 source is already running.")
        authorize_capture(consent, ConsentScope.EEG_RAW, required=require_consent)
        try:
            from brainflow.board_shim import BoardIds, BoardShim
        except ImportError as error:
            raise OptionalDependencyError("brainflow", "brainflow") from error

        board_member = getattr(BoardIds, self._config.board_id, None)
        if board_member is None:
            raise ConfigurationError(f"This BrainFlow build has no '{self._config.board_id}' board. Upgrade brainflow.")
        board_id = int(board_member.value)
        eeg_rows = list(BoardShim.get_eeg_channels(board_id))
        reported_names = tuple(name.strip().upper() for name in BoardShim.get_eeg_names(board_id))
        if len(eeg_rows) != len(MUSE_MU02_CHANNELS) or reported_names != MUSE_MU02_CHANNELS:
            raise ConfigurationError(
                f"BrainFlow reports Muse EEG channels {reported_names or 'unnamed'} on rows {eeg_rows}; "
                f"expected {MUSE_MU02_CHANNELS}. Refusing to guess electrode locations."
            )

        inner = BrainFlowEegSource(
            BrainFlowConfig(
                board_id=self._config.board_id,
                serial_port=self._config.serial_port,
                mac_address=self._config.mac_address,
                serial_number=self._config.device_name,
                timeout_s=self._config.timeout_s,
                channel_labels=dict(zip(eeg_rows, MUSE_MU02_CHANNELS, strict=True)),
                device_id=self._config.device_id,
                channel_index_mode="board_row",
                units="uV",
            )
        )
        inner.start(consent=consent, require_consent=require_consent)
        self._inner = inner

    def stop(self) -> None:
        """Stop streaming and release the BLE session."""
        if self._inner is None:
            return
        try:
            self._inner.stop()
        finally:
            self._inner = None

    def read_frame(self, max_samples: int) -> EegFrame | None:
        """Return up to max_samples buffered samples with Muse montage provenance."""
        if self._inner is None:
            raise ConfigurationError("Call start() before reading from the Muse MU-02.")
        frame = self._inner.read_frame(max_samples)
        if frame is None:
            return None
        return dataclasses.replace(
            frame,
            source="muse_mu02",
            metadata={
                **frame.metadata,
                "device_model": "MU-02",
                "connection": self._config.connection,
                "reference": MUSE_MU02_REFERENCE,
                "electrodes": "dry",
            },
        )


def muse_mu02_lsl_config(
    *,
    stream_name: str | None = None,
    include_aux: bool = True,
    source_id: str = "muse-mu02-lsl",
    timeout_s: float = 5.0,
) -> LslEegConfig:
    """Build an LslEegConfig matching the EEG stream published by ``muselsl stream``.

    muselsl publishes five columns (four EEG plus ``Right AUX``) by default; pass
    ``include_aux=False`` only for a stream that carries exactly the four EEG columns.
    LslEegSource rejects any chunk whose width does not match the declared schema.
    """
    return LslEegConfig(
        channel_names=MUSE_LSL_CHANNELS if include_aux else MUSE_MU02_CHANNELS,
        sampling_rate_hz=MUSE_MU02_SAMPLING_RATE_HZ,
        stream_name=stream_name,
        stream_type="EEG",
        source_id=source_id,
        timeout_s=timeout_s,
        channel_roles=(
            (ChannelRole.EEG, ChannelRole.EEG, ChannelRole.EEG, ChannelRole.EEG, ChannelRole.AUX)
            if include_aux
            else (ChannelRole.EEG,) * len(MUSE_MU02_CHANNELS)
        ),
        units="uV",
    )
