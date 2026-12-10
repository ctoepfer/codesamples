# SPDX-License-Identifier: Apache-2.0
"""Offline, frame-window analysis with explicit rejection accounting."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from packscope.analysis.attribution import (
    ExposureAoiLedger,
    RoiOverlapPolicy,
    WindowAttribution,
    attribute_metric_windows,
    compute_exposure_aoi_ledger,
)
from packscope.analysis.quality import EegQualityConfig, assess_eeg_quality
from packscope.analysis.spectral import ALPHA, BETA, band_power, frontal_alpha_asymmetry
from packscope.errors import ConfigurationError
from packscope.models import ChannelRole, EegFrame, GazeSample, MetricResult, MetricStatus, MetricWindow
from packscope.reporting.roi import RegionOfInterest


@dataclass(frozen=True, slots=True)
class SessionSummary:
    """Measurements and independent gaze attribution, retaining ROI definitions/versions.

    EEG counts refer to frames (and time samples, not channel values). Gaze counts
    reject invalid, flagged, or uncalibrated observations via ``is_eligible_gaze()``.
    ``gaze_exposure`` provides first-class gaze-only exposure and AOI metrics even when
    no EEG frames are supplied.
    """

    psd_metrics: tuple[MetricWindow, ...]
    faa_metrics: tuple[MetricWindow, ...]
    roi_attributions: tuple[WindowAttribution, ...]
    rois: tuple[RegionOfInterest, ...]
    eeg_frame_count: int
    rejected_eeg_frames: int
    eeg_sample_count: int
    rejected_eeg_samples: int
    gaze_sample_count: int
    rejected_gaze_samples: int
    gaze_exposure: ExposureAoiLedger | None = None
    faa_channels: tuple[str, str] | None = ("F3", "F4")


class SessionRunner:
    """Analyze gaze-only or combined EEG/gaze sessions; never concatenate across EEG gaps."""

    def __init__(
        self,
        quality_config: EegQualityConfig | None = None,
        *,
        faa_channels: tuple[str, str] | None = ("F3", "F4"),
        overlap_policy: RoiOverlapPolicy = RoiOverlapPolicy.AMBIGUOUS,
    ) -> None:
        if faa_channels is not None and (
            len(faa_channels) != 2
            or any(not isinstance(ch, str) or not ch.strip() for ch in faa_channels)
            or faa_channels[0].strip().upper() == faa_channels[1].strip().upper()
        ):
            raise ConfigurationError("faa_channels must be None or a pair of two distinct channel labels.")
        self.quality_config = quality_config or EegQualityConfig()
        self.faa_channels = (
            (faa_channels[0].strip(), faa_channels[1].strip()) if faa_channels is not None else None
        )
        self.overlap_policy = RoiOverlapPolicy(overlap_policy)

    def run(
        self,
        eeg_frames: Iterable[EegFrame] = (),
        gaze_samples: Iterable[GazeSample] = (),
        rois: Sequence[RegionOfInterest] = (),
    ) -> SessionSummary:
        """Return gaze-only exposure metrics plus optional quality-gated EEG and window attribution.

        Gaze-only operation works directly with ``eeg_frames=()``. When both modalities are
        supplied, streams must share a monotonic clock; overlapping EEG frames are rejected.
        """
        psd, faa = [], []
        frames = rejected = sample_count = rejected_samples = 0
        previous_end = None
        for frame in eeg_frames:
            if previous_end is not None and frame.start_time_s <= previous_end:
                raise ConfigurationError("EEG frames must be ordered and non-overlapping.")
            previous_end = frame.end_time_s
            frames += 1
            sample_count += frame.samples.shape[1]
            quality = assess_eeg_quality(frame, self.quality_config)
            rejected += int(not quality.passed)
            rejected_samples += frame.samples.shape[1] if not quality.passed else 0
            roles = frame.channel_roles or (ChannelRole.EEG,) * len(frame.channel_names)
            for channel, role in zip(frame.channel_names, roles, strict=True):
                if role != ChannelRole.EEG:
                    continue
                for band in (ALPHA, BETA):
                    result = (
                        band_power(frame, channel, band)
                        if quality.passed
                        else MetricResult(
                            f"{band.name}_power:{channel}",
                            MetricStatus.FAILED_QUALITY_GATE,
                            None,
                            "EEG quality gate failed: " + ", ".join(quality.flags),
                        )
                    )
                    psd.append(MetricWindow(frame.start_time_s, frame.end_time_s, result, frame.source))
            if self.faa_channels is not None:
                left_ch, right_ch = self.faa_channels
                faa.append(
                    MetricWindow(
                        frame.start_time_s,
                        frame.end_time_s,
                        frontal_alpha_asymmetry(
                            frame,
                            left_channel=left_ch,
                            right_channel=right_ch,
                            quality_config=self.quality_config,
                        ),
                        frame.source,
                    )
                )
        gaze = list(gaze_samples)
        try:
            exposure = compute_exposure_aoi_ledger(
                gaze,
                rois,
                overlap_policy=self.overlap_policy,
                require_calibration=True,
            )
            attributions = attribute_metric_windows(
                faa,
                exposure.fixations,
                rois,
                overlap_policy=self.overlap_policy,
            )
        except ValueError as error:
            raise ConfigurationError(str(error)) from error
        return SessionSummary(
            tuple(psd),
            tuple(faa),
            tuple(attributions),
            tuple(rois),
            frames,
            rejected,
            sample_count,
            rejected_samples,
            exposure.total_gaze_count,
            exposure.rejected_gaze_count,
            gaze_exposure=exposure,
            faa_channels=self.faa_channels,
        )
