<!-- SPDX-License-Identifier: Apache-2.0 -->
# PackScope & Hemiscope — Frontend Spike (`D09`)

Interactive, **synthetic-only** desktop prototypes for both independent research workbenches using **React + TypeScript + `uPlot` + Canvas2D**, with a narrow transport-independent engine interface (`src/engine/contract.ts`) and an initial **`pywebview`** desktop-shell bridge (`bridge/pywebview_shell.py`).

> **Synthetic-data boundary:** All EEG waveforms, gaze fixations, audio waveforms, spectrograms, and participant reports in this spike are deterministic synthetic fixtures. No physical hardware is connected, and no synthetic output is presented as live or scientifically validated data.

## Independent Applications, Shared Design System

- **Shared externalized assets:**
  - Theme tokens (`src/theme/tokens.css`): dark workstation default + light theme toggle; WCAG AA text & WCAG 2.1 SC 1.4.11 `border-control`, `focus-ring`, and `accent-foreground` tokens.
  - Perceptually uniform colormaps (`src/theme/colormaps.ts`): `viridis` and `cividis` (no rainbow/jet scales).
  - Localization strings (`src/i18n/en.json`) and SVG icon registry (`src/components/Icons.tsx`).
  - Shared scientific components (`src/components/`): 3-mode shell (`Prepare` | `Run Session` | `Review & Compare`), `TimingTierBadge`, collapsible `ProvenanceDrawer`, `uPlot` multi-channel EEG trace plot, `uPlot` PSD spectral plot, and 4-layer `InspectorPanel` (`Recorded` / `Derived` / `Participant-Reported` / `Interpretation`).
- **PackScope (`packscope.html` or `?app=packscope`):**
  - Stimulus/variant switcher + **3-Can Shelf-Array Comparison**.
  - Interactive Canvas2D ROI editor (draw/select/delete rectangles) + **live validated spatial-uncertainty error radius** (`p95 = 0.042 norm`).
  - Perceptually uniform gaze heatmap (fixed comparison scale + opacity) and scrubber-linked scanpath.
  - First-class **Gaze-Only** mode with optional selectable-channel Muse MU-02 EEG timeline (`TP9/AF7/AF8/TP10`).
  - Separate Expected / Blind / Informed sensory ratings and researcher notes.
- **Hemiscope (`hemiscope.html` or `?app=hemiscope`):**
  - Stereo L/R Canvas2D waveform lanes, perceptually uniform `viridis` audio spectrogram, and interactive condition timeline (`Baseline` → `Exposure` → `Recovery`).
  - Interactive protocol editor (Binaural, Monaural/Physical Beat, Sinusoidal AM, Nonbeat Control + independent ambient/narration layers) and **Blinded N-of-1 Multi-Session Crossover** view with post-series unblinding.
  - Stereo L/R preflight check, Bluetooth warning, and `dBFS` ≠ calibrated SPL notice.
  - Synchronized Muse MU-02 EEG timeline + PSD & exploratory `1/f` (`specparam`) preview.
  - Independent post-session subjective report panel (kept out of live recording mode).

## Run Locally

```bash
cd research-workbench/workbench/ui_spike
npm install
npm run test       # Vitest contract & synthetic provider tests
npm run build      # TypeScript check + production multi-entry Vite build
npm run dev        # Open http://localhost:5173/packscope.html or /hemiscope.html
```

Optional `pywebview` desktop-shell test:

```bash
python -m pip install pywebview
python bridge/pywebview_shell.py --app packscope
python bridge/pywebview_shell.py --app hemiscope
```

Optional Linux / Pop!_OS application menu installation (uses native GTK 4 + WebKit 6.0 when available, falling back to `pywebview` or default browser):

```bash
bash desktop/install_linux_desktop.sh
```

## Open Decisions Tracked by This Spike

- `pywebview` vs. **Tauri 2** longer-term packaging (migration cost to be evaluated; not assumed free).
- `PySide6`/`PyQtGraph` remains the documented fallback if web packaging or OS WebView parity proves problematic.
- Recording segment format (`.npy` vs. raw `.f64`) remains open for Track A.
