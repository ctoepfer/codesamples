// SPDX-License-Identifier: Apache-2.0
import React from "react";
import type { ProvenanceMetadata } from "../engine/contract";

interface ProvenanceDrawerProps {
  open: boolean;
  provenance: ProvenanceMetadata;
  transport: string;
  onClose: () => void;
}

export const ProvenanceDrawer: React.FC<ProvenanceDrawerProps> = ({ open, provenance, transport, onClose }) => {
  if (!open) return null;
  return (
    <section className="wb-drawer" aria-label="Session provenance and timing drawer">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <strong>Session Provenance, Clock Domain &amp; Archive Contracts</strong>
        <button type="button" className="wb-btn" onClick={onClose}>
          Close Drawer
        </button>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 12 }}>
        <div>
          <div className="wb-kv"><span className="wb-kv-label">Session ID</span><span className="mono">{provenance.sessionId}</span></div>
          <div className="wb-kv"><span className="wb-kv-label">Participant</span><span className="mono">{provenance.participantCode}</span></div>
          <div className="wb-kv"><span className="wb-kv-label">Data Origin</span><span className="mono">{provenance.dataOrigin.toUpperCase()} ({transport})</span></div>
          <div className="wb-kv"><span className="wb-kv-label">Archive State</span><span className="mono">{provenance.archiveStatus}</span></div>
        </div>
        <div>
          <div className="wb-kv"><span className="wb-kv-label">Timing Tier</span><span className="mono">{provenance.timingTier}</span></div>
          <div className="wb-kv"><span className="wb-kv-label">Clock Domain</span><span className="mono">{provenance.clockDomain}</span></div>
          <div style={{ fontSize: 11.5, color: "var(--color-muted)", marginTop: 4 }}>{provenance.clockMappingNote}</div>
        </div>
        <div>
          <div className="wb-kv"><span className="wb-kv-label">Device</span><span>{provenance.deviceModel}</span></div>
          <div className="wb-kv"><span className="wb-kv-label">Reference / Units</span><span className="mono">{provenance.reference} · {provenance.units}</span></div>
          <div className="wb-kv"><span className="wb-kv-label">Consent Scopes</span><span className="mono">{provenance.consentScopes.join(", ")}</span></div>
          <div style={{ fontSize: 11.5, color: "var(--color-muted)", marginTop: 4 }}>{provenance.segmentFormatNote}</div>
        </div>
      </div>
    </section>
  );
};
