<!-- SPDX-License-Identifier: Apache-2.0 -->
# Research watchlist

Reviewed 2026-12-31. This is a selective watchlist of external research, not a systematic review, endorsement, or approval of new protocols. Source IDs are in [SOURCES.md](SOURCES.md). Organization-reported results and informal statements are not peer-reviewed empirical verification. Preserve the date and original status when updating claims; never substitute a later result into an earlier study record.

## Priority 1: Pioneering 333 (2025)

Source: [neuphoria-research](SOURCES.md#neuphoria-research), provider's December 2026 research overview; also see [monroe-ama-2025](SOURCES.md#monroe-ama-2025).

The provider describes an August-November 2025 single-arm remote feasibility study involving experienced meditators, 201 participants, two cohorts, four weeks per participant and approximately 1,500 EEG hours. It reports 127 people with all 16 sessions recorded and 144,233 30-second EEG windows in a leave-one-person-out classification analysis.

| Reported observation | Interpretation and limit |
| --- | --- |
| Fixed audio did not generate distinguishable signatures for the intended Focus conditions; four-class classification was approximately 25-29%, versus 25% chance. | Near-chance result for this model and dataset, not proof that all possible state distinctions are impossible. Preserve the negative finding. |
| 81.6% reported classification of four EEG-derived depth categories; 71% sensitivity for deepest-category intervals and 13% false positives among other intervals. | Labels were generated from the same EEG; this is not independent validation of subjective depth. Rare peak-category intervals were not detected. |
| Small increase in questionnaire-reported mindfulness. | No randomized comparator; potential expectancy, practice, selection and time effects. Not causal efficacy evidence. |
| No overall improvement in the derived depth score from fixed audio over the four-week period. | Does not establish that adaptive audio is superior; requires a controlled comparison. |

These are provider-reported results, not an audited dataset or independently replicated experiment. The source does not establish an independent subjective ground truth for its EEG-derived score. Do not count windows as independent participants, infer clinical performance, or call these EEG signatures validated Focus levels.

Hemiscope relevance: maintain stimulus parameters, recorded physiological features, intended instruction, participant report and any classifier outputs as distinct quantities. [H-005](HYPOTHESES.md#h-005), [H-016](HYPOTHESES.md#h-016) and existing no-state-inference boundary remain unchanged. If later studying prediction of an independently measured endpoint, lock preprocessing, avoid session/person leakage, and report chance/baseline comparisons, uncertainty and failure cases. State classification itself is not an approved endpoint.

## Priority 1: 2026 blinded Monroe audio comparison

The same provider reports that from August-December 2026 a coded comparison collected approximately 118 EEG hours over 836 sessions involving 48 people. It lists placebo, binaural beat and proprietary Monroe Sound Science conditions, with assignments concealed from participants and the Monroe team. Its heading says four audio types but its description names three. The exact number of arms, control stimulus, allocation, blinding, exclusions and outcome definitions need the protocol/publication to be verified. As reviewed, analysis was ongoing and no comparative outcomes were reported.

Track for the full protocol or preregistration, primary and secondary endpoints, actual comparator details, acoustic parity, physical timing, clustering by participant/session, blinding assessment, missingness, null/contrary findings, uncertainty and conflicts of interest. No assertion of benefit or comparative superiority is warranted. Relate eventual results to [H-001](HYPOTHESES.md#h-001), [H-002](HYPOTHESES.md#h-002), [H-007](HYPOTHESES.md#h-007) and [H-014](HYPOTHESES.md#h-014) only if the actual contrasts support that mapping.

## Priority 2: adaptive and sleep feasibility work

The provider also describes home adaptive-audio pilots and an uncontrolled November 2026 workshop (eight people). Higher scores after a tuning intervention are observational, not evidence of causality. A separate home sleep feasibility pilot reports 23 people, 496 usable nights and no benefit yet from early tests of deep non-REM audio feedback. These are preliminary reports; they cannot validate sleep staging, closed-loop effectiveness or safety in Hemiscope.

The Monroe Institute AMA described individual baseline and feedback research, and the later provider report highlights the limits of fixed-audio classification. Monitor rather than resolve the discrepancy by treating the earlier statements as proof. See [related projects](RELATED_PROJECTS.md#adaptive-stimulation-research).

## Priority 2: institutional research

- [monroe-research-overview](SOURCES.md#monroe-research-overview) lists the Institute's current research, auditory evoked-response work and collaboration process. It is a research-program description, not an outcome report.
- [hemi-sync-ama-2025](SOURCES.md#hemi-sync-ama-2025) gives manufacturer design context for independently varying narration, sound layers and time. No proprietary parameter schedule or efficacy conclusion follows.

## Review triggers

| Trigger | Required follow-up |
| --- | --- |
| Full trial protocol, preregistration, peer-reviewed paper or data/code release | Verify version, design, endpoints, data status and rights before promoting evidence status. |
| Report changes, contradiction or correction | Preserve dated prior observations and record the change in provenance. |
| Controlled positive or null finding | Compare effect sizes, uncertainty and confounds against current evidence; do not silently change a default. |
| Claim that an adaptive system or state classifier is validated | Require independent ground truth, appropriate held-out evaluation, artifact controls, an explicit comparator and physical qualification. |

No automatic polling or future implementation is established by this document. Revisit during provenance review. See [maintenance](MAINTENANCE.md), [history](HISTORY.md) and [Phase 2 roadmap](../PHASE_2_ROADMAP.md).
