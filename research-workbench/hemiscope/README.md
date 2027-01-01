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

## Research origins and evidence

Start here:

1. [Research origins](docs/provenance/RESEARCH_ORIGINS.md): historical and scientific background, hardware limits, and interpretation of results.
2. [Source registry](docs/provenance/SOURCES.md): bibliographic references and evidence limitations.
3. [Feature lineage](docs/provenance/LINEAGE.md): what each feature draws on, what exists, and what remains qualified or proposed.
4. [Proposed hypotheses](docs/provenance/HYPOTHESES.md): candidate research questions, not validated endpoints.
5. [Provenance maintenance](docs/provenance/MAINTENANCE.md): contributor guidance and Phase 2 design (proposed, not implemented).
