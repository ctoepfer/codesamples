// SPDX-License-Identifier: Apache-2.0
import { afterEach, describe, expect, it, vi } from "vitest";
import { HttpWorkbenchEngine, probeHttpWorkbenchEngine } from "./httpProvider";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("HttpWorkbenchEngine", () => {
  it("maps /api/engine-info and posts researcher notes over same-origin HTTP", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/engine-info")) {
        return new Response(
          JSON.stringify({
            transport: "http",
            data_mode: "recorded",
            hardware_connected: false,
            python_version: "3.12.3",
            available_sessions: [],
          }),
          { status: 200, headers: { "content-type": "application/json" } },
        );
      }
      if (url.endsWith("/api/notes") && init?.method === "POST") {
        return new Response(JSON.stringify({ saved: true }), {
          status: 200,
          headers: { "content-type": "application/json" },
        });
      }
      return new Response("not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    const probed = await probeHttpWorkbenchEngine("http://127.0.0.1:9999");
    expect(probed).toBeInstanceOf(HttpWorkbenchEngine);
    const info = await probed!.getEngineInfo();
    expect(info.transport).toBe("http");
    expect(info.dataMode).toBe("recorded");
    expect(info.hardwareConnected).toBe(false);

    const saved = await probed!.saveResearcherNote("ps-engine-001", "hello");
    expect(saved.saved).toBe(true);
  });

  it("returns null cleanly when /api/engine-info is unavailable (static preview fallback)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("<html>404</html>", { status: 404, headers: { "content-type": "text/html" } })),
    );
    const probed = await probeHttpWorkbenchEngine();
    expect(probed).toBeNull();
  });
});
