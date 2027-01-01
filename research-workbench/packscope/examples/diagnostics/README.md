<!-- SPDX-License-Identifier: Apache-2.0 -->
# PackScope & Hemiscope — Hardware Validation Diagnostics

These small, self-contained scripts help validate real local hardware before building or relying on recorded studies.

> **Verification boundary:** Passing PackScope's automated `pytest` suite verifies software contracts on **synthetic/mocked fixtures only**. Running the scripts below performs **physical hardware bring-up and subjective/diagnostic checks (Tier 1)**. Neither replaces **Tier 2 instrumented physical timing measurements** (display photodiode or electrical/acoustic audio loopback), which remain required before event-locked ERP/ASSR, phase, or closed-loop latency claims.

## 1. Inspect BrainFlow board capabilities and presets (no hardware required)

Inspects the channel rows, sampling rates, and available presets (including whether accelerometer/gyroscope rows exist on default or auxiliary presets) for your installed `brainflow` wheel:

```bash
PACKSCOPE_EXTRAS=brainflow ./packscope.sh example diagnostics/inspect_brainflow_board --board MUSE_2016_BOARD
PACKSCOPE_EXTRAS=brainflow ./packscope.sh example diagnostics/inspect_brainflow_board --board CYTON_BOARD
```

Or directly from an existing virtual environment:

```bash
python examples/diagnostics/inspect_brainflow_board.py --board MUSE_2016_BOARD
```

**Expected output:** Installed BrainFlow version, `board_id`, default sampling rate, EEG channel rows/names (`[1, 2, 3, 4]` → `TP9, AF7, AF8, TP10` for `MUSE_2016_BOARD`; `[1..8]` for `CYTON_BOARD`), timestamp row, and per-preset accelerometer/gyroscope row availability.

## 2. Muse MU-02 BLE bring-up, EEG quality, and IMU capture (requires physical MU-02)

Power on your Muse MU-02 (flashing pairing LEDs) and run:

```bash
PACKSCOPE_EXTRAS=brainflow ./packscope.sh example diagnostics/muse_mu02_diagnostics --name Muse-1A2B --seconds 8
```

Omit `--name` if only one Muse headband is nearby, or pass `--bled112 /dev/ttyACM0` if testing a BLED112 dongle. Press `Ctrl+C` at any time to stop safely and release the BLE session.

**Expected output:**
- Verified montage (`TP9, AF7, AF8, TP10`), declared units (`uV`), actual sample count vs. nominal `256 Hz` rate.
- Per-channel min/max/std amplitude summary and `assess_eeg_quality()` result.
- Explicit `AF7/AF8` lateral-frontal asymmetry (never `F3/F4`).
- Auxiliary preset accelerometer/gyroscope sample counts and per-axis std (when exposed by the installed BrainFlow build and headband firmware), useful for evaluating motion-assisted artifact rejection.

## 3. Audio output enumeration & stereo channel isolation check (requires wired headphones)

Install `sounddevice` and `numpy` (and optionally `soundfile`) in a local environment:

```bash
python -m pip install sounddevice soundfile numpy
```

List available host audio devices:

```bash
python examples/diagnostics/audio_diagnostics.py --list-devices
```

Run the low-level (`-24.4 dBFS`, amplitude `0.06`, hard-capped at `0.25`) stereo channel-isolation check using **wired stereo headphones**:

```bash
python examples/diagnostics/audio_diagnostics.py --duration 2.0
```

Press `Ctrl+C` at any time to stop playback immediately.

**Expected output:**
1. Selected output device, host API, sample rate (`48000 Hz`), and peak digital level (`dBFS`, which is **not** calibrated ear-level `dB SPL`).
2. Four clean, click-free tones (with 50 ms raised-cosine fade-in/fade-out and flat sustain):
   - **LEFT only (400 Hz):** Audible strictly in the left ear (any sound in the right ear indicates OS mono downmix, crossfeed, or wiring issue).
   - **RIGHT only (407 Hz):** Audible strictly in the right ear.
   - **BINAURAL (400 Hz L / 407 Hz R):** Separate ears producing a perceived 7 Hz beat.
   - **MONAURAL comparator (400 + 407 Hz summed on both ears):** Physical 7 Hz amplitude beat audible in both ears.
3. Callback `output_underflow` count (`0` expected on a healthy route) and a reminder that subjective listening verifies **routing only**, not Tier 2 acoustic onset latency.
