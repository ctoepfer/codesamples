<!-- SPDX-License-Identifier: Apache-2.0 -->
# Blinding integrity and analysis lock

Proposed design and test plan; no runtime changes or guarantee of double blinding. Findings RV-001/002/003/005/006/015 in [reconciliation](../reviews/REVIEW_RECONCILIATION.md). The existing separate schedule and allocation JSON are not cryptographically sealed. Self-experimentation on a machine the investigator controls cannot guarantee concealment against that investigator.

## Roles and boundaries

Define allocator, playback operator, participant, blinded analyst and authorized unblinder roles; one person may hold multiple roles, in which case declare the limits. Distinguish allocation concealment (before enrollment/assignment), concealed condition interpretation during recording/analysis, and perceptual blinding. Do not infer success from a neutral label.

| Public acquisition/analysis projection | Restricted allocation and audit |
| --- | --- |
| Session/study IDs, randomly assigned neutral token, common protocol/registry revision, complete candidate hypotheses common to every arm, neutral timings/QC, non-identifying device descriptors | Actual condition/parameters, mapping, private RNG seed or allocation material, arm-specific sources/hypotheses, playback asset and identifying hashes |
| Unlabeled feature results under opaque codes | Private subjective guesses and confidence before results lock; actual allocation |
| Explicit blind status, role, access outcomes | Authorization record, immutable plan/results commitment and reveal reason |

Generate unpredictable neutral tokens independent of assignment; randomize the actual assignment with a documented scheme separately. Preserve reproducibility in the restricted record, not via a public seed. Threat-model who can read the file system, memory, playback cache and raw recordings. A hash alone cannot hide low-entropy parameters, and an ordinary JSON file cannot provide secrecy. Design explicit access controls and, if needed by the threat model, authenticated encryption with separated keys or an external independent allocator. Integrity commitments need unpredictable secret material and canonical serialization. No home-grown cryptography; security review before claiming a seal.

Build allowlisted blinded exports, not a blacklist of fields. Include manifest/events, names and paths, CLI status, errors, archives, plots, cached waveform/audio, raw data that may encode stimulus identity, guesses and hashes. Keep sensitive audio assets away from the analyst where feasible; raw EEG may itself contain stimulus fingerprints, so disclose irreducible risks. Logs must not accidentally identify an arm. Private data must be separately consented, retained and access-controlled.

## Analysis-lock and reveal workflow

1. Preregister the contrast, randomization design, primary endpoint, model/config version, exclusion and missingness policies; pin registry and protocol.
2. Collect under neutral identifiers; separately record subject condition guess, confidence, discomfort and deviations before reveal.
3. Complete or formally terminate series; finalize QC/exclusion decisions, blinded analysis config/code revision and neutral-code results. Hash a canonical lock artifact with version and audit timestamp; prevent edits or create a distinct revision.
4. Authorize unblinding explicitly; verify lock and record who/when/why and assignment integrity. Early reveal/force, compromised key, incomplete series or post-lock modifications create a visible flag; affected results cannot be called prospectively blinded.
5. Join restricted condition provenance only in authorized unblinded reports. Preserve blinded artifacts and do not retrospectively mutate raw/legacy manifests.

## Tests before claim of integrity

- Generate multiple schedules; assert neutral codes do not have a stable arm correspondence and block constraints remain valid.
- Seed distinctive fake labels, parameters, source IDs, filenames, known stimulus hashes, guesses and private keys. Assert forbidden fields/data never appear in public projections, including nested objects, compressed bundles, exceptions and plots.
- Test unauthorized access, missing key, tampered mapping, corrupted/partial records, wrong study ID, interrupted writes and revocation. Verification must fail closed, not silently infer.
- Test independent lock and reveal authorization, invalid and tampered locks, forced reveal, resumption, audit history and legacy potential leakage.
- Compare duration, instruction, ramps and acoustic control parity; predefine guess/confidence response options, including unable to tell. Summarize accuracy/uncertainty after lock. Above-chance guessing may reflect both cue recognition and real subjective effects; low accuracy does not prove blinding.

See [stimulus verification](STIMULUS_VERIFICATION_PLAN.md) and [statistical plan](STATISTICAL_ANALYSIS_PLAN.md).
