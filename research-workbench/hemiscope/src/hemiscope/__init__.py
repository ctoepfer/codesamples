# SPDX-License-Identifier: Apache-2.0
"""Hemiscope: deterministic auditory stimulation and blinded N-of-1 EEG research tools.

Hemiscope shares measurement, recording, and consent contracts with PackScope while
maintaining an independent application identity, entry point, and auditory research workflow.
"""

from __future__ import annotations

from hemiscope.analysis import (
    EXPLORATORY_NOTICE,
    HemiscopeSessionAnalysis,
    StageBandSummary,
    StageInterval,
    analyze_hemiscope_session,
    extract_stage_intervals,
)
from hemiscope.playback import (
    AudioBackend,
    BackendRenderResult,
    DryRunAudioBackend,
    PlaybackAudit,
    PlaybackSafetyConfig,
    SafeAudioPlayer,
    SoundDeviceBackend,
)
from hemiscope.protocol import (
    ListeningProtocol,
    Nof1Condition,
    Nof1CrossoverStudy,
    PlannedSession,
    ProtocolDeviation,
    ProtocolStage,
    StageKind,
    SubjectiveReport,
    UnblindedConditionSummary,
    UnblindedSeriesReport,
    start_hemiscope_recording,
)
from hemiscope.synthesis import (
    DEFAULT_SAMPLE_RATE_HZ,
    MAX_SAFE_LEVEL_DBFS,
    AudioLayerSpec,
    PlaybackPreflightRecord,
    StereoStimulusSpec,
    StimulusKind,
    SynthesizedAudio,
    synthesize_stereo,
    write_wav_pcm16,
)

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_SAMPLE_RATE_HZ",
    "EXPLORATORY_NOTICE",
    "MAX_SAFE_LEVEL_DBFS",
    "AudioBackend",
    "AudioLayerSpec",
    "BackendRenderResult",
    "DryRunAudioBackend",
    "HemiscopeSessionAnalysis",
    "ListeningProtocol",
    "Nof1Condition",
    "Nof1CrossoverStudy",
    "PlannedSession",
    "PlaybackAudit",
    "PlaybackPreflightRecord",
    "PlaybackSafetyConfig",
    "ProtocolDeviation",
    "ProtocolStage",
    "SafeAudioPlayer",
    "SoundDeviceBackend",
    "StageBandSummary",
    "StageInterval",
    "StageKind",
    "StereoStimulusSpec",
    "StimulusKind",
    "SubjectiveReport",
    "SynthesizedAudio",
    "UnblindedConditionSummary",
    "UnblindedSeriesReport",
    "__version__",
    "analyze_hemiscope_session",
    "extract_stage_intervals",
    "start_hemiscope_recording",
    "synthesize_stereo",
    "write_wav_pcm16",
]
