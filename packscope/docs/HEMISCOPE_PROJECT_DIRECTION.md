<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hemiscope: Project Direction and Shared Architecture

> **Status:** Proposed project direction; research and architecture planning only.
>
> **Relationship:** Hemiscope is a companion application to PackScope. The projects should share appropriate infrastructure, but retain separate research workflows, user experiences, and product identities.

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

### Extraction strategy

Do not create a large shared framework or force an early repository split before the second application has a concrete implementation.

A sensible progression is:

1. Identify the PackScope modules that are demonstrably domain-neutral.
2. Define stable contracts and add tests around those boundaries.
3. Keep PackScope working while Hemiscope prototypes consume the same contracts.
4. Extract a separately versioned shared package only when reuse, release, and dependency management justify it.
5. Keep application-specific concepts out of the shared layer.

The shared layer should not depend on either application's UI or research vocabulary. Neither application should import the other's private implementation as its long-term integration strategy.

The eventual packaging and repository arrangement is deliberately undecided. A monorepo, a shared package with two application repositories, or another arrangement can be evaluated after the first Hemiscope prototype establishes the actual reuse boundary.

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

## 6. EEG and Muse MU-02 considerations

The Muse MU-02 is a practical candidate for an accessible Hemiscope prototype because PackScope already has a Muse acquisition path. Its fixed four-channel montage is TP9, AF7, AF8, and TP10, with a 256 Hz sample rate in the supported configuration.

That gives Hemiscope a useful starting point for exploratory recording, but it imposes important limits:

- It is a consumer dry-electrode device, not a clinical or laboratory-grade guarantee of signal quality.
- Fit, hair, movement, and contact can materially affect the recording.
- It does not provide F3 and F4 channels, so the PackScope F3/F4 frontal alpha asymmetry convention is unavailable.
- AF7/AF8 comparisons, if explored, must be explicitly named as AF7/AF8 and must not be relabeled as F3/F4 FAA.
- EEG spectral changes do not, by themselves, establish relaxation, focus, meditation depth, consciousness level, or a particular subjective experience.

Hemiscope should retain channel labels, montage, device metadata, and quality outcomes with every analysis. It should prefer a typed unavailable result over filling in an unsupported metric.

A future multi-channel EEG device may support additional research questions, but additional channels do not automatically make a psychological interpretation valid.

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

## 11. Suggested development sequence

### Stage A — Research and requirements

- Review Hemi-Sync history and public technical descriptions.
- Review peer-reviewed research on binaural beats, auditory entrainment, rhythmic stimulation, relaxation, and EEG measurement.
- Review open-source EEG signal-processing projects for implementation ideas, while checking licenses and provenance.
- Create a claims/evidence matrix separating established facts, mixed findings, and speculative claims.
- Define a minimal, safe, repeatable experiment.

### Stage B — Shared-core assessment

- Map PackScope's current EEG acquisition, models, quality gates, spectral analysis, session, consent, and LSL modules.
- Identify which are reusable without importing packaging or gaze concepts.
- Add or refine contract tests where necessary.
- Avoid broad refactoring until the Hemiscope prototype demonstrates actual needs.

### Stage C — Audio experiment prototype

- Load or generate a small set of versioned test stimuli.
- Record output-device and playback metadata.
- Emit timestamped audio lifecycle and condition markers.
- Capture Muse MU-02 EEG through the existing supported acquisition path.
- Save an immutable session manifest and raw recording.
- Produce an offline timeline visualization with quality and synchronization warnings.

### Stage D — Controlled pilot

- Compare a small number of predeclared audio conditions with appropriate control conditions.
- Validate playback timing and recording quality before interpreting signal features.
- Collect subjective reports separately.
- Review repeatability, missingness, and limitations before expanding the feature set.

### Stage E — Independent application

- Build Hemiscope's own experiment setup, session control, audio timeline, and reporting UI.
- Share only the proven, domain-neutral core.
- Decide on repository and package boundaries based on the working prototype.

## 12. Open decisions

The following remain deliberately unresolved:

- Whether the shared EEG layer should become a standalone package or remain shared source within a repository arrangement.
- Whether Hemiscope initially targets only the Muse MU-02 or supports another multi-channel board from the start.
- Which audio playback library and output-device abstraction to use.
- Whether stimulus generation belongs in the first prototype or whether it should initially use fixed, versioned audio assets.
- Which synchronization accuracy can realistically be measured and guaranteed on each supported platform.
- Which baseline and control conditions are appropriate for the first pilot.
- Whether live feedback is needed at all; offline analysis should be the default until a validated use case requires real-time processing.

## 13. Initial success criteria

The first useful Hemiscope prototype should be able to:

- Run a documented session without requiring PackScope to be installed as an application.
- Present a versioned audio stimulus and record the actual session event timeline.
- Capture EEG with explicit channel and device provenance.
- Preserve raw data and an immutable, reproducible session manifest.
- Identify poor-quality or missing data without silently repairing it.
- Align audio events and EEG windows with measured or clearly qualified timing uncertainty.
- Produce descriptive, baseline-relative analysis without assigning unsupported mental-state labels.
- Export enough metadata for another researcher to understand and reproduce the analysis.

**Guiding principle:** share the measurement infrastructure; keep the experiments, interfaces, and interpretations purpose-built.

## 14. User interface direction

See [PackScope and Hemiscope — UI Design Direction](RESEARCH_WORKBENCH_UI_DESIGN.md) for the shared dark-theme design system, separate research workspaces, interaction rules, scientific presentation guardrails, and prototype acceptance criteria.

## 15. Research-informed priorities (planning refinement)

The [research development roadmap](RESEARCH_DEVELOPMENT_ROADMAP.md) refines the earlier stages: prioritize acquisition audit, clock/event contracts, consent-aware recoverable capture and timing qualification; develop original deterministic audio in parallel using synthetic fixtures. Prefer a small in-process foundation within the current repository initially, retaining independent app entry points; final packaging remains open. Begin with binaural, physical-beat/AM and nonbeat comparisons under neutral codes, explicit stereo routing and matched conditions. Beat-rate ASSR, carrier FFR, ongoing power, sensor connectivity and self-report are distinct endpoints; a four-channel Muse cannot establish hemisphere synchronization or posterior alpha. Initial analysis is offline and open-loop. Later supervised feedback requires a stable single named-channel feature, measured latency/freshness, one bounded audio parameter, non-actuating replay, an adjustment ledger and neutral/paused fallback on quality or writer failures. Connectivity feedback and named-state classifiers remain deferred/excluded. See the roadmap for pilot and stopping gates, interoperability and licensing decisions.
