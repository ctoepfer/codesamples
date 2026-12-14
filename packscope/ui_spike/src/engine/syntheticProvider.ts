// SPDX-License-Identifier: Apache-2.0
/**
 * Deterministic synthetic data provider implementing WorkbenchEngine.
 * Uses realistic Muse MU-02 (TP9/AF7/AF8/TP10 @ 256 Hz) channel layouts and
 * explicitly marks every session as synthetic Tier 1 data.
 */

import type {
  EegTimelineData,
  EngineInfo,
  GazeFixation,
  HemiscopeSession,
  PackScopeSession,
  SpectralProfile,
  WorkbenchEngine,
} from "./contract";

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function buildMuseEeg(durationS: number, seed: number, alphaBoostStartS: number): EegTimelineData {
  const rng = mulberry32(seed);
  // Full native 256 Hz Muse MU-02 sampling rate for high-resolution uPlot rendering.
  const fs = 256;
  const n = Math.floor(durationS * fs);
  const timestampsS = new Array<number>(n);
  const tp9 = new Array<number>(n);
  const af7 = new Array<number>(n);
  const af8 = new Array<number>(n);
  const tp10 = new Array<number>(n);

  const gapBands = [
    { startS: Math.round(durationS * 0.28), endS: Math.round(durationS * 0.34), reason: "blink_or_motion_artifact" },
    { startS: Math.round(durationS * 0.72), endS: Math.round(durationS * 0.76), reason: "temporal_emg_burst" },
  ];

  for (let i = 0; i < n; i++) {
    const t = i / fs;
    timestampsS[i] = t;
    const inBoost = t >= alphaBoostStartS ? 1.25 : 1.0;
    const inGap = gapBands.some((g) => t >= g.startS && t <= g.endS);
    const artifact = inGap ? 34 * Math.sin(2 * Math.PI * 2.5 * t) + 12 * Math.sin(2 * Math.PI * 33 * t) : 0;
    const noise = () => (rng() - 0.5) * 6;
    tp9[i] = 13 * inBoost * Math.sin(2 * Math.PI * 9.8 * t) + 4.5 * Math.sin(2 * Math.PI * 19 * t) + artifact * 0.55 + noise();
    af7[i] = 10 * inBoost * Math.sin(2 * Math.PI * 10.1 * t + 0.4) + 5 * Math.sin(2 * Math.PI * 6 * t) + artifact * 0.85 + noise();
    af8[i] = 12 * inBoost * Math.sin(2 * Math.PI * 10.1 * t + 0.7) + 5 * Math.sin(2 * Math.PI * 6 * t) + artifact * 0.85 + noise();
    tp10[i] = 14 * inBoost * Math.sin(2 * Math.PI * 9.9 * t + 0.2) + 4.5 * Math.sin(2 * Math.PI * 21 * t) + artifact * 0.7 + noise();
  }

  const gapDuration = gapBands.reduce((acc, g) => acc + (g.endS - g.startS), 0);
  return {
    samplingRateHz: 256,
    timestampsS,
    channels: [
      { name: "TP9", role: "eeg", units: "uV", values: tp9 },
      { name: "AF7", role: "eeg", units: "uV", values: af7 },
      { name: "AF8", role: "eeg", units: "uV", values: af8 },
      { name: "TP10", role: "eeg", units: "uV", values: tp10 },
    ],
    gapBands,
    usableDurationS: Math.max(0, durationS - gapDuration),
    totalDurationS: durationS,
    imuMotionEvents: 2,
  };
}

function buildSpectralProfile(includeAperiodic: boolean): SpectralProfile {
  const freqsHz: number[] = [];
  const psdLog10: number[] = [];
  const aperiodicFitLog10: number[] = [];
  for (let f = 1; f <= 45; f += 0.25) {
    freqsHz.push(f);
    const aperiodic = 1.8 - 1.05 * Math.log10(f);
    const alphaPeak = 0.55 * Math.exp(-0.5 * ((f - 10.2) / 1.1) ** 2);
    const thetaBump = 0.18 * Math.exp(-0.5 * ((f - 6.0) / 1.0) ** 2);
    const betaBump = 0.12 * Math.exp(-0.5 * ((f - 19.5) / 2.8) ** 2);
    aperiodicFitLog10.push(aperiodic);
    psdLog10.push(aperiodic + alphaPeak + thetaBump + betaBump);
  }
  return {
    freqsHz,
    psdLog10,
    aperiodicFitLog10: includeAperiodic ? aperiodicFitLog10 : undefined,
    bandPowerSummary: [
      { band: "Delta", rangeHz: "1–4 Hz", absolutePower: 14.2, baselineDeltaPct: 1.4 },
      { band: "Theta", rangeHz: "4–7 Hz", absolutePower: 8.6, baselineDeltaPct: 6.2 },
      { band: "Alpha", rangeHz: "8–12 Hz", absolutePower: 18.9, baselineDeltaPct: 14.5 },
      { band: "Beta", rangeHz: "13–30 Hz", absolutePower: 5.4, baselineDeltaPct: -3.1 },
    ],
    exploratoryNote: includeAperiodic
      ? "Exploratory offline specparam/FOOOF 1/f aperiodic vs. periodic preview (synthetic fixture; not a validated state metric)."
      : "Per-channel Welch PSD over quality-accepted EEG windows only (synthetic fixture).",
  };
}

function buildGazeStream(
  targets: Array<{ x: number; y: number; startS: number; endS: number }>,
  seed: number,
): { fixations: GazeFixation[]; gazePoints: Array<{ t: number; x: number; y: number }> } {
  const rng = mulberry32(seed);
  const fixations: GazeFixation[] = targets.map((tgt, idx) => ({
    index: idx + 1,
    startS: tgt.startS,
    endS: tgt.endS,
    x: tgt.x,
    y: tgt.y,
    durationS: +(tgt.endS - tgt.startS).toFixed(2),
  }));
  const gazePoints: Array<{ t: number; x: number; y: number }> = [];
  for (const tgt of targets) {
    const steps = Math.max(4, Math.round((tgt.endS - tgt.startS) * 15));
    for (let i = 0; i < steps; i++) {
      const t = tgt.startS + ((tgt.endS - tgt.startS) * i) / steps;
      gazePoints.push({
        t,
        x: Math.max(0.02, Math.min(0.98, tgt.x + (rng() - 0.5) * 0.045)),
        y: Math.max(0.02, Math.min(0.98, tgt.y + (rng() - 0.5) * 0.045)),
      });
    }
  }
  return { fixations, gazePoints };
}

export class SyntheticWorkbenchEngine implements WorkbenchEngine {
  private readonly notes = new Map<string, string>();

  async getEngineInfo(): Promise<EngineInfo> {
    return { transport: "synthetic", dataMode: "synthetic", hardwareConnected: false };
  }

  async loadPackScopeSession(): Promise<PackScopeSession> {
    const varA = buildGazeStream(
      [
        { x: 0.50, y: 0.28, startS: 0.4, endS: 3.1 },
        { x: 0.51, y: 0.52, startS: 3.3, endS: 6.2 },
        { x: 0.49, y: 0.72, startS: 6.5, endS: 8.6 },
        { x: 0.48, y: 0.30, startS: 9.0, endS: 11.4 },
        { x: 0.52, y: 0.54, startS: 11.8, endS: 14.5 },
      ],
      101,
    );
    const varB = buildGazeStream(
      [
        { x: 0.50, y: 0.24, startS: 0.3, endS: 2.6 },
        { x: 0.50, y: 0.49, startS: 2.8, endS: 6.8 },
        { x: 0.48, y: 0.73, startS: 7.2, endS: 10.6 },
        { x: 0.52, y: 0.72, startS: 11.0, endS: 13.8 },
      ],
      202,
    );
    const shelf = buildGazeStream(
      [
        { x: 0.22, y: 0.46, startS: 0.3, endS: 2.5 },
        { x: 0.50, y: 0.44, startS: 2.8, endS: 7.4 },
        { x: 0.78, y: 0.48, startS: 7.8, endS: 10.1 },
        { x: 0.51, y: 0.47, startS: 10.5, endS: 14.2 },
      ],
      303,
    );

    const sessionId = "PS-SYNTH-2026-003";
    return {
      studyName: "Craft Pilsner Label & Shelf Comparison (Synthetic)",
      gazeOnlyDefault: true,
      provenance: {
        sessionId,
        participantCode: "P018",
        dataOrigin: "synthetic",
        timingTier: "tier1_software_block",
        clockDomain: "python_monotonic_simulated",
        clockMappingNote: "Simulated host monotonic clock; no Tier 2 photodiode verification.",
        deviceModel: "Webcam + Optional Muse MU-02 (Simulated)",
        reference: "Fpz (Muse MU-02 fixed montage)",
        units: "uV",
        samplingRateHz: 256,
        consentScopes: ["gaze_coordinates", "derived_metrics", "sensory_ratings"],
        archiveStatus: "finalized",
        segmentFormatNote: "Open evaluation: .npy vs. raw .f64 chunked segments + events.jsonl",
      },
      calibration: {
        id: "cal-9pt-4val-synth",
        fitPointCount: 9,
        heldOutPointCount: 4,
        fitMedianErrorNorm: 0.014,
        heldOutMedianErrorNorm: 0.029,
        heldOutP95RadiusNorm: 0.042,
        isHeldOutValidated: true,
      },
      variants: [
        {
          id: "var-a",
          label: "Variant A (Control)",
          subtitle: "Classic label, current layout",
          kind: "single_label",
          accentHex: "#1d4e3e",
          bgHex: "#d5c6a1",
          titleText: "RIVERDALE BREWING CO.",
          subText: "Pilsner",
          notesText: "Crisp · Refreshing · Smooth · 4.8% ABV",
          rois: [
            { id: "roi-logo", label: "Brand / Logo", version: "v1", x: 0.28, y: 0.16, width: 0.44, height: 0.24, color: "#38BDF8" },
            { id: "roi-name", label: "Style Name", version: "v1", x: 0.28, y: 0.43, width: 0.44, height: 0.20, color: "#C084FC" },
            { id: "roi-notes", label: "Tasting Notes", version: "v1", x: 0.26, y: 0.66, width: 0.48, height: 0.14, color: "#34D399" },
          ],
          fixations: varA.fixations,
          gazePoints: varA.gazePoints,
          usableGazeFraction: 0.93,
          sensoryRatings: {
            expectedHedonic: 6,
            blindHedonic: 7,
            informedHedonic: 7,
            comprehensionCorrect: true,
            choiceSelected: false,
          },
        },
        {
          id: "var-b",
          label: "Variant B (Test)",
          subtitle: "Bolder typography, elevated tasting notes",
          kind: "single_label",
          accentHex: "#1e3a5f",
          bgHex: "#e6dcc3",
          titleText: "RIVERDALE BREWING",
          subText: "CRISP PILSNER",
          notesText: "Saaz Hops · Dry Finish · 4.8% ABV",
          rois: [
            { id: "roi-logo", label: "Brand / Logo", version: "v2", x: 0.26, y: 0.14, width: 0.48, height: 0.22, color: "#38BDF8" },
            { id: "roi-name", label: "Style Name", version: "v2", x: 0.26, y: 0.39, width: 0.48, height: 0.22, color: "#C084FC" },
            { id: "roi-notes", label: "Tasting Notes", version: "v2", x: 0.24, y: 0.65, width: 0.52, height: 0.16, color: "#34D399" },
          ],
          fixations: varB.fixations,
          gazePoints: varB.gazePoints,
          usableGazeFraction: 0.95,
          sensoryRatings: {
            expectedHedonic: 7,
            blindHedonic: 7,
            informedHedonic: 8,
            comprehensionCorrect: true,
            choiceSelected: true,
          },
        },
        {
          id: "shelf-abc",
          label: "3-Can Shelf Array",
          subtitle: "Macro-AOI shelf search (webcam-resilient)",
          kind: "shelf_array",
          accentHex: "#1e293b",
          bgHex: "#1e293b",
          titleText: "Virtual Cooler Shelf — Find 'Crisp Pilsner'",
          subText: "Can A (Control) | Can B (Test) | Can C (Competitor)",
          notesText: "Macro-AOI separation exceeds validated 0.042 error radius",
          rois: [
            { id: "can-a", label: "Can A (Control)", version: "v1", x: 0.09, y: 0.18, width: 0.25, height: 0.66, color: "#38BDF8" },
            { id: "can-b", label: "Can B (Test)", version: "v1", x: 0.375, y: 0.18, width: 0.25, height: 0.66, color: "#34D399" },
            { id: "can-c", label: "Can C (Distractor)", version: "v1", x: 0.66, y: 0.18, width: 0.25, height: 0.66, color: "#C084FC" },
          ],
          fixations: shelf.fixations,
          gazePoints: shelf.gazePoints,
          usableGazeFraction: 0.94,
          sensoryRatings: {
            expectedHedonic: 7,
            blindHedonic: 7,
            informedHedonic: 8,
            comprehensionCorrect: true,
            choiceSelected: true,
          },
        },
      ],
      eeg: buildMuseEeg(15, 77, 6),
      spectral: buildSpectralProfile(false),
      researcherNote:
        this.notes.get(sessionId) ??
        "Synthetic descriptive observation: Variant B showed longer dwell on the tasting-notes ROI; direct comprehension/choice and blind vs. informed sensory ratings remain separate outcomes.",
    };
  }

  async loadHemiscopeSession(): Promise<HemiscopeSession> {
    const durationS = 20; // Compressed 20s preview timeline representing 5m/10m/5m protocol stages.
    const audioN = 2400;
    const audioTimestampsS: number[] = [];
    const waveformLeft: number[] = [];
    const waveformRight: number[] = [];
    for (let i = 0; i < audioN; i++) {
      const t = (i / (audioN - 1)) * durationS;
      audioTimestampsS.push(t);
      const env = t < 5 ? 0.18 : t <= 15 ? 0.85 : 0.22;
      waveformLeft.push(env * Math.sin(2 * Math.PI * 14 * t) * (0.7 + 0.3 * Math.cos(2 * Math.PI * 0.7 * t)));
      waveformRight.push(env * Math.sin(2 * Math.PI * 14.7 * t + 0.5) * (0.7 + 0.3 * Math.cos(2 * Math.PI * 0.7 * t + 0.3)));
    }

    const sessionId = "HS-NOF1-SYNTH-037";
    return {
      studyName: "Auditory Condition Crossover — N-of-1 Series (Synthetic)",
      protocolVersion: "proto-v1.2",
      neutralConditionCode: "C-02",
      outputDeviceName: "Wired USB-C DAC Headphones (Simulated)",
      isBluetooth: false,
      stereoVerified: true,
      callbackUnderflows: 0,
      provenance: {
        sessionId,
        participantCode: "P014",
        dataOrigin: "synthetic",
        timingTier: "tier1_software_block",
        clockDomain: "python_monotonic_simulated",
        clockMappingNote: "Tier 1 block/callback timing only; no Tier 2 acoustic loopback verification.",
        deviceModel: "Muse MU-02 (TP9/AF7/AF8/TP10, dry, 256 Hz — Simulated)",
        reference: "Fpz",
        units: "uV",
        samplingRateHz: 256,
        consentScopes: ["eeg_raw", "derived_metrics", "self_report"],
        archiveStatus: "finalized",
        segmentFormatNote: "Open evaluation: .npy vs. raw .f64 chunked segments + events.jsonl",
      },
      stages: [
        {
          id: "stg-1",
          label: "Baseline (Eyes Closed)",
          kind: "baseline",
          durationS: 5,
          stimulusKind: "nonbeat_control",
          leftCarrierHz: 0,
          rightCarrierHz: 0,
          beatHz: 0,
          ambientLayer: "none",
          narrationLayer: false,
          levelDbfs: -24,
        },
        {
          id: "stg-2",
          label: "Condition C-02 Exposure",
          kind: "exposure",
          durationS: 10,
          stimulusKind: "binaural",
          leftCarrierHz: 400,
          rightCarrierHz: 407,
          beatHz: 7,
          ambientLayer: "pink_noise",
          narrationLayer: false,
          levelDbfs: -22,
        },
        {
          id: "stg-3",
          label: "Recovery",
          kind: "recovery",
          durationS: 5,
          stimulusKind: "nonbeat_control",
          leftCarrierHz: 0,
          rightCarrierHz: 0,
          beatHz: 0,
          ambientLayer: "none",
          narrationLayer: false,
          levelDbfs: -24,
        },
      ],
      audioTimestampsS,
      waveformLeft,
      waveformRight,
      eeg: buildMuseEeg(durationS, 88, 5),
      spectral: buildSpectralProfile(true),
      subjectiveReport: {
        calmness: 7,
        focus: 6,
        pleasantness: 8,
        beatDetectable: true,
        conditionGuess: "Binaural or AM beat",
        participantNote: "Synthetic post-session note: steady low-level tone felt calm; mild mind-wandering late in block.",
      },
      nOf1Series: [
        { sessionId: "S034", dateLabel: "Day 1", neutralCode: "C-01", trueCondition: "Nonbeat Control (400 Hz)", usableEegPct: 91, alphaBaselineDeltaPct: 3.1, calmnessChange: 1.0, focusChange: 0.0, conditionGuess: "Nonbeat" },
        { sessionId: "S035", dateLabel: "Day 2", neutralCode: "C-03", trueCondition: "Monaural Beat (7 Hz)", usableEegPct: 88, alphaBaselineDeltaPct: 8.4, calmnessChange: 1.5, focusChange: 0.5, conditionGuess: "Physical beat" },
        { sessionId: "S036", dateLabel: "Day 3", neutralCode: "C-02", trueCondition: "Binaural Beat (400/407 Hz)", usableEegPct: 92, alphaBaselineDeltaPct: 11.2, calmnessChange: 2.0, focusChange: 1.0, conditionGuess: "Binaural" },
        { sessionId: "S037", dateLabel: "Day 4", neutralCode: "C-02", trueCondition: "Binaural Beat (400/407 Hz)", usableEegPct: 90, alphaBaselineDeltaPct: 14.5, calmnessChange: 2.0, focusChange: 0.5, conditionGuess: "Binaural" },
      ],
      researcherNote:
        this.notes.get(sessionId) ??
        "Synthetic exploratory note: baseline-relative alpha increased during C-02 on Muse MU-02 (TP9/AF7/AF8/TP10); treat as exploratory within-person observation, not hemispheric synchronization.",
    };
  }

  async saveResearcherNote(sessionId: string, note: string): Promise<{ saved: boolean }> {
    this.notes.set(sessionId, note);
    return { saved: true };
  }
}
