# SPDX-License-Identifier: Apache-2.0
"""Safe open-loop stereo playback controller for Hemiscope (Tier 1 qualified).

Enforces stereo L/R preflight clearance, participant-approved level ceiling,
always-accessible non-auditory stop with raised-cosine fade-out, underrun
accounting, and planned/requested/rendered/observed event recording without
performing disk or analysis I/O inside the audio callback.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import numpy as np
import numpy.typing as npt

from hemiscope.protocol import ProtocolDeviation
from hemiscope.synthesis import (
    MAX_SAFE_LEVEL_DBFS,
    PlaybackPreflightRecord,
    StimulusKind,
    SynthesizedAudio,
)
from packscope.errors import ConfigurationError, OptionalDependencyError
from packscope.io.recording import EventPhase, SessionRecorder
from packscope.models import ClockDomain


@dataclass(frozen=True, slots=True)
class PlaybackSafetyConfig:
    """Safety and audit parameters for open-loop auditory playback."""

    fade_out_on_stop_s: float = 0.05
    max_allowed_level_dbfs: float = MAX_SAFE_LEVEL_DBFS
    block_size_frames: int = 1024
    max_underruns_before_flag: int = 1

    def __post_init__(self) -> None:
        if isinstance(self.fade_out_on_stop_s, bool) or not math.isfinite(self.fade_out_on_stop_s):
            raise ConfigurationError("fade_out_on_stop_s must be finite.")
        if self.fade_out_on_stop_s < 0.0:
            raise ConfigurationError("fade_out_on_stop_s must be non-negative.")
        if isinstance(self.max_allowed_level_dbfs, bool) or not math.isfinite(self.max_allowed_level_dbfs):
            raise ConfigurationError("max_allowed_level_dbfs must be finite.")
        if self.max_allowed_level_dbfs > MAX_SAFE_LEVEL_DBFS:
            raise ConfigurationError(
                f"max_allowed_level_dbfs ({self.max_allowed_level_dbfs}) exceeds safety cap ({MAX_SAFE_LEVEL_DBFS})."
            )
        if type(self.block_size_frames) is not int or self.block_size_frames < 64:
            raise ConfigurationError("block_size_frames must be an integer >= 64.")
        if type(self.max_underruns_before_flag) is not int or self.max_underruns_before_flag < 1:
            raise ConfigurationError("max_underruns_before_flag must be an integer >= 1.")


@dataclass(frozen=True, slots=True)
class BackendRenderResult:
    """Raw playback telemetry returned by an AudioBackend after stream completion."""

    rendered_frames: int
    underrun_count: int
    first_render_monotonic_s: float | None
    last_render_monotonic_s: float | None
    stopped_early: bool


@dataclass(frozen=True, slots=True)
class PlaybackAudit:
    """Complete post-playback audit summarizing what was actually rendered."""

    stimulus_id: str
    stimulus_sha256: str
    pcm_sha256: str
    sample_rate_hz: int
    planned_duration_s: float
    actual_rendered_frames: int
    actual_duration_s: float
    underrun_count: int
    stopped_early: bool
    stop_reason: str | None
    requested_monotonic_s: float
    first_render_monotonic_s: float | None
    ended_monotonic_s: float
    quality_flags: tuple[str, ...]
    deviation: ProtocolDeviation | None = None


@runtime_checkable
class AudioBackend(Protocol):
    """Minimal transport-independent interface for stereo float32/float64 playback."""

    def play_stereo(
        self,
        samples: npt.NDArray[np.float64],
        sample_rate_hz: int,
        *,
        block_size_frames: int,
        stop_event: threading.Event,
        fade_out_frames: int,
        device: int | str | None = None,
    ) -> BackendRenderResult:
        """Render stereo PCM blocks while honoring stop_event with a smooth fade-out."""


def _render_chunk_with_fade(
    samples: npt.NDArray[np.float64],
    cursor: int,
    frames: int,
    *,
    fading: bool,
    fade_pos: int,
    fade_total: int,
) -> tuple[npt.NDArray[np.float32], int, int, bool]:
    """Slice one stereo chunk and apply raised-cosine fade-out when stopping."""
    available = min(frames, samples.shape[0] - cursor)
    if available <= 0:
        return np.zeros((frames, 2), dtype=np.float32), 0, fade_pos, True
    chunk = samples[cursor : cursor + available].astype(np.float32, copy=True)
    finished = (cursor + available) >= samples.shape[0]

    if fading:
        if fade_total <= 0:
            chunk.fill(0.0)
            return chunk, 0, fade_pos, True
        remaining_fade = max(0, fade_total - fade_pos)
        active = min(available, remaining_fade)
        if active > 0:
            indices = np.arange(fade_pos, fade_pos + active, dtype=np.float64)
            gain = 0.5 * (1.0 + np.cos(math.pi * (indices + 1.0) / float(fade_total)))
            chunk[:active] *= gain[:, None].astype(np.float32)
        if active < available:
            chunk[active:] = 0.0
        fade_pos += active
        if fade_pos >= fade_total:
            finished = True
        rendered = active
    else:
        rendered = available

    if available < frames:
        padded = np.zeros((frames, 2), dtype=np.float32)
        padded[:available] = chunk
        chunk = padded
    return chunk, rendered, fade_pos, finished


class DryRunAudioBackend:
    """Deterministic, hardware-free playback backend for offline verification and replay tests."""

    def __init__(
        self,
        *,
        simulated_underrun_blocks: set[int] | None = None,
        on_block: Callable[[int, npt.NDArray[np.float32]], None] | None = None,
    ) -> None:
        self._underrun_blocks = set(simulated_underrun_blocks or ())
        self._on_block = on_block
        self.rendered_blocks: list[npt.NDArray[np.float32]] = []

    def play_stereo(
        self,
        samples: npt.NDArray[np.float64],
        sample_rate_hz: int,
        *,
        block_size_frames: int,
        stop_event: threading.Event,
        fade_out_frames: int,
        device: int | str | None = None,
    ) -> BackendRenderResult:
        self.rendered_blocks = []
        cursor = 0
        total = samples.shape[0]
        block_idx = 0
        rendered_frames = 0
        underruns = 0
        first_render: float | None = None
        last_render: float | None = None
        fading = False
        fade_pos = 0
        stopped_early = False

        while cursor < total:
            if stop_event.is_set() and not fading:
                fading = True
                stopped_early = True
            chunk, rendered, fade_pos, finished = _render_chunk_with_fade(
                samples,
                cursor,
                block_size_frames,
                fading=fading,
                fade_pos=fade_pos,
                fade_total=fade_out_frames,
            )
            now = time.monotonic()
            if first_render is None:
                first_render = now
            last_render = now
            if block_idx in self._underrun_blocks:
                underruns += 1
            self.rendered_blocks.append(chunk)
            if self._on_block is not None:
                self._on_block(block_idx, chunk)
            rendered_frames += rendered
            cursor += min(block_size_frames, total - cursor)
            block_idx += 1
            if finished:
                break

        return BackendRenderResult(
            rendered_frames=rendered_frames,
            underrun_count=underruns,
            first_render_monotonic_s=first_render,
            last_render_monotonic_s=last_render,
            stopped_early=stopped_early,
        )


class SoundDeviceBackend:
    """Optional PortAudio backend using lazy-imported sounddevice (no I/O inside callback)."""

    def play_stereo(
        self,
        samples: npt.NDArray[np.float64],
        sample_rate_hz: int,
        *,
        block_size_frames: int,
        stop_event: threading.Event,
        fade_out_frames: int,
        device: int | str | None = None,
    ) -> BackendRenderResult:
        try:
            import sounddevice as sd
        except ImportError as error:
            raise OptionalDependencyError("sounddevice", "audio") from error

        done = threading.Event()
        state: dict[str, Any] = {
            "cursor": 0,
            "rendered_frames": 0,
            "underruns": 0,
            "first_render": None,
            "last_render": None,
            "fading": False,
            "fade_pos": 0,
            "stopped_early": False,
        }

        def callback(outdata: npt.NDArray[np.float32], frames: int, time_info: Any, status: Any) -> None:
            if getattr(status, "output_underflow", False):
                state["underruns"] += 1
            if stop_event.is_set() and not state["fading"]:
                state["fading"] = True
                state["stopped_early"] = True
            chunk, rendered, new_fade_pos, finished = _render_chunk_with_fade(
                samples,
                state["cursor"],
                frames,
                fading=state["fading"],
                fade_pos=state["fade_pos"],
                fade_total=fade_out_frames,
            )
            outdata[:] = chunk
            now = time.monotonic()
            if state["first_render"] is None:
                state["first_render"] = now
            state["last_render"] = now
            state["cursor"] += min(frames, samples.shape[0] - state["cursor"])
            state["rendered_frames"] += rendered
            state["fade_pos"] = new_fade_pos
            if finished:
                done.set()
                raise sd.CallbackStop()

        with sd.OutputStream(
            samplerate=sample_rate_hz,
            channels=2,
            dtype="float32",
            blocksize=block_size_frames,
            device=device,
            callback=callback,
        ):
            while not done.wait(timeout=0.05):
                pass

        return BackendRenderResult(
            rendered_frames=int(state["rendered_frames"]),
            underrun_count=int(state["underruns"]),
            first_render_monotonic_s=state["first_render"],
            last_render_monotonic_s=state["last_render"],
            stopped_early=bool(state["stopped_early"]),
        )


class SafeAudioPlayer:
    """Open-loop playback controller enforcing preflight, level cap, stop override, and event audit."""

    def __init__(
        self,
        backend: AudioBackend | None = None,
        safety: PlaybackSafetyConfig | None = None,
    ) -> None:
        self._backend: AudioBackend = backend or SoundDeviceBackend()
        self._safety = safety or PlaybackSafetyConfig()
        self._stop_event = threading.Event()
        self._stop_reason: str | None = None

    def request_stop(self, reason: str = "participant_stop") -> None:
        """Non-auditory emergency/participant stop override; safe to call from any thread."""
        if not self._stop_event.is_set():
            self._stop_reason = reason.strip() or "participant_stop"
            self._stop_event.set()

    def play(
        self,
        audio: SynthesizedAudio,
        *,
        preflight: PlaybackPreflightRecord,
        recorder: SessionRecorder | None = None,
        session_id: str | None = None,
        stage_id: str = "exposure",
        trial_id: str | None = None,
        device: int | str | None = None,
    ) -> PlaybackAudit:
        """Validate safety preflight, play deterministic stereo audio, and audit actual rendering."""
        if not isinstance(audio, SynthesizedAudio):
            raise ConfigurationError("SafeAudioPlayer.play expects a SynthesizedAudio instance.")
        if not isinstance(preflight, PlaybackPreflightRecord):
            raise ConfigurationError("SafeAudioPlayer.play requires a PlaybackPreflightRecord.")
        if not preflight.is_cleared_for_open_loop:
            raise ConfigurationError(
                "Playback blocked: preflight did not verify non-auditory stop or acknowledge Bluetooth warning."
            )
        if audio.spec.kind == StimulusKind.BINAURAL and not preflight.is_cleared_for_binaural:
            raise ConfigurationError(
                "Binaural playback blocked: stereo L/R preflight failed (speakers, swapped channels, or crossfeed)."
            )
        max_allowed = min(self._safety.max_allowed_level_dbfs, preflight.approved_level_dbfs)
        if audio.spec.level_dbfs > max_allowed:
            raise ConfigurationError(
                f"Stimulus level ({audio.spec.level_dbfs} dBFS) exceeds participant-approved/safety ceiling "
                f"({max_allowed} dBFS)."
            )

        self._stop_event.clear()
        self._stop_reason = None
        planned_mono = time.monotonic()
        spec_sha = audio.spec.spec_sha256()

        if recorder is not None:
            recorder.record_event(
                "audio_playback",
                phase=EventPhase.PLANNED,
                timestamp_s=planned_mono,
                host_monotonic_s=planned_mono,
                clock_domain=ClockDomain.HOST_MONOTONIC,
                trial_id=trial_id,
                payload={
                    "stage_id": stage_id,
                    "stimulus_sha256": spec_sha,
                    "pcm_sha256": audio.pcm_sha256,
                    "planned_duration_s": audio.spec.duration_s,
                    "level_dbfs": audio.spec.level_dbfs,
                },
            )

        requested_mono = time.monotonic()
        if recorder is not None:
            recorder.record_event(
                "audio_playback",
                phase=EventPhase.REQUESTED,
                timestamp_s=requested_mono,
                host_monotonic_s=requested_mono,
                clock_domain=ClockDomain.HOST_MONOTONIC,
                trial_id=trial_id,
                payload={"stage_id": stage_id, "output_device": preflight.output_device_name},
            )

        fade_out_frames = int(round(self._safety.fade_out_on_stop_s * audio.sample_rate_hz))
        result = self._backend.play_stereo(
            audio.samples,
            audio.sample_rate_hz,
            block_size_frames=self._safety.block_size_frames,
            stop_event=self._stop_event,
            fade_out_frames=fade_out_frames,
            device=device,
        )
        ended_mono = result.last_render_monotonic_s or time.monotonic()
        actual_duration_s = float(result.rendered_frames / float(audio.sample_rate_hz))

        flags: list[str] = []
        if result.underrun_count >= self._safety.max_underruns_before_flag:
            flags.append("audio_underrun")
        if result.stopped_early:
            flags.append("stopped_early")
        if preflight.connection_type == "bluetooth":
            flags.append("bluetooth_route_tier1_warning")

        deviation: ProtocolDeviation | None = None
        if result.stopped_early:
            dev_session_id = session_id or (recorder.manifest.session_id if recorder is not None else "unrecorded")
            deviation = ProtocolDeviation(
                session_id=dev_session_id,
                stage_id=stage_id,
                reason=self._stop_reason or "participant_stop",
                occurred_at_monotonic_s=ended_mono,
                planned_duration_s=audio.spec.duration_s,
                actual_duration_s=actual_duration_s,
                participant_stopped=True,
            )

        if recorder is not None:
            if result.first_render_monotonic_s is not None:
                recorder.record_event(
                    "audio_playback",
                    phase=EventPhase.RENDERED,
                    timestamp_s=result.first_render_monotonic_s,
                    host_monotonic_s=result.first_render_monotonic_s,
                    clock_domain=ClockDomain.HOST_MONOTONIC,
                    trial_id=trial_id,
                    payload={"stage_id": stage_id, "stimulus_sha256": spec_sha},
                )
            recorder.record_event(
                "audio_playback_stopped" if result.stopped_early else "audio_playback_completed",
                phase=EventPhase.OBSERVED,
                timestamp_s=ended_mono,
                host_monotonic_s=ended_mono,
                clock_domain=ClockDomain.HOST_MONOTONIC,
                trial_id=trial_id,
                payload={
                    "stage_id": stage_id,
                    "actual_rendered_frames": result.rendered_frames,
                    "actual_duration_s": actual_duration_s,
                    "underrun_count": result.underrun_count,
                    "stopped_early": result.stopped_early,
                    "stop_reason": self._stop_reason,
                },
            )
            for flag in flags:
                recorder.add_quality_flag(flag)

        return PlaybackAudit(
            stimulus_id=audio.spec.stimulus_id,
            stimulus_sha256=spec_sha,
            pcm_sha256=audio.pcm_sha256,
            sample_rate_hz=audio.sample_rate_hz,
            planned_duration_s=audio.spec.duration_s,
            actual_rendered_frames=result.rendered_frames,
            actual_duration_s=actual_duration_s,
            underrun_count=result.underrun_count,
            stopped_early=result.stopped_early,
            stop_reason=self._stop_reason if result.stopped_early else None,
            requested_monotonic_s=requested_mono,
            first_render_monotonic_s=result.first_render_monotonic_s,
            ended_monotonic_s=ended_mono,
            quality_flags=tuple(flags),
            deviation=deviation,
        )
