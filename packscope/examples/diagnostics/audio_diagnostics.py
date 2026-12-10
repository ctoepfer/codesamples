# SPDX-License-Identifier: Apache-2.0
"""Audio output-device enumeration and stereo channel-isolation diagnostic.

Usage:
    python examples/diagnostics/audio_diagnostics.py --list-devices
    python examples/diagnostics/audio_diagnostics.py --duration 2.0

Safety & scientific boundary:
- Defaults to a low, comfortable digital peak amplitude (0.06 ~= -24.4 dBFS) and
  enforces a hard cap at 0.25 (~= -12.0 dBFS). Digital dBFS is NOT calibrated ear-level
  dB SPL; verify your OS volume is low before starting.
- Press Ctrl+C at any time to stop playback immediately.
- This script performs a SUBJECTIVE stereo routing and channel-isolation check (Tier 1).
  It does NOT establish Tier 2 instrumented physical acoustic onset latency.
"""

from __future__ import annotations

import argparse
import math
import sys
import threading
from typing import Literal

import numpy as np

MAX_SAFE_AMPLITUDE = 0.25
DEFAULT_AMPLITUDE = 0.06


def raised_cosine_envelope(num_samples: int, sample_rate_hz: int, ramp_s: float = 0.05) -> np.ndarray:
    """Return a smooth [0, 1] fade-in / flat-sustain / fade-out raised-cosine envelope."""
    if num_samples <= 0 or sample_rate_hz <= 0:
        raise ValueError("num_samples and sample_rate_hz must be positive.")
    if ramp_s < 0.0 or not math.isfinite(ramp_s):
        raise ValueError("ramp_s must be non-negative and finite.")
    envelope = np.ones(num_samples, dtype=np.float64)
    ramp_samples = min(int(round(ramp_s * sample_rate_hz)), num_samples // 2)
    if ramp_samples > 0:
        phase = np.linspace(0.0, np.pi, ramp_samples, endpoint=False, dtype=np.float64)
        fade_in = 0.5 * (1.0 - np.cos(phase))
        envelope[:ramp_samples] = fade_in
        envelope[-ramp_samples:] = fade_in[::-1]
    return envelope


def synthesize_stereo_tone(
    mode: Literal["left_only", "right_only", "binaural", "monaural"],
    *,
    duration_s: float = 2.0,
    sample_rate_hz: int = 48_000,
    carrier_hz: float = 400.0,
    beat_hz: float = 7.0,
    amplitude: float = DEFAULT_AMPLITUDE,
    ramp_s: float = 0.05,
) -> np.ndarray:
    """Synthesize a deterministic (samples, 2) float32 stereo test buffer."""
    if not (0.0 < amplitude <= MAX_SAFE_AMPLITUDE):
        raise ValueError(f"amplitude must be in (0, {MAX_SAFE_AMPLITUDE}] for hearing safety.")
    if duration_s <= 0.0 or not math.isfinite(duration_s):
        raise ValueError("duration_s must be positive and finite.")
    if carrier_hz <= 0.0 or beat_hz < 0.0 or carrier_hz + beat_hz >= sample_rate_hz / 2.0:
        raise ValueError("carrier_hz and carrier_hz + beat_hz must fit below Nyquist.")

    num_samples = max(1, int(round(duration_s * sample_rate_hz)))
    t = np.arange(num_samples, dtype=np.float64) / float(sample_rate_hz)
    env = raised_cosine_envelope(num_samples, sample_rate_hz, ramp_s=ramp_s)
    left_tone = np.sin(2.0 * np.pi * carrier_hz * t)
    right_tone = np.sin(2.0 * np.pi * (carrier_hz + beat_hz) * t)

    if mode == "left_only":
        left, right = amplitude * env * left_tone, np.zeros(num_samples, dtype=np.float64)
    elif mode == "right_only":
        left, right = np.zeros(num_samples, dtype=np.float64), amplitude * env * right_tone
    elif mode == "binaural":
        left, right = amplitude * env * left_tone, amplitude * env * right_tone
    elif mode == "monaural":
        # Summed physical beat scaled by 0.5 so peak amplitude matches binaural mode.
        summed = 0.5 * amplitude * env * (left_tone + right_tone)
        left, right = summed, summed
    else:
        raise ValueError(f"Unknown stereo tone mode: {mode!r}")

    return np.column_stack((left, right)).astype(np.float32)


def _play_buffer(buffer: np.ndarray, sample_rate_hz: int, device: int | str | None) -> int:
    """Stream buffer via sounddevice.OutputStream and return callback underflow count."""
    import sounddevice as sd

    cursor = 0
    underflows = 0
    done = threading.Event()

    def callback(outdata: np.ndarray, frames: int, time_info: object, status: object) -> None:
        nonlocal cursor, underflows
        if getattr(status, "output_underflow", False):
            underflows += 1
        end = cursor + frames
        chunk = buffer[cursor:end]
        outdata[: len(chunk)] = chunk
        if len(chunk) < frames:
            outdata[len(chunk) :] = 0.0
            done.set()
            raise sd.CallbackStop()
        cursor = end

    with sd.OutputStream(
        samplerate=sample_rate_hz,
        channels=2,
        dtype="float32",
        device=device,
        callback=callback,
    ):
        while not done.is_set():
            done.wait(timeout=0.05)
    return underflows


def main() -> int:
    parser = argparse.ArgumentParser(description="Audio output-device and stereo channel-isolation diagnostic.")
    parser.add_argument("--list-devices", action="store_true", help="List available audio devices and exit")
    parser.add_argument("--device", help="Output device index or substring (defaults to system default)")
    parser.add_argument("--sample-rate", type=int, default=48_000, help="Sample rate in Hz (default: 48000)")
    parser.add_argument("--duration", type=float, default=2.0, help="Seconds per test tone (default: 2.0)")
    parser.add_argument("--carrier-hz", type=float, default=400.0, help="Left/base carrier Hz (default: 400.0)")
    parser.add_argument("--beat-hz", type=float, default=7.0, help="Frequency difference Hz (default: 7.0)")
    parser.add_argument(
        "--amplitude",
        type=float,
        default=DEFAULT_AMPLITUDE,
        help=f"Peak digital amplitude in (0, {MAX_SAFE_AMPLITUDE}] (default: {DEFAULT_AMPLITUDE})",
    )
    args = parser.parse_args()

    try:
        import sounddevice as sd
    except ImportError:
        print("sounddevice is not installed. Run: python -m pip install sounddevice numpy", file=sys.stderr)
        return 2

    if args.list_devices:
        print(sd.query_devices())
        return 0

    device: int | str | None = None
    if args.device is not None:
        device = int(args.device) if args.device.isdigit() else args.device

    dbfs = 20.0 * math.log10(args.amplitude)
    dev_info = sd.query_devices(device, kind="output")
    host_api = sd.query_hostapis(dev_info["hostapi"])["name"]
    print(f"Output device : {dev_info['name']} ({host_api})")
    print(f"Format        : {args.sample_rate} Hz, 2-ch float32, peak={args.amplitude:.3f} ({dbfs:.1f} dBFS != dB SPL)")
    print("Safety        : Use wired stereo headphones at low OS volume. Press Ctrl+C to stop immediately.")
    print("Scope         : Subjective Tier 1 stereo routing check only (NOT Tier 2 physical onset timing).\n")

    stages: list[tuple[Literal["left_only", "right_only", "binaural", "monaural"], str]] = [
        ("left_only", f"LEFT ONLY ({args.carrier_hz:.0f} Hz) — should be heard strictly in left ear"),
        ("right_only", f"RIGHT ONLY ({args.carrier_hz + args.beat_hz:.0f} Hz) — should be heard strictly in right ear"),
        ("binaural", f"BINAURAL ({args.carrier_hz:.0f} Hz L / {args.carrier_hz + args.beat_hz:.0f} Hz R -> {args.beat_hz:.1f} Hz beat)"),
        ("monaural", f"MONAURAL ({args.carrier_hz:.0f} + {args.carrier_hz + args.beat_hz:.0f} Hz summed in both ears)"),
    ]

    total_underflows = 0
    try:
        for mode, label in stages:
            buf = synthesize_stereo_tone(
                mode,
                duration_s=args.duration,
                sample_rate_hz=args.sample_rate,
                carrier_hz=args.carrier_hz,
                beat_hz=args.beat_hz,
                amplitude=args.amplitude,
            )
            print(f"Playing: {label}")
            underflows = _play_buffer(buf, args.sample_rate, device)
            total_underflows += underflows
            print(f"  done (callback output_underflow={underflows})")
    except KeyboardInterrupt:
        sd.stop()
        print("\nPlayback stopped by user (Ctrl+C).")
        return 130

    print(f"\nCompleted all 4 stages. Total callback underflows: {total_underflows}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
