// SPDX-License-Identifier: Apache-2.0
import React, { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import type { SpectralProfile } from "../engine/contract";

interface SpectralPlotProps {
  spectral: SpectralProfile;
  showAperiodicFit?: boolean;
  height?: number;
}

export const SpectralPlot: React.FC<SpectralPlotProps> = ({
  spectral,
  showAperiodicFit = false,
  height = 140,
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const width = Math.max(260, host.clientWidth || 420);

    const includeFit = Boolean(showAperiodicFit && spectral.aperiodicFitLog10);
    const data: uPlot.AlignedData = includeFit
      ? [spectral.freqsHz, spectral.psdLog10, spectral.aperiodicFitLog10!]
      : [spectral.freqsHz, spectral.psdLog10];

    const series: uPlot.Series[] = [
      { label: "Freq (Hz)" },
      { label: "Log10 PSD (uV^2/Hz)", stroke: "#38bdf8", width: 1.8 },
      ...(includeFit
        ? [{ label: "1/f Aperiodic Fit (exploratory)", stroke: "#fbbf24", dash: [5, 4], width: 1.4 }]
        : []),
    ];

    const plot = new uPlot(
      {
        width,
        height,
        legend: { show: false },
        scales: { x: { time: false } },
        axes: [
          {
            stroke: "#a5b4c4",
            grid: { stroke: "rgba(165,180,196,0.12)" },
            values: (_u, vals) => vals.map((v) => `${v}Hz`),
          },
          {
            stroke: "#a5b4c4",
            size: 38,
            grid: { stroke: "rgba(165,180,196,0.10)" },
          },
        ],
        series,
      },
      data,
      host,
    );

    const ro = new ResizeObserver(() => {
      if (host) plot.setSize({ width: Math.max(240, host.clientWidth), height });
    });
    ro.observe(host);

    return () => {
      ro.disconnect();
      plot.destroy();
    };
  }, [spectral, showAperiodicFit, height]);

  return (
    <div>
      <div ref={hostRef} aria-label="Power spectral density plot" />
      <div style={{ fontSize: 11, color: "var(--color-muted)", marginTop: 4 }}>{spectral.exploratoryNote}</div>
    </div>
  );
};
