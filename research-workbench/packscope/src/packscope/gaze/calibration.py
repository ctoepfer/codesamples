# SPDX-License-Identifier: Apache-2.0
"""Affine calibration from source features to normalized display-space gaze."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from packscope.errors import CalibrationError
from packscope.models import GazeSample


@dataclass(frozen=True, slots=True)
class CalibrationValidation:
    """Error statistics in the normalized display coordinate system.

    ``is_held_out`` distinguishes in-sample training-fit residuals (``False``) from
    independent held-out validation errors (``True``).
    """

    median_error_norm: float
    percentile_95_error_norm: float
    rms_error_norm: float
    point_count: int
    is_held_out: bool = False
    per_target_errors_norm: tuple[float, ...] = ()


@dataclass(frozen=True, slots=True)
class AffineGazeCalibration:
    """A least-squares affine mapper fit from raw source features to display coordinates."""

    coefficients: npt.NDArray[np.float64]
    calibration_id: str
    fit_residuals: CalibrationValidation
    held_out_validation: CalibrationValidation | None = None

    @property
    def validation(self) -> CalibrationValidation:
        """Return held-out validation when available, otherwise training-fit residuals.

        Check ``is_independently_validated`` or ``fit_residuals`` / ``held_out_validation``
        explicitly so training residuals are never mistaken for held-out accuracy.
        """
        return self.held_out_validation if self.held_out_validation is not None else self.fit_residuals

    @property
    def is_independently_validated(self) -> bool:
        """True only after ``validate()`` has evaluated independent held-out targets."""
        return self.held_out_validation is not None and self.held_out_validation.is_held_out

    @property
    def uncertainty_radius_norm(self) -> float | None:
        """95th-percentile held-out spatial error radius, or None if not independently validated."""
        if not self.is_independently_validated or self.held_out_validation is None:
            return None
        return self.held_out_validation.percentile_95_error_norm

    @classmethod
    def fit(
        cls,
        raw_features: npt.ArrayLike,
        target_coordinates_norm: npt.ArrayLike,
        *,
        calibration_id: str | None = None,
    ) -> AffineGazeCalibration:
        """Fit a calibration using an overdetermined set of non-degenerate target measurements.

        Requires at least ``max(5, n_features + 2)`` paired points so the affine model has
        at least one residual degree of freedom and cannot collapse to zero fit error on
        arbitrary noise. Call ``validate()`` with separate held-out target observations
        before reporting spatial accuracy.
        """
        features = np.asarray(raw_features, dtype=np.float64)
        targets = np.asarray(target_coordinates_norm, dtype=np.float64)
        if features.ndim != 2 or targets.ndim != 2 or targets.shape[1] != 2:
            raise CalibrationError("Features must be (n, k) and targets must be (n, 2).")
        if features.shape[1] == 0:
            raise CalibrationError("Calibration requires at least one feature dimension.")
        min_points = max(5, features.shape[1] + 2)
        if features.shape[0] != targets.shape[0] or features.shape[0] < min_points:
            raise CalibrationError(
                f"Calibration with {features.shape[1]} feature(s) requires at least {min_points} paired "
                f"measurements (received {features.shape[0]}) so the affine model is overdetermined."
            )
        if not np.all(np.isfinite(features)) or not np.all(np.isfinite(targets)):
            raise CalibrationError("Calibration inputs must be finite.")
        if np.any(targets < 0.0) or np.any(targets > 1.0):
            raise CalibrationError("Calibration target coordinates must be in [0, 1].")
        design = np.column_stack((features, np.ones(features.shape[0])))
        if np.linalg.matrix_rank(design) < design.shape[1]:
            raise CalibrationError("Calibration features are degenerate; vary head and eye position.")

        coefficients, _, rank, _ = np.linalg.lstsq(design, targets, rcond=None)
        if rank < design.shape[1]:
            raise CalibrationError("Calibration design matrix is rank deficient.")
        coefficients = np.array(coefficients, dtype=np.float64, copy=True)
        coefficients.setflags(write=False)
        predicted = design @ coefficients
        errors = np.linalg.norm(predicted - targets, axis=1)
        fit_residuals = CalibrationValidation(
            median_error_norm=float(np.median(errors)),
            percentile_95_error_norm=float(np.percentile(errors, 95)),
            rms_error_norm=float(np.sqrt(np.mean(np.square(errors)))),
            point_count=int(features.shape[0]),
            is_held_out=False,
            per_target_errors_norm=tuple(float(e) for e in errors),
        )
        return cls(
            coefficients=coefficients,
            calibration_id=calibration_id or str(uuid.uuid4()),
            fit_residuals=fit_residuals,
            held_out_validation=None,
        )

    def evaluate_held_out(
        self,
        raw_features: npt.ArrayLike,
        target_coordinates_norm: npt.ArrayLike,
    ) -> CalibrationValidation:
        """Compute independent validation error on held-out targets not used during fit()."""
        features = np.asarray(raw_features, dtype=np.float64)
        targets = np.asarray(target_coordinates_norm, dtype=np.float64)
        expected_size = self.coefficients.shape[0] - 1
        if features.ndim != 2 or targets.ndim != 2 or targets.shape[1] != 2:
            raise CalibrationError("Held-out features must be (m, k) and targets must be (m, 2).")
        if features.shape[1] != expected_size:
            raise CalibrationError(
                f"Held-out feature width ({features.shape[1]}) does not match calibration ({expected_size})."
            )
        if features.shape[0] != targets.shape[0] or features.shape[0] < 1:
            raise CalibrationError("Held-out validation requires at least one paired target observation.")
        if not np.all(np.isfinite(features)) or not np.all(np.isfinite(targets)):
            raise CalibrationError("Held-out validation inputs must be finite.")
        if np.any(targets < 0.0) or np.any(targets > 1.0):
            raise CalibrationError("Held-out target coordinates must be in [0, 1].")

        design = np.column_stack((features, np.ones(features.shape[0])))
        predicted = design @ self.coefficients
        errors = np.linalg.norm(predicted - targets, axis=1)
        return CalibrationValidation(
            median_error_norm=float(np.median(errors)),
            percentile_95_error_norm=float(np.percentile(errors, 95)),
            rms_error_norm=float(np.sqrt(np.mean(np.square(errors)))),
            point_count=int(features.shape[0]),
            is_held_out=True,
            per_target_errors_norm=tuple(float(e) for e in errors),
        )

    def validate(
        self,
        raw_features: npt.ArrayLike,
        target_coordinates_norm: npt.ArrayLike,
    ) -> AffineGazeCalibration:
        """Return a copy of this calibration populated with independent held-out validation."""
        held_out = self.evaluate_held_out(raw_features, target_coordinates_norm)
        return AffineGazeCalibration(
            coefficients=self.coefficients,
            calibration_id=self.calibration_id,
            fit_residuals=self.fit_residuals,
            held_out_validation=held_out,
        )

    def map_sample(
        self,
        timestamp_monotonic_s: float,
        raw_features: npt.ArrayLike,
        *,
        source: str,
        confidence: float | None = None,
    ) -> GazeSample:
        """Map one feature vector, marking it invalid rather than clipping off-display results."""
        features = np.asarray(raw_features, dtype=np.float64)
        expected_size = self.coefficients.shape[0] - 1
        if features.ndim != 1 or features.size != expected_size or not np.all(np.isfinite(features)):
            return GazeSample(
                timestamp_monotonic_s=timestamp_monotonic_s,
                valid=False,
                confidence=confidence,
                source=source,
                calibration_id=self.calibration_id,
                quality_flags=("invalid_feature_vector",),
            )
        x_norm, y_norm = np.append(features, 1.0) @ self.coefficients
        if not (0.0 <= x_norm <= 1.0 and 0.0 <= y_norm <= 1.0):
            return GazeSample(
                timestamp_monotonic_s=timestamp_monotonic_s,
                valid=False,
                confidence=confidence,
                source=source,
                calibration_id=self.calibration_id,
                quality_flags=("predicted_off_display",),
            )
        return GazeSample(
            timestamp_monotonic_s=timestamp_monotonic_s,
            valid=True,
            x_norm=float(x_norm),
            y_norm=float(y_norm),
            confidence=confidence,
            source=source,
            calibration_id=self.calibration_id,
        )
