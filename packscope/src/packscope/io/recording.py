# SPDX-License-Identifier: Apache-2.0
"""Crash-recoverable session recording and deterministic offline replay.

Implements the three shared storage/runtime contracts for PackScope and Hemiscope:
1. Versioned atomic ``manifest.json`` with explicit Tier 1 / Tier 2 timing qualification.
2. Chunked atomic ``.npy`` (``<f8``, ``allow_pickle=False``) binary EEG segments with SHA-256 digests.
3. Append-only ``events.jsonl`` (experimental events + ``ClockSyncObservation`` drift records)
   and optional append-only ``gaze.jsonl``.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, TextIO

import numpy as np
import numpy.typing as npt

from packscope import __version__ as PACKAGE_VERSION
from packscope.errors import ConfigurationError
from packscope.models import ChannelRole, ClockDomain, ClockSyncObservation, EegFrame, GazeSample
from packscope.privacy import ConsentScope, SessionConsent, atomic_write_json, authorize_capture

MANIFEST_SCHEMA_VERSION = 1


class TimingTier(StrEnum):
    """Explicit timing qualification separating exploratory block timing from hardware-verified timing."""

    TIER1_SOFTWARE_BLOCK = "tier1_software_block"
    TIER2_HARDWARE_VERIFIED = "tier2_hardware_verified"


class RecordingStatus(StrEnum):
    """Lifecycle status of a recorded session directory; crash recovery never auto-finalizes."""

    RECORDING = "recording"
    FINALIZED = "finalized"
    INTERRUPTED = "interrupted"


class SegmentFormat(StrEnum):
    """Declared binary segment encoding stored in manifest.json."""

    NPY_CHUNKED = "npy_chunked"


class EventPhase(StrEnum):
    """Lifecycle phase of an experimental or timing event in events.jsonl."""

    PLANNED = "planned"
    REQUESTED = "requested"
    RENDERED = "rendered"
    OBSERVED = "observed"


def _validate_utc_iso8601(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{field_name} must be a non-empty UTC ISO-8601 timestamp.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise ConfigurationError(f"{field_name} must be a valid ISO-8601 timestamp.") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise ConfigurationError(f"{field_name} must specify UTC.")
    return value


def _validate_json_finite(payload: Any, field_name: str) -> Any:
    try:
        text = json.dumps(payload, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ConfigurationError(f"{field_name} must be JSON-serializable with finite values only: {error}") from error
    return json.loads(text)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65_536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_session_relative(session_dir: Path, relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ConfigurationError("Relative archive path must be a non-empty string.")
    rel = Path(relative_path)
    if rel.is_absolute():
        raise ConfigurationError(f"Archive paths must be relative, got '{relative_path}'.")
    base = session_dir.resolve()
    target = (base / rel).resolve()
    try:
        target.relative_to(base)
    except ValueError as error:
        raise ConfigurationError(f"Archive path escapes session directory: '{relative_path}'.") from error
    return target


def _atomic_write_npy(destination: Path, array: npt.NDArray[np.float64]) -> str:
    """Atomically write a C-contiguous <f8 .npy array and return its SHA-256 hex digest."""
    contiguous = np.ascontiguousarray(array, dtype="<f8")
    if not np.all(np.isfinite(contiguous)):
        raise ConfigurationError("Binary recording segments cannot contain NaN or infinite values.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            delete=False,
            dir=destination.parent,
            suffix=".tmp",
        ) as temporary:
            temporary_path = Path(temporary.name)
            np.save(temporary, contiguous, allow_pickle=False)
            temporary.flush()
            os.fsync(temporary.fileno())
        digest = _sha256_file(temporary_path)
        os.replace(temporary_path, destination)
        temporary_path = None
        return digest
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _load_verified_npy(
    path: Path,
    *,
    expected_sha256: str | None = None,
    expected_ndim: int | None = None,
    expected_shape: tuple[int, ...] | None = None,
) -> npt.NDArray[np.float64]:
    if not path.is_file():
        raise ConfigurationError(f"Missing binary segment file: {path.name}")
    if expected_sha256 is not None:
        actual = _sha256_file(path)
        if actual != expected_sha256:
            raise ConfigurationError(
                f"SHA-256 integrity mismatch for {path.name}: expected {expected_sha256[:12]}..., "
                f"got {actual[:12]}..."
            )
    try:
        array = np.load(path, allow_pickle=False)
    except (OSError, ValueError) as error:
        raise ConfigurationError(f"Corrupted or unreadable .npy segment {path.name}: {error}") from error
    if not isinstance(array, np.ndarray) or array.dtype != np.dtype("<f8"):
        raise ConfigurationError(f"Segment {path.name} must have little-endian float64 (<f8) dtype.")
    if expected_ndim is not None and array.ndim != expected_ndim:
        raise ConfigurationError(f"Segment {path.name} expected ndim={expected_ndim}, got {array.ndim}.")
    if expected_shape is not None and array.shape != expected_shape:
        raise ConfigurationError(f"Segment {path.name} expected shape {expected_shape}, got {array.shape}.")
    if not np.all(np.isfinite(array)):
        raise ConfigurationError(f"Segment {path.name} contains non-finite values.")
    out = np.array(array, dtype=np.float64, copy=True)
    out.setflags(write=False)
    return out


@dataclass(frozen=True, slots=True)
class PhysicalTimingQualification:
    """Hardware-verified timing evidence required to qualify a recording as Tier 2."""

    probe_method: str
    route_description: str
    measured_at_utc: str
    mean_bias_ms: float
    jitter_sd_ms: float
    p95_abs_error_ms: float
    p99_abs_error_ms: float
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.probe_method, str) or not self.probe_method.strip():
            raise ConfigurationError("probe_method is required for Tier 2 timing qualification.")
        if not isinstance(self.route_description, str) or not self.route_description.strip():
            raise ConfigurationError("route_description is required for Tier 2 timing qualification.")
        _validate_utc_iso8601(self.measured_at_utc, "measured_at_utc")
        for name, val in (
            ("mean_bias_ms", self.mean_bias_ms),
            ("jitter_sd_ms", self.jitter_sd_ms),
            ("p95_abs_error_ms", self.p95_abs_error_ms),
            ("p99_abs_error_ms", self.p99_abs_error_ms),
        ):
            if isinstance(val, bool) or not np.isfinite(val):
                raise ConfigurationError(f"{name} must be a finite number.")
        if self.jitter_sd_ms < 0 or self.p95_abs_error_ms < 0 or self.p99_abs_error_ms < self.p95_abs_error_ms:
            raise ConfigurationError("Timing jitter/percentiles must be non-negative with p99 >= p95.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "probe_method": self.probe_method,
            "route_description": self.route_description,
            "measured_at_utc": self.measured_at_utc,
            "mean_bias_ms": float(self.mean_bias_ms),
            "jitter_sd_ms": float(self.jitter_sd_ms),
            "p95_abs_error_ms": float(self.p95_abs_error_ms),
            "p99_abs_error_ms": float(self.p99_abs_error_ms),
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> PhysicalTimingQualification:
        return cls(
            probe_method=str(raw["probe_method"]),
            route_description=str(raw["route_description"]),
            measured_at_utc=str(raw["measured_at_utc"]),
            mean_bias_ms=float(raw["mean_bias_ms"]),
            jitter_sd_ms=float(raw["jitter_sd_ms"]),
            p95_abs_error_ms=float(raw["p95_abs_error_ms"]),
            p99_abs_error_ms=float(raw["p99_abs_error_ms"]),
            notes=str(raw.get("notes", "")),
        )


@dataclass(frozen=True, slots=True)
class DeviceDescriptor:
    """Recorded hardware/acquisition metadata for one sensor stream in a session."""

    source: str
    device_id: str
    model: str
    route: str
    channel_names: tuple[str, ...]
    channel_roles: tuple[ChannelRole, ...]
    units: str
    nominal_sampling_rate_hz: float
    reference: str = ""
    firmware: str = ""

    def __post_init__(self) -> None:
        for name, val in (
            ("source", self.source),
            ("device_id", self.device_id),
            ("model", self.model),
            ("route", self.route),
            ("units", self.units),
        ):
            if not isinstance(val, str) or not val.strip():
                raise ConfigurationError(f"DeviceDescriptor.{name} must be a non-empty string.")
        if not self.channel_names or len(self.channel_names) != len(self.channel_roles):
            raise ConfigurationError("DeviceDescriptor channel_names and channel_roles must be non-empty and aligned.")
        if isinstance(self.nominal_sampling_rate_hz, bool) or not np.isfinite(self.nominal_sampling_rate_hz):
            raise ConfigurationError("nominal_sampling_rate_hz must be finite.")
        if self.nominal_sampling_rate_hz <= 0.0:
            raise ConfigurationError("nominal_sampling_rate_hz must be positive.")
        object.__setattr__(self, "channel_names", tuple(self.channel_names))
        object.__setattr__(self, "channel_roles", tuple(ChannelRole(r) for r in self.channel_roles))

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "device_id": self.device_id,
            "model": self.model,
            "route": self.route,
            "channel_names": list(self.channel_names),
            "channel_roles": [r.value for r in self.channel_roles],
            "units": self.units,
            "nominal_sampling_rate_hz": float(self.nominal_sampling_rate_hz),
            "reference": self.reference,
            "firmware": self.firmware,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> DeviceDescriptor:
        return cls(
            source=str(raw["source"]),
            device_id=str(raw["device_id"]),
            model=str(raw["model"]),
            route=str(raw["route"]),
            channel_names=tuple(raw["channel_names"]),
            channel_roles=tuple(ChannelRole(r) for r in raw["channel_roles"]),
            units=str(raw["units"]),
            nominal_sampling_rate_hz=float(raw["nominal_sampling_rate_hz"]),
            reference=str(raw.get("reference", "")),
            firmware=str(raw.get("firmware", "")),
        )


@dataclass(frozen=True, slots=True)
class SessionEvent:
    """One append-only event or clock observation entry in events.jsonl."""

    event_id: str
    event_type: str
    phase: EventPhase
    clock_domain: str
    timestamp_s: float
    host_monotonic_s: float
    trial_id: str | None = None
    payload: Mapping[str, Any] = field(default_factory=dict)
    wall_time_utc: str = ""
    sequence_number: int = 0

    def __post_init__(self) -> None:
        if any(not isinstance(v, str) or not v.strip() for v in (self.event_id, self.event_type, self.clock_domain)):
            raise ConfigurationError("SessionEvent event_id, event_type, and clock_domain must be non-empty strings.")
        phase = EventPhase(self.phase)
        if any(isinstance(v, bool) or not np.isfinite(v) for v in (self.timestamp_s, self.host_monotonic_s)):
            raise ConfigurationError("SessionEvent timestamps must be finite numbers.")
        if type(self.sequence_number) is not int or self.sequence_number < 0:
            raise ConfigurationError("SessionEvent sequence_number must be a non-negative integer.")
        wall = self.wall_time_utc or datetime.now(UTC).isoformat()
        _validate_utc_iso8601(wall, "wall_time_utc")
        safe_payload = _validate_json_finite(dict(self.payload), "SessionEvent.payload")
        object.__setattr__(self, "phase", phase)
        object.__setattr__(self, "clock_domain", self.clock_domain.strip())
        object.__setattr__(self, "wall_time_utc", wall)
        object.__setattr__(self, "payload", safe_payload)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "phase": self.phase.value,
            "clock_domain": self.clock_domain,
            "timestamp_s": float(self.timestamp_s),
            "host_monotonic_s": float(self.host_monotonic_s),
            "trial_id": self.trial_id,
            "payload": dict(self.payload),
            "wall_time_utc": self.wall_time_utc,
            "sequence_number": self.sequence_number,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> SessionEvent:
        return cls(
            event_id=str(raw["event_id"]),
            event_type=str(raw["event_type"]),
            phase=EventPhase(raw["phase"]),
            clock_domain=str(raw["clock_domain"]),
            timestamp_s=float(raw["timestamp_s"]),
            host_monotonic_s=float(raw["host_monotonic_s"]),
            trial_id=None if raw.get("trial_id") is None else str(raw["trial_id"]),
            payload=dict(raw.get("payload", {})),
            wall_time_utc=str(raw["wall_time_utc"]),
            sequence_number=int(raw["sequence_number"]),
        )


@dataclass(frozen=True, slots=True)
class EegSegmentRecord:
    """Manifest entry describing one committed atomic .npy EEG segment."""

    segment_id: str
    samples_file: str
    samples_sha256: str
    timestamps_file: str
    timestamps_sha256: str
    channel_names: tuple[str, ...]
    channel_roles: tuple[ChannelRole, ...]
    units: str
    sampling_rate_hz: float
    sample_count: int
    start_time_s: float
    end_time_s: float
    clock_domain: str
    source: str
    device_id: str
    raw_timestamps_file: str | None = None
    raw_timestamps_sha256: str | None = None
    quality_flags: tuple[str, ...] = ()
    metadata: Mapping[str, str | int | float | bool] = field(default_factory=dict)
    host_received_monotonic_s: float | None = None
    close_reason: str = "chunk_limit"

    def to_dict(self) -> dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "samples_file": self.samples_file,
            "samples_sha256": self.samples_sha256,
            "timestamps_file": self.timestamps_file,
            "timestamps_sha256": self.timestamps_sha256,
            "raw_timestamps_file": self.raw_timestamps_file,
            "raw_timestamps_sha256": self.raw_timestamps_sha256,
            "channel_names": list(self.channel_names),
            "channel_roles": [r.value for r in self.channel_roles],
            "units": self.units,
            "sampling_rate_hz": float(self.sampling_rate_hz),
            "sample_count": self.sample_count,
            "start_time_s": float(self.start_time_s),
            "end_time_s": float(self.end_time_s),
            "clock_domain": self.clock_domain,
            "source": self.source,
            "device_id": self.device_id,
            "quality_flags": list(self.quality_flags),
            "metadata": dict(self.metadata),
            "host_received_monotonic_s": self.host_received_monotonic_s,
            "close_reason": self.close_reason,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> EegSegmentRecord:
        return cls(
            segment_id=str(raw["segment_id"]),
            samples_file=str(raw["samples_file"]),
            samples_sha256=str(raw["samples_sha256"]),
            timestamps_file=str(raw["timestamps_file"]),
            timestamps_sha256=str(raw["timestamps_sha256"]),
            raw_timestamps_file=raw.get("raw_timestamps_file"),
            raw_timestamps_sha256=raw.get("raw_timestamps_sha256"),
            channel_names=tuple(raw["channel_names"]),
            channel_roles=tuple(ChannelRole(r) for r in raw["channel_roles"]),
            units=str(raw["units"]),
            sampling_rate_hz=float(raw["sampling_rate_hz"]),
            sample_count=int(raw["sample_count"]),
            start_time_s=float(raw["start_time_s"]),
            end_time_s=float(raw["end_time_s"]),
            clock_domain=str(raw["clock_domain"]),
            source=str(raw["source"]),
            device_id=str(raw["device_id"]),
            quality_flags=tuple(raw.get("quality_flags", ())),
            metadata=dict(raw.get("metadata", {})),
            host_received_monotonic_s=raw.get("host_received_monotonic_s"),
            close_reason=str(raw.get("close_reason", "chunk_limit")),
        )


@dataclass(frozen=True, slots=True)
class DerivativeRecord:
    """Separately versioned derivative file registered against a recorded session."""

    derivative_id: str
    kind: str
    relative_path: str
    sha256: str
    software_version: str
    created_at_utc: str
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "derivative_id": self.derivative_id,
            "kind": self.kind,
            "relative_path": self.relative_path,
            "sha256": self.sha256,
            "software_version": self.software_version,
            "created_at_utc": self.created_at_utc,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> DerivativeRecord:
        return cls(
            derivative_id=str(raw["derivative_id"]),
            kind=str(raw["kind"]),
            relative_path=str(raw["relative_path"]),
            sha256=str(raw["sha256"]),
            software_version=str(raw["software_version"]),
            created_at_utc=_validate_utc_iso8601(str(raw["created_at_utc"]), "derivative.created_at_utc"),
            notes=str(raw.get("notes", "")),
        )


@dataclass(frozen=True, slots=True)
class RecordingManifest:
    """Versioned, crash-aware session archive manifest shared by PackScope and Hemiscope."""

    session_id: str
    app_name: str
    software_version: str
    created_at_utc: str
    consent: SessionConsent
    status: RecordingStatus
    timing_tier: TimingTier
    schema_version: int = MANIFEST_SCHEMA_VERSION
    timing_qualification: PhysicalTimingQualification | None = None
    segment_format: SegmentFormat = SegmentFormat.NPY_CHUNKED
    devices: tuple[DeviceDescriptor, ...] = ()
    segments: tuple[EegSegmentRecord, ...] = ()
    events_file: str = "events.jsonl"
    event_count: int = 0
    clock_observation_count: int = 0
    events_sha256: str | None = None
    gaze_file: str | None = None
    gaze_sample_count: int = 0
    gaze_sha256: str | None = None
    app_protocol: Mapping[str, Any] = field(default_factory=dict)
    derivatives: tuple[DerivativeRecord, ...] = ()
    quality_flags: tuple[str, ...] = ()
    interruption_reason: str | None = None
    finalized_at_utc: str | None = None

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != MANIFEST_SCHEMA_VERSION:
            raise ConfigurationError(f"Unsupported recording manifest schema_version: {self.schema_version!r}.")
        for name, val in (
            ("session_id", self.session_id),
            ("app_name", self.app_name),
            ("software_version", self.software_version),
        ):
            if not isinstance(val, str) or not val.strip():
                raise ConfigurationError(f"RecordingManifest.{name} must be a non-empty string.")
        if not isinstance(self.consent, SessionConsent):
            raise ConfigurationError("RecordingManifest requires a SessionConsent instance.")
        _validate_utc_iso8601(self.created_at_utc, "created_at_utc")
        status = RecordingStatus(self.status)
        tier = TimingTier(self.timing_tier)
        seg_fmt = SegmentFormat(self.segment_format)
        if tier == TimingTier.TIER2_HARDWARE_VERIFIED and self.timing_qualification is None:
            raise ConfigurationError(
                "Tier 2 hardware-verified recordings require an explicit PhysicalTimingQualification record."
            )
        if tier == TimingTier.TIER1_SOFTWARE_BLOCK and self.timing_qualification is not None:
            raise ConfigurationError(
                "Tier 1 software/block recordings cannot carry a Tier 2 PhysicalTimingQualification."
            )
        if status == RecordingStatus.FINALIZED:
            if self.finalized_at_utc is None:
                raise ConfigurationError("Finalized recording manifests must include finalized_at_utc.")
            _validate_utc_iso8601(self.finalized_at_utc, "finalized_at_utc")
        safe_protocol = _validate_json_finite(dict(self.app_protocol), "app_protocol")
        object.__setattr__(self, "status", status)
        object.__setattr__(self, "timing_tier", tier)
        object.__setattr__(self, "segment_format", seg_fmt)
        object.__setattr__(self, "devices", tuple(self.devices))
        object.__setattr__(self, "segments", tuple(self.segments))
        object.__setattr__(self, "derivatives", tuple(self.derivatives))
        object.__setattr__(self, "quality_flags", tuple(self.quality_flags))
        object.__setattr__(self, "app_protocol", safe_protocol)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "session_id": self.session_id,
            "app_name": self.app_name,
            "software_version": self.software_version,
            "created_at_utc": self.created_at_utc,
            "consent": {
                "participant_code": self.consent.participant_code,
                "document_version": self.consent.document_version,
                "granted_scopes": sorted(s.value for s in self.consent.granted_scopes),
                "consented_at_utc": self.consent.consented_at_utc,
                "allow_sensory_ratings": self.consent.allow_sensory_ratings,
                "allow_sensory_freetext": self.consent.allow_sensory_freetext,
            },
            "status": self.status.value,
            "timing_tier": self.timing_tier.value,
            "timing_qualification": (
                None if self.timing_qualification is None else self.timing_qualification.to_dict()
            ),
            "segment_format": self.segment_format.value,
            "devices": [d.to_dict() for d in self.devices],
            "segments": [s.to_dict() for s in self.segments],
            "events_file": self.events_file,
            "event_count": self.event_count,
            "clock_observation_count": self.clock_observation_count,
            "events_sha256": self.events_sha256,
            "gaze_file": self.gaze_file,
            "gaze_sample_count": self.gaze_sample_count,
            "gaze_sha256": self.gaze_sha256,
            "app_protocol": dict(self.app_protocol),
            "derivatives": [d.to_dict() for d in self.derivatives],
            "quality_flags": list(self.quality_flags),
            "interruption_reason": self.interruption_reason,
            "finalized_at_utc": self.finalized_at_utc,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> RecordingManifest:
        try:
            consent_raw = dict(raw["consent"])
            consent = SessionConsent(
                participant_code=str(consent_raw["participant_code"]),
                document_version=str(consent_raw["document_version"]),
                granted_scopes=frozenset(ConsentScope(s) for s in consent_raw["granted_scopes"]),
                consented_at_utc=str(consent_raw["consented_at_utc"]),
                allow_sensory_ratings=bool(consent_raw.get("allow_sensory_ratings", False)),
                allow_sensory_freetext=bool(consent_raw.get("allow_sensory_freetext", False)),
            )
            qual_raw = raw.get("timing_qualification")
            qual = None if qual_raw is None else PhysicalTimingQualification.from_dict(qual_raw)
            return cls(
                schema_version=raw["schema_version"],
                session_id=str(raw["session_id"]),
                app_name=str(raw["app_name"]),
                software_version=str(raw["software_version"]),
                created_at_utc=str(raw["created_at_utc"]),
                consent=consent,
                status=RecordingStatus(raw["status"]),
                timing_tier=TimingTier(raw["timing_tier"]),
                timing_qualification=qual,
                segment_format=SegmentFormat(raw.get("segment_format", SegmentFormat.NPY_CHUNKED.value)),
                devices=tuple(DeviceDescriptor.from_dict(d) for d in raw.get("devices", ())),
                segments=tuple(EegSegmentRecord.from_dict(s) for s in raw.get("segments", ())),
                events_file=str(raw.get("events_file", "events.jsonl")),
                event_count=int(raw.get("event_count", 0)),
                clock_observation_count=int(raw.get("clock_observation_count", 0)),
                events_sha256=raw.get("events_sha256"),
                gaze_file=raw.get("gaze_file"),
                gaze_sample_count=int(raw.get("gaze_sample_count", 0)),
                gaze_sha256=raw.get("gaze_sha256"),
                app_protocol=dict(raw.get("app_protocol", {})),
                derivatives=tuple(DerivativeRecord.from_dict(d) for d in raw.get("derivatives", ())),
                quality_flags=tuple(raw.get("quality_flags", ())),
                interruption_reason=raw.get("interruption_reason"),
                finalized_at_utc=raw.get("finalized_at_utc"),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ConfigurationError(f"Invalid recording manifest: {error}") from error


class _EegSegmentBuffer:
    """In-memory accumulator for one contiguous EEG segment prior to atomic .npy commit."""

    def __init__(self, first_frame: EegFrame) -> None:
        self.samples_parts: list[npt.NDArray[np.float64]] = [first_frame.samples]
        self.timestamps_parts: list[npt.NDArray[np.float64]] = [first_frame.timestamps_monotonic_s]
        self.raw_timestamps_parts: list[npt.NDArray[np.float64]] | None = (
            [first_frame.raw_timestamps_s] if first_frame.raw_timestamps_s is not None else None
        )
        self.channel_names = first_frame.channel_names
        assert first_frame.channel_roles is not None
        self.channel_roles = first_frame.channel_roles
        self.units = first_frame.units
        self.sampling_rate_hz = first_frame.sampling_rate_hz
        self.clock_domain = first_frame.clock_domain
        self.source = first_frame.source
        self.device_id = first_frame.device_id
        self.quality_flags = first_frame.quality_flags
        self.metadata = dict(first_frame.metadata)
        self.host_received_monotonic_s = first_frame.host_received_monotonic_s
        self.sample_count = int(first_frame.samples.shape[1])
        self.end_time_s = first_frame.end_time_s

    def matches_schema(self, frame: EegFrame) -> bool:
        return (
            frame.channel_names == self.channel_names
            and frame.channel_roles == self.channel_roles
            and frame.units == self.units
            and frame.sampling_rate_hz == self.sampling_rate_hz
            and frame.clock_domain == self.clock_domain
            and frame.source == self.source
            and frame.device_id == self.device_id
            and frame.quality_flags == self.quality_flags
            and dict(frame.metadata) == self.metadata
            and (frame.raw_timestamps_s is not None) == (self.raw_timestamps_parts is not None)
        )

    def append(self, frame: EegFrame) -> None:
        self.samples_parts.append(frame.samples)
        self.timestamps_parts.append(frame.timestamps_monotonic_s)
        if self.raw_timestamps_parts is not None and frame.raw_timestamps_s is not None:
            self.raw_timestamps_parts.append(frame.raw_timestamps_s)
        self.sample_count += int(frame.samples.shape[1])
        self.end_time_s = frame.end_time_s
        if frame.host_received_monotonic_s is not None:
            self.host_received_monotonic_s = frame.host_received_monotonic_s


class SessionRecorder:
    """Crash-recoverable session recorder writing manifest.json, .npy segments, and JSONL logs."""

    def __init__(
        self,
        session_dir: Path,
        *,
        session_id: str,
        consent: SessionConsent,
        app_name: str = "packscope",
        software_version: str = PACKAGE_VERSION,
        timing_tier: TimingTier = TimingTier.TIER1_SOFTWARE_BLOCK,
        timing_qualification: PhysicalTimingQualification | None = None,
        devices: Sequence[DeviceDescriptor] = (),
        app_protocol: Mapping[str, Any] | None = None,
        max_segment_samples: int = 2_560,
        max_gap_s: float = 0.25,
        fsync_events: bool = False,
    ) -> None:
        authorize_capture(consent, required=True)
        if type(max_segment_samples) is not int or max_segment_samples < 1:
            raise ConfigurationError("max_segment_samples must be a positive integer.")
        if isinstance(max_gap_s, bool) or not np.isfinite(max_gap_s) or max_gap_s < 0.0:
            raise ConfigurationError("max_gap_s must be a non-negative finite number.")

        self._session_dir = Path(session_dir)
        manifest_path = self._session_dir / "manifest.json"
        if manifest_path.exists():
            raise ConfigurationError(f"Refusing to overwrite existing recording manifest: {manifest_path}")

        self._manifest = RecordingManifest(
            session_id=session_id,
            app_name=app_name,
            software_version=software_version,
            created_at_utc=datetime.now(UTC).isoformat(),
            consent=consent,
            status=RecordingStatus.RECORDING,
            timing_tier=timing_tier,
            timing_qualification=timing_qualification,
            devices=tuple(devices),
            app_protocol=dict(app_protocol or {}),
        )
        self._max_segment_samples = max_segment_samples
        self._max_gap_s = float(max_gap_s)
        self._fsync_events = fsync_events

        self._session_dir.mkdir(parents=True, exist_ok=True)
        (self._session_dir / "segments").mkdir(parents=True, exist_ok=True)
        self._events_path = self._session_dir / self._manifest.events_file
        self._events_handle: TextIO | None = self._events_path.open("a", encoding="utf-8")
        self._gaze_path: Path | None = None
        self._gaze_handle: TextIO | None = None

        self._segments: list[EegSegmentRecord] = []
        self._derivatives: list[DerivativeRecord] = []
        self._quality_flags: list[str] = []
        self._buffer: _EegSegmentBuffer | None = None
        self._last_committed_end_by_stream: dict[tuple[str, str], float] = {}
        self._event_seq = 0
        self._clock_obs_count = 0
        self._gaze_count = 0
        self._closed = False
        self._write_manifest()

    @property
    def session_dir(self) -> Path:
        return self._session_dir

    @property
    def manifest(self) -> RecordingManifest:
        return self._manifest

    def __enter__(self) -> SessionRecorder:
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc_val: BaseException | None, exc_tb: Any) -> None:
        if self._closed:
            return
        if exc_type is None:
            self.finalize()
        else:
            self.abort(f"{exc_type.__name__}: {exc_val}")

    def _ensure_open(self) -> None:
        if self._closed:
            raise ConfigurationError("SessionRecorder is already finalized or aborted.")

    def _rebuild_manifest(
        self,
        *,
        status: RecordingStatus,
        events_sha256: str | None = None,
        gaze_sha256: str | None = None,
        interruption_reason: str | None = None,
        finalized_at_utc: str | None = None,
    ) -> RecordingManifest:
        return RecordingManifest(
            session_id=self._manifest.session_id,
            app_name=self._manifest.app_name,
            software_version=self._manifest.software_version,
            created_at_utc=self._manifest.created_at_utc,
            consent=self._manifest.consent,
            status=status,
            timing_tier=self._manifest.timing_tier,
            timing_qualification=self._manifest.timing_qualification,
            segment_format=self._manifest.segment_format,
            devices=self._manifest.devices,
            segments=tuple(self._segments),
            events_file=self._manifest.events_file,
            event_count=self._event_seq,
            clock_observation_count=self._clock_obs_count,
            events_sha256=events_sha256,
            gaze_file=None if self._gaze_path is None else self._gaze_path.name,
            gaze_sample_count=self._gaze_count,
            gaze_sha256=gaze_sha256,
            app_protocol=self._manifest.app_protocol,
            derivatives=tuple(self._derivatives),
            quality_flags=tuple(self._quality_flags),
            interruption_reason=interruption_reason,
            finalized_at_utc=finalized_at_utc,
        )

    def _write_manifest(self) -> None:
        atomic_write_json(self._session_dir / "manifest.json", self._manifest.to_dict())

    def record_eeg_frame(self, frame: EegFrame) -> EegSegmentRecord | None:
        """Buffer an EegFrame, splitting segments on schema change, gap, or chunk size."""
        self._ensure_open()
        authorize_capture(self._manifest.consent, ConsentScope.EEG_RAW, required=True)
        if not isinstance(frame, EegFrame):
            raise ConfigurationError("record_eeg_frame expects an EegFrame instance.")

        stream_key = (frame.source, frame.device_id)
        committed: EegSegmentRecord | None = None

        if self._buffer is not None:
            same_stream = (self._buffer.source, self._buffer.device_id) == stream_key
            if same_stream and frame.start_time_s <= self._buffer.end_time_s:
                raise ConfigurationError(
                    "EEG frames for the same stream must be strictly ordered and non-overlapping."
                )
            if not self._buffer.matches_schema(frame):
                committed = self.flush_eeg_segment(close_reason="config_change")
            elif (frame.start_time_s - self._buffer.end_time_s) > self._max_gap_s:
                committed = self.flush_eeg_segment(close_reason="gap")
        elif stream_key in self._last_committed_end_by_stream:
            if frame.start_time_s <= self._last_committed_end_by_stream[stream_key]:
                raise ConfigurationError(
                    "EEG frames for the same stream must be strictly ordered and non-overlapping."
                )

        if self._buffer is None:
            self._buffer = _EegSegmentBuffer(frame)
        else:
            self._buffer.append(frame)

        if self._buffer.sample_count >= self._max_segment_samples:
            committed = self.flush_eeg_segment(close_reason="chunk_limit")
        return committed

    def flush_eeg_segment(self, close_reason: str = "flush") -> EegSegmentRecord | None:
        """Atomically commit the current buffered EEG segment to disk and update manifest.json."""
        self._ensure_open()
        if self._buffer is None:
            return None
        buf = self._buffer
        samples = np.concatenate(buf.samples_parts, axis=1)
        timestamps = np.concatenate(buf.timestamps_parts, axis=0)
        raw_timestamps = (
            np.concatenate(buf.raw_timestamps_parts, axis=0) if buf.raw_timestamps_parts is not None else None
        )

        seg_index = len(self._segments) + 1
        segment_id = f"eeg_{seg_index:06d}"
        samples_rel = f"segments/{segment_id}.samples.npy"
        ts_rel = f"segments/{segment_id}.timestamps.npy"
        samples_sha = _atomic_write_npy(self._session_dir / samples_rel, samples)
        ts_sha = _atomic_write_npy(self._session_dir / ts_rel, timestamps)

        raw_rel: str | None = None
        raw_sha: str | None = None
        if raw_timestamps is not None:
            raw_rel = f"segments/{segment_id}.raw_timestamps.npy"
            raw_sha = _atomic_write_npy(self._session_dir / raw_rel, raw_timestamps)

        record = EegSegmentRecord(
            segment_id=segment_id,
            samples_file=samples_rel,
            samples_sha256=samples_sha,
            timestamps_file=ts_rel,
            timestamps_sha256=ts_sha,
            raw_timestamps_file=raw_rel,
            raw_timestamps_sha256=raw_sha,
            channel_names=buf.channel_names,
            channel_roles=buf.channel_roles,
            units=buf.units,
            sampling_rate_hz=buf.sampling_rate_hz,
            sample_count=int(samples.shape[1]),
            start_time_s=float(timestamps[0]),
            end_time_s=float(timestamps[-1]),
            clock_domain=buf.clock_domain,
            source=buf.source,
            device_id=buf.device_id,
            quality_flags=buf.quality_flags,
            metadata=buf.metadata,
            host_received_monotonic_s=buf.host_received_monotonic_s,
            close_reason=close_reason,
        )
        self._segments.append(record)
        self._last_committed_end_by_stream[(buf.source, buf.device_id)] = record.end_time_s
        self._buffer = None
        self._manifest = self._rebuild_manifest(status=RecordingStatus.RECORDING)
        self._write_manifest()
        return record

    def record_gaze_sample(self, sample: GazeSample) -> None:
        """Append one GazeSample as strict JSONL after verifying GAZE_COORDINATES consent."""
        self._ensure_open()
        authorize_capture(self._manifest.consent, ConsentScope.GAZE_COORDINATES, required=True)
        if not isinstance(sample, GazeSample):
            raise ConfigurationError("record_gaze_sample expects a GazeSample instance.")
        if self._gaze_handle is None:
            self._gaze_path = self._session_dir / "gaze.jsonl"
            self._gaze_handle = self._gaze_path.open("a", encoding="utf-8")
            self._manifest = self._rebuild_manifest(status=RecordingStatus.RECORDING)
            self._write_manifest()
        line = json.dumps(
            {
                "timestamp_monotonic_s": float(sample.timestamp_monotonic_s),
                "valid": sample.valid,
                "x_norm": sample.x_norm,
                "y_norm": sample.y_norm,
                "confidence": sample.confidence,
                "source": sample.source,
                "calibration_id": sample.calibration_id,
                "quality_flags": list(sample.quality_flags),
                "clock_domain": str(sample.clock_domain),
            },
            sort_keys=True,
            allow_nan=False,
        )
        self._gaze_handle.write(line + "\n")
        self._gaze_handle.flush()
        if self._fsync_events:
            os.fsync(self._gaze_handle.fileno())
        self._gaze_count += 1

    def record_event(
        self,
        event_type: str,
        *,
        timestamp_s: float,
        host_monotonic_s: float,
        phase: EventPhase = EventPhase.OBSERVED,
        clock_domain: str = ClockDomain.HOST_MONOTONIC,
        trial_id: str | None = None,
        payload: Mapping[str, Any] | None = None,
        event_id: str | None = None,
    ) -> SessionEvent:
        """Append one typed event line to events.jsonl."""
        self._ensure_open()
        assert self._events_handle is not None
        seq = self._event_seq + 1
        event = SessionEvent(
            event_id=event_id or f"evt_{seq:06d}",
            event_type=event_type,
            phase=phase,
            clock_domain=str(clock_domain),
            timestamp_s=timestamp_s,
            host_monotonic_s=host_monotonic_s,
            trial_id=trial_id,
            payload=dict(payload or {}),
            sequence_number=seq,
        )
        self._events_handle.write(json.dumps(event.to_dict(), sort_keys=True, allow_nan=False) + "\n")
        self._events_handle.flush()
        if self._fsync_events:
            os.fsync(self._events_handle.fileno())
        self._event_seq = seq
        return event

    def record_clock_observation(self, observation: ClockSyncObservation) -> SessionEvent:
        """Record a ClockSyncObservation into the append-only events.jsonl ledger."""
        if not isinstance(observation, ClockSyncObservation):
            raise ConfigurationError("record_clock_observation expects a ClockSyncObservation instance.")
        event = self.record_event(
            "clock_sync",
            phase=EventPhase.OBSERVED,
            clock_domain=observation.target_clock,
            timestamp_s=observation.observed_at_monotonic_s,
            host_monotonic_s=observation.observed_at_monotonic_s,
            payload={
                "source_clock": observation.source_clock,
                "target_clock": observation.target_clock,
                "observed_at_monotonic_s": observation.observed_at_monotonic_s,
                "offset_s": observation.offset_s,
                "method": observation.method,
                "residual_s": observation.residual_s,
            },
        )
        self._clock_obs_count += 1
        return event

    def add_quality_flag(self, flag: str) -> None:
        self._ensure_open()
        if not isinstance(flag, str) or not flag.strip():
            raise ConfigurationError("Quality flag must be a non-empty string.")
        cleaned = flag.strip()
        if cleaned not in self._quality_flags:
            self._quality_flags.append(cleaned)

    def register_derivative(
        self,
        relative_path: str,
        kind: str,
        *,
        notes: str = "",
        derivative_id: str | None = None,
    ) -> DerivativeRecord:
        """Register a separately versioned derivative artifact located inside session_dir."""
        self._ensure_open()
        target = _resolve_session_relative(self._session_dir, relative_path)
        if not target.is_file():
            raise ConfigurationError(f"Derivative file does not exist: {relative_path}")
        record = DerivativeRecord(
            derivative_id=derivative_id or f"drv_{len(self._derivatives) + 1:04d}",
            kind=kind,
            relative_path=relative_path,
            sha256=_sha256_file(target),
            software_version=self._manifest.software_version,
            created_at_utc=datetime.now(UTC).isoformat(),
            notes=notes,
        )
        self._derivatives.append(record)
        return record

    def _close_handles(self) -> None:
        if self._events_handle is not None:
            self._events_handle.flush()
            os.fsync(self._events_handle.fileno())
            self._events_handle.close()
            self._events_handle = None
        if self._gaze_handle is not None:
            self._gaze_handle.flush()
            os.fsync(self._gaze_handle.fileno())
            self._gaze_handle.close()
            self._gaze_handle = None

    def finalize(self) -> RecordingManifest:
        """Flush buffered data, checksum logs, and atomically mark manifest FINALIZED."""
        self._ensure_open()
        self.flush_eeg_segment(close_reason="finalized")
        self._close_handles()
        events_sha = _sha256_file(self._events_path)
        gaze_sha = None if self._gaze_path is None else _sha256_file(self._gaze_path)
        self._manifest = self._rebuild_manifest(
            status=RecordingStatus.FINALIZED,
            events_sha256=events_sha,
            gaze_sha256=gaze_sha,
            finalized_at_utc=datetime.now(UTC).isoformat(),
        )
        self._write_manifest()
        self._closed = True
        return self._manifest

    def abort(self, reason: str = "interrupted") -> RecordingManifest:
        """Close handles cleanly and mark manifest INTERRUPTED (never silently FINALIZED)."""
        if self._closed:
            return self._manifest
        if self._buffer is not None:
            try:
                self.flush_eeg_segment(close_reason="interrupted")
            except OSError:
                self._buffer = None
        self._close_handles()
        self._manifest = self._rebuild_manifest(
            status=RecordingStatus.INTERRUPTED,
            interruption_reason=reason.strip() or "interrupted",
        )
        self._write_manifest()
        self._closed = True
        return self._manifest


@dataclass(frozen=True, slots=True)
class RecoveryReport:
    """Explicit diagnostic summary produced by crash recovery; never auto-finalizes."""

    session_dir: Path
    original_status: RecordingStatus
    valid_segment_ids: tuple[str, ...]
    corrupted_segments: Mapping[str, str]
    orphaned_temp_files: tuple[str, ...]
    valid_event_lines: int
    truncated_event_lines: int
    valid_gaze_lines: int
    truncated_gaze_lines: int

    @property
    def is_clean(self) -> bool:
        return (
            self.original_status == RecordingStatus.FINALIZED
            and not self.corrupted_segments
            and not self.orphaned_temp_files
            and self.truncated_event_lines == 0
            and self.truncated_gaze_lines == 0
        )


def _reject_nan_constant(value: str) -> None:
    raise ConfigurationError(f"Non-finite JSON constant: {value}")


def _load_manifest(session_dir: Path) -> RecordingManifest:
    manifest_path = Path(session_dir) / "manifest.json"
    if not manifest_path.is_file():
        raise ConfigurationError(f"Recording manifest not found: {manifest_path}")
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"), parse_constant=_reject_nan_constant)
    except (OSError, ValueError) as error:
        raise ConfigurationError(f"Cannot read recording manifest {manifest_path}: {error}") from error
    if not isinstance(raw, Mapping):
        raise ConfigurationError("Recording manifest root must be a JSON object.")
    return RecordingManifest.from_dict(raw)


def _scan_jsonl_lines(path: Path) -> tuple[int, int]:
    if not path.is_file():
        return 0, 0
    valid = truncated = 0
    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                parsed = json.loads(stripped, parse_constant=_reject_nan_constant)
                if isinstance(parsed, Mapping):
                    valid += 1
                else:
                    truncated += 1
            except (ValueError, ConfigurationError):
                truncated += 1
    return valid, truncated


def recover_recording(session_dir: Path, *, clean_temp_files: bool = False) -> RecoveryReport:
    """Inspect a session directory after crash/interruption without ever marking it FINALIZED."""
    root = Path(session_dir)
    manifest = _load_manifest(root)
    valid_segments: list[str] = []
    corrupted: dict[str, str] = {}

    for seg in manifest.segments:
        try:
            samples_path = _resolve_session_relative(root, seg.samples_file)
            ts_path = _resolve_session_relative(root, seg.timestamps_file)
            _load_verified_npy(
                samples_path,
                expected_sha256=seg.samples_sha256,
                expected_ndim=2,
                expected_shape=(len(seg.channel_names), seg.sample_count),
            )
            _load_verified_npy(
                ts_path,
                expected_sha256=seg.timestamps_sha256,
                expected_ndim=1,
                expected_shape=(seg.sample_count,),
            )
            if seg.raw_timestamps_file is not None:
                raw_path = _resolve_session_relative(root, seg.raw_timestamps_file)
                _load_verified_npy(
                    raw_path,
                    expected_sha256=seg.raw_timestamps_sha256,
                    expected_ndim=1,
                    expected_shape=(seg.sample_count,),
                )
            valid_segments.append(seg.segment_id)
        except ConfigurationError as error:
            corrupted[seg.segment_id] = str(error)

    orphaned = sorted(str(p.relative_to(root)) for p in root.rglob("*.tmp") if p.is_file())
    if clean_temp_files:
        for rel in orphaned:
            (root / rel).unlink(missing_ok=True)

    events_path = _resolve_session_relative(root, manifest.events_file)
    valid_events, trunc_events = _scan_jsonl_lines(events_path)
    valid_gaze = trunc_gaze = 0
    gaze_rel = manifest.gaze_file or ("gaze.jsonl" if (root / "gaze.jsonl").is_file() else None)
    if gaze_rel is not None:
        gaze_path = _resolve_session_relative(root, gaze_rel)
        valid_gaze, trunc_gaze = _scan_jsonl_lines(gaze_path)

    return RecoveryReport(
        session_dir=root,
        original_status=manifest.status,
        valid_segment_ids=tuple(valid_segments),
        corrupted_segments=corrupted,
        orphaned_temp_files=tuple(orphaned),
        valid_event_lines=valid_events,
        truncated_event_lines=trunc_events,
        valid_gaze_lines=valid_gaze,
        truncated_gaze_lines=trunc_gaze,
    )


class SessionReplayer:
    """Deterministic, integrity-checked offline replay for recorded PackScope/Hemiscope sessions."""

    def __init__(
        self,
        session_dir: Path,
        *,
        verify_integrity: bool = True,
        allow_interrupted: bool = False,
    ) -> None:
        self._session_dir = Path(session_dir)
        self._manifest = _load_manifest(self._session_dir)
        if self._manifest.status != RecordingStatus.FINALIZED and not allow_interrupted:
            raise ConfigurationError(
                f"Recording '{self._manifest.session_id}' has status '{self._manifest.status.value}', not "
                "'finalized'. Run recover_recording() or pass allow_interrupted=True to inspect partial data."
            )
        self._verify_integrity = verify_integrity
        if verify_integrity:
            self.verify_all()

    @property
    def manifest(self) -> RecordingManifest:
        return self._manifest

    @property
    def timing_tier(self) -> TimingTier:
        return self._manifest.timing_tier

    def require_timing_tier(self, required: TimingTier) -> None:
        """Refuse analyses/endpoints requiring Tier 2 physical timing on Tier 1 recordings."""
        required_tier = TimingTier(required)
        if required_tier == TimingTier.TIER2_HARDWARE_VERIFIED and (
            self._manifest.timing_tier != TimingTier.TIER2_HARDWARE_VERIFIED
            or self._manifest.timing_qualification is None
        ):
            raise ConfigurationError(
                f"Session '{self._manifest.session_id}' is qualified only as "
                f"'{self._manifest.timing_tier.value}'. Endpoints requiring precise onset, phase, "
                "or closed-loop feedback latency require a Tier 2 hardware-verified recording."
            )

    def verify_all(self) -> None:
        """Verify SHA-256 digests and binary integrity for every manifest-referenced file."""
        if self._manifest.events_sha256 is not None:
            events_path = _resolve_session_relative(self._session_dir, self._manifest.events_file)
            if not events_path.is_file() or _sha256_file(events_path) != self._manifest.events_sha256:
                raise ConfigurationError("SHA-256 integrity mismatch for events.jsonl.")
        if self._manifest.gaze_file is not None and self._manifest.gaze_sha256 is not None:
            gaze_path = _resolve_session_relative(self._session_dir, self._manifest.gaze_file)
            if not gaze_path.is_file() or _sha256_file(gaze_path) != self._manifest.gaze_sha256:
                raise ConfigurationError("SHA-256 integrity mismatch for gaze.jsonl.")
        for seg in self._manifest.segments:
            _load_verified_npy(
                _resolve_session_relative(self._session_dir, seg.samples_file),
                expected_sha256=seg.samples_sha256,
                expected_ndim=2,
                expected_shape=(len(seg.channel_names), seg.sample_count),
            )
            _load_verified_npy(
                _resolve_session_relative(self._session_dir, seg.timestamps_file),
                expected_sha256=seg.timestamps_sha256,
                expected_ndim=1,
                expected_shape=(seg.sample_count,),
            )
            if seg.raw_timestamps_file is not None:
                _load_verified_npy(
                    _resolve_session_relative(self._session_dir, seg.raw_timestamps_file),
                    expected_sha256=seg.raw_timestamps_sha256,
                    expected_ndim=1,
                    expected_shape=(seg.sample_count,),
                )

    def iter_eeg_frames(self) -> Iterator[EegFrame]:
        """Yield immutable EegFrame blocks in deterministic segment order."""
        for seg in self._manifest.segments:
            samples = _load_verified_npy(
                _resolve_session_relative(self._session_dir, seg.samples_file),
                expected_sha256=seg.samples_sha256 if self._verify_integrity else None,
                expected_ndim=2,
                expected_shape=(len(seg.channel_names), seg.sample_count),
            )
            timestamps = _load_verified_npy(
                _resolve_session_relative(self._session_dir, seg.timestamps_file),
                expected_sha256=seg.timestamps_sha256 if self._verify_integrity else None,
                expected_ndim=1,
                expected_shape=(seg.sample_count,),
            )
            raw_timestamps = None
            if seg.raw_timestamps_file is not None:
                raw_timestamps = _load_verified_npy(
                    _resolve_session_relative(self._session_dir, seg.raw_timestamps_file),
                    expected_sha256=seg.raw_timestamps_sha256 if self._verify_integrity else None,
                    expected_ndim=1,
                    expected_shape=(seg.sample_count,),
                )
            yield EegFrame(
                samples=samples,
                timestamps_monotonic_s=timestamps,
                channel_names=seg.channel_names,
                sampling_rate_hz=seg.sampling_rate_hz,
                source=seg.source,
                device_id=seg.device_id,
                quality_flags=seg.quality_flags,
                metadata=seg.metadata,
                channel_roles=seg.channel_roles,
                units=seg.units,
                clock_domain=seg.clock_domain,
                raw_timestamps_s=raw_timestamps,
                host_received_monotonic_s=seg.host_received_monotonic_s,
            )

    def iter_gaze_samples(self, *, skip_truncated: bool = False) -> Iterator[GazeSample]:
        """Yield recorded GazeSample records in deterministic order."""
        if self._manifest.gaze_file is None:
            return
        gaze_path = _resolve_session_relative(self._session_dir, self._manifest.gaze_file)
        if not gaze_path.is_file():
            raise ConfigurationError(f"Missing gaze log: {self._manifest.gaze_file}")
        with gaze_path.open("r", encoding="utf-8") as handle:
            for line_no, raw_line in enumerate(handle, 1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    data = json.loads(stripped, parse_constant=_reject_nan_constant)
                    if type(data["valid"]) is not bool:
                        raise ConfigurationError("GazeSample.valid must be a boolean.")
                    yield GazeSample(
                        timestamp_monotonic_s=float(data["timestamp_monotonic_s"]),
                        valid=data["valid"],
                        x_norm=data.get("x_norm"),
                        y_norm=data.get("y_norm"),
                        confidence=data.get("confidence"),
                        source=str(data.get("source", "unknown")),
                        calibration_id=data.get("calibration_id"),
                        quality_flags=tuple(data.get("quality_flags", ())),
                        clock_domain=str(data.get("clock_domain", ClockDomain.HOST_MONOTONIC)),
                    )
                except (KeyError, TypeError, ValueError, ConfigurationError) as error:
                    if skip_truncated:
                        continue
                    raise ConfigurationError(f"Malformed gaze.jsonl line {line_no}: {error}") from error

    def iter_events(self, *, skip_truncated: bool = False) -> Iterator[SessionEvent]:
        """Yield recorded SessionEvent records from events.jsonl."""
        events_path = _resolve_session_relative(self._session_dir, self._manifest.events_file)
        if not events_path.is_file():
            raise ConfigurationError(f"Missing events log: {self._manifest.events_file}")
        with events_path.open("r", encoding="utf-8") as handle:
            for line_no, raw_line in enumerate(handle, 1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    data = json.loads(stripped, parse_constant=_reject_nan_constant)
                    yield SessionEvent.from_dict(data)
                except (KeyError, TypeError, ValueError, ConfigurationError) as error:
                    if skip_truncated:
                        continue
                    raise ConfigurationError(f"Malformed events.jsonl line {line_no}: {error}") from error

    def iter_clock_observations(self, *, skip_truncated: bool = False) -> Iterator[ClockSyncObservation]:
        """Yield typed ClockSyncObservation records stored in events.jsonl."""
        for event in self.iter_events(skip_truncated=skip_truncated):
            if event.event_type != "clock_sync":
                continue
            payload = event.payload
            try:
                yield ClockSyncObservation(
                    source_clock=str(payload["source_clock"]),
                    target_clock=str(payload["target_clock"]),
                    observed_at_monotonic_s=float(payload["observed_at_monotonic_s"]),
                    offset_s=float(payload["offset_s"]),
                    method=str(payload["method"]),
                    residual_s=None if payload.get("residual_s") is None else float(payload["residual_s"]),
                )
            except (KeyError, TypeError, ValueError) as error:
                if skip_truncated:
                    continue
                raise ConfigurationError(f"Malformed clock_sync payload in event {event.event_id}: {error}") from error


def open_recording(
    session_dir: Path,
    *,
    verify_integrity: bool = True,
    allow_interrupted: bool = False,
) -> SessionReplayer:
    """Open a recorded PackScope or Hemiscope session archive for deterministic offline replay."""
    return SessionReplayer(
        session_dir,
        verify_integrity=verify_integrity,
        allow_interrupted=allow_interrupted,
    )
