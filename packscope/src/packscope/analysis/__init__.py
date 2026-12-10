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
from packscope.analysis.baseline import robust_z_score
from packscope.analysis.fixations import Fixation, detect_fixations
from packscope.analysis.quality import EegQualityConfig, QualityReport, assess_eeg_quality
from packscope.analysis.spectral import (
    ALPHA,
    BETA,
    THETA,
    FrequencyBand,
    band_power,
    beta_to_theta_power_ratio,
    frontal_alpha_asymmetry,
)

__all__ = [
    "ALPHA",
    "BETA",
    "THETA",
    "EegQualityConfig",
    "ExposureAoiLedger",
    "ExposureRoiMetrics",
    "Fixation",
    "FrequencyBand",
    "QualityReport",
    "RoiOverlapPolicy",
    "WindowAttribution",
    "assess_eeg_quality",
    "attribute_metric_windows",
    "band_power",
    "beta_to_theta_power_ratio",
    "compute_exposure_aoi_ledger",
    "frontal_alpha_asymmetry",
    "robust_z_score",
    "detect_fixations",
]
