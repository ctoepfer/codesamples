// SPDX-License-Identifier: Apache-2.0
import React, { useEffect, useRef, useState } from "react";
import type { PackScopeRoi, StimulusVariant } from "../../engine/contract";
import { viridisRgb } from "../../theme/colormaps";

interface StimulusCanvasProps {
  variant: StimulusVariant;
  selectedRoiId: string | null;
  onSelectRoi: (id: string | null) => void;
  editable: boolean;
  onAddRoi?: (roi: PackScopeRoi) => void;
  showRois: boolean;
  showHeatmap: boolean;
  heatmapOpacity: number;
  showScanpath: boolean;
  showUncertainty: boolean;
  uncertaintyRadiusNorm: number;
  cursorS: number;
  height?: number;
}

export const StimulusCanvas: React.FC<StimulusCanvasProps> = ({
  variant,
  selectedRoiId,
  onSelectRoi,
  editable,
  onAddRoi,
  showRois,
  showHeatmap,
  heatmapOpacity,
  showScanpath,
  showUncertainty,
  uncertaintyRadiusNorm,
  cursorS,
  height = 360,
}) => {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [cssWidth, setCssWidth] = useState(760);
  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(null);
  const [dragNow, setDragNow] = useState<{ x: number; y: number } | null>(null);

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
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dpr = Math.min(3, Math.max(1, window.devicePixelRatio || 1));
    const w = cssWidth;
    const h = height;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";

    // 1. Draw versioned synthetic stimulus (single beer label or 3-can virtual shelf array).
    ctx.fillStyle = "#0b1118";
    ctx.fillRect(0, 0, w, h);

    if (variant.kind === "shelf_array") {
      ctx.fillStyle = "#1a2632";
      ctx.fillRect(24, h - 34, w - 48, 12);
      const cans = [
        { x: 0.09, label: "CAN A", sub: "Classic Pils", fill: "#1d4e3e", badge: "#d5c6a1" },
        { x: 0.375, label: "CAN B", sub: "Crisp Pilsner", fill: "#1e3a5f", badge: "#e6dcc3" },
        { x: 0.66, label: "CAN C", sub: "Golden Lager", fill: "#4a3222", badge: "#dfc8a2" },
      ];
      for (const can of cans) {
        const cx = can.x * w;
        const cw = 0.25 * w;
        const cy = 0.18 * h;
        const ch = 0.66 * h;
        ctx.fillStyle = can.fill;
        ctx.fillRect(cx, cy, cw, ch);
        ctx.fillStyle = can.badge;
        ctx.fillRect(cx + 12, cy + 20, cw - 24, ch - 48);
        ctx.fillStyle = "#0f172a";
        ctx.font = "700 15px Inter, system-ui, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(can.label, cx + cw / 2, cy + ch * 0.42);
        ctx.font = "500 13px Inter, system-ui, sans-serif";
        ctx.fillText(can.sub, cx + cw / 2, cy + ch * 0.56);
      }
    } else {
      const lx = w * 0.22;
      const ly = h * 0.09;
      const lw = w * 0.56;
      const lh = h * 0.82;
      ctx.fillStyle = "#1c1917";
      ctx.fillRect(lx - 22, 8, lw + 44, h - 16);
      ctx.fillStyle = variant.bgHex;
      ctx.fillRect(lx, ly, lw, lh);
      ctx.fillStyle = variant.accentHex;
      ctx.fillRect(lx + 16, ly + 16, lw - 32, lh * 0.30);
      ctx.fillStyle = "#ffffff";
      ctx.font = "700 17px Inter, system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(variant.titleText, w / 2, ly + lh * 0.20);
      ctx.fillStyle = "#143026";
      ctx.font = "700 30px Georgia, serif";
      ctx.fillText(variant.subText, w / 2, ly + lh * 0.55);
      ctx.fillStyle = variant.accentHex;
      ctx.fillRect(lx + 16, ly + lh * 0.69, lw - 32, lh * 0.17);
      ctx.fillStyle = "#f8fafc";
      ctx.font = "600 13px Inter, system-ui, sans-serif";
      ctx.fillText(variant.notesText, w / 2, ly + lh * 0.79);
    }

    // 2. High-resolution (240x160) perceptually uniform Viridis gaze heatmap (fixed scale across variants).
    if (showHeatmap && variant.gazePoints.length > 0) {
      const gw = 240;
      const gh = 160;
      const grid = new Float32Array(gw * gh);
      const sigma = 10.5;
      const rad = 28;
      for (const pt of variant.gazePoints) {
        const px = Math.round(pt.x * (gw - 1));
        const py = Math.round(pt.y * (gh - 1));
        for (let dy = -rad; dy <= rad; dy++) {
          const yy = py + dy;
          if (yy < 0 || yy >= gh) continue;
          for (let dx = -rad; dx <= rad; dx++) {
            const xx = px + dx;
            if (xx < 0 || xx >= gw) continue;
            grid[yy * gw + xx] += Math.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma));
          }
        }
      }
      const off = document.createElement("canvas");
      off.width = gw;
      off.height = gh;
      const octx = off.getContext("2d");
      if (octx) {
        const img = octx.createImageData(gw, gh);
        const fixedMax = 14.0;
        for (let i = 0; i < grid.length; i++) {
          const norm = Math.min(1, grid[i] / fixedMax);
          if (norm < 0.04) continue;
          const [r, g, b] = viridisRgb(norm);
          img.data[i * 4] = r;
          img.data[i * 4 + 1] = g;
          img.data[i * 4 + 2] = b;
          img.data[i * 4 + 3] = Math.round(norm * 255 * heatmapOpacity);
        }
        octx.putImageData(img, 0, 0);
        ctx.drawImage(off, 0, 0, w, h);
      }
    }

    // 3. Versioned ROI rectangles + live spatial-uncertainty radius overlay.
    if (showRois) {
      for (const roi of variant.rois) {
        const rx = roi.x * w;
        const ry = roi.y * h;
        const rw = roi.width * w;
        const rh = roi.height * h;
        const isSel = roi.id === selectedRoiId;
        ctx.strokeStyle = roi.color;
        ctx.lineWidth = isSel ? 2.5 : 1.6;
        ctx.strokeRect(rx, ry, rw, rh);
        if (isSel) {
          ctx.fillStyle = "rgba(56, 189, 248, 0.12)";
          ctx.fillRect(rx, ry, rw, rh);
        }
        ctx.fillStyle = "rgba(11, 17, 24, 0.88)";
        ctx.fillRect(rx, Math.max(0, ry - 19), Math.min(rw, 165), 18);
        ctx.fillStyle = roi.color;
        ctx.font = "600 11px Inter, system-ui, sans-serif";
        ctx.textAlign = "left";
        ctx.fillText(`${roi.label} (${roi.version})`, rx + 6, Math.max(13, ry - 6));

        if (showUncertainty && isSel) {
          const cx = rx + rw / 2;
          const cy = ry + rh / 2;
          const radPx = uncertaintyRadiusNorm * Math.min(w, h);
          ctx.save();
          ctx.setLineDash([5, 4]);
          ctx.strokeStyle = "#fbbf24";
          ctx.lineWidth = 1.6;
          ctx.beginPath();
          ctx.arc(cx, cy, radPx, 0, Math.PI * 2);
          ctx.stroke();
          ctx.fillStyle = "rgba(251, 191, 36, 0.12)";
          ctx.fill();
          ctx.restore();
        }
      }
    }

    // 4. Scrubber-linked scanpath & fixation rings.
    if (showScanpath) {
      const visibleFix = variant.fixations.filter((f) => f.startS <= cursorS);
      ctx.strokeStyle = "rgba(229, 237, 245, 0.72)";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      visibleFix.forEach((f, idx) => {
        const fx = f.x * w;
        const fy = f.y * h;
        if (idx === 0) ctx.moveTo(fx, fy);
        else ctx.lineTo(fx, fy);
      });
      ctx.stroke();

      for (const f of visibleFix) {
        const fx = f.x * w;
        const fy = f.y * h;
        const r = Math.min(24, 9 + f.durationS * 3.5);
        const active = cursorS >= f.startS && cursorS <= f.endS;
        ctx.beginPath();
        ctx.arc(fx, fy, r, 0, Math.PI * 2);
        ctx.fillStyle = active ? "rgba(56, 189, 248, 0.35)" : "rgba(18, 27, 37, 0.78)";
        ctx.fill();
        ctx.strokeStyle = active ? "#38bdf8" : "#e5edf5";
        ctx.lineWidth = active ? 2.4 : 1.5;
        ctx.stroke();
        ctx.fillStyle = "#e5edf5";
        ctx.font = "700 11px Inter, system-ui, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(String(f.index), fx, fy + 4);
      }
    }

    // 5. Interactive drag rectangle in Prepare mode.
    if (editable && dragStart && dragNow) {
      const x = Math.min(dragStart.x, dragNow.x) * w;
      const y = Math.min(dragStart.y, dragNow.y) * h;
      const rw = Math.abs(dragNow.x - dragStart.x) * w;
      const rh = Math.abs(dragNow.y - dragStart.y) * h;
      ctx.save();
      ctx.setLineDash([4, 3]);
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 2;
      ctx.strokeRect(x, y, rw, rh);
      ctx.restore();
    }
  }, [
    cssWidth,
    height,
    variant,
    selectedRoiId,
    editable,
    showRois,
    showHeatmap,
    heatmapOpacity,
    showScanpath,
    showUncertainty,
    uncertaintyRadiusNorm,
    cursorS,
    dragStart,
    dragNow,
  ]);

  const toNorm = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    return {
      x: Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)),
      y: Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height)),
    };
  };

  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const pt = toNorm(e);
    const hit = variant.rois.find(
      (r) => pt.x >= r.x && pt.x <= r.x + r.width && pt.y >= r.y && pt.y <= r.y + r.height,
    );
    if (hit && !editable) {
      onSelectRoi(hit.id);
      return;
    }
    if (editable) {
      if (hit && !e.shiftKey) {
        onSelectRoi(hit.id);
      } else {
        setDragStart(pt);
        setDragNow(pt);
      }
    }
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!editable || !dragStart) return;
    setDragNow(toNorm(e));
  };

  const handleMouseUp = () => {
    if (!editable || !dragStart || !dragNow) return;
    const x = Math.min(dragStart.x, dragNow.x);
    const y = Math.min(dragStart.y, dragNow.y);
    const width = Math.abs(dragNow.x - dragStart.x);
    const heightNorm = Math.abs(dragNow.y - dragStart.y);
    if (width > 0.04 && heightNorm > 0.04 && onAddRoi) {
      const idx = variant.rois.length + 1;
      onAddRoi({
        id: `roi-custom-${idx}`,
        label: `Custom ROI ${idx}`,
        version: "v1-draft",
        x: +x.toFixed(3),
        y: +y.toFixed(3),
        width: +width.toFixed(3),
        height: +heightNorm.toFixed(3),
        color: "#fbbf24",
      });
    }
    setDragStart(null);
    setDragNow(null);
  };

  return (
    <div ref={wrapRef} style={{ width: "100%" }}>
      <canvas
        ref={canvasRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        style={{
          width: `${cssWidth}px`,
          height: `${height}px`,
          borderRadius: "var(--radius-sm)",
          border: "1px solid var(--color-border-control)",
          cursor: editable ? "crosshair" : "pointer",
          display: "block",
        }}
        aria-label={`Stimulus canvas for ${variant.label}`}
      />
    </div>
  );
};
