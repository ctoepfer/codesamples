# SPDX-License-Identifier: Apache-2.0
"""Conservative, transparent quality gates for raw EEG windows."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np

from packscope.models import ChannelRole, EegFrame


@dataclass(frozen=True, slots=True)
class EegQualityConfig:
    """Unit-aware thresholds that callers must set for their device when appropriate."""

    min_duration_s: float = 2.0
    max_flatline_std: float | None = 1e-9
    max_absolute_amplitude: float | None = None
    max_timestamp_gap_factor: float = 2.5
    saturation_amplitude: float | None = None
    max_saturation_fraction: float = 0.01
    line_noise_hz: float = 50.0
    max_line_noise_ratio: float | None = None
    flatline_duration_s: float | None = None
    max_motion_rms: float | None = None
    max_motion_peak: float | None = None

    def __post_init__(self) -> None:
        for name in ("min_duration_s", "max_timestamp_gap_factor", "line_noise_hz"):
            value = getattr(self, name)
            if not np.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite.")
        for name in (
            "max_flatline_std",
            "max_absolute_amplitude",
            "saturation_amplitude",
            "max_line_noise_ratio",
            "flatline_duration_s",
            "max_motion_rms",
            "max_motion_peak",
        ):
            value = getattr(self, name)
            if value is not None and (not np.isfinite(value) or value < 0):
                raise ValueError(f"{name} must be non-negative and finite, or None.")
        if not 0 <= self.max_saturation_fraction <= 1:
            raise ValueError("max_saturation_fraction must be in [0, 1].")
        if self.line_noise_hz not in (50.0, 60.0):
            raise ValueError("line_noise_hz must be 50 or 60.")
        if self.max_line_noise_ratio is not None and self.max_line_noise_ratio > 1:
            raise ValueError("max_line_noise_ratio must be in [0, 1].")


@dataclass(frozen=True, slots=True)
class QualityReport:
    """Result of tests that are deliberately insufficient to prove neural signal origin."""

    passed: bool
    flags: tuple[str, ...]
    duration_s: float
    maximum_absolute_amplitude: float
    per_channel_flags: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


def is_frame_stale(frame: EegFrame, now_monotonic_s: float, max_age_s: float) -> bool:
    """Return True when a frame's receipt (or end) timestamp lags host monotonic time past max_age_s."""
    if (
        isinstance(now_monotonic_s, bool)
        or isinstance(max_age_s, bool)
        or not np.isfinite(now_monotonic_s)
        or not np.isfinite(max_age_s)
        or max_age_s < 0.0
    ):
        raise ValueError("now_monotonic_s must be finite and max_age_s must be non-negative and finite.")
    reference_s = frame.host_received_monotonic_s if frame.host_received_monotonic_s is not None else frame.end_time_s
    return (now_monotonic_s - reference_s) > max_age_s


def assess_eeg_quality(frame: EegFrame, config: EegQualityConfig | None = None) -> QualityReport:
    """Check duration, flatlines, timing gaps, declared flags, motion, and optional amplitude limits."""
    config = config or EegQualityConfig()

    flags = list(frame.quality_flags)
    channel_flags_map: dict[str, list[str]] = {name: [] for name in frame.channel_names}
    duration_s = frame.samples.shape[1] / frame.sampling_rate_hz
    if duration_s < config.min_duration_s:
        flags.append("insufficient_duration")

    eeg_indices = frame.eeg_channel_indices
    if not eeg_indices:
        flags.append("no_eeg_channels")
        maximum_absolute_amplitude = 0.0
    else:
        eeg_samples = frame.samples[list(eeg_indices), :]
        eeg_names = [frame.channel_names[idx] for idx in eeg_indices]
        channel_stds = np.std(eeg_samples, axis=1)
        if config.max_flatline_std is not None:
            for ch_name, std_val in zip(eeg_names, channel_stds, strict=True):
                if std_val <= config.max_flatline_std:
                    flags.append("flatline_channel")
                    channel_flags_map[ch_name].append("flatline_channel")

        ch_peaks = np.max(np.abs(eeg_samples), axis=1)
        maximum_absolute_amplitude = float(np.max(ch_peaks))
        if config.max_absolute_amplitude is not None:
            for ch_name, peak_val in zip(eeg_names, ch_peaks, strict=True):
                if peak_val > config.max_absolute_amplitude:
                    flags.append("amplitude_exceeds_limit")
                    channel_flags_map[ch_name].append("amplitude_exceeds_limit")

        if config.saturation_amplitude is not None:
            fractions = np.mean(np.abs(eeg_samples) >= config.saturation_amplitude, axis=1)
            for ch_name, frac in zip(eeg_names, fractions, strict=True):
                if frac > config.max_saturation_fraction:
                    flags.append("amplitude_saturation")
                    channel_flags_map[ch_name].append("amplitude_saturation")

        if config.flatline_duration_s is not None:
            threshold = config.max_flatline_std or 0.0
            for ch_name, channel in zip(eeg_names, eeg_samples, strict=True):
                run = 0
                for difference in np.abs(np.diff(channel)):
                    run = run + 1 if difference <= threshold else 0
                    if run > 0 and run / frame.sampling_rate_hz >= config.flatline_duration_s:
                        flags.append("flatline_segment")
                        channel_flags_map[ch_name].append("flatline_segment")
                        break

        if config.max_line_noise_ratio is not None:
            if frame.sampling_rate_hz / 2 < config.line_noise_hz + 1 or eeg_samples.shape[1] < 8:
                flags.append("line_noise_unassessable")
            else:
                # Fraction of non-DC periodogram power within +/-1 Hz of mains frequency.
                centered = eeg_samples - np.mean(eeg_samples, axis=1, keepdims=True)
                with np.errstate(over="ignore", invalid="ignore"):
                    power = np.abs(np.fft.rfft(centered * np.hanning(centered.shape[1]), axis=1)) ** 2
                    frequencies = np.fft.rfftfreq(centered.shape[1], 1 / frame.sampling_rate_hz)
                    mask = np.abs(frequencies - config.line_noise_hz) <= 1
                    total = power[:, 1:].sum(axis=1)
                    ratios = np.divide(
                        power[:, mask].sum(axis=1),
                        total,
                        out=np.full_like(total, np.nan),
                        where=total > 0,
                    )
                if not np.any(mask) or not np.all(np.isfinite(ratios)):
                    flags.append("line_noise_unassessable")
                else:
                    for ch_name, ratio in zip(eeg_names, ratios, strict=True):
                        if ratio > config.max_line_noise_ratio:
                            flags.append("line_noise_exceeds_limit")
                            channel_flags_map[ch_name].append("line_noise_exceeds_limit")

    # Optional motion-assisted artifact gating using declared ChannelRole.MOTION rows (e.g., IMU).
    if config.max_motion_rms is not None or config.max_motion_peak is not None:
        assert frame.channel_roles is not None
        motion_indices = [idx for idx, role in enumerate(frame.channel_roles) if role == ChannelRole.MOTION]
        for idx in motion_indices:
            ch_name = frame.channel_names[idx]
            centered_motion = frame.samples[idx] - float(np.mean(frame.samples[idx]))
            motion_rms = float(np.sqrt(np.mean(centered_motion**2)))
            motion_peak = float(np.max(np.abs(centered_motion)))
            rms_exceeded = config.max_motion_rms is not None and motion_rms > config.max_motion_rms
            peak_exceeded = config.max_motion_peak is not None and motion_peak > config.max_motion_peak
            if rms_exceeded or peak_exceeded:
                flags.append("motion_artifact")
                channel_flags_map[ch_name].append("motion_artifact")

    if frame.timestamps_monotonic_s.size > 1:
        expected_interval = 1.0 / frame.sampling_rate_hz
        maximum_gap = expected_interval * config.max_timestamp_gap_factor
        if np.any(np.diff(frame.timestamps_monotonic_s) <= 0):
            flags.append("non_increasing_timestamps")
        if np.any(np.diff(frame.timestamps_monotonic_s) > maximum_gap):
            flags.append("timestamp_gap")

    frozen_channel_flags = {
        ch: tuple(sorted(set(ch_flags))) for ch, ch_flags in channel_flags_map.items() if ch_flags
    }
    return QualityReport(
        passed=not flags,
        flags=tuple(sorted(set(flags))),
        duration_s=duration_s,
        maximum_absolute_amplitude=maximum_absolute_amplitude,
        per_channel_flags=frozen_channel_flags,
    )
