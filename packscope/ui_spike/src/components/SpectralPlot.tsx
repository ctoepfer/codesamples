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
  height = 180,
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    const width = Math.max(280, Math.floor(host.clientWidth || 460));

    const includeFit = Boolean(showAperiodicFit && spectral.aperiodicFitLog10);
    const data: uPlot.AlignedData = includeFit
      ? [spectral.freqsHz, spectral.psdLog10, spectral.aperiodicFitLog10!]
      : [spectral.freqsHz, spectral.psdLog10];

    const series: uPlot.Series[] = [
      { label: "Freq (Hz)" },
      { label: "Log10 PSD (uV^2/Hz)", stroke: "#38bdf8", width: 1.8 },
      ...(includeFit
        ? [{ label: "1/f Aperiodic Fit (exploratory)", stroke: "#fbbf24", dash: [6, 4], width: 1.5 }]
        : []),
    ];

    const plot = new uPlot(
      {
        width,
        height,
        padding: [10, 12, 6, 4],
        legend: { show: false },
        scales: { x: { time: false } },
        axes: [
          {
            stroke: "#a5b4c4",
            size: 28,
            font: "11px Inter, system-ui, sans-serif",
            grid: { stroke: "rgba(165,180,196,0.12)" },
            values: (_u, vals) => vals.map((v) => `${v}Hz`),
          },
          {
            stroke: "#a5b4c4",
            size: 48,
            font: "11px JetBrains Mono, monospace",
            grid: { stroke: "rgba(165,180,196,0.10)" },
          },
        ],
        series,
      },
      data,
      host,
    );

    const ro = new ResizeObserver(() => {
      if (host) {
        const nextW = Math.max(260, Math.floor(host.clientWidth));
        if (nextW > 0) plot.setSize({ width: nextW, height });
      }
    });
    ro.observe(host);

    return () => {
      ro.disconnect();
      plot.destroy();
    };
  }, [spectral, showAperiodicFit, height]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <div ref={hostRef} className="wb-plot-host" style={{ minHeight: height }} aria-label="Power spectral density plot" />
      <div style={{ fontSize: 11, color: "var(--color-muted)" }}>{spectral.exploratoryNote}</div>
    </div>
  );
};
