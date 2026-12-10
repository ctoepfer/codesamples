# SPDX-License-Identifier: Apache-2.0
"""Capture a quality-gated block from a Muse MU-02 (Muse 2016) headband.

Usage:
    python -m pip install 'packscope[brainflow]'
    python examples/muse_mu02_capture.py                       # native Bluetooth LE
    python examples/muse_mu02_capture.py --name Muse-1A2B      # pick one headband
    python examples/muse_mu02_capture.py --bled112 /dev/ttyACM0

The MU-02 montage is fixed at TP9/AF7/AF8/TP10. It has no F3/F4 electrodes, so the
F3/F4 FAA convention is reported as unavailable. The AF7/AF8 value printed here is
a separate lateral-frontal convention and is labelled as such. Neither is an
affective, cognitive, or clinical finding.
"""

from __future__ import annotations

import argparse
import time

from packscope.analysis import frontal_alpha_asymmetry
from packscope.devices import MuseMu02Config, MuseMu02Source


def main() -> int:
    """Acquire one buffered block of about four seconds and print per-convention results."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", help="advertised headband name, e.g. Muse-1A2B")
    parser.add_argument("--mac", help="headband MAC address (native BLE only)")
    parser.add_argument("--bled112", metavar="PORT", help="use a BLED112 dongle on this serial port")
    parser.add_argument("--seconds", type=float, default=4.2, help="buffering time before the read")
    args = parser.parse_args()

    config = MuseMu02Config(
        connection="bled112" if args.bled112 else "native_ble",
        serial_port=args.bled112,
        mac_address=args.mac,
        device_name=args.name,
    )
    source = MuseMu02Source(config)
    source.start()
    try:
        # 256 Hz; buffer past the default two-second quality-gate window.
        time.sleep(args.seconds)
        frame = source.read_frame(max_samples=int(256 * (args.seconds + 1)))
        if frame is None:
            parser.error("No EEG data arrived. Check headband fit, charge, and Bluetooth pairing.")
        print(f"Received {frame.samples.shape[1]} samples on {', '.join(frame.channel_names)}")
        print("F3/F4 FAA:", frontal_alpha_asymmetry(frame))
        print("AF7/AF8 lateral-frontal asymmetry:",
              frontal_alpha_asymmetry(frame, left_channel="AF7", right_channel="AF8"))
    finally:
        source.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
