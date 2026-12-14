// SPDX-License-Identifier: Apache-2.0
/**
 * Transport resolver for PackScope and Hemiscope workbenches.
 * Resolution order:
 *   1. pywebview js_api (window.pywebview.api)
 *   2. Same-origin local Python HTTP server (/api/engine-info)
 *   3. Browser SyntheticWorkbenchEngine fallback
 */

import type {
  AppId,
  EngineInfo,
  HemiscopeSession,
  PackScopeSession,
  SessionListItem,
  WorkbenchEngine,
} from "./contract";
import { probeHttpWorkbenchEngine } from "./httpProvider";
import { SyntheticWorkbenchEngine } from "./syntheticProvider";

interface PyWebViewBridge {
  get_engine_info?: () => Promise<{
    transport: "pywebview";
    data_mode: "synthetic" | "recorded";
    hardware_connected: boolean;
    python_version?: string;
    available_sessions?: SessionListItem[];
  }>;
  list_sessions?: (appId?: string) => Promise<SessionListItem[]>;
  load_packscope_session?: (sessionId?: string) => Promise<PackScopeSession>;
  load_hemiscope_session?: (sessionId?: string) => Promise<HemiscopeSession>;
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
          pythonVersion: info.python_version,
          availableSessions: info.available_sessions ?? [],
        };
      }
      return synthetic.getEngineInfo();
    },
    async listSessions(appId?: AppId): Promise<SessionListItem[]> {
      if (bridge.list_sessions) {
        return bridge.list_sessions(appId);
      }
      return [];
    },
    loadPackScopeSession: (sessionId?: string): Promise<PackScopeSession> =>
      bridge.load_packscope_session ? bridge.load_packscope_session(sessionId) : synthetic.loadPackScopeSession(),
    loadHemiscopeSession: (sessionId?: string): Promise<HemiscopeSession> =>
      bridge.load_hemiscope_session ? bridge.load_hemiscope_session(sessionId) : synthetic.loadHemiscopeSession(),
    async saveResearcherNote(sessionId: string, note: string): Promise<{ saved: boolean }> {
      await synthetic.saveResearcherNote(sessionId, note);
      if (bridge.save_researcher_note) {
        return bridge.save_researcher_note(sessionId, note);
      }
      return { saved: true };
    },
  };
}

export async function resolveWorkbenchEngine(preferSynthetic = false): Promise<WorkbenchEngine> {
  if (preferSynthetic) {
    return new SyntheticWorkbenchEngine();
  }
  if (typeof window !== "undefined" && window.pywebview?.api) {
    return createWorkbenchEngine();
  }
  const httpEngine = await probeHttpWorkbenchEngine();
  if (httpEngine) {
    return httpEngine;
  }
  return new SyntheticWorkbenchEngine();
}
