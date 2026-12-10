// SPDX-License-Identifier: Apache-2.0
import React, { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import type { EegTimelineData } from "../engine/contract";

interface EegTracePlotProps {
  eeg: EegTimelineData;
  visibleChannels: string[];
  cursorS: number;
  onSeek?: (t: number) => void;
  height?: number;
}

const CHANNEL_COLORS = ["#38bdf8", "#c084fc", "#34d399", "#fbbf24"];

export const EegTracePlot: React.FC<EegTracePlotProps> = ({
  eeg,
  visibleChannels,
  cursorS,
  onSeek,
  height = 175,
}) => {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const plotRef = useRef<uPlot | null>(null);
  const cursorRef = useRef<number>(cursorS);
  cursorRef.current = cursorS;

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    const selected = eeg.channels.filter((ch) => visibleChannels.includes(ch.name));
    const width = Math.max(320, host.clientWidth || 640);

    // Stack channels cleanly with 70 uV vertical offsets so all traces remain readable simultaneously.
    const spacingUv = 70;
    const data: uPlot.AlignedData = [
      eeg.timestampsS,
      ...selected.map((ch, idx) => {
        const offset = (selected.length - 1 - idx) * spacingUv;
        return ch.values.map((v) => v + offset);
      }),
    ];

    const series: uPlot.Series[] = [
      { label: "Time (s)" },
      ...selected.map((ch, idx) => ({
        label: `${ch.name} (${ch.units})`,
        stroke: CHANNEL_COLORS[idx % CHANNEL_COLORS.length],
        width: 1.35,
      })),
    ];

    const opts: uPlot.Options = {
      width,
      height,
      legend: { show: false },
      cursor: { drag: { x: false, y: false } },
      scales: {
        x: { time: false },
        y: { range: [-45, Math.max(45, (selected.length - 1) * spacingUv + 45)] },
      },
      axes: [
        {
          stroke: "#a5b4c4",
          grid: { stroke: "rgba(165,180,196,0.12)" },
          values: (_u, vals) => vals.map((v) => `${v.toFixed(0)}s`),
        },
        {
          stroke: "#a5b4c4",
          size: 46,
          grid: { stroke: "rgba(165,180,196,0.08)" },
          splits: () => selected.map((_ch, idx) => (selected.length - 1 - idx) * spacingUv),
          values: (_u, splits) =>
            splits.map((sv) => {
              const match = selected.findIndex((_ch, idx) => (selected.length - 1 - idx) * spacingUv === sv);
              return match >= 0 ? selected[match].name : "";
            }),
        },
      ],
      series,
      hooks: {
        draw: [
          (u) => {
            const ctx = u.ctx;
            const { left, top, width: pw, height: ph } = u.bbox;
            ctx.save();
            // Draw quality-dropout / artifact rejection bands.
            for (const gap of eeg.gapBands) {
              const x0 = u.valToPos(gap.startS, "x", true);
              const x1 = u.valToPos(gap.endS, "x", true);
              ctx.fillStyle = "rgba(251, 113, 133, 0.18)";
              ctx.fillRect(x0, top, Math.max(2, x1 - x0), ph);
              ctx.strokeStyle = "rgba(251, 113, 133, 0.65)";
              ctx.lineWidth = 1;
              ctx.strokeRect(x0, top, Math.max(2, x1 - x0), ph);
            }
            // Draw synchronized playhead line.
            const cx = u.valToPos(cursorRef.current, "x", true);
            if (cx >= left && cx <= left + pw) {
              ctx.strokeStyle = "#38bdf8";
              ctx.lineWidth = 1.8;
              ctx.beginPath();
              ctx.moveTo(cx, top);
              ctx.lineTo(cx, top + ph);
              ctx.stroke();
            }
            ctx.restore();
          },
        ],
      },
    };

    const plot = new uPlot(opts, data, host);
    plotRef.current = plot;

    const handleClick = (ev: MouseEvent) => {
      if (!onSeek) return;
      const rect = plot.over.getBoundingClientRect();
      const xCss = ev.clientX - rect.left;
      const val = plot.posToVal(xCss, "x");
      if (Number.isFinite(val)) {
        onSeek(Math.max(0, Math.min(eeg.totalDurationS, val)));
      }
    };
    plot.over.addEventListener("click", handleClick);

    const ro = new ResizeObserver(() => {
      if (host && plotRef.current) {
        plotRef.current.setSize({ width: Math.max(300, host.clientWidth), height });
      }
    });
    ro.observe(host);

    return () => {
      plot.over.removeEventListener("click", handleClick);
      ro.disconnect();
      plot.destroy();
      plotRef.current = null;
    };
  }, [eeg, visibleChannels, height, onSeek]);

  useEffect(() => {
    plotRef.current?.redraw(false, false);
  }, [cursorS]);

  return (
    <div>
      <div ref={hostRef} aria-label="EEG multi-channel trace plot" />
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--color-muted)", marginTop: 4 }}>
        <span>Shaded rose bands = quality-rejected artifact windows (excluded from PSD)</span>
        <span className="tabular">
          Usable: {eeg.usableDurationS.toFixed(1)}s / {eeg.totalDurationS.toFixed(1)}s · IMU events: {eeg.imuMotionEvents}
        </span>
      </div>
    </div>
  );
};
