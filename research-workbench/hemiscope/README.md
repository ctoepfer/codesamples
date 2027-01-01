# Hemiscope

![Hemiscope concept illustration: tuning forks, stereo audio, staged listening and four EEG channel traces](docs/images/hemiscope-illustration.webp)

*Concept illustration. The four example channels, waveforms and version/live badge are illustrative, not hardware requirements, measured data or a release status.*

Research tools for auditory stimulation and EEG: deterministic stereo synthesis, blinded N-of-1 crossover studies, safety-gated open-loop playback, and stage-aligned analysis.

Hemiscope is exploratory research software. It is not a medical device and makes no therapeutic claims.

## Install

Hemiscope uses PackScope's recording, consent, and signal-quality code. From the parent `research-workbench/` folder:

```bash
python -m pip install -e ./packscope -e './hemiscope[audio,dev]'
hemiscope --help
```

The `audio` extra is only needed for playback through real hardware.

## External equipment and compatibility

Hemiscope is a software-only research project. For physical experiments, users supply their own compatible external EEG and audio equipment; no specific models, instruments or accessories are included with the software. Hemiscope uses device-independent EEG frames and recording metadata through integrated PackScope acquisition interfaces (including BrainFlow and LSL where supported). Compatibility is distinct from endpoint-specific measurement qualification; a supported recording source is not automatically qualified for every analysis. A camera and other auxiliary sensors are optional unless a selected protocol requires their measurements. See [external equipment compatibility and endpoint qualification](docs/validation/HARDWARE_QUALIFICATION_PLAN.md).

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
2. [Research history](docs/provenance/HISTORY.md): chronological development from early auditory perception through modern EEG.
3. [Source registry](docs/provenance/SOURCES.md): bibliographic references and evidence limitations.
4. [Feature lineage](docs/provenance/LINEAGE.md): what each feature draws on, what exists, and what remains qualified or proposed.
5. [Proposed hypotheses](docs/provenance/HYPOTHESES.md): candidate research questions, not validated endpoints.
6. [Provenance maintenance](docs/provenance/MAINTENANCE.md): contributor guidance and Phase 2 design (proposed, not implemented).

## Development and validation

- [Phase 2 review-driven roadmap](docs/PHASE_2_ROADMAP.md): proposed work packages, dependencies and exit criteria, aligned with the approved workbench roadmap.
- [Review reconciliation](docs/reviews/REVIEW_RECONCILIATION.md): supplied critiques, verified implementation findings, decisions and acceptance criteria.
