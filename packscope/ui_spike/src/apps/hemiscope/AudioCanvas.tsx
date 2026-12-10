// SPDX-License-Identifier: Apache-2.0
import React, { useEffect, useRef } from "react";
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

export const AudioCanvas: React.FC<AudioCanvasProps> = ({
  timestampsS,
  waveformLeft,
  waveformRight,
  stages,
  cursorS,
  onSeek,
  showSpectrogram,
}) => {
  const waveRef = useRef<HTMLCanvasElement | null>(null);
  const specRef = useRef<HTMLCanvasElement | null>(null);
  const totalS = stages.reduce((acc, st) => acc + st.durationS, 0) || 20;

  useEffect(() => {
    const canvas = waveRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    ctx.fillStyle = "#0b1118";
    ctx.fillRect(0, 0, w, h);

    // Draw stage background dividers + labels.
    let accS = 0;
    const stageFills: Record<HemiscopeStage["kind"], string> = {
      baseline: "rgba(56, 189, 248, 0.08)",
      exposure: "rgba(52, 211, 153, 0.10)",
      recovery: "rgba(192, 132, 252, 0.08)",
    };
    for (const st of stages) {
      const x0 = (accS / totalS) * w;
      const sw = (st.durationS / totalS) * w;
      ctx.fillStyle = stageFills[st.kind];
      ctx.fillRect(x0, 0, sw, h);
      ctx.strokeStyle = "#30404f";
      ctx.beginPath();
      ctx.moveTo(x0, 0);
      ctx.lineTo(x0, h);
      ctx.stroke();
      ctx.fillStyle = "#a5b4c4";
      ctx.font = "600 11px system-ui";
      ctx.fillText(st.label, x0 + 6, 14);
      accS += st.durationS;
    }

    // Draw Left (top lane) and Right (bottom lane) stereo waveforms.
    const drawLane = (vals: number[], centerY: number, ampPx: number, stroke: string, tag: string) => {
      ctx.strokeStyle = "rgba(165, 180, 196, 0.2)";
      ctx.beginPath();
      ctx.moveTo(0, centerY);
      ctx.lineTo(w, centerY);
      ctx.stroke();

      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      vals.forEach((v, idx) => {
        const x = (timestampsS[idx] / totalS) * w;
        const y = centerY - v * ampPx;
        if (idx === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.stroke();

      ctx.fillStyle = stroke;
      ctx.font = "bold 11px monospace";
      ctx.fillText(tag, 8, centerY - ampPx + 10);
    };

    drawLane(waveformLeft, h * 0.36, h * 0.18, "#38bdf8", "L (400 Hz)");
    drawLane(waveformRight, h * 0.76, h * 0.18, "#c084fc", "R (407 Hz)");

    // Synchronized playhead
    const cx = (cursorS / totalS) * w;
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx, 0);
    ctx.lineTo(cx, h);
    ctx.stroke();
  }, [timestampsS, waveformLeft, waveformRight, stages, cursorS, totalS]);

  useEffect(() => {
    if (!showSpectrogram) return;
    const canvas = specRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    const img = ctx.createImageData(w, h);
    for (let x = 0; x < w; x++) {
      const t = (x / w) * totalS;
      const inExposure = t >= (stages[0]?.durationS ?? 5) && t <= totalS - (stages[stages.length - 1]?.durationS ?? 5);
      for (let y = 0; y < h; y++) {
        // Carrier band near lower-mid frequency (y ~ 0.65 * h) plus low-level pink noise floor during exposure.
        const distCarrier = Math.abs(y / h - 0.64);
        const carrierEnergy = inExposure ? Math.exp(-(distCarrier * distCarrier) / 0.0025) : 0.08 * Math.exp(-(distCarrier * distCarrier) / 0.01);
        const pinkNoise = inExposure ? 0.25 * (y / h) : 0.06 * (y / h);
        const val = Math.min(1, carrierEnergy + pinkNoise);
        const [r, g, b] = viridisRgb(val);
        const idx = (y * w + x) * 4;
        img.data[idx] = r;
        img.data[idx + 1] = g;
        img.data[idx + 2] = b;
        img.data[idx + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    const cx = (cursorS / totalS) * w;
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx, 0);
    ctx.lineTo(cx, h);
    ctx.stroke();
  }, [showSpectrogram, stages, cursorS, totalS]);

  const handleClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    onSeek(frac * totalS);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      <canvas
        ref={waveRef}
        width={680}
        height={156}
        onClick={handleClick}
        style={{ width: "100%", height: "auto", borderRadius: "var(--radius-sm)", border: "1px solid var(--color-border-control)", cursor: "pointer" }}
        aria-label="Stereo left and right audio waveform canvas"
      />
      {showSpectrogram && (
        <div>
          <canvas
            ref={specRef}
            width={680}
            height={78}
            onClick={handleClick}
            style={{ width: "100%", height: "auto", borderRadius: "var(--radius-sm)", border: "1px solid var(--color-border-control)", cursor: "pointer" }}
            aria-label="Perceptually uniform Viridis audio spectrogram"
          />
          <div style={{ fontSize: 11, color: "var(--color-muted)", marginTop: 2 }}>
            Audio Spectrogram (L+R, Viridis perceptually uniform scale — distinct from measured EEG PSD)
          </div>
        </div>
      )}
    </div>
  );
};
