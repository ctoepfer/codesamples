// SPDX-License-Identifier: Apache-2.0
import React, { useEffect, useMemo, useState } from "react";
import { HemiscopeWorkspace } from "./apps/hemiscope/HemiscopeWorkspace";
import { PackScopeWorkspace } from "./apps/packscope/PackScopeWorkspace";
import { WorkbenchShell } from "./components/WorkbenchShell";
import type { AppId, EngineInfo, HemiscopeSession, PackScopeSession, WorkbenchMode } from "./engine/contract";
import { createWorkbenchEngine } from "./engine/pywebviewProvider";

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
  const engine = useMemo(() => createWorkbenchEngine(), []);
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
    void engine.getEngineInfo().then(setEngineInfo);
    void engine.loadPackScopeSession().then(setPackSession);
    void engine.loadHemiscopeSession().then(setHemiSession);
  }, [engine]);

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

  return <div style={{ padding: 24, color: "var(--color-muted)" }}>Loading synthetic workbench fixtures...</div>;
};
