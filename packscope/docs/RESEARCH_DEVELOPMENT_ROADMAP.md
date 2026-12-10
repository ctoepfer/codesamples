<!-- SPDX-License-Identifier: Apache-2.0 -->
# PackScope / Hemiscope — research-informed development roadmap

**Status:** Proposed planning baseline; no implementation or hardware qualification implied.  
**Source:** Manus AI, *PackScope and Hemiscope: research and development decisions*, supplied by Charles Toepfer, evidence snapshot 2026-12-10 UTC. Repository audit pinned to [ec65b15](https://github.com/ctoepfer/codesamples/commit/ec65b15da7aa3107978cd91f2354806c904f96b8). The report inspected 15 test modules and 83 test functions but executed only two parser tests (both passed), plus limited CLI/shell checks. Missing pytest/SciPy prevented full execution; no hardware or participant testing. Findings below are audit leads, not independently reproduced defects or a current test result.

This document translates the report into original, actionable work items. It does not reproduce proprietary manuals or adopt third-party code. Source references in parentheses refer to report sections and numbered references.

## Decisions proposed for review

- Measurement reliability precedes interpretation, hardware expansion and feedback.
- Start with in-process Python and a small shared foundation in the existing repository; retain separate application entry points and release boundaries. Extract only against actual consumers, preserving existing PackScope CLI/imports/tests. Do not move the gaze/FAA-specific offline runner into the foundation.
- Native local session folders are the first capture/recovery unit; XDF is optional when LSL instruments actually require it. Export separately; do not require BIDS or a database for recording.
- Maintain raw observations, clock evidence and versioned derivatives separately. Consent gates run before acquisition and export, not merely at serialization.
- Synthetic clickable UIs can proceed in parallel with foundation work, but hardware-connected or participant-ready status requires the relevant gates below.
- Independent applications, original audio and neutral condition identifiers; no proprietary Gateway exercises, Focus classifiers, purchase-intent scores or hemisphere-balance composites.
- No new runtime framework, SDK, hardware purchase or package split is approved here. All dependency/license observations are provisional and need exact-version review.

## P0 — reproduce and triage the existing implementation audit

Before making changes, pin the development environment, run the full suite, confirm each issue against the target branch, and preserve regression fixtures. Use these stable work IDs in future PRs.

| ID | Audit lead (snapshot-specific) | Acceptance test |
| --- | --- | --- |
| F01 | BrainFlow Cyton example passes row indices 0/1 although EEG rows are reportedly 1–8; clarify ordinal versus board-row semantics, physical labels and units. | Fake board fixture with nonzero EEG rows; verify actual channel values, mapping and units; reject unmapped or duplicated channels. |
| F02 | ThinkGear serial advertises raw capability but public reads omit raw-only packets; Arduino nonblocking input may lose partial lines. | Split packets/lines at arbitrary boundaries, checksum failures and reconnect; either deliver declared raw data or report capability unavailable. |
| F03 | BrainFlow startup wall-to-monotonic offset loses source evidence; LSL sender timestamps are not Python-monotonic gaze timestamps. | Preserve raw/receipt times and explicit clock IDs; test drift, reset, reconnect, invalid timestamps and refuse unmapped cross-clock joins. |
| F04 | Muse LSL AUX can be treated as EEG; EegFrame labels may duplicate; frozen arrays remain mutable; duplicate timestamps need explicit policy. | Distinct channel roles and eligibility, unique labels, immutable archived bytes or defensive copies, documented timestamp rejection. Flat AUX does not invalidate unrelated EEG. |
| F05 | Bare band_power is ungated; baseline utility is not integrated or directly tested; one-second Welch segments limit resolution. | Distinguish low-level numerical primitives from eligible user-facing features; baseline tests for insufficient/degenerate data; persist spectral settings, resolution, units and quality policy. |
| P01 | Gaze calibration reports training residuals as validation; direct heatmap eligibility differs from other paths. | Separate fit/held-out errors; drift tests; same eligibility across reports, animation, pipeline and CLI. |
| P02 | ROI assignment first-containing rectangle depends on list order; attribution lacks clock/trial identity; runner hardcodes F3/F4. | Explicit overlap/ambiguity policy, trial IDs and accepted clock mappings; unsupported F3/F4 unavailable for Muse; configurable named-channel feature without silently changing old defaults. |
| F06 | Consent contracts and serializer do not enforce capture/export permission end-to-end. | Denied scopes prevent adapter start and unauthorized exports; independent valid modalities retained; revocation/withdrawal behavior tested. |

Primary code paths: devices/brainflow.py, muse.py, lsl.py, thinkgear_serial.py, arduino_serial.py; models.py; analysis/spectral.py, quality.py, baseline.py; gaze/calibration.py; reporting/roi.py, heatmap.py, animation.py; pipeline/runner.py; privacy.py and io/serialization.py under src/packscope. See report §2 refs 6–13, 38–70.

## Shared foundation contract

Define device identity (generation, firmware, SDK/build, route, reference, filters, physical electrodes, channel roles/units); stream identity (ordered channels, nominal rate, original timestamps/counters, host receipt, discontinuities); clock identity (domain/origin, mapping observations, validity interval, method, residuals/uncertainty, resets); event identity (session/block/trial, version, source clock, stable ID, linked records, planned/requested/rendered/physically observed onset separately); feature identity (source window, channel set, quality reasons, accepted duration, newest-sample time, calculation time, age, units, estimator/window/hop/baseline); session identity (pseudonym, consent reference, protocol/version, actual allocation, endpoints, deviations, file inventory); derivative identity (source hashes, revision/dependencies, processing and mapping history, exclusion masks).

Freshness is independent of data quality. Device/rate/montage/unit changes start a new segment. No zeros for missing samples or invented clock mapping. Reanalysis creates a new derivative. Preserve typed unavailable results, app-specific payloads/reasons and independent valid modalities.

## Dependency-ordered implementation backlog

| ID | Owner | Deliverable / gate | Depends on |
| --- | --- | --- | --- |
| R01 | Foundation | Reproduce/correct acquisition contract audit F01–F04; preserve existing adapters. | P0 |
| R02 | Foundation | Clock/event contracts; replay refuses incompatible clock joins. | R01 |
| R03 | Foundation | Consent-aware local archive and versioned manifests; capture/export scope enforcement. | R02 |
| R04 | Foundation | Continuous recorder; counters, checksums, incomplete/finalized states; crash, disk-full, disconnect and partial-write tests. | R01–03 |
| R05 | Both | Physical timing qualification: display photodiode, audio electrical/acoustic loopback as applicable; report bias, jitter, drift/tails and endpoint-specific tolerance. | R02, R04, stimulus drivers |
| R06 | Foundation | Shared feature eligibility/freshness, deterministic replay and artifact challenges (blink/jaw/motion/contact); no universal clean-EEG claim. | R01–04 |
| R07 | Foundation | Full spectra, absolute/log and relative power, explicit parameters and usable duration; baseline workflow with direct tests. | R06 |
| R08 | PackScope | Held-out gaze validation and per-target drift/error; uniform eligibility. | R02–03, P01 |
| R09 | PackScope | Exposure ledger independent of EEG windows; ROI overlap/boundary and censoring rules. | R08, R02, P02 |
| R10 | Both | Seeded/randomized or balanced planned allocation and actual presentation ledger, deviations/form versions; PackScope sensory phases. | R02–03 |
| R11 | PackScope | Participant/trial comparisons, fixed scales, missingness and consistent inclusion; no inferred preference. | R07–10 |
| R12 | Hemiscope | Original deterministic binaural, physical-beat/AM and nonbeat audio fixtures, routing, hashes/seeds, ramps and layer metadata. | Can prototype alongside R01–03 |
| R13 | Hemiscope | Safe playback, stop/watchdog, output-route and rendered-event audit, level verification. | R04–05, R12 |
| R14 | Foundation | Event-rich exports and tested MNE/EEGLAB-compatible conversions; XDF only for LSL need, EEG-BIDS when collaborator requires. | R02–04 |
| R15 | Study-driven | Qualify one dedicated gaze import or configurable EEG montage if the endpoint warrants it. | Relevant timing/quality gates |
| R16 | Research | Repeatable individualized alpha estimator only with appropriate montage and held-out clean baselines; unavailable if no reliable peak. | R07, R15 if needed |
| R17 | Hemiscope | Controlled open-loop pilot with one primary endpoint, neutral labels, matched controls and prespecified analysis. | R10, R12–14 |
| R18 | Hemiscope | Supervised single-feature feedback only after non-actuating replay, measured end-to-end latency, stable target and bounded neutral fallback. | R05–07, R13, target reliability |
| R19 | Hemiscope | Sham/yoked learning study; donor provenance, transfer runs, independent outcomes, blinding checks and equal safety gates. | R18 |
| R20 | Research (deferred) | Offline sensor-level connectivity sensitivity/reliability study only; no global synchronization or feedback target. | R05–07, suitable hardware, named question |

R01–14 are proposed engineering/optional interoperability work; R15–19 require study approval and specific gates; R20 is deferred. Numbering expresses dependencies, not deadlines. No item is marked implemented.

## PackScope domain requirements and pilot

- Record exact displayed image, crop/display transform, task wording, actual visible exposure, usable gaze, fixation dwell and qualifying-fixation presence independently of EEG. Preserve loss, invalidity and uncertainty. Never-fixated is censored/event absent, not zero latency; loss may make first-event time uncertain.
- If held-out spatial error approaches AOI separation, merge regions, declare ambiguity, improve tracker or drop endpoint. Fix heatmap scales and time weighting across comparable variants. Report participant/trial denominators rather than treating windows as independent participants.
- Record expected, blind-experienced and informed-experienced sensory ratings as distinct phases with actual allocation/order. Keep comprehension, choice and liking direct questionnaire/behavior outcomes. Gaze is inspection, not proof of reading or preference; EEG is exploratory and cannot erase otherwise valid gaze/self-report.
- Pilot proposal: compare two original label variants under a fixed comprehension task, balance order/position, predeclare one claim AOI and qualifying-fixation probability during visible exposure. Dwell/comprehension secondary. Assess usable-data yield, repeatability and boundary sensitivity before larger studies; include multiple products if generalization is intended.
- Dedicated tracker import is justified by measured spatial need; defer dynamic shelf tracking, predictive saliency substitution, fixation-related EEG deconvolution and additional physiology until a specific question warrants them.

## Hemiscope domain requirements and pilot

- Original synthesis: carrier center/ear assignment, difference or modulation rate, depth, envelope/duty cycle, ramps, duration, level, sample rate, channel layout, seed/hash and generator version; narration/noise/music as separately controlled layers.
- Preflight verifies stereo assignment, swaps, mono/crossfeed/leakage, output route, comfort and participant-approved level. Digital dBFS or volume percentage is not ear-level SPL. Start with wired audio as a controllable route, not a latency guarantee. Accessible non-auditory stop/pause always overrides protocol. Stop on discomfort; never increase loudness for poor EEG.
- Distinguish auditory perception, beat-rate ASSR, carrier FFR, ongoing power, connectivity, behavioral outcomes and subjective reports. Muse MU-02 is TP9/AF7/AF8/TP10 at nominal 256 Hz; no F3/F4 or posterior/central coverage, no high-frequency carrier FFR outside acquisition bandwidth. Use an appropriate central montage and acoustic reference for an ASSR-specific study.
- First pilot proposal: coded within-person binaural versus matched nonbeat and physical-beat comparator; one prespecified subjective calmness-change contrast if that is the question, EEG exploratory. Match duration, carriers/energy/level/ramps as practical and document residual differences. Hold narration/soundscape constant or omit; record expectation, beat detectability, pleasantness, condition guesses, hearing context, interruptions and usable duration. A 12–16-person feasibility cohort is an illustrative operational pilot, not efficacy power justification. Confirmatory sample needs justified effect and within-person variability.
- Later controller: configured → signal-check/calibrating → armed → active → degraded/paused/reconnecting → stopped/faulted. Replay without actuation first. One stable named-channel baseline-relative power feature controls one bounded audio layer; causal smoothing, hysteresis, dwell and rate limits versioned. On stale/invalid input or queue/writer failure, block adaptation and fade to neutral or pause. Recovery needs fresh contiguous history/recalibration. Never punish dropout.
- Adjustment ledger links EEG window, age, quality, raw/smoothed value, baseline, controller state, previous/requested/bounded parameter, ramp, scheduled audio frame, acknowledgement, underruns/suppressed commands, route and available physical evidence. Never equate command intent with acoustic onset. Do not put disk/network/analysis in real-time audio callback.
- Exclude proprietary narration, exercise sequence, branding and Focus vocabulary; use original preflight, clear preparation, pacing, recovery and optional reflection. No affiliation or clinical/state claims.

## Storage, privacy and exchange

Native archive keeps original files, manifest/version, protocol/consent reference, counts, clock/event evidence, hashes, incomplete status until finalized, and separately versioned derivatives. Crash recovery never silently marks partial capture complete. Govern deletion even for finalized archives.

Pseudonyms do not anonymize EEG/gaze/voice/video/free text. Separate identity key and consent documents; apply least privilege, encrypted disks/backups, restore/deletion tests, retention/withdrawal and backup-expiry policy. Authorization for capture, future reuse and sharing are distinct. Study owner determines legal basis and ethics review; no universal GDPR or clinical claim.

XDF retains LSL streams/clock offsets but is not a transaction engine. EDF+/BrainVision/EEGLAB exports need unit/scaling/sample/event checks; BIDS is a validated exchange copy, not capture format (XDF/FIF are not EEG raw encodings in the report's checked version). Preserve negative relative event onsets where applicable and actual channel versus electrode metadata; never invent coordinates. Round-trip tests must verify units, counts, marker identity and declared onset tolerance.

## Technology adoption register

| Direction | Proposal |
| --- | --- |
| BrainFlow / LSL | Retain optional acquisition/interoperability; audit actual pinned binary dependencies and SimpleBLE restrictions; do not force all streams through LSL. |
| PsychoPy / OpenSesame | Learn from prepare/run, randomization and timing practice; use separately if needed; GPL review before integration. |
| MNE / EEGLAB | Export to; optional offline processing; verify pinned licenses (report notes EEGLAB documentation inconsistency). |
| OpenViBE / BCI2000 | External comparison workbenches only; AGPL/GPL/commercial rights review if later adopted. |
| OpenSync / NeuroPype | Defer dependency/embedding; maintenance and runtime/license burden. |
| Pupil Core/Neon, Tobii | Benchmark/import only with actual equipment and task; verify exact LGPL/MIT/SDK terms and local data path. |
| WebGazer / DeepGaze | Defer; GPL and unclear code/weight rights respectively per report; predicted saliency never replaces measured gaze. |
| Muse MU-02 | Validate actual existing BLE path first; BLED112 deprecation is a report lead to verify. New models only for available hardware/study. |
| OpenBCI Cyton | Candidate when configurable F3/F4 plus posterior/artifact sites are required; Ganglion/Unicorn/EMOTIV only for concrete montage/access requirements. |

PackScope Apache-2.0/NOTICE obligations survive extraction; parent repository-wide rights were not established by audit. Pin actual releases and inventory native libraries, notices, SDK terms, assets and licenses before distribution. These are report-derived proposals, not legal clearance.

## Phase gates and stopping decisions

0. **Engineering baseline:** full regression suite, resolved audit leads and shared replay contracts without cross-app domain imports.
1. **Recording/timing:** loss accounting, recovery and scope tests pass; route-specific physical timing meets endpoint tolerance before event-locked inference.
2. **Narrow open-loop apps:** independent analyst reconstructs stimulus, allocation/delivery, exposure, calibration, exclusions and outcomes. Unqualified routes disable timing-sensitive features.
3. **Pilot:** usable data, repeatability, missingness and feasibility justify a confirmatory question; report intervals/null results, not efficacy marketing.
4. **Feedback:** non-actuating replay, bounded/fault-safe supervised loop, latency/feature age measured; subsequent sham/yoked study separates physiological regulation and independent benefit.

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
