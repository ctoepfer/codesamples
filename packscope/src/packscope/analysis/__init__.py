# SPDX-License-Identifier: Apache-2.0
"""Quality-gated signal processing and multimodal attribution."""

from packscope.analysis.attribution import (
    ExposureAoiLedger,
    ExposureRoiMetrics,
    RoiOverlapPolicy,
    WindowAttribution,
    attribute_metric_windows,
    compute_exposure_aoi_ledger,
)
from packscope.analysis.baseline import (
    BaselineProfile,
    fit_baseline_profile,
    normalize_against_baseline,
    robust_z_score,
)
from packscope.analysis.fixations import Fixation, detect_fixations
from packscope.analysis.quality import EegQualityConfig, QualityReport, assess_eeg_quality, is_frame_stale
from packscope.analysis.spectral import (
    ALPHA,
    BETA,
    DELTA,
    GAMMA,
    THETA,
    FrequencyBand,
    PsdEstimate,
    band_power,
    beta_to_theta_power_ratio,
    compute_psd,
    frontal_alpha_asymmetry,
    gated_band_power,
)

__all__ = [
    "ALPHA",
    "BETA",
    "DELTA",
    "GAMMA",
    "THETA",
    "BaselineProfile",
    "EegQualityConfig",
    "ExposureAoiLedger",
    "ExposureRoiMetrics",
    "Fixation",
    "FrequencyBand",
    "PsdEstimate",
    "QualityReport",
    "RoiOverlapPolicy",
    "WindowAttribution",
    "assess_eeg_quality",
    "attribute_metric_windows",
    "band_power",
    "beta_to_theta_power_ratio",
    "compute_exposure_aoi_ledger",
    "compute_psd",
    "fit_baseline_profile",
    "frontal_alpha_asymmetry",
    "gated_band_power",
    "is_frame_stale",
    "normalize_against_baseline",
    "robust_z_score",
    "detect_fixations",
]
