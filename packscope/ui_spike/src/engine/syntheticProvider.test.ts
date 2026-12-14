// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { SyntheticWorkbenchEngine } from "./syntheticProvider";
import { viridisRgb } from "../theme/colormaps";

describe("SyntheticWorkbenchEngine (D09 spike contracts)", () => {
  it("exposes synthetic non-hardware engine info", async () => {
    const engine = new SyntheticWorkbenchEngine();
    const info = await engine.getEngineInfo();
    expect(info.dataMode).toBe("synthetic");
    expect(info.hardwareConnected).toBe(false);
  });

  it("loads PackScope synthetic session with held-out validation, shelf array, and Muse MU-02 montage", async () => {
    const engine = new SyntheticWorkbenchEngine();
    const session = await engine.loadPackScopeSession();

    expect(session.provenance.dataOrigin).toBe("synthetic");
    expect(session.provenance.timingTier).toBe("tier1_software_block");
    expect(session.gazeOnlyDefault).toBe(true);
    expect(session.calibration.isHeldOutValidated).toBe(true);
    expect(session.calibration.heldOutMedianErrorNorm).toBeGreaterThan(session.calibration.fitMedianErrorNorm);
    expect(session.variants.some((v) => v.kind === "shelf_array")).toBe(true);
    expect(session.eeg.channels.map((c) => c.name)).toEqual(["TP9", "AF7", "AF8", "TP10"]);
    expect(session.eeg.timestampsS.length).toBe(15 * 256);
    expect(session.spectral.freqsHz.length).toBe(177);
  });

  it("loads Hemiscope synthetic session with neutral condition codes, N-of-1 crossover, and 1/f exploratory fit", async () => {
    const engine = new SyntheticWorkbenchEngine();
    const session = await engine.loadHemiscopeSession();

    expect(session.provenance.dataOrigin).toBe("synthetic");
    expect(session.provenance.timingTier).toBe("tier1_software_block");
    expect(session.neutralConditionCode).toMatch(/^C-\d+/);
    expect(session.eeg.channels.map((c) => c.name)).toEqual(["TP9", "AF7", "AF8", "TP10"]);
    expect(session.eeg.timestampsS.length).toBe(20 * 256);
    expect(session.audioTimestampsS.length).toBe(2400);
    expect(session.spectral.aperiodicFitLog10).toBeDefined();
    expect(session.nOf1Series.length).toBeGreaterThanOrEqual(3);
  });

  it("persists researcher notes via the transport-independent interface", async () => {
    const engine = new SyntheticWorkbenchEngine();
    const res = await engine.saveResearcherNote("PS-SYNTH-2026-003", "Updated exploratory observation");
    expect(res.saved).toBe(true);
    const reloaded = await engine.loadPackScopeSession();
    expect(reloaded.researcherNote).toBe("Updated exploratory observation");
  });

  it("provides perceptually uniform Viridis RGB endpoints", () => {
    expect(viridisRgb(0)).toEqual([68, 1, 84]);
    expect(viridisRgb(1)).toEqual([253, 231, 37]);
  });
});
