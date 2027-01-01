<!-- SPDX-License-Identifier: Apache-2.0 -->
# Related projects and technical precedents

Reviewed 2026-12-31. External tools and community experiments are useful design precedents, not Hemiscope dependencies, endorsements, verified replications or promised integrations. Availability, source licensing, code security, detection accuracy and experimental claims must be assessed separately; this review did not run the tools, inspect their repositories or acquire proprietary recordings.

## Consumer EEG and stimulus inspection

| Source | Reported approach | Hemiscope opportunity / limitation |
| --- | --- | --- |
| [reddit-muse-eeg-2025](SOURCES.md#reddit-muse-eeg-2025) | A participant used a Muse S with sequential listening blocks, stage markers and four-channel 1-45 Hz spectrograms; reported plotting bugs. | Stage-relative, per-channel inspection and reproducible quality flags. Randomization, controls and independent validation were not reported; one self-experiment is not evidence of state-specific EEG. |
| [reddit-spectrum-2026](SOURCES.md#reddit-spectrum-2026) | Informal spectrogram inspection and perceived discontinuities. | Independent envelope, carrier and transition checks; channel phase differences alone do not prove a binaural beat. No copying/reconstruction of a commercial signal. |
| [reddit-audio-analysis-2025](SOURCES.md#reddit-audio-analysis-2025) | Describes a tool for separating tone, beat and modulation types. | Independent verification fixtures; source/license/accuracy not inspected. |
| [reddit-fft-2026](SOURCES.md#reddit-fft-2026) | Browser FFT/spectrogram tool with time-varying carrier detection; author reports bugs during transitions. | Explicit transition windows, uncertain/no-signal states and detector regression tests; no proprietary frequencies or wave timelines imported. |

These examples motivate the [proposed stimulus inspector](../validation/STIMULUS_VERIFICATION_PLAN.md) and already-planned quality and spectral work. They do not establish which frequencies or subjective states are produced by a protected recording. Hemiscope should use synthetic known-answer examples and user-authorized audio inspection, not fetch or reconstruct third-party recordings.

## Adaptive stimulation research

- [reddit-adaptive-muse-2023](SOURCES.md#reddit-adaptive-muse-2023): community member describes a browser-based binaural generator modulated by Muse EEG and reports personal observations. Not controlled evidence; do not assume safe or effective feedback. The application has not been run or audited.
- [monroe-ama-2025](SOURCES.md#monroe-ama-2025) and [neuphoria-research](SOURCES.md#neuphoria-research): provider-described research on baseline, wearable EEG and adaptive audio. See the [watchlist](RESEARCH_WATCHLIST.md) for negative findings, incomplete research and limitations.

### Candidate gated research progression (not an approved roadmap change)

| Stage | Purpose and safeguards |
| --- | --- |
| A. Fixed open-loop | Deterministic stimuli, independent recording, matched comparators, blinded crossover; qualify signal and acoustic path before human studies. |
| B. Offline personalization | Use completed independent training sessions to define a later locked protocol; evaluate on held-out sessions without tuning on evaluation data. |
| C. Shadow-mode adaptation | Record what a proposed policy would request without changing playback; replay and test missing, stale, noisy, delayed and contradictory data, bounded requests and participant stop. |
| D. Controlled closed-loop | Only after separate Phase 3 review and qualification; compare adaptive policy, fixed open-loop and a yoked/replayed nonadaptive sequence when suitable. |

A replay/yoked comparator keeps temporal variation without responding to current EEG; predeclare how to obtain and randomize sequences without leaking assignments or reusing evaluation data. Match safe output limits, contact quality, timing and expectancy as far as feasible. Avoid extrapolating from physiological proxy scores to experience or therapeutic claims.

No real-time actuation, autonomous level change, named-state detection or new device integration is authorized by this proposal. Phase 2 remains open-loop and qualification focused; physical timing and closed-loop stay gated in Phase 3 under the [approved direction](../HEMISCOPE_PROJECT_DIRECTION.md) and [Phase 2 roadmap](../PHASE_2_ROADMAP.md).
