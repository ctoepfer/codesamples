// SPDX-License-Identifier: Apache-2.0
/**
 * Transport adapter for pywebview (window.pywebview.api).
 * Falls back cleanly to SyntheticWorkbenchEngine when running in a browser or
 * while live measurement endpoints are still synthetic in the D09 spike.
 */

import type { EngineInfo, HemiscopeSession, PackScopeSession, WorkbenchEngine } from "./contract";
import { SyntheticWorkbenchEngine } from "./syntheticProvider";

interface PyWebViewBridge {
  get_engine_info?: () => Promise<{ transport: "pywebview"; data_mode: "synthetic" | "recorded"; hardware_connected: boolean }>;
  save_researcher_note?: (sessionId: string, note: string) => Promise<{ saved: boolean }>;
}

declare global {
  interface Window {
    pywebview?: { api?: PyWebViewBridge };
  }
}

export function createWorkbenchEngine(): WorkbenchEngine {
  const synthetic = new SyntheticWorkbenchEngine();
  const bridge = typeof window !== "undefined" ? window.pywebview?.api : undefined;
  if (!bridge) {
    return synthetic;
  }

  return {
    async getEngineInfo(): Promise<EngineInfo> {
      if (bridge.get_engine_info) {
        const info = await bridge.get_engine_info();
        return {
          transport: info.transport,
          dataMode: info.data_mode,
          hardwareConnected: info.hardware_connected,
        };
      }
      return synthetic.getEngineInfo();
    },
    loadPackScopeSession: (): Promise<PackScopeSession> => synthetic.loadPackScopeSession(),
    loadHemiscopeSession: (): Promise<HemiscopeSession> => synthetic.loadHemiscopeSession(),
    async saveResearcherNote(sessionId: string, note: string): Promise<{ saved: boolean }> {
      await synthetic.saveResearcherNote(sessionId, note);
      if (bridge.save_researcher_note) {
        return bridge.save_researcher_note(sessionId, note);
      }
      return { saved: true };
    },
  };
}
