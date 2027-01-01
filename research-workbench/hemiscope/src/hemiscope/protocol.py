# SPDX-License-Identifier: Apache-2.0
"""Staged auditory listening protocols and first-class blinded N-of-1 crossover studies.

Designed so an independent researcher can run repeated, block-balanced, randomized,
partially blinded sessions under neutral condition codes (e.g. C-01, C-02, C-03),
log deviations and independent subjective reports, integrate with SessionRecorder
without leaking concealed labels, and unblind transparently after completion.
"""

from __future__ import annotations

import json
import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

import numpy as np

from hemiscope.synthesis import PlaybackPreflightRecord, StereoStimulusSpec, StimulusKind
from packscope.errors import ConfigurationError
from packscope.io.recording import (
    DeviceDescriptor,
    PhysicalTimingQualification,
    SessionRecorder,
    TimingTier,
)
from packscope.privacy import ConsentScope, SessionConsent, atomic_write_json, authorize_capture


class StageKind(StrEnum):
    """Explicit temporal phases within one Hemiscope listening session."""

    BASELINE = "baseline"
    EXPOSURE = "exposure"
    POST_EXPOSURE = "post_exposure"
    RECOVERY = "recovery"


def _validate_utc(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{field_name} must be a non-empty UTC ISO-8601 string.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise ConfigurationError(f"{field_name} must be a valid ISO-8601 timestamp.") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise ConfigurationError(f"{field_name} must specify UTC.")
    return value


@dataclass(frozen=True, slots=True)
class ProtocolStage:
    """One named stage in a structured auditory listening protocol."""

    stage_id: str
    kind: StageKind
    duration_s: float
    eyes_state: Literal["open", "closed", "unspecified"] = "closed"
    instructions: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.stage_id, str) or not self.stage_id.strip():
            raise ConfigurationError("ProtocolStage.stage_id must be a non-empty string.")
        kind = StageKind(self.kind)
        if isinstance(self.duration_s, bool) or not math.isfinite(self.duration_s) or self.duration_s <= 0.0:
            raise ConfigurationError("ProtocolStage.duration_s must be positive and finite.")
        if self.eyes_state not in ("open", "closed", "unspecified"):
            raise ConfigurationError("ProtocolStage.eyes_state must be 'open', 'closed', or 'unspecified'.")
        object.__setattr__(self, "kind", kind)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage_id": self.stage_id,
            "kind": self.kind.value,
            "duration_s": float(self.duration_s),
            "eyes_state": self.eyes_state,
            "instructions": self.instructions,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> ProtocolStage:
        return cls(
            stage_id=str(raw["stage_id"]),
            kind=StageKind(raw["kind"]),
            duration_s=float(raw["duration_s"]),
            eyes_state=raw.get("eyes_state", "closed"),
            instructions=str(raw.get("instructions", "")),
        )


@dataclass(frozen=True, slots=True)
class ListeningProtocol:
    """Versioned multi-stage protocol distinguishing baseline, exposure, and recovery."""

    protocol_id: str
    version: str
    name: str
    stages: tuple[ProtocolStage, ...]
    notes: str = ""

    def __post_init__(self) -> None:
        for field_name, val in (("protocol_id", self.protocol_id), ("version", self.version), ("name", self.name)):
            if not isinstance(val, str) or not val.strip():
                raise ConfigurationError(f"ListeningProtocol.{field_name} must be a non-empty string.")
        stages = tuple(self.stages)
        if not stages:
            raise ConfigurationError("ListeningProtocol requires at least baseline and exposure stages.")
        if len({s.stage_id for s in stages}) != len(stages):
            raise ConfigurationError("ListeningProtocol stage_id values must be unique.")
        kinds = {s.kind for s in stages}
        if StageKind.BASELINE not in kinds or StageKind.EXPOSURE not in kinds:
            raise ConfigurationError("ListeningProtocol must include at least one BASELINE and one EXPOSURE stage.")
        object.__setattr__(self, "stages", stages)

    @property
    def total_duration_s(self) -> float:
        return float(sum(s.duration_s for s in self.stages))

    def to_dict(self) -> dict[str, Any]:
        return {
            "protocol_id": self.protocol_id,
            "version": self.version,
            "name": self.name,
            "stages": [s.to_dict() for s in self.stages],
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> ListeningProtocol:
        return cls(
            protocol_id=str(raw["protocol_id"]),
            version=str(raw["version"]),
            name=str(raw["name"]),
            stages=tuple(ProtocolStage.from_dict(item) for item in raw["stages"]),
            notes=str(raw.get("notes", "")),
        )


@dataclass(frozen=True, slots=True)
class SubjectiveReport:
    """Independent participant self-report joined only by explicit session and condition code."""

    report_id: str
    session_id: str
    condition_code: str
    recorded_at_utc: str
    ratings: Mapping[str, float] = field(default_factory=dict)
    perceived_condition_guess: str | None = None
    notes: str | None = None

    def __post_init__(self) -> None:
        for name, val in (
            ("report_id", self.report_id),
            ("session_id", self.session_id),
            ("condition_code", self.condition_code),
        ):
            if not isinstance(val, str) or not val.strip():
                raise ConfigurationError(f"SubjectiveReport.{name} must be a non-empty string.")
        _validate_utc(self.recorded_at_utc, "recorded_at_utc")
        cleaned_ratings: dict[str, float] = {}
        for key, score in dict(self.ratings).items():
            if not isinstance(key, str) or not key.strip():
                raise ConfigurationError("SubjectiveReport rating keys must be non-empty strings.")
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(float(score)):
                raise ConfigurationError(f"SubjectiveReport rating '{key}' must be a finite number.")
            cleaned_ratings[key.strip()] = float(score)
        if self.notes is not None and not isinstance(self.notes, str):
            raise ConfigurationError("SubjectiveReport.notes must be a string or None.")
        object.__setattr__(self, "ratings", cleaned_ratings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "report_id": self.report_id,
            "session_id": self.session_id,
            "condition_code": self.condition_code,
            "recorded_at_utc": self.recorded_at_utc,
            "ratings": dict(self.ratings),
            "perceived_condition_guess": self.perceived_condition_guess,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> SubjectiveReport:
        return cls(
            report_id=str(raw["report_id"]),
            session_id=str(raw["session_id"]),
            condition_code=str(raw["condition_code"]),
            recorded_at_utc=str(raw["recorded_at_utc"]),
            ratings=dict(raw.get("ratings", {})),
            perceived_condition_guess=raw.get("perceived_condition_guess"),
            notes=raw.get("notes"),
        )


@dataclass(frozen=True, slots=True)
class ProtocolDeviation:
    """Explicit ledger entry recording any deviation from the planned session protocol."""

    session_id: str
    stage_id: str
    reason: str
    occurred_at_monotonic_s: float
    planned_duration_s: float
    actual_duration_s: float
    participant_stopped: bool = False

    def __post_init__(self) -> None:
        for name, val in (("session_id", self.session_id), ("stage_id", self.stage_id), ("reason", self.reason)):
            if not isinstance(val, str) or not val.strip():
                raise ConfigurationError(f"ProtocolDeviation.{name} must be a non-empty string.")
        for name, val in (
            ("occurred_at_monotonic_s", self.occurred_at_monotonic_s),
            ("planned_duration_s", self.planned_duration_s),
            ("actual_duration_s", self.actual_duration_s),
        ):
            if isinstance(val, bool) or not math.isfinite(val) or val < 0.0:
                raise ConfigurationError(f"ProtocolDeviation.{name} must be non-negative and finite.")
        if type(self.participant_stopped) is not bool:
            raise ConfigurationError("ProtocolDeviation.participant_stopped must be a boolean.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "stage_id": self.stage_id,
            "reason": self.reason,
            "occurred_at_monotonic_s": float(self.occurred_at_monotonic_s),
            "planned_duration_s": float(self.planned_duration_s),
            "actual_duration_s": float(self.actual_duration_s),
            "participant_stopped": self.participant_stopped,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> ProtocolDeviation:
        return cls(
            session_id=str(raw["session_id"]),
            stage_id=str(raw["stage_id"]),
            reason=str(raw["reason"]),
            occurred_at_monotonic_s=float(raw["occurred_at_monotonic_s"]),
            planned_duration_s=float(raw["planned_duration_s"]),
            actual_duration_s=float(raw["actual_duration_s"]),
            participant_stopped=bool(raw.get("participant_stopped", False)),
        )


@dataclass(frozen=True, slots=True)
class Nof1Condition:
    """One concealed experimental condition in a blinded N-of-1 crossover series."""

    condition_code: str
    condition_label: str
    stimulus: StereoStimulusSpec
    is_control: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.condition_code, str) or not self.condition_code.strip():
            raise ConfigurationError("condition_code must be a non-empty neutral string (e.g. 'C-01').")
        if not isinstance(self.condition_label, str) or not self.condition_label.strip():
            raise ConfigurationError("condition_label must be a non-empty string.")
        if not isinstance(self.stimulus, StereoStimulusSpec):
            raise ConfigurationError("Nof1Condition.stimulus must be a StereoStimulusSpec.")
        if type(self.is_control) is not bool:
            raise ConfigurationError("Nof1Condition.is_control must be a boolean.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "condition_code": self.condition_code,
            "condition_label": self.condition_label,
            "stimulus": self.stimulus.to_dict(),
            "is_control": self.is_control,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Nof1Condition:
        return cls(
            condition_code=str(raw["condition_code"]),
            condition_label=str(raw["condition_label"]),
            stimulus=StereoStimulusSpec.from_dict(raw["stimulus"]),
            is_control=bool(raw.get("is_control", False)),
        )


@dataclass(frozen=True, slots=True)
class PlannedSession:
    """One scheduled session slot visible during blinded execution (neutral code only)."""

    session_index: int
    session_id: str
    block_index: int
    condition_code: str
    status: Literal["planned", "completed", "skipped", "aborted"] = "planned"
    completed_at_utc: str | None = None
    recording_dir: str | None = None

    def __post_init__(self) -> None:
        if type(self.session_index) is not int or self.session_index < 1:
            raise ConfigurationError("session_index must be a positive integer.")
        if type(self.block_index) is not int or self.block_index < 1:
            raise ConfigurationError("block_index must be a positive integer.")
        if not isinstance(self.session_id, str) or not self.session_id.strip():
            raise ConfigurationError("session_id must be a non-empty string.")
        if not isinstance(self.condition_code, str) or not self.condition_code.strip():
            raise ConfigurationError("condition_code must be a non-empty string.")
        if self.status not in ("planned", "completed", "skipped", "aborted"):
            raise ConfigurationError("Invalid PlannedSession.status.")
        if self.completed_at_utc is not None:
            _validate_utc(self.completed_at_utc, "completed_at_utc")

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_index": self.session_index,
            "session_id": self.session_id,
            "block_index": self.block_index,
            "condition_code": self.condition_code,
            "status": self.status,
            "completed_at_utc": self.completed_at_utc,
            "recording_dir": self.recording_dir,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> PlannedSession:
        return cls(
            session_index=int(raw["session_index"]),
            session_id=str(raw["session_id"]),
            block_index=int(raw["block_index"]),
            condition_code=str(raw["condition_code"]),
            status=raw.get("status", "planned"),
            completed_at_utc=raw.get("completed_at_utc"),
            recording_dir=raw.get("recording_dir"),
        )


@dataclass(frozen=True, slots=True)
class UnblindedConditionSummary:
    """Descriptive condition-level summary produced only after explicit unblinding."""

    condition_code: str
    condition_label: str
    stimulus_kind: str
    stimulus_sha256: str
    is_control: bool
    planned_count: int
    completed_count: int
    skipped_or_aborted_count: int
    deviation_count: int
    rating_medians: Mapping[str, float]
    rating_iqrs: Mapping[str, float]
    rating_counts: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class UnblindedSeriesReport:
    """Transparent post-series unblinded report for an N-of-1 crossover study."""

    study_id: str
    participant_code: str
    protocol_id: str
    unblinded_at_utc: str
    early_unblind: bool
    remaining_planned_sessions: int
    blinding_guess_total: int
    blinding_guess_correct: int
    condition_summaries: tuple[UnblindedConditionSummary, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "study_id": self.study_id,
            "participant_code": self.participant_code,
            "protocol_id": self.protocol_id,
            "unblinded_at_utc": self.unblinded_at_utc,
            "early_unblind": self.early_unblind,
            "remaining_planned_sessions": self.remaining_planned_sessions,
            "blinding_guess_total": self.blinding_guess_total,
            "blinding_guess_correct": self.blinding_guess_correct,
            "condition_summaries": [
                {
                    "condition_code": s.condition_code,
                    "condition_label": s.condition_label,
                    "stimulus_kind": s.stimulus_kind,
                    "stimulus_sha256": s.stimulus_sha256,
                    "is_control": s.is_control,
                    "planned_count": s.planned_count,
                    "completed_count": s.completed_count,
                    "skipped_or_aborted_count": s.skipped_or_aborted_count,
                    "deviation_count": s.deviation_count,
                    "rating_medians": dict(s.rating_medians),
                    "rating_iqrs": dict(s.rating_iqrs),
                    "rating_counts": dict(s.rating_counts),
                }
                for s in self.condition_summaries
            ],
        }


class Nof1CrossoverStudy:
    """First-class blinded N-of-1 multi-session crossover series manager."""

    def __init__(
        self,
        *,
        study_id: str,
        participant_code: str,
        protocol: ListeningProtocol,
        conditions: Sequence[Nof1Condition],
        planned_sessions: Sequence[PlannedSession],
        blocks_per_series: int,
        seed: int,
        created_at_utc: str,
        blinding_mode: Literal["single_blind_self", "open_label"] = "single_blind_self",
        subjective_reports: Sequence[SubjectiveReport] = (),
        deviations: Sequence[ProtocolDeviation] = (),
    ) -> None:
        if not isinstance(study_id, str) or not study_id.strip():
            raise ConfigurationError("study_id must be a non-empty string.")
        if not isinstance(participant_code, str) or not participant_code.strip():
            raise ConfigurationError("participant_code must be a non-empty string.")
        if not isinstance(protocol, ListeningProtocol):
            raise ConfigurationError("protocol must be a ListeningProtocol.")
        cond_tuple = tuple(conditions)
        if len(cond_tuple) < 2:
            raise ConfigurationError("N-of-1 crossover study requires at least 2 conditions.")
        if len({c.condition_code for c in cond_tuple}) != len(cond_tuple):
            raise ConfigurationError("Condition codes must be unique.")
        if len({c.condition_label for c in cond_tuple}) != len(cond_tuple):
            raise ConfigurationError("Condition labels must be unique.")
        _validate_utc(created_at_utc, "created_at_utc")

        self.study_id = study_id.strip()
        self.participant_code = participant_code.strip()
        self.protocol = protocol
        self._conditions: dict[str, Nof1Condition] = {c.condition_code: c for c in cond_tuple}
        self._sessions: list[PlannedSession] = list(planned_sessions)
        self.blocks_per_series = blocks_per_series
        self.seed = seed
        self.created_at_utc = created_at_utc
        self.blinding_mode = blinding_mode
        self._reports: list[SubjectiveReport] = list(subjective_reports)
        self._deviations: list[ProtocolDeviation] = list(deviations)

    @classmethod
    def create(
        cls,
        *,
        study_id: str,
        participant_code: str,
        protocol: ListeningProtocol,
        conditions: Sequence[Nof1Condition],
        blocks_per_series: int = 3,
        seed: int = 42,
        blinding_mode: Literal["single_blind_self", "open_label"] = "single_blind_self",
    ) -> Nof1CrossoverStudy:
        """Create a seeded, block-balanced randomized N-of-1 crossover series."""
        if type(blocks_per_series) is not int or blocks_per_series < 1:
            raise ConfigurationError("blocks_per_series must be a positive integer.")
        if type(seed) is not int or seed < 0:
            raise ConfigurationError("seed must be a non-negative integer.")
        cond_list = list(conditions)
        if len(cond_list) < 2:
            raise ConfigurationError("N-of-1 crossover study requires at least 2 conditions.")

        rng = random.Random(seed)
        codes = [c.condition_code for c in cond_list]
        planned: list[PlannedSession] = []
        last_code: str | None = None
        seq = 1
        for block_idx in range(1, blocks_per_series + 1):
            block_order = list(codes)
            rng.shuffle(block_order)
            # Avoid immediate consecutive repeats across block boundaries when >= 3 conditions exist.
            if last_code is not None and len(block_order) >= 3 and block_order[0] == last_code:
                block_order[0], block_order[-1] = block_order[-1], block_order[0]
            for code in block_order:
                planned.append(
                    PlannedSession(
                        session_index=seq,
                        session_id=f"{study_id}-S{seq:03d}",
                        block_index=block_idx,
                        condition_code=code,
                    )
                )
                seq += 1
            last_code = block_order[-1]

        return cls(
            study_id=study_id,
            participant_code=participant_code,
            protocol=protocol,
            conditions=cond_list,
            planned_sessions=planned,
            blocks_per_series=blocks_per_series,
            seed=seed,
            created_at_utc=datetime.now(UTC).isoformat(),
            blinding_mode=blinding_mode,
        )

    @property
    def planned_sessions(self) -> tuple[PlannedSession, ...]:
        """Blinded schedule view exposing only neutral condition codes."""
        return tuple(self._sessions)

    @property
    def deviations(self) -> tuple[ProtocolDeviation, ...]:
        return tuple(self._deviations)

    @property
    def subjective_reports(self) -> tuple[SubjectiveReport, ...]:
        return tuple(self._reports)

    def next_planned_session(self) -> PlannedSession | None:
        """Return the next uncompleted session slot (neutral condition_code only)."""
        for slot in self._sessions:
            if slot.status == "planned":
                return slot
        return None

    def get_session(self, session_id: str) -> PlannedSession:
        for slot in self._sessions:
            if slot.session_id == session_id:
                return slot
        raise ConfigurationError(f"Unknown session_id '{session_id}' in study '{self.study_id}'.")

    def resolve_stimulus_for_session(self, session_id: str) -> StereoStimulusSpec:
        """Resolve the deterministic audio stimulus for playback without exposing the condition label."""
        slot = self.get_session(session_id)
        return self._conditions[slot.condition_code].stimulus

    def record_session_outcome(
        self,
        session_id: str,
        *,
        status: Literal["completed", "skipped", "aborted"] = "completed",
        recording_dir: str | None = None,
        subjective_report: SubjectiveReport | None = None,
        deviations: Sequence[ProtocolDeviation] = (),
        consent: SessionConsent | None = None,
    ) -> PlannedSession:
        """Record actual session completion/skip/abort, deviations, and optional subjective report."""
        if status not in ("completed", "skipped", "aborted"):
            raise ConfigurationError("Outcome status must be 'completed', 'skipped', or 'aborted'.")
        target_index: int | None = None
        for idx, slot in enumerate(self._sessions):
            if slot.session_id == session_id:
                target_index = idx
                break
        if target_index is None:
            raise ConfigurationError(f"Unknown session_id '{session_id}' in study '{self.study_id}'.")
        existing = self._sessions[target_index]
        if existing.status != "planned":
            raise ConfigurationError(f"Session '{session_id}' already has recorded outcome '{existing.status}'.")

        if subjective_report is not None:
            if subjective_report.session_id != session_id:
                raise ConfigurationError("SubjectiveReport.session_id must match session_id.")
            if subjective_report.condition_code != existing.condition_code:
                raise ConfigurationError("SubjectiveReport.condition_code must match the session's neutral code.")
            if subjective_report.notes:
                authorize_capture(consent, ConsentScope.SENSORY_FREETEXT, required=True)
            if any(r.report_id == subjective_report.report_id for r in self._reports):
                raise ConfigurationError(f"Duplicate SubjectiveReport report_id '{subjective_report.report_id}'.")
            self._reports.append(subjective_report)

        for dev in deviations:
            if dev.session_id != session_id:
                raise ConfigurationError("ProtocolDeviation.session_id must match session_id.")
            self._deviations.append(dev)

        updated = PlannedSession(
            session_index=existing.session_index,
            session_id=existing.session_id,
            block_index=existing.block_index,
            condition_code=existing.condition_code,
            status=status,
            completed_at_utc=datetime.now(UTC).isoformat(),
            recording_dir=recording_dir,
        )
        self._sessions[target_index] = updated
        return updated

    def blinded_schedule_dict(self) -> dict[str, Any]:
        """Serialize ONLY blinded schedule, protocol, outcomes, deviations, and reports (no labels/specs)."""
        return {
            "schema_version": 1,
            "study_id": self.study_id,
            "participant_code": self.participant_code,
            "created_at_utc": self.created_at_utc,
            "blinding_mode": self.blinding_mode,
            "blocks_per_series": self.blocks_per_series,
            "seed": self.seed,
            "condition_codes": sorted(self._conditions),
            "protocol": self.protocol.to_dict(),
            "planned_sessions": [s.to_dict() for s in self._sessions],
            "subjective_reports": [r.to_dict() for r in self._reports],
            "deviations": [d.to_dict() for d in self._deviations],
        }

    def blinding_key_dict(self) -> dict[str, Any]:
        """Serialize the sealed blinding key separately so schedule inspection cannot reveal labels."""
        return {
            "schema_version": 1,
            "study_id": self.study_id,
            "conditions": [self._conditions[code].to_dict() for code in sorted(self._conditions)],
        }

    def save(self, study_dir: Path) -> tuple[Path, Path]:
        """Atomically persist schedule.json (blinded) and blinding_key.json (sealed) separately."""
        root = Path(study_dir)
        root.mkdir(parents=True, exist_ok=True)
        schedule_path = root / "schedule.json"
        key_path = root / "blinding_key.json"
        atomic_write_json(schedule_path, self.blinded_schedule_dict())
        atomic_write_json(key_path, self.blinding_key_dict())
        return schedule_path, key_path

    @classmethod
    def load(cls, study_dir: Path) -> Nof1CrossoverStudy:
        """Load a persisted N-of-1 crossover study from schedule.json and blinding_key.json."""
        root = Path(study_dir)
        schedule_path = root / "schedule.json"
        key_path = root / "blinding_key.json"
        if not schedule_path.is_file() or not key_path.is_file():
            raise ConfigurationError(f"Expected both schedule.json and blinding_key.json in {root}.")
        try:
            sched = json.loads(schedule_path.read_text(encoding="utf-8"))
            key = json.loads(key_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ConfigurationError(f"Cannot read N-of-1 study files in {root}: {error}") from error
        if sched.get("study_id") != key.get("study_id"):
            raise ConfigurationError("Mismatched study_id between schedule.json and blinding_key.json.")
        return cls(
            study_id=str(sched["study_id"]),
            participant_code=str(sched["participant_code"]),
            protocol=ListeningProtocol.from_dict(sched["protocol"]),
            conditions=[Nof1Condition.from_dict(c) for c in key["conditions"]],
            planned_sessions=[PlannedSession.from_dict(s) for s in sched["planned_sessions"]],
            blocks_per_series=int(sched["blocks_per_series"]),
            seed=int(sched["seed"]),
            created_at_utc=str(sched["created_at_utc"]),
            blinding_mode=sched.get("blinding_mode", "single_blind_self"),
            subjective_reports=[SubjectiveReport.from_dict(r) for r in sched.get("subjective_reports", ())],
            deviations=[ProtocolDeviation.from_dict(d) for d in sched.get("deviations", ())],
        )

    def unblind(self, *, force: bool = False) -> UnblindedSeriesReport:
        """Unblind the crossover series and compute descriptive condition summaries.

        Refuses to unblind while planned sessions remain unless ``force=True``, in which
        case ``early_unblind=True`` is explicitly recorded in the report.
        """
        remaining = sum(1 for s in self._sessions if s.status == "planned")
        if remaining > 0 and not force:
            raise ConfigurationError(
                f"Cannot unblind study '{self.study_id}' with {remaining} planned session(s) remaining. "
                "Complete the series first or pass force=True to record an early unblinding."
            )

        guess_total = 0
        guess_correct = 0
        for report in self._reports:
            if report.perceived_condition_guess is not None:
                guess_total += 1
                actual_cond = self._conditions[report.condition_code]
                guess_norm = report.perceived_condition_guess.strip().lower()
                if guess_norm in {actual_cond.condition_label.lower(), actual_cond.stimulus.kind.value.lower()}:
                    guess_correct += 1

        summaries: list[UnblindedConditionSummary] = []
        for code in sorted(self._conditions):
            cond = self._conditions[code]
            slots = [s for s in self._sessions if s.condition_code == code]
            slot_ids = {s.session_id for s in slots}
            completed = sum(1 for s in slots if s.status == "completed")
            skipped_aborted = sum(1 for s in slots if s.status in ("skipped", "aborted"))
            dev_count = sum(1 for d in self._deviations if d.session_id in slot_ids)

            scale_values: dict[str, list[float]] = {}
            for report in self._reports:
                if report.condition_code == code:
                    for key, val in report.ratings.items():
                        scale_values.setdefault(key, []).append(val)

            medians: dict[str, float] = {}
            iqrs: dict[str, float] = {}
            counts: dict[str, int] = {}
            for key, vals in sorted(scale_values.items()):
                arr = np.asarray(vals, dtype=np.float64)
                medians[key] = float(np.median(arr))
                q75, q25 = np.percentile(arr, [75.0, 25.0])
                iqrs[key] = float(q75 - q25)
                counts[key] = int(arr.size)

            summaries.append(
                UnblindedConditionSummary(
                    condition_code=code,
                    condition_label=cond.condition_label,
                    stimulus_kind=cond.stimulus.kind.value,
                    stimulus_sha256=cond.stimulus.spec_sha256(),
                    is_control=cond.is_control,
                    planned_count=len(slots),
                    completed_count=completed,
                    skipped_or_aborted_count=skipped_aborted,
                    deviation_count=dev_count,
                    rating_medians=medians,
                    rating_iqrs=iqrs,
                    rating_counts=counts,
                )
            )

        return UnblindedSeriesReport(
            study_id=self.study_id,
            participant_code=self.participant_code,
            protocol_id=self.protocol.protocol_id,
            unblinded_at_utc=datetime.now(UTC).isoformat(),
            early_unblind=remaining > 0,
            remaining_planned_sessions=remaining,
            blinding_guess_total=guess_total,
            blinding_guess_correct=guess_correct,
            condition_summaries=tuple(summaries),
        )


def start_hemiscope_recording(
    session_dir: Path,
    *,
    study: Nof1CrossoverStudy,
    session_id: str,
    consent: SessionConsent,
    preflight: PlaybackPreflightRecord,
    devices: Sequence[DeviceDescriptor] = (),
    timing_tier: TimingTier = TimingTier.TIER1_SOFTWARE_BLOCK,
    timing_qualification: PhysicalTimingQualification | None = None,
) -> SessionRecorder:
    """Start a crash-recoverable Hemiscope SessionRecorder without leaking concealed condition labels."""
    if not isinstance(preflight, PlaybackPreflightRecord):
        raise ConfigurationError("start_hemiscope_recording requires a PlaybackPreflightRecord.")
    slot = study.get_session(session_id)
    stimulus = study.resolve_stimulus_for_session(session_id)

    if not preflight.is_cleared_for_open_loop:
        raise ConfigurationError(
            "Playback preflight did not clear open-loop safety checks (verify non-auditory stop and Bluetooth warning)."
        )
    if stimulus.kind == StimulusKind.BINAURAL and not preflight.is_cleared_for_binaural:
        raise ConfigurationError(
            "Binaural condition blocked: stereo L/R preflight failed (speakers, swapped channels, or crossfeed)."
        )

    # Record ONLY blinded neutral provenance in manifest.json; concealed label stays in blinding_key.json.
    blinded_protocol = {
        "study_id": study.study_id,
        "protocol_id": study.protocol.protocol_id,
        "protocol_version": study.protocol.version,
        "session_index": slot.session_index,
        "block_index": slot.block_index,
        "condition_code": slot.condition_code,
        "stimulus_sha256": stimulus.spec_sha256(),
        "blinding_mode": study.blinding_mode,
        "preflight": preflight.to_dict(),
    }
    return SessionRecorder(
        session_dir,
        session_id=session_id,
        consent=consent,
        app_name="hemiscope",
        timing_tier=timing_tier,
        timing_qualification=timing_qualification,
        devices=devices,
        app_protocol=blinded_protocol,
    )
