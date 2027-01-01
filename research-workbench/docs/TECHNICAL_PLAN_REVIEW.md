<!-- SPDX-License-Identifier: Apache-2.0 -->
# PackScope & Hemiscope — Independent Technical Plan Review

> **Status:** Proposed independent technical review. All architectural recommendations, roadmap revisions, and proposed documentation updates in this file require project-owner approval before adoption. Existing accepted baseline behavior is explicitly distinguished from proposed changes throughout.

## Review Provenance & Verification Environment

| Field | Verified Value |
| --- | --- |
| **Repository** | `https://github.com/ctoepfer/codesamples` |
| **Planning branch reviewed** | `origin/docs/hemiscope-project-direction` at `2c7c1463fd32bbf982cf3cf8508c0ae2d9aa5cc9` |
| **PackScope code snapshot** | `ec65b15da7aa3107978cd91f2354806c904f96b8` (`origin/master`; PackScope source/tests identical to local `master` `66ee157`) |
| **Path note** | This historical review predates the move to `research-workbench/`; the `packscope/…` paths below are as they were at review time. |
| **Documents inspected** | `packscope/README.md`, `packscope/docs/ARCHITECTURE.md`, `packscope/docs/VALIDITY_AND_SAFETY.md`, `packscope/docs/HEMISCOPE_PROJECT_DIRECTION.md`, `packscope/docs/RESEARCH_WORKBENCH_UI_DESIGN.md`, `packscope/docs/RESEARCH_DEVELOPMENT_ROADMAP.md`, stale duplicate `packscope/docs/PackScope Architecture.md`, Manus research report (`PackScope-Hemiscope-Research-Report.md`, 2026-12-10 UTC), and 4 visual concept assets (2 UI mockups + 2 diagrams) |
| **OS & runtime** | Linux `7.0.11-76070011-generic` (`x86_64`, `glibc 2.39`), Python `3.12.3` |
| **Installed core/reporting packages** | `numpy 1.26.4`, `scipy 1.11.4`, `matplotlib 3.6.3`, `Pillow 10.2.0`, `pytest 9.0.3` (note: `pyproject.toml` declares `matplotlib>=3.8`, yet all tests passed on `3.6.3`) |
| **Missing optional extras** | `brainflow`, `pylsl`, `pyserial`, `mediapipe`, `opencv-python` (`cv2`), `ruff` |
| **Tests actually executed** | `PYTHONPATH=packscope/src pytest packscope/tests -v` → **119 passed in 5.43s** (15 modules, 83 top-level test functions, including real GIF renders); `python3 -m packscope doctor`; `examples/quickstart_synthetic_demo.py`; `examples/homebrew_label_tasting_demo.py`; plus a dedicated non-destructive reproduction script verifying all Manus audit leads and newly discovered defects |
| **Blockers & remaining uncertainties** | No physical Muse MU-02, OpenBCI Cyton, MindFlex/Arduino, webcam, dedicated eye tracker, audio loopback rig, or photodiode hardware was tested. Native BLE stability, BrainFlow driver units/drift, MediaPipe real-world gaze accuracy, OS audio latency, legal/license clearances for bundled binaries, and IRB/ethics determinations remain unverified. **Passing 119 synthetic/mocked tests does not validate physical hardware.** |

### Classification Legend

- **Accept:** Well-supported and appropriate as proposed.
- **Revise:** Useful direction, but requires concrete modification to reduce risk, scope, or defect exposure.
- **Investigate:** Requires evidence, hardware testing, or a time-boxed technical spike before committing.
- **Defer:** Valuable long-term, but premature relative to initial minimum viable releases.
- **Reject:** Inappropriate, scientifically unsupported, license-incompatible, or unnecessarily costly.

---

## 1. Executive Assessment

### Overall Strengths

1. **Scientific integrity is unusually strong.** PackScope's core philosophy—explicit unavailable `MetricResult` values, strict separation of raw measurements from derived features and psychological hypotheses, refusal to relabel `AF7/AF8` as `F3/F4`, and explicit non-causality guardrails—is already encoded in real Python code and enforced by 119 passing offline tests.
2. **Product boundary between PackScope and Hemiscope is sound (`Accept`).** Keeping PackScope focused on visual attention, packaging/advertising comparison, and sensory evaluation while keeping Hemiscope focused on controlled auditory stimulation and EEG prevents a bloated "general neuroscience suite" that serves neither user well.
3. **Incremental extraction without a rewrite (`Accept`).** Preserving PackScope's working modules and regression fixtures instead of discarding them to build a greenfield framework is the right engineering decision.
4. **Honest treatment of Hemi-Sync / Monroe and consumer EEG (`Accept`).** Treating Hemi-Sync/Gateway materials strictly as historical/conceptual research inputs rather than specifications to copy—and separating ASSR, carrier FFR, ongoing power, connectivity, and self-report—protects both scientific credibility and intellectual property boundaries.

### Overall Weaknesses & Strategic Risks

1. **The "Foundation Trap" in `RESEARCH_DEVELOPMENT_ROADMAP.md` (`Revise`).** Front-loading 14 infrastructure/engineering work items (`R01–R14`), 7 formal prose contracts, crash-safe continuous recording, physical photodiode/loopback hardware qualification (`R05`), artifact-challenge recordings (`R06`), and multi-format export adapters (`R14`) before *either* application reaches a usable interactive state is the single highest risk to project completion for an independent developer. In particular, gating PackScope's static-label gaze workflow and Hemiscope's open-loop audio listening workflow (`R13`) behind hardware photodiode/loopback qualification (`R05`) conflates **sub-millisecond event-locked neuroscience requirements** with **seconds-to-minutes block/dwell product requirements**.
2. **Critical execution decisions remain unmade (`Investigate` / `Revise`).** The planning docs deliberately leave the frontend framework, desktop packaging architecture, audio synthesis/playback library, and binary recording format undecided—yet simultaneously propose building clickable interactive prototypes for both applications *before* selecting a UI framework. Without choosing a stack first, those prototypes risk becoming throwaway rework.
3. **Under-appreciated PackScope product unlock (`Revise`).** PackScope currently couples all ROI dwell attribution strictly to EEG `faa_metrics` windows (`pipeline/runner.py:93`). Independent breweries and packaging designers need a **Gaze-Only first-class mode** (calibrated webcam/tracker + stimulus presenter + AOI dwell + comprehension/choice + sensory tasting) that works with *zero* EEG hardware attached.
4. **Severe unspotted defects in current PackScope code.** Executing the test suite and reproducing audit leads confirmed every Manus finding and uncovered **six additional confirmed defects**—including a **0-degrees-of-freedom collapse in 5-point 4-feature gaze calibration** (`~1e-15` fake "validation error" on pure uniform random noise) and a **broken README calibration example** (`README.md:310-320`) that crashes with `CalibrationError` when run verbatim.
5. **UI mockup vs. specification tension (`Revise`).** While `RESEARCH_WORKBENCH_UI_DESIGN.md` rightly disclaims the 32-channel concept mockups, Section 10 layers ~25 dense research-audit diagnostics onto an already crowded 5-panel layout, and the concept mockups exhibit "mode schizophrenia" (mixing live recording, post-hoc scrubbing, ROI editing, and filled-out self-reports on the same screen).

### Feasibility Verdict

**Highly feasible for an independent developer with AI-assisted development—if and only if the roadmap is restructured around two narrow, genuinely useful open-loop MVPs backed by a minimal 3-contract shared core.** Trying to deliver all of `R01–R14` sequentially before building a working user experience will likely stall momentum.

### Comparison: Manus Research Report vs. Incorporated Planning Docs

| Topic | Manus Report (`PackScope-Hemiscope-Research-Report.md`) | Planning Docs (`docs/hemiscope-project-direction`) | Review Assessment |
| --- | --- | --- | --- |
| **Code audit status** | Inspected 15 test modules / 83 functions; ran only 2 ThinkGear parser tests (missing `pytest`/`scipy`). | Appropriately labeled leads as unverified `F01–F06`, `P01–P02` in `RESEARCH_DEVELOPMENT_ROADMAP.md`. | **Updated by this review:** All 119 tests executed and passed; all leads reproduced as **confirmed defects**, plus 6 new defects identified. |
| **Muse MU-02 real-world artifact evidence** | Highlighted Mikhaylov et al. (2024) nonphysiological temporal channels despite good contact, Ratti et al. (2017) repeatability issues, and Cannard et al. (2021) 13/37 missing alpha peaks. | Compressed into generic "no universal clean-EEG claim" in `RESEARCH_DEVELOPMENT_ROADMAP.md`. | **Omitted nuance (`Revise`):** Restore explicit requirement for raw waveform inspection and per-channel TP9/TP10 vs AF7/AF8 checks on Muse. |
| **Physical timing (`R05`) vs open-loop MVPs** | Required physical timing before *event-locked inference* and closed-loop feedback (§9 Phase 1/2). | `RESEARCH_DEVELOPMENT_ROADMAP.md` makes `R13` (Hemiscope safe playback) depend directly on `R05`. | **Overstated dependency (`Revise`):** Block-level audio listening (5–10 min) and static-label gaze dwell do not require photodiode/loopback rigs; split into Tier 1 (software/block) vs Tier 2 (hardware/event-locked). |
| **Shared-core contracts** | Described 7 conceptual contracts in prose (§7). | Copied all 7 contracts verbatim into `RESEARCH_DEVELOPMENT_ROADMAP.md` ("Shared foundation contract"). | **Over-complicated for v0.2 (`Revise`):** Collapse into 3 concrete file/runtime contracts (`RawSegment`, `EventLog` JSONL + clock obs, `SessionManifest`). |
| **Raw EEG capture storage format** | Recommended native local session folders over XDF/BIDS; did not specify binary vs JSON encoding. | Kept native local session folders without noting that `io/serialization.py` writes raw EEG arrays as giant JSON lists. | **Omitted engineering detail (`Revise`):** Must adopt chunked binary/NumPy capture (`.npy`/`.f64`) + append-only `.jsonl` events; JSON float arrays do not scale to 20-min 256 Hz sessions. |
| **Frontend stack & audio engine** | Outside Manus's primary scope; deferred. | Explicitly deferred in both `HEMISCOPE_PROJECT_DIRECTION.md` §12 and `RESEARCH_WORKBENCH_UI_DESIGN.md` §8, yet §8 schedules clickable prototypes anyway. | **Omitted critical decision (`Investigate`):** Run a 1-week spike to select frontend stack and `sounddevice`/PortAudio before building prototypes. |
| **Doc coherence & hygiene** | Audited single commit `ec65b15`. | Patched `HEMISCOPE_PROJECT_DIRECTION.md` via appended §15 rather than reconciling §11–12; left stale `packscope/docs/PackScope Architecture.md` in repo. | **Minor contradiction (`Revise`):** Reconcile §11–12 with §15 and remove/redirect the stale duplicate architecture doc. |
| **Licensing details** | Flagged BrainFlow SimpleBLE restrictions, EEGLAB license/README mismatch, BrainVision Apr 2025 terms, XDF wiki GPL vs impl BSD-2, WebGazer GPL-3+, DeepGaze unlicensed weights, no parent repo LICENSE. | Summarized cleanly in `RESEARCH_DEVELOPMENT_ROADMAP.md` Technology Adoption Register. | **Accepted (`Accept`)**, with addition: explicitly reject `PyQt6` (GPL-3.0) in favor of `PySide6` (LGPL-3.0) or MIT/Apache web stacks, and update `packscope/NOTICE`. |

---

## 2. Confirmed Technical Findings (Code & Test Audit)

### Regression-Test Baseline

Executed on `ec65b15` / local `master` (`66ee157`, identical PackScope code):

```bash
PYTHONPATH=packscope/src pytest packscope/tests -v
# Result: 119 passed in 5.43s (15 test modules, 83 top-level test functions)
```

Also executed cleanly:
- `PYTHONPATH=packscope/src python3 -m packscope doctor` → `reporting: available`; `brainflow`, `lsl`, `serial`, `webcam`: missing.
- `PYTHONPATH=packscope/src python3 packscope/examples/quickstart_synthetic_demo.py` → deterministic output (`FAA = 1.3839, 1.3805`; `0/2` rejected EEG frames; `0/480` rejected gaze samples).
- `PYTHONPATH=packscope/src python3 packscope/examples/homebrew_label_tasting_demo.py` → `N=6` synthetic observations + 2 rendered scanpath GIFs (temporary output cleaned up afterward).

> **Boundary reminder:** Every passing test uses synthetic NumPy arrays, fake BrainFlow/serial stubs, or preconstructed fixtures. None of these 119 tests validate real BLE connectivity, real electrode impedance/contact, real LSL network drift, or real webcam calibration accuracy.

### 2.1 Confirmed Defects (Reproduced)

All defects below were reproduced live via a non-destructive diagnostic harness against the unmodified source tree.

| ID | Classification | Exact Source Path & Lines | Confirmed Behavior & Reproduction Result |
| --- | --- | --- | --- |
| **F01** | Confirmed defect (Manus + **new subtlety**) | `src/packscope/devices/brainflow.py:49-53, 143`; `examples/openbci_faa.py:25-33`; `README.md:229-233` | `read_frame()` looks up `channel_labels` by BrainFlow **board row index** (`for index in eeg_channels`). On Cyton (EEG rows `1..8`, row `0` = package number), passing `--f3-index 0 --f4-index 1` (as documented in README/example) produces `frame.channel_names = ('F4', 'EEG_2', ..., 'EEG_8')`—silently dropping `F3` so `frontal_alpha_asymmetry(frame)` fails with `INSUFFICIENT_CHANNELS`. **New finding:** `capabilities.frontal_asymmetry_possible` (lines 49–53) inspects `channel_labels.values()` before `start()` and falsely returns `True` even when row `0` is not an EEG row. Also `frame.metadata` omits voltage units. |
| **F02a** | Confirmed defect (Manus) | `src/packscope/devices/thinkgear_serial.py:37, 63-73` | Declares `DeviceCapabilities(..., raw_eeg=True)`, yet exposes only `read_snapshots()`, which omits raw-wave packets (`[]` returned on a valid `0x80` raw-wave packet even though `_parser.valid_packets == 1`). No `read_frame()` or `read_packets()` method exists. |
| **F02b** | Confirmed defect (Manus) | `src/packscope/devices/arduino_serial.py:54, 66-74` | Opens pyserial with `timeout=0.0` (non-blocking) and calls `self._serial.readline()` without an internal byte accumulator. Splitting a valid 11-column line across two reads (`b"0,51,40,1,2"` then `b",3,4,5,6,7,8\r\n"`) returns `None, None` and records `lines_decoded=0, lines_rejected=2`—silently losing valid data on partial USB serial reads. |
| **F03a** | Confirmed defect (Manus) | `src/packscope/devices/brainflow.py:98, 133-141` | Computes a single startup offset `self._clock_offset_s = time.monotonic() - time.time()` and discards raw BrainFlow wall timestamps, paired observations, and drift history. When `np.any(wall_timestamps <= 0.0)`, it fabricates `host_estimate` timestamps ending at `time.monotonic()` without preserving raw evidence or guaranteeing non-overlap with the preceding frame. |
| **F03b** | Confirmed defect (Manus) | `src/packscope/devices/lsl.py:63, 75-89`; `src/packscope/pipeline/runner.py:44-95` | Creates `StreamInlet(streams[0], processing_flags=0)`, never calls `time_correction()`, never validates stream metadata (`nominal_srate`, `channel_count`, XML channel labels), and writes LSL sender-clock timestamps straight into `timestamps_monotonic_s`. Joining an LSL EEG frame at `t=100000..100002` with Python-monotonic gaze at `t=0..2` in `SessionRunner().run()` succeeds silently with `roi_dwell={}` and `fixation_count=0`—no clock-domain error is raised. |
| **F04a** | Confirmed defect (Manus) | `src/packscope/devices/muse.py:31, 163-183`; `src/packscope/analysis/quality.py:64-66` | `muse_mu02_lsl_config()` defaults to `include_aux=True` (`('TP9', 'AF7', 'AF8', 'TP10', 'Right AUX')`) with no channel-role distinction. A flat unconnected `Right AUX` channel causes `assess_eeg_quality()` to fail with `flags=('flatline_channel',)` and reject all 4 valid EEG channels (blocking AF7/AF8 FAA). |
| **F04b** | Confirmed defect (Manus + **new subtlety**) | `src/packscope/models.py:147-185`; `src/packscope/analysis/spectral.py:181-186` | Three `EegFrame` contract holes: (1) accepts duplicate `channel_names=('AF7', 'AF7')`—**new finding:** `_channel_index()` returns `None` when `len(matches) != 1`, causing `band_power(frame, 'AF7', ALPHA)` to return the misleading message `"Channel 'AF7' is not present in the frame."`; (2) `samples` and `timestamps_monotonic_s` are not copied or set `writeable=False`—mutating the caller's array after construction mutated `frame.samples[0, 0]` from `0.000` to `999999.000` in place; (3) duplicate timestamps (`diff == 0`) are accepted at construction (`diff < 0` check) and rejected only later in `assess_eeg_quality()`. |
| **F05** | Confirmed defect (Manus) | `src/packscope/analysis/spectral.py:35-89, 92-178`; `src/packscope/analysis/baseline.py:11-38` | (1) `band_power()` applies no quality gate—returned `AVAILABLE` on a frame flagged `('device_fault', 'flatline_channel', 'timestamp_gap')`. (2) Default Welch segment (`int(round(fs))`) yields ~1 s segments (`df = 1.0 Hz`) even on a 10 s frame, and `frontal_alpha_asymmetry()` / `beta_to_theta_power_ratio()` do not accept `nperseg`. (3) `baseline.robust_z_score()` is never called by `runner.py` or `cli/main.py` and has **zero test coverage** in `packscope/tests/`. |
| **P01a** | Confirmed defect (Manus + **2 critical new findings**) | `src/packscope/gaze/calibration.py:51-76`; `README.md:310-320` | (1) `AffineGazeCalibration.validation` computes in-sample training residuals, not held-out error. (2) **New critical finding (0-DOF collapse):** Fitting 5 target points with 4 iris features creates a `5 × 5` square design matrix (`0` degrees of freedom); feeding **5 pure uniform random noise vectors** produced `CalibrationValidation(median_error_norm=1.06e-15, percentile_95_error_norm=1.50e-15, rms_error_norm=1.09e-15, point_count=5)`—reporting virtually zero error on complete noise while predicting off-display on held-out inputs! (3) **New defect:** Running the verbatim calibration snippet from `README.md:310-320` **crashes with `CalibrationError: Calibration features are degenerate; vary head and eye position.`** because `right_x = left_x + 0.06` and `right_y = left_y` (rank 3 < 5). |
| **P01b** | Confirmed defect (Manus + **expanded scope**) | `src/packscope/reporting/heatmap.py:46`; `src/packscope/analysis/fixations.py:84`; `src/packscope/gaze/quality.py:28`; `src/packscope/cli/main.py:126-155` | Gaze eligibility diverges across six entry points. Given 10 uncalibrated (`calibration_id=None`), quality-flagged (`quality_flags=("blink",)`) samples: `assess_gaze_quality()` reports `valid_fraction=1.0`, `detect_fixations()` returns `1` fixation, and `render_gaze_heatmap()` plots `10` samples—whereas `SessionRunner` rejects `10/10`, `render_gaze_scanpath_animation()` returns `UNAVAILABLE (NO_VALID_SAMPLES)`, and CLI `generate-heatmap` rejects them. **New finding:** CLI `generate-heatmap` (`cli/main.py:126-155`) does not call `reporting/heatmap.py` at all; it implements an unrelated `matplotlib` 64×64 `histogram2d` with `viridis` and no stimulus image! |
| **P02** | Confirmed defect (Manus) | `src/packscope/analysis/attribution.py:52-55`; `src/packscope/pipeline/runner.py:77-94` | (1) Overlapping ROIs resolve implicitly via `next(...)` list order: reversing `[roi_a, roi_b]` to `[roi_b, roi_a]` silently flipped `1.0 s` of dwell at `(0.4, 0.4)` from `{'roi-a': 1.0}` to `{'roi-b': 1.0}`. (2) `WindowAttribution` lacks trial/exposure/clock identity. (3) `SessionRunner` hardcodes `F3/F4` FAA and binds all gaze dwell to `faa` windows; running a valid Muse MU-02 frame through `SessionRunner` fails every FAA window (`INSUFFICIENT_CHANNELS`). |
| **F06** | Confirmed defect (Manus) | `src/packscope/io/serialization.py:47-100`; `src/packscope/devices/*.py` | `to_dict(eeg_frame, ExportMetadata(..., consent_scopes=()))` succeeded with **zero consent scopes**—`_check_provenance()` checks internal consistency, not authorization. No device adapter accepts or checks `SessionConsent` before `start()`. |

### 2.2 Probable Defects & Hardware-Dependent Risks

- **`BrainFlowEegSource` `host_estimate` fallback discontinuities (`brainflow.py:133-138`):** If one chunk hits `wall_timestamps <= 0.0` while adjacent chunks use `wall_timestamps + offset`, timestamps can jump backward or overlap, breaking `SessionRunner`'s non-overlapping invariant.
- **`BLED112` deprecation in newer BrainFlow releases:** `muse.py` supports `MUSE_2016_BLED_BOARD`; verify against the pinned BrainFlow wheel before promising dongle support.
- **Muse dry-electrode temporal-channel artifacts:** Per Mikhaylov et al. (2024), TP9/TP10 can produce nonphysiological signals even when contact looks nominal; frame-level `assess_eeg_quality()` with default `max_absolute_amplitude=None` and `max_line_noise_ratio=None` will pass saturated or mains-dominated Muse recordings unless callers explicitly configure unit-aware thresholds.
- **`flatline_duration_s` minor loop/boundary quirk (`quality.py:77-86`):** Pure-Python inner loop over `np.diff(channel)` is slow on long recordings (vectorize with NumPy run-length checks) and measures `run` differences rather than `(run + 1)` samples.

### 2.3 Architectural Limitations (Current Codebase)

1. **PackScope domain leakage into core privacy and model files:** `privacy.py:43-58` hardcodes `allow_sensory_ratings` / `allow_sensory_freetext` onto `SessionConsent`, and `SessionManifest` (`privacy.py:94-107`) hardcodes `stimulus_id`, `stimulus_sha256`, and `calibration_id`. `models.py:30-56` packs PSD error sentences, sensory `ALL_CAPS` codes, and animation `ALL_CAPS` codes into a single `MetricReason` enum. Extracting a shared core requires decoupling these cleanly.
2. **Head-pose fragility in `gaze/mediapipe.py:53-68`:** `MediaPipeIrisFeatureExtractor` outputs raw full-frame image coordinates `(left.x, left.y, right.x, right.y)`. Any 1–2 cm lateral head shift translates all four features uniformly and breaks the affine screen map. Normalizing iris position relative to eye-corner landmarks (e.g., inner/outer canthi) plus head-pose/inter-ocular scale features is necessary for usable webcam gaze without a chin rest.
3. **Frame-level-only EEG quality reporting (`quality.py:46-53`):** `QualityReport` cannot distinguish which channel failed (e.g., noisy TP9 vs clean AF7/AF8) or whether buffered data are stale (freshness vs. signal quality).
4. **JSON raw-EEG serialization bloat (`io/serialization.py:54-56`):** Converting `EegFrame.samples` via `.tolist()` works for tiny unit-test fixtures, but a single 20-minute 4-channel 256 Hz Hemiscope session (~1.23M samples) expands to ~25–35 MB of non-appendable JSON.

### 2.4 Unimplemented Features & Unsupported Assumptions

- **Unimplemented:** Continuous session recorder & crash-safe archive; interactive webcam calibration/validation loop; dedicated eye-tracker concrete adapter; visual stimulus presenter & trial exposure ledger; randomized/counterbalanced allocation generator (`TastingProtocolMetadata.counterbalanced_order` is only a boolean declaration); all of Hemiscope (DSP synthesis, playback, preflight, protocols, auditory reporting); desktop UI for both apps.
- **Unsupported assumptions:** Synthetic/mocked test passes do not prove hardware readiness; `packscope/pyproject.toml` lacks a pinned lockfile; `packscope/docs/PackScope Architecture.md` is an outdated duplicate of `ARCHITECTURE.md` that omits both sensory joins and the planning-branch update.

---

## 3. Architectural Assessment

### 3.1 Proposed Boundary: Shared Core vs. PackScope vs. Hemiscope

**Verdict: `Accept` independent apps with a small shared Python core; `Revise` the contract scope and extraction details.**

| Module / Capability | Recommended Owner | Disposition & Rationale |
| --- | --- | --- |
| `devices/base.py`, `brainflow.py`, `muse.py`, `lsl.py` | **Shared core** (`biosignal_core` or `measure_core`) | Genuinely reused by both apps after fixing `F01`, `F03`, `F04`, `F06`. Add `channel_roles`, `units`, and raw timestamp retention. |
| `devices/thinkgear*.py`, `arduino*.py` | **PackScope** (or optional legacy extra in shared core) | Hemiscope has no credible research use for single-electrode relative ThinkGear/Arduino bands. Keep in PackScope (or optional `legacy-serial` extra) to avoid burdening Hemiscope. |
| `models.py` (`EegFrame`, `MetricResult`, `MetricStatus`, `MetricWindow`) | **Shared core** (split!) | Move EEG/metric contracts to shared core; keep `GazeSample` in PackScope! Make `MetricReason` a small core enum + allow app-defined `StrEnum` subclasses (`reason: str | StrEnum | None`) instead of one growing global enum. |
| `analysis/quality.py`, `spectral.py`, `baseline.py` | **Shared core** | Genuinely reusable after adding per-channel quality masks, freshness checks, full Welch PSD, absolute/log/relative band power, and baseline tests. |
| `privacy.py` (`SessionConsent`, `SessionManifest`, `atomic_write_json`) | **Shared core** (refactored) | Generalize `SessionConsent` to scope strings/enums (remove hardcoded `allow_sensory_*` fields from core; PackScope provides a thin compatibility helper). Generalize `SessionManifest` to hold core session/consent/device/file inventory + an opaque `app_metadata` dict. |
| Local binary/JSONL session archive, replay, MNE/EDF+ exporters | **Shared core** | Both apps need identical crash-safe recording, replay, and export provenance. |
| `gaze/*`, `analysis/fixations.py`, `attribution.py`, `exploratory.py`, `sensory_join.py`, `sensory/*`, `reporting/*`, `pipeline/runner.py` | **PackScope only** | Visual/packaging/sensory domain logic. Do **not** generalize `SessionRunner` into a universal engine. |
| Audio synthesis, stereo preflight, playback engine, auditory protocols, delivery audit, N-of-1 blinding, future feedback controller | **Hemiscope only** | Auditory stimulation and feedback domain logic. |

### 3.2 Simplifying the Data Contracts & Recording Architecture (`Revise`)

The Manus report and `RESEARCH_DEVELOPMENT_ROADMAP.md` specify **7 separate formal contracts** (Device, Stream, Clock, Event, Feature, Session, Derivative). Implementing 7 heavy abstract schemas upfront invites over-engineering before Hemiscope runs a single session.

**Proposed simpler architecture — 3 concrete on-disk/runtime contracts:**

1. **`manifest.json` (Session + Device + Consent + Derivative index, written atomically):**
   - `schema_version`, `app_name`, `app_version`, `session_id`, `participant_code`, `consent_ref` (granted scopes + version), `status` (`"recording" | "finalized" | "interrupted"`), `devices[]` (model, firmware, route, reference, channel names, channel roles, units, nominal rate), `segments[]` (file path, SHA-256, sample count, start/end receipt times), `app_protocol` (opaque app-owned block: visual stimuli/ROIs for PackScope or audio conditions/seeds for Hemiscope), and `derivatives[]` (separate versioned analysis outputs with input hashes and parameters).
2. **`segments/seg_NNN_eeg.f64` + `seg_NNN_meta.json` (or chunked `.npy` / `.npz` per segment):**
   - Append-only binary float64 stream (samples + original device timestamps + host monotonic receipt timestamps + optional package counters) flushed periodically. A device disconnect, rate change, or montage change simply closes `seg_001` and starts `seg_002`.
   - **Why binary instead of JSON?** Zero memory bloat, ~10× smaller on disk, fast `np.memmap` / chunk reads for UI timelines, and trivial crash recovery (truncate to last complete sample row; mark session `"interrupted"` if unfinalized on startup).
3. **`events.jsonl` (Append-only Event + Clock-Mapping Log):**
   - One JSON object per line (`event_id`, `event_type`, `phase`: `"planned" | "requested" | "rendered" | "observed"`, `clock_id`, `timestamp_s`, `host_monotonic_s`, `trial_id`, `payload`).
   - Clock-mapping observations (`event_type: "clock_sync"`, e.g., BrainFlow wall-vs-monotonic pair or LSL `time_correction()` sample) live directly in `events.jsonl` as timestamped records—giving full drift history without a separate database or complex clock-server abstraction!

### 3.3 Monorepo, Packaging, and Backwards Compatibility

- **Monorepo (`Accept` with hygiene fix):** Start with a single Python workspace (`packages/measure_core`, `packages/packscope`, `packages/hemiscope`, plus `ui/` if using web-shell desktop) so contract changes and cross-app replay tests are atomic.
- **Note on `codesamples` root licensing (`Investigate`):** The parent `codesamples` repository mixes unrelated projects (`brewpanel` MIT, `fermentrix`, `Drupal`, `packscope` Apache-2.0) and has no root `LICENSE`. Either keep PackScope + Hemiscope cleanly isolated under a dedicated subdirectory with its own `LICENSE`/`NOTICE` (e.g., keep `packscope/` working while adding sibling `measure_core/` and `hemiscope/`), or move the PackScope/Hemiscope workspace into its own Apache-2.0 repository once Hemiscope implementation begins.
- **Backwards compatibility (`Accept`):** During incremental extraction, keep `packscope.models`, `packscope.privacy`, `packscope.devices`, `packscope.analysis`, and the `packscope` CLI working via thin re-exports and compatibility wrappers (preserving `SessionConsent(..., allow_sensory_ratings=...)` and all 119 existing tests) until `v0.2` deprecations are intentional.
- **No acquisition daemon/IPC service (`Accept`):** Keep acquisition in-process in Python. If two processes ever need one headset simultaneously, use LSL rather than building a custom daemon.

---

## 4. PackScope Product & Engineering Recommendations

PackScope has a compelling, underserved audience—independent packaging designers, homebrewers, craft beverage makers, and small consumer-research teams who cannot afford \$20k+ Tobii/iMotions suites—provided it embraces the realities of affordable hardware.

| Priority | Recommendation | Class | Concrete Engineering & Product Rationale |
| --- | --- | --- | --- |
| **P1** | **Make Gaze-Only Mode a first-class workflow** | **Revise** | Decouple trial exposure and ROI dwell completely from `SessionRunner` EEG windows (`R09`). Small breweries and designers get immediate value from webcam/tracker gaze + comprehension/choice + sensory tasting without EEG hardware friction. EEG becomes an additive, optional layer that never invalidates gaze or tasting data. |
| **P1** | **Fix calibration math (`9+4` fit/validation) & add live error-radius overlay** | **Revise** | Fix `P01a` (0-DOF collapse) by requiring ≥ 9 calibration points plus ≥ 4 *held-out* validation points and reporting median/95th-percentile held-out error. In the ROI editor, render a translucent circle showing the participant's validated error radius directly over the package label—instantly showing when two small ROIs cannot be separated by webcam gaze. |
| **P1** | **Upgrade MediaPipe iris features to eye-corner-normalized coordinates** | **Revise** | `gaze/mediapipe.py` currently returns raw frame `(x, y)` iris centers, which fail on tiny head shifts. Normalize iris offset relative to inner/outer eye-corner landmarks and include inter-ocular scale / head-pose proxy features so unrestrained desktop viewing is meaningfully more robust. |
| **P1** | **Build a minimal Stimulus Presenter & Counterbalanced Scheduler** | **Revise** (missing from roadmap) | Currently PackScope has no way to *present* a stimulus or *generate* a counterbalanced sequence (`counterbalanced_order` is only a boolean flag). Add a minimal fullscreen/windowed static image presenter (single-label & 2–4 item side-by-side shelf array) with Williams-square / seeded randomized allocation and post-trial comprehension/choice prompt. |
| **P1** | **Unify gaze eligibility & consolidate heatmap implementations** | **Accept / Revise** | Centralize a single `is_eligible_gaze(sample)` helper used by `detect_fixations`, `assess_gaze_quality`, `render_gaze_heatmap`, `render_gaze_scanpath_animation`, `SessionRunner`, and CLI `generate-heatmap`. Make CLI `generate-heatmap` call `reporting/heatmap.py` (with optional background stimulus) instead of maintaining two incompatible renderers. |
| **P2** | **Support Macro-AOI Shelf Comparisons for webcam users** | **Revise** | Webcam gaze error (typically 2–4° visual angle) often cannot distinguish 10 pt tasting notes from ABV text on one label, *but* easily distinguishes 2–4 competing cans on a virtual shelf (`Which package was fixated first?`, `Total dwell per package`, `Time to find target style`). Make side-by-side / shelf-array comparisons a headline PackScope use case. |
| **P2** | **Separate Expected, Blind-Experienced, and Informed-Experienced sensory phases** | **Accept** | Extend `sensory/models.py` with an explicit `SensoryPhase` enum (`EXPECTED`, `BLIND_EXPERIENCED`, `INFORMED_EXPERIENCED`) and wire allocation/order records into `join_attributions_with_sensory()`. |
| **P2** | **Generate single-file participant/study comparison reports (HTML/Markdown)** | **Accept** | Fixed-scale comparable heatmaps, AOI dwell + first-fixation presence/censoring tables, usable-time denominators, calibration/dropout badges, and separate behavioral/sensory outcomes. |
| **P3** | **Add optional Pupil Neon / Tobii CSV/LSL import when an actual study needs micro-AOIs** | **Defer** | Do not build speculative tracker SDK wrappers before a concrete study hits webcam spatial limits. |
| **Never** | **Composite emotion / attention / purchase-intent scores** | **Reject** | Keep `analysis/exploratory.py` quadrants strictly opt-in and excluded from default reports and shared core. |

---

## 5. Hemiscope Product, Engineering & Experimental Recommendations

Hemiscope has genuine potential as an original, transparent auditory-neuroscience and self-experimentation workbench—distinct from Hemi-Sync, Gateway Experience, and commercial wellness apps.

| Priority | Recommendation | Class | Concrete Engineering & Experimental Rationale |
| --- | --- | --- | --- |
| **P1** | **Build a pure-Python deterministic stereo DSP synthesizer (`48 kHz` float64)** | **Accept** | Implement deterministic generators for: (a) binaural beats (separate L/R carriers, exact phase continuity), (b) monaural / physical beats (acoustic sum on both channels—essential active control), (c) sinusoidal AM and gated/isochronic envelopes (explicit depth, duty cycle, attack/release), and (d) matched non-beat controls (unmodulated carrier, filtered pink/brown noise, silence). Support independent versioned layers (ambient noise, original music, original narration) with SHA-256 hashes or seeds and per-layer gain (`dBFS`) so narration/music is a testable factor, not a confound. |
| **P1** | **Select `sounddevice` (PortAudio) + `soundfile` for playback & preflight** | **Investigate → Accept** | Run a short cross-platform spike verifying `sounddevice` (MIT) + `soundfile` (BSD-3-Clause) with pre-rendered or ring-buffered playback (zero disk/analysis I/O in callback), explicit output device selection, underrun (`status.output_underflow`) logging into `events.jsonl`, safe gain ceiling + soft limiter, and non-auditory Stop/Fade-Out override. |
| **P1** | **Build a mandatory Stereo Routing & Listening Preflight** | **Accept** | Before any binaural block: play left-only, right-only, and alternating verification tones with participant confirmation (catches OS mono downmix, swapped ears, and broken cables); display a clear warning if a Bluetooth output is selected (codec/spatial DSP/latency risk); let participant set a comfortable level while explicitly labeling `dBFS` ≠ calibrated ear-level `dB SPL`. |
| **P1** | **Support Blinded N-of-1 & Within-Person Multi-Session Protocols** | **Revise** (opportunity missed by Manus) | An independent researcher or citizen scientist often cannot immediately recruit 60 subjects. Adding built-in **blinded N-of-1 crossover schedules** (e.g., neutral condition codes `C-01 / C-02 / C-03` randomized across sessions/blocks, revealing condition mappings only after the planned series finishes) makes Hemiscope immediately valuable for disciplined self-experimentation and pilot validation. |
| **P2** | **Record Muse MU-02 Accelerometer/Gyroscope as a Motion Artifact Gate** | **Revise** (opportunity missed by Manus) | BrainFlow exposes MU-02's 3-axis accelerometer/gyroscope at zero extra hardware cost. Recording auxiliary motion telemetry alongside EEG provides an objective head-movement artifact marker/gate rather than relying solely on voltage amplitude cutoffs. |
| **P2** | **Add Offline Aperiodic (`1/f`) vs. Periodic Spectral Parameterization** | **Investigate** | Manus briefly noted aperiodic background shifts. Integrating optional offline `specparam` (formerly FOOOF, Apache-2.0) lets researchers check whether an observed theta/alpha power change reflects a true narrowband oscillatory peak versus a broadband `1/f` slope shift (common during drowsiness or dry-electrode drift). |
| **P2** | **Add Pre-Session Psychoacoustic Calibration (Optional Protocol Step)** | **Investigate** | Measuring a participant's beat-perception threshold, carrier comfort frequency, and L/R perceived loudness balance before a study improves active-control matching and yields interesting behavioral metadata even on 4-channel EEG. |
| **P3** | **Gated Single-Feature Closed-Loop Amplitude Feedback Prototype** | **Defer** (behind Tier-2 timing & replay gates) | Only after open-loop replay, Tier-2 physical latency measurement, and demonstrated offline within-person feature stability: connect *one* named-channel baseline-relative feature to *one* bounded audio layer (e.g., ambient filter/gain) with state machine (`configured → calibrating → armed → active → degraded/paused → stopped/faulted`), neutral/paused fallback on stale/noisy EEG or writer fault, and full adjustment ledger. |
| **P4** | **Offline Sensor Coherence / Phase / IAF Research Module** | **Defer** | Keep offline-only until hardware with central/posterior coverage (e.g., OpenBCI Cyton or Unicorn Hybrid Black) is qualified. Require imaginary coherency / debiased wPLI, matched usable duration, surrogate testing, and explicit `unavailable` returns when no repeatable alpha peak exists. |
| **Never** | **Focus-level classifiers, hemisphere-balance scores, copied Gateway sequences** | **Reject** | Scientifically unsupported and legally/ethically inappropriate. |

### How Far Can the Muse MU-02 Realistically Take Hemiscope?

| Capability / Research Question | Feasible on Muse MU-02 (`TP9/AF7/AF8/TP10`, 256 Hz, Fpz ref)? | Practical Limit & Required Hardware Upgrade |
| --- | --- | --- |
| Open-loop subjective & behavioral listening experiments (binaural vs monaural vs non-beat) | **Yes — fully viable** | None needed for subjective/behavioral endpoints; EEG recorded as exploratory secondary stream. |
| Within-person baseline-relative band power (delta/theta/alpha/beta) & `1/f` slope across baseline/exposure/recovery | **Yes — with strict gating** | Dry-electrode contact, ocular blinks (AF7/AF8), and jaw/temporal EMG (TP9/TP10) require raw waveform inspection + motion/amplitude/mains gates. |
| Lateral-frontal `AF7/AF8` asymmetry | **Yes — exploratory only** | Must stay labeled `AF7/AF8`; never equate to standard `F3/F4` FAA. |
| Slow-timescale single-channel amplitude neurofeedback prototype (e.g., eyes-closed frontal/temporal alpha) | **Borderline / Individual-dependent** | Must first prove repeatable signal & peak on the specific participant offline; expect high dropout and artifact sensitivity. |
| Beat-rate **ASSR** (e.g., 7 Hz or 40 Hz auditory steady-state response) | **Poor / Unreliable** | ASSR maxima are fronto-central (`Cz/FCz/Fz`), absent on MU-02. **Upgrade to OpenBCI Cyton (8 ch) or Unicorn Hybrid Black (8 ch)** + acoustic timing reference. |
| High-frequency **carrier FFR** (e.g., 400 Hz) | **Impossible** | Exceeds Muse's 128 Hz Nyquist limit; requires ≥ 1–2 kHz research amplifier. |
| Posterior dominant alpha / reliable **IAF** across participants | **Poor** | Occipital/parietal sites (`O1/O2/Pz`) absent; Cannard et al. (2021) lacked estimable IAF in 13/37 Muse files. **Upgrade to Cyton or Unicorn.** |
| Interhemispheric **coherence / phase synchronization / source maps** | **Not defensible** | Shared Fpz reference, volume conduction across 4 dry sensors, and temporal EMG confound sensor coherence. **Upgrade to ≥ 8–32 ch wet/active EEG** + offline surrogate/imaginary-coherency validation. |

---

## 6. UI Assessment & Frontend Technology Comparison

### 6.1 Critique of `RESEARCH_WORKBENCH_UI_DESIGN.md` & Uploaded Visual Mockups

The dark scientific-instrument aesthetic, semantic token separation, and prototype acceptance checklist in `RESEARCH_WORKBENCH_UI_DESIGN.md` are strong (`Accept`). However, inspecting both the specification and the 4 uploaded visual assets exposes concrete issues to fix **before** building prototypes:

1. **Mode schizophrenia in both uploaded UI mockups (`Revise`).** Both concept renders simultaneously show a live `"Session Recording 00:12:34"` header pill alongside a finished 30 s / 20:00 playback scrubber, ROI drawing tools (PackScope), a Loop toggle, and an already-completed Subjective Report (Hemiscope). Live Acquisition must be a **separate, low-distraction capture view** (preflight status, live signal traces + quality badges, current stage timer, prominent Stop/Pause button)—never interleaved with post-hoc scrubbing or editing tools.
2. **Scientific presentation bugs in the uploaded mockups (`Revise`):**
   - **Rainbow/jet colormaps** on PackScope's gaze heatmap and Hemiscope's spectrogram create perceptual banding artifacts and fail colorblind accessibility → replace with `viridis`/`cividis`/`magma` or neutral monochrome overlays.
   - **Color-coded metric direction:** Hemiscope colors `+24.1% α` and `+31.8% α/β` green and `-6.3% β` red; PackScope colors `+12.8%` dwell green → use neutral text for metric values and reserve green/amber/red exclusively for *operational/quality status*.
   - **Misclassified data layer:** PackScope's right inspector labels Fixations, Dwell Time, Dwell %, First Fixation, and Revisits as `"Measured Data"` → these are **Derived Metrics** (dependent on I-DT parameters and ROI definitions).
   - **Unblinded / confirmation-bias phrasing:** Hemiscope's mockup uses `"Focus Study"`, `"Binaural Beat - 10 Hz (Focus)"`, `BB_Focus_10Hz.wav`, and researcher note `"consistent with protocol"`; PackScope's note infers `"noticed and read"`.
   - **Dual redundant navigation:** Both mockups duplicate destinations across the left sidebar and top tabs (already flagged in `RESEARCH_WORKBENCH_UI_DESIGN.md` §3—ensure prototypes actually remove the duplication).
   - **Small audio-pipeline diagram contrast defect:** The uploaded open-loop diagram (`Audio stimulus → Participant → EEG capture → Offline analysis`) uses pale gray/white text on light-blue/light-gray boxes—nearly illegible on light backgrounds.
3. **Computed WCAG 2.1 Contrast Audit of Proposed Dark Tokens (`Revise`):**
   Computing exact WCAG 2.1 relative-luminance contrast ratios for the tokens in `RESEARCH_WORKBENCH_UI_DESIGN.md` §2 reveals:
   - **Passing (≥ 4.5:1 AA, most ≥ 7:1 AAA):** `text (#E5EDF5)` `12.99–16.04:1`, `muted (#A5B4C4)` `7.26–8.96:1`, `accent (#38BDF8)` `7.17–8.85:1`, `success (#34D399)` `7.99–9.86:1`, `warning (#FBBF24)` `9.20–11.36:1`, `error (#FB7185)` `5.71–7.04:1`, `channel-alt (#C084FC)` `5.81–7.18:1` across `canvas (#0B1118)`, `surface (#121B25)`, and `elevated (#1A2632)`.
   - **Failing:** `border (#30404F)` measures only **`1.78:1` (canvas), `1.63:1` (surface), `1.44:1` (elevated)**—acceptable for decorative panel hairlines, but **fails WCAG 2.1 SC 1.4.11 (≥ 3.0:1 non-text contrast)** for interactive control boundaries (inputs, checkboxes, sliders, outlined buttons). Add a dedicated `border-control` token (e.g., `#526A80`, ≥ 3.1:1 on `elevated`), a `focus-ring` token, and an `accent-foreground` token (`#0B1118` on `#38BDF8` = `8.85:1`; `#E5EDF5` on `#38BDF8` fails at `1.81:1`).
4. **Interface density / Section 10 scope bloat (`Revise`):** Section 10 of `RESEARCH_WORKBENCH_UI_DESIGN.md` adds ~25 diagnostic requirements onto the workspace. To avoid a "cockpit of doom" for small brewers and researchers, enforce **3-mode progressive disclosure**:
   - **Mode 1 — Prepare:** Study/stimulus/protocol setup, ROI editor (with error-radius preview), device + stereo/gaze preflight, consent gate.
   - **Mode 2 — Run Session:** Clean acquisition screen with real-time quality badges, stage progress, marker buttons, and giant Stop/Pause control.
   - **Mode 3 — Review & Compare:** Central canvas + synchronized scrubber + collapsible right inspector, with detailed clock/drift/segment provenance inside an expandable **Provenance Drawer** rather than always cluttering the primary canvas.

### 6.2 Frontend Technology & Desktop Architecture Comparison

The planning documents leave the frontend stack unselected. Evaluating realistic cross-platform options against real-time 256 Hz EEG rendering, deterministic Python DSP/hardware (`BrainFlow`, `NumPy`, `SciPy`, `sounddevice`), theming/accessibility, licensing compatibility with Apache-2.0, and zero-rework prototyping:

| Architecture Option | Python & Hardware Integration | Real-Time Plot & Canvas Performance | Audio & Visual Stimulus Control | Theme Tokens, Accessibility & Shared UI | Packaging & Maintenance | License Compatibility (with Apache-2.0) | Recommendation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1. Tauri 2 (or `pywebview` → Tauri) + React/TypeScript + `uPlot`/Canvas2D + Local Python Engine (FastAPI/WebSocket)** | Localhost HTTP + binary WebSocket to Python (`brainflow`, `scipy`, `sounddevice`). 4–32 ch @ 256–500 Hz is only 8–128 KB/s—trivial over loopback. | **Excellent** (`uPlot` renders 100k+ points at 60 fps on Canvas2D; HTML5 Canvas/SVG excels for interactive ROI drawing & waveforms). | Python `sounddevice` owns audio playback (deterministic clocks); native fullscreen window or dedicated presenter window for static stimuli. | **Best-in-class:** CSS custom properties for dark/light tokens, ARIA/keyboard a11y, i18n, shared `@workbench/ui` component library, highest AI-assisted dev velocity. | Two languages (Python + TS) + thin Rust Tauri shell (or pure-Python `pywebview` initially); ~15–25 MB shell + bundled Python. | **Clean:** Tauri (MIT/Apache-2.0), React/TS/uPlot (MIT), FastAPI (MIT). | **Primary Recommendation (`Accept` after 1-week spike)** |
| **2. PySide6 (Qt 6) + PyQtGraph** | **Native in-process** zero-copy NumPy arrays; single language (Python). | **Excellent** (`PyQtGraph` uses Qt GraphicsView/OpenGL for very high-rate multi-channel traces). | Native `sounddevice` + native Qt fullscreen `QWindow` control for visual stimulus presentation. | **Moderate:** QSS dark/light tokens, custom interactive ROI + multi-lane timeline widgets, and WCAG accessibility require more boilerplate than web CSS/HTML. | Single language; PyInstaller/Nuitka bundles (~80–150 MB); occasional Qt platform/DPI quirks on Linux Wayland/macOS. | **Compatible with care:** PySide6 is **LGPL-3.0** (requires dynamic linking & relinking notices); PyQtGraph is MIT. | **Strong Runner-Up (`Investigate` if single-language purity is preferred)** |
| **3. Electron + React/TypeScript + Python Sidecar** | Same localhost IPC as Tauri. | **Excellent** (Chromium Canvas/WebGL). | Same as Tauri (Python owns audio). | **Best-in-class** (same web stack as Tauri). | Heavy (~150+ MB Chromium per app + Python); higher RAM overhead than Tauri. | **Clean** (MIT), though Chromium third-party notices apply. | **Defer / Inferior to Tauri** unless WebView OS differences on Linux block Tauri. |
| **4. NiceGUI (FastAPI + Vue/Quasar)** *(used in sibling `brewpanel`)* | Native Python server + browser client. | **Weak for dense timelines:** Server-driven UI updates struggle with 60 fps multi-channel EEG, linked scrubbers, and interactive ROI geometry. | Browser tab lacks reliable desktop fullscreen/stimulus control. | Good for simple dashboards; awkward for multi-pane scientific workstations. | Simple Python-only install. | **Clean** (MIT). | **Reject** for PackScope/Hemiscope primary workbenches (great for `brewpanel`, wrong fit here). |
| **5. PyQt6** | Same as PySide6. | Same as PySide6. | Same as PySide6. | Same as PySide6. | Same as PySide6. | **Incompatible:** **GPL-3.0** (or commercial Riverbank license) conflicts with Apache-2.0 distribution. | **Reject** |

### 6.3 Can Synthetic Clickable Prototypes Be Built Without Rework?

**Yes—if you choose Option 1 (Web/TypeScript UI + typed local API contract) or Option 2 (PySide6) *before* coding the prototype.**
- Under **Option 1 (Recommended)**: Define a small typed transport interface (`SessionBackend` in TypeScript) backed initially by a **deterministic synthetic fixture adapter** (loaded from PackScope's own exported JSON/binary synthetic fixtures!). Build `@workbench/ui` (theme tokens, layout shell, channel trace viewer via `uPlot`, spectral plot, timeline scrubber, provenance drawer, consent/preflight panels) shared by both `packscope-ui` and `hemiscope-ui`. When the Python core is ready, swap the mock adapter for the localhost FastAPI/WebSocket client pointing at the real Python engine—**near-zero UI rework**, and the API boundary automatically enforces clean separation between presentation and measurement logic!
- **Start with `pywebview` (BSD-3-Clause) or plain `localhost` dev server during early prototyping**, then wrap in **Tauri 2** when packaging native installers—avoiding early Rust build-toolchain friction while keeping 100% of the React/TypeScript UI code intact.

---

## 7. Third-Party Technology & Research Assessment

### 7.1 Third-Party Technology Adoption Matrix

| Technology | Recommended Relationship | Class | License & Maintenance Notes |
| --- | --- | --- | --- |
| **BrainFlow** | **Optional integration** | **Accept** | MIT core + **SimpleBLE restrictions** (must preserve notices; do not redistribute SimpleBLE separately). Pin exact wheel version and audit native binaries before shipping. |
| **Lab Streaming Layer (`pylsl` / `liblsl`)** | **Optional integration / External interoperability** | **Accept** | `liblsl` is MIT; check ecosystem tools (`LabRecorder`, `pyxdf`) separately. Do not force in-process acquisition through LSL; fix `time_correction()` and metadata validation in `lsl.py`. |
| **`sounddevice` (PortAudio) + `soundfile`** *(missing from prior plans!)* | **Direct dependency (Hemiscope only)** | **Accept** (new) | `sounddevice` (MIT) / PortAudio (MIT) / `soundfile` (BSD-3-Clause, `libsndfile` LGPL-2.1 dynamically linked). Lightweight, cross-platform, deterministic callback audio for Python. |
| **`edfio`** *(missing from prior plans!)* | **Optional integration (Export)** | **Investigate** (new) | Pure-Python **Apache-2.0** EDF/EDF+ reader/writer (actively maintained)—far cleaner licensing and packaging than `BrainVision` (restricted Apr 2025 agreement) or C-extension EDF libraries. |
| **`specparam` (FOOOF)** *(missing from prior plans!)* | **Optional integration (Offline analysis)** | **Investigate** (new) | **Apache-2.0** Python library for separating aperiodic `1/f` slope from true oscillatory spectral peaks. High scientific value for Hemiscope offline analysis. |
| **MNE-Python** | **External interoperability (export target) + Optional offline dependency** | **Accept** | **BSD-3-Clause**. Export clean EDF+ / CSV+events / MNE-compatible structures; do not require MNE to capture or run basic analyses. |
| **EEGLAB** | **External interoperability (export target)** | **Accept** | MATLAB/Octave ecosystem; resolve core `LICENSE` (BSD-2-Clause) vs `README` (GPL) inconsistency before ever copying code. Exporting EDF+/events suffices. |
| **MediaPipe** | **Optional integration (PackScope webcam extra)** | **Revise** | **Apache-2.0**. Retain as optional landmark extractor, but upgrade to eye-corner-normalized features + held-out calibration validation. |
| **PsychoPy / OpenSesame** | **Architectural inspiration + External interoperability** | **Accept** | Both **GPL-3.0**. Learn from prepare–run separation, counterbalancing, and photodiode timing tests; never import into Apache-2.0 core. |
| **OpenViBE / BCI2000** | **External reference workbenches only** | **Accept** | OpenViBE **AGPL-3.0**; BCI2000 **GPL / commercial**. Useful to benchmark replay and timing diagnostics externally; do not embed. |
| **Pupil Labs (Core / Neon)** | **Deferred optional integration** | **Defer** | Pupil Core is **LGPL-3.0**; Neon `pl-realtime-api` Python client is **MIT**. Add one adapter only when an actual PackScope study owns hardware and requires micro-AOI accuracy. |
| **Tobii** | **External interoperability (CSV/export import) / Deferred** | **Defer** | Commercial Pro Lab & hardware-specific SDK licenses (noncommercial vs commercial redistribution). Benchmark/import files when owned; do not ship SDK runtimes prematurely. |
| **OpenSync (TAMUCogLab)** | **Architectural inspiration / Deferred** | **Reject** as dependency | MIT, but effectively unmaintained (last public commit Nov 2021) and overlaps with native/LSL capture. |
| **NeuroPype** | **Deferred** | **Reject** as dependency | Commercially licensed activation-gated engine; incompatible with local-first open-source distribution. |
| **WebGazer / DeepGaze IIE** | **Deferred / Excluded** | **Reject** | WebGazer is **GPL-3.0+** (conveyance applies to browser delivery); DeepGaze lacks clear code/weight license and predicted saliency must never substitute for recorded gaze. |
| **PyGaze / PyQt6** | **Excluded** | **Reject** | Both **GPL-3.0**—incompatible with Apache-2.0 distribution. |

### 7.2 Scientific Evidence & Feature Classification

| Category | Concrete Measurements / Features | Prerequisites & Guardrails |
| --- | --- | --- |
| **Established Measurements (`Accept` in MVP)** | Calibrated gaze coordinates, I-DT fixations, AOI dwell & first-fixation presence/censoring; literal per-channel Welch PSD (absolute, log, relative power); within-person median/MAD baseline normalization; explicit-channel `AF7/AF8` or `F3/F4` spectral conventions; deterministic stereo binaural/monaural/AM/non-beat synthesis; separate behavioral/comprehension/sensory self-reports. | Held-out gaze error checks; uniform eligibility gates; explicit units, channel roles, window/resolution params, usable duration, and missingness. |
| **Promising Experimental Features (`Investigate` / `Defer` with Gates)** | (1) Offline aperiodic `1/f` vs periodic peak decomposition (`specparam`); (2) Muse accelerometer motion-artifact gating; (3) Blinded N-of-1 auditory crossover protocols; (4) Individualized alpha frequency (IAF) targeting; (5) Beat-rate ASSR measurement; (6) Supervised single-feature closed-loop amplitude neurofeedback. | (1–3) Low cost, high signal-to-noise—test in v0.2–v0.3. (4–5) Require central/posterior EEG hardware (`Cyton`/`Unicorn`) + repeatability/acoustic-reference checks; return `unavailable` if no reliable peak. (6) Requires Tier-2 latency measurement, non-actuating replay, 1-D bounded audio control, neutral fallback on fault/stale data, and later sham/yoked control. |
| **Unresolved Research Questions (`Investigate`)** | Optimal carrier/envelope parameters for subjective calmness/focus; repeatability of Muse MU-02 AF7/AF8 spectra across days; real-world spatial error ceiling of eye-corner-normalized MediaPipe webcam gaze on 13–27" monitors; whether offline imaginary coherency / debiased wPLI is stable on 8-channel hardware during auditory beats. | Answer via small, predeclared operational pilots reporting confidence intervals and null results—never post-hoc endpoint shopping. |
| **Unsupported Claims (`Reject` / Excluded)** | Hemispheric synchronization from 4-channel headbands; named altered-consciousness or Hemi-Sync "Focus level" classifiers; emotion, confusion, engagement, or purchase-intent scores from FAA / beta-theta / gaze heatmaps; 4-channel cortical source maps; inferring taste liking or reading comprehension from dwell alone; sleep-phase closed-loop stimulation in waking MU-02 software. | Permanently excluded from default product scoring, shared schemas, and marketing claims. |

---

## 8. Revised Development Roadmap

### Critique of the Proposed 20-Item Backlog (`R01–R20`)

1. **Right spirit, wrong critical path:** `R01–R14` serialize 14 engineering tasks before user value, and couple `R13` (Hemiscope playback) to `R05` (photodiode/loopback hardware timing).
2. **Missing critical engineering items:**
   - **Frontend stack spike & shared UI shell** (omitted from `R01–R20` despite UI spec calling for parallel prototypes).
   - **Audio playback library spike** (`sounddevice` + `soundfile`).
   - **PackScope stimulus presenter & interactive webcam calibration loop** (needed to actually run a PackScope session!).
   - **Binary chunked capture format** (needed before `R04` continuous recorder).
   - **Decoupling `privacy.py` and `models.py`** before shared-core extraction.
3. **Confusing research-publication gates with software MVP gates:** CRED-nf sham/yoked cohorts (`R19`), 12–16 participant pilots (`R17`), and EEG-BIDS validation (`R14`) are **study-execution milestones**, not blockers to releasing usable open-loop v0.2 tools.

### Practical Minimum Viable Releases (MVPs)

- **PackScope MVP (`v0.2` — Gaze-First Comparative Packaging Workbench):**
  A solo brewer or packaging designer can import 2–4 versioned label images (or a side-by-side shelf mockup), draw versioned ROIs, run a 9+4 held-out webcam calibration (seeing the validated spatial error circle over their ROIs), present stimuli in counterbalanced order with a comprehension/choice + expected/blind/informed sensory form, optionally attach Muse MU-02 or OpenBCI EEG, and export a reproducible single-file comparison report (fixed-scale heatmaps, AOI dwell, first-fixation presence/censoring, exclusions, and raw session archive).
- **Hemiscope MVP (`v0.2` — Open-Loop Auditory Research Workbench):**
  A researcher or self-experimenter can configure neutral-coded binaural, monaural/physical-beat, AM, and non-beat conditions with optional versioned ambient/narration layers, run a stereo L/R routing & safe-level preflight, execute a staged Baseline → Exposure → Recovery protocol (including blinded multi-session N-of-1 crossover schedules) with an always-visible Stop control, record Muse MU-02 (or OpenBCI) EEG + motion + playback events to a crash-recoverable local archive, collect separate post-session self-reports, and review time-aligned waveforms, quality gaps, full Welch PSD, and baseline-relative spectral changes offline.

### Streamlined Parallel Development Tracks

Split physical timing into **Tier 1 (Software/Block Timing: host monotonic clock + callback/flip timestamps, ±50–100 ms, sufficient for static-label gaze dwell and 5–10 min auditory blocks)** vs. **Tier 2 (Hardware-Verified Timing: photodiode + electrical/acoustic loopback, required strictly before ERP/ASSR or closed-loop feedback)**.

```mermaid
flowchart LR
    subgraph Phase0["Phase 0: P0 Fixes & Spikes (2-3 wks)"]
      P0A["Fix F01-F06, P01-P02 + decouple privacy/models"]
      P0B["Spike: UI stack (Tauri/pywebview+React+uPlot) & sounddevice"]
    end
    subgraph Phase1["Phase 1: Parallel MVP Build (4-6 wks)"]
      T1["Track A: Minimal 3-Contract Core\nBinary/JSONL Recorder + Channel Quality + Full PSD/Baseline"]
      T2["Track B: PackScope MVP\nGaze-Only Exposure Ledger + 9+4 Calibration + Presenter + Report"]
      T3["Track C: Hemiscope MVP\nDeterministic DSP + Stereo Preflight + Staged Open-Loop Runner"]
      T4["Track D: Shared UI Shell\nTokens + uPlot Traces + Synthetic Prototypes -> Live Adapter"]
    end
    subgraph Phase2["Phase 2: Validation & Interop (3-4 wks)"]
      V1["Real Muse MU-02 & Webcam Bench Qualification"]
      V2["MNE / EDF+ (edfio) & CSV+Events Export + specparam Offline"]
      V3["Operational Pilots (PackScope A/B + Hemiscope Open-Loop / N-of-1)"]
    end
    subgraph Phase3["Phase 3: Gated Advanced Research (Optional)"]
      G1["Tier-2 Physical Timing (Photodiode / Audio Loopback)"]
      G2["Protocol-Driven Hardware (Cyton / Unicorn / Dedicated Tracker)"]
      G3["Gated Single-Feature Closed-Loop Feedback & Sham/Yoked Study"]
    end
    P0A --> T1
    P0A --> T2
    P0B --> T3
    P0B --> T4
    T1 --> V1
    T2 --> V1
    T3 --> V1
    T4 --> V1
    V1 --> V2 --> V3
    V3 --> G1 --> G2 --> G3
```

### Milestone Acceptance Criteria

| Phase | Milestone | Concrete Acceptance Criteria |
| --- | --- | --- |
| **Phase 0** | **Clean Baseline & Stack Lock** | All `F01–F06`, `P01–P02`, README crash, and 0-DOF calibration defects fixed with regression tests (`pytest` 100% green); `SessionConsent` / `SessionManifest` / `MetricReason` decoupled; frontend stack (`React/TS + uPlot + pywebview/Tauri`) and audio stack (`sounddevice + soundfile`) locked via working spikes. |
| **Phase 1** | **Dual Open-Loop MVPs** | (a) Shared core writes crash-recoverable binary/JSONL archives (`recording → finalized/interrupted`), blocks unauthorized capture/export by consent scope, enforces per-channel quality & freshness, and replays deterministically; (b) PackScope runs a complete Gaze-Only A/B packaging session with 9+4 held-out validation, error-radius display, and fixed-scale report; (c) Hemiscope synthesizes deterministic binaural/monaural/AM/non-beat stimuli, passes stereo preflight & stop/underrun tests, and replays synchronized EEG + audio timeline; (d) UI passes WCAG AA + SC 1.4.11 contrast and keyboard navigation checks. |
| **Phase 2** | **Hardware Qualification & Interop** | Bench tests executed on physical Muse MU-02 (BLE stability, raw waveform & blink/jaw/motion challenge, accelerometer gating) and physical webcam (measured held-out spatial error across 3 viewing setups); tested `edfio`/MNE round-trip export; initial small operational pilots completed and limitations documented. |
| **Phase 3** | **Tier-2 Timing & Gated Feedback** | Only entered if Phase 2 pilots justify it: photodiode/audio-loopback latency distributions measured (median + p95/p99); non-actuating closed-loop replay passes fault/staleness/queue-overflow tests; bounded 1-D feedback tested before any sham/yoked study. |

---

## 9. Decision Register

### 9.1 Decisions Recommended to Settle Now

| ID | Decision | Class | Recommendation & Rationale |
| --- | --- | --- | --- |
| **D01** | Keep PackScope and Hemiscope as independent apps sharing a small in-process Python core | **Accept** | Clear domain separation; avoids premature microservice/daemon complexity. |
| **D02** | Fix all confirmed `P0` defects (`F01–F06`, `P01–P02`, README crash, 0-DOF calibration) before extraction | **Accept** | Prevents migrating known bugs into shared infrastructure. |
| **D03** | Replace raw-EEG JSON array capture with chunked binary (`.f64`/`.npy`) + append-only `events.jsonl` + atomic `manifest.json` | **Revise** | Essential for crash-safe 20-minute 256 Hz sessions and fast UI timeline scrubbing. |
| **D04** | Decouple PackScope Gaze-Only workflow from EEG windows | **Revise** | Unlocks PackScope's core brewery/designer audience immediately without EEG hardware friction. |
| **D05** | Split timing qualification into Tier 1 (software/block) vs Tier 2 (photodiode/loopback) | **Revise** | Unblocks Phase 1 open-loop MVPs while keeping strict hardware gates on ERP/ASSR/closed-loop claims. |
| **D06** | Reject `PyQt6`, `PyGaze`, `WebGazer`, `DeepGaze`, `NeuroPype`, `OpenSync` as direct dependencies | **Reject** | Licensing incompatibilities (GPL-3.0/commercial/unlicensed) or maintenance/scope mismatch. |
| **D07** | Exclude Focus-level classifiers, hemisphere-balance scores, and purchase-intent composites permanently | **Reject** | Scientifically unsupported and contrary to both projects' core trustworthiness positioning. |
| **D08** | Remove mode schizophrenia, rainbow colormaps, and green/red physiological indicators from UI specs/prototypes | **Revise** | Enforces scientific presentation hygiene and WCAG accessibility from day one. |

### 9.2 Decisions Requiring Technical Spike or Owner Approval

| ID | Open Decision | Class | Owner Input / Spike Needed |
| --- | --- | --- | --- |
| **D09** | Frontend stack choice: **React/TS + `uPlot` (`pywebview` → Tauri 2) over local Python** vs. **PySide6 + PyQtGraph** | **Investigate** | Owner preference on two-language web-shell UX/zero-rework prototyping vs. single-language Python/Qt simplicity; 3-day spike rendering 4-ch 256 Hz EEG + linked scrubber. |
| **D10** | Repository boundary: stay inside `codesamples` vs. dedicated Apache-2.0 monorepo | **Investigate** | Owner decision; `codesamples` lacks a root license and holds unrelated projects (`brewpanel`, `fermentrix`, `Drupal`). A dedicated monorepo (or clean top-level workspace) is cleaner once Hemiscope code begins. |
| **D11** | Audio playback stack validation (`sounddevice` + `soundfile` across Linux PipeWire/ALSA, macOS, Windows) | **Investigate** | 2-day spike confirming stereo channel isolation, underrun reporting, and graceful Stop/fade-out on target OS(es). |
| **D12** | Muse MU-02 native BLE reliability on Linux/macOS with current BrainFlow wheel | **Investigate** | Hardware bring-up test on owner's physical MU-02 (confirm native BLE vs BLED112 deprecation and actual accelerometer channel availability). |
| **D13** | Target hardware upgrade path for Phase 3 (OpenBCI Cyton vs. Unicorn Hybrid Black; Pupil Neon vs. Tobii) | **Defer** | Decide only after Phase 2 operational pilots demonstrate a concrete spatial/montage bottleneck. |
| **D14** | Legal/license inventory prior to any public binary release | **Defer** (pre-release gate) | Audit pinned lockfile, BrainFlow SimpleBLE notices, `libsndfile` dynamic linking, and third-party notices before shipping installers. |

### 9.3 Proposed Documentation Updates (Not Yet Applied)

The following edits are **proposed** for owner approval before modifying the planning branch:

1. **`packscope/README.md`:** Fix the crashing calibration snippet at lines 310–320 (use ≥ 9 non-collinear points + separate held-out validation points) and fix the OpenBCI Cyton example at lines 229–233 (`--f3-index 1 --f4-index 2` or ordinal channel index semantics once `F01` is fixed).
2. **`packscope/docs/PackScope Architecture.md`:** Delete this stale duplicate (or replace with a pointer to `ARCHITECTURE.md`) to prevent contradictory architecture docs.
3. **`packscope/docs/HEMISCOPE_PROJECT_DIRECTION.md`:** Reconcile Sections 11–12 with Section 15 so open decisions and Stage A–E no longer contradict the research-informed roadmap.
4. **`packscope/docs/RESEARCH_WORKBENCH_UI_DESIGN.md`:** Add `border-control`, `focus-ring`, and `accent-foreground` WCAG-verified tokens; codify the 3-mode progressive disclosure split (`Prepare / Run / Review`) and move Section 10's deep diagnostics into collapsible Provenance Drawers; explicitly call out rainbow-colormap and mode-mixing fixes relative to the initial mockups.
5. **`packscope/docs/RESEARCH_DEVELOPMENT_ROADMAP.md`:** Update P0 leads from "audit leads" to "confirmed defects" (incorporating the 6 newly found issues); split `R05` into Tier 1 vs. Tier 2 timing so `R13` is unblocked for open-loop MVP; add UI stack spike, audio stack spike, PackScope stimulus presenter, binary capture format, and `privacy.py`/`models.py` decoupling; collapse 7 prose contracts into the 3 concrete contracts.

---

## 10. Recommended Next Actions

Each task below is scoped as a small, independently testable PR or spike:

1. **PR 1 — Fix `EegFrame` & Acquisition Defects (`F01`, `F02`, `F04`):**
   - Enforce unique non-empty `channel_names`, read-only defensive copies (`flags.writeable = False`), `channel_roles` (so `Right AUX` doesn't poison EEG quality), and declared `units` on `EegFrame`.
   - Clarify BrainFlow board-row vs. EEG-channel ordinal mapping, validate mapped labels at `start()`, fix `capabilities.frontal_asymmetry_possible`, and fix `examples/openbci_faa.py` + `README.md`.
   - Add an internal byte line-buffer to `ArduinoBrainSerialSource`; either expose `read_packets()` / raw frames on `ThinkGearSerialSource` or set `raw_eeg=False` honestly.
2. **PR 2 — Fix Gaze Calibration, Eligibility & ROI Overlap (`P01`, `P02`):**
   - Separate `fit_residuals` from `held_out_validation` in `AffineGazeCalibration`, require `n_fit > k + 1` (preventing 0-DOF collapse), and fix the crashing `README.md:310-320` snippet.
   - Centralize `is_eligible_gaze()` across `fixations.py`, `gaze/quality.py`, `heatmap.py`, `animation.py`, `runner.py`, and `cli/main.py` (making CLI `generate-heatmap` call `reporting/heatmap.py`).
   - Add explicit `overlap_policy` (`"error" | "ambiguous" | "first_declared"`) to `attribute_metric_windows()`, and make `SessionRunner` support configurable channel pairs (`AF7/AF8` for Muse) and gaze-only runs.
3. **PR 3 — Fix Clock Evidence, Quality/Spectral/Baseline & Consent Enforcement (`F03`, `F05`, `F06`):**
   - Preserve raw timestamps + clock domain IDs in `BrainFlowEegSource` and `LslEegSource` (enable `time_correction()` logging; refuse cross-clock joins without an accepted mapping).
   - Add per-channel quality reporting + freshness metadata; separate gated vs. raw `band_power`, expose `nperseg`/full-PSD/relative-power, and add direct unit tests for `baseline.py`.
   - Enforce `SessionConsent` scope authorization in device `start()` (or session coordinator) and in `io/serialization.py`.
4. **PR 4 — Decouple Core Contracts & Add Minimal 3-Contract Binary/JSONL Recorder:**
   - Refactor `SessionConsent`, `SessionManifest`, and `MetricReason` so PackScope-specific sensory/animation/stimulus fields live in PackScope extensions.
   - Implement chunked binary `.f64` + `events.jsonl` + atomic `manifest.json` (`recording → finalized | interrupted`) recorder and deterministic replay with crash/truncation/disconnect tests.
5. **Spike 1 — Frontend & Audio Stack Lock (3–5 days, parallel with PR 1–4):**
   - Verify `sounddevice` + `soundfile` stereo playback, channel isolation, underrun logging, and soft fade-out on Linux (and macOS/Windows if available).
   - Build a tiny single-screen spike comparing `pywebview`/Tauri + React + `uPlot` (over FastAPI/WebSocket) vs. `PySide6 + PyQtGraph` on 4-channel 256 Hz synthetic EEG to lock **D09**.
6. **Hardware Bring-Up Check (owner-led, 1–2 hours):**
   - Connect the physical Muse MU-02 via `packscope[brainflow]` on the target machine to verify native BLE discovery, actual sample rate, raw waveform noise floor, and accelerometer channel availability (**D12**).
7. **PR 5 — Hemiscope Open-Loop Synthesis & Preflight Core:**
   - Implement deterministic binaural/monaural/AM/non-beat + layered noise/narration generator (`48 kHz` float64) with SHA-256/seed provenance and L/R stereo preflight.
8. **PR 6 — PackScope Gaze-Only Exposure Ledger, Eye-Corner MediaPipe & Stimulus Presenter:**
   - Implement eye-corner-normalized MediaPipe iris features, 9+4 interactive calibration with error-radius calculation, counterbalanced static/shelf stimulus presenter, and EEG-independent trial exposure ledger.
