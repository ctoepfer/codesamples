# SPDX-License-Identifier: Apache-2.0
"""Regression tests for PR 2 (P01/P02): calibration validation, unified gaze eligibility,
consolidated heatmap, explicit ROI overlap policies, gaze-only MVP, and named-channel EEG."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from packscope.analysis.attribution import (
    RoiOverlapPolicy,
    attribute_metric_windows,
    compute_exposure_aoi_ledger,
)
from packscope.analysis.fixations import Fixation, detect_fixations
from packscope.cli import main
from packscope.errors import CalibrationError, ConfigurationError
from packscope.gaze.calibration import AffineGazeCalibration
from packscope.gaze.quality import assess_gaze_quality, is_eligible_gaze
from packscope.models import ChannelRole, EegFrame, GazeSample, MetricResult, MetricStatus, MetricWindow
from packscope.pipeline.runner import SessionRunner
from packscope.reporting.animation import render_gaze_scanpath_animation
from packscope.reporting.heatmap import render_gaze_heatmap
from packscope.reporting.roi import NormalizedRect, RegionOfInterest


# --- P01a: Calibration overdetermination & held-out validation separation ---


def test_p01_calibration_rejects_underdetermined_five_point_four_feature_noise() -> None:
    rng = np.random.default_rng(42)
    noise_features = rng.uniform(0.0, 1.0, size=(5, 4))
    targets = np.array([[0.1, 0.1], [0.9, 0.1], [0.1, 0.9], [0.9, 0.9], [0.5, 0.5]])
    with pytest.raises(CalibrationError, match="overdetermined"):
        AffineGazeCalibration.fit(noise_features, targets)


def test_p01_calibration_separates_fit_residuals_from_held_out_validation() -> None:
    rng = np.random.default_rng(7)
    train_targets = np.array(
        [
            [0.1, 0.1],
            [0.9, 0.1],
            [0.1, 0.9],
            [0.9, 0.9],
            [0.5, 0.5],
            [0.5, 0.1],
            [0.5, 0.9],
            [0.1, 0.5],
            [0.9, 0.5],
        ]
    )
    train_features = train_targets + rng.normal(0.0, 0.005, size=train_targets.shape)
    cal = AffineGazeCalibration.fit(train_features, train_targets, calibration_id="cal-9pt")

    assert cal.fit_residuals.is_held_out is False
    assert cal.held_out_validation is None
    assert cal.is_independently_validated is False
    assert cal.uncertainty_radius_norm is None

    # Validate on separate held-out points with larger realistic error (~0.04 norm).
    val_targets = np.array([[0.3, 0.3], [0.7, 0.3], [0.3, 0.7], [0.7, 0.7]])
    val_features = val_targets + np.array([[0.04, 0.0], [-0.04, 0.0], [0.0, 0.04], [0.0, -0.04]])
    validated = cal.validate(val_features, val_targets)

    assert validated.is_independently_validated is True
    assert validated.held_out_validation is not None
    assert validated.held_out_validation.is_held_out is True
    assert validated.held_out_validation.point_count == 4
    assert len(validated.held_out_validation.per_target_errors_norm) == 4
    assert validated.uncertainty_radius_norm == pytest.approx(
        validated.held_out_validation.percentile_95_error_norm
    )
    assert validated.held_out_validation.median_error_norm > validated.fit_residuals.median_error_norm


# --- P01b: Canonical gaze eligibility & consolidated heatmap ---


def test_p01_consistent_gaze_eligibility_across_all_paths(tmp_path: Path) -> None:
    uncal = [
        GazeSample(i * 0.05, True, 0.5, 0.5, calibration_id=None) for i in range(8)
    ]
    flagged = [
        GazeSample(i * 0.05, True, 0.5, 0.5, calibration_id="cal-1", quality_flags=("blink",)) for i in range(8)
    ]
    for bad in (uncal, flagged):
        assert all(not is_eligible_gaze(s) for s in bad)
        q = assess_gaze_quality(bad)
        assert q.eligible_count == 0 and q.valid_fraction == 0.0
        assert detect_fixations(bad) == []
        with pytest.raises(ValueError, match="No eligible calibrated"):
            render_gaze_heatmap(None, tmp_path / "hm.png", bad)
        anim = render_gaze_scanpath_animation(bad, output_path=str(tmp_path / "anim.gif"))
        assert anim.status == MetricStatus.UNAVAILABLE
        summary = SessionRunner().run([], bad, [])
        assert summary.rejected_gaze_samples == len(bad)

    # Consolidated CLI generate-heatmap accepts optional --stimulus and delegates to reporting.heatmap.
    stim = tmp_path / "label.png"
    Image.new("RGB", (120, 80), (40, 50, 60)).save(stim)
    gaze_path = tmp_path / "gaze.json"
    gaze_path.write_text(
        json.dumps(
            [
                {"timestamp_monotonic_s": 0.0, "valid": True, "x_norm": 0.5, "y_norm": 0.5, "calibration_id": "cal-1"},
                {"timestamp_monotonic_s": 0.1, "valid": True, "x_norm": 0.5, "y_norm": 0.5, "calibration_id": None},
            ]
        )
    )
    out = tmp_path / "cli_hm.png"
    assert main(["generate-heatmap", str(gaze_path), "--stimulus", str(stim), "--output", str(out)]) == 0
    with Image.open(out) as rendered:
        assert rendered.size == (120, 80)


# --- P02: Explicit ROI overlap policies, EEG-independent gaze exposure, and named-channel EEG ---


def test_p02_roi_overlap_policies_eliminate_silent_list_order_bias() -> None:
    roi_a = RegionOfInterest("roi-a", "A", NormalizedRect(0.1, 0.1, 0.5, 0.5), "stim-1", "v1")
    roi_b = RegionOfInterest("roi-b", "B", NormalizedRect(0.3, 0.3, 0.5, 0.5), "stim-1", "v1")
    fix = [Fixation(start_time_s=0.0, end_time_s=1.0, x_norm=0.4, y_norm=0.4, sample_count=20)]
    mw = [MetricWindow(0.0, 2.0, MetricResult("faa", MetricStatus.AVAILABLE, 0.1), "test")]

    # Default AMBIGUOUS policy is invariant to ROI list order!
    ab = attribute_metric_windows(mw, fix, [roi_a, roi_b])[0]
    ba = attribute_metric_windows(mw, fix, [roi_b, roi_a])[0]
    assert ab.roi_dwell_s == {} and ba.roi_dwell_s == {}
    assert ab.ambiguous_dwell_s == pytest.approx(1.0)
    assert ba.ambiguous_dwell_s == pytest.approx(1.0)
    assert ab.ambiguous_roi_dwell_s == {("roi-a", "roi-b"): pytest.approx(1.0)}
    assert ba.ambiguous_roi_dwell_s == {("roi-a", "roi-b"): pytest.approx(1.0)}
    assert ab.total_dwell_s == pytest.approx(1.0)

    # ERROR policy rejects overlapping ROI geometry immediately.
    with pytest.raises(ValueError, match="Overlapping ROIs"):
        attribute_metric_windows(mw, fix, [roi_a, roi_b], overlap_policy=RoiOverlapPolicy.ERROR)

    # Explicit FIRST_DECLARED preserves opt-in list-order precedence.
    first = attribute_metric_windows(mw, fix, [roi_b, roi_a], overlap_policy=RoiOverlapPolicy.FIRST_DECLARED)[0]
    assert first.roi_dwell_s == {"roi-b": pytest.approx(1.0)}
    assert first.ambiguous_dwell_s == 0.0


def test_p02_first_class_gaze_only_exposure_ledger_and_censoring() -> None:
    rois = [
        RegionOfInterest("brand", "Brand", NormalizedRect(0.0, 0.0, 0.5, 1.0), "can-1", "v1"),
        RegionOfInterest("abv", "ABV", NormalizedRect(0.5, 0.0, 0.5, 1.0), "can-1", "v1"),
    ]
    # Clean gaze on 'brand' from 0.20s to 0.70s; never fixates 'abv'.
    gaze = [
        GazeSample(t / 20.0, True, 0.25, 0.5, calibration_id="cal-1") for t in range(4, 15)
    ]
    summary = SessionRunner().run(eeg_frames=[], gaze_samples=gaze, rois=rois)

    assert summary.eeg_frame_count == 0
    assert summary.faa_metrics == ()
    assert summary.gaze_exposure is not None
    ledger = summary.gaze_exposure
    assert ledger.eligible_gaze_count == len(gaze)
    assert ledger.usable_gaze_fraction == pytest.approx(1.0)

    brand = ledger.roi_metrics["brand"]
    abv = ledger.roi_metrics["abv"]
    assert brand.fixated is True
    assert brand.dwell_s == pytest.approx(0.5)
    assert brand.first_fixation_latency_s == pytest.approx(0.0)
    assert brand.first_fixation_censored is False
    assert brand.first_fixation_uncertain is False

    # Never-fixated AOI is censored (latency=None, never 0.0!).
    assert abv.fixated is False
    assert abv.dwell_s == 0.0
    assert abv.first_fixation_latency_s is None
    assert abv.first_fixation_censored is True

    # Dropout before first fixation marks first_fixation_uncertain=True.
    gaze_with_dropout = [GazeSample(0.0, False, calibration_id="cal-1"), *gaze]
    ledger_drop = compute_exposure_aoi_ledger(gaze_with_dropout, rois, exposure_start_s=0.0, exposure_end_s=1.0)
    assert ledger_drop.roi_metrics["brand"].first_fixation_uncertain is True
    assert ledger_drop.roi_metrics["brand"].first_fixation_latency_s == pytest.approx(0.2)


def test_p02_session_runner_supports_explicit_muse_af7_af8_and_optional_faa() -> None:
    fs = 256.0
    n = int(4 * fs)
    t = np.arange(n, dtype=np.float64) / fs
    muse_frame = EegFrame(
        samples=np.vstack(
            [
                10.0 * np.sin(2 * np.pi * 10 * t),  # TP9
                10.0 * np.sin(2 * np.pi * 10 * t),  # AF7
                20.0 * np.sin(2 * np.pi * 10 * t),  # AF8 (2x amp -> ln(4))
                10.0 * np.sin(2 * np.pi * 10 * t),  # TP10
                np.zeros(n),  # Right AUX
            ]
        ),
        timestamps_monotonic_s=t,
        channel_names=("TP9", "AF7", "AF8", "TP10", "Right AUX"),
        sampling_rate_hz=fs,
        source="lsl",
        device_id="muse-mu02",
        channel_roles=(ChannelRole.EEG, ChannelRole.EEG, ChannelRole.EEG, ChannelRole.EEG, ChannelRole.AUX),
        units="uV",
    )
    gaze = [GazeSample(i * 0.05, True, 0.25, 0.5, calibration_id="cal-1") for i in range(40)]
    roi = RegionOfInterest("logo", "Logo", NormalizedRect(0.0, 0.0, 0.5, 1.0), "can-1", "v1")

    # Explicit AF7/AF8 runner succeeds on Muse and skips AUX channel in PSD metrics.
    muse_summary = SessionRunner(faa_channels=("AF7", "AF8")).run([muse_frame], gaze, [roi])
    assert muse_summary.faa_channels == ("AF7", "AF8")
    assert len(muse_summary.psd_metrics) == 8  # 4 EEG channels x (alpha, beta), excluding Right AUX
    assert muse_summary.faa_metrics[0].result.status == MetricStatus.AVAILABLE
    assert muse_summary.faa_metrics[0].result.details["left_channel"] == "AF7"
    assert muse_summary.faa_metrics[0].result.details["right_channel"] == "AF8"
    assert muse_summary.faa_metrics[0].result.value == pytest.approx(np.log(4.0), abs=0.05)

    # faa_channels=None runs PSD + gaze-only exposure without requiring FAA windows.
    psd_only = SessionRunner(faa_channels=None).run([muse_frame], gaze, [roi])
    assert psd_only.faa_metrics == ()
    assert len(psd_only.psd_metrics) == 8
    assert psd_only.gaze_exposure is not None
    assert psd_only.gaze_exposure.roi_metrics["logo"].fixated is True

    with pytest.raises(ConfigurationError, match="distinct"):
        SessionRunner(faa_channels=("AF7", "af7"))
