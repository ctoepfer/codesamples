# Supplied codebase audit (2026-12-31)

Archive of user-supplied AI-assisted review text, not an independently peer-reviewed publication. Reviewer identity and execution evidence were not supplied. The supplied review reports repository inspection; its findings require independent verification. The text below is preserved as supplied except ASCII normalization of visible typography and HTML entities for accented characters. Dates reflect the local review date. Refer to [reconciliation](REVIEW_RECONCILIATION.md) for verification and project decisions; recommendations in this archive are not approved specifications.

---

Critical peer review of Hemiscope research provenance + codebase (master, as of the 2026-12-31 snapshot).This is exploratory research software, not a medical device. The documentation effort is unusually careful about distinguishing construction, design patterns, literature status, and hardware qualification. That discipline is necessary and still incomplete. The remaining gaps create concrete failure modes for blinding integrity, false-positive spectral claims on consumer EEG, and long-term provenance drift.1. Code-to-docs alignment & methodological auditAlignment status (LINEAGE.md vs src/hemiscope/*.py)LINEAGE correctly marks most core items as Implemented:
STIM-BINAURAL / MONAURAL / AM / NONBEAT / NOISE -> synthesis.py (StimulusKind, StereoStimulusSpec, synthesize_stereo, noise layers). Matches.
PROTO-STAGES -> protocol.py (ListeningProtocol, ProtocolStage, StageKind) + CLI defaults (5/10/5 min). Matches; durations are project choices, not Orozco parameters.
PROTO-BLIND -> Nof1CrossoverStudy, neutral condition_code (C-01...), separate schedule/key files, SubjectiveReport. Matches the "Implemented; blinding hardening proposed" tag.
PLAYBACK-PREFLIGHT -> PlaybackPreflightRecord + SafeAudioPlayer (level cap, binaural stereo clearance, non-auditory stop, underrun accounting). Matches; physical SPL qualification is correctly pending.
METRIC-STAGE-POWER -> analysis.py (analyze_hemiscope_session, stage intervals from events, quality-gated band power, baseline log-power z). Matches descriptive ongoing power only.
Clear mismatches / overstatements
PRESET-DEFAULT (LINEAGE): "250 Hz center, 10 Hz beat are Hemiscope choices." Correct, but the CLI and _default_nof1_conditions hard-code them without an explicit "project-chosen, not literature-derived" flag in the stimulus or schedule metadata. Future readers of a completed study will treat 10 Hz / 250 Hz as if they came from Orozco (400 Hz / 7-40 Hz).
STIM-MONAURAL: LINEAGE notes "Current scaling peak-matches, and is ~3 dB lower in RMS before masking. No claim of equal loudness." Code still uses the same level_dbfs peak target for binaural and monaural. There is no RMS-parity or loudness-matching path. Any H-002 contrast is therefore confounded by intensity unless the user manually compensates.
METRIC-ASSR / METRIC-TARGET / METRIC-FFR / METRIC-CONNECT: correctly tagged Proposed/Unavailable. Analysis currently only does ongoing stage power; it never phase-aligns epochs. The risk is that users (or future UI cards) will relabel stage power as "ASSR." The exploratory notice string exists but is not enforced at export time.
PROTO-BLIND: "current default mapping predictable and key not cryptographically sealed." Confirmed. Nof1CrossoverStudy.create uses a seeded RNG for block randomization; the blinding key is a separate file but not encrypted or sealed against the schedule hash. Condition labels appear in the key and in stimulus metadata. An analyst who sees the study directory can reverse the mapping without the formal unblind step.
Blinding leakage vectors (subtle, real)
Condition codes are neutral (C-01...), but stimulus filenames, WAV metadata, stimulus_id, condition_label (e.g., binaural_10hz_250hz), and any residual description fields can leak. If analysis or export ever joins on stimulus hash before unblinding, the analyst is unblinded.
Acoustic artifacts: monaural physical beats are louder/more modulated than pure binaural difference tones at the same peak level; nonbeat carrier is continuous pure tone. Participants can discriminate by sound quality even if codes are neutral. LINEAGE acknowledges "Perceptual blinding uncertain" for NONBEAT; there is no formal forced-choice discrimination test or masking layer in the default protocol.
File-system side channels: schedule vs key separation is good, but both live under the same study directory. OS timestamps, directory listings, or accidental inclusion of the key in a recording archive break the blind. No sealed "blinded export" path exists yet.
SubjectiveReport stores perceived_condition_guess. That is useful for integrity checks but must be sealed until after primary analysis or it becomes another leakage path.
Manifest.json extension (MAINTENANCE.md)The proposed design correctly keeps PackScope's manifest.json / events.jsonl as the source of truth and adds a versioned provenance object rather than a parallel session file. Critical requirements that are still underspecified:
Must remain sealed until unblinding: condition labels, true stimulus kind, carrier/beat parameters that distinguish conditions, any hypothesis IDs or citation lists that map 1:1 to a condition, and the blinding-key material. Neutral codes, stage timings, quality flags, and device descriptors can be open.
Migration edge cases: Existing PackScope recordings lack the provenance object. Readers must treat missing provenance as explicit "unknown / pre-registry," never infer or back-fill. A schema version bump on the shared contract is required; old immutable manifests must remain readable without mutation. Hash contracts need semantic (documentation can change) vs identity (stimulus parameters + generator version) separation so that updating SOURCES.md does not invalidate previously recorded stimulus SHA-256s.
Risk of "provenance drift": if Markdown remains hand-edited while JSON is later generated, the two will diverge. The single-source-of-truth recommendation in MAINTENANCE is correct and should be enforced by CI before any runtime fields are added.
2. Hardware & signal-processing blind spotsConsumer constraints (Muse-class 4-channel dry electrodes, ~256 Hz, BLE/OS audio jitter, possible stereo crosstalk, impedance drift) make several hypotheses in HYPOTHESES.md only weakly measurable or high-false-positive risk.Measurable vs high-risk
H-001 / H-002 (target-frequency power / monaural > binaural): Ongoing power contrasts are feasible at the stage level if windows are clean. True phase-locked ASSR requires physical timing qualification (currently Tier-1 software-aligned only) and is not implemented. Monaural intensity confound (noted above) will inflate H-002.
H-003 (off-target PLV/iCOH/wPLI): Four sensors + common reference -> volume conduction dominates. PLV will be inflated; iCOH/wPLI still limited. Exploratory only; multiple-testing and reference effects must be pre-declared. Currently deferred-correct.
H-004 (post-exposure residual): Recovery-minus-baseline is computable, but 1/f slope changes, drowsiness (N1 intrusion), and slow drifts are first-order confounds on consumer dry electrodes. No aperiodic parameterization or sleep-staging proxy exists.
H-006 / subjective: Feasible; original Orozco study was null. Blinding integrity is the limiting factor.
H-009 / H-010 (cardiorespiratory): Muse has no ECG/respiration channel. Any claim requires external qualified sensors. Current code has none.
H-011 (burst duration/stability): High risk of false positives from artifact and non-stationarity; needs synthetic fixtures and strict quality gates that do not yet exist for this metric.
FFR at 250/400 Hz: Explicitly unavailable on Muse (Nyquist 128 Hz). LINEAGE is correct; any future hardware path must independently qualify sampling, analog bandwidth, anti-aliasing, montage, and timing-not just sample rate.
Missing confounds in analysis design
Drowsiness / N1 drift across 5-10-5 min stages is not modeled.
Aperiodic 1/f slope vs narrowband peaks: stage power summaries can be driven by slope changes.
Autocorrelation in N-of-1 time series: repeated sessions within a participant are not independent; order, time-of-day, and carry-over must be modeled (H-005 acknowledges this; analysis does not yet).
Windowing: fixed 2 s windows with quality gating is reasonable, but incomplete tails and cross-chunk continuity need explicit checks (LINEAGE already flags contiguous windows).
No explicit test for acoustic leakage or stereo crosstalk in the analysis path.
3. Literature & provenance gaps (2020-2026)SOURCES.md is strong on historical material and on Orozco 2020 + Ingendoh 2023. Gaps and classification issues:
Missing or under-represented recent work: additional ASSR/FFR methodological papers, consumer-EEG validation studies post-2021, and any large-scale null or mixed binaural-beat EEG replications after Ingendoh. The 2023 review already shows heterogeneity; later primary studies should be checked for updated evidence status.
Evidence-status generosity risk: several historical/government sources are correctly labeled as assessments or patents, not empirical trials. Theoretical quantum/holographic entries are appropriately scoped as background. The 2026 Escol&agrave;-Gasc&oacute;n et al. entry is flagged as controversial and requiring independent scrutiny-good. Keep that posture; do not let "registered" status drift into implied support.
Hardware qualification: Muse 2016/2021 citations are present; independent BLE timing and dry-electrode impedance-drift characterizations for the exact configuration used by Hemiscope are still needed before any H-001/H-002 claim is treated as more than exploratory.
4. Taxonomy & schema edge casesThe four-attribute separation (Source category, Evidence status, Implementation status, Hardware qualification) is sound and should be preserved. Stress cases:
Hypothesis split or deprecation: IDs are permanent (good). A split requires new IDs + deprecation notes on the parent; the registry must support "superseded_by" / "deprecated_reason" without deleting history.
Contradiction by new N-of-1 data: Evidence status must be updatable per claim, versioned, and linked to the specific study results that changed it. Implementation status stays independent.
Single source of truth: Canonical JSON registry (proposed in MAINTENANCE) that generates or validates the Markdown tables is the cleanest path. Hand-maintained dual records will drift. UI "Why this experiment?" cards must be derived from the same registry, never hand-authored in parallel.
Parameter provenance (historical vs literature-derived vs project-chosen vs calibrated) is currently only in prose. It must become a first-class field so that 250 Hz / 10 Hz cannot be silently re-interpreted as Orozco parameters.
5. Prioritized action listImmediate documentation fixes on master (no runtime change)
Explicitly annotate PRESET-DEFAULT and CLI defaults as "project-chosen parameters (not Orozco 400 Hz / 7-40 Hz)."
Strengthen STIM-MONAURAL entry: state that current peak matching produces ~3 dB RMS difference and that equal-loudness or RMS-matched comparators are not yet implemented.
Add a short "Blinding integrity checklist" to RESEARCH_ORIGINS or LINEAGE listing the known leakage vectors (acoustic discriminability, file-system co-location of key, stimulus metadata).
Correct or qualify any Evidence-status entries that could be read as stronger than the cited paper's own conclusions (especially connectivity and subjective endpoints from Orozco).
Ensure every Implemented feature's "Scope and limits" column remains visible and is not softened in future edits.
High-priority design fixes for Phase 2
Sealed blinding: cryptographic or at least hash-sealed key separate from schedule; blinded export that strips labels, stimulus kind, and distinguishing parameters; formal unblinding authorization that writes an audit trail.
Manifest schema: versioned provenance object with explicit sealed vs open fields; migration that treats pre-registry manifests as "unknown"; semantic vs identity hash contracts for stimuli.
RMS / loudness matching path for monaural vs binaural (or mandatory declaration that intensity is uncontrolled).
Runtime gates that prevent exporting stage power under ASSR/FFR labels; force the exploratory notice into every analysis artifact.
Canonical JSON registry + CI validation that Markdown tables and future UI cards cannot drift; support for deprecation and evidence-status updates without ID reuse.
Pre-declared confound model for N-of-1 analysis (order, time-of-day, drowsiness proxy, aperiodic slope) before any confirmatory claims.
Nice-to-have
Formal participant discrimination test for the three default conditions.
Synthetic ASSR / ongoing-power test fixtures that demonstrate the analysis correctly distinguishes the two.
External sensor adapters for respiration/ECG once qualified.
Literature refresh job (optional, offline) that surfaces new 2024-2026 primary studies against the existing source IDs.
The current documentation is already more rigorous than most exploratory auditory/EEG toolkits. The remaining risk is not over-claiming in the text; it is silent leakage of condition identity, intensity confounds, and the inevitable re-labeling of ongoing power as entrainment once real data start accumulating. Closing those three classes of failure mode before Phase 2 runtime integration will keep the workbench honest.
