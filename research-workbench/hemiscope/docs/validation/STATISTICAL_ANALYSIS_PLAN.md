<!-- SPDX-License-Identifier: Apache-2.0 -->
# N-of-1 statistical and interpretation plan

Proposed framework, not executable analysis or a registered study protocol. RV-007/008/012/013 in [reconciliation](../reviews/REVIEW_RECONCILIATION.md). Complete and freeze a specific protocol before unblinding. The existing stage summary is descriptive and only partially hardware qualified; no confirmatory inferences are claimed.

## Predeclare study design

For each hypothesis specify stable ID/revision, operational causal contrast (including why the comparator is suitable), primary outcome and analysis frequency/window/channel, secondary/exploratory outcomes, direction or two-sided null, randomized unit (session/block), assignment constraints, duration, washout, session count justification, stopping rule, quality/exclusions, missingness, protocol deviations and model/uncertainty. Separate run-in/feasibility data from confirmatory sessions. Avoid effect-dependent parameter changes or optional stopping. Report participant expectation and condition guess/confidence separately; do not adjust for post-treatment reports without justified causal interpretation.

For example H-002 compares monaural vs binaural at fixed chosen parameters after level and route qualification, under a predeclared contrast. If RMS or acoustic intensity is uncontrolled, do not attribute the contrast uniquely to dichotic processing. H-004 tests recovery-minus-baseline vs matched control, not a mystical aftereffect. A silence condition is not an inert matched control for auditory attention.

## Distinct outcome types and safeguards

| Outcome | Interpretation and qualification |
| --- | --- |
| Ongoing absolute band power, relative power, baseline z-score/dB | Descriptive stage change; not an evoked response. Record baseline rule and denominator, reference and window units. |
| Target-bin power or SNR | Predeclare resolution/bin and neighboring noise estimate; control spectral leakage, motion and stimulus contamination; narrowband power is not proof of endogenous entrainment. |
| Periodic vs aperiodic components | Proposed sensitivity analysis of spectral background and peaks; qualify fit quality and model range; no assumed oscillation when a peak is absent. |
| Phase-aligned evoked ASSR | Separate endpoint with qualified physical timing and phase-aligned epochs before FFT; unavailable without qualification. |
| Carrier FFR | Separate higher-frequency endpoint; unavailable on a nominal 256 Hz acquisition configuration for 250/400 Hz; another integrated system requires appropriate bandwidth, montage, timing, artifact qualification and implemented analysis. |
| PLV/iCOH/wPLI | Exploratory sensor-pair statistics; common reference and source mixing, estimator bias and multiple testing; no claim of anatomical communication. |
| Subjective report | Directly collected, not inferred from EEG; private assignment guesses until lock. |

Preserve actual channel labels/roles, units and device/profile provenance; avoid pooling configurations without a prespecified comparability policy. Keep typed result identifiers, units, timing and qualification, accepted/rejected windows, unavailable reasons and exploratory notice in every export/UI. Do not relabel ongoing power as ASSR/FFR or supported efficacy.

## Signal quality and statistical unit

Use contiguous, fixed complete windows within defined stage intervals; no bridging gaps, explicit tail and dropout policy, test sample-index and timestamp boundaries and chunk-size invariance. Predeclare artifacts, minimum usable data and filters. Treat consecutive windows as repeated measurements of one randomized session/block, not independent treatment assignments. A pilot of 20 sessions with 600 windows each is 20 session-level units if each session was randomized, not 12,000 independent observations.

Use prespecified session summaries or a justified hierarchical/serial model; report missing conditions, rejected windows, estimates and uncertainty. Randomization inference should follow the actual allocation restrictions and treatment units; block permutation/bootstrap only with justified exchangeability/dependence structure, not shuffle arbitrary adjacent windows. Include prespecified period/order, carryover/washout and timing of day; record sleep quality/vigilance, caffeine, posture, eye state, interruptions and other consented relevant covariates. Define multiplicity family and correction for multiple bands/channels/contrasts (e.g., predeclared FDR for exploratory families); primary endpoints must not be chosen post hoc. Low sample size or imbalance may make inference unavailable.

## Analysis validation

- Synthetic and offline fixtures: periodic signals plus aperiodic background, independent and shared artifact, phase-aligned vs phase-randomized trials, missing channels, jitter, gaps, short tails, chunk re-partitioning, nonstationarity and null contrasts.
- Detect timing incompatibility, leakage and insufficient windows; test no clinical/mental-state inference and explicit unavailable results.
- Simulation of the actual assignment, autocorrelation and missingness; show inference respects randomized unit and declared testing family, record uncertainty rather than promise a universal sample count or effect.
- Record code/config/registry version, lock and blind-state artifact before reveal; expose deviations and early unblinding distinctly. See [blinding plan](BLINDING_INTEGRITY_PLAN.md).

A single negative or inconclusive experiment is not proof against a general theory; preserve data, nulls and internal observations separately from external evidence. No claims about medical benefit, sleep staging, remote viewing, or quantum consciousness follow from these analyses.
