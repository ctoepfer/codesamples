# Supplied interdisciplinary review (2026-12-31)

Archive of user-supplied AI-assisted review text, not an independently peer-reviewed publication. Reviewer identity and execution evidence were not supplied. The supplied review explicitly says it could not retrieve the repository; its code-level concerns are provisional. The text below is preserved as supplied except ASCII normalization of visible typography and HTML entities for accented characters. Dates reflect the local review date. Refer to [reconciliation](REVIEW_RECONCILIATION.md) for verification and project decisions; recommendations in this archive are not approved specifications.

---

Hemiscope: Interdisciplinary Peer Review

Scope: Research provenance, auditory neurophysiology, N-of-1 methodology, EEG analysis, blinding integrity, and software architecture.

Review status: Provisional, with significant methodological concerns.

I located relevant scientific literature, but I could not retrieve the specified Hemiscope files from ctoepfer/codesamples on master. Consequently, I cannot honestly claim to have verified individual functions, implementation-status labels, citation IDs, or all 16 hypotheses against the repository.

The review below distinguishes identified scientific risks from code-level issues requiring verification. It is not a substitute for the requested line-by-line repository audit.

Executive assessment

My principal concern is not whether Hemiscope can generate deterministic audio or calculate EEG metrics. It is whether its experimental architecture can distinguish a genuine neural response from acoustic contamination, recording artifacts, changes in vigilance, and statistical coincidence.

I would establish five requirements before Phase 2:

Blinding must be enforced structurally, not merely through naming conventions.
Stimulus verification must be independent of stimulus generation.
Hardware qualification must apply to specific endpoints, not entire devices.
Analysis plans must be frozen before condition identities are revealed.
Scientific provenance must distinguish evidence for a phenomenon from evidence for a particular experimental inference.

These are substantive design requirements, not documentation refinements.

1. Code-to-documentation alignment
1.1 The most important distinction: implemented versus scientifically validated

The four-attribute taxonomy is a good starting structure, but it permits a dangerous ambiguity.

Consider a hypothetical lineage entry:

Source category: Peer-reviewed research
Evidence status: Supported
Implementation status: Implemented
Hardware qualification: Consumer EEG compatible

A reader could reasonably interpret this as evidence that the implemented experiment can reproduce the published result.

That conclusion would not follow.

I recommend explicitly separating:

Software verification: Does the algorithm execute correctly?
Measurement validation: Can the instrument reliably measure the proposed endpoint?
Scientific evidence: Does the literature support the hypothesis?
Experimental validity: Can this particular design distinguish the competing explanations?

The first two should not be collapsed into implementation status.

1.2 Blinding leakage

The following are potential leakage pathways to audit across synthesis.py, protocol.py, playback.py, analysis.py, and cli.py.

Leakage pathway	Failure mode	Required protection
Audio filenames	Condition identity appears in filename	Opaque asset identifiers
Citation IDs	Analyst infers experimental condition	Keep condition-specific provenance sealed
Stimulus metadata	Carrier or beat frequency reveals assignment	Separate sealed condition metadata
Audio duration	Conditions have distinguishable lengths	Match durations
Playback transitions	Audible clicks identify conditions	Validate envelopes and transitions
Loudness	Sham and active conditions differ perceptually	Calibrate and perceptually evaluate
CLI output	Condition labels appear in logs	Role-specific output
Analysis plots	Condition-specific legends reveal assignment	Use neutral condition codes
Manifest	Condition mapping accessible before analysis lock	Sealed allocation file

Critical issue: Blinding metadata does not guarantee perceptual blinding.

Participants may distinguish binaural, monaural, and sham stimuli through audible differences even when filenames and software labels are concealed.

Therefore, blinding should be measured.

I recommend a prespecified post-session question asking participants to identify the condition and rate their confidence.

That measurement should occur before revealing assignments.

1.3 Sham controls

A particularly important issue is the definition of sham.

There is no universally interchangeable sham for all auditory hypotheses.

For example:

A diotic tone may control for sound exposure but not stereo differences.
A monaural beat introduces physical amplitude modulation.
A binaural beat relies on dichotic presentation.
Silence controls neither auditory attention nor sound exposure.

Consequently, monaural stimulation is not necessarily an inert control for binaural stimulation.

Recommendation: Every hypothesis should declare the specific causal contrast it intends to estimate.

For example:

Does dichotic presentation produce a different EEG response from a perceptually matched non-beating stereo control?

That is more defensible than a generic hypothesis that binaural beats increase neural synchronization.

2. Hardware and signal-processing audit
2.1 Which hypotheses are realistically measurable?

Without the actual contents of HYPOTHESES.md, I cannot assign ratings to H01 through H16. The following is an endpoint-level feasibility assessment.

Endpoint family	Consumer EEG feasibility	Principal concern
Resting alpha power	Conditional	Vigilance and eye closure
Theta power	Conditional	Drowsiness and eye movement
Alpha peak frequency	Conditional	Signal quality and peak estimation
Auditory evoked responses	Conditional	Timing precision
40 Hz ASSR	Hardware-dependent	Sampling, referencing, and artifacts
High-frequency FFR	Often unsuitable	Sampling rate and recording bandwidth
Interchannel PLV	Technically measurable	Common sources and referencing
Imaginary coherence	Conditional	Low channel count and statistical power
Cross-frequency coupling	Exploratory	Spurious coupling
Subjective relaxation	Measurable as self-report	Expectancy and blinding
Sleep-stage changes	Generally unsuitable without validation	Inadequate sleep staging
Long-term neural adaptation	Difficult	Carryover and temporal confounding

The important distinction is between calculating a metric and obtaining a scientifically interpretable measurement.

2.2 ASSR and FFR must not share a generic qualification

The literature makes clear that ASSR estimates depend on recording montage, reference strategy, and analysis method. Lu, Mehta, and Oxenham examined these methodological dependencies in 2022.

I recommend separate hardware capability declarations for:

Low-frequency EEG spectral analysis
Cortical ASSR
Higher-frequency ASSR
FFR
Connectivity analysis

A headset qualified for alpha-band analysis should not automatically qualify for FFR.

2.3 Audio-to-EEG contamination

This is one of the highest-priority failure modes.

A narrowband EEG response at the stimulation frequency is not automatically evidence of neural entrainment.

Potential explanations include:

Genuine neural activity.
Electrical coupling from audio electronics.
Mechanical or electrode artifacts.
Shared timing artifacts.
Spectral leakage from nonstationary signals.

A 2025 study specifically examines stimulus-transduction artifacts in ASSR experiments and mitigation strategies.

Recommended qualification test:

Run a stimulation session with the EEG acquisition hardware operating but without a participant, using an appropriate recording phantom or equivalent controlled setup.

If a stimulation-frequency peak appears, investigate the recording chain before interpreting human results.

This should become a formal hardware qualification requirement.

2.4 OS timing and stimulus determinism

Deterministic synthesis does not imply deterministic acoustic delivery.

There are at least three different timing domains:

Generated sample timeline
Actual DAC output timeline
EEG acquisition timeline

A stimulus generated with sample-accurate timing can still be misaligned with the EEG recording.

For phase-sensitive analysis, this distinction is fundamental.

Phase 2 recommendation:

Record:

Nominal stimulus onset
Playback callback timing
EEG acquisition timestamps
Measured synchronization offset
Estimated synchronization uncertainty

For sufficiently timing-sensitive endpoints, use an independently recorded synchronization signal or audio loopback.

Do not interpret software timestamps as verified acoustic onset times.

3. Missing statistical and physiological confounds
3.1 Drowsiness is a major alternative explanation

Suppose theta power increases during stimulation.

That observation could reflect:

Auditory stimulation
Reduced vigilance
Transition toward N1 sleep
Time-on-task effects
Eye movements
Changes in posture

Without vigilance controls, an increase in theta power cannot establish entrainment.

I recommend:

Standardized eyes-open/eyes-closed conditions
Prespecified artifact rejection
Session-level sleepiness ratings
Time-of-day recording
A vigilance-related exclusion or sensitivity analysis

Consumer EEG should not be assumed to provide validated sleep staging.

3.2 Oscillatory peaks versus aperiodic activity

A broad increase in spectral power can be mistaken for an increase in oscillatory activity.

The analysis plan should distinguish:

Absolute band power
Relative band power
Aperiodic spectral background
Narrowband oscillatory peak amplitude

For hypotheses concerning entrainment, a narrowband response specifically related to stimulation frequency is more informative than an undifferentiated increase in band power.

However, even a narrowband response requires artifact controls.

3.3 PLV does not establish functional connectivity

Interchannel phase-locking values are particularly vulnerable to interpretation problems.

Two electrodes may exhibit synchronized activity because they record overlapping sources.

This is not necessarily evidence of communication between brain regions.

Imaginary coherence can reduce sensitivity to certain instantaneous mixing effects, but it does not eliminate every confound.

I recommend that connectivity endpoints remain exploratory unless the electrode configuration and measurement procedure have been independently validated.

3.4 Autocorrelation and pseudoreplication

This is the largest statistical risk in an N-of-1 design.

Suppose an experiment contains:

20 sessions
10 minutes per session
600 one-second EEG windows per session

That produces 12,000 windows.

It does not produce 12,000 independent experimental observations.

The treatment assignment generally occurs at the session or block level.

Therefore, statistical inference must respect that level of randomization.

I recommend:

Define the randomized unit explicitly.
Aggregate or model repeated measurements appropriately.
Account for serial dependence.
Prespecify treatment contrasts.
Include period and order effects.
Examine carryover.
Report uncertainty rather than relying exclusively on significance thresholds.

For a randomized N-of-1 crossover, a randomization-based analysis can be attractive when it respects the actual assignment scheme.

4. Literature and provenance gaps

The strongest literature finding from this preliminary review concerns the evidence for binaural-beat entrainment.

4.1 Essential systematic review

Ingendoh, Posny, and Heine (2023)

Binaural beats to entrain the brain? A systematic review of the effects of binaural beat stimulation on brain oscillatory activity, and the implications for psychological research and intervention.

DOI: 10.1371/journal.pone.0286023

The review included 14 studies:

Five supported the entrainment hypothesis.
Eight reported contradictory findings.
One reported mixed findings.

The authors also identified substantial methodological heterogeneity.

This should be treated as a central reference.

If it is absent from SOURCES.md, that is an immediate documentation gap.

If it is present but classified as broadly supporting binaural-beat entrainment, the classification needs correction.

Recommended evidence interpretation: Mixed and inconsistent evidence for the general entrainment hypothesis.

4.2 Additional literature to cross-check
Publication	Relevance	Recommended use
Lu et al. (2022), ASSR methodology	Montage, referencing, phase relationships	Measurement limitations
Correia et al. (2024), ear-EEG validation toolkit	Wearable EEG qualification	Hardware validation
Arpaia et al. (2025), wearable EEG artifact review	Artifact detection	Quality-control requirements
ASSR transduction-artifact study (2025)	Stimulus contamination	Negative controls
Mockevi&#269;ius and Lee (2025), ASSR phase-amplitude coupling review	Coupling methodology	Interpretation limitations

These publications address different questions and should not receive identical evidence classifications.

A separate 2024 systematic review examined binaural beats for anxiety and depression, but findings about psychological outcomes should not be treated as direct validation of EEG entrainment mechanisms.

Literature audit limitation

I cannot establish which of these references are missing from Hemiscope's 29 registered sources without reading SOURCES.md.

I also cannot certify that this preliminary literature search exhaustively covers studies published through December 2026.

5. Taxonomy and provenance architecture
5.1 The four attributes are insufficient without qualification scope

I recommend retaining the four attributes but making their meanings stricter.

Source category

Describes what the reference is.

Examples:

Primary empirical study
Systematic review
Methodological paper
Software specification
Hardware validation
Internal experimental result
Evidence status

Describes the relationship between evidence and a specific claim.

Suggested values:

Supported
Mixed
Contradicted
Insufficient
Not evaluated

Important: Evidence status should belong to the source-to-claim relationship, not simply the source.

One publication may support one proposition while contradicting another.

Implementation status

Suggested values:

Proposed
Implemented
Unit-tested
Integration-tested
Experimentally exercised
Deprecated

I would avoid using validated without specifying what has been validated.

Hardware qualification

Hardware qualification should be represented as a relationship between:

Device
Firmware
Sampling configuration
Electrode montage
Acquisition software
Experimental endpoint

A single consumer_eeg_compatible flag is too coarse.

6. Canonical registry recommendation

My recommendation is versioned YAML as the authoring source of truth, validated against JSON Schema.

Generate or validate Markdown documentation from that registry.

Do not maintain independent copies of scientific claims in multiple Markdown files.

Recommended conceptual structure

Each hypothesis should have:

Immutable hypothesis ID
Human-readable title
Precise scientific claim
Primary endpoint
Secondary endpoints
Experimental contrast
Required controls
Hardware requirements
Supporting references
Contradictory references
Evidence assessment
Implementation references
Analysis-plan reference
Lifecycle status
Supersession relationships

Each lineage entry should identify the exact implementation component it describes.

For example, linking a hypothesis to analysis.py alone is insufficient.

Prefer a function-level reference, ideally with a test identifier.

6.1 Hypothesis splitting

Suppose H07 originally concerns alpha entrainment.

Later, the hypothesis is divided into:

H17: Alpha power increases.
H18: Alpha phase locking increases.

Do not silently redefine H07.

Instead:

Mark H07 as superseded.
Preserve its original definition.
Create H17 and H18.
Record the supersession relationship.
Preserve experiments originally registered under H07.

This is essential for reproducibility.

6.2 Contradictory N-of-1 results

An individual negative experiment should not automatically change a literature-level evidence status to contradicted.

Instead, maintain separate evidence layers:

Published external evidence
Internal experimental evidence
Current synthesis or assessment

A failed replication, an inconclusive experiment, and evidence against a hypothesis are not interchangeable.

6.3 CI validation

I recommend CI checks for:

Duplicate citation IDs
Missing references
Invalid hypothesis IDs
Broken lineage links
Missing primary endpoints
Invalid taxonomy values
Broken supersession relationships
Missing implementation references
Schema incompatibilities
Undocumented registry changes

One particularly valuable check would require every implemented hypothesis to identify at least one executable test.

7. Manifest architecture and backward compatibility
7.1 Do not place sealed assignments in the ordinary manifest

My strongest architectural recommendation is to separate the public experimental record from the confidential allocation record.

Public manifest

Contains:

Schema version
Experiment identifier
Session identifier
Opaque condition code
Stimulus asset hash
Acquisition configuration
Software version
Registry version
Protocol version
Timing metadata
Quality-control results
Sealed allocation record

Contains:

Condition identity
Condition-to-code mapping
Randomization seed or reproducible allocation material
Condition-specific parameters
Condition-specific provenance
Allocation-generation details

The sealed record should not be accessible through ordinary analysis workflows.

A hash alone does not conceal a low-entropy condition identity. A commitment to a secret allocation should incorporate unpredictable secret material.

Analysis lock

Before unblinding, preserve:

Analysis code version
Primary endpoint definitions
Exclusion decisions
Statistical model
Analysis configuration
Results under opaque labels

Only then should the condition mapping be revealed.

This creates an auditable boundary between blinded analysis and interpretation.

7.2 Backward compatibility with packscope

The proposed extension must not assume that older recordings contain modern provenance fields.

Potential migration failures include:

Migration issue	Recommended behavior
Missing schema version	Recognize documented legacy format
Missing provenance IDs	Preserve as unknown
Missing condition mapping	Do not infer assignments
Missing audio hash	Mark stimulus verification unavailable
Different timestamp conventions	Require explicit conversion
Historical filenames encode conditions	Flag potential blinding compromise
Missing hardware details	Mark qualification undetermined
Old analysis outputs	Preserve original calculations

Never silently upgrade missing scientific evidence into an affirmative qualification.

I recommend a read-time compatibility adapter rather than rewriting historical manifests.

Original files should remain immutable.

8. Prioritized action list
P0: Immediate documentation corrections

These are recommended changes, not confirmed defects in the inaccessible repository.

Explicitly distinguish acoustic beat generation, auditory evoked responses, and neural entrainment.
Ensure binaural-beat evidence reflects the inconsistent systematic-review findings.
Define hardware qualification at the endpoint level.
Require each hypothesis to specify its causal contrast and control.
Distinguish implemented algorithms from validated measurements.
State that connectivity metrics do not independently establish neural communication.
Document vigilance, acoustic contamination, and autocorrelation as major confounds.
Clarify that Phase 2 provenance enforcement is proposed rather than implemented.
P1: Phase 2 architectural requirements

Highest priority:

Separate sealed allocation data from ordinary manifests.
Introduce versioned, immutable experiment definitions.
Freeze analysis specifications before unblinding.
Validate stimulus acoustics independently.
Establish audio-to-EEG synchronization qualification.
Implement endpoint-specific hardware qualification.
Preserve historical packscope compatibility.
Require statistical analyses to respect randomized experimental units.
Add automated checks for metadata leakage.
Establish a canonical registry and schema-validation pipeline.
P2: Nice-to-have improvements
Automatically generated "Why this experiment?" cards.
Machine-readable contradictory-evidence relationships.
Versioned hardware qualification reports.
Automated negative-control analysis.
Experiment-level reproducibility summaries.
Hypothesis supersession visualization.
Reanalysis tools for historical sessions.
Blinding-integrity dashboards.
9. Final reviewer judgment

My recommendation is to proceed with the documentation-first approach, but not to treat the proposed provenance architecture as scientifically sufficient for Phase 2.

Three problems deserve particular attention.

First: The distinction between response and entrainment

An EEG response at a stimulus-related frequency does not, by itself, establish the broader claim of endogenous neural entrainment.

Hemiscope should make this distinction explicit in its hypotheses, analysis outputs, and user-facing explanations.

Second: Blinding is an experimental property, not a metadata property

Opaque filenames and sealed condition mappings are necessary, but insufficient.

Acoustic differences, session timing, participant expectations, and analysis choices can all undermine the intended comparison.

Third: Reproducibility requires preserving the original experiment

A future version of Hemiscope must be able to interpret an old recording according to the definitions, analysis assumptions, hardware qualifications, and provenance registry that existed when it was created.

Reinterpreting old results using newer metadata without preserving the historical context would undermine the purpose of the provenance system.

Overall assessment
Dimension	Assessment
Four-attribute taxonomy	Needs more precise semantics
Scientific evidence model	Needs claim-specific relationships
Hardware qualification	Needs endpoint-specific validation
Blinding architecture	Requires structural enforcement
Statistical methodology	Requires explicit N-of-1 safeguards
Manifest extension	Requires compatibility and sealing rules
Canonical registry	YAML plus JSON Schema recommended
Actual code-to-doc consistency	Not verified
Individual hypothesis classifications	Not verified
Completeness of the 29-source bibliography	Not verified

Bottom line: The most consequential failure mode would be a system that produces perfectly reproducible audio and perfectly reproducible EEG statistics, yet repeatedly measures an artifact or confound rather than the phenomenon the experiment claims to investigate.

That is the standard I would use to evaluate Hemiscope's next development phase.

The remaining essential step is a repository-grounded audit of the five Python modules and five documentation files. Until those are available for inspection, specific implementation mismatches, citation misclassifications, and H01-H16 feasibility judgments must remain unresolved.
