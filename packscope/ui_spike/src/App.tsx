// SPDX-License-Identifier: Apache-2.0
import React, { useEffect, useMemo, useState } from "react";
import { HemiscopeWorkspace } from "./apps/hemiscope/HemiscopeWorkspace";
import { PackScopeWorkspace } from "./apps/packscope/PackScopeWorkspace";
import { WorkbenchShell } from "./components/WorkbenchShell";
import type {
  AppId,
  EngineInfo,
  HemiscopeSession,
  PackScopeSession,
  WorkbenchEngine,
  WorkbenchMode,
} from "./engine/contract";
import { resolveWorkbenchEngine } from "./engine/pywebviewProvider";
import { SyntheticWorkbenchEngine } from "./engine/syntheticProvider";

function resolveInitialApp(): { app: AppId; standalone: boolean } {
  if (typeof document !== "undefined") {
    const bodyApp = document.body.dataset.app;
    if (bodyApp === "packscope" || bodyApp === "hemiscope") {
      return { app: bodyApp, standalone: true };
    }
  }
  if (typeof window !== "undefined") {
    const param = new URLSearchParams(window.location.search).get("app");
    if (param === "packscope" || param === "hemiscope") {
      return { app: param, standalone: false };
    }
  }
  return { app: "packscope", standalone: false };
}

export const App: React.FC = () => {
  const initial = useMemo(() => resolveInitialApp(), []);
  const [preferSynthetic, setPreferSynthetic] = useState(false);
  const [engine, setEngine] = useState<WorkbenchEngine>(() => new SyntheticWorkbenchEngine());
  const [hasLocalEngine, setHasLocalEngine] = useState(false);
  const [appId, setAppId] = useState<AppId>(initial.app);
  const [mode, setMode] = useState<WorkbenchMode>("review");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [engineInfo, setEngineInfo] = useState<EngineInfo>({
    transport: "synthetic",
    dataMode: "synthetic",
    hardwareConnected: false,
  });
  const [packSession, setPackSession] = useState<PackScopeSession | null>(null);
  const [hemiSession, setHemiSession] = useState<HemiscopeSession | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    let cancelled = false;
    void resolveWorkbenchEngine(preferSynthetic).then(async (resolved) => {
      if (cancelled) return;
      setEngine(resolved);
      const info = await resolved.getEngineInfo();
      if (cancelled) return;
      if (info.transport === "http" || info.transport === "pywebview") {
        setHasLocalEngine(true);
      }
      setEngineInfo(info);
      const [ps, hs] = await Promise.all([
        resolved.loadPackScopeSession(),
        resolved.loadHemiscopeSession(),
      ]);
      if (cancelled) return;
      setPackSession(ps);
      setHemiSession(hs);
    });
    return () => {
      cancelled = true;
    };
  }, [preferSynthetic]);

  const sourceToggle = hasLocalEngine ? (
    <button
      type="button"
      className="wb-btn"
      onClick={() => setPreferSynthetic((v) => !v)}
      title="Switch between local Python engine recordings and browser-only synthetic fixtures"
    >
      {preferSynthetic ? "Source: Browser Synthetic" : "Source: Python Engine"}
    </button>
  ) : null;

  if (appId === "packscope" && packSession) {
    return (
      <WorkbenchShell
        appId="packscope"
        standalone={initial.standalone}
        onSwitchApp={setAppId}
        studyName={packSession.studyName}
        provenance={packSession.provenance}
        mode={mode}
        onModeChange={setMode}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
        drawerOpen={drawerOpen}
        onToggleDrawer={() => setDrawerOpen((o) => !o)}
        transport={engineInfo.transport}
        statusChips={
          <>
            {sourceToggle}
            <span className="wb-pill wb-pill--ok">Held-Out Calibrated</span>
            <span className="wb-pill wb-pill--warn">Tier 1 Timing</span>
          </>
        }
      >
        <PackScopeWorkspace
          session={packSession}
          mode={mode}
          onModeChange={setMode}
          onSaveNote={(text) => void engine.saveResearcherNote(packSession.provenance.sessionId, text)}
        />
      </WorkbenchShell>
    );
  }

  if (appId === "hemiscope" && hemiSession) {
    return (
      <WorkbenchShell
        appId="hemiscope"
        standalone={initial.standalone}
        onSwitchApp={setAppId}
        studyName={hemiSession.studyName}
        provenance={hemiSession.provenance}
        mode={mode}
        onModeChange={setMode}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
        drawerOpen={drawerOpen}
        onToggleDrawer={() => setDrawerOpen((o) => !o)}
        transport={engineInfo.transport}
        statusChips={
          <>
            {sourceToggle}
            <span className="wb-pill wb-pill--ok">Stereo L/R Verified</span>
            <span className="wb-pill wb-pill--warn">Tier 1 Timing</span>
          </>
        }
      >
        <HemiscopeWorkspace
          session={hemiSession}
          mode={mode}
          onModeChange={setMode}
          onSaveNote={(text) => void engine.saveResearcherNote(hemiSession.provenance.sessionId, text)}
        />
      </WorkbenchShell>
    );
  }

  return <div style={{ padding: 24, color: "var(--color-muted)" }}>Loading workbench session...</div>;
};
