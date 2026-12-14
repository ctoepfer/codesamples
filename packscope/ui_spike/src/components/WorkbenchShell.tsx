// SPDX-License-Identifier: Apache-2.0
import React from "react";
import type { AppId, ProvenanceMetadata, WorkbenchMode } from "../engine/contract";
import { useStrings } from "../i18n/useStrings";
import { AlertIcon, DrawerIcon, HemiscopeIcon, PackScopeIcon } from "./Icons";
import { ProvenanceDrawer } from "./ProvenanceDrawer";

interface WorkbenchShellProps {
  appId: AppId;
  standalone: boolean;
  onSwitchApp: (app: AppId) => void;
  studyName: string;
  provenance: ProvenanceMetadata;
  mode: WorkbenchMode;
  onModeChange: (mode: WorkbenchMode) => void;
  theme: "dark" | "light";
  onToggleTheme: () => void;
  drawerOpen: boolean;
  onToggleDrawer: () => void;
  transport: string;
  statusChips: React.ReactNode;
  children: React.ReactNode;
}

export const WorkbenchShell: React.FC<WorkbenchShellProps> = ({
  appId,
  standalone,
  onSwitchApp,
  studyName,
  provenance,
  mode,
  onModeChange,
  theme,
  onToggleTheme,
  drawerOpen,
  onToggleDrawer,
  transport,
  statusChips,
  children,
}) => {
  const s = useStrings();

  return (
    <div className="wb-root">
      <div className="wb-synthetic-banner" role="status">
        <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
          <AlertIcon />{" "}
          {provenance.dataOrigin === "recorded"
            ? "LOCAL PYTHON ENGINE ARCHIVE — Verified .npy + JSONL session (no live hardware connected)"
            : s.banner.synthetic}
        </span>
        <span className="mono" title={s.banner.tier1Detail}>
          {s.banner.tier1}
        </span>
      </div>

      <header className="wb-header">
        <div className="wb-header-group">
          <div className="wb-brand">
            {appId === "packscope" ? <PackScopeIcon /> : <HemiscopeIcon />}
            <span>{appId === "packscope" ? s.apps.packscope : s.apps.hemiscope}</span>
          </div>

          {!standalone && (
            <div className="wb-mode-bar" role="group" aria-label="Switch standalone prototype">
              <button
                type="button"
                className="wb-mode-btn"
                aria-pressed={appId === "packscope"}
                onClick={() => onSwitchApp("packscope")}
              >
                PackScope
              </button>
              <button
                type="button"
                className="wb-mode-btn"
                aria-pressed={appId === "hemiscope"}
                onClick={() => onSwitchApp("hemiscope")}
              >
                Hemiscope
              </button>
            </div>
          )}

          <span style={{ color: "var(--color-muted)" }}>|</span>
          <strong style={{ fontSize: 13 }}>{studyName}</strong>
          <span className="mono" style={{ color: "var(--color-muted)" }}>
            {provenance.participantCode} · {provenance.sessionId}
          </span>
        </div>

        <div className="wb-header-group">
          <div className="wb-mode-bar" role="group" aria-label="Workbench mode">
            {(["prepare", "run", "review"] as const).map((m) => (
              <button
                key={m}
                type="button"
                className="wb-mode-btn"
                aria-pressed={mode === m}
                onClick={() => onModeChange(m)}
              >
                {s.modes[m]}
              </button>
            ))}
          </div>

          {statusChips}

          <button type="button" className="wb-btn" onClick={onToggleDrawer} aria-expanded={drawerOpen}>
            <DrawerIcon /> {s.actions.provenance}
          </button>

          <button type="button" className="wb-btn" onClick={onToggleTheme}>
            {theme === "dark" ? s.actions.themeLight : s.actions.themeDark}
          </button>
        </div>
      </header>

      {children}

      <ProvenanceDrawer
        open={drawerOpen}
        provenance={provenance}
        transport={transport}
        onClose={onToggleDrawer}
      />

      <footer className="wb-footer">
        <span>
          Device: <strong>{provenance.deviceModel}</strong> · Units: <span className="mono">{provenance.units}</span>
        </span>
        <span className="mono">
          Transport: {transport} · Archive: {provenance.archiveStatus} · Timing: {provenance.timingTier}
        </span>
      </footer>
    </div>
  );
};
