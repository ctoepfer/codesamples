// SPDX-License-Identifier: Apache-2.0
/**
 * Same-origin local HTTP transport adapter for WorkbenchHttpServer (127.0.0.1).
 * Keeps the React/TS presentation layer transport-independent across HTTP, pywebview,
 * and future Tauri 2 IPC.
 */

import type {
  AppId,
  EngineInfo,
  HemiscopeSession,
  PackScopeSession,
  SessionListItem,
  WorkbenchEngine,
} from "./contract";

interface RawEngineInfo {
  transport: "http" | "pywebview" | "synthetic";
  data_mode: "synthetic" | "recorded";
  hardware_connected: boolean;
  python_version?: string;
  available_sessions?: SessionListItem[];
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  const contentType = response.headers.get("content-type") ?? "";
  if (!response.ok || !contentType.includes("application/json")) {
    throw new Error(`Workbench HTTP API error (${response.status}) at ${url}`);
  }
  return (await response.json()) as T;
}

export class HttpWorkbenchEngine implements WorkbenchEngine {
  private readonly baseUrl: string;

  constructor(baseUrl = "") {
    this.baseUrl = baseUrl.replace(/\/$/, "");
  }

  async getEngineInfo(): Promise<EngineInfo> {
    const raw = await fetchJson<RawEngineInfo>(`${this.baseUrl}/api/engine-info`);
    return {
      transport: raw.transport,
      dataMode: raw.data_mode,
      hardwareConnected: raw.hardware_connected,
      pythonVersion: raw.python_version,
      availableSessions: raw.available_sessions ?? [],
    };
  }

  async listSessions(appId?: AppId): Promise<SessionListItem[]> {
    const qs = appId ? `?app=${encodeURIComponent(appId)}` : "";
    const res = await fetchJson<{ sessions: SessionListItem[] }>(`${this.baseUrl}/api/sessions${qs}`);
    return res.sessions;
  }

  async loadPackScopeSession(sessionId?: string): Promise<PackScopeSession> {
    const qs = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    return fetchJson<PackScopeSession>(`${this.baseUrl}/api/packscope/session${qs}`);
  }

  async loadHemiscopeSession(sessionId?: string): Promise<HemiscopeSession> {
    const qs = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    return fetchJson<HemiscopeSession>(`${this.baseUrl}/api/hemiscope/session${qs}`);
  }

  async saveResearcherNote(sessionId: string, note: string): Promise<{ saved: boolean }> {
    return fetchJson<{ saved: boolean }>(`${this.baseUrl}/api/notes`, {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId, note }),
    });
  }
}

export async function probeHttpWorkbenchEngine(baseUrl = ""): Promise<HttpWorkbenchEngine | null> {
  if (typeof fetch !== "function") {
    return null;
  }
  const candidate = new HttpWorkbenchEngine(baseUrl);
  try {
    const info = await candidate.getEngineInfo();
    if (info.transport === "http") {
      return candidate;
    }
    return null;
  } catch {
    return null;
  }
}
