# SPDX-License-Identifier: Apache-2.0
"""PSD-based, quality-gated EEG spectral features with no mental-state assertions."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.integrate import trapezoid
from scipy.signal import welch

from packscope.analysis.quality import EegQualityConfig, assess_eeg_quality
from packscope.models import ChannelRole, EegFrame, MetricReason, MetricResult, MetricStatus


@dataclass(frozen=True, slots=True)
class FrequencyBand:
    """Inclusive lower and upper frequency bounds in Hertz."""

    name: str
    low_hz: float
    high_hz: float

    def __post_init__(self) -> None:
        if not all(math.isfinite(v) for v in (self.low_hz, self.high_hz)) or not 0 < self.low_hz < self.high_hz:
            raise ValueError("Frequency bands require 0 < low_hz < high_hz.")


DELTA = FrequencyBand("delta", 1.0, 4.0)
THETA = FrequencyBand("theta", 4.0, 7.0)
ALPHA = FrequencyBand("alpha", 8.0, 12.0)
BETA = FrequencyBand("beta", 13.0, 30.0)
GAMMA = FrequencyBand("gamma", 30.0, 45.0)


@dataclass(frozen=True, slots=True)
class PsdEstimate:
    """Full Welch PSD estimate over a validated EEG channel window."""

    channel_name: str
    frequencies_hz: tuple[float, ...]
    density_per_hz: tuple[float, ...]
    sampling_rate_hz: float
    nperseg: int
    frequency_resolution_hz: float
    units: str
    usable_duration_s: float


def compute_psd(
    frame: EegFrame,
    channel_name: str,
    *,
    nperseg: int | None = None,
    quality_config: EegQualityConfig | None = None,
    apply_quality_gate: bool = True,
) -> MetricResult[PsdEstimate]:
    """Compute a full Welch PSD estimate for one explicitly named EEG channel."""
    usable_duration_s = float(frame.end_time_s - frame.start_time_s)
    if apply_quality_gate:
        quality = assess_eeg_quality(frame, quality_config)
        usable_duration_s = quality.duration_s
        if not quality.passed:
            return MetricResult(
                name=f"psd:{channel_name}",
                status=MetricStatus.FAILED_QUALITY_GATE,
                value=None,
                reason="EEG quality gate failed: " + ", ".join(quality.flags),
                details={"duration_s": quality.duration_s},
            )
    index = _channel_index(frame, channel_name)
    if index is None:
        return MetricResult(
            name=f"psd:{channel_name}",
            status=MetricStatus.INSUFFICIENT_CHANNELS,
            value=None,
            reason=f"Channel '{channel_name}' is not present in the frame.",
        )
    assert frame.channel_roles is not None
    if frame.channel_roles[index] != ChannelRole.EEG:
        return MetricResult(
            name=f"psd:{channel_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason=f"Channel '{channel_name}' has role '{frame.channel_roles[index].value}', not 'eeg'.",
        )
    if frame.samples.shape[1] < 8:
        return MetricResult(
            name=f"psd:{channel_name}",
            status=MetricStatus.INSUFFICIENT_SAMPLES,
            value=None,
            reason=MetricReason.INSUFFICIENT_PSD_SAMPLES,
        )
    if nperseg is not None and (type(nperseg) is not int or nperseg < 2):
        return MetricResult(
            name=f"psd:{channel_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason=MetricReason.INVALID_PSD_CONFIGURATION,
        )
    segment = min(nperseg or max(2, int(round(frame.sampling_rate_hz))), frame.samples.shape[1])
    frequencies, density = welch(frame.samples[index], fs=frame.sampling_rate_hz, nperseg=segment, detrend="constant")
    if frequencies.size == 0 or not np.all(np.isfinite(frequencies)) or not np.all(np.isfinite(density)):
        return MetricResult(
            name=f"psd:{channel_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason=MetricReason.INVALID_BAND_POWER,
        )
    freq_resolution_hz = float(frame.sampling_rate_hz / segment)
    estimate = PsdEstimate(
        channel_name=channel_name.strip().upper(),
        frequencies_hz=tuple(float(v) for v in frequencies),
        density_per_hz=tuple(float(v) for v in density),
        sampling_rate_hz=float(frame.sampling_rate_hz),
        nperseg=segment,
        frequency_resolution_hz=freq_resolution_hz,
        units=frame.units,
        usable_duration_s=usable_duration_s,
    )
    return MetricResult(
        name=f"psd:{channel_name}",
        status=MetricStatus.AVAILABLE,
        value=estimate,
        details={
            "channel": estimate.channel_name,
            "nperseg": segment,
            "frequency_resolution_hz": freq_resolution_hz,
            "units": frame.units,
            "usable_duration_s": usable_duration_s,
        },
    )


def band_power(
    frame: EegFrame,
    channel_name: str,
    band: FrequencyBand,
    *,
    nperseg: int | None = None,
) -> MetricResult[float]:
    """Estimate ungated integrated PSD within a named EEG channel band.

    This is the low-level numerical primitive; it validates channel role, sample count,
    and frequency bounds without running ``assess_eeg_quality()``. Callers that need
    signal-quality gating should use :func:`gated_band_power`.
    """
    index = _channel_index(frame, channel_name)
    if index is None:
        return MetricResult(
            name=f"{band.name}_power:{channel_name}",
            status=MetricStatus.INSUFFICIENT_CHANNELS,
            value=None,
            reason=f"Channel '{channel_name}' is not present in the frame.",
        )
    assert frame.channel_roles is not None
    if frame.channel_roles[index] != ChannelRole.EEG:
        return MetricResult(
            name=f"{band.name}_power:{channel_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason=f"Channel '{channel_name}' has role '{frame.channel_roles[index].value}', not 'eeg'.",
        )
    if frame.samples.shape[1] < 8:
        return MetricResult(
            name=f"{band.name}_power:{channel_name}",
            status=MetricStatus.INSUFFICIENT_SAMPLES,
            value=None,
            reason=MetricReason.INSUFFICIENT_PSD_SAMPLES,
        )

    if (
        nperseg is not None
        and (type(nperseg) is not int or nperseg < 2)
        or band.high_hz > frame.sampling_rate_hz / 2
    ):
        return MetricResult(
            f"{band.name}_power:{channel_name}",
            MetricStatus.INVALID_INPUT,
            None,
            MetricReason.INVALID_PSD_CONFIGURATION,
        )
    segment = min(nperseg or max(2, int(round(frame.sampling_rate_hz))), frame.samples.shape[1])
    frequencies, density = welch(frame.samples[index], fs=frame.sampling_rate_hz, nperseg=segment, detrend="constant")
    mask = (frequencies >= band.low_hz) & (frequencies <= band.high_hz)
    if not np.any(mask):
        return MetricResult(
            name=f"{band.name}_power:{channel_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason=MetricReason.BAND_NOT_COVERED,
        )
    # PSD is density per Hertz, so integrate rather than average it. Averaging
    # would make the value depend on the number of frequency-grid bins in a
    # named band rather than the band-integrated spectral power.
    power = float(trapezoid(density[mask], frequencies[mask]))
    if not math.isfinite(power) or power <= 0.0:
        return MetricResult(
            name=f"{band.name}_power:{channel_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason=MetricReason.INVALID_BAND_POWER,
        )
    return MetricResult(
        name=f"{band.name}_power:{channel_name}",
        status=MetricStatus.AVAILABLE,
        value=power,
        details={
            "low_hz": band.low_hz,
            "high_hz": band.high_hz,
            "nperseg": segment,
            "frequency_resolution_hz": float(frame.sampling_rate_hz / segment),
            "units": frame.units,
        },
    )


def gated_band_power(
    frame: EegFrame,
    channel_name: str,
    band: FrequencyBand,
    *,
    nperseg: int | None = None,
    quality_config: EegQualityConfig | None = None,
    relative_total_band: FrequencyBand | None = None,
) -> MetricResult[float]:
    """Quality-gated band power reporting absolute, log, and optional relative power."""
    quality = assess_eeg_quality(frame, quality_config)
    if not quality.passed:
        return MetricResult(
            name=f"{band.name}_power:{channel_name}",
            status=MetricStatus.FAILED_QUALITY_GATE,
            value=None,
            reason="EEG quality gate failed: " + ", ".join(quality.flags),
            details={"duration_s": quality.duration_s},
        )
    result = band_power(frame, channel_name, band, nperseg=nperseg)
    if result.status != MetricStatus.AVAILABLE or result.value is None:
        return result
    details: dict[str, float | int | str | bool] = {
        **result.details,
        "log_power": float(math.log(result.value)),
        "usable_duration_s": quality.duration_s,
    }
    if relative_total_band is not None:
        total = band_power(frame, channel_name, relative_total_band, nperseg=nperseg)
        if total.status != MetricStatus.AVAILABLE or total.value is None:
            return MetricResult(
                name=f"{band.name}_power:{channel_name}",
                status=total.status,
                value=None,
                reason=total.reason,
            )
        rel = float(result.value / total.value)
        if not math.isfinite(rel):
            return MetricResult(
                name=f"{band.name}_power:{channel_name}",
                status=MetricStatus.INVALID_INPUT,
                value=None,
                reason=MetricReason.NON_FINITE_RATIO,
            )
        details["relative_power"] = rel
        details["relative_total_low_hz"] = relative_total_band.low_hz
        details["relative_total_high_hz"] = relative_total_band.high_hz
    return MetricResult(
        name=result.name,
        status=MetricStatus.AVAILABLE,
        value=result.value,
        details=details,
    )


def frontal_alpha_asymmetry(
    frame: EegFrame,
    *,
    left_channel: str = "F3",
    right_channel: str = "F4",
    alpha_band: FrequencyBand = ALPHA,
    quality_config: EegQualityConfig | None = None,
    nperseg: int | None = None,
) -> MetricResult[float]:
    """Calculate ln(alpha power right) - ln(alpha power left), or return why unavailable.

    This is a named spectral convention. It is not an emotion, cognition, preference,
    diagnostic, or purchasing-intent measurement.
    """
    quality = assess_eeg_quality(frame, quality_config)
    if not quality.passed:
        return MetricResult(
            name="frontal_alpha_asymmetry",
            status=MetricStatus.FAILED_QUALITY_GATE,
            value=None,
            reason="EEG quality gate failed: " + ", ".join(quality.flags),
            details={"duration_s": quality.duration_s},
        )
    left = band_power(frame, left_channel, alpha_band, nperseg=nperseg)
    right = band_power(frame, right_channel, alpha_band, nperseg=nperseg)
    if left.status != MetricStatus.AVAILABLE or right.status != MetricStatus.AVAILABLE:
        missing = ", ".join(
            result.reason or result.status.value for result in (left, right) if result.status != MetricStatus.AVAILABLE
        )
        return MetricResult(
            name="frontal_alpha_asymmetry",
            status=(
                MetricStatus.INSUFFICIENT_CHANNELS
                if MetricStatus.INSUFFICIENT_CHANNELS in {left.status, right.status}
                else next(r.status for r in (left, right) if r.status != MetricStatus.AVAILABLE)
            ),
            value=None,
            reason=missing,
        )
    assert left.value is not None and right.value is not None
    value = float(math.log(right.value) - math.log(left.value))
    return MetricResult(
        name="frontal_alpha_asymmetry",
        status=MetricStatus.AVAILABLE,
        value=value,
        details={
            "left_channel": left_channel.upper(),
            "right_channel": right_channel.upper(),
            "band_low_hz": alpha_band.low_hz,
            "band_high_hz": alpha_band.high_hz,
            "nperseg": left.details["nperseg"],
            "frequency_resolution_hz": left.details["frequency_resolution_hz"],
            "units": frame.units,
            "usable_duration_s": quality.duration_s,
        },
    )


def beta_to_theta_power_ratio(
    frame: EegFrame,
    channel_name: str,
    *,
    quality_config: EegQualityConfig | None = None,
    nperseg: int | None = None,
) -> MetricResult[float]:
    """Return a transparent beta/theta PSD ratio; do not label it cognitive load."""
    quality = assess_eeg_quality(frame, quality_config)
    if not quality.passed:
        return MetricResult(
            name=f"beta_to_theta_power_ratio:{channel_name}",
            status=MetricStatus.FAILED_QUALITY_GATE,
            value=None,
            reason="EEG quality gate failed: " + ", ".join(quality.flags),
        )
    theta = band_power(frame, channel_name, THETA, nperseg=nperseg)
    beta = band_power(frame, channel_name, BETA, nperseg=nperseg)
    if theta.status != MetricStatus.AVAILABLE or beta.status != MetricStatus.AVAILABLE:
        unavailable = theta if theta.status != MetricStatus.AVAILABLE else beta
        return MetricResult(
            name=f"beta_to_theta_power_ratio:{channel_name}",
            status=unavailable.status,
            value=None,
            reason=unavailable.reason,
        )
    assert theta.value is not None and beta.value is not None
    ratio = float(beta.value / theta.value)
    if not math.isfinite(ratio):
        return MetricResult(
            f"beta_to_theta_power_ratio:{channel_name}",
            MetricStatus.INVALID_INPUT,
            None,
            MetricReason.NON_FINITE_RATIO,
        )
    return MetricResult(
        name=f"beta_to_theta_power_ratio:{channel_name}",
        status=MetricStatus.AVAILABLE,
        value=ratio,
        details={
            "channel": channel_name.upper(),
            "nperseg": theta.details["nperseg"],
            "frequency_resolution_hz": theta.details["frequency_resolution_hz"],
            "units": frame.units,
            "usable_duration_s": quality.duration_s,
        },
    )


def _channel_index(frame: EegFrame, channel_name: str) -> int | None:
    canonical = channel_name.strip().upper()
    matches = [index for index, name in enumerate(frame.channel_names) if name.upper() == canonical]
    if len(matches) != 1:
        return None
    return matches[0]
