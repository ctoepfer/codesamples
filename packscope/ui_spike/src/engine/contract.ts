// SPDX-License-Identifier: Apache-2.0
/**
 * Narrow, transport-independent presentation contract between the React/TS UI
 * and either the synthetic provider or a local Python engine (pywebview / Tauri / HTTP).
 */

export type AppId = "packscope" | "hemiscope";
export type WorkbenchMode = "prepare" | "run" | "review";
export type TimingTier = "tier1_software_block" | "tier2_hardware_verified";
export type QualityState = "passed" | "warning" | "unavailable" | "disconnected";
export type ChannelRole = "eeg" | "aux" | "motion";

export interface ProvenanceMetadata {
  sessionId: string;
  participantCode: string;
  dataOrigin: "synthetic" | "recorded";
  timingTier: TimingTier;
  clockDomain: string;
  clockMappingNote: string;
  deviceModel: string;
  reference: string;
  units: string;
  samplingRateHz: number;
  consentScopes: string[];
  archiveStatus: "recording" | "finalized" | "interrupted";
  segmentFormatNote: string;
}

export interface QualityGapBand {
  startS: number;
  endS: number;
  reason: string;
}

export interface EegChannelSeries {
  name: string;
  role: ChannelRole;
  units: string;
  values: number[];
}

export interface EegTimelineData {
  samplingRateHz: number;
  timestampsS: number[];
  channels: EegChannelSeries[];
  gapBands: QualityGapBand[];
  usableDurationS: number;
  totalDurationS: number;
  imuMotionEvents: number;
}

export interface SpectralProfile {
  freqsHz: number[];
  psdLog10: number[];
  aperiodicFitLog10?: number[];
  bandPowerSummary: Array<{
    band: string;
    rangeHz: string;
    absolutePower: number;
    baselineDeltaPct: number;
  }>;
  exploratoryNote: string;
}

// --- PackScope Domain Contracts ---

export interface PackScopeRoi {
  id: string;
  label: string;
  version: string;
  x: number;
  y: number;
  width: number;
  height: number;
  color: string;
}

export interface GazeFixation {
  index: number;
  startS: number;
  endS: number;
  x: number;
  y: number;
  durationS: number;
}

export interface StimulusVariant {
  id: string;
  label: string;
  subtitle: string;
  kind: "single_label" | "shelf_array";
  accentHex: string;
  bgHex: string;
  titleText: string;
  subText: string;
  notesText: string;
  rois: PackScopeRoi[];
  fixations: GazeFixation[];
  gazePoints: Array<{ t: number; x: number; y: number }>;
  usableGazeFraction: number;
  sensoryRatings: {
    expectedHedonic: number;
    blindHedonic: number;
    informedHedonic: number;
    comprehensionCorrect: boolean;
    choiceSelected: boolean;
  };
}

export interface PackScopeSession {
  studyName: string;
  provenance: ProvenanceMetadata;
  gazeOnlyDefault: boolean;
  calibration: {
    id: string;
    fitPointCount: number;
    heldOutPointCount: number;
    fitMedianErrorNorm: number;
    heldOutMedianErrorNorm: number;
    heldOutP95RadiusNorm: number;
    isHeldOutValidated: boolean;
  };
  variants: StimulusVariant[];
  eeg: EegTimelineData;
  spectral: SpectralProfile;
  researcherNote: string;
}

// --- Hemiscope Domain Contracts ---

export type AudioStimulusKind = "binaural" | "monaural_physical_beat" | "sinusoidal_am" | "nonbeat_control";

export interface HemiscopeStage {
  id: string;
  label: string;
  kind: "baseline" | "exposure" | "recovery";
  durationS: number;
  stimulusKind: AudioStimulusKind;
  leftCarrierHz: number;
  rightCarrierHz: number;
  beatHz: number;
  ambientLayer: "none" | "pink_noise" | "brown_noise";
  narrationLayer: boolean;
  levelDbfs: number;
}

export interface Nof1SessionRow {
  sessionId: string;
  dateLabel: string;
  neutralCode: string;
  trueCondition: string;
  usableEegPct: number;
  alphaBaselineDeltaPct: number;
  calmnessChange: number;
  focusChange: number;
  conditionGuess: string;
}

export interface HemiscopeSession {
  studyName: string;
  provenance: ProvenanceMetadata;
  protocolVersion: string;
  neutralConditionCode: string;
  outputDeviceName: string;
  isBluetooth: boolean;
  stereoVerified: boolean;
  callbackUnderflows: number;
  stages: HemiscopeStage[];
  audioTimestampsS: number[];
  waveformLeft: number[];
  waveformRight: number[];
  eeg: EegTimelineData;
  spectral: SpectralProfile;
  subjectiveReport: {
    calmness: number;
    focus: number;
    pleasantness: number;
    beatDetectable: boolean;
    conditionGuess: string;
    participantNote: string;
  };
  nOf1Series: Nof1SessionRow[];
  researcherNote: string;
}

export interface SessionListItem {
  sessionId: string;
  manifestSessionId: string;
  appName: string;
  status: string;
  timingTier: string;
  createdAtUtc: string;
  segmentCount: number;
  gazeSampleCount: number;
}

export interface EngineInfo {
  transport: "synthetic" | "pywebview" | "http";
  dataMode: "synthetic" | "recorded";
  hardwareConnected: boolean;
  pythonVersion?: string;
  availableSessions?: SessionListItem[];
}

export interface WorkbenchEngine {
  getEngineInfo(): Promise<EngineInfo>;
  listSessions?(appId?: AppId): Promise<SessionListItem[]>;
  loadPackScopeSession(sessionId?: string): Promise<PackScopeSession>;
  loadHemiscopeSession(sessionId?: string): Promise<HemiscopeSession>;
  saveResearcherNote(sessionId: string, note: string): Promise<{ saved: boolean }>;
}
