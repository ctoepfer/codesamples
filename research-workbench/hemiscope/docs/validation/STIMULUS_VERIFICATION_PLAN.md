<!-- SPDX-License-Identifier: Apache-2.0 -->
# Stimulus and comparator verification

Proposed deliverable, not existing matching software or a listening prescription. RV-004/005/010 in [reconciliation](../reviews/REVIEW_RECONCILIATION.md). Independent verification must not reuse the very implementation it checks.

## Causal contrasts and normalization

| Condition | What it controls | Limit |
| --- | --- | --- |
| Dichotic binaural | Separate nearby pure tones; no beat-frequency amplitude envelope in each ideal ear signal | Perceived beat and acoustic isolation must be qualified |
| Diotic monaural sum | Both carriers in both ears; physical beat; active comparator for dichotic-specific mechanism | Not inert; modulation/loudness/spatial percept differ |
| Non-offset carrier | Sound exposure without intended offset | May differ in perceived beat, stereo and spectra |
| Seeded noise | Masking or auditory exposure factor | Pink noise is not biologically inert; keep masking fixed or treat as independent factor |
| Quiet rest | Time and baseline comparison | Not matched auditory attention, expectancy or exposure |

Choose comparator(s) by causal question, not the word sham. Project CLI defaults (250 Hz center, 10 Hz beat) are not 2020 study settings. Literature-adapted 400 Hz center with 7 Hz or 40 Hz beat represents new proposed conditions, not replication or recommended listening parameters. [Orozco 2020](../provenance/SOURCES.md#orozco-2020).

For a long ideal single sinusoid with peak A, RMS is A/sqrt(2); the equal-peak sum of two distinct sinusoids scaled by 0.5 has RMS A/2, approximately 3.01 dB lower. Finite durations, fades and noise layers alter the actual ratio. Measure the delivered assets per channel and full mix. An RMS-match option should use a prespecified safe common target (reduce louder conditions if necessary), never exceed existing peak/headroom or preflight limits, and fail/declare imbalance if safe parity cannot be achieved. RMS equality is not equal perceived loudness or SPL equality; acoustic calibration and subjective discriminability separately required.

## Independent checks

| Test | Acceptance contract (tolerances predeclared for each preset) |
| --- | --- |
| Waveform/spectrum | Independent FFT or sinusoid fit verifies actual carrier(s), expected difference, sample rate and duration; distinguish per-ear spectral peaks from the beat perceived or physical envelope. |
| Channel content | Dichotic one-carrier-per-ear, diotic matching channels, expected channel layout, no swaps or unintended opposite-ear energy beyond predeclared tolerance; validate route separately. |
| Envelope and transitions | Measure actual fades and boundary discontinuities, expected amplitude modulation, no startle-inducing transitions; inspect duration parity and noise/masking layers. |
| Level and clipping | Per-channel RMS, peak, crest factor and total mix; finite values, no clipping, enforce existing software caps; record policy, tolerance and deviations. |
| Determinism and reproducibility | Same spec/version creates expected PCM/hash under defined environment, round-trip WAV verified; record generator/encoding and distinguish asset identity from research metadata. |
| Independent negative fixtures | Wrong frequencies/channel swap, unexpected AM, clipping, silence, noise-seed drift, hidden mix and short tails must be detected. |
| Physical route | Qualified coupler/measurement path, output chain identity, SPL calibration, stereo separation and transduction artifacts. No acoustic result inferred from dBFS. |

Store arm-identifying parameters and waveform measurements privately in blinded studies. A neutral verification outcome may be public if it does not fingerprint the condition. Independent verification does not replace preflight, explicit consent, comfortable listening, participant stop or safety constraints. No unauthorized copying of proprietary audio or published recordings.

See [hardware qualification](HARDWARE_QUALIFICATION_PLAN.md) and [blinding](BLINDING_INTEGRITY_PLAN.md).

## Proposed offline stimulus inspector (extension)

Community tool reports in [related projects](../provenance/RELATED_PROJECTS.md) motivate an independent digital inspection view or CLI, tentatively `stimulus_analysis.py`. This is a proposed extension of the verification work above, not existing code. Synthesis already provides deterministic carriers, modulation and seeded ambient noise; music/narration layer metadata does not establish that arbitrary assets are mixed. Do not change the synthesis or playback implementation in this documentation work.

| Inspection | Proposed output / acceptance concern |
| --- | --- |
| Separate channel FFT and short-time spectrum | Carrier candidates, offset, units, resolution, uncertainty, confidence and time boundaries. Test single/dual tones, noise, ramps, missing carriers and frequencies near resolution limits. |
| Envelope and modulation | Independent envelope spectrum and modulation depth with known-answer fixtures; distinguish a physical per-channel beat from a dichotic frequency offset. No inference of perceived beats or neural response. |
| Stereo and mix | Channel identity, balance, crosstalk in rendered digital assets, suspected mono downmix, noise slope, RMS, peak, crest factor, clipping, finite samples; distinguish recorded physical route from file-only measurements. |
| Stage transitions | Compare independently measured windows with planned/actual metadata; detect discontinuities, fades, gaps, transitions and signal absence; do not average across frequency switches and report nonexistent tones. |
| Provenance and regression | Known-answer fixtures, tolerances predeclared by preset, version, digest, sample rate, duration, independent implementation and reproducible export; flag unknown/unavailable instead of fabricating detections. |

For an illustrative deterministic test fixture only, a 250 Hz center with a 10 Hz interaural offset implies 245 and 255 Hz carriers when symmetric. Those are independent project values, not a Gateway specification or listening recommendation. The offset does not appear as a 10 Hz physical amplitude envelope in either ideal single-tone channel. Use fixtures for the positive and negative detector cases and test short-window ambiguity explicitly.

Digital inspection cannot verify acoustic isolation, transducer output or SPL. Extend the existing [hardware qualification plan](HARDWARE_QUALIFICATION_PLAN.md) with measured routing/latency evidence when appropriate (including any wireless/ANC/spatial processing configuration). Do not introduce mandatory specific hardware. Keep arm-revealing graphs, filenames, parameters and spectra outside blinded acquisition and analysis exports until authorized reveal. Use generated synthetic fixtures or user-authorized files; do not fetch, distribute, reconstruct or reverse-engineer proprietary audio. No output level increase, playback bypass, medical claim or new scope is authorized.

Proposed priority: independent digital checks and negative fixtures alongside Phase 2 verification; advanced detector/visual inspection only after review. Physical timing and closed-loop actuation remain separately gated.
