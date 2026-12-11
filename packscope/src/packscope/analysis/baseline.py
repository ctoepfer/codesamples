# SPDX-License-Identifier: Apache-2.0
"""Within-session baseline normalization utilities for exploratory comparisons."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from packscope.models import MetricResult, MetricStatus


@dataclass(frozen=True, slots=True)
class BaselineProfile:
    """Within-session robust baseline summary (median and MAD) for one named metric."""

    metric_name: str
    median: float
    mad: float
    sample_count: int
    dropped_nonfinite_count: int
    condition_label: str = "baseline"

    def __post_init__(self) -> None:
        if not isinstance(self.metric_name, str) or not self.metric_name.strip():
            raise ValueError("metric_name must be a non-empty string.")
        if not isinstance(self.condition_label, str) or not self.condition_label.strip():
            raise ValueError("condition_label must be a non-empty string.")
        if not np.isfinite(self.median) or not np.isfinite(self.mad) or self.mad <= 0.0:
            raise ValueError("Baseline median must be finite and mad must be positive and finite.")
        if self.sample_count < 3 or self.dropped_nonfinite_count < 0:
            raise ValueError("BaselineProfile requires sample_count >= 3 and dropped_nonfinite_count >= 0.")


def fit_baseline_profile(
    baseline_values: npt.ArrayLike,
    *,
    metric_name: str,
    condition_label: str = "baseline",
) -> MetricResult[BaselineProfile]:
    """Fit a reusable within-session median/MAD baseline profile from finite observations."""
    if not isinstance(metric_name, str) or not metric_name.strip():
        return MetricResult(
            name="baseline_profile",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="metric_name must be a non-empty string.",
        )
    if not isinstance(condition_label, str) or not condition_label.strip():
        return MetricResult(
            name=f"baseline_profile:{metric_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="condition_label must be a non-empty string.",
        )
    baseline = np.asarray(baseline_values, dtype=np.float64).ravel()
    finite = baseline[np.isfinite(baseline)]
    dropped = int(baseline.size - finite.size)
    if finite.size < 3:
        return MetricResult(
            name=f"baseline_profile:{metric_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="At least three finite baseline values are required.",
            details={"baseline_n": int(finite.size), "dropped_nonfinite_count": dropped},
        )
    median = float(np.median(finite))
    mad = float(np.median(np.abs(finite - median)))
    if not np.isfinite(mad) or mad == 0.0:
        return MetricResult(
            name=f"baseline_profile:{metric_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="Baseline median absolute deviation is zero.",
            details={"baseline_n": int(finite.size), "dropped_nonfinite_count": dropped},
        )
    profile = BaselineProfile(
        metric_name=metric_name.strip(),
        median=median,
        mad=mad,
        sample_count=int(finite.size),
        dropped_nonfinite_count=dropped,
        condition_label=condition_label.strip(),
    )
    return MetricResult(
        name=f"baseline_profile:{profile.metric_name}",
        status=MetricStatus.AVAILABLE,
        value=profile,
        details={
            "metric_name": profile.metric_name,
            "condition_label": profile.condition_label,
            "baseline_n": profile.sample_count,
            "baseline_median": profile.median,
            "baseline_mad": profile.mad,
            "dropped_nonfinite_count": profile.dropped_nonfinite_count,
        },
    )


def normalize_against_baseline(value: float, profile: BaselineProfile) -> MetricResult[float]:
    """Express one finite measurement as a robust z-score relative to a fitted BaselineProfile."""
    if isinstance(value, bool) or not np.isfinite(value):
        return MetricResult(
            name=f"baseline_robust_z_score:{profile.metric_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="A finite numeric value is required for baseline normalization.",
        )
    # 1.4826 scales normal-distribution MAD to a standard-deviation estimate.
    result = float((value - profile.median) / (1.4826 * profile.mad))
    if not np.isfinite(result):
        return MetricResult(
            name=f"baseline_robust_z_score:{profile.metric_name}",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="Normalized value is not finite.",
        )
    return MetricResult(
        name=f"baseline_robust_z_score:{profile.metric_name}",
        status=MetricStatus.AVAILABLE,
        value=result,
        details={
            "metric_name": profile.metric_name,
            "condition_label": profile.condition_label,
            "baseline_n": profile.sample_count,
            "baseline_median": profile.median,
            "baseline_mad": profile.mad,
            "dropped_nonfinite_count": profile.dropped_nonfinite_count,
        },
    )


def robust_z_score(value: float, baseline_values: npt.ArrayLike) -> MetricResult[float]:
    """Compute a median/MAD normalized within-session difference when mathematically valid."""
    baseline = np.asarray(baseline_values, dtype=np.float64).ravel()
    finite = baseline[np.isfinite(baseline)]
    dropped = int(baseline.size - finite.size)
    if isinstance(value, bool) or not np.isfinite(value) or finite.size < 3:
        return MetricResult(
            name="baseline_robust_z_score",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="A finite value and at least three finite baseline values are required.",
            details={"baseline_n": int(finite.size), "dropped_nonfinite_count": dropped},
        )
    median = float(np.median(finite))
    mad = float(np.median(np.abs(finite - median)))
    if mad == 0.0:
        return MetricResult(
            name="baseline_robust_z_score",
            status=MetricStatus.INVALID_INPUT,
            value=None,
            reason="Baseline median absolute deviation is zero.",
            details={"baseline_n": int(finite.size), "dropped_nonfinite_count": dropped},
        )
    # 1.4826 scales normal-distribution MAD to a standard-deviation estimate.
    result = (value - median) / (1.4826 * mad)
    return MetricResult(
        name="baseline_robust_z_score",
        status=MetricStatus.AVAILABLE,
        value=float(result),
        details={
            "baseline_n": int(finite.size),
            "baseline_median": median,
            "baseline_mad": mad,
            "dropped_nonfinite_count": dropped,
        },
    )
