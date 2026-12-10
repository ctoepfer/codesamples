# SPDX-License-Identifier: Apache-2.0
"""Local gaze-density heatmap rendering for a labelled packaging stimulus."""

from __future__ import annotations

from collections.abc import Sequence
import os
from pathlib import Path
import tempfile

import numpy as np

from packscope.errors import OptionalDependencyError
from packscope.gaze.quality import is_eligible_gaze
from packscope.models import GazeSample


def render_gaze_heatmap(
    stimulus_path: Path | None,
    output_path: Path,
    samples: Sequence[GazeSample],
    *,
    sigma_px: float = 35.0,
    opacity: float = 0.58,
    canvas_size: tuple[int, int] = (512, 512),
    require_calibration: bool = True,
) -> int:
    """Overlay calibrated, eligible gaze density on an image (or neutral canvas) atomically.

    Uses the canonical ``is_eligible_gaze()`` gate so uncalibrated or quality-flagged
    samples are excluded consistently across CLI and library entry points. Derived EEG
    metrics remain separate and are never represented as causal color overlays.
    """
    if sigma_px <= 0.0 or not 0.0 < opacity <= 1.0:
        raise ValueError("sigma_px must be positive and opacity must be in (0, 1].")
    if len(canvas_size) != 2 or canvas_size[0] <= 0 or canvas_size[1] <= 0:
        raise ValueError("canvas_size must be a pair of positive integers (width, height).")
    try:
        from PIL import Image
    except ImportError as error:
        raise OptionalDependencyError("Pillow", "reporting") from error

    if stimulus_path is not None:
        with Image.open(stimulus_path) as opened:
            base = opened.convert("RGBA")
    else:
        # Neutral charcoal scientific canvas when no stimulus image is supplied.
        base = Image.new("RGBA", canvas_size, (11, 17, 24, 255))
    width, height = base.size
    density = np.zeros((height, width), dtype=np.float64)
    radius = max(1, int(np.ceil(3.0 * sigma_px)))
    axis = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel_1d = np.exp(-0.5 * np.square(axis / sigma_px))
    kernel = np.outer(kernel_1d, kernel_1d)

    plotted = 0
    for sample in samples:
        if not is_eligible_gaze(sample, require_calibration=require_calibration):
            continue
        assert sample.x_norm is not None and sample.y_norm is not None
        x = int(round(sample.x_norm * (width - 1)))
        y = int(round(sample.y_norm * (height - 1)))
        x_start, x_end = max(0, x - radius), min(width, x + radius + 1)
        y_start, y_end = max(0, y - radius), min(height, y + radius + 1)
        kx_start, kx_end = x_start - (x - radius), kernel.shape[1] - ((x + radius + 1) - x_end)
        ky_start, ky_end = y_start - (y - radius), kernel.shape[0] - ((y + radius + 1) - y_end)
        density[y_start:y_end, x_start:x_end] += kernel[ky_start:ky_end, kx_start:kx_end]
        plotted += 1

    if plotted == 0:
        raise ValueError("No eligible calibrated gaze samples are available for heatmap rendering.")
    normalized = density / density.max()
    # Neutral grayscale density overlay (never a rainbow or mental-state color scale).
    shade = (normalized * 255.0).astype(np.uint8)
    alpha = (normalized * 255.0 * opacity).astype(np.uint8)
    rgba = np.dstack((shade, shade, shade, alpha))
    overlay = Image.fromarray(rgba, mode="RGBA")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=output_path.parent, suffix=output_path.suffix or ".png", delete=False
        ) as stream:
            temporary_path = Path(stream.name)
        Image.alpha_composite(base, overlay).save(temporary_path, format="PNG")
        os.replace(temporary_path, output_path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return plotted
