// SPDX-License-Identifier: Apache-2.0
import React, { useEffect, useRef, useState } from "react";
import type { HemiscopeStage } from "../../engine/contract";
import { viridisRgb } from "../../theme/colormaps";

interface AudioCanvasProps {
  timestampsS: number[];
  waveformLeft: number[];
  waveformRight: number[];
  stages: HemiscopeStage[];
  cursorS: number;
  onSeek: (t: number) => void;
  showSpectrogram: boolean;
}

const WAVE_HEIGHT = 204;
const SPEC_HEIGHT = 116;
const GUTTER_PX = 82;

export const AudioCanvas: React.FC<AudioCanvasProps> = ({
  timestampsS,
  waveformLeft,
  waveformRight,
  stages,
  cursorS,
  onSeek,
  showSpectrogram,
}) => {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const waveRef = useRef<HTMLCanvasElement | null>(null);
  const specRef = useRef<HTMLCanvasElement | null>(null);
  const [cssWidth, setCssWidth] = useState(760);
  const totalS = stages.reduce((acc, st) => acc + st.durationS, 0) || 20;

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    const sync = () => {
      const next = Math.max(320, Math.floor(wrap.clientWidth));
      if (next > 0) setCssWidth(next);
    };
    sync();
    const ro = new ResizeObserver(sync);
    ro.observe(wrap);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const canvas = waveRef.current;
    if (!canvas) return;
    const dpr = Math.min(3, Math.max(1, window.devicePixelRatio || 1));
    const w = cssWidth;
    const h = WAVE_HEIGHT;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const plotLeft = GUTTER_PX;
    const plotWidth = Math.max(120, w - plotLeft - 8);
    const headerH = 26;
    const laneAreaH = h - headerH - 6;
    const laneH = laneAreaH / 2;

    ctx.fillStyle = "#0b1118";
    ctx.fillRect(0, 0, w, h);

    // Top stage header bar (strictly separated from waveform lanes)
    ctx.fillStyle = "#121b25";
    ctx.fillRect(0, 0, w, headerH);
    ctx.strokeStyle = "#30404f";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, headerH);
    ctx.lineTo(w, headerH);
    ctx.stroke();

    // Left channel-label gutter
    ctx.fillStyle = "#101822";
    ctx.fillRect(0, headerH, plotLeft, h - headerH);
    ctx.strokeStyle = "#30404f";
    ctx.beginPath();
    ctx.moveTo(plotLeft, 0);
    ctx.lineTo(plotLeft, h);
    ctx.stroke();

    // Stage background bands & header labels
    let accS = 0;
    const stageFills: Record<HemiscopeStage["kind"], string> = {
      baseline: "rgba(56, 189, 248, 0.08)",
      exposure: "rgba(52, 211, 153, 0.10)",
      recovery: "rgba(192, 132, 252, 0.08)",
    };
    for (const st of stages) {
      const x0 = plotLeft + (accS / totalS) * plotWidth;
      const sw = (st.durationS / totalS) * plotWidth;
      ctx.fillStyle = stageFills[st.kind];
      ctx.fillRect(x0, headerH, sw, h - headerH);
      ctx.strokeStyle = "#30404f";
      ctx.beginPath();
      ctx.moveTo(x0, 0);
      ctx.lineTo(x0, h);
      ctx.stroke();

      ctx.save();
      ctx.beginPath();
      ctx.rect(x0 + 4, 0, Math.max(0, sw - 8), headerH);
      ctx.clip();
      ctx.fillStyle = "#e5edf5";
      ctx.font = "600 11px Inter, system-ui, sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(st.label, x0 + 6, 17);
      ctx.restore();
      accS += st.durationS;
    }

    // Horizontal divider between Left and Right lanes
    const midY = headerH + laneH;
    ctx.strokeStyle = "#30404f";
    ctx.beginPath();
    ctx.moveTo(0, midY);
    ctx.lineTo(w, midY);
    ctx.stroke();

    const drawLane = (vals: number[], laneTop: number, stroke: string, chTag: string, freqTag: string) => {
      const centerY = laneTop + laneH / 2;
      const ampPx = laneH * 0.36;

      // Zero baseline
      ctx.strokeStyle = "rgba(165, 180, 196, 0.22)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(plotLeft, centerY);
      ctx.lineTo(plotLeft + plotWidth, centerY);
      ctx.stroke();

      // Gutter channel label (never overlaps waveform)
      ctx.fillStyle = stroke;
      ctx.font = "700 12px JetBrains Mono, monospace";
      ctx.textAlign = "left";
      ctx.fillText(chTag, 10, centerY - 3);
      ctx.fillStyle = "#a5b4c4";
      ctx.font = "10.5px JetBrains Mono, monospace";
      ctx.fillText(freqTag, 10, centerY + 13);

      // Clipped high-resolution waveform trace
      ctx.save();
      ctx.beginPath();
      ctx.rect(plotLeft, laneTop + 3, plotWidth, laneH - 6);
      ctx.clip();
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      vals.forEach((v, idx) => {
        const x = plotLeft + (timestampsS[idx] / totalS) * plotWidth;
        const y = centerY - v * ampPx;
        if (idx === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();
      ctx.restore();
    };

    const exposureStage = stages.find((st) => st.kind === "exposure");
    const lHz = exposureStage?.leftCarrierHz ?? 400;
    const rHz = exposureStage?.rightCarrierHz ?? 407;
    drawLane(waveformLeft, headerH, "#38bdf8", "LEFT", `${lHz} Hz`);
    drawLane(waveformRight, midY, "#c084fc", "RIGHT", `${rHz} Hz`);

    // Synchronized playhead
    const cx = plotLeft + (cursorS / totalS) * plotWidth;
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx, headerH);
    ctx.lineTo(cx, h);
    ctx.stroke();
  }, [cssWidth, timestampsS, waveformLeft, waveformRight, stages, cursorS, totalS]);

  useEffect(() => {
    if (!showSpectrogram) return;
    const canvas = specRef.current;
    if (!canvas) return;
    const dpr = Math.min(3, Math.max(1, window.devicePixelRatio || 1));
    const w = cssWidth;
    const h = SPEC_HEIGHT;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const plotLeft = GUTTER_PX;
    const plotWidth = Math.max(120, w - plotLeft - 8);
    ctx.fillStyle = "#0b1118";
    ctx.fillRect(0, 0, w, h);

    // Render native-resolution spectrogram pixels in the plot region.
    const sw = Math.max(120, Math.round(plotWidth));
    const sh = h - 18;
    const off = document.createElement("canvas");
    off.width = sw;
    off.height = sh;
    const octx = off.getContext("2d");
    if (octx) {
      const img = octx.createImageData(sw, sh);
      const baseEnd = stages[0]?.durationS ?? 5;
      const recStart = totalS - (stages[stages.length - 1]?.durationS ?? 5);
      for (let x = 0; x < sw; x++) {
        const t = (x / sw) * totalS;
        const inExposure = t >= baseEnd && t <= recStart;
        for (let y = 0; y < sh; y++) {
          const distCarrier = Math.abs(y / sh - 0.62);
          const carrierEnergy = inExposure
            ? Math.exp(-(distCarrier * distCarrier) / 0.0022)
            : 0.07 * Math.exp(-(distCarrier * distCarrier) / 0.01);
          const pinkNoise = inExposure ? 0.24 * (y / sh) : 0.05 * (y / sh);
          const val = Math.min(1, carrierEnergy + pinkNoise);
          const [r, g, b] = viridisRgb(val);
          const idx = (y * sw + x) * 4;
          img.data[idx] = r;
          img.data[idx + 1] = g;
          img.data[idx + 2] = b;
          img.data[idx + 3] = 255;
        }
      }
      octx.putImageData(img, 0, 0);
      ctx.drawImage(off, plotLeft, 0, plotWidth, sh);
    }

    // Frequency axis labels in left gutter
    ctx.fillStyle = "#101822";
    ctx.fillRect(0, 0, plotLeft, h);
    ctx.strokeStyle = "#30404f";
    ctx.beginPath();
    ctx.moveTo(plotLeft, 0);
    ctx.lineTo(plotLeft, h);
    ctx.stroke();
    ctx.fillStyle = "#a5b4c4";
    ctx.font = "10.5px JetBrains Mono, monospace";
    ctx.textAlign = "right";
    ctx.fillText("2 kHz", plotLeft - 8, 14);
    ctx.fillText("400 Hz", plotLeft - 8, sh * 0.64);
    ctx.fillText("60 Hz", plotLeft - 8, sh - 4);

    // Time ticks along bottom strip
    ctx.textAlign = "center";
    for (let tick = 0; tick <= totalS; tick += 5) {
      const tx = plotLeft + (tick / totalS) * plotWidth;
      ctx.fillText(`${tick}s`, Math.min(w - 14, tx), h - 4);
    }

    // Playhead
    const cx = plotLeft + (cursorS / totalS) * plotWidth;
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx, 0);
    ctx.lineTo(cx, sh);
    ctx.stroke();
  }, [cssWidth, showSpectrogram, stages, cursorS, totalS]);

  const handleClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const plotWidth = Math.max(120, rect.width - GUTTER_PX - 8);
    const frac = Math.max(0, Math.min(1, (e.clientX - rect.left - GUTTER_PX) / plotWidth));
    onSeek(frac * totalS);
  };

  return (
    <div ref={wrapRef} style={{ display: "flex", flexDirection: "column", gap: 10, width: "100%" }}>
      <canvas
        ref={waveRef}
        onClick={handleClick}
        style={{
          width: `${cssWidth}px`,
          height: `${WAVE_HEIGHT}px`,
          borderRadius: "var(--radius-sm)",
          border: "1px solid var(--color-border-control)",
          cursor: "pointer",
          display: "block",
        }}
        aria-label="Stereo left and right audio waveform canvas"
      />
      {showSpectrogram && (
        <div>
          <canvas
            ref={specRef}
            onClick={handleClick}
            style={{
              width: `${cssWidth}px`,
              height: `${SPEC_HEIGHT}px`,
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--color-border-control)",
              cursor: "pointer",
              display: "block",
            }}
            aria-label="Perceptually uniform Viridis audio spectrogram"
          />
          <div style={{ fontSize: 11, color: "var(--color-muted)", marginTop: 4 }}>
            Audio Spectrogram (L+R, HiDPI Viridis perceptually uniform scale — distinct from measured EEG PSD)
          </div>
        </div>
      )}
    </div>
  );
};
