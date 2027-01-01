<!-- SPDX-License-Identifier: Apache-2.0 -->
# PackScope and Hemiscope — UI Design Direction

**Date:** 2026-12-09 (updated with approved architecture and UI decisions)  
**Status:** Approved design direction and frontend spike specification; visual concepts, not yet implemented interfaces.  
**Related:** [Hemiscope project direction](../hemiscope/docs/HEMISCOPE_PROJECT_DIRECTION.md), [PackScope architecture](../packscope/docs/ARCHITECTURE.md), [Research development roadmap](RESEARCH_DEVELOPMENT_ROADMAP.md), [Technical plan review](TECHNICAL_PLAN_REVIEW.md), [Validity and safety](../packscope/docs/VALIDITY_AND_SAFETY.md).

## 1. Product identity

Design two independent desktop-first scientific workbenches with a common visual language and reusable UI components. PackScope centers on visual and sensory research (with first-class gaze-only operation requiring no EEG hardware); Hemiscope centers on controlled auditory experiments (including first-class blinded N-of-1 multi-session crossover studies). Neither application requires the other to run. Shared measurement and session capabilities must be visible and discoverable through both applications' interfaces rather than existing solely as hidden backend utilities. The shared Python measurement core remains distinct from the presentation layer.

The initial theme is dark: charcoal surfaces, restrained cyan/blue accents, fine panel borders, compact typography and readable scientific plots. A light theme should be possible through semantic tokens rather than duplicated screens. The visual inspiration is a modern research instrument, not a consumer wellness dashboard.

The existing UI concept assets remain the **primary visual design references** for visual polish, layout density, and workstation tone. They are visual references—not claims of supported hardware or validated metrics—and this specification records the required scientific, workflow-mode, and accessibility corrections to apply when turning them into interactive prototypes.

## 2. Shared design system

Proposed starting tokens (dark-mode foreground text/status tokens verified ≥ 4.5:1 WCAG AA; verify all light-theme and custom combinations before acceptance):

| Token | Dark starting value | Purpose & Contrast Guidance |
| --- | --- | --- |
| `canvas` | `#0B1118` | Application background |
| `surface` | `#121B25` | Panels |
| `elevated` | `#1A2632` | Menus and selected surfaces |
| `border` | `#30404F` | Subtle decorative panel dividers only (`1.44–1.78:1`; do **not** rely on this alone for interactive control boundaries) |
| `border-control` | `#526A80` | Interactive control outlines (inputs, checkboxes, sliders, outlined buttons; targets ≥ 3.0:1 WCAG 2.1 SC 1.4.11 against `elevated`) |
| `focus-ring` | `#7DD3FC` | High-visibility keyboard focus outline (≥ 3.0:1 against all dark surfaces) |
| `text` | `#E5EDF5` | Primary content (`12.99–16.04:1`) |
| `muted` | `#A5B4C4` | Secondary content (`7.26–8.96:1`) |
| `accent` | `#38BDF8` | Selection, active state, playhead (`7.17–8.85:1` on dark backgrounds) |
| `accent-foreground` | `#0B1118` | High-contrast text/icons placed on filled `accent` buttons/pills (`8.85:1`; never place `#E5EDF5` on `#38BDF8`) |
| `success` | `#34D399` | Verified operational/hardware status only (`7.99–9.86:1`) |
| `warning` | `#FBBF24` | Quality, missingness, or Tier 1 timing notices (`9.20–11.36:1`) |
| `error` | `#FB7185` | Failure, invalid data, consent/safety block (`5.71–7.04:1`) |
| `channel-alt` | `#C084FC` | Distinguishable plot series (`5.81–7.18:1`) |

Use a system sans-serif or licensed equivalent, tabular numerals for measurements, and monospace for identifiers where useful. Suggested spacing grid: 4, 8, 12, 16, 24 px; panel radii 6–8 px. Keep typography, theme definitions, icon definitions, and localizable strings externalized and separate from application logic. Use semantic tokens rather than hard-coded plot colors. Replace rainbow/jet colormaps on heatmaps and spectrograms with perceptually uniform alternatives (`viridis`, `cividis`, `magma`, or neutral monochrome overlays). Never encode status, metric direction, or channel identity by color alone. Target WCAG AA contrast, WCAG 2.1 SC 1.4.11 non-text contrast, keyboard navigation, visible focus, accessible chart summaries, reduced motion, and scalable text.

## 3. Shared application shell & three-mode workflow

- **Header:** product identity, study/session selector, pseudonymous participant ID, explicit top-level mode switch (**Prepare**, **Run Session**, **Review & Compare**), elapsed time (during capture/review), device/quality state, explicit **Timing Tier badge** (`Tier 1: Software/Block` vs. `Tier 2: Hardware-Verified`), theme/settings/help.
- **Navigation:** Sessions, application-specific stimulus/protocol tools, EEG (optional in PackScope), Comparisons, Reports, Settings. Do **not** duplicate every destination in both sidebar and top tabs; top tabs are strictly contextual sub-views within a workspace.
- **Three-mode progressive disclosure (preventing mockup mode-mixing):**
  - **Prepare:** Study/stimulus/protocol authoring, ROI drawing (PackScope), N-of-1 or multi-participant schedule setup, consent scope verification, device & stereo/gaze preflight. Preview is explicitly distinct from capture.
  - **Run Session:** Clean, uncluttered live-capture layout showing preflight readiness, active stage/trial progress, live signal quality & dropout indicators, event-marker controls, and an always-visible prominent **Stop / Pause** control. Never interleave post-hoc scrubbers, ROI editing tools, or completed post-session ratings into the live capture screen.
  - **Review & Compare:** Dense analysis workbench (left context/condition panel, central stimulus/audio canvas, synchronized timeline, EEG/spectral plots, right contextual inspector). Deep technical metadata (clock-sync observations, drift residuals, segment boundaries, binary/file integrity hashes) live in a collapsible **Provenance Drawer** so they remain inspectable without overwhelming everyday workflows.
- **Panel behavior:** collapsible/resizable side panels, expandable charts, persisted layout preferences, reset layout. At narrower widths prioritize the central canvas and expose inspector as a drawer.
- **Shared components:** device selector, channel list (with explicit channel roles and units), quality/freshness summary, Timing Tier badge, timestamp ruler, cursor, range selection, event markers, `uPlot` trace plot, spectral plot, collapsible provenance drawer, notes editor, and consent-checked export dialog.

Illustrative wide-desktop layout (not fixed dimensions):

```text
+-----------------------------------------------------------------------+
| Product | Study / session | Mode | Device | Quality | Settings         |
+-------+---------------+-----------------------------------+-----------+
| Nav   | Context       | Primary stimulus canvas           | Inspector |
|       | Variants /    |                                   | Properties|
|       | conditions    |-----------------------------------| Quality   |
|       | Summary       | Timeline and transport            | Metrics   |
|       |               |-----------------------------------| Notes     |
|       |               | EEG traces / spectral views       |           |
+-------+---------------+-----------------------------------+-----------+
| Device / storage / clock status                                       |
+-----------------------------------------------------------------------+
```

## 4. PackScope — visual research workspace

### Navigation and screens

Sessions/studies; Stimuli and variants; Design & ROIs; Acquisition; Gaze and EEG review; Comparisons; Reports; Settings. Sensory ratings remain separately consented post-exposure records, not inferred EEG outcomes.

### Main analysis view

| Area | Content and interaction |
| --- | --- |
| Left context | Select control/test variant, display stimulus version, fixation and dwell summary; select a row to highlight its ROI. |
| Central stimulus | Display exact versioned image (or side-by-side / shelf-array layout) with aspect ratio preserved. Toggle ROI outlines, validated spatial-uncertainty error radius, heatmap (perceptually uniform or monochrome scale), and scanpath; zoom/pan; select ROI; fit to viewport. |
| ROI editing | Draw/move/resize rectangles in **Prepare** mode, edit label and stable ID, preview the participant's validated gaze error radius directly over ROIs to surface ambiguous boundaries, undo/redo before saving a new ROI version. Polygon tools are later candidates, not assumed existing capabilities. |
| Gaze analysis | Gaze-only operation is first-class (EEG optional). Heatmap density legend with fixed cross-variant scales, opacity slider, scanpath playback, fixation markers, and independent held-out calibration/drift/coverage summary. No interpolation through invalid data. |
| EEG review | Optional additive layer when EEG is recorded: channel-selectable traces, time cursor, event markers, quality/exclusion bands, selectable analysis windows, PSD and baseline-relative features. Missing or rejected EEG never hides valid gaze or sensory results. |
| Right inspector | Selected ROI geometry and provenance, gaze-derived counts/dwell/first-fixation presence/censoring (explicitly labeled **Derived**, never raw measured data), time-overlapping EEG features with availability reasons, separate researcher notes. |
| Comparison | Side-by-side immutable stimulus versions and shelf-array trials; comparable ROI definitions, participant/session counts, coverage and missingness; no automatic winner or neural preference score. |

Coordinates are normalized to the actual displayed stimulus, with explicit crop and calibration provenance. Moving an ROI must never silently change the definitions used by an existing result. Analysis reflects valid overlap, not evidence that an ROI caused an EEG feature. Dwell and fixations are derived from gaze observations, not direct raw measurements or proof of reading.

### Example workflow

Create study → import/version stimuli → define ROIs → configure devices and consent → calibrate and verify gaze/EEG → record exposure → review synchronized data → collect separately consented sensory ratings if applicable → compare variants → export.

## 5. Hemiscope — auditory research workspace

### Navigation and screens

Sessions/studies; Audio Library; Protocol Editor; Playback/Acquisition; EEG and Timeline Review; Conditions/Comparisons; Reports; Settings.

### Main analysis view

| Area | Content and interaction |
| --- | --- |
| Left context | Ordered protocol conditions (under neutral codes during blinded runs), N-of-1 series session progress, durations, stimulus identity, completion status, protocol summary. Select a condition to inspect or navigate its time range. |
| Central audio viewer | Stereo waveform lanes, optional perceptually uniform spectrogram, immutable asset/generator identity, zoom and time-range selection. Show channel assignment and synthesis/layer parameters separately from measured EEG. |
| Condition timeline | Baseline, exposure, recovery and event markers. Select or scrub in **Review & Compare** mode. Edit/reorder blocks and durations only in **Prepare** mode, producing a new protocol version. |
| Transport/output | Preview (Prepare), start/stop (Run Session), review play/pause and scrub (Review & Compare); output selection, Bluetooth warning, L/R stereo check status, level (`dBFS` ≠ calibrated SPL), and underrun/route audit. Capture controls strictly separate from review playback. No unexpected audio on screen entry. |
| EEG review | Shared channel traces, aligned event markers, quality/motion gaps, and explicit Timing Tier + synchronization uncertainty. Cursor follows the selected audio time only where an accepted clock mapping exists. |
| Spectral panels | Audio spectrum/spectrogram and separately labeled EEG PSD/band-power (and optional exploratory `specparam` aperiodic/periodic views); units, windows, baseline, and channel definitions visible. |
| Right inspector | Stimulus type, left/right carriers, difference/modulation rate, layer inventory (ambient/music/narration hashes/seeds), output metadata, Timing Tier & uncertainty, quality-gated derived features, and researcher notes. |
| Subjective report | Collected cleanly in post-exposure/post-session steps (not pre-filled during live recording): protocol-defined self-report scales and optional separately consented text, clearly labeled participant-reported. Never present these as inferred neural scores. |
| Comparison | Single-session and **multi-session N-of-1 longitudinal comparisons** (with controlled post-series unblinding), controls, baseline-relative estimates, missingness, and repeatability; clearly distinguish exploratory findings from validated claims. |

Illustrative protocol: five minutes baseline, ten minutes audio exposure, five minutes recovery; a 250/260 Hz stereo example has a nominal 10 Hz difference. These are mockup examples, not a recommended or scientifically validated intervention. A digital waveform is not evidence of actual acoustic delivery or a measured EEG response. Output level in dBFS must not be confused with sound-pressure level. No live audio generation or real-time neurofeedback is required for the initial UI prototype.

### Example workflow

Create study → import/version audio → define baseline/control/exposure/recovery → verify consent, EEG and playback path → record protocol with timestamped events → stop safely → review alignment and quality → record separate self-report → compare conditions → export.

## 6. Interaction and state rules

| Mode | Allowed actions | Guardrails |
| --- | --- | --- |
| **Prepare** | Edit protocol/ROIs, configure N-of-1 or multi-participant schedules, choose devices, preview stimuli, verify consent, stereo routing, and gaze/EEG preflight | Validate required metadata before capture; preview is never a recording; warn if Bluetooth audio is selected for binaural work. |
| **Run Session** | Start/pause/stop, add event annotations, monitor live signal quality/dropouts/underruns | Freeze active protocol/stimulus versions; keep live screen uncluttered; never show post-hoc scrubbers, editing tools, or pre-filled post-session reports; stop control always visible. |
| **Review & Compare** | Scrub linked timelines, select ranges/channels/ROIs/conditions, unblind completed N-of-1 series, inspect Provenance Drawer, annotate, compare, and export | Original recordings are strictly read-only; derived views and exports retain provenance and Timing Tier labels. |

Use one time-selection model per session view. Scrubbing a timeline updates the stimulus cursor, visible EEG window, and event selection where mapping is valid. On missing/uncertain synchronization show independent clocks or qualified alignment instead of a falsely precise linked cursor. Selection changes must not write to source data.

Quality states should include not checked, available, warning, unavailable and disconnected where appropriate. Use explicit reason text for failures. Missing values are not zero. Display gaps rather than interpolated measurements. Record actual timestamps separately from planned event times.

Provide empty, loading, disconnected, insufficient consent, poor quality, unsupported metric, unsynchronized and export-failure states. Keep recovery and data-loss warnings actionable. A stop control must remain visible during acquisition.

## 7. Scientific presentation and hardware corrections

The concept renders show illustrative 32-channel equipment, positive status chips, example percentages and notes. They are not current product capabilities or experiment findings.

For the first Muse MU-02 prototype use TP9, AF7, AF8 and TP10 at the supported 256 Hz rate. Other devices use their actual declared montage and sample rate. Do not invent F3/F4, impedance, SNR or calibrated playback latency. AF7/AF8 asymmetry is distinct from F3/F4 FAA. Display synchronization uncertainty only when measured or defensibly estimated.

Separate these visual categories:
- **Recorded:** raw EEG, event timestamps, source gaze observations.
- **Derived:** fixation/dwell, PSD, band power, baseline-relative quantities with configuration and quality provenance.
- **Participant-reported:** ratings and consented notes.
- **Interpretation:** explicitly authored hypotheses, not automatically inferred emotions, reading, focus or relaxation.

Use neutral quantitative color scales (e.g., `viridis`, `cividis`, `magma`, or monochrome overlays—never rainbow/jet colormaps). Green/red must indicate operational/quality status only and must **never** imply that an increase or decrease in a physiological metric (such as alpha power, beta/theta ratio, or dwell %) is good or bad. Label exploratory features (such as `AF7/AF8` asymmetry or `specparam` decomposition) clearly as exploratory rather than validated psychological detections. Do not treat nominal audio difference frequency as proof of neural entrainment.

## 8. Approved frontend architecture spike & implementation sequence

### Frontend technology direction (Decision D09)

- **Approved primary spike:** **React / TypeScript** + **`uPlot`** (high-FPS real-time EEG traces/spectra) + **Canvas2D** (interactive ROI/gaze/waveform canvases), backed by the **local Python measurement engine** (`NumPy`, `SciPy`, `BrainFlow`, `sounddevice`).
- **Transport-independent contract:** The frontend communicates with the Python engine through a narrow, documented, transport-independent interface. Synthetic-data fixtures and recorded/live-session providers implement the same presentation-facing contracts wherever practical so clickable prototypes graduate to live apps with minimal rework.
- **Desktop shell trajectory (open evaluation):** Use **`pywebview`** as the initial desktop-shell candidate and evaluate **Tauri 2** as a longer-term deployment option. Do **not** assume migration between `pywebview` and Tauri 2 is guaranteed or cost-free; evaluate packaging, OS WebView parity, and IPC ergonomics during the spike.
- **Fallback & exclusions:** Keep **`PySide6` (LGPL-3.0) + `PyQtGraph`** as the documented fallback if the web-based architecture hits significant performance, packaging, or integration issues. **`PyQt6` (GPL-3.0)** is explicitly rejected for Apache-2.0 distribution, and `NiceGUI` is excluded for dense multi-lane real-time workbenches.

### Implementation sequence

1. Execute the D09 frontend spike: shared semantic token/typography/icon/localization layer (`border-control`, `focus-ring`, `accent-foreground`, dark default + light-ready tokens), `uPlot` 4-channel 256 Hz trace viewer, and transport-independent mock/Python adapter.
2. Build interactive dark-theme synthetic prototypes in parallel with measurement-core fixes (explicitly labeled synthetic):
   - **PackScope prototype:** Gaze-only A/B & shelf-array comparison, ROI editing with validated error-radius preview, linked scrubber, optional EEG lane, inspector, and fixed-scale comparison.
   - **Hemiscope prototype:** Deterministic audio protocol setup, N-of-1 blinded series scheduler, stereo preflight, waveform & condition timeline, linked review scrubber, EEG/spectral views, and post-session self-report.
3. Evaluate workflows, 3-mode separation, keyboard accessibility, WCAG AA + SC 1.4.11 contrast, and layout density before wiring live hardware.
4. Connect live/recorded PackScope and Hemiscope Python providers through the same typed presentation adapter; keep final Tauri 2 vs. `pywebview` packaging decision open until evaluation completes.

## 9. Prototype acceptance checklist

- [ ] Both applications have a recognizable shared visual identity but distinct central workflows.
- [ ] Dark theme is default; semantic tokens permit a later light theme.
- [ ] Stimulus/condition and channel selection update the relevant inspector and plots.
- [ ] Review scrubber updates linked views; invalid clock mapping is visible.
- [ ] ROI and protocol edits are confined to setup and versioned.
- [ ] A synthetic quality failure displays unavailable results and reasons.
- [ ] Capture versus review controls are clearly differentiated; stop remains accessible.
- [ ] No mock values are represented as live measurements or supported metrics.
- [ ] Recorded, derived, self-reported and interpretation layers are distinguishable.
- [ ] Keyboard navigation, visible focus (`focus-ring`), WCAG AA text contrast, SC 1.4.11 control-border contrast, and responsive panel behavior are tested.
- [ ] Export preserves provenance, explicit Timing Tier (`Tier 1` vs. `Tier 2`), and honors consent scope.
- [ ] No rainbow colormaps, physiological good/bad coloring, or live-capture/review mode mixing appear in the interface.

The initial concept images remain the primary visual design references, while interactive synthetic prototypes validate real workflows and accessibility.

## 10. Research-informed UI refinements (with progressive disclosure)

The [research development roadmap](RESEARCH_DEVELOPMENT_ROADMAP.md) adds these acceptance requirements; place deep provenance and diagnostic detail inside collapsible **Provenance Drawers** so everyday Prepare/Run/Review screens remain focused:

- Shared preflight & Timing Tier guardrails: consent by modality, actual channel/role/unit/reference, device route, and explicit `Tier 1 (Software/Block)` vs. `Tier 2 (Hardware-Verified)` badge—no universal green "synced" chip. Disable or clearly gate Tier 2-only analyses on Tier 1 recordings so users cannot misinterpret software timing as hardware-verified onset precision. Inspect clock domain, mapping interval, and uncertainty in the Provenance Drawer; show planned/requested/rendered/observed events separately.
- Recording library: incomplete/interrupted/finalized status, loss counts, interruptions, storage/write faults, device segment boundaries, and provenance. Replay never silently repairs gaps; derivative export is versioned and permission-checked.
- PackScope calibration & gaze-only workflow: separate training-fit and independent held-out per-target errors, drift, and a live **validated spatial-uncertainty radius** overlaid on the ROI editor; show ambiguous regions and invalid trials. Exposure ledger works cleanly without EEG and shows planned/visible/usable duration, fixation presence/censoring, and distinct missing values; support side-by-side and shelf-array comparisons with fixed heatmap scales. Sensory forms distinguish expectation, blind experience, and informed experience; comprehension/choice remain separate.
- Hemiscope preflight & N-of-1 workflow: L/R stereo routing/swap/mono checks, Bluetooth warning, comfortable participant-approved level (`dBFS` vs. calibrated SPL), route verification, non-auditory stop. Protocol editor versions neutral-coded conditions, deterministic synthesis layers (ambient/music/narration), seeds/hashes, and **blinded N-of-1 multi-session crossover schedules**; preview separate from capture. Timeline shows delivery deviations/underruns; audio spectrum distinct from EEG, with full spectra, declared baseline/window, and clearly labeled exploratory tools (e.g., optional offline `specparam` decomposition). Self-report is collected cleanly post-exposure/post-session.
- Future feedback screen (Phase 3, not first prototype): explicit armed/active/degraded/paused/faulted state, feature age and quality, requested vs. bounded/rendered adjustment audit, neutral fallback, and prominent stop; no rewards on stale data, no connectivity control or mental-state meter. Hide or disable unqualified endpoint controls with reasons.

Synthetic clickable prototypes exercise all Phase 1 states in parallel with measurement-core work via the shared transport-independent contract; no synthetic result is ever labeled as live data.
