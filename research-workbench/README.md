# Research Workbench

Two independent research applications and the UI layer they share.

| Folder | What it is | Depends on |
| --- | --- | --- |
| [`packscope/`](packscope/) | EEG and eye-tracking analysis for packaging research, plus the shared recording, consent, and signal-quality code | nothing else here |
| [`hemiscope/`](hemiscope/) | Auditory stimulation, blinded N-of-1 protocols, and stage-aligned EEG analysis | `packscope` |
| [`workbench/`](workbench/) | Local engine API (`research_workbench.api`) and the React UI prototype for both apps | `packscope`, `hemiscope` |
| [`docs/`](docs/) | Roadmap, UI design, and reviews that cover both apps | |

Dependencies run one way only: PackScope must never import Hemiscope or the workbench.

## Install for development

The packages are not on PyPI, so install them together from this folder:

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -e './packscope[dev,reporting]' -e ./hemiscope -e ./workbench
```

For PackScope alone, `./packscope/packscope.sh` still manages its own environment.

## Test

Run each suite from its own folder:

```bash
for project in packscope hemiscope workbench; do (cd "$project" && python -m pytest); done
```

The UI has its own tests; see [`workbench/ui_spike/README.md`](workbench/ui_spike/README.md).
