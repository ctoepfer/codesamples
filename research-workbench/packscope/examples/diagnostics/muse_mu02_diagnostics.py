# SPDX-License-Identifier: Apache-2.0
"""Physical Muse MU-02 BLE bring-up, EEG quality check, and IMU availability probe.

Usage:
    PACKSCOPE_EXTRAS=brainflow ./packscope.sh example diagnostics/muse_mu02_diagnostics --name Muse-1A2B --seconds 8

Requires a physical Muse MU-02 headband. Press Ctrl+C at any time to stop safely.
This is a Tier 1 hardware bring-up diagnostic, not a Tier 2 timing calibration.
"""

from __future__ import annotations

import argparse
import sys
import time
from contextlib import suppress

import numpy as np

from packscope.analysis.quality import EegQualityConfig, assess_eeg_quality
from packscope.analysis.spectral import frontal_alpha_asymmetry
from packscope.devices.muse import MUSE_MU02_CHANNELS, MuseMu02Config


def main() -> int:
    parser = argparse.ArgumentParser(description="Muse MU-02 BLE bring-up, EEG quality, and IMU diagnostic.")
    parser.add_argument("--name", help="Advertised headband name, e.g. Muse-1A2B")
    parser.add_argument("--mac", help="Headband MAC address (native BLE only)")
    parser.add_argument("--bled112", metavar="PORT", help="Use a BLED112 dongle on this serial port")
    parser.add_argument("--seconds", type=float, default=8.0, help="Capture duration in seconds (default: 8.0)")
    parser.add_argument(
        "--line-noise-hz", type=float, choices=(50.0, 60.0), default=60.0, help="Local mains frequency for quality check"
    )
    args = parser.parse_args()

    try:
        from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams, BrainFlowPresets
    except ImportError:
        print("BrainFlow is not installed. Run: python -m pip install 'packscope[brainflow]'", file=sys.stderr)
        return 2

    from packscope.models import ChannelRole, EegFrame

    config = MuseMu02Config(
        connection="bled112" if args.bled112 else "native_ble",
        serial_port=args.bled112,
        mac_address=args.mac,
        device_name=args.name,
    )
    board_id = int(getattr(BoardIds, config.board_id).value)
    eeg_rows = list(BoardShim.get_eeg_channels(board_id))
    reported_names = tuple(n.strip().upper() for n in BoardShim.get_eeg_names(board_id))
    if len(eeg_rows) != len(MUSE_MU02_CHANNELS) or reported_names != MUSE_MU02_CHANNELS:
        print(f"Unexpected Muse layout: {reported_names} on rows {eeg_rows}", file=sys.stderr)
        return 2

    params = BrainFlowInputParams()
    if config.serial_port:
        params.serial_port = config.serial_port
    if config.mac_address:
        params.mac_address = config.mac_address
    if config.device_name:
        params.serial_number = config.device_name
    params.timeout = config.timeout_s

    board = BoardShim(board_id, params)
    print(f"Connecting to {config.board_id} (connection={config.connection})... Press Ctrl+C to abort.")
    try:
        board.prepare_session()
        # Enable auxiliary preset (IMU) if supported by the board; continue cleanly if unsupported.
        aux_preset = int(BrainFlowPresets.AUXILIARY_PRESET.value)
        imu_enabled = False
        try:
            board.config_board("p50")  # harmless if unsupported; auxiliary preset handled by BrainFlow
        except Exception:
            pass
        try:
            BoardShim.get_board_descr(board_id, preset=aux_preset)
            imu_enabled = True
        except Exception:
            imu_enabled = False

        board.start_stream()
        start_mono = time.monotonic()
        print(f"Streaming for {args.seconds:.1f}s... (try staying still, then blinking/nodding if testing artifacts)")
        while time.monotonic() - start_mono < args.seconds:
            time.sleep(0.1)
        elapsed_s = time.monotonic() - start_mono

        eeg_data = board.get_board_data()
        aux_data = None
        if imu_enabled:
            with suppress(Exception):
                aux_data = board.get_board_data(preset=aux_preset)
    except KeyboardInterrupt:
        print("\nStopped by user (Ctrl+C).")
        return 130
    finally:
        with suppress(Exception):
            board.stop_stream()
        with suppress(Exception):
            board.release_session()

    fs = float(BoardShim.get_sampling_rate(board_id))
    ts_row = BoardShim.get_timestamp_channel(board_id)
    sample_count = eeg_data.shape[1]
    print(f"\n=== Muse MU-02 EEG Summary ({elapsed_s:.2f}s elapsed) ===")
    print(f"Samples received: {sample_count} (observed rate ~ {sample_count / max(elapsed_s, 1e-6):.1f} Hz; nominal {fs:.0f} Hz)")
    if sample_count == 0:
        print("No EEG samples received. Verify pairing, battery, and headband contact.")
        return 1

    samples = np.asarray(eeg_data[eeg_rows, :], dtype=np.float64)
    timestamps = np.asarray(eeg_data[ts_row, :], dtype=np.float64)
    if np.any(timestamps <= 0.0):
        timestamps = np.arange(sample_count, dtype=np.float64) / fs
    else:
        timestamps = timestamps - timestamps[0]

    frame = EegFrame(
        samples=samples,
        timestamps_monotonic_s=timestamps,
        channel_names=MUSE_MU02_CHANNELS,
        sampling_rate_hz=fs,
        source="muse_mu02",
        device_id=config.device_id,
        channel_roles=(ChannelRole.EEG,) * 4,
        units="uV",
    )
    for idx, ch in enumerate(frame.channel_names):
        row = frame.samples[idx]
        print(f"  {ch:4s}: min={row.min():8.2f} uV, max={row.max():8.2f} uV, std={row.std():7.2f} uV")

    q_cfg = EegQualityConfig(
        min_duration_s=2.0,
        max_absolute_amplitude=500.0,
        line_noise_hz=args.line_noise_hz,
        max_line_noise_ratio=0.35,
    )
    q = assess_eeg_quality(frame, q_cfg)
    print(f"Quality gate (500 uV cap, {args.line_noise_hz:.0f} Hz mains <= 0.35): passed={q.passed}, flags={q.flags}")
    print("AF7/AF8 lateral-frontal asymmetry:", frontal_alpha_asymmetry(frame, left_channel="AF7", right_channel="AF8", quality_config=q_cfg))

    print("\n=== Muse MU-02 IMU (Accelerometer / Gyroscope) Summary ===")
    if aux_data is None or aux_data.shape[1] == 0:
        print("No AUXILIARY_PRESET IMU samples captured on this BrainFlow build/headband.")
    else:
        accel_rows = BoardShim.get_accel_channels(board_id, preset=aux_preset)
        gyro_rows = BoardShim.get_gyro_channels(board_id, preset=aux_preset)
        aux_fs = BoardShim.get_sampling_rate(board_id, preset=aux_preset)
        print(f"AUXILIARY_PRESET samples: {aux_data.shape[1]} (nominal {aux_fs} Hz)")
        if accel_rows:
            accel = aux_data[accel_rows, :]
            print("  Accel std (x, y, z):", [round(float(v), 4) for v in np.std(accel, axis=1)])
        if gyro_rows:
            gyro = aux_data[gyro_rows, :]
            print("  Gyro  std (x, y, z):", [round(float(v), 4) for v in np.std(gyro, axis=1)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
