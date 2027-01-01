<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hemiscope Phase 2: review-driven work packages

Status: proposed sequencing for review. This is an elaboration of the approved [project direction](HEMISCOPE_PROJECT_DIRECTION.md#11-approved-development-sequence-reconciled-with-roadmap), not a replacement for the workbench-wide phases. In particular, Phase 2 remains hardware qualification, offline spectral extensions and operational pilots; Tier 2 physical timing and closed-loop actuation remain Phase 3 unless separately approved. Bench timing observations in Phase 2 inform that gate; they do not confer Tier 2 qualification.

Baseline: [PR #11](https://github.com/ctoepfer/codesamples/pull/11) `a4500b97b3df6671922e8e4c1a68147111939a76`. [Research history](provenance/HISTORY.md) explains the long lineage; [review reconciliation](reviews/REVIEW_RECONCILIATION.md) is the issue register.

## Work packages and exits

| Package | Scope | Dependencies and proposed exit criteria |
| --- | --- | --- |
| 2A - review and docs | Preserve supplied reviews, static reconciliation, history and limitations. | Review this PR; stable RV IDs and clear status. No runtime changes. |
| 2B - registry foundation | Packaged stdlib JSON, versioned schema, stable IDs, parameter origins, evidence relationships, lifecycle and docs derived/validated from records. | 2A approved; CI tests duplicate IDs, references, supersession cycles, missing qualification and drift; wheel resource smoke test; frozen snapshots. No manifest or behavior changes. RV-010/011/013. |
| 2C - allocation and analysis lock | Threat model, private allocation, neutral public projections, sealed guesses, authorization and analysis lock. | 2A; registry integration after 2B. Planted disclosure fixtures; explicit interrupted/early unblind audit; proof of safe default and realistic self-blinding limitations. RV-001/002/003/005/006. |
| 2D - stimulus verification | Level policy, independent waveform tests, matching constraints, physical route checks. | 2A; may parallel 2B/2C; level limits invariant, fixtures for beat/carrier and channels, record unequal controls; separate measured SPL and perceived loudness. RV-004/005. |
| 2E - recording contract | Versioned shared manifest, public/private boundary, pinned registry/protocol/hash contracts, compatibility readers. | 2B and 2C design approved; shared PackScope contract review; old fixtures unchanged, new metadata cannot reveal arm, explicit unavailable data. RV-003/010/011/015. |
| 2F - hardware and offline analysis | Bench qualification on the user's actual supported external EEG and audio configuration, camera behavior as optional context; fixed contiguous windows, descriptive target-bin SNR, baseline dB, artifact and aperiodic sensitivity. | 2D and 2E for integrated capture; synthetic and chunk-invariance fixtures, no false ASSR/FFR labels; configuration/endpoint gates, non-Muse synthetic fixtures across rates/montages, negative-control evidence, quality flags. RV-007/008/009/012/014. |
| 2G - operational pilot | Prespecified N-of-1 contrasts, washout/order covariates, private subjective ratings, safety/privacy and stop checks. | Relevant 2C-F gates satisfied; protocol and analysis plan frozen, qualified endpoints only, missingness/withdrawal handled; descriptive feasibility, not confirmatory efficacy. RV-005/006/012/014. |

2C and 2D are high-priority safeguards even while registry work proceeds; do not collect or interpret human confirmatory data on the assumption that documentation satisfies them. Future Tier 2 ASSR, FFR on a suitable different system, broader connectivity and closed-loop remain gated by the approved direction and their own designs.

## Cross-package policies

- One canonical provenance registry; retain immutable IDs, revisions and historical session semantics. No YAML dependency. Validate docs against the JSON; generate future provenance UI from the same records.
- Hardware requirements are capability- and endpoint-based, not model-based. Record actual EEG, audio and optional accessory configurations, preserve measurement limits, exercise fixtures representing varied acquisition configurations, and do not promise untested integration or qualification.
- Preserve legacy raw recordings and results. Read-time unknown values, explicit unavailable status, no invented provenance.
- Separate stimulus identity and integrity hashes from semantic evidence updates; retain identifiable hashes in a restricted audit record if a known candidate set fingerprints conditions.
- Source category, claim evidence, implementation, software-verification evidence, endpoint-specific hardware qualification and study-level experimental validity must not be collapsed into a "validated" flag.
- Do not increase level caps, introduce autonomous closed-loop feedback, declare therapeutic benefit, or reproduce proprietary content under this plan.
- Do not add capture of camera, cardiorespiratory signals or subjective data without explicit consent, retention and privacy review.

## Acceptance and release sequence

1. Review documentation and define issue ownership before runtime implementation.
2. Each implementation PR references its RV findings, tests, limitations and migrations; no large all-at-once schema or signal-processing change.
3. Offline regression and synthetic tests must pass before real-device qualification. Independent hardware tests document actual configuration, pass/fail, uncertainty and expiry.
4. An operational pilot is not a scientific replication. Suspend unsupported measurements, preserve nulls/deviations and do not advance to confirmatory interpretation until the [statistical plan](validation/STATISTICAL_ANALYSIS_PLAN.md) and other relevant gates are met.

Follow-up documents: [blinding](validation/BLINDING_INTEGRITY_PLAN.md), [stimulus](validation/STIMULUS_VERIFICATION_PLAN.md), [hardware](validation/HARDWARE_QUALIFICATION_PLAN.md), [statistics](validation/STATISTICAL_ANALYSIS_PLAN.md), [registry maintenance](provenance/MAINTENANCE.md).
