<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hardware and endpoint qualification

Proposed bench and operational qualification for Muse MU-02, Logitech Brio 4K and the as-yet unspecified headphone/DAC chain. No hardware measurements have been performed. RV-009/014 in [reconciliation](../reviews/REVIEW_RECONCILIATION.md). This expands existing Phase 2 hardware work and informs later Tier 2 timing; it does not advance or waive the physical timing gate.

## Configuration-specific record

Record device model/unit, firmware, acquisition adapter/version, OS and connection, nominal/measured sample rate, effective passband/anti-aliasing where known, channel roles/reference/montage, contact/motion quality, timestamp domain/dropouts, audio route/headphone model/volume and calibration, camera settings if consented, measurement instruments/configuration, procedure, evidence files, tolerances, uncertainty, date and reviewer. Qualification is per endpoint and configuration, not a blanket device capability; changes invalidate relevant qualification until reviewed. State unknown, pending, failed or qualified for a named procedure, not unqualified measurements as zero.

| Endpoint | Initial Muse MU-02 assessment (not measured qualification) |
| --- | --- |
| Stage-relative ongoing band power | Candidate, quality/continuity and nominal timing gates |
| Narrowband target SNR and baseline dB | Candidate, frequency resolution, artifact qualification and matching |
| Sensor-pair phase statistics | Deferred exploratory; four sensors/reference/common sources and multiplicity limit interpretation |
| Beat-rate evoked ASSR (7/40 Hz) | Pending physical timing, phase reference, passband and transduction-artifact qualification |
| Carrier FFR (250/400 Hz) | Unsupported at nominal 256 Hz (128 Hz Nyquist); appropriate higher sampling/analog bandwidth and montage independently required |
| Posterior alpha / source localization / whole-hemisphere synchrony | Inadequate montage for these claims |
| Respiration/ECG | External qualified sensors required; no inference from EEG substitution |
| Video-assisted motion and eye-closure observations | Optional Brio feasibility; not EOG, EMG, validated sleep staging, or diagnosis |

## Bench sequence and evidence

1. Capture EEG with no auditory stimulation, assess timestamp continuity, packet loss, contact quality, sample frequency and environmental interference. Use appropriate test fixtures and qualified equipment; avoid unsafe electrical connections to a participant.
2. Verify independent waveform and audio route using [stimulus plan](STIMULUS_VERIFICATION_PLAN.md). Measure left/right isolation and actual acoustic output with appropriate calibrated instrumentation; prefer wired qualification path, record actual routing and resampling.
3. Negative controls: a participant-free suitable phantom or equivalent validated test setup with the recording chain, playback off, playback on with different controlled signal content and route, and independent audio reference. Examine stimulus-related frequencies/harmonics and common artifacts; inspect reference dependence and repeatability. [Strobl et al.](../provenance/SOURCES.md#strobl-2025) motivate this test especially from click-train data, not a claim that this system has a particular artifact. Investigate unexplained target peaks before human interpretation; a negative phantom test is necessary evidence, not proof that human recordings are artifact-free.
4. Record nominal sample timeline, host requested/rendered timestamps, EEG native/mapped timestamps and independent electrical/acoustic loopback or synchronization signal on a qualified reference clock. Measure onset error, jitter distribution, drift, dropouts and uncertainty across repeat starts and the full session. Derive endpoint-specific tolerances before testing (phase error depends on frequency); do not claim Tier 2 from software clocks alone. For example phase error in degrees is 360 times frequency in Hz times timing error in seconds; this arithmetic is not an acceptance threshold.
5. Qualify optional camera behavioral tags independently (clock alignment, frame loss, field of view, annotation agreement). Use consented observations only, e.g., visible motion/eye closure; never infer sleep stage, consciousness or clinical status. Keep video local, optional, with explicit retention and deletion.
6. Record pass/fail and scope for each route and endpoint; when uncertain or failed, expose a reason and block the affected interpretation. Stop or suspend subject sessions for safety, dropped recording or unqualified paths as appropriate. Preserve failures and repeat after configuration changes.

Offline unit tests and synthetic fixtures cannot certify SPL, physical timing or artifact-free EEG. Document measurements before a real-device pilot; no human study begins purely because a software preflight passed.
