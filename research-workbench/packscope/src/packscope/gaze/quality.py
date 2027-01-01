# SPDX-License-Identifier: Apache-2.0
"""Quality summaries for calibrated gaze samples."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from packscope.models import GazeSample


@dataclass(frozen=True, slots=True)
class GazeQualityReport:
    """Descriptive quality statistics, not an accuracy guarantee."""

    sample_count: int
    valid_fraction: float
    dropout_fraction: float
    median_confidence: float | None
    eligible_count: int = 0
    uncalibrated_count: int = 0
    flagged_count: int = 0


def is_eligible_gaze(sample: GazeSample, *, require_calibration: bool = True) -> bool:
    """Canonical gaze eligibility check shared across analysis, pipeline, and reporting.

    A sample is eligible only when ``valid`` is True, coordinates lie in ``[0, 1]``,
    no ``quality_flags`` are attached, and (when ``require_calibration=True``) a
    non-empty ``calibration_id`` is present.
    """
    if not sample.valid or sample.x_norm is None or sample.y_norm is None:
        return False
    if not (0.0 <= sample.x_norm <= 1.0 and 0.0 <= sample.y_norm <= 1.0):
        return False
    if sample.quality_flags:
        return False
    return not (require_calibration and (sample.calibration_id is None or not sample.calibration_id.strip()))


def assess_gaze_quality(
    samples: Sequence[GazeSample],
    *,
    require_calibration: bool = True,
) -> GazeQualityReport:
    """Summarize eligibility and reported confidence without masking dropout or uncalibrated data."""
    if not samples:
        return GazeQualityReport(0, 0.0, 1.0, None, 0, 0, 0)
    eligible = [sample for sample in samples if is_eligible_gaze(sample, require_calibration=require_calibration)]
    uncalibrated = sum(sample.calibration_id is None or not sample.calibration_id.strip() for sample in samples)
    flagged = sum(bool(sample.quality_flags) for sample in samples)
    confidences = [sample.confidence for sample in eligible if sample.confidence is not None]
    valid_fraction = len(eligible) / len(samples)
    return GazeQualityReport(
        sample_count=len(samples),
        valid_fraction=valid_fraction,
        dropout_fraction=1.0 - valid_fraction,
        median_confidence=(float(np.median(confidences)) if confidences else None),
        eligible_count=len(eligible),
        uncalibrated_count=uncalibrated,
        flagged_count=flagged,
    )
