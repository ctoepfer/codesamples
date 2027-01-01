<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hardware and endpoint qualification

Proposed bench and operational qualification for any supported EEG acquisition and audio configuration, with optional consented behavioral or physiological accessories. The maintainer's initial reference setup is Muse MU-02, optional Logitech Brio 4K and an as-yet unspecified headphone/DAC chain. These are examples, not prerequisites or defaults for other users. No hardware measurements have been performed. RV-009/014 in [reconciliation](../reviews/REVIEW_RECONCILIATION.md). This expands existing Phase 2 hardware work and informs later Tier 2 timing; it does not advance or waive the physical timing gate.

## Acquisition compatibility versus qualification

| Acquisition route | Current scope |
| --- | --- |
| Muse MU-02 reference path | Shared PackScope Muse adapter exists; nominal TP9/AF7/AF8/TP10, 256 Hz configuration is an example. Actual firmware, routing, data quality and timing require qualification. |
| BrainFlow | Shared configurable [raw EEG adapter](../../../packscope/src/packscope/devices/brainflow.py) obtains board sample rate and channel rows; compatible board, installed driver/library, correct labels, units and integration must be verified. No claim that every BrainFlow board has been tested. |
| Lab Streaming Layer (LSL) | Shared [raw EEG adapter](../../../packscope/src/packscope/devices/lsl.py) accepts configured stream names, channel labels/roles and sample rate. Verify stream identity, units, timing and route; LSL alone is not physical synchronization. |
| Other/raw EEG adapters | May participate if integrated against the shared [EEG source contract](../../../packscope/src/packscope/devices/base.py), emitting usable timestamped raw EEG frames and correct metadata. No assumption of a shipped adapter for an arbitrary device. |
| Summary-only sources | PackScope includes [ThinkGear serial](../../../packscope/src/packscope/devices/thinkgear_serial.py) and [Arduino Brain serial](../../../packscope/src/packscope/devices/arduino_serial.py) paths that currently declare no raw EEG frames. Device band summaries are not interchangeable with timestamped raw EEG and do not qualify for Hemiscope waveform-based analyses. |
| Audio, video and physiology | Actual output route and calibration required for the chosen stimulus. Camera, motion, ECG and respiration are optional; only require them when the selected protocol or endpoint explicitly needs them. No specific camera brand is mandatory. |

Hemiscope's recording entry point accepts generic device descriptors and its current stage analysis consumes recorded EEG frames; the current CLI is not a general live-capture installer or device selector. Distinguish adapter existence, integration and recording verification, endpoint analysis implementation, hardware qualification, and scientific validity. A qualified device for one endpoint or route does not confer qualification for another.

## Configuration-specific record

Record device model/unit, firmware, acquisition adapter/version, OS and connection, nominal/measured sample rate, effective passband/anti-aliasing where known, channel roles/reference/montage, contact/motion quality, timestamp domain/dropouts, audio route/headphone model/volume and calibration, camera settings if consented, measurement instruments/configuration, procedure, evidence files, tolerances, uncertainty, date and reviewer. Qualification is per endpoint and configuration, not a blanket device capability; changes invalidate relevant qualification until reviewed. State unknown, pending, failed or qualified for a named procedure, not unqualified measurements as zero.

| Endpoint | General capability / qualification requirements | Initial Muse MU-02 reference assessment (not measured qualification) |
| --- | --- | --- |
| Stage-relative ongoing band power | Timestamped raw EEG, known units, usable bandwidth, sufficient contiguous windows, quality and stage alignment | Candidate subject to gates |
| Narrowband target SNR and baseline dB | Target within usable passband, sufficient frequency resolution, artifact qualification and matched comparator; analysis extension proposed | Candidate after implementation and qualification |
| Sensor-pair phase statistics | Appropriate actual pairs/montage/reference, common-source and artifact controls, multiplicity and estimator qualification; deferred exploratory | Four sensors and shared reference constrain interpretation |
| Beat-rate evoked ASSR (7/40 Hz) | Implemented phase-referenced analysis, physical timing, passband, reference and transduction-artifact qualification | Pending; nominal sample rate alone is not adequate evidence |
| Carrier FFR (250/400 Hz examples) | Implemented endpoint, sample rate strictly above twice highest carrier, suitable analog passband/anti-aliasing, montage/reference and physical timing/negative controls | Unsupported for these carriers at nominal 256 Hz (128 Hz Nyquist) |
| Posterior alpha | Appropriate posterior electrode coverage and valid reference/quality | Inadequate posterior coverage |
| Source localization / whole-hemisphere synchrony | No such endpoint implemented; source localization would need a separately justified model, montage, method and validation. No broad mental-state or global synchrony claim | Inadequate montage; no such claim |
| Respiration/ECG | Synchronized qualified sensors/channels when required; no inference from EEG substitution | External qualified sensors needed |
| Video-assisted motion and eye closure | Optional consented camera and qualified timing/annotation; not EOG, EMG, validated sleep staging, or diagnosis | Brio is one candidate, not a requirement |

No fixed channel labels, rate, device type or accessory should be required for an endpoint unless its documented measurement method needs that capability. Unknown metadata or an unsupported endpoint is unavailable with a reason, not zero and not silently inferred. If the configuration changes between sessions (including reference, audio route, firmware or adapter), record the change and assess qualification/comparability before pooling; never treat a different configuration as equivalent solely because both devices are supported. The hardware profile is a proposed integration, not a shipped gating contract.

## Device-independent software acceptance (proposed)

Before adding hardware-aware registry/analysis integration, exercise synthetic or fixture recordings with different channel counts, names/roles, sample rates and timestamp domains using shared contracts. Include nominal 128, 256, 512 and 1024 Hz examples (not validated physical devices), missing/unknown channels, changed montage, summary-only inputs, insufficient Nyquist/passband and timing failures. Require generic stage results to preserve channel identities and metadata rather than assume TP9/AF7/AF8/TP10; endpoint selection should expose explicit unavailability. A higher-rate fixture must not make FFR implemented or qualified. Check hardware-profile round trips and legacy unknowns in the shared manifest migration. No device-specific branching in generic endpoint definitions except where an adapter or explicit measurement requirement needs it.

## Bench sequence and evidence

1. Capture EEG with no auditory stimulation, assess timestamp continuity, packet loss, contact quality, sample frequency and environmental interference. Use appropriate test fixtures and qualified equipment; avoid unsafe electrical connections to a participant.
2. Verify independent waveform and audio route using [stimulus plan](STIMULUS_VERIFICATION_PLAN.md). Measure left/right isolation and actual acoustic output with appropriate calibrated instrumentation; prefer wired qualification path, record actual routing and resampling.
3. Negative controls: a participant-free suitable phantom or equivalent validated test setup with the recording chain, playback off, playback on with different controlled signal content and route, and independent audio reference. Examine stimulus-related frequencies/harmonics and common artifacts; inspect reference dependence and repeatability. [Strobl et al.](../provenance/SOURCES.md#strobl-2025) motivate this test especially from click-train data, not a claim that this system has a particular artifact. Investigate unexplained target peaks before human interpretation; a negative phantom test is necessary evidence, not proof that human recordings are artifact-free.
4. Record nominal sample timeline, host requested/rendered timestamps, EEG native/mapped timestamps and independent electrical/acoustic loopback or synchronization signal on a qualified reference clock. Measure onset error, jitter distribution, drift, dropouts and uncertainty across repeat starts and the full session. Derive endpoint-specific tolerances before testing (phase error depends on frequency); do not claim Tier 2 from software clocks alone. For example phase error in degrees is 360 times frequency in Hz times timing error in seconds; this arithmetic is not an acceptance threshold.
5. Qualify optional camera behavioral tags independently (clock alignment, frame loss, field of view, annotation agreement). Use consented observations only, e.g., visible motion/eye closure; never infer sleep stage, consciousness or clinical status. Keep video local, optional, with explicit retention and deletion.
6. Record pass/fail and scope for each route and endpoint; when uncertain or failed, expose a reason and block the affected interpretation. Stop or suspend subject sessions for safety, dropped recording or unqualified paths as appropriate. Preserve failures and repeat after configuration changes.

Offline unit tests and synthetic fixtures cannot certify SPL, physical timing or artifact-free EEG. Document measurements before a real-device pilot; no human study begins purely because a software preflight passed.
