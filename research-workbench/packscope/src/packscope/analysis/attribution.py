# SPDX-License-Identifier: Apache-2.0
"""Time-windowed linking of transparent EEG metrics to independently detected fixations."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from packscope.analysis.fixations import Fixation, detect_fixations
from packscope.gaze.quality import is_eligible_gaze
from packscope.models import GazeSample, MetricWindow
from packscope.reporting.roi import NormalizedRect, RegionOfInterest


class RoiOverlapPolicy(StrEnum):
    """Explicit handling when a fixation centroid falls inside multiple overlapping ROIs."""

    AMBIGUOUS = "ambiguous"
    ERROR = "error"
    FIRST_DECLARED = "first_declared"


@dataclass(frozen=True, slots=True)
class WindowAttribution:
    """Spatial allocation observed during a metric window, including unassigned/ambiguous dwell."""

    metric_window: MetricWindow
    roi_dwell_s: dict[str, float]
    unassigned_dwell_s: float
    fixation_count: int
    ambiguous_dwell_s: float = 0.0
    ambiguous_roi_dwell_s: Mapping[tuple[str, ...], float] = field(default_factory=dict)
    overlap_policy: RoiOverlapPolicy = RoiOverlapPolicy.AMBIGUOUS

    @property
    def total_dwell_s(self) -> float:
        """Dwell time overlapping the window after validity and fixation rules."""
        return self.unassigned_dwell_s + self.ambiguous_dwell_s + sum(self.roi_dwell_s.values())


@dataclass(frozen=True, slots=True)
class ExposureRoiMetrics:
    """EEG-independent AOI exposure summary for one versioned region of interest."""

    roi_id: str
    roi_version: str
    fixation_count: int
    dwell_s: float
    fixated: bool
    first_fixation_latency_s: float | None
    first_fixation_censored: bool
    first_fixation_uncertain: bool


@dataclass(frozen=True, slots=True)
class ExposureAoiLedger:
    """Complete gaze-only exposure and AOI ledger, independent of EEG windows."""

    exposure_start_s: float | None
    exposure_end_s: float | None
    exposure_duration_s: float
    total_gaze_count: int
    eligible_gaze_count: int
    rejected_gaze_count: int
    usable_gaze_fraction: float
    fixations: tuple[Fixation, ...]
    roi_metrics: Mapping[str, ExposureRoiMetrics]
    unassigned_dwell_s: float
    ambiguous_dwell_s: float
    ambiguous_roi_dwell_s: Mapping[tuple[str, ...], float]
    overlap_policy: RoiOverlapPolicy


def attribute_metric_windows(
    windows: Sequence[MetricWindow],
    fixations: Sequence[Fixation],
    rois: Sequence[RegionOfInterest],
    *,
    overlap_policy: RoiOverlapPolicy = RoiOverlapPolicy.AMBIGUOUS,
) -> list[WindowAttribution]:
    """Join overlapping fixation dwell to metric windows without inferring causality.

    The result says where a calibrated fixation overlapped a quality-gated spectral
    window. It does not show that the package element caused a neural response.
    """
    policy = RoiOverlapPolicy(overlap_policy)
    _validate_rois(rois, overlap_policy=policy)
    results: list[WindowAttribution] = []
    for window in windows:
        roi_dwell = {roi.roi_id: 0.0 for roi in rois}
        ambiguous_map: dict[tuple[str, ...], float] = {}
        unassigned = 0.0
        ambiguous = 0.0
        matched = 0
        for fixation in fixations:
            overlap = _overlap_seconds(
                window.start_time_s, window.end_time_s, fixation.start_time_s, fixation.end_time_s
            )
            if overlap <= 0.0:
                continue
            matched += 1
            containing = [
                candidate for candidate in rois if candidate.bounds.contains(fixation.x_norm, fixation.y_norm)
            ]
            if not containing:
                unassigned += overlap
            elif len(containing) == 1 or policy == RoiOverlapPolicy.FIRST_DECLARED:
                roi_dwell[containing[0].roi_id] += overlap
            elif policy == RoiOverlapPolicy.AMBIGUOUS:
                key = tuple(sorted(candidate.roi_id for candidate in containing))
                ambiguous += overlap
                ambiguous_map[key] = ambiguous_map.get(key, 0.0) + overlap
            else:
                names = ", ".join(sorted(candidate.roi_id for candidate in containing))
                raise ValueError(f"Fixation falls inside overlapping ROIs under ERROR policy: {names}.")
        results.append(
            WindowAttribution(
                metric_window=window,
                roi_dwell_s={key: value for key, value in roi_dwell.items() if value > 0.0},
                unassigned_dwell_s=unassigned,
                fixation_count=matched,
                ambiguous_dwell_s=ambiguous,
                ambiguous_roi_dwell_s=dict(ambiguous_map),
                overlap_policy=policy,
            )
        )
    return results


def compute_exposure_aoi_ledger(
    gaze_samples: Sequence[GazeSample],
    rois: Sequence[RegionOfInterest],
    *,
    exposure_start_s: float | None = None,
    exposure_end_s: float | None = None,
    overlap_policy: RoiOverlapPolicy = RoiOverlapPolicy.AMBIGUOUS,
    max_dispersion_norm: float = 0.05,
    min_duration_s: float = 0.10,
    max_sample_gap_s: float = 0.10,
    require_calibration: bool = True,
) -> ExposureAoiLedger:
    """Compute gaze exposure, fixation dwell, and first-fixation censoring without requiring EEG."""
    policy = RoiOverlapPolicy(overlap_policy)
    _validate_rois(rois, overlap_policy=policy)
    samples = list(gaze_samples)
    if exposure_start_s is not None and exposure_end_s is not None and exposure_end_s < exposure_start_s:
        raise ValueError("exposure_end_s cannot precede exposure_start_s.")

    fixations = detect_fixations(
        samples,
        max_dispersion_norm=max_dispersion_norm,
        min_duration_s=min_duration_s,
        max_sample_gap_s=max_sample_gap_s,
        require_calibration=require_calibration,
    )

    if samples:
        start_s = exposure_start_s if exposure_start_s is not None else samples[0].timestamp_monotonic_s
        end_s = exposure_end_s if exposure_end_s is not None else samples[-1].timestamp_monotonic_s
        if end_s < start_s:
            raise ValueError("exposure_end_s cannot precede exposure_start_s.")
        window_samples = [s for s in samples if start_s <= s.timestamp_monotonic_s <= end_s]
    else:
        start_s = exposure_start_s
        end_s = exposure_end_s
        window_samples = []

    eligible_flags = [is_eligible_gaze(s, require_calibration=require_calibration) for s in window_samples]
    eligible_count = sum(eligible_flags)
    total_count = len(window_samples)
    rejected_count = total_count - eligible_count
    usable_fraction = (eligible_count / total_count) if total_count > 0 else 0.0
    duration_s = (end_s - start_s) if (start_s is not None and end_s is not None) else 0.0

    # Identify earliest timestamp where gaze loss or gap occurs (used for first-fixation uncertainty).
    first_loss_time_s: float | None = None
    for idx, sample in enumerate(window_samples):
        if not eligible_flags[idx]:
            first_loss_time_s = sample.timestamp_monotonic_s
            break
        if idx > 0 and sample.timestamp_monotonic_s - window_samples[idx - 1].timestamp_monotonic_s > max_sample_gap_s:
            first_loss_time_s = window_samples[idx - 1].timestamp_monotonic_s
            break

    roi_dwell: dict[str, float] = {roi.roi_id: 0.0 for roi in rois}
    roi_fix_counts: dict[str, int] = {roi.roi_id: 0 for roi in rois}
    roi_first_onset: dict[str, float | None] = {roi.roi_id: None for roi in rois}
    ambiguous_map: dict[tuple[str, ...], float] = {}
    unassigned = 0.0
    ambiguous = 0.0
    clipped_fixations: list[Fixation] = []

    for fixation in fixations:
        if start_s is not None and end_s is not None:
            overlap = _overlap_seconds(start_s, end_s, fixation.start_time_s, fixation.end_time_s)
            if overlap <= 0.0:
                continue
            clipped_onset = max(start_s, fixation.start_time_s)
        else:
            overlap = fixation.duration_s
            clipped_onset = fixation.start_time_s
        clipped_fixations.append(fixation)
        containing = [roi for roi in rois if roi.bounds.contains(fixation.x_norm, fixation.y_norm)]
        if not containing:
            unassigned += overlap
        elif len(containing) == 1 or policy == RoiOverlapPolicy.FIRST_DECLARED:
            rid = containing[0].roi_id
            roi_dwell[rid] += overlap
            roi_fix_counts[rid] += 1
            if roi_first_onset[rid] is None:
                roi_first_onset[rid] = clipped_onset
        elif policy == RoiOverlapPolicy.AMBIGUOUS:
            key = tuple(sorted(candidate.roi_id for candidate in containing))
            ambiguous += overlap
            ambiguous_map[key] = ambiguous_map.get(key, 0.0) + overlap
        else:
            names = ", ".join(sorted(candidate.roi_id for candidate in containing))
            raise ValueError(f"Fixation falls inside overlapping ROIs under ERROR policy: {names}.")

    roi_metrics: dict[str, ExposureRoiMetrics] = {}
    for roi in rois:
        onset = roi_first_onset[roi.roi_id]
        fixated = onset is not None
        latency = (onset - start_s) if (onset is not None and start_s is not None) else None
        uncertain = (
            (first_loss_time_s is not None and (onset is None or first_loss_time_s <= onset))
            or total_count == 0
        )
        roi_metrics[roi.roi_id] = ExposureRoiMetrics(
            roi_id=roi.roi_id,
            roi_version=roi.version,
            fixation_count=roi_fix_counts[roi.roi_id],
            dwell_s=roi_dwell[roi.roi_id],
            fixated=fixated,
            first_fixation_latency_s=latency,
            first_fixation_censored=not fixated,
            first_fixation_uncertain=uncertain,
        )

    return ExposureAoiLedger(
        exposure_start_s=start_s,
        exposure_end_s=end_s,
        exposure_duration_s=duration_s,
        total_gaze_count=total_count,
        eligible_gaze_count=eligible_count,
        rejected_gaze_count=rejected_count,
        usable_gaze_fraction=usable_fraction,
        fixations=tuple(clipped_fixations),
        roi_metrics=roi_metrics,
        unassigned_dwell_s=unassigned,
        ambiguous_dwell_s=ambiguous,
        ambiguous_roi_dwell_s=dict(ambiguous_map),
        overlap_policy=policy,
    )


def _overlap_seconds(start_a: float, end_a: float, start_b: float, end_b: float) -> float:
    return max(0.0, min(end_a, end_b) - max(start_a, start_b))


def _rects_overlap(a: NormalizedRect, b: NormalizedRect) -> bool:
    return (
        a.x < b.x + b.width
        and b.x < a.x + a.width
        and a.y < b.y + b.height
        and b.y < a.y + a.height
    )


def _validate_rois(
    rois: Sequence[RegionOfInterest],
    *,
    overlap_policy: RoiOverlapPolicy = RoiOverlapPolicy.AMBIGUOUS,
) -> None:
    identifiers = [roi.roi_id for roi in rois]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("ROI identifiers must be unique.")
    if len({roi.stimulus_id for roi in rois}) > 1:
        raise ValueError("A single attribution call must use ROIs from one stimulus.")
    if overlap_policy == RoiOverlapPolicy.ERROR:
        for i, first in enumerate(rois):
            for second in rois[i + 1 :]:
                if _rects_overlap(first.bounds, second.bounds):
                    raise ValueError(
                        f"Overlapping ROIs '{first.roi_id}' and '{second.roi_id}' are disallowed under ERROR policy."
                    )
