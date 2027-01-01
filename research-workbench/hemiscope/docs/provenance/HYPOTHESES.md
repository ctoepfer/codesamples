<!-- SPDX-License-Identifier: Apache-2.0 -->
# Proposed research hypothesis registry

These IDs are reserved suggestions, not approved protocols, hypotheses already tested by Hemiscope, or claims about expected results. Before a confirmatory study, preregister target parameters, endpoints, null and alternative, comparators, sample/session count justification, exclusion rules, missingness, and analysis and unblinding plans. The initial status refers to support for the hypothesis in the literature, not the existence of a software implementation.

Status vocabulary (claim level): **established**, **preliminary**, **mixed**, **not_demonstrated**, **untested**, **speculative**, **out_of_scope**. Keep exact published nulls and contrary evidence rather than rewriting history. All changes should be versioned. The initial H-001 through H-016 IDs are permanent: deprecate with a reason or replacement link instead of renumbering or reusing them, and preserve the original registry revision for completed studies.

<a id="h-001"></a>

### H-001

**Hypothesis:** Binaural stimulation changes activity at the target frequency relative to matched control.

- Evidence status: preliminary for this specific proposed contrast; general binaural-beat entrainment evidence is mixed and heterogeneous.
- Proposed endpoint: Target-frequency spectral SNR and baseline-relative power contrast; separate qualified evoked ASSR if available.
- Research basis: [orozco-2020](SOURCES.md#orozco-2020), [ingendoh-2023](SOURCES.md#ingendoh-2023)

<a id="h-002"></a>

### H-002

**Hypothesis:** Monaural stimulation produces larger beat-rate responses than matched binaural stimulation.

- Evidence status: preliminary
- Proposed endpoint: Matched active-comparator contrast; predefine unit as session, not EEG window. The existing peak-matched comparator does not control RMS or perceived loudness.
- Research basis: [orozco-2020](SOURCES.md#orozco-2020)

<a id="h-003"></a>

### H-003

**Hypothesis:** Binaural stimulation changes sensor-pair phase statistics at off-target frequencies.

- Evidence status: preliminary
- Proposed endpoint: Prespecified PLV/iCOH or wPLI comparison, exploratory; account for reference, common artifacts and multiple testing.
- Research basis: [orozco-2020](SOURCES.md#orozco-2020)

<a id="h-004"></a>

### H-004

**Hypothesis:** Exposure produces a measurable post-exposure effect beyond quiet-rest drift.

- Evidence status: untested
- Proposed endpoint: Recovery-minus-baseline and matched control contrast.
- Research basis: [orozco-2020](SOURCES.md#orozco-2020), [ingendoh-2023](SOURCES.md#ingendoh-2023)

<a id="h-005"></a>

### H-005

**Hypothesis:** Repeated exposure changes later within-person responses.

- Evidence status: untested
- Proposed endpoint: Longitudinal trend with order, time-of-day and carryover tracked.
- Research basis: [ingendoh-2023](SOURCES.md#ingendoh-2023)

<a id="h-006"></a>

### H-006

**Hypothesis:** Binaural stimuli change subjective relaxation relative to matched controls.

- Evidence status: untested
- Proposed endpoint: Prespecified relaxation scale; original 2020 study did not detect effect.
- Research basis: [orozco-2020](SOURCES.md#orozco-2020)

<a id="h-007"></a>

### H-007

**Hypothesis:** Multi-frequency stimulation or masking changes responses relative to simple constant stimulation.

- Evidence status: untested
- Proposed endpoint: Factorial contrasts controlling loudness and spectral content.
- Research basis: [monroe-1993](SOURCES.md#monroe-1993), [monroe-1994](SOURCES.md#monroe-1994), [ingendoh-2023](SOURCES.md#ingendoh-2023)

<a id="h-008"></a>

### H-008

**Hypothesis:** Structured, independently designed sequences elicit different stage-relative responses than constant exposure.

- Evidence status: untested
- Proposed endpoint: Prespecified stage contrasts and equivalent control durations.
- Research basis: [gateway-program](SOURCES.md#gateway-program), [orozco-2020](SOURCES.md#orozco-2020)

<a id="h-009"></a>

### H-009

**Hypothesis:** Exposure changes cardiorespiratory measures.

- Evidence status: untested
- Proposed endpoint: Qualified ECG/respiratory rate and phase measurements; no clinical claims.
- Research basis: [zelano-2016](SOURCES.md#zelano-2016), [fultz-2019](SOURCES.md#fultz-2019)

<a id="h-010"></a>

### H-010

**Hypothesis:** Respiration phase moderates measured EEG features.

- Evidence status: preliminary
- Proposed endpoint: Simultaneous respiratory recording; distinguish artifact and neural activity.
- Research basis: [zelano-2016](SOURCES.md#zelano-2016)

<a id="h-011"></a>

### H-011

**Hypothesis:** Stimulation changes the duration or stability of oscillatory bursts.

- Evidence status: untested
- Proposed endpoint: Prespecified burst detection, synthetic fixtures and qualified clean EEG.
- Research basis: [freeman-vitiello-2006](SOURCES.md#freeman-vitiello-2006)

<a id="h-012"></a>

### H-012

**Hypothesis:** Structured sound alters reported body awareness.

- Evidence status: untested
- Proposed endpoint: Validated or explicitly exploratory independent questionnaire; not objective nonlocal perception.
- Research basis: [ehrsson-2007](SOURCES.md#ehrsson-2007), [gateway-program](SOURCES.md#gateway-program)

<a id="h-013"></a>

### H-013

**Hypothesis:** Listening alters estimated elapsed time.

- Evidence status: untested
- Proposed endpoint: Predeclared timing task and comparator; not a time-transcendence test.
- Research basis: [mcdonnell-1983](SOURCES.md#mcdonnell-1983)

<a id="h-014"></a>

### H-014

**Hypothesis:** Guided relaxation and auditory beats have separable effects.

- Evidence status: untested
- Proposed endpoint: Factorial original instruction/no-instruction and matched beat/no-beat design.
- Research basis: [rv-protocols-1984](SOURCES.md#rv-protocols-1984), [orozco-2020](SOURCES.md#orozco-2020)

<a id="h-015"></a>

### H-015

**Hypothesis:** Different independently chosen frequency trajectories elicit different responses.

- Evidence status: untested
- Proposed endpoint: Stage-aligned contrasts against matched constant control.
- Research basis: [monroe-1994](SOURCES.md#monroe-1994), [gateway-program](SOURCES.md#gateway-program)

<a id="h-016"></a>

### H-016

**Hypothesis:** Physiological features covary with reported absorption or unusual experiences.

- Evidence status: untested
- Proposed endpoint: Exploratory within-person association with artifacts and sleepiness controlled; no causal or classifier claim.
- Research basis: [orozco-2020](SOURCES.md#orozco-2020), [ehrsson-2007](SOURCES.md#ehrsson-2007), [konkoly-2021](SOURCES.md#konkoly-2021)


## Before an experimental hypothesis becomes an approved study

Preserve the ID and definition; specify the actual causal contrast, rationale for control condition, required qualification, planned randomized unit, confounds, exclusion policy and primary/secondary analysis. Keep external evidence, local experimental observations and synthesis of evidence separate. A single inconclusive or negative N-of-1 outcome does not automatically overturn the literature. See [analysis plan](../validation/STATISTICAL_ANALYSIS_PLAN.md).

## Outside current capability

Quantum computation, holographic memory substrates, nonlocal cognition and awareness independent of the body are not endpoints established by the proposed measurements. Refer to the source index for historical/theoretical context only. Registry inclusion does not approve a study or change the project roadmap.
