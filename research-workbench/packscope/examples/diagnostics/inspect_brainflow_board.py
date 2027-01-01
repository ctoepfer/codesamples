# SPDX-License-Identifier: Apache-2.0
"""Inspect BrainFlow board metadata, EEG/IMU rows, and available presets.

Usage:
    python examples/diagnostics/inspect_brainflow_board.py --board MUSE_2016_BOARD
    python examples/diagnostics/inspect_brainflow_board.py --board CYTON_BOARD

Does not connect to physical hardware; queries the installed brainflow wheel directly.
"""

from __future__ import annotations

import argparse
import json
import sys


def _inspect_board(board_name: str) -> int:
    try:
        import brainflow
        from brainflow.board_shim import BoardIds, BoardShim, BrainFlowPresets
    except ImportError:
        print(
            "BrainFlow is not installed. Run: python -m pip install 'packscope[brainflow]'",
            file=sys.stderr,
        )
        return 2

    board_member = getattr(BoardIds, board_name, None)
    if board_member is None:
        print(f"Unknown BoardIds member '{board_name}'.", file=sys.stderr)
        return 2
    board_id = int(board_member.value)

    presets_to_check = [
        ("DEFAULT_PRESET", int(BrainFlowPresets.DEFAULT_PRESET.value)),
        ("AUXILIARY_PRESET", int(BrainFlowPresets.AUXILIARY_PRESET.value)),
        ("ANCILLARY_PRESET", int(BrainFlowPresets.ANCILLARY_PRESET.value)),
    ]

    summary: dict[str, object] = {
        "brainflow_version": getattr(brainflow, "__version__", "unknown"),
        "board_name": board_name,
        "board_id": board_id,
        "presets": {},
    }

    for preset_name, preset_id in presets_to_check:
        try:
            descr = BoardShim.get_board_descr(board_id, preset=preset_id)
        except Exception as error:
            summary["presets"][preset_name] = {"available": False, "detail": str(error)}  # type: ignore[index]
            continue

        def _safe_call(fn, *args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception:
                return []

        summary["presets"][preset_name] = {  # type: ignore[index]
            "available": True,
            "sampling_rate_hz": _safe_call(BoardShim.get_sampling_rate, board_id, preset=preset_id),
            "eeg_channels": _safe_call(BoardShim.get_eeg_channels, board_id, preset=preset_id),
            "eeg_names": _safe_call(BoardShim.get_eeg_names, board_id, preset=preset_id),
            "accel_channels": _safe_call(BoardShim.get_accel_channels, board_id, preset=preset_id),
            "gyro_channels": _safe_call(BoardShim.get_gyro_channels, board_id, preset=preset_id),
            "other_channels": _safe_call(BoardShim.get_other_channels, board_id, preset=preset_id),
            "timestamp_channel": _safe_call(BoardShim.get_timestamp_channel, board_id, preset=preset_id),
            "raw_descriptor": descr,
        }

    print(json.dumps(summary, indent=2, sort_keys=True, default=str))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect BrainFlow board channels and presets.")
    parser.add_argument("--board", default="MUSE_2016_BOARD", help="BrainFlow BoardIds member name")
    args = parser.parse_args()
    return _inspect_board(args.board)


if __name__ == "__main__":
    raise SystemExit(main())
