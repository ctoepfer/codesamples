<!-- SPDX-License-Identifier: Apache-2.0 -->
# Maintaining research provenance (proposed design)

Status: **Phase 2 design / not yet implemented**. This documentation baseline records the agreed design direction only. The canonical JSON registry, manifest schema extension, migration, UI provenance cards, and automated `test_provenance_docs.py` / CI guard are all proposed; none is shipped by this change. The approved [project direction](../HEMISCOPE_PROJECT_DIRECTION.md) remains authoritative. Implement in separate reviewed changes.

## Single source of truth

- The user guide is explanatory and curated, not a parallel database.
- SOURCES.md has stable source IDs; LINEAGE.md has stable feature IDs; HYPOTHESES.md has stable hypothesis IDs.
- The initial 29 source IDs, 17 feature IDs, and 16 hypothesis IDs are immutable keys. Deprecate entries with replacement links or reasons; never renumber, delete historical identities, or reuse them. Separate origin category, evidence status for a claim, implementation state, and hardware/timing qualification.
- Phase 2 will use one canonical JSON registry at `src/hemiscope/data/provenance_registry.json`, packaged as a resource and loaded with Python's standard-library `json` (no YAML dependency). Validate its structure and cross-references; derive the source, lineage and hypothesis reference pages and future UI provenance cards from it, or verify their complete structured records against it. Do not maintain competing Markdown and JSON records by hand. Keep the readable narrative guide hand-authored. Until the registry exists, these Markdown records are the documentation baseline.
- Record publication/edition, DOI or archive ID, URL, last reviewed date, study design, reported limitations, null/contrary findings, relevant parameter provenance and license/usage constraints. A parameter can be historical, literature-derived, independently chosen or calibrated; preserve that distinction.

## Contemporary research leads

The [research watchlist](RESEARCH_WATCHLIST.md), [community observations](COMMUNITY_OBSERVATIONS.md) and [related projects](RELATED_PROJECTS.md) are curated narrative extensions, not second registries. All external references have stable source IDs, with practitioner, community and provider-reported categories kept separate from empirical evidence status. Preserve dated preliminary, null and contradictory findings. Do not promote a source's reported result to an established claim, copy proprietary audio or personal data, or change a hypothesis ID, approved phase or runtime default based on these notes. A newly identified study triggers verification and review, not automatic implementation.

## Runtime design

Prefer a versioned provenance object alongside the existing protocol and stimulus specs, not a new session_meta.json. PackScope already owns the recording manifest.json and events.jsonl contract; Hemiscope stores app_protocol there. Do not change old immutable manifests. Add schema migration/version handling through the shared recording contract, only after tests and design review.

### Proposed manifest boundary

The shared PackScope manifest schema version is distinct from the Hemiscope registry version. Propose a version bump through the shared contract and preserve backward-compatible readers. The exact nesting and migration remain subject to Phase 2 review.

| Recording-time manifest (protocol-wide or neutral) | Private arm mapping (not in blinded exports) |
| --- | --- |
| `schema_version` | Actual `arm_id` and condition name |
| `registry_version`, immutable revision or digest of registry snapshot | Arm-specific `feature_ids`, `source_ids`, `hypothesis_ids` |
| `protocol_id`, protocol/generator version | Carrier/beat targets, stimulus kind, arm-specific parameter origin |
| `candidate_hypothesis_ids` (complete list common to every arm), shared sources only if identical across arms | Condition-specific stimulus specs and identity hashes |
| `hardware_profile` (sample rate, bandwidth if known, channel count/montage/reference, timing tier, audio route/calibration status) | Any other metadata that distinguishes an assignment |
| Opaque randomly assigned `arm_token` | Token-to-arm mapping |

Pin an immutable registry snapshot for each study and record its version and digest or immutable revision in each manifest. Retain historical snapshots so a later evidence update cannot silently change the meaning of a completed recording. Record the actual analysis config/version and registry revision used for each analysis; preserve earlier results. A historical record without provenance must load with explicit unknown/null or "unversioned" values; never infer or backfill a registry version or assignment. Keep parameter origins distinct (historical example, literature adaptation, project choice, hardware calibration).

### Blinding is a hard requirement

Condition-specific IDs, hypotheses, stimulus metadata, descriptive filenames and recognizable hashes can reveal assignments. During a blinded series, public manifests, schedules, display, exports and logs may expose only neutral codes and crossover-wide metadata identical across all conditions (except neutral session and hardware observations). Use an opaque randomly assigned arm token, not a deterministic label or a hash of a small set of known stimulus parameters. Keep the token-to-arm mapping and playback-required stimulus specifications in a separate access-restricted store; playback access does not authorize disclosure to the participant or analyst. Neither an ordinary JSON file nor a hash is a cryptographic seal. Protect any existing spec/PCM hashes and other integrity metadata that could fingerprint an arm while preserving their audit value. The authorized post-study unblinding workflow must explicitly permit joining private provenance; `analysis.py` must not implicitly unlock assignments on load. Check schedules, manifests, file paths, audio/cache access, CLI/UI output and analysis exports for leakage. Self-blinding and perceptual indistinguishability are separate limitations.

### Hardware qualification

Record each axis independently of claim evidence or implementation:

- Sampling and analog bandwidth: sample rate, usable passband, anti-aliasing, frequency resolution and artifact limits. Carrier FFR at 380/420 Hz needs sampling strictly above 840 Hz (e.g., at least 1000 Hz), appropriate analog bandwidth and physical timing; sample rate alone is not qualification.
- Spatial coverage and reference: actual electrode locations, usable channels, reference, and whether the montage supports the intended sensor comparisons. Muse's four sensors do not establish global interhemispheric connectivity or source localization.
- Timing and acoustic path: measured audio-to-EEG alignment and jitter, channel isolation, output route and calibration; nominal digital level is not SPL.

Gate outcomes independently on their relevant constraints; unknown or inadequate qualification must not be reported as a measured zero or a validated endpoint.

## Review-driven registry refinements

The [review reconciliation](../reviews/REVIEW_RECONCILIATION.md) adds proposed requirements: claim-specific supporting, null and contradictory evidence links; internal results and overall synthesis stored separately; software verification references independent of implementation; study-level experimental validity; and endpoint/configuration-specific hardware qualification. Record source parameter provenance as a first-class field (not only prose). Track lifecycle with a deprecation reason and supersession links; reject broken/cyclic relationships, retain immutable historical definitions and avoid automatically changing external-evidence labels after one local pilot. See [Phase 2 roadmap](../PHASE_2_ROADMAP.md).

## Change review

Proposed feature PR checklist:

- [ ] Does this introduce or change a stimulus, preset, protocol stage, user-visible metric or hypothesis?
- [ ] If yes, are stable IDs, source/feature/hypothesis links, parameter origin, evidence status and implementation scope updated?
- [ ] Are hardware qualification, safety, blinding, versioning and interpretation limitations explicit?

Use the repository's existing decision-record convention (verify before introducing a new ADR numbering scheme). Record triggering evidence, competing findings, decision and rationale, affected versions, migration/backward compatibility, consequences for previously collected data, and reanalysis comparability. Never change a default solely because one paper used it; exposure duration is not a universally proven minimum. Changes with safety or scientific interpretation implications need review.

## Proposed tests and CI acceptance

1. Parse the canonical JSON registry and verify unique IDs, nonempty evidence/implementation status, and valid references. Every lineage record must link to at least one source and one hypothesis; background-only sources and explicitly out-of-scope hypotheses may have no feature. Verify generated/validated reference pages match the registry and all local anchor links resolve.
2. Check public preset and metric registrations for exactly one lineage identity and valid links; distinguish implemented vs proposed or unavailable. Do not use brittle AST guessing of all private helpers.
3. Validate provenance schema and versioned round trip, including old manifests that lack provenance (explicit unknown, not inferred).
4. Validate blinded schedule, manifest, export and user-facing output against accidental disclosure; prove authorized post-unblind joins are reproducible.
5. Require deterministic stimulus identity to be unchanged when documentation-only citation descriptions are revised; if provenance is hashed, define semantic versus identity hash contracts explicitly.
6. Verify that new metrics are separately quality- and timing-gated, including unsupported hardware paths, and that missingness cannot be misrepresented as zero.
7. Test synthetic signals for ongoing vs phase-aligned power and for comparator RMS parity; no EEG claims based on synthetic tests alone.
8. Run a fast offline test_provenance_docs.py (or registry validation) in CI; treat live DOI/FOIA link checks as an optional maintenance job, not a test dependent on internet availability.

Check changed Markdown for invisible Unicode format or bidirectional control characters before merging; preserve author names and citation meaning when normalizing text.

Only the document anchor/link structure can be validated at this stage. Runtime metadata and coverage of exported public APIs need explicit design approval and implementation.

## Recommended follow-up sequence

1. Review user guide and initial source IDs, hypotheses and lineage.
2. Implement the agreed JSON registry direction and review its exact schema/packaging, shared manifest migration, threat model and unblinding authorization before adding runtime fields.
3. Add deterministic validation and documentation rendering; validate existing registrations.
4. Add versioned runtime fields, blinding tests and integration across analysis, playback, session storage and UI.
5. Revisit literature and evidence at meaningful milestones; archive changes with decisions and reproducible results.
