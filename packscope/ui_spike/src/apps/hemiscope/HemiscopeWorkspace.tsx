// SPDX-License-Identifier: Apache-2.0
import React, { useState } from "react";
import { EegTracePlot } from "../../components/EegTracePlot";
import { SpectralPlot } from "../../components/SpectralPlot";
import type { AudioStimulusKind, HemiscopeSession, WorkbenchMode } from "../../engine/contract";
import { useStrings } from "../../i18n/useStrings";
import { AudioCanvas } from "./AudioCanvas";

interface HemiscopeWorkspaceProps {
  session: HemiscopeSession;
  mode: WorkbenchMode;
  onModeChange: (m: WorkbenchMode) => void;
  onSaveNote: (note: string) => void;
}

export const HemiscopeWorkspace: React.FC<HemiscopeWorkspaceProps> = ({
  session,
  mode,
  onModeChange,
  onSaveNote,
}) => {
  const s = useStrings();
  const [stages, setStages] = useState(session.stages);
  const [selectedStageId, setSelectedStageId] = useState(session.stages[1]?.id ?? session.stages[0].id);
  const [cursorS, setCursorS] = useState(11.5);
  const [visibleChannels, setVisibleChannels] = useState<string[]>(["TP9", "AF7", "AF8", "TP10"]);
  const [showSpectrogram, setShowSpectrogram] = useState(true);
  const [showAperiodicFit, setShowAperiodicFit] = useState(true);
  const [unblinded, setUnblinded] = useState(false);
  const [stereoChecked, setStereoChecked] = useState(session.stereoVerified);
  const [bluetoothSimulated, setBluetoothSimulated] = useState(session.isBluetooth);
  const [runActive, setRunActive] = useState(true);
  const [report, setReport] = useState(session.subjectiveReport);
  const [note, setNote] = useState(session.researcherNote);

  const selectedStage = stages.find((st) => st.id === selectedStageId) ?? stages[0];
  const totalS = stages.reduce((acc, st) => acc + st.durationS, 0);

  const updateStage = (patch: Partial<typeof selectedStage>) => {
    setStages((prev) => prev.map((st) => (st.id === selectedStage.id ? { ...st, ...patch } : st)));
  };

  // --- MODE 2: CLEAN UNCLUTTERED LIVE CAPTURE SCREEN (NO PRE-FILLED RATINGS OR SCRUBBERS) ---
  if (mode === "run") {
    return (
      <main className="wb-main wb-main--run">
        <div className="wb-col">
          <section className="wb-panel" style={{ flex: 1 }}>
            <div className="wb-panel-head">
              <span>Live Auditory Capture — Condition {session.neutralConditionCode} (Blinded)</span>
              <span className={`wb-pill ${runActive ? "wb-pill--ok" : "wb-pill--warn"}`}>
                {runActive ? "SIMULATED PLAYBACK ACTIVE" : "STOPPED / FADED OUT"}
              </span>
            </div>
            <div className="wb-panel-body" style={{ justifyContent: "space-between", flex: 1 }}>
              <div style={{ padding: 20, background: "var(--color-elevated)", borderRadius: "var(--radius-md)", border: "1px solid var(--color-border-control)" }}>
                <div style={{ fontSize: 12, color: "var(--color-muted)", textTransform: "uppercase" }}>Active Stage (Protocol Frozen)</div>
                <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{selectedStage.label}</div>
                <div className="mono" style={{ marginTop: 8, color: "var(--color-muted)" }}>
                  Neutral Code: {session.neutralConditionCode} · Output: {session.outputDeviceName} · Level: {selectedStage.levelDbfs} dBFS (not calibrated dB SPL)
                </div>
                <div className="mono" style={{ marginTop: 6, color: "var(--color-muted)" }}>
                  Callback underflows: {session.callbackUnderflows} · Post-session self-report unlocks after playback completes.
                </div>
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 16 }}>
                <button type="button" className="wb-btn" onClick={() => setRunActive((a) => !a)}>
                  {runActive ? "Pause Stage" : "Resume Stage"}
                </button>
                <button
                  type="button"
                  className="wb-btn wb-btn--danger"
                  onClick={() => {
                    setRunActive(false);
                    onModeChange("review");
                  }}
                >
                  STOP &amp; FADE OUT
                </button>
              </div>
            </div>
          </section>
        </div>

        <div className="wb-col">
          <section className="wb-panel">
            <div className="wb-panel-head"><span>Live Signal &amp; Route Status (Simulated)</span></div>
            <div className="wb-panel-body">
              <div className="wb-kv"><span className="wb-kv-label">Stereo Preflight</span><span className={`wb-pill ${stereoChecked ? "wb-pill--ok" : "wb-pill--warn"}`}>{stereoChecked ? "L/R Verified" : "Unverified"}</span></div>
              <div className="wb-kv"><span className="wb-kv-label">EEG Montage</span><span className="mono">TP9 · AF7 · AF8 · TP10</span></div>
              <div className="wb-kv"><span className="wb-kv-label">IMU Motion Events</span><span className="mono">{session.eeg.imuMotionEvents} flagged</span></div>
              <div className="wb-kv"><span className="wb-kv-label">Timing Tier</span><span className="wb-pill wb-pill--warn">Tier 1: Block</span></div>
            </div>
          </section>
        </div>
      </main>
    );
  }

  // --- MODE 1 (PREPARE) & MODE 3 (REVIEW & COMPARE) ---
  return (
    <main className="wb-main">
      {/* Left Column: Protocol Stages, Stereo Preflight & N-of-1 Blinded Series */}
      <div className="wb-col">
        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Protocol Stages ({session.protocolVersion})</span>
          </div>
          <div className="wb-panel-body">
            {stages.map((st, idx) => (
              <button
                key={st.id}
                type="button"
                className="wb-card"
                data-selected={st.id === selectedStage.id}
                onClick={() => setSelectedStageId(st.id)}
              >
                <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 600 }}>
                  <span>{idx + 1}. {st.label}</span>
                  <span className="mono">{st.durationS}s</span>
                </div>
                <div style={{ fontSize: 11.5, color: "var(--color-muted)" }}>
                  {st.kind === "exposure"
                    ? `${st.stimulusKind} · ${st.leftCarrierHz}/${st.rightCarrierHz} Hz (Δ${st.beatHz} Hz) · ${st.ambientLayer}`
                    : `${st.kind} · neutral silence`}
                </div>
              </button>
            ))}
          </div>
        </section>

        {mode === "prepare" ? (
          <section className="wb-panel">
            <div className="wb-panel-head"><span>Stereo Routing &amp; Level Preflight</span></div>
            <div className="wb-panel-body">
              <div className="wb-kv"><span className="wb-kv-label">Output</span><span>{bluetoothSimulated ? "Bluetooth Headset (Simulated)" : session.outputDeviceName}</span></div>
              <label style={{ fontSize: 12, display: "flex", gap: 6, alignItems: "center" }}>
                <input type="checkbox" checked={stereoChecked} onChange={(e) => setStereoChecked(e.target.checked)} />
                Participant confirmed L-only / R-only ear isolation
              </label>
              <label style={{ fontSize: 12, display: "flex", gap: 6, alignItems: "center" }}>
                <input type="checkbox" checked={bluetoothSimulated} onChange={(e) => setBluetoothSimulated(e.target.checked)} />
                Simulate Bluetooth output warning
              </label>
              {bluetoothSimulated && (
                <div className="wb-pill wb-pill--warn" style={{ whiteSpace: "normal", borderRadius: 6 }}>
                  Warning: Bluetooth codecs/DSP may apply mono mixing, spatialization, or variable buffering. Prefer wired headphones.
                </div>
              )}
              <div style={{ fontSize: 11, color: "var(--color-muted)" }}>
                Level is specified in digital <span className="mono">dBFS</span> (not calibrated ear-level dB SPL).
              </div>
            </div>
          </section>
        ) : (
          <section className="wb-panel">
            <div className="wb-panel-head">
              <span>Post-Session Self-Report</span>
              <span className="wb-section-tag">{s.layers.reported}</span>
            </div>
            <div className="wb-panel-body tabular">
              <label className="wb-kv">
                <span className="wb-kv-label">Calmness ({report.calmness}/10)</span>
                <input type="range" min={1} max={10} value={report.calmness} onChange={(e) => setReport({ ...report, calmness: Number(e.target.value) })} />
              </label>
              <label className="wb-kv">
                <span className="wb-kv-label">Focus ({report.focus}/10)</span>
                <input type="range" min={1} max={10} value={report.focus} onChange={(e) => setReport({ ...report, focus: Number(e.target.value) })} />
              </label>
              <label className="wb-kv">
                <span className="wb-kv-label">Pleasantness ({report.pleasantness}/10)</span>
                <input type="range" min={1} max={10} value={report.pleasantness} onChange={(e) => setReport({ ...report, pleasantness: Number(e.target.value) })} />
              </label>
              <div className="wb-kv"><span className="wb-kv-label">Condition Guess</span><span className="mono">{report.conditionGuess}</span></div>
              <div style={{ fontSize: 11.5, color: "var(--color-muted)" }}>{report.participantNote}</div>
            </div>
          </section>
        )}

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Blinded N-of-1 Crossover Series</span>
            <button type="button" className="wb-btn" onClick={() => setUnblinded((u) => !u)}>
              {unblinded ? "Conceal Codes" : "Unblind Series"}
            </button>
          </div>
          <div className="wb-panel-body">
            <table className="wb-table tabular">
              <thead>
                <tr>
                  <th>Day</th>
                  <th>Condition</th>
                  <th>α Δ</th>
                  <th>Calm Δ</th>
                </tr>
              </thead>
              <tbody>
                {session.nOf1Series.map((row) => (
                  <tr key={row.sessionId}>
                    <td className="mono">{row.dateLabel}</td>
                    <td>{unblinded ? row.trueCondition : row.neutralCode}</td>
                    <td className="mono">{row.alphaBaselineDeltaPct > 0 ? `+${row.alphaBaselineDeltaPct}%` : `${row.alphaBaselineDeltaPct}%`}</td>
                    <td className="mono">+{row.calmnessChange.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ fontSize: 11, color: "var(--color-muted)" }}>
              First-class single-researcher crossover: neutral text coloring (never green/red good/bad encoding for EEG power changes).
            </div>
          </div>
        </section>
      </div>

      {/* Central Column: Stereo Audio Canvas + EEG Timeline + Spectral/Aperiodic Panel */}
      <div className="wb-col">
        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Audio Stimulus &amp; Condition Timeline — {unblinded ? "Binaural 400/407 Hz" : `Neutral Code ${session.neutralConditionCode}`}</span>
            <label style={{ fontSize: 11.5 }}>
              <input type="checkbox" checked={showSpectrogram} onChange={(e) => setShowSpectrogram(e.target.checked)} /> Spectrogram
            </label>
          </div>
          <div className="wb-panel-body">
            <AudioCanvas
              timestampsS={session.audioTimestampsS}
              waveformLeft={session.waveformLeft}
              waveformRight={session.waveformRight}
              stages={stages}
              cursorS={cursorS}
              onSeek={setCursorS}
              showSpectrogram={showSpectrogram}
            />
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span className="mono tabular" style={{ minWidth: 96 }}>
                t = {cursorS.toFixed(1)}s / {totalS.toFixed(0)}s
              </span>
              <input
                type="range"
                min={0}
                max={totalS}
                step={0.1}
                value={cursorS}
                onChange={(e) => setCursorS(Number(e.target.value))}
                style={{ flex: 1 }}
                aria-label="Audio and EEG synchronized review scrubber"
              />
            </div>
          </div>
        </section>

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>EEG Timeline — Muse MU-02 (TP9/AF7/AF8/TP10 · 256 Hz)</span>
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

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>EEG Welch PSD &amp; Exploratory 1/f Decomposition</span>
            <label style={{ fontSize: 11.5 }}>
              <input type="checkbox" checked={showAperiodicFit} onChange={(e) => setShowAperiodicFit(e.target.checked)} /> Overlay specparam 1/f fit (exploratory)
            </label>
          </div>
          <div className="wb-panel-body">
            <SpectralPlot spectral={session.spectral} showAperiodicFit={showAperiodicFit} />
          </div>
        </section>
      </div>

      {/* Right Context-Sensitive Inspector */}
      <div className="wb-col">
        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>{mode === "prepare" ? "Stage & Synthesis Editor" : "Stimulus Inspector"}</span>
            <span className="wb-section-tag">{s.layers.recorded}</span>
          </div>
          <div className="wb-panel-body">
            {mode === "prepare" ? (
              <>
                <label style={{ fontSize: 12 }}>
                  Stimulus Type
                  <select
                    className="wb-select"
                    value={selectedStage.stimulusKind}
                    onChange={(e) => updateStage({ stimulusKind: e.target.value as AudioStimulusKind })}
                  >
                    <option value="binaural">Binaural Beat (L/R separate ears)</option>
                    <option value="monaural_physical_beat">Monaural / Physical Beat (Active Control)</option>
                    <option value="sinusoidal_am">Sinusoidal Amplitude Modulation</option>
                    <option value="nonbeat_control">Nonbeat Control Tone / Silence</option>
                  </select>
                </label>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                  <label style={{ fontSize: 12 }}>
                    Left Hz
                    <input
                      type="number"
                      className="wb-input tabular"
                      value={selectedStage.leftCarrierHz}
                      onChange={(e) => updateStage({ leftCarrierHz: Number(e.target.value) })}
                    />
                  </label>
                  <label style={{ fontSize: 12 }}>
                    Beat Δ Hz
                    <input
                      type="number"
                      className="wb-input tabular"
                      value={selectedStage.beatHz}
                      onChange={(e) =>
                        updateStage({
                          beatHz: Number(e.target.value),
                          rightCarrierHz: selectedStage.leftCarrierHz + Number(e.target.value),
                        })
                      }
                    />
                  </label>
                </div>
                <label style={{ fontSize: 12 }}>
                  Ambient Layer (Independent Factor)
                  <select
                    className="wb-select"
                    value={selectedStage.ambientLayer}
                    onChange={(e) => updateStage({ ambientLayer: e.target.value as typeof selectedStage.ambientLayer })}
                  >
                    <option value="none">None</option>
                    <option value="pink_noise">Matched Pink Noise</option>
                    <option value="brown_noise">Matched Brown Noise</option>
                  </select>
                </label>
                <label style={{ fontSize: 12, display: "flex", gap: 6, alignItems: "center" }}>
                  <input
                    type="checkbox"
                    checked={selectedStage.narrationLayer}
                    onChange={(e) => updateStage({ narrationLayer: e.target.checked })}
                  />
                  Include separate versioned original narration layer
                </label>
              </>
            ) : (
              <>
                <div className="wb-kv"><span className="wb-kv-label">Condition Code</span><span className="mono">{session.neutralConditionCode}</span></div>
                <div className="wb-kv"><span className="wb-kv-label">Stimulus Type</span><span className="mono">{unblinded ? selectedStage.stimulusKind : "concealed (blinded)"}</span></div>
                <div className="wb-kv"><span className="wb-kv-label">Carriers (L / R)</span><span className="mono">{selectedStage.leftCarrierHz} / {selectedStage.rightCarrierHz} Hz</span></div>
                <div className="wb-kv"><span className="wb-kv-label">Nominal Level</span><span className="mono">{selectedStage.levelDbfs} dBFS (≠ SPL)</span></div>
                <div className="wb-kv"><span className="wb-kv-label">Underflows</span><span className="mono">{session.callbackUnderflows}</span></div>
              </>
            )}
          </div>
        </section>

        <section className="wb-panel">
          <div className="wb-panel-head">
            <span>Band Power (Exposure vs. Baseline)</span>
            <span className="wb-section-tag">{s.layers.derived}</span>
          </div>
          <div className="wb-panel-body tabular">
            {session.spectral.bandPowerSummary.map((b) => (
              <div key={b.band} className="wb-kv">
                <span className="wb-kv-label">{b.band} ({b.rangeHz})</span>
                <span className="mono">
                  {b.absolutePower.toFixed(1)} uV² ({b.baselineDeltaPct >= 0 ? `+${b.baselineDeltaPct}%` : `${b.baselineDeltaPct}%`})
                </span>
              </div>
            ))}
            <div style={{ fontSize: 11, color: "var(--color-muted)" }}>
              Neutral display: physiological band shifts are descriptive only, not mental-state or entrainment proof.
            </div>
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
              aria-label="Hemiscope researcher notes"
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
