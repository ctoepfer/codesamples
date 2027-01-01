<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hemiscope: where the research comes from

Hemiscope is a workbench for carefully measuring individual responses to sound. The project was motivated partly by Robert Monroe's auditory experiments and the questions raised by the Gateway program. It also draws on modern auditory neuroscience, signal processing and experimental design. Hemiscope is exploratory research software, not a medical device or treatment. It is not a reproduction of Hemi-Sync or a detector of mental states. Its EEG and behavioral measurements cannot test claims of non-local consciousness or resolve subcellular quantum processes.

For a chronological account from nineteenth-century acoustics through modern EEG and historical government research, see [research history](HISTORY.md).

This guide explains why particular features exist and how much confidence readers should place in their origins. For the detailed references, see [the source registry](SOURCES.md); for what is actually implemented, see [feature lineage](LINEAGE.md).

## From historical questions to modern experiments

| Period | Research direction | Why it matters here |
| --- | --- | --- |
| 1960s-1980s | Auditory and physiological models, Pribram's distributed representations, Bohm's implicate order, Bentov's mechanical-resonance hypotheses | Historical intellectual context; no assumption that these models are true. |
| 1975-1994 | Monroe's patents and staged listening programs | Technical examples of frequency offsets, modulation, masking and staged listening. |
| 1983-1995 | McDonnell's Army assessment, related declassified records and the AIR remote-viewing evaluation | Historical claims to distinguish from controlled experimental results. |
| 2000s-present | Controlled auditory neuroscience, EEG methodology, studies of sleep, respiration and self-perception | Operational measurements, experimental controls and alternative explanations. |

### Monroe and the Gateway assessment

In 1983, Wayne M. McDonnell wrote a US Army intelligence assessment of the Gateway process (subsequently released through the CIA archive). It interprets sound-based training using earlier physiological and theoretical ideas. It is not a controlled trial; declassification does not amount to scientific validation. [Historical source](SOURCES.md#mcdonnell-1983).

The report discusses a 10 Hz frequency difference and speculative bodily resonance around 6.8-7.5 Hz. Army demonstration notes describe 3-5 Hz beats. Monroe's patent US5213562A separately gives an illustrative 100/104 Hz pair (4 Hz difference), and discusses a 275 Hz carrier. These are documented examples, not verified settings of commercial Gateway recordings or prescriptions for relaxing, sleeping or achieving a named state. [Archive](SOURCES.md#army-hemi-sync-1983); [Patent](SOURCES.md#monroe-1993).

The Gateway program uses the labels Focus 10, 12 and 15 for experiential stages, not EEG frequencies. Hemiscope's timed baseline, exposure and recovery stages are defined independently and need not correspond to any Gateway stage. No historical recording, proprietary sequence or unverified workbook edition is required. [Practitioner description](SOURCES.md#gateway-program).

### What modern auditory science tells us

In 2020, Orozco Perez, Dumas and Lehmann compared binaural and monaural 7 Hz and 40 Hz beats with a 400 Hz center carrier in 16 participants. The stronger beat-rate response was associated with monaural stimulation; the study reported exploratory differences in scalp connectivity but no significant relaxation or absorption effect. Its evoked-response calculation averaged phase-aligned epochs before Fourier analysis. That is not the same as calculating power in individual EEG windows and averaging or summarizing the spectra. [Study](SOURCES.md#orozco-2020).

A 2023 systematic review found mixed results across 14 EEG studies: five supported the entrainment hypothesis, eight did not, and one was mixed. Differences in methods limited comparability. The appropriate response is to test reproducible contrasts rather than assume a desired effect. [Review](SOURCES.md#ingendoh-2023).

## What sound can and cannot tell us

- A **binaural beat** results from separately presenting nearby tones to the two ears. A **monaural beat** physically fluctuates in amplitude because both tones are mixed before delivery; it is an active comparison, not an inert sham.
- A nonbeat tone is another useful comparison, but participants may perceive the difference, so blinding effectiveness needs assessment. Silence and masking noise answer different research questions.
- An audible carrier response (FFR), beat-rate evoked activity (ASSR), ongoing EEG power, sensor-to-sensor connectivity and a participant's subjective experience are different endpoints. Measuring one never proves the others.
- A change at the stimulus frequency is not proof of endogenous entrainment, global neural synchronization, a particular conscious state or a lasting aftereffect.

Hemiscope records the actual stimulus and observations, compares exposure and recovery against a baseline, and keeps subjective ratings separate from physiological measurements.

## Beyond auditory stimulation

Bentov's resonance proposals can inspire questions about breathing and cardiovascular physiology. Modern work on respiration-linked neural activity and sleep-related cerebrospinal fluid motion offers a measurable alternative research direction, but does not confirm Bentov's proposed mechanism. [Zelano](SOURCES.md#zelano-2016); [Fultz](SOURCES.md#fultz-2019).

Pribram's neural representations and Bohm's physical interpretation influenced the historical discussion. Quantum Brain Dynamics, Orch OR, nonlinear field models and modern holographic simulations provide further theoretical context. They are not all the same theory, nor does mathematical consistency establish a biological mechanism. [Theoretical sources](SOURCES.md#theoretical-models-critiques-and-simulations).

Reported unusual experiences may be studied as first-person phenomena. Laboratory work on perceived body location and lucid dreaming offers examples of operationally defined measurements. A participant reporting a change in perceived self-location is not evidence that information was obtained beyond ordinary senses. [Ehrsson](SOURCES.md#ehrsson-2007); [Konkoly](SOURCES.md#konkoly-2021). Clinical near-death and anomalous-cognition research is background reading, not an active Hemiscope experimental protocol.

<a id="what-the-initial-hardware-can-measure"></a>

## What different hardware configurations can measure

Hemiscope is software, not a hardware product. For physical measurements, users provide compatible external EEG sources and other equipment appropriate to the selected experiment; nothing in this repository includes or prescribes a particular instrument. What can be measured depends on the actual device, acquisition adapter, configuration and implemented endpoint. Adapter compatibility alone is not measurement qualification.

| Measurement | Requirements and limits |
| --- | --- |
| Stage-relative EEG band power | Timestamped raw EEG, sufficient usable bandwidth, channel roles, units, continuous windows and adequate signal quality. |
| Target-frequency power or SNR | Suitable passband, frequency resolution, artifact controls and an appropriate comparator; analysis extensions remain proposed. |
| Beat-rate evoked ASSR | Phase-referenced analysis, qualified physical timing, reference, bandwidth and stimulus-artifact controls; not equivalent to ongoing spectral power. |
| Carrier FFR | Sample rate strictly above twice the highest carrier (for example, 1000 Hz or more for 380/420 Hz) with suitable analog bandwidth, anti-aliasing, montage, reference and timing. Sample rate alone is insufficient; the endpoint is not implemented. |
| Posterior alpha or sensor-pair phase statistics | Appropriate electrode coverage and reference; physiological interpretation and connectivity require additional controls. Sensor statistics are not proof of whole-brain communication. |
| Additional physiological or behavioral context | Optional, separately qualified ECG, respiration, motion or camera observations where a protocol requires them. A webcam is not a substitute for EOG, EMG or polysomnography. |

The current timing tier concerns software-aligned stages. Phase-referenced evoked responses require physical timing qualification, a suitable recording path and artifact controls. Audio dBFS is not sound pressure at the ear. The actual acoustic route and levels must be qualified before human recordings; listening must be comfortable, consented and immediately stoppable. No scalp EEG configuration in this project can detect quantum states of microtubules. See [project direction](../HEMISCOPE_PROJECT_DIRECTION.md) and [hardware compatibility and qualification](../validation/HARDWARE_QUALIFICATION_PLAN.md).

### Example: a 256 Hz four-channel EEG configuration

Consider an external EEG device configured for four channels (e.g., TP9, AF7, AF8, TP10) at nominal 256 Hz, such as the Muse MU-02 in that configuration. This is only an example of the measurement constraints; it is neither supplied hardware nor a default measurement profile.

At 256 Hz the theoretical Nyquist limit is 128 Hz, so this configuration cannot directly measure 250 or 400 Hz carrier FFR. Its montage also lacks adequate posterior coverage and does not establish brainstem localization or whole-hemisphere connectivity. Qualified per-sensor stage-relative spectral analysis may be feasible. An optional compatible camera may assist consented behavioral observations; no camera is supplied, and camera observations are not validated sleep staging.

Other external acquisition configurations may have different channel layouts, recording bandwidths, timing capabilities and accessories. Evaluate each against the endpoint requirements above rather than importing the example configuration's limitations or assuming additional hardware makes a proposed endpoint implemented or validated.

## Blinding integrity checklist

- Treat neutral labels as insufficient when a co-located key, fixed default mapping, raw stimulus hash, filenames or logs can reveal conditions.
- Monaural beats, binaural beats and nonbeat tones may sound different; peak matching does not ensure equal RMS or perceived loudness. Record confidence and perceived condition privately before unblinding.
- Keep participant guesses and identifying stimulus information out of primary blinded analysis. Freeze the analysis and exclusions before an authorized reveal.
- Distinguish EEG responses from hardware artifacts with independent audio-path and negative-control qualification. Monitor vigilance without assuming consumer sensors can stage sleep.

These are review-driven requirements, not shipped guarantees. See [blinding plan](../validation/BLINDING_INTEGRITY_PLAN.md) and [hardware qualification plan](../validation/HARDWARE_QUALIFICATION_PLAN.md).

## Reading the results

Hemiscope can produce descriptive findings or, with a suitable study design, within-person comparisons. An absence of evidence is not automatically evidence of absence, and a positive finding is not proof of a mechanism. Keep null results, interruptions, missingness, competing explanations and protocol deviations visible. Neither the historical literature nor a user-facing preset is an efficacy claim.

To understand the research basis behind specific functions, see [feature lineage](LINEAGE.md), [hypotheses](HYPOTHESES.md) and [source registry](SOURCES.md). The [maintenance proposal](MAINTENANCE.md) describes planned machine-checkable provenance; it is not an assertion that metadata integration has shipped.
