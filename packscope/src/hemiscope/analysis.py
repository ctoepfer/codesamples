# SPDX-License-Identifier: Apache-2.0
"""Stage-aligned descriptive and baseline-relative EEG analysis for Hemiscope sessions.

Computes quality-gated spectral summaries grouped by actual observed protocol stages
(baseline, exposure, post_exposure, recovery) from recorded SessionReplayer archives.
Never infers mental states, relaxation depth, or causal auditory effects.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from hemiscope.protocol import StageKind
from packscope.analysis import (
    ALPHA,
    BETA,
    THETA,
    BaselineProfile,
    EegQualityConfig,
    FrequencyBand,
    assess_eeg_quality,
    fit_baseline_profile,
    gated_band_power,
    normalize_against_baseline,
)
from packscope.errors import ConfigurationError
from packscope.io.recording import EventPhase, SessionEvent, SessionReplayer, TimingTier
from packscope.models import ChannelRole, ClockDomain, EegFrame, MetricStatus

EXPLORATORY_NOTICE = (
    "Descriptive exploratory spectral summary aligned to observed session stages; "
    "does not establish a psychological state or causal auditory effect."
)

_HOST_COMPATIBLE_CLOCKS = frozenset(
    {
        ClockDomain.HOST_MONOTONIC.value,
        ClockDomain.BRAINFLOW_WALL_MAPPED.value,
        ClockDomain.HOST_ESTIMATE.value,
        ClockDomain.LSL_MAPPED.value,
    }
)


def _clocks_compatible(eeg_domains: set[str], event_domains: set[str]) -> bool:
    if not eeg_domains or not event_domains:
        return True
    combined = eeg_domains | event_domains
    if len(combined) == 1:
        return True
    return combined.issubset(_HOST_COMPATIBLE_CLOCKS)


@dataclass(frozen=True, slots=True)
class StageInterval:
    """Observed start and end monotonic timestamps for one protocol stage."""

    stage_id: str
    kind: StageKind
    start_time_s: float
    end_time_s: float
    clock_domain: str = ClockDomain.HOST_MONOTONIC

    def __post_init__(self) -> None:
        if not isinstance(self.stage_id, str) or not self.stage_id.strip():
            raise ConfigurationError("StageInterval.stage_id must be a non-empty string.")
        kind = StageKind(self.kind)
        if not np.isfinite(self.start_time_s) or not np.isfinite(self.end_time_s):
            raise ConfigurationError("StageInterval timestamps must be finite.")
        if self.end_time_s <= self.start_time_s:
            raise ConfigurationError("StageInterval end_time_s must be strictly greater than start_time_s.")
        object.__setattr__(self, "kind", kind)


@dataclass(frozen=True, slots=True)
class StageBandSummary:
    """Descriptive spectral summary for one (stage, channel, frequency band) combination."""

    stage_id: str
    stage_kind: StageKind
    channel_name: str
    band_name: str
    window_count: int
    accepted_window_count: int
    rejected_window_count: int
    median_power: float | None
    median_log_power: float | None
    baseline_z_median: float | None
    units: str
    rejection_flags: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage_id": self.stage_id,
            "stage_kind": self.stage_kind.value,
            "channel_name": self.channel_name,
            "band_name": self.band_name,
            "window_count": self.window_count,
            "accepted_window_count": self.accepted_window_count,
            "rejected_window_count": self.rejected_window_count,
            "median_power": self.median_power,
            "median_log_power": self.median_log_power,
            "baseline_z_median": self.baseline_z_median,
            "units": self.units,
            "rejection_flags": list(self.rejection_flags),
        }


@dataclass(frozen=True, slots=True)
class HemiscopeSessionAnalysis:
    """Full stage-aligned exploratory spectral report for one recorded Hemiscope session."""

    session_id: str
    condition_code: str | None
    timing_tier: TimingTier
    stage_intervals: tuple[StageInterval, ...]
    total_eeg_frames: int
    accepted_eeg_frames: int
    rejected_eeg_frames: int
    summaries: tuple[StageBandSummary, ...]
    baseline_profiles_fitted: int
    exploratory_notice: str = EXPLORATORY_NOTICE

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "condition_code": self.condition_code,
            "timing_tier": self.timing_tier.value,
            "stage_intervals": [
                {
                    "stage_id": iv.stage_id,
                    "kind": iv.kind.value,
                    "start_time_s": iv.start_time_s,
                    "end_time_s": iv.end_time_s,
                    "clock_domain": iv.clock_domain,
                }
                for iv in self.stage_intervals
            ],
            "total_eeg_frames": self.total_eeg_frames,
            "accepted_eeg_frames": self.accepted_eeg_frames,
            "rejected_eeg_frames": self.rejected_eeg_frames,
            "summaries": [s.to_dict() for s in self.summaries],
            "baseline_profiles_fitted": self.baseline_profiles_fitted,
            "exploratory_notice": self.exploratory_notice,
        }


def extract_stage_intervals(events: Sequence[SessionEvent]) -> tuple[StageInterval, ...]:
    """Reconstruct actual observed StageIntervals from recorded stage_start / stage_end events."""
    open_stages: dict[str, tuple[StageKind, float, str]] = {}
    intervals: list[StageInterval] = []
    for event in sorted(events, key=lambda e: (e.sequence_number, e.timestamp_s)):
        if event.phase != EventPhase.OBSERVED:
            continue
        if event.event_type == "stage_start":
            stage_id = str(event.payload.get("stage_id", "")).strip()
            stage_kind_raw = event.payload.get("stage_kind")
            if not stage_id or not stage_kind_raw:
                raise ConfigurationError(f"stage_start event {event.event_id} requires stage_id and stage_kind.")
            if stage_id in open_stages:
                raise ConfigurationError(f"Duplicate open stage_start for stage_id '{stage_id}'.")
            open_stages[stage_id] = (StageKind(str(stage_kind_raw)), event.timestamp_s, event.clock_domain)
        elif event.event_type == "stage_end":
            stage_id = str(event.payload.get("stage_id", "")).strip()
            if stage_id not in open_stages:
                raise ConfigurationError(f"stage_end event {event.event_id} has no matching open stage_start.")
            kind, start_s, clock_domain = open_stages.pop(stage_id)
            intervals.append(
                StageInterval(
                    stage_id=stage_id,
                    kind=kind,
                    start_time_s=start_s,
                    end_time_s=event.timestamp_s,
                    clock_domain=clock_domain,
                )
            )
    return tuple(intervals)


def _slice_frame_to_windows(
    frame: EegFrame,
    interval: StageInterval,
    window_s: float,
) -> list[EegFrame]:
    """Slice contiguous sub-windows of an EegFrame strictly contained within a StageInterval."""
    mask = (frame.timestamps_monotonic_s >= interval.start_time_s) & (
        frame.timestamps_monotonic_s <= interval.end_time_s
    )
    indices = np.flatnonzero(mask)
    if indices.size == 0:
        return []
    start_idx = int(indices[0])
    end_idx = int(indices[-1]) + 1
    win_size = max(1, int(round(window_s * frame.sampling_rate_hz)))
    windows: list[EegFrame] = []
    for pos in range(start_idx, end_idx, win_size):
        stop = min(pos + win_size, end_idx)
        if stop - pos < 8:
            continue
        raw_slice = frame.raw_timestamps_s[pos:stop] if frame.raw_timestamps_s is not None else None
        windows.append(
            EegFrame(
                samples=frame.samples[:, pos:stop],
                timestamps_monotonic_s=frame.timestamps_monotonic_s[pos:stop],
                channel_names=frame.channel_names,
                sampling_rate_hz=frame.sampling_rate_hz,
                source=frame.source,
                device_id=frame.device_id,
                quality_flags=frame.quality_flags,
                metadata=frame.metadata,
                channel_roles=frame.channel_roles,
                units=frame.units,
                clock_domain=frame.clock_domain,
                raw_timestamps_s=raw_slice,
                host_received_monotonic_s=frame.host_received_monotonic_s,
            )
        )
    return windows


def analyze_hemiscope_session(
    replayer: SessionReplayer,
    *,
    channels: Sequence[str] | None = None,
    bands: Sequence[FrequencyBand] = (THETA, ALPHA, BETA),
    quality_config: EegQualityConfig | None = None,
    window_s: float = 2.0,
    nperseg: int | None = None,
) -> HemiscopeSessionAnalysis:
    """Compute quality-gated, baseline-relative spectral summaries per observed stage."""
    if isinstance(window_s, bool) or not np.isfinite(window_s) or window_s <= 0.0:
        raise ConfigurationError("window_s must be positive and finite.")
    if not bands:
        raise ConfigurationError("At least one FrequencyBand is required.")

    q_cfg = quality_config or EegQualityConfig(min_duration_s=min(2.0, window_s))
    events = list(replayer.iter_events())
    intervals = extract_stage_intervals(events)
    frames = list(replayer.iter_eeg_frames())

    eeg_domains = {f.clock_domain for f in frames}
    stage_domains = {iv.clock_domain for iv in intervals}
    if not _clocks_compatible(eeg_domains, stage_domains):
        raise ConfigurationError(
            f"Refusing cross-clock stage alignment between EEG clock domain(s) {sorted(eeg_domains)} "
            f"and stage event clock domain(s) {sorted(stage_domains)} without an explicit clock mapping."
        )

    if channels is not None:
        target_channels = tuple(ch.strip() for ch in channels if ch.strip())
    else:
        seen: list[str] = []
        for frame in frames:
            roles = frame.channel_roles or (ChannelRole.EEG,) * len(frame.channel_names)
            for name, role in zip(frame.channel_names, roles, strict=True):
                if role == ChannelRole.EEG and name not in seen:
                    seen.append(name)
        target_channels = tuple(seen)

    total_windows = 0
    accepted_windows = 0
    rejected_windows = 0

    # Collect per-(stage_id, channel, band) power/log-power values and rejections.
    stage_powers: dict[tuple[str, str, str], list[float]] = {}
    stage_log_powers: dict[tuple[str, str, str], list[float]] = {}
    stage_counts: dict[tuple[str, str, str], list[int]] = {}  # [total, accepted, rejected]
    stage_flags: dict[tuple[str, str, str], set[str]] = {}
    stage_units: dict[tuple[str, str, str], str] = {}
    baseline_log_samples: dict[tuple[str, str], list[float]] = {}

    for interval in intervals:
        interval_windows: list[EegFrame] = []
        for frame in frames:
            interval_windows.extend(_slice_frame_to_windows(frame, interval, window_s))

        for win in interval_windows:
            total_windows += 1
            q_report = assess_eeg_quality(win, q_cfg)
            if q_report.passed:
                accepted_windows += 1
            else:
                rejected_windows += 1

            for ch in target_channels:
                for band in bands:
                    key = (interval.stage_id, ch, band.name)
                    counts = stage_counts.setdefault(key, [0, 0, 0])
                    counts[0] += 1
                    stage_units.setdefault(key, win.units)
                    flags_set = stage_flags.setdefault(key, set())

                    if not q_report.passed:
                        counts[2] += 1
                        flags_set.update(q_report.flags)
                        continue

                    res = gated_band_power(win, ch, band, nperseg=nperseg, quality_config=q_cfg)
                    if res.status == MetricStatus.AVAILABLE and res.value is not None:
                        counts[1] += 1
                        log_val = float(res.details["log_power"])
                        stage_powers.setdefault(key, []).append(float(res.value))
                        stage_log_powers.setdefault(key, []).append(log_val)
                        if interval.kind == StageKind.BASELINE:
                            baseline_log_samples.setdefault((ch, band.name), []).append(log_val)
                    else:
                        counts[2] += 1
                        flags_set.add(res.status.value)

    # Fit reusable BaselineProfile per (channel, band) on log-power baseline windows (when >= 3 clean windows exist).
    profiles: dict[tuple[str, str], BaselineProfile] = {}
    for (ch, band_name), log_vals in baseline_log_samples.items():
        fitted = fit_baseline_profile(log_vals, metric_name=f"log_{band_name}_power:{ch}", condition_label="baseline")
        if fitted.status == MetricStatus.AVAILABLE and fitted.value is not None:
            profiles[(ch, band_name)] = fitted.value

    summaries: list[StageBandSummary] = []
    for interval in intervals:
        for ch in target_channels:
            for band in bands:
                key = (interval.stage_id, ch, band.name)
                counts = stage_counts.get(key, [0, 0, 0])
                powers = stage_powers.get(key, [])
                log_powers = stage_log_powers.get(key, [])
                med_power = float(np.median(powers)) if powers else None
                med_log = float(np.median(log_powers)) if log_powers else None

                z_med: float | None = None
                profile = profiles.get((ch, band.name))
                if profile is not None and log_powers:
                    z_vals = []
                    for lp in log_powers:
                        z_res = normalize_against_baseline(lp, profile)
                        if z_res.status == MetricStatus.AVAILABLE and z_res.value is not None:
                            z_vals.append(float(z_res.value))
                    if z_vals:
                        z_med = float(np.median(z_vals))

                summaries.append(
                    StageBandSummary(
                        stage_id=interval.stage_id,
                        stage_kind=interval.kind,
                        channel_name=ch,
                        band_name=band.name,
                        window_count=counts[0],
                        accepted_window_count=counts[1],
                        rejected_window_count=counts[2],
                        median_power=med_power,
                        median_log_power=med_log,
                        baseline_z_median=z_med,
                        units=stage_units.get(key, "unspecified"),
                        rejection_flags=tuple(sorted(stage_flags.get(key, set()))),
                    )
                )

    condition_code = replayer.manifest.app_protocol.get("condition_code")
    return HemiscopeSessionAnalysis(
        session_id=replayer.manifest.session_id,
        condition_code=None if condition_code is None else str(condition_code),
        timing_tier=replayer.timing_tier,
        stage_intervals=intervals,
        total_eeg_frames=total_windows,
        accepted_eeg_frames=accepted_windows,
        rejected_eeg_frames=rejected_windows,
        summaries=tuple(summaries),
        baseline_profiles_fitted=len(profiles),
    )
