<!-- SPDX-License-Identifier: Apache-2.0 -->
# PackScope / Hemiscope — research-informed development roadmap

**Status:** Approved planning baseline and decision register (updated after independent technical review; no hardware qualification implied).  
**Sources:** Manus AI, *PackScope and Hemiscope: research and development decisions* (2026-12-10 UTC, pinned to [ec65b15](https://github.com/ctoepfer/codesamples/commit/ec65b15da7aa3107978cd91f2354806c904f96b8)), and the [independent technical plan review](TECHNICAL_PLAN_REVIEW.md) (preserved as a historical record), which executed all 119 offline tests (`pytest`: 119 passed in 5.43s) and reproduced all P0 audit leads plus six additional defects. No physical EEG, eye-tracking, or audio hardware validation has been executed yet.

This document translates the research audit and approved owner decisions into actionable, parallelizable engineering tracks. It does not reproduce proprietary manuals or adopt license-incompatible third-party code.

## Decision register (approved vs. open)

### Approved decisions

- **D01 — Independent apps + small in-process Python core:** PackScope and Hemiscope remain independent desktop applications with separate entry points, identities, optional dependencies, and distribution options, sharing a small in-process Python measurement core extracted incrementally as actual consumers need it. Do not move PackScope's gaze/FAA `pipeline/runner.py` into the shared core.
- **D02 — Fix confirmed P0 defects before extraction:** Reproduce and resolve `F01–F06` and `P01–P02` (starting with PR 1: `F01`/`F02`/`F04`) with regression tests while preserving existing working behavior and CLI compatibility.
- **D03 — Three concrete storage/runtime contracts:** Standardize capture/replay around (1) a versioned atomic `manifest.json`, (2) chunked binary recording segments, and (3) append-only `events.jsonl` carrying both experimental events and clock-sync observations. Native local session folders remain the capture unit; XDF is optional for LSL streams and EEG-BIDS is an on-demand exchange export.
- **D04 — First-class Gaze-Only PackScope MVP:** Decouple PackScope's trial exposure and AOI attribution from EEG windows; deliver a genuinely useful visual/packaging research tool (9+4 held-out calibration, live spatial-uncertainty overlay, side-by-side & shelf-array comparisons, consistent gaze eligibility, sensory phases) without requiring EEG hardware.
- **D05 — Tier 1 vs. Tier 2 timing separation:** **Tier 1 (software/block timing)** is sufficient for appropriately qualified block-level auditory and gaze-dwell exploratory work. **Tier 2 (hardware-verified physical timing via photodiode / electrical-acoustic loopback)** is required for endpoints depending on precise stimulus onset, phase, or closed-loop feedback latency. Interfaces and exports must label timing tier explicitly and prevent users from misinterpreting Tier 1 recordings as Tier 2-qualified.
- **D06 — Hemiscope deterministic open-loop & first-class N-of-1 workflow:** Build deterministic stereo synthesis (binaural, physical-beat/monaural, AM, nonbeat, plus independently versioned ambient/music/narration layers), **first-class blinded N-of-1 multi-session crossover protocols**, investigation of Muse IMU motion-assisted artifact rejection, optional offline `specparam`/FOOOF investigation, and independent self-report/EEG views—enabling practical exploratory research while clearly distinguishing exploratory results from validated scientific findings. Closed-loop audio follows reliable open-loop capture, replay, and Tier 2 timing.
- **D07 — Scientific & licensing exclusions:** Exclude Focus-level classifiers, hemisphere-balance composites, purchase-intent scores, copied Gateway exercises, and GPL/commercial/unlicensed direct dependencies (`PyQt6`, `PyGaze`, `WebGazer`, `DeepGaze`, `NeuroPype`, `OpenSync`).
- **D08 — UI workstation & accessibility corrections:** Enforce three-mode workflow (**Prepare**, **Run Session**, **Review & Compare**), preserve the dark scientific workstation aesthetic and existing concept assets as visual references, remove physiological good/bad coloring and rainbow colormaps, add accessible `border-control`, `focus-ring`, and `accent-foreground` tokens, externalize theme/typography/icons/i18n, and expose shared functionality cleanly in both UIs.
- **D09 — Frontend spike (React/TS + `uPlot`/Canvas2D + local Python):** Approve a focused spike using React/TypeScript, `uPlot`, and Canvas2D communicating with the local Python engine over a narrow, transport-independent contract (shared by synthetic and recorded/live providers where practical). Use `pywebview` as the initial desktop-shell candidate, evaluate Tauri 2 longer-term (do not assume migration is cost-free), and retain `PySide6`/`PyQtGraph` as fallback.
- **D10 — Repository trajectory:** Keep PackScope and planning work in `codesamples` until shared components and Hemiscope implementation justify migrating to a **dedicated Apache-2.0 monorepo** (preserving Git history, attribution, `LICENSE`, and `NOTICE`).
- **D11–D12 — Hardware & audio spikes:** Approve a `sounddevice`/`soundfile` stereo synthesis/routing/channel-isolation spike and physical Muse MU-02 BLE bring-up + accelerometer/gyroscope artifact-detection investigation.

### Open decisions (require spike, hardware test, or future evidence)

- **Binary segment format (`.npy` vs. raw `.f64`):** Evaluate recovery from abrupt termination, embedded metadata, integrity/checksums, cross-language portability, and long-term readability before locking the Phase 1 recorder format.
- **Desktop shell migration (`pywebview` vs. Tauri 2):** Evaluate real packaging, OS WebView parity, and migration cost during/after the D09 spike.
- **Physical Muse MU-02 capabilities:** Confirm native BLE stability vs. BLED112 behavior, raw noise floor, and accelerometer/gyroscope channel availability on physical hardware.
- **Phase 3 hardware upgrade (Cyton vs. Unicorn; Pupil Neon vs. Tobii):** Defer until Phase 2 operational pilots demonstrate a concrete montage or micro-AOI bottleneck.
- **Pre-release license & binary inventory:** Pin exact dependency versions and audit native notices (including BrainFlow SimpleBLE and `libsndfile` dynamic linking) before public binary distribution.

## P0 — Confirmed implementation defects (reproduced against `ec65b15`)

All 119 existing offline tests pass (`5.43s`), and every P0 item below was independently reproduced in [TECHNICAL_PLAN_REVIEW.md](TECHNICAL_PLAN_REVIEW.md). Fix these incrementally while preserving existing regression fixtures:

| ID | Confirmed defect (reproduced) | Target PR & acceptance test |
| --- | --- | --- |
| **F01** | BrainFlow Cyton example (`examples/openbci_faa.py`, `README.md`) maps row indices `0/1` although Cyton EEG rows are `1–8`, silently dropping `F3`; `capabilities.frontal_asymmetry_possible` falsely returns `True` before `start()`; `EegFrame` omits declared units. | **PR 1:** Fake Cyton board fixture with nonzero EEG rows (`1..8`); verify actual channel values, unambiguous row/ordinal mapping, units, and honest `capabilities`; reject unmapped or duplicated channels. |
| **F02** | `ThinkGearSerialSource` declares `raw_eeg=True` but `read_snapshots()` omits raw-only packets; `ArduinoBrainSerialSource` (`timeout=0.0`) calls `readline()` without a byte accumulator, losing split lines (`lines_decoded=0, lines_rejected=2`). | **PR 1:** Split serial packets/lines at arbitrary byte boundaries, checksum failures, and reconnects; accumulate partial Arduino lines; align ThinkGear raw capability with exposed API. |
| **F04** | `muse_mu02_lsl_config()` 5th `Right AUX` channel poisons `assess_eeg_quality()` (`flatline_channel`); `EegFrame` accepts duplicate labels (triggering misleading `"not present"` in `band_power()`) and leaves `samples`/`timestamps` mutable in place; duplicate-timestamp policy must be explicit. | **PR 1:** Explicit `channel_roles` (flat `AUX` does not fail EEG gates), unique non-empty labels, read-only defensive copies (`flags.writeable = False`), explicit units, and documented duplicate-timestamp handling preserving quality-gate rejection. |
| **P01** | `AffineGazeCalibration.validation` reports training-fit error and collapses to `~1e-15` on 5-point 4-feature pure random noise (0 DOF); `README.md:310-320` snippet crashes with `CalibrationError`; `heatmap.py`, `fixations.py`, and `gaze/quality.py` accept uncalibrated/flagged samples while `runner.py`/`animation.py`/CLI reject them; CLI `generate-heatmap` bypasses `reporting/heatmap.py`. | **PR 2:** Separate training-fit vs. held-out validation (`n_fit > k + 1`); uniform `is_eligible_gaze()` across all modules; CLI calls `reporting/heatmap.py`. |
| **P02** | ROI overlap depends on list order (`next(...)`); `WindowAttribution` lacks trial/clock identity; `SessionRunner` hardcodes `F3/F4` FAA and binds all gaze dwell to FAA windows. | **PR 2:** Explicit overlap policy (`error`/`ambiguous`/`first_declared`), configurable channel pairs (`AF7/AF8` for Muse), and gaze-only execution independent of EEG windows. |
| **F03** | BrainFlow single startup wall-to-monotonic offset discards raw wall timestamps/drift; LSL `processing_flags=0` omits `time_correction()` and inserts sender timestamps directly into `timestamps_monotonic_s`, allowing silent zero-overlap joins. | **PR 3:** Preserve raw/receipt timestamps and explicit clock IDs; log clock-sync observations; refuse unmapped cross-clock joins. |
| **F05** | Bare `band_power()` is ungated; default 1-second Welch segments limit resolution and `nperseg` isn't exposed on `frontal_alpha_asymmetry`/`beta_to_theta_power_ratio`; `baseline.robust_z_score` is unused and untested. | **PR 3:** Distinguish raw numerical primitive vs. gated user-facing feature; expose full PSD/relative/log power and `nperseg`; add direct baseline tests. |
| **F06** | `io/serialization.py` allows exporting raw `EegFrame` with empty `consent_scopes=()`; device `start()` methods do not check consent; `privacy.py` and `models.py` hardcode PackScope sensory/stimulus/animation fields. | **PR 3 / PR 4:** Enforce consent scopes before capture and export; decouple generic core consent/manifest/reasons from PackScope-specific extensions. |

## Shared foundation: three concrete contracts & timing tiers

Instead of seven abstract upfront schemas, the shared core standardizes on **three concrete contracts**:

1. **Versioned `manifest.json` (written atomically):** `schema_version`, app/software version, pseudonymous `session_id`/`participant_code`, `consent_ref` (scopes & version), `status` (`recording` → `finalized` | `interrupted`), `timing_tier` (`tier1_software_block` | `tier2_hardware_verified`), device descriptors (model, firmware, route, reference, channel names, channel roles, units, nominal rate), segment inventory with SHA-256 checksums and sample counts, opaque `app_protocol` payload, and separately versioned `derivatives[]`.
2. **Chunked binary recording segments (`.npy` vs. raw `.f64` — open evaluation):** Binary float64 sample/timestamp blocks replacing bloated JSON float lists for continuous capture. A device disconnect, rate change, or montage change closes the current segment and opens a new one. Before locking the format, explicitly evaluate **`.npy`** versus **raw `.f64` + sidecar metadata** on: (a) abrupt-crash truncation/recovery, (b) self-describing header metadata, (c) checksum/integrity verification, (d) cross-language portability (Python, MATLAB/EEGLAB, Rust/Tauri, R), and (e) long-term archival readability.
3. **Append-only `events.jsonl`:** One JSON line per event (`event_id`, `event_type`, `phase`: `planned` | `requested` | `rendered` | `observed`, `clock_id`, `timestamp_s`, `host_monotonic_s`, `trial_id`, `payload`), including timestamped `clock_sync` observations (BrainFlow wall/monotonic pairs, LSL `time_correction()` readings) so drift history is preserved without a database.

### Timing tier policy (Tier 1 vs. Tier 2)

| Timing Tier | Definition & Evidence | Supported Uses | Explicit Limitations & Guardrails |
| --- | --- | --- | --- |
| **Tier 1 — Software / Block Timing** | Host monotonic timestamps + audio callback / display-flip timestamps + recorded clock-sync observations (`events.jsonl`). | PackScope static-label / shelf-array gaze dwell & comparisons; Hemiscope open-loop block protocols (e.g., 5–10 min baseline/exposure/recovery) and blinded N-of-1 longitudinal comparisons. | Does **not** prove physical acoustic or visual onset latency; OS buffering, display refresh, and Bluetooth can introduce tens to hundreds of ms of bias/jitter. UI badges, manifests, and exports must explicitly display `Tier 1 (Software/Block)` and block/warn against event-locked ERP/ASSR/phase or latency-sensitive closed-loop claims. |
| **Tier 2 — Hardware-Verified Physical Timing** | Route-specific photodiode (display) or electrical/acoustic loopback (audio) calibration records capturing bias, jitter, drift, and tail percentiles (p95/p99) for the exact hardware/OS path. | Event-locked ERP/ASSR/FFR analyses, phase-targeted stimulation, and latency-bounded closed-loop neurofeedback. | Must be re-qualified after material hardware, OS audio-route, or display-pipeline changes. Never inherited from another machine or from a "wired audio" label alone. |

## Parallel implementation tracks & dependency-ordered backlog

Work proceeds in four parallel tracks so foundational engineering never blocks usable applications:

- **Track A (Minimal Shared Core):** `R01–R04`, `R06–R07`, `R14`
- **Track B (PackScope Gaze-First MVP → v1):** `R08–R11` + stimulus presenter & eye-corner webcam features
- **Track C (Hemiscope Open-Loop & N-of-1 MVP → v1):** `R12–R13` + `sounddevice` spike + Muse IMU & optional `specparam`
- **Track D (Shared UI Shell — Parallel):** D09 spike (`React/TS + uPlot/Canvas2D + pywebview`) → synthetic clickable workbenches → live Python adapter

| ID | Track / Owner | Deliverable / gate | Depends on |
| --- | --- | --- | --- |
| **R01** | Track A (Foundation) | PR 1–3: Resolve confirmed P0 defects (`F01–F06`, `P01–P02`) & decouple `privacy.py`/`models.py`; preserve existing adapters/CLI/tests. | P0 baseline |
| **R02** | Track A (Foundation) | Clock/event contracts (`events.jsonl` + clock-sync observations) and explicit `Tier 1` vs. `Tier 2` labeling; replay refuses unmapped cross-clock joins. | R01 |
| **R03** | Track A (Foundation) | Consent-aware versioned `manifest.json`; enforce capture and export scope authorization end-to-end. | R02 |
| **R04** | Track A (Foundation) | Binary segment format decision (`.npy` vs. raw `.f64`) + crash-recoverable continuous recorder (`recording` → `finalized`/`interrupted`), checksums, and truncation/disk-full/disconnect tests. | R01–R03 |
| **S01** | Track D (Shared UI) | **D09 Spike:** React/TS + `uPlot` + Canvas2D over transport-independent Python API (`pywebview` candidate; evaluate Tauri 2; `PySide6`/`PyQtGraph` fallback) + accessible dark/light token layer. | Can run alongside R01 |
| **S02** | Track C (Audio/HW) | **D11–D12 Spikes:** `sounddevice`/`soundfile` stereo routing & channel-isolation spike; physical Muse MU-02 BLE bring-up & accelerometer/gyroscope artifact-detection evaluation. | Can run alongside R01 |
| **R06** | Track A (Foundation) | Per-channel quality masks, freshness checks, motion-assisted artifact gating (if S02 confirms Muse IMU), deterministic replay, and blink/jaw/motion/contact test fixtures. | R01–R04, S02 |
| **R07** | Track A (Foundation) | Full Welch PSD, absolute/log/relative power, explicit `nperseg`/resolution/units, baseline workflow with direct tests, plus optional offline `specparam`/FOOOF exploratory module. | R06 |
| **R08** | Track B (PackScope) | Eye-corner-normalized MediaPipe iris features, 9+4 held-out gaze validation, per-target drift/error, live **spatial-uncertainty error radius**, and uniform gaze eligibility. | R01–R02, P01 |
| **R09** | Track B (PackScope) | **Gaze-Only First-Class Exposure & AOI Ledger** (independent of EEG windows), ROI overlap/ambiguity policy, censoring rules, and minimal static / side-by-side shelf stimulus presenter. | R08, R02, P02 |
| **R10** | Track B & C (Both) | Seeded randomized / Williams-square counterbalanced schedules, **Hemiscope blinded N-of-1 multi-session crossover manager**, actual presentation/deviation ledger, and PackScope expected/blind/informed sensory phases. | R02–R03 |
| **R11** | Track B (PackScope) | Reproducible PackScope comparison reports (fixed heatmap scales, participant/trial denominators, missingness, gaze-only & optional-EEG views; no inferred preference). | R08–R10 (R07 optional) |
| **R12** | Track C (Hemiscope) | Original deterministic `48 kHz` stereo synthesis (binaural, monaural/physical-beat, AM, nonbeat + independent ambient/music/narration layers) with hashes/seeds, ramps, and layer metadata. | S02 (parallel with R01–R03) |
| **R13** | Track C (Hemiscope) | Safe open-loop playback (Tier 1 qualified), L/R stereo preflight, Bluetooth warning, non-auditory Stop/fade-out watchdog, underrun & rendered-event audit, and comfortable-level controls. | R02–R04, R12, S02 *(decoupled from Tier 2 R05)* |
| **R14** | Track A (Foundation) | Tested exchange exports: event-rich CSV/JSON tables and MNE/EEGLAB-compatible EDF+ (evaluate pure-Python Apache-2.0 `edfio`); XDF only for LSL streams, EEG-BIDS on collaborator demand. | R02–R04 |
| **R05** | Phase 3 (Tier 2 Timing) | **Tier 2 Physical Timing Qualification:** display photodiode and electrical/acoustic audio loopback rigs; report bias, jitter, drift/tails and unlock event-locked/closed-loop endpoints. | R02, R04, R13 / presenter |
| **R15** | Phase 3 (Study-driven) | Qualify one dedicated gaze import (Pupil Neon / Tobii) or configurable multi-channel EEG montage (Cyton / Unicorn) when Phase 2 pilots show a spatial/montage bottleneck. | Relevant Tier 1/2 & quality gates |
| **R16** | Phase 3 (Research) | Repeatable individualized alpha estimator (`unavailable` when no reliable peak) on appropriate montage and held-out clean baselines. | R07, R15 if needed |
| **R17** | Phase 2–3 (Hemiscope) | Operational open-loop & N-of-1 pilots with neutral codes, matched controls, prespecified primary endpoint, and honest null/interval reporting. | R10, R12–R14 |
| **R18** | Phase 3 (Hemiscope) | Supervised single-feature closed-loop amplitude feedback only after Tier 2 latency measurement, non-actuating replay, stable target, bounded 1-D audio layer, and neutral/paused fault fallback. | R05–R07, R13, target reliability |
| **R19** | Phase 3 (Hemiscope) | Sham/yoked learning study with donor provenance, transfer runs, independent outcomes, blinding checks, and equal safety gates. | R18 |
| **R20** | Research (deferred) | Offline sensor-level connectivity sensitivity/reliability study only; no global synchronization score or feedback target. | R05–R07, suitable hardware, named question |

`R01–R04`, `S01–S02`, and `R06–R14` deliver two complete, useful open-loop MVPs (PackScope Gaze-First MVP and Hemiscope Open-Loop & N-of-1 MVP). `R05` and `R15–R19` are Phase 3 advanced-research gates; `R20` remains deferred.

## PackScope domain requirements and pilot

- **First-class gaze-only MVP:** PackScope must deliver a complete packaging/label comparison workflow (stimulus import, ROI editor with live validated error-radius preview, 9+4 held-out calibration, counterbalanced single-label and side-by-side shelf-array presentation, comprehension/choice & sensory forms, and fixed-scale reports) without requiring an EEG device. EEG is an optional additive layer whose absence or rejection never invalidates gaze or self-reports.
- Record exact displayed image, crop/display transform, task wording, actual visible exposure, usable gaze, fixation dwell, and qualifying-fixation presence independently of EEG. Preserve loss, invalidity, and uncertainty. Never-fixated is censored/event-absent, not zero latency; loss may make first-event time uncertain.
- If held-out spatial error approaches AOI separation, surface the ambiguity visually (error-radius circle), merge regions, use macro-AOI shelf comparisons, improve the tracker, or drop the micro-AOI endpoint. Fix heatmap scales (perceptually uniform or monochrome) and time weighting across comparable variants.
- Record expected, blind-experienced, and informed-experienced sensory ratings as distinct phases with actual allocation/order. Keep comprehension, choice, and liking as direct outcomes. Gaze is inspection, not proof of reading or preference.
- Dedicated tracker import is justified by measured spatial need; defer dynamic shelf tracking, predictive saliency substitution, fixation-related EEG deconvolution, and additional physiology until a specific question warrants them.

## Hemiscope domain requirements and pilot

- **First-class blinded N-of-1 workflow:** Support repeated, randomized, partially blinded single-researcher crossover series across days/sessions (concealed neutral condition codes, automated allocation, deviation logging, post-series unblinding, and longitudinal EEG + self-report comparison) alongside multi-participant protocols.
- Original synthesis: deterministic `48 kHz` stereo DSP specifying carrier center/ear assignment, difference or modulation rate, depth, envelope/duty cycle, ramps, duration, level, sample rate, channel layout, seed/hash, and generator version; ambient noise, music, and original narration as separately controlled versioned layers.
- Preflight verifies stereo L/R assignment, swaps, mono/crossfeed, Bluetooth warning, output route, comfort, and participant-approved level (`dBFS` ≠ ear-level SPL). Accessible non-auditory stop/pause always overrides protocol. Stop on discomfort; never increase loudness for poor EEG.
- Distinguish auditory perception, beat-rate ASSR, carrier FFR, ongoing power, aperiodic `1/f` background (optional offline `specparam`/FOOOF investigation), connectivity, behavioral outcomes, and subjective reports. Muse MU-02 is `TP9/AF7/AF8/TP10` at nominal 256 Hz; investigate its accelerometer/gyroscope for motion-assisted artifact rejection while recognizing its montage ceiling (no `F3/F4`, central `Cz/FCz`, or posterior `O1/O2` coverage; no carrier FFR above 128 Hz Nyquist).
- Provide practical exploratory tools while labeling exploratory outputs clearly as exploratory rather than validated scientific claims.
- Later Phase 3 closed-loop controller (after Tier 2 timing and non-actuating replay): `configured → signal-check/calibrating → armed → active → degraded/paused/reconnecting → stopped/faulted`. One stable named-channel baseline-relative power feature controls one bounded audio layer with neutral/paused fallback on stale/invalid EEG or queue/writer fault, full adjustment ledger, and no disk/network/analysis I/O inside the real-time audio callback.
- Exclude proprietary narration, exercise sequence, branding, and Focus vocabulary; use original preflight, clear preparation, pacing, recovery, and optional reflection. No affiliation or clinical/state claims.

## Storage, privacy and exchange

Native archive keeps original files, manifest/version, protocol/consent reference, counts, clock/event evidence, hashes, incomplete status until finalized, and separately versioned derivatives. Crash recovery never silently marks partial capture complete. Govern deletion even for finalized archives.

Pseudonyms do not anonymize EEG/gaze/voice/video/free text. Separate identity key and consent documents; apply least privilege, encrypted disks/backups, restore/deletion tests, retention/withdrawal and backup-expiry policy. Authorization for capture, future reuse and sharing are distinct. Study owner determines legal basis and ethics review; no universal GDPR or clinical claim.

XDF retains LSL streams/clock offsets but is not a transaction engine. EDF+/BrainVision/EEGLAB exports need unit/scaling/sample/event checks; BIDS is a validated exchange copy, not capture format (XDF/FIF are not EEG raw encodings in the report's checked version). Preserve negative relative event onsets where applicable and actual channel versus electrode metadata; never invent coordinates. Round-trip tests must verify units, counts, marker identity and declared onset tolerance.

## Technology adoption register

| Direction | Proposal |
| --- | --- |
| BrainFlow / LSL | Retain optional acquisition/interoperability; audit actual pinned binary dependencies and SimpleBLE restrictions; do not force all streams through LSL. |
| `sounddevice` / `soundfile` | **Approved spike (Hemiscope audio):** MIT/BSD-3-Clause cross-platform playback and deterministic WAV/PCM handling (`libsndfile` dynamically linked). |
| `edfio` | **Evaluate (Export):** Pure-Python Apache-2.0 EDF/EDF+ writer for clean MNE/EEGLAB interoperability without BrainVision license restrictions. |
| `specparam` (FOOOF) | **Optional offline investigation (Hemiscope):** Apache-2.0 aperiodic (`1/f`) vs. periodic spectral decomposition. |
| React/TS + `uPlot` + Canvas2D (`pywebview` → Tauri 2) | **Approved frontend spike (D09):** MIT/Apache-2.0 stack over transport-independent local Python engine; evaluate Tauri 2 migration cost; keep `PySide6` (LGPL-3.0) + `PyQtGraph` (MIT) as fallback; **reject `PyQt6`** (GPL-3.0). |
| PsychoPy / OpenSesame | Learn from prepare/run, randomization and timing practice; use separately if needed; GPL review before integration. |
| MNE / EEGLAB | Export to; optional offline processing; verify pinned licenses (report notes EEGLAB documentation inconsistency). |
| OpenViBE / BCI2000 | External comparison workbenches only; AGPL/GPL/commercial rights review if later adopted. |
| OpenSync / NeuroPype | Reject as dependencies; maintenance and commercial runtime/license burden. |
| Pupil Core/Neon, Tobii | Benchmark/import only with actual equipment and task; verify exact LGPL/MIT/SDK terms and local data path. |
| WebGazer / DeepGaze | Reject/defer; GPL and unclear code/weight rights respectively per report; predicted saliency never replaces measured gaze. |
| Muse MU-02 | Validate actual existing BLE path and IMU (accelerometer/gyroscope) availability first; BLED112 deprecation is a report lead to verify. New models only for available hardware/study. |
| OpenBCI Cyton | Candidate when configurable F3/F4 plus posterior/artifact sites are required; Ganglion/Unicorn/EMOTIV only for concrete montage/access requirements. |

PackScope Apache-2.0/NOTICE obligations survive extraction and eventual migration to a dedicated Apache-2.0 monorepo; parent `codesamples` repository-wide rights are not established. Pin actual releases and inventory native libraries, notices, SDK terms, assets, and licenses before distribution. These are engineering proposals, not legal clearance.

## Phase gates and stopping decisions

0. **Engineering baseline & spikes:** confirmed P0 defects (`F01–F06`, `P01–P02`) resolved with regression tests; UI (`D09`), audio (`D11`), and binary format (`.npy` vs. `.f64`) spikes completed.
1. **Dual open-loop MVPs (Tier 1 timing):** PackScope Gaze-First MVP and Hemiscope Open-Loop & N-of-1 MVP both run end-to-end on the 3-contract crash-recoverable archive with scope-enforced consent, explicit `Tier 1` labeling, and accessible 3-mode UIs.
2. **Hardware qualification, interop & operational pilots:** physical Muse MU-02 (BLE + IMU) and webcam bench qualification completed; tested `edfio`/MNE exports; operational A/B packaging and open-loop/N-of-1 auditory pilots report repeatability, missingness, and honest intervals/null results.
3. **Tier 2 timing & gated closed-loop feedback:** route-specific photodiode/audio-loopback physical timing meets endpoint tolerance before event-locked inference or closed-loop actuation; non-actuating replay and bounded fault-safe supervised loop pass before any sham/yoked study.

Stop or redesign when spatial resolution cannot separate AOIs, peaks are unreliable, artifacts obtain rewards, or an adequately controlled study excludes the prespecified meaningful benefit. Connectivity remains deferred unless reference, power, artifact, duration and surrogate/reliability checks survive. No post-hoc endpoint shopping or moving thresholds to hide failures.

## Selected source pointers (from Manus report; not independently reverified here)

- [Ingendoh et al., 2023, systematic review of binaural-beat EEG evidence](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0286023) — five supportive, eight contradictory, one mixed study in review; heterogeneity precluded meta-analysis.
- [Orozco Perez et al., 2020, auditory responses and connectivity](https://www.eneuro.org/content/7/2/ENEURO.0232-19.2020) — carrier/beat responses and subjective outcomes differ.
- [Grosselin et al., 2021, alpha neurofeedback](https://pmc.ncbi.nlm.nih.gov/articles/PMC8445968/) — physiological learning did not establish a specific relaxation advantage.
- [CRED-nf consensus](https://academic.oup.com/brain/article/143/6/1674/5807912) — controls, prespecification, artifact policy and reporting.
- [Dunn et al., eye-tracking reporting guideline](https://pmc.ncbi.nlm.nih.gov/articles/PMC11225961/) — independent validation, drift and loss.
- [Smith et al., frontal asymmetry primer](https://pmc.ncbi.nlm.nih.gov/articles/PMC6449497/) — montage/reference/artifact constraints.
- [LSL clock synchronization](https://labstreaminglayer.readthedocs.io/info/time_synchronization.html) — clock evidence is not physical stimulus timing.

For the full literature and license audit, consult the original supplied report. No exhaustive literature review, patent clearance, physical validation or full test execution is claimed by this incorporation.
