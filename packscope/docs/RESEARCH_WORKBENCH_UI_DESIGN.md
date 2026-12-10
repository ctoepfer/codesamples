<!-- SPDX-License-Identifier: Apache-2.0 -->
# PackScope and Hemiscope — UI Design Direction

**Date:** 2026-12-09  
**Status:** Proposed design direction; visual concepts, not implemented interfaces.  
**Related:** [Hemiscope project direction](HEMISCOPE_PROJECT_DIRECTION.md), [PackScope architecture](ARCHITECTURE.md), [Validity and safety](VALIDITY_AND_SAFETY.md).

## 1. Product identity

Design two independent desktop-first scientific workbenches with a common visual language and reusable UI components. PackScope centers on visual and sensory research; Hemiscope centers on auditory experiments. Neither application requires the other to run. The shared EEG core is distinct from any shared presentation layer.

The initial theme is dark: charcoal surfaces, restrained cyan/blue accents, fine panel borders, compact typography and readable scientific plots. A light theme should be possible through semantic tokens rather than duplicated screens. The visual inspiration is a modern research instrument, not a consumer wellness dashboard.

The first concept renders depict dense analysis workspaces with a navigation rail, session header, left context column, central canvas/timeline, and right inspector. They are visual references, not validated interactive prototypes or claims of supported hardware/metrics. This specification records their intended behavior and corrects illustrative scientific details.

## 2. Shared design system

Proposed starting tokens (subject to contrast and usability testing):

| Token | Dark starting value | Purpose |
| --- | --- | --- |
| canvas | #0B1118 | Application background |
| surface | #121B25 | Panels |
| elevated | #1A2632 | Menus and selected surfaces |
| border | #30404F | Panel and control boundaries |
| text | #E5EDF5 | Primary content |
| muted | #A5B4C4 | Secondary content |
| accent | #38BDF8 | Selection, focus, playhead |
| success | #34D399 | Verified operational success only |
| warning | #FBBF24 | Quality or synchronization concerns |
| error | #FB7185 | Failure, invalid data |
| channel-alt | #C084FC | Distinguishable plot series |

Use a system sans-serif or licensed equivalent, tabular numerals for measurements, and monospace for identifiers where useful. Suggested spacing grid: 4, 8, 12, 16, 24 px; panel radii 6–8 px. Keep typography, theme, icon definitions and localizable strings separate from application logic. Use semantic tokens rather than hard-coded plot colors. Never encode status or channel identity by color alone. Target WCAG AA contrast, keyboard navigation, visible focus, accessible chart summaries, reduced motion, and scalable text. Verify all actual token combinations before acceptance.

## 3. Shared application shell

- **Header:** product identity, study/session selector, pseudonymous participant ID, explicit mode (setup, recording or review), elapsed time, device and quality state, theme/settings/help.
- **Navigation:** Sessions, application-specific stimulus tools, EEG, Comparisons, Reports, Settings. Avoid duplicating every destination in both sidebar and top tabs; tabs are contextual views within a workspace.
- **Workspace:** left context/condition panel, central stimulus and synchronized analysis, right contextual inspector, optional lower plots.
- **Panel behavior:** collapsible/resizable side panels, expandable charts, persisted layout preferences, reset layout. At narrower widths prioritize the central canvas and expose inspector as a drawer.
- **Shared components:** device selector, channel list, quality summary, timestamp ruler, cursor, range selection, event markers, trace plot, spectral plot, provenance inspector, notes editor and export dialog.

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
| Central stimulus | Display exact versioned image with aspect ratio preserved. Toggle ROI outlines, heatmap and scanpath; zoom/pan; select ROI; fit to viewport. |
| ROI editing | Draw/move/resize a rectangle in a design workspace, edit label and stable ID, undo/redo before saving a new ROI version. Polygon tools are later candidates, not assumed existing capabilities. |
| Gaze analysis | Heatmap density legend, opacity slider, scanpath playback, fixation markers and calibration/coverage summary. No interpolation through invalid data. |
| EEG review | Channel-selectable traces, time cursor, event markers, quality/exclusion bands, selectable analysis windows, PSD and baseline-relative features. |
| Right inspector | Selected ROI geometry and provenance, gaze-derived counts/dwell, time-overlapping EEG features with availability reasons, separate researcher notes. |
| Comparison | Side-by-side immutable stimulus versions; comparable ROI definitions, participant/session counts, coverage and missingness; no automatic winner or neural preference score. |

Coordinates are normalized to the actual displayed stimulus, with explicit crop and calibration provenance. Moving an ROI must never silently change the definitions used by an existing result. Analysis reflects valid overlap, not evidence that an ROI caused an EEG feature. Dwell and fixations are derived from gaze observations, not direct raw measurements or proof of reading.

### Example workflow

Create study → import/version stimuli → define ROIs → configure devices and consent → calibrate and verify gaze/EEG → record exposure → review synchronized data → collect separately consented sensory ratings if applicable → compare variants → export.

## 5. Hemiscope — auditory research workspace

### Navigation and screens

Sessions/studies; Audio Library; Protocol Editor; Playback/Acquisition; EEG and Timeline Review; Conditions/Comparisons; Reports; Settings.

### Main analysis view

| Area | Content and interaction |
| --- | --- |
| Left context | Ordered protocol conditions, durations, stimulus identity, completion status, protocol summary. Select a condition to inspect or navigate its time range. |
| Central audio viewer | Stereo waveform lanes, optional spectrogram, immutable asset identity, zoom and time-range selection. Show channel assignment and carrier parameters separately from measured EEG. |
| Condition timeline | Baseline, exposure, recovery and event markers. Select or scrub in review mode. Edit/reorder blocks and durations only in protocol setup, producing a new protocol version. |
| Transport/output | Preview, start, stop, review play/pause and scrub; output selection, level and calibration/verification status. Capture controls separate from review playback. No unexpected audio on screen entry. |
| EEG review | Shared channel traces, aligned event markers, quality gaps and synchronization uncertainty. Cursor follows the selected audio time only where a defensible mapping exists. |
| Spectral panels | Audio spectrum/spectrogram and separately labeled EEG PSD/band-power plots; units, windows, baseline and channel definitions visible. |
| Right inspector | Stimulus type, left/right carriers, difference frequency, asset format, output metadata, timing uncertainty, quality-gated derived features and researcher notes. |
| Subjective report | Protocol-defined self-report scales and optional separately consented text, clearly labeled participant-reported. Never present these as inferred neural scores. |
| Comparison | Condition and session summaries, controls, baseline-relative estimates, missingness and repeatability; no automatic entrainment or mental-state conclusions. |

Illustrative protocol: five minutes baseline, ten minutes audio exposure, five minutes recovery; a 250/260 Hz stereo example has a nominal 10 Hz difference. These are mockup examples, not a recommended or scientifically validated intervention. A digital waveform is not evidence of actual acoustic delivery or a measured EEG response. Output level in dBFS must not be confused with sound-pressure level. No live audio generation or real-time neurofeedback is required for the initial UI prototype.

### Example workflow

Create study → import/version audio → define baseline/control/exposure/recovery → verify consent, EEG and playback path → record protocol with timestamped events → stop safely → review alignment and quality → record separate self-report → compare conditions → export.

## 6. Interaction and state rules

| Mode | Allowed actions | Guardrails |
| --- | --- | --- |
| Setup | Edit protocol/ROIs, choose devices, preview stimuli, consent and quality checks | Validate required metadata before capture; preview is not a recording. |
| Recording | Start/stop, annotate, monitor signals and quality | Freeze active protocol/stimulus versions; show interruptions and dropouts; never silently seek or modify the live experiment. |
| Review | Scrub, select ranges/channels/ROIs/conditions, toggle overlays, annotate and export | Read-only original recordings; derived views and edits retain provenance. |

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

Use neutral quantitative color scales. Green/red should not imply that an increase/decrease in a physiological metric is good/bad. Do not treat nominal audio difference frequency as proof of neural entrainment.

## 8. Implementation sequence

1. Build a shared token/component inventory and independent dark-theme clickable prototypes using synthetic data. Include simulated device/quality/consent states; label all data as synthetic.
2. PackScope prototype: stimulus selection, ROI selection/editing, overlay modes, linked scrubber, channel visibility, inspector and comparison.
3. Hemiscope prototype: protocol selection/editing, waveform and condition timeline, linked review scrubber, channel visibility, quality and separate self-report.
4. Evaluate workflows, keyboard accessibility, layout density and scientific labels before connecting hardware.
5. Connect existing PackScope contracts through an explicit presentation adapter; prototype Hemiscope capture against proven shared contracts. Choose framework, packaging and shared component distribution only after evaluation.

No frontend framework, repository split or widget library is selected by this document. Keep generated example data, theme tokens, localization and acquisition logic separable.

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
- [ ] Keyboard navigation, visible focus, readable contrast and responsive panel behavior are tested.
- [ ] Export preserves provenance and honors consent scope.

The initial concept images are static visual studies. The next design artifact should be an actual interactive prototype, not merely another screenshot.

## 10. Research-informed UI refinements

The [research development roadmap](RESEARCH_DEVELOPMENT_ROADMAP.md) adds these acceptance requirements to the visual concepts:

- Shared preflight: consent by modality, actual channel/role/unit/reference, device route and session mode; distinguish signal contact, eligibility, freshness and physical timing qualification. No universal green "synced" chip. Inspect clock domain, mapping interval and uncertainty; show planned/requested/observed events separately.
- Recording library: incomplete/recovered/finalized status, loss counts, interruptions, storage/write faults, device segment boundaries and provenance. Replay does not silently repair gaps; derivative export is versioned and permission-checked.
- PackScope calibration: separate training-fit and independent per-target errors, drift and uncertainty relative to AOI separation; show ambiguous regions and invalid trials. Exposure ledger shows planned/visible/usable duration, fixation presence/censoring and distinct missing values; report participant/trial counts and fixed heatmap comparison scales. Sensory forms distinguish expectation, blind experience and informed experience; directly measured comprehension/choice remain separate.
- Hemiscope preflight: channel routing/swap/mono checks, comfortable participant-approved level, dBFS versus calibrated SPL, route verification, non-auditory stop. Protocol editor versions neutral-coded conditions, synthesis layers, seeds/hashes and allocation; preview separate from capture. Timeline shows delivery deviations/underruns; audio spectrum distinct from EEG, with full spectra and declared baseline/window. Self-report includes expectancy, pleasantness, detectability and condition guess only when protocol specifies them.
- Future feedback screen (not first prototype): explicit armed/active/degraded/paused/faulted state, feature age and quality, requested versus bounded/rendered adjustment audit, neutral fallback and prominent stop; no rewards on stale data, no connectivity control or mental-state meter. Hide or disable unqualified endpoint controls with reasons.

Synthetic clickable prototypes can exercise all these states before hardware connection; no synthetic result is live data. No new framework is selected.
