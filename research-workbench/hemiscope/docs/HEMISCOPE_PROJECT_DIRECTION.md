<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hemiscope: Project Direction and Shared Architecture

> **Status:** Approved project direction and planning baseline (implementation not yet started). Informed by the [independent technical plan review](../../docs/TECHNICAL_PLAN_REVIEW.md) and reconciled with the [research development roadmap](../../docs/RESEARCH_DEVELOPMENT_ROADMAP.md).
>
> **Relationship:** Hemiscope is a companion application to PackScope. The projects share appropriate local measurement infrastructure, but retain separate research workflows, user experiences, entry points, and product identities.

## 1. Purpose

Hemiscope is a proposed local-first research application for exploring how people respond to structured auditory experiences while physiological signals are recorded. Its initial area of interest is audio-guided relaxation and attention experiments, including binaural-beat and other frequency-based audio techniques discussed in connection with the Monroe Institute's Hemi-Sync work.

The purpose is to build an instrument for controlled, transparent experimentation—not to reproduce Hemi-Sync, claim equivalence to the Gateway Experience, or assume that a particular audio pattern reliably produces a particular mental state.

Hemi-Sync and related programs are useful subjects for historical, technical, and scientific research. Their terminology, protocols, claims, and reported experiences should be treated as research inputs to evaluate, not as specifications to copy or results to presume.

Hemiscope should help answer questions such as:

- What audio was actually presented, and under what playback conditions?
- What EEG signal was recorded before, during, and after the audio?
- Were changes in measured signal features larger than ordinary baseline variation?
- Were effects repeatable across sessions, participants, or stimulus conditions?
- Which observations are supported by the data, and which remain subjective reports or hypotheses?

Hemiscope is not a medical device, diagnostic system, mind-reading tool, or proof that a participant entered a named psychological or altered state.

## 2. Relationship to PackScope

PackScope and Hemiscope have different primary jobs.

| Project | Primary research question | Main experimental input |
| --- | --- | --- |
| **PackScope** | How do people visually examine and experience different packaging, labels, advertisements, and related stimuli? | Versioned visual stimuli, gaze measurements, EEG, and separately collected sensory/self-report data |
| **Hemiscope** | How do people respond to controlled auditory experiences over time? | Versioned audio stimuli, playback metadata, EEG, and separately collected self-report data |

PackScope's existing visual research workflow—stimulus presentation, gaze calibration, regions of interest, fixation analysis, and gaze-to-EEG attribution—should remain specific to PackScope. Hemiscope should not inherit those concepts merely because both applications can use EEG.

Likewise, Hemiscope's audio experiment design, playback controls, audio-event timeline, and auditory condition comparisons should not become part of PackScope's main user experience.

The applications may eventually be distributed independently. They should not require one another to run.

## 3. Shared core, separate applications

The architectural direction is to **share stable technical infrastructure while keeping the applications and their domain workflows separate**.

A shared core should contain capabilities that are genuinely common to both projects:

- EEG device acquisition interfaces and device adapters.
- Common EEG frame and timestamp contracts.
- Signal-quality checks and artifact flags.
- Spectral analysis and reusable signal-processing primitives.
- Baseline and analysis-window abstractions.
- Session identity, provenance, and reproducible configuration records.
- Consent and privacy primitives.
- LSL integration and clock/synchronization utilities where their semantics are valid.
- Typed results that can represent unavailable measurements and explain why.

Application-specific layers remain separate:

| Shared infrastructure | PackScope-specific | Hemiscope-specific |
| --- | --- | --- |
| EEG acquisition and normalized frames | Visual stimulus library and versioning | Audio stimulus library and versioning |
| Signal quality and spectral features | Gaze source adapters and calibration | Audio playback and output-device calibration |
| Baseline/window primitives | Fixations and versioned ROIs | Audio event markers and stimulus timelines |
| Session provenance and consent primitives | Gaze/EEG temporal attribution | Audio/EEG temporal attribution |
| LSL and timestamp utilities | Packaging and sensory research reports | Auditory-condition and session reports |

### Extraction strategy and repository trajectory

Do not create a large shared framework or force an early repository split before the second application has a concrete implementation.

Approved progression:

1. Fix confirmed PackScope acquisition, contract, and privacy defects in `codesamples` while keeping existing PackScope CLI, imports, and tests working.
2. Standardize on three concrete shared storage/runtime contracts: a versioned `manifest.json`, chunked binary recording segments (`.npy` vs. raw `.f64` evaluation open), and append-only `events.jsonl` (experimental events plus clock observations).
3. Extract a small, domain-neutral in-process Python core only as Hemiscope actually consumes it; keep PackScope's visual/gaze/ROI/sensory modules and `pipeline/runner.py` in PackScope.
4. Migrate PackScope, Hemiscope, and their shared core to a **dedicated Apache-2.0 monorepo** once the first shared components and Hemiscope implementation justify it—preserving Git history, attribution, `LICENSE`, and `NOTICE` obligations.
5. Keep PackScope and Hemiscope as independent applications with separate entry points, identities, optional dependencies, and distribution options. Neither application should import the other's private implementation.

## 4. Hemiscope's proposed experiment model

A Hemiscope session should make the experimental conditions explicit and reproducible.

A useful initial session model includes:

1. **Participant and consent context** — pseudonymous session ID and explicit permissions.
2. **Protocol** — protocol version, condition order, baseline duration, exposure duration, recovery period, and any counterbalancing.
3. **Audio stimulus** — immutable stimulus ID/version, source asset hash, encoding, sample rate, channel layout, duration, and relevant signal-generation parameters.
4. **Playback environment** — output device, connection type, operating-system path where relevant, volume setting, and any calibration or verification record.
5. **EEG acquisition** — device and board identity, electrode/channel mapping, sample rate, reference/montage metadata, and quality flags.
6. **Event timeline** — baseline start/end, audio start/stop, condition transitions, participant markers, interruptions, and post-exposure measures.
7. **Analysis configuration** — filters, spectral bands, window sizes, overlap, baseline method, artifact policy, and software version.
8. **Results and provenance** — measured features, missingness, quality decisions, subjective reports, and links back to the exact source data and configuration.

A protocol should distinguish at least:

- Resting or eyes-open/eyes-closed baseline, as defined by the protocol.
- Audio exposure.
- Immediate post-exposure period.
- Recovery or washout, when relevant.

The protocol must record what actually happened. A planned duration or condition is not proof that the participant completed it.

### First-class N-of-1 longitudinal experimentation

**Blinded N-of-1, multi-session crossover experimentation is a core, first-class Hemiscope workflow**—not merely a reduced version of a multi-participant laboratory study.

Many independent researchers and curious practitioners cannot immediately recruit a multi-dozen participant cohort. Hemiscope should let a single researcher schedule repeated, randomized, partially blinded sessions across days or weeks—comparing neutral-coded auditory conditions (for example `C-01`, `C-02`, `C-03`) against their own baseline-relative EEG features and separately recorded subjective experiences, keeping condition labels concealed during sessions and unblinding only after the planned series finishes. This gives Hemiscope a distinctive practical identity beyond a generic binaural-beat player or raw EEG viewer, while preserving within-person controls, deviation logs, and honest repeatability statistics.

## 5. Audio research directions

Hemiscope can investigate multiple auditory stimulation approaches without assuming they are interchangeable:

- **Binaural beats:** different tones delivered separately to the two ears, producing a perceived beat under appropriate listening conditions.
- **Monaural beats:** amplitude-modulated signals combined before reaching the listener.
- **Isochronic or rhythmic amplitude modulation:** regularly gated or pulsed audio.
- **Music and ambient sound:** structured listening conditions that may serve as controls or comparison stimuli.
- **Guided audio:** spoken instructions, narration, or guided relaxation presented as a distinct experimental factor.
- **Silence and sham/control conditions:** carefully designed comparisons that help distinguish the effect of a proposed stimulus from expectation, ordinary relaxation, and time.

These should be represented as explicit stimulus types and protocol conditions. A binaural-beat condition should record the carrier frequencies, frequency difference, channel assignment, duration, and amplitude envelope. A generated stimulus should be reproducible from its parameters and generator version, or retained as an immutable source asset with a cryptographic hash.

For all audio conditions, preserve the actual playback asset and the event timeline. Do not assume that the file's nominal sample rate or a software playback command proves what reached the participant's ears. Output hardware, Bluetooth buffering, resampling, volume controls, and interruptions can affect delivery.

Audio stimulus design should include level management, comfortable listening limits, participant stop controls, and clear instructions. Do not use flashing or startling transitions, unexpectedly loud tones, or claims that participants must continue through discomfort.

<a id="6-eeg-and-muse-mu-02-considerations"></a>

<a id="6-device-independent-eeg-and-reference-hardware"></a>

## 6. Device-independent EEG and external equipment

Hemiscope is a software application and does not include, supply, manufacture, or prescribe a specific instrument. Users provide external compatible equipment for physical experiments. Its experiment and recording contracts are device-independent. The shared PackScope raw EEG adapters (including BrainFlow and LSL) provide a path for compatible systems, subject to adapter integration, configuration and endpoint-specific qualification. The current Hemiscope CLI does not expose a general live-device capture workflow. Support for a transport, driver or board is not physical validation. Do not hard-code sample rates, sensor names, channel counts or montage assumptions into generic protocols, analysis, registry entries or user interfaces; read those attributes from the actual recording and configuration. A camera and motion sensors are optional, consented accessories rather than required hardware.

### Example: limitations of a 256 Hz four-channel EEG device

For example, a compatible external device with four EEG sensors TP9, AF7, AF8, TP10 at nominal 256 Hz (such as the Muse MU-02 in that configuration) illustrates the limitations of a particular recording setup, not hardware supplied by or required for Hemiscope:


- It is a consumer dry-electrode device, not a clinical or laboratory-grade guarantee of signal quality.
- Fit, hair, movement, and contact can materially affect the recording.
- It does not provide F3 and F4 channels, so the PackScope F3/F4 frontal alpha asymmetry convention is unavailable.
- AF7/AF8 comparisons, if explored, must be explicitly named as AF7/AF8 and must not be relabeled as F3/F4 FAA.
- EEG spectral changes do not, by themselves, establish relaxation, focus, meditation depth, consciousness level, or a particular subjective experience.

Hemiscope should retain channel labels, montage, device metadata, and quality outcomes with every analysis. It should prefer a typed unavailable result over filling in an unsupported metric.

A suitably configured multi-channel or higher-bandwidth system may support additional research questions after independent qualification and implementation of the corresponding analysis. Additional channels or sampling rate alone do not validate a psychological interpretation. See the [hardware qualification plan](validation/HARDWARE_QUALIFICATION_PLAN.md) for endpoint-specific requirements and reference examples.

## 7. Synchronization is a first-class requirement

Hemiscope's central technical challenge is not simply playing audio and recording EEG. It is establishing a defensible relationship between the audio events and the recorded samples.

The design should distinguish:

- The audio asset's media timeline.
- The host application's monotonic event clock.
- The playback subsystem's reported position or callback time.
- The EEG device's sample clock and timestamps.
- Any LSL clock and clock-correction metadata.

Record event timestamps with a monotonic clock and retain the original device timestamps. Where supported, record playback callbacks or loopback/physical verification data rather than relying only on the time a play command was issued.

Measure and document latency and drift for each supported playback/acquisition path. Do not assume that LSL alone guarantees synchronization. Any resampling, clock correction, or alignment operation must be explicit, reproducible, and recorded in provenance.

For early prototypes, a clear event-marker model and offline alignment may be more valuable than attempting to build a complex real-time closed-loop system.

## 8. Analysis principles

Hemiscope should begin with descriptive signal analysis rather than a classifier that assigns named mental states.

Potential analysis features include:

- Per-channel signal quality and artifact summaries.
- Power spectral density and predeclared band-power estimates.
- Baseline-relative changes, with the baseline definition recorded.
- Time-resolved features around audio start, transitions, and stop events.
- Between-condition comparisons using predeclared windows.
- Within-session repeatability and between-session variability.
- Participant-reported experience, collected separately from EEG-derived measures.

Analysis should document filters, frequency bands, window lengths, overlap, reference, artifact handling, and any exclusions. It should account for multiple comparisons and avoid selecting only the frequency band or time window that appears to support a desired outcome.

Subjective reports are important data, but they are not EEG measurements. Keep them separately identified and join them only through explicit session and condition identifiers. Do not train or present a model as a mental-state detector without an independently justified research design and validation.

## 9. Research posture: learn from Hemi-Sync without copying it

Hemi-Sync and the wider field of auditory stimulation can inform the research questions, terminology review, experimental controls, and literature search.

The project should distinguish three categories in its research notes:

1. **Documented technical facts** — for example, how a stimulus is constructed or how a device records data.
2. **Empirical findings** — results from peer-reviewed studies, with population, method, effect size, limitations, and replication status noted.
3. **Claims, experiences, and hypotheses** — reported subjective experiences or proposed explanations that have not been established as general scientific effects.

Research should include null and conflicting findings, not only supportive results. Prefer systematic reviews and well-controlled studies where available, and record the date and source for each literature conclusion.

The objective is to develop an original, transparent research tool informed by existing work—not to reproduce proprietary audio content, branding, protocols, or unsupported claims.

## 10. Privacy, consent, and participant safety

EEG, audio-session histories, and subjective experience reports can be sensitive. Hemiscope should follow a local-first approach consistent with PackScope's privacy principles.

At minimum:

- Obtain informed, affirmative consent before recording.
- Explain what is recorded, why it is recorded, how it is analyzed, and how long it is retained.
- Use pseudonymous session identifiers by default.
- Keep raw EEG, audio-session metadata, and subjective reports local unless the participant explicitly agrees to another storage path.
- Provide a clear stop control and allow a participant to withdraw without pressure.
- Define retention and deletion procedures before collecting real participant data.
- Avoid diagnostic, employment, insurance, eligibility, or other high-impact uses.
- Avoid presenting the application as treatment or as a way to induce a guaranteed psychological state.

Any study involving people should receive the level of ethics review appropriate to its setting and jurisdiction. The application should not imply that a consent record alone establishes that a study is ethically or scientifically valid.

## 11. Approved development sequence (reconciled with roadmap)

This sequence is reconciled with [RESEARCH_DEVELOPMENT_ROADMAP.md](../../docs/RESEARCH_DEVELOPMENT_ROADMAP.md) so open-loop experimentation is not blocked behind premature Tier 2 hardware timing or closed-loop infrastructure:

- **Phase 0 — Baseline fixes & technical spikes:** Resolve confirmed PackScope acquisition/frame defects (`F01–F06`, `P01–P02`); run focused spikes for `sounddevice`/`soundfile` stereo routing and isolation, physical Muse MU-02 BLE bring-up (including accelerometer/gyroscope availability for motion-assisted artifact rejection), and the shared React/TypeScript + `uPlot`/`Canvas2D` + `pywebview` UI architecture.
- **Phase 1 — Open-loop Hemiscope MVP (Tier 1 timing):** Build deterministic `48 kHz` stereo synthesis (binaural, monaural/physical-beat, AM/isochronic, nonbeat controls, plus independently versioned ambient/music/narration layers), mandatory L/R stereo preflight, safe playback with stop/fade-out and underrun audit, staged Baseline → Exposure → Recovery protocols, **first-class blinded N-of-1 crossover schedules**, crash-recoverable binary/JSONL recording, and offline synchronized timeline/spectral review (with exploratory tools clearly distinguished from validated findings).
- **Phase 2 — Hardware qualification, offline spectral extensions & operational pilots:** Qualify actual supported EEG and audio configurations on real hardware, including an initial compatible test configuration; evaluate motion-assisted artifact rejection and optional offline `specparam`/FOOOF aperiodic (`1/f`) vs. periodic decomposition; add MNE/EDF+ export; run small open-loop and N-of-1 operational pilots.
- **Phase 3 — Tier 2 physical timing & gated closed-loop audio:** Measure physical end-to-end latency via electrical/acoustic loopback; qualify multi-channel hardware (e.g., OpenBCI Cyton or Unicorn Hybrid Black) where central/posterior endpoints require it; build non-actuating closed-loop replay first, followed by supervised single-feature bounded amplitude feedback with neutral/paused fallback on stale/noisy EEG or writer fault, and optional sham/yoked evaluation.

## 12. Open decisions

The following implementation details remain deliberately open pending spikes or Phase 2 evidence:

- Chunked binary segment format: `.npy` versus raw `.f64` (evaluate recovery, metadata, integrity, portability, and long-term readability).
- Desktop shell trajectory: `pywebview` initial prototype versus Tauri 2 longer-term deployment (migration cost to be evaluated, not assumed free; `PySide6`/`PyQtGraph` retained as fallback).
- Exact Muse MU-02 native BLE stability and accelerometer/gyroscope channel availability under the pinned BrainFlow wheel on target OSes.
- Exact `sounddevice`/PortAudio routing and channel-isolation behavior across Linux PipeWire/ALSA, macOS, and Windows.
- Whether/when to add a second multi-channel EEG board (OpenBCI Cyton vs. Unicorn Hybrid Black) based on Phase 2 study bottlenecks.
- Exact Tier 2 physical latency budget and single-feature target for Phase 3 closed-loop feedback.

## 13. Initial success criteria

The first useful Hemiscope release (open-loop MVP) should be able to:

- Run a documented session without requiring PackScope to be installed as an application.
- Deterministically synthesize or load versioned binaural, monaural/physical-beat, AM, and nonbeat stimuli (with optional independent ambient/music/narration layers) and record the actual playback event timeline.
- Verify stereo L/R routing and participant-approved listening level before capture, with an always-accessible non-auditory stop control.
- Support both single-session protocols and **blinded N-of-1 multi-session crossover series** under neutral condition codes.
- Capture raw EEG through compatible acquisition adapters (including BrainFlow, LSL and appropriate device-specific adapters where integrated), with explicit channel roles, units, device provenance, and optional motion telemetry when available.
- Preserve raw data in a crash-recoverable local session archive with an immutable manifest and explicit **Tier 1** timing qualification badge.
- Identify poor-quality, stale, or missing data without silently repairing it.
- Produce descriptive, baseline-relative spectral analysis (plus clearly labeled exploratory tools) without assigning unsupported mental-state labels.
- Export enough metadata (and MNE/EDF+-compatible records in Phase 2) for another researcher to understand and reproduce the analysis.

**Guiding principle:** share the measurement infrastructure; keep the experiments, interfaces, and interpretations purpose-built—enabling practical, original experimentation without sacrificing honesty about what the data do and do not support.

## 14. User interface direction

See [PackScope and Hemiscope — UI Design Direction](../../docs/RESEARCH_WORKBENCH_UI_DESIGN.md) for the shared dark-theme design system, three-mode workflow (`Prepare`, `Run Session`, `Review & Compare`), approved React/TypeScript + `uPlot`/`Canvas2D` + `pywebview` spike direction, scientific presentation guardrails, and prototype acceptance criteria.

## 15. Research-informed priorities & review alignment

See [RESEARCH_DEVELOPMENT_ROADMAP.md](../../docs/RESEARCH_DEVELOPMENT_ROADMAP.md) for the current approved decision register, parallel development tracks, Tier 1 vs. Tier 2 timing rules, technology adoption table, and gated research backlog, and [TECHNICAL_PLAN_REVIEW.md](../../docs/TECHNICAL_PLAN_REVIEW.md) for the historical independent audit that informed these updates. Beat-rate ASSR, carrier FFR, ongoing power, aperiodic `1/f` background, sensor connectivity, and self-report remain distinct endpoints; a four-channel, 256 Hz example configuration (such as a compatible Muse MU-02) cannot establish whole-hemisphere synchronization, high-frequency carrier FFR, or reliable occipital alpha. Other configurations must be evaluated against their own montage, bandwidth, timing and implementation requirements. Closed-loop audio remains a significant long-term objective following reliable open-loop capture, replay, and Tier 2 timing qualification; connectivity-driven feedback and named-state classifiers remain deferred/excluded.
