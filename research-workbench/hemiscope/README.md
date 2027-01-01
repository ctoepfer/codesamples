# Hemiscope

Research tools for auditory stimulation and EEG: deterministic stereo synthesis, blinded N-of-1 crossover studies, safety-gated open-loop playback, and stage-aligned analysis.

Hemiscope is exploratory research software. It is not a medical device and makes no therapeutic claims.

## Install

Hemiscope uses PackScope's recording, consent, and signal-quality code. From the parent `research-workbench/` folder:

```bash
python -m pip install -e ./packscope -e './hemiscope[audio,dev]'
hemiscope --help
```

The `audio` extra is only needed for playback through real hardware.

## Layout

| Module | Purpose |
| --- | --- |
| `synthesis.py` | Deterministic stereo stimulus synthesis |
| `protocol.py` | Blinded N-of-1 crossover manager and recording entry point |
| `playback.py` | Open-loop playback with safety checks |
| `analysis.py` | Stage-aligned EEG analysis |
| `cli.py` | `hemiscope` command |

See the [project direction](docs/HEMISCOPE_PROJECT_DIRECTION.md) for scope and limits.
