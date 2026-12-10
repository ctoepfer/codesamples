// SPDX-License-Identifier: Apache-2.0
import React, { useMemo, useState } from "react";
import { EegTracePlot } from "../../components/EegTracePlot";
import type { PackScopeRoi, PackScopeSession, WorkbenchMode } from "../../engine/contract";
import { useStrings } from "../../i18n/useStrings";
import { StimulusCanvas } from "./StimulusCanvas";

interface PackScopeWorkspaceProps {
  session: PackScopeSession;
  mode: WorkbenchMode;
  onModeChange: (m: WorkbenchMode) => void;
  onSaveNote: (note: string) => void;
}

export const PackScopeWorkspace: React.FC<PackScopeWorkspaceProps> = ({
  session,
  mode,
  onModeChange,
  onSaveNote,
}) => {
  const s = useStrings();
  const [variants, setVariants] = useState(session.variants);
  const [selectedVariantId, setSelectedVariantId] = useState(session.variants[0].id);
  const [selectedRoiId, setSelectedRoiId] = useState<string | null>(session.variants[0].rois[0]?.id ?? null);
  const [showCompare, setShowCompare] = useState(false);
  const [gazeOnly, setGazeOnly] = useState(session.gazeOnlyDefault);
  const [showRois, setShowRois] = useState(true);
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [heatmapOpacity, setHeatmapOpacity] = useState(0.65);
  const [showScanpath, setShowScanpath] = useState(true);
  const [showUncertainty, setShowUncertainty] = useState(true);
  const [cursorS, setCursorS] = useState(8.5);
  const [visibleChannels, setVisibleChannels] = useState<string[]>(["TP9", "AF7", "AF8", "TP10"]);
  const [runActive, setRunActive] = useState(true);
  const [note, setNote] = useState(session.researcherNote);

  const activeVariant = useMemo(
    () => variants.find((v) => v.id === selectedVariantId) ?? variants[0],
    [variants, selectedVariantId],
  );
  const selectedRoi = activeVariant.rois.find((r) => r.id === selectedRoiId) ?? activeVariant.rois[0] ?? null;

  const roiStats = useMemo(() => {
    return activeVariant.rois.map((roi) => {
      const hits = activeVariant.fixations.filter(
        (f) => f.x >= roi.x && f.x <= roi.x + roi.width && f.y >= roi.y && f.y <= roi.y + roi.height,
      );
      const dwellS = hits.reduce((acc, f) => acc + f.durationS, 0);
      const firstS = hits.length > 0 ? hits[0].startS : null;
      return { roi, fixations: hits.length, dwellS, firstS, censored: firstS === null };
    });
  }, [activeVariant]);

  const handleAddRoi = (roi: PackScopeRoi) => {
    setVariants((prev) =>
      prev.map((v) => (v.id === activeVariant.id ? { ...v, rois: [...v.rois, roi] } : v)),
    );
    setSelectedRoiId(roi.id);
  };

  const handleDeleteRoi = (roiId: string) => {
    setVariants((prev) =>
      prev.map((v) =>
        v.id === activeVariant.id ? { ...v, rois: v.rois.filter((r) => r.id !== roiId) } : v,
      ),
    );
    setSelectedRoiId(null);
  };

  // --- MODE 2: CLEAN UNCLUTTERED LIVE CAPTURE SCREEN (NO POST-HOC SCRUBBERS OR ROI EDITING) ---
  if (mode === "run") {
    return (
      <main className="wb-main wb-main--run">
        <div className="wb-col">
          <section className="wb-panel" style={{ flex: 1 }}>
            <div className="wb-panel-head">
              <span>Live Presentation Monitor — {activeVariant.label}</span>
              <span className={`wb-pill ${runActive ? "wb-pill--ok" : "wb-pill--warn"}`}>
                {runActive ? "SIMULATED CAPTURE ACTIVE" : "STOPPED"}
              </span>
            </div>
            <div className="wb-panel-body">
              <StimulusCanvas
                variant={activeVariant}
                selectedRoiId={null}
                onSelectRoi={() => {}}
                editable={false}
                showRois={false}
                showHeatmap={false}
                heatmapOpacity={0}
                showScanpath={false}
                showUncertainty={false}
                uncertaintyRadiusNorm={session.calibration.heldOutP95RadiusNorm}
                cursorS={cursorS}
                height={340}
              />
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 8 }}>
                <span className="muted" style={{ color: "var(--color-muted)" }}>
                  Capture mode freezes stimulus &amp; ROI versions; review scrubbers and ratings are separated from recording.
                </span>
                <div style={{ display: "flex", gap: 8 }}>
                  <button type="button" className="wb-btn" onClick={() => setRunActive((a) => !a)}>
                    {runActive ? "Pause Capture" : "Resume Capture"}
                  </button>
                  <button
                    type="button"
                    className="wb-btn wb-btn--danger"
                    onClick={() => {
                      setRunActive(false);
                      onModeChange("review");
                    }}
                  >
                    {s.actions.stop}
                  </button>
                </div>
              </div>
            </div>
          </section>
        </div>

        <div className="wb-col">
          <section className="wb-panel">
            <div className="wb-panel-head"><span>Live Acquisition Readiness (Simulated)</span></div>
            <div className="wb-panel-body">
              <div className="wb-kv"><span className="wb-kv-label">Workflow</span><strong>{gazeOnly ? "Gaze-Only (No EEG)" : "Gaze + Optional Muse MU-02"}</strong></div>
              <div className="wb-kv"><span className="wb-kv-label">Calibration</span><span className="wb-pill wb-pill--ok">Held-Out Validated (p95={session.calibration.heldOutP95RadiusNorm})</span></div>
              <div className="wb-kv"><span className="wb-kv-label">Consent Gate</span><span className="wb-pill wb-pill--ok">Authorized</span></div>
              <div className="wb-kv"><span className="wb-kv-label">Archive State</span><span className="mono">recording (append-only)</span></div>
              {!gazeOnly && (
                <div className="wb-kv"><span className="wb-kv-label">EEG Montage</span><span className="mono">TP9 · AF7 · AF8 · TP10 (256 Hz)</span></div>
              )}
            </div>
          </section>
        </div>
      </main>
    );
  }

  // --- MODE 1 (PREPARE) & MODE 3 (REVIEW & COMPARE) ---
  return (
    <main className="wb-main">
      {/* Left Context Column */}
      <div className="wb-col">
        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Stimuli &amp; Shelf Variants</span>
            <label style={{ fontSize: 11.5, display: "inline-flex", alignItems: "center", gap: 4 }}>
              <input type="checkbox" checked={gazeOnly} onChange={(e) => setGazeOnly(e.target.checked)} />
              Gaze-Only
            </label>
          </div>
          <div className="wb-panel-body">
            {variants.map((v) => (
              <button
                key={v.id}
                type="button"
                className="wb-card"
                data-selected={v.id === activeVariant.id}
                onClick={() => {
                  setSelectedVariantId(v.id);
                  setSelectedRoiId(v.rois[0]?.id ?? null);
                }}
              >
                <div style={{ fontWeight: 600 }}>{v.label}</div>
                <div style={{ fontSize: 11.5, color: "var(--color-muted)" }}>{v.subtitle}</div>
              </button>
            ))}
            {mode === "review" && (
              <button
                type="button"
                className={`wb-btn ${showCompare ? "wb-btn--primary" : ""}`}
                onClick={() => setShowCompare((c) => !c)}
              >
                {showCompare ? "Single Stimulus View" : "Side-by-Side / Shelf Compare"}
              </button>
            )}
          </div>
        </section>

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>AOI Exposure Summary</span>
            <span className="wb-section-tag">{s.layers.derived}</span>
          </div>
          <div className="wb-panel-body">
            <table className="wb-table tabular">
              <thead>
                <tr>
                  <th>ROI</th>
                  <th>Fix</th>
                  <th>Dwell</th>
                  <th>1st Fix</th>
                </tr>
              </thead>
              <tbody>
                {roiStats.map((row) => (
                  <tr
                    key={row.roi.id}
                    onClick={() => setSelectedRoiId(row.roi.id)}
                    style={{
                      cursor: "pointer",
                      background: row.roi.id === selectedRoiId ? "var(--color-elevated)" : "transparent",
                    }}
                  >
                    <td>
                      <span style={{ display: "inline-block", width: 8, height: 8, background: row.roi.color, marginRight: 6, borderRadius: 2 }} />
                      {row.roi.label}
                    </td>
                    <td>{row.fixations}</td>
                    <td>{row.dwellS.toFixed(2)}s</td>
                    <td className="mono">{row.censored ? "censored" : `${row.firstS?.toFixed(2)}s`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ fontSize: 11, color: "var(--color-muted)" }}>
              Usable gaze: {(activeVariant.usableGazeFraction * 100).toFixed(0)}% · Overlap policy: <span className="mono">AMBIGUOUS</span> · Never-fixated AOIs reported as censored (never 0s).
            </div>
          </div>
        </section>

        <section className="wb-panel">
          <div className="wb-panel-head"><span>Held-Out Calibration</span></div>
          <div className="wb-panel-body tabular">
            <div className="wb-kv"><span className="wb-kv-label">Fit ({session.calibration.fitPointCount} pts)</span><span className="mono">{session.calibration.fitMedianErrorNorm.toFixed(3)} norm</span></div>
            <div className="wb-kv"><span className="wb-kv-label">Held-Out ({session.calibration.heldOutPointCount} pts)</span><span className="mono">{session.calibration.heldOutMedianErrorNorm.toFixed(3)} norm</span></div>
            <div className="wb-kv"><span className="wb-kv-label">Uncertainty Radius (p95)</span><span className="mono">{session.calibration.heldOutP95RadiusNorm.toFixed(3)} norm</span></div>
          </div>
        </section>
      </div>

      {/* Central Interactive Research Canvas & Synchronized EEG */}
      <div className="wb-col">
        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>
              {mode === "prepare"
                ? `ROI Authoring Canvas (Shift+Drag to draw new ROI) — ${activeVariant.label}`
                : showCompare
                  ? "Side-by-Side Comparison (Fixed Viridis Heatmap Scale)"
                  : `Stimulus & Gaze Review — ${activeVariant.label}`}
            </span>
            <div style={{ display: "flex", gap: 10, fontSize: 11.5, flexWrap: "wrap" }}>
              <label><input type="checkbox" checked={showRois} onChange={(e) => setShowRois(e.target.checked)} /> ROIs</label>
              <label><input type="checkbox" checked={showUncertainty} onChange={(e) => setShowUncertainty(e.target.checked)} /> Error Radius</label>
              {mode === "review" && (
                <>
                  <label><input type="checkbox" checked={showHeatmap} onChange={(e) => setShowHeatmap(e.target.checked)} /> Heatmap (Viridis)</label>
                  <label><input type="checkbox" checked={showScanpath} onChange={(e) => setShowScanpath(e.target.checked)} /> Scanpath</label>
                </>
              )}
            </div>
          </div>
          <div className="wb-panel-body">
            {showCompare && mode === "review" ? (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                {variants.slice(0, 2).map((v) => (
                  <div key={v.id}>
                    <div style={{ fontWeight: 600, marginBottom: 4 }}>{v.label}</div>
                    <StimulusCanvas
                      variant={v}
                      selectedRoiId={selectedRoiId}
                      onSelectRoi={setSelectedRoiId}
                      editable={false}
                      showRois={showRois}
                      showHeatmap={showHeatmap}
                      heatmapOpacity={heatmapOpacity}
                      showScanpath={false}
                      showUncertainty={showUncertainty}
                      uncertaintyRadiusNorm={session.calibration.heldOutP95RadiusNorm}
                      cursorS={cursorS}
                      height={250}
                    />
                  </div>
                ))}
              </div>
            ) : (
              <StimulusCanvas
                variant={activeVariant}
                selectedRoiId={selectedRoiId}
                onSelectRoi={setSelectedRoiId}
                editable={mode === "prepare"}
                onAddRoi={handleAddRoi}
                showRois={showRois}
                showHeatmap={mode === "review" && showHeatmap}
                heatmapOpacity={heatmapOpacity}
                showScanpath={mode === "review" && showScanpath}
                showUncertainty={showUncertainty}
                uncertaintyRadiusNorm={session.calibration.heldOutP95RadiusNorm}
                cursorS={cursorS}
              />
            )}

            {mode === "review" && (
              <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                <span className="mono tabular" style={{ minWidth: 92 }}>
                  t = {cursorS.toFixed(2)}s / {session.eeg.totalDurationS.toFixed(0)}s
                </span>
                <input
                  type="range"
                  min={0}
                  max={session.eeg.totalDurationS}
                  step={0.1}
                  value={cursorS}
                  onChange={(e) => setCursorS(Number(e.target.value))}
                  style={{ flex: 1 }}
                  aria-label="Synchronized review scrubber"
                />
                <label style={{ fontSize: 11.5, display: "inline-flex", alignItems: "center", gap: 6 }}>
                  Heatmap
                  <input
                    type="range"
                    min={0.1}
                    max={0.95}
                    step={0.05}
                    value={heatmapOpacity}
                    onChange={(e) => setHeatmapOpacity(Number(e.target.value))}
                    style={{ width: 70 }}
                    aria-label="Heatmap opacity"
                  />
                </label>
              </div>
            )}
          </div>
        </section>

        {!gazeOnly && (
          <section className="wb-panel">
            <div className="wb-panel-head">
              <span>Optional EEG Timeline — Muse MU-02 (TP9/AF7/AF8/TP10 · 256 Hz)</span>
              <div style={{ display: "flex", gap: 8, fontSize: 11.5 }}>
                {session.eeg.channels.map((ch) => (
                  <label key={ch.name}>
                    <input
                      type="checkbox"
                      checked={visibleChannels.includes(ch.name)}
                      onChange={(e) =>
                        setVisibleChannels((prev) =>
                          e.target.checked ? [...prev, ch.name] : prev.filter((c) => c !== ch.name),
                        )
                      }
                    />{" "}
                    {ch.name}
                  </label>
                ))}
              </div>
            </div>
            <div className="wb-panel-body">
              <EegTracePlot eeg={session.eeg} visibleChannels={visibleChannels} cursorS={cursorS} onSeek={setCursorS} />
            </div>
          </section>
        )}
      </div>

      {/* Context-Sensitive Right Inspector (4 Explicit Epistemic Layers) */}
      <div className="wb-col">
        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>ROI Inspector</span>
            {mode === "prepare" && selectedRoi && (
              <button type="button" className="wb-btn" onClick={() => handleDeleteRoi(selectedRoi.id)}>
                Delete ROI
              </button>
            )}
          </div>
          <div className="wb-panel-body">
            {selectedRoi ? (
              <>
                <div className="wb-kv"><span className="wb-kv-label">ROI</span><strong>{selectedRoi.label}</strong></div>
                <div className="wb-kv"><span className="wb-kv-label">ID / Version</span><span className="mono">{selectedRoi.id} · {selectedRoi.version}</span></div>
                <div className="wb-kv"><span className="wb-kv-label">Normalized Bounds</span><span className="mono">({selectedRoi.x}, {selectedRoi.y}) {selectedRoi.width}×{selectedRoi.height}</span></div>
                <div style={{ fontSize: 11.5, color: "var(--color-muted)" }}>
                  Dashed amber ring visualizes validated held-out p95 error radius ({session.calibration.heldOutP95RadiusNorm.toFixed(3)} norm).
                </div>
              </>
            ) : (
              <span style={{ color: "var(--color-muted)" }}>Select an ROI on the canvas or table.</span>
            )}
          </div>
        </section>

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Derived Metrics (No Causal Inference)</span>
            <span className="wb-section-tag">{s.layers.derived}</span>
          </div>
          <div className="wb-panel-body tabular">
            <div className="wb-kv"><span className="wb-kv-label">Selected ROI Dwell</span><span className="mono">{(roiStats.find((r) => r.roi.id === selectedRoi?.id)?.dwellS ?? 0).toFixed(2)} s</span></div>
            <div className="wb-kv"><span className="wb-kv-label">F3/F4 FAA</span><span className="mono" style={{ color: "var(--color-warning)" }}>UNAVAILABLE (Muse lacks F3/F4)</span></div>
            <div className="wb-kv"><span className="wb-kv-label">AF7/AF8 Asymmetry (Exploratory)</span><span className="mono">{gazeOnly ? "Gaze-only mode" : "+0.18 ln-power"}</span></div>
          </div>
        </section>

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Sensory &amp; Choice Outcomes</span>
            <span className="wb-section-tag">{s.layers.reported}</span>
          </div>
          <div className="wb-panel-body tabular">
            <div className="wb-kv"><span className="wb-kv-label">Expected Hedonic (1–9)</span><span className="mono">{activeVariant.sensoryRatings.expectedHedonic}</span></div>
            <div className="wb-kv"><span className="wb-kv-label">Blind Tasting Hedonic (1–9)</span><span className="mono">{activeVariant.sensoryRatings.blindHedonic}</span></div>
            <div className="wb-kv"><span className="wb-kv-label">Informed Tasting Hedonic (1–9)</span><span className="mono">{activeVariant.sensoryRatings.informedHedonic}</span></div>
            <div className="wb-kv"><span className="wb-kv-label">Claim Comprehension</span><span className="mono">{activeVariant.sensoryRatings.comprehensionCorrect ? "Correct" : "Incorrect"}</span></div>
          </div>
        </section>

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Researcher Notes</span>
            <span className="wb-section-tag">{s.layers.interpretation}</span>
          </div>
          <div className="wb-panel-body">
            <textarea
              className="wb-textarea"
              rows={3}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              aria-label="PackScope researcher interpretation notes"
            />
            <button type="button" className="wb-btn" onClick={() => onSaveNote(note)}>
              Save Note (Local Engine)
            </button>
          </div>
        </section>
      </div>
    </main>
  );
};
