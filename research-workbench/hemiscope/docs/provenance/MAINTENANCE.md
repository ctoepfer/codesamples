<!-- SPDX-License-Identifier: Apache-2.0 -->
# Maintaining research provenance (proposed design)

Status: **documentation proposal**; no runtime schema, migration or automated CI guard is introduced by this document. The approved [project direction](../HEMISCOPE_PROJECT_DIRECTION.md) remains authoritative. Implement in a separate reviewed change.

## Single source of truth

- The user guide is explanatory and curated, not a parallel database.
- SOURCES.md has stable source IDs; LINEAGE.md has stable feature IDs; HYPOTHESES.md has stable hypothesis IDs.
- Do not repurpose IDs. Retire entries with replacement links or reasons. Separate origin category, evidence status for a claim, implementation state, and hardware/timing qualification.
- If machine-readable registries are introduced, use one canonical validated JSON or TOML registry and generate the index tables (or validate generated output against it). Do not maintain competing Markdown and JSON records by hand. Keep readable narrative pages hand-authored.
- Record publication/edition, DOI or archive ID, URL, last reviewed date, study design, reported limitations, null/contrary findings, relevant parameter provenance and license/usage constraints. A parameter can be historical, literature-derived, independently chosen or calibrated; preserve that distinction.

## Runtime design

Prefer a versioned provenance object alongside the existing protocol and stimulus specs, not a new session_meta.json. PackScope already owns the recording manifest.json and events.jsonl contract; Hemiscope stores app_protocol there. Do not change old immutable manifests. Add schema migration/version handling through the shared recording contract, only after tests and design review.

Proposed fields:
- feature_ids, source_ids, hypothesis_ids (stable lists)
- protocol_id, protocol_version, generator_version, analysis_config_version
- provenance_registry_version or registry digest, and a compact frozen source snapshot or immutable revision reference
- parameter_origin (historical_example, literature_adapted, project_choice, hardware_calibrated)
- analysis availability and timing/hardware qualification kept separate from evidence status

A source list is not a therapeutic claim and does not determine whether a metric passed signal quality gates. Retain existing spec and PCM hashes. Record the analysis config used at analysis time; preserve earlier results rather than retroactively relabeling them.

### Blinding is a hard requirement

Condition-specific IDs, hypotheses, stimulus metadata, descriptive filenames and recognizable hashes can reveal assignments. During a blinded series, public manifests, schedules, display, exports and logs may expose only neutral codes and study-level sources common to all conditions. Keep arm-specific lineage in the access-restricted blinding key/private mapping and join it only after authorized unblinding. Avoid deterministic code-to-arm assignments and do not claim that an ordinary JSON key is sealed or cryptographically protected. A known stimulus hash can act as a fingerprint; decide how to preserve integrity without exposing the mapping during capture. Include leakage tests before introducing provenance metadata.

## Change review

Proposed feature PR checklist:

- [ ] Does this introduce or change a stimulus, preset, protocol stage, user-visible metric or hypothesis?
- [ ] If yes, are stable IDs, source/feature/hypothesis links, parameter origin, evidence status and implementation scope updated?
- [ ] Are hardware qualification, safety, blinding, versioning and interpretation limitations explicit?

Use the repository's existing decision-record convention (verify before introducing a new ADR numbering scheme). Record triggering evidence, competing findings, decision and rationale, affected versions, migration/backward compatibility, consequences for previously collected data, and reanalysis comparability. Never change a default solely because one paper used it; exposure duration is not a universally proven minimum. Changes with safety or scientific interpretation implications need review.

## Proposed tests and CI acceptance

1. Parse canonical registries and verify unique IDs, references, and nonempty evidence/implementation status. All local source anchor links must resolve.
2. Check public preset and metric registrations for exactly one lineage identity and valid links; distinguish implemented vs proposed or unavailable. Do not use brittle AST guessing of all private helpers.
3. Validate provenance schema and versioned round trip, including old manifests that lack provenance (explicit unknown, not inferred).
4. Validate blinded schedule, manifest, export and user-facing output against accidental disclosure; prove authorized post-unblind joins are reproducible.
5. Require deterministic stimulus identity to be unchanged when documentation-only citation descriptions are revised; if provenance is hashed, define semantic versus identity hash contracts explicitly.
6. Verify that new metrics are separately quality- and timing-gated, including unsupported hardware paths, and that missingness cannot be misrepresented as zero.
7. Test synthetic signals for ongoing vs phase-aligned power and for comparator RMS parity; no EEG claims based on synthetic tests alone.
8. Run a fast offline test_provenance_docs.py (or registry validation) in CI; treat live DOI/FOIA link checks as an optional maintenance job, not a test dependent on internet availability.

Only the document anchor/link structure can be validated at this stage. Runtime metadata and coverage of exported public APIs need explicit design approval and implementation.

## Recommended follow-up sequence

1. Review user guide and initial source IDs, hypotheses and lineage.
2. Decide canonical registry schema and how to carry privacy/blinding-safe provenance across manifest and analysis versions.
3. Add deterministic validation and documentation rendering; validate existing registrations.
4. Add versioned runtime fields, blinding tests and integration across analysis, playback, session storage and UI.
5. Revisit literature and evidence at meaningful milestones; archive changes with decisions and reproducible results.
