# SPDX-License-Identifier: Apache-2.0
"""Deterministic 48 kHz stereo auditory stimulus synthesis and preflight contracts.

Supports binaural beats, monaural (physical-beat) controls, amplitude-modulated /
isochronic tones, and nonbeat controls, plus separately versioned ambient, music,
and narration layer metadata. All synthesis is deterministic from explicit parameters,
seeds, and generator version.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import wave
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

import numpy as np
import numpy.typing as npt

from packscope.errors import ConfigurationError

DEFAULT_SAMPLE_RATE_HZ = 48_000
MAX_SAFE_LEVEL_DBFS = -6.0
HARD_HEADROOM_PEAK = 10.0 ** (-3.0 / 20.0)
GENERATOR_VERSION = "hemiscope-dsp-0.1.0"


class StimulusKind(StrEnum):
    """Explicit auditory stimulation condition categories (never treated as interchangeable)."""

    BINAURAL = "binaural"
    MONAURAL = "monaural"
    AMPLITUDE_MODULATED = "amplitude_modulated"
    NONBEAT_CONTROL = "nonbeat_control"


def _dbfs_to_linear(dbfs: float) -> float:
    return float(10.0 ** (dbfs / 20.0))


def _linear_to_dbfs(amplitude: float) -> float:
    if amplitude <= 0.0:
        return -math.inf
    return float(20.0 * math.log10(amplitude))


def _raised_cosine_envelope(num_samples: int, fade_in_samples: int, fade_out_samples: int) -> npt.NDArray[np.float64]:
    """Smooth raised-cosine fade-in, flat 1.0 sustain, and raised-cosine fade-out."""
    env = np.ones(num_samples, dtype=np.float64)
    if fade_in_samples > 0:
        n_in = min(fade_in_samples, num_samples)
        phase = np.linspace(0.0, math.pi, n_in, endpoint=True)
        env[:n_in] *= 0.5 * (1.0 - np.cos(phase))
    if fade_out_samples > 0:
        n_out = min(fade_out_samples, num_samples)
        phase = np.linspace(0.0, math.pi, n_out, endpoint=True)
        env[-n_out:] *= 0.5 * (1.0 + np.cos(phase))
    return env


def _generate_colored_noise(
    num_samples: int,
    color: Literal["white", "pink", "brown"],
    seed: int,
) -> npt.NDArray[np.float64]:
    """Generate unit-RMS stereo deterministic noise (two independent L/R channels)."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((num_samples, 2))
    if color == "white":
        raw = white
    else:
        spectrum = np.fft.rfft(white, axis=0)
        freqs = np.fft.rfftfreq(num_samples)
        scale = np.ones_like(freqs)
        exponent = 0.5 if color == "pink" else 1.0
        scale[1:] = 1.0 / np.power(freqs[1:], exponent)
        scale[0] = 0.0  # Remove DC offset
        raw = np.fft.irfft(spectrum * scale[:, None], n=num_samples, axis=0)
    rms = float(np.sqrt(np.mean(raw**2)))
    if rms <= 0.0 or not math.isfinite(rms):
        return np.zeros((num_samples, 2), dtype=np.float64)
    return (raw / rms).astype(np.float64)


@dataclass(frozen=True, slots=True)
class AudioLayerSpec:
    """Separately controlled and versioned ambient, music, or narration audio layer."""

    layer_id: str
    kind: Literal["ambient_noise", "music", "narration"]
    gain_dbfs: float = -28.0
    noise_color: Literal["white", "pink", "brown"] | None = None
    asset_sha256: str | None = None
    seed: int = 0
    version: str = "v1"
    description: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.layer_id, str) or not self.layer_id.strip():
            raise ConfigurationError("AudioLayerSpec.layer_id must be a non-empty string.")
        if self.kind not in ("ambient_noise", "music", "narration"):
            raise ConfigurationError("AudioLayerSpec.kind must be 'ambient_noise', 'music', or 'narration'.")
        if isinstance(self.gain_dbfs, bool) or not math.isfinite(self.gain_dbfs):
            raise ConfigurationError("AudioLayerSpec.gain_dbfs must be finite.")
        if self.gain_dbfs > MAX_SAFE_LEVEL_DBFS:
            raise ConfigurationError(
                f"AudioLayerSpec.gain_dbfs ({self.gain_dbfs} dBFS) exceeds safety cap ({MAX_SAFE_LEVEL_DBFS} dBFS)."
            )
        if self.kind == "ambient_noise":
            if self.noise_color not in ("white", "pink", "brown"):
                raise ConfigurationError("ambient_noise layer requires noise_color in ('white', 'pink', 'brown').")
        else:
            if not isinstance(self.asset_sha256, str) or len(self.asset_sha256) != 64:
                raise ConfigurationError(f"{self.kind} layer requires a 64-char SHA-256 asset_sha256.")
        if type(self.seed) is not int or self.seed < 0:
            raise ConfigurationError("AudioLayerSpec.seed must be a non-negative integer.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "layer_id": self.layer_id,
            "kind": self.kind,
            "gain_dbfs": float(self.gain_dbfs),
            "noise_color": self.noise_color,
            "asset_sha256": self.asset_sha256,
            "seed": self.seed,
            "version": self.version,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> AudioLayerSpec:
        return cls(
            layer_id=str(raw["layer_id"]),
            kind=raw["kind"],
            gain_dbfs=float(raw["gain_dbfs"]),
            noise_color=raw.get("noise_color"),
            asset_sha256=raw.get("asset_sha256"),
            seed=int(raw.get("seed", 0)),
            version=str(raw.get("version", "v1")),
            description=str(raw.get("description", "")),
        )


@dataclass(frozen=True, slots=True)
class StereoStimulusSpec:
    """Complete deterministic specification for one stereo auditory stimulus condition."""

    stimulus_id: str
    kind: StimulusKind
    duration_s: float
    sample_rate_hz: int = DEFAULT_SAMPLE_RATE_HZ
    carrier_hz: float = 250.0
    beat_hz: float = 0.0
    ear_assignment: Literal["left_lower", "right_lower"] = "left_lower"
    modulation_depth: float = 1.0
    envelope_shape: Literal["sine", "raised_cosine_pulse"] = "sine"
    duty_cycle: float = 0.5
    level_dbfs: float = -18.0
    fade_in_s: float = 0.05
    fade_out_s: float = 0.05
    nonbeat_mode: Literal["carrier_tone", "silence"] = "carrier_tone"
    layers: tuple[AudioLayerSpec, ...] = ()
    seed: int = 0
    generator_version: str = GENERATOR_VERSION
    description: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.stimulus_id, str) or not self.stimulus_id.strip():
            raise ConfigurationError("stimulus_id must be a non-empty string.")
        kind = StimulusKind(self.kind)
        if type(self.sample_rate_hz) is not int or self.sample_rate_hz < 8_000:
            raise ConfigurationError("sample_rate_hz must be an integer >= 8000.")
        for name, val in (
            ("duration_s", self.duration_s),
            ("carrier_hz", self.carrier_hz),
            ("beat_hz", self.beat_hz),
            ("modulation_depth", self.modulation_depth),
            ("duty_cycle", self.duty_cycle),
            ("level_dbfs", self.level_dbfs),
            ("fade_in_s", self.fade_in_s),
            ("fade_out_s", self.fade_out_s),
        ):
            if isinstance(val, bool) or not math.isfinite(val):
                raise ConfigurationError(f"StereoStimulusSpec.{name} must be finite.")
        if self.duration_s <= 0.0:
            raise ConfigurationError("duration_s must be positive.")
        if self.fade_in_s < 0.0 or self.fade_out_s < 0.0 or (self.fade_in_s + self.fade_out_s) > self.duration_s:
            raise ConfigurationError("fade_in_s and fade_out_s must be non-negative and fit within duration_s.")
        if self.level_dbfs > MAX_SAFE_LEVEL_DBFS:
            raise ConfigurationError(
                f"level_dbfs ({self.level_dbfs} dBFS) exceeds maximum safe ceiling ({MAX_SAFE_LEVEL_DBFS} dBFS)."
            )
        if self.ear_assignment not in ("left_lower", "right_lower"):
            raise ConfigurationError("ear_assignment must be 'left_lower' or 'right_lower'.")
        if self.envelope_shape not in ("sine", "raised_cosine_pulse"):
            raise ConfigurationError("envelope_shape must be 'sine' or 'raised_cosine_pulse'.")
        if self.nonbeat_mode not in ("carrier_tone", "silence"):
            raise ConfigurationError("nonbeat_mode must be 'carrier_tone' or 'silence'.")
        if not (0.0 < self.duty_cycle < 1.0):
            raise ConfigurationError("duty_cycle must be strictly between 0 and 1.")
        if type(self.seed) is not int or self.seed < 0:
            raise ConfigurationError("seed must be a non-negative integer.")

        nyquist = self.sample_rate_hz / 2.0
        if kind == StimulusKind.NONBEAT_CONTROL:
            if self.beat_hz != 0.0:
                raise ConfigurationError("NONBEAT_CONTROL requires beat_hz == 0.0.")
            if self.nonbeat_mode == "carrier_tone" and not (20.0 <= self.carrier_hz < nyquist):
                raise ConfigurationError("carrier_hz must be in [20 Hz, Nyquist) for carrier_tone control.")
        else:
            if self.beat_hz <= 0.0:
                raise ConfigurationError(f"{kind.value} requires beat_hz > 0.")
            if kind in (StimulusKind.BINAURAL, StimulusKind.MONAURAL):
                low_f = self.carrier_hz - 0.5 * self.beat_hz
                high_f = self.carrier_hz + 0.5 * self.beat_hz
                if low_f < 20.0 or high_f >= nyquist:
                    raise ConfigurationError(
                        f"Carrier +/- beat/2 ({low_f:.2f}..{high_f:.2f} Hz) must remain within [20 Hz, Nyquist)."
                    )
            else:
                if not (20.0 <= self.carrier_hz < nyquist) or self.beat_hz >= self.carrier_hz:
                    raise ConfigurationError(
                        "AMPLITUDE_MODULATED requires 20 <= carrier_hz < Nyquist and beat_hz < carrier_hz."
                    )
                if not (0.0 < self.modulation_depth <= 1.0):
                    raise ConfigurationError("AMPLITUDE_MODULATED requires modulation_depth in (0, 1].")

        layers = tuple(self.layers)
        if len({layer.layer_id for layer in layers}) != len(layers):
            raise ConfigurationError("AudioLayerSpec layer_id values must be unique within a stimulus.")
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "layers", layers)

    @property
    def left_frequency_hz(self) -> float:
        """Primary tone frequency delivered to the left channel (center frequency for AM/monaural)."""
        if self.kind != StimulusKind.BINAURAL:
            return float(self.carrier_hz)
        offset = -0.5 * self.beat_hz if self.ear_assignment == "left_lower" else 0.5 * self.beat_hz
        return float(self.carrier_hz + offset)

    @property
    def right_frequency_hz(self) -> float:
        """Primary tone frequency delivered to the right channel (center frequency for AM/monaural)."""
        if self.kind != StimulusKind.BINAURAL:
            return float(self.carrier_hz)
        offset = 0.5 * self.beat_hz if self.ear_assignment == "left_lower" else -0.5 * self.beat_hz
        return float(self.carrier_hz + offset)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stimulus_id": self.stimulus_id,
            "kind": self.kind.value,
            "duration_s": float(self.duration_s),
            "sample_rate_hz": self.sample_rate_hz,
            "carrier_hz": float(self.carrier_hz),
            "beat_hz": float(self.beat_hz),
            "ear_assignment": self.ear_assignment,
            "modulation_depth": float(self.modulation_depth),
            "envelope_shape": self.envelope_shape,
            "duty_cycle": float(self.duty_cycle),
            "level_dbfs": float(self.level_dbfs),
            "fade_in_s": float(self.fade_in_s),
            "fade_out_s": float(self.fade_out_s),
            "nonbeat_mode": self.nonbeat_mode,
            "layers": [layer.to_dict() for layer in self.layers],
            "seed": self.seed,
            "generator_version": self.generator_version,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> StereoStimulusSpec:
        return cls(
            stimulus_id=str(raw["stimulus_id"]),
            kind=StimulusKind(raw["kind"]),
            duration_s=float(raw["duration_s"]),
            sample_rate_hz=int(raw.get("sample_rate_hz", DEFAULT_SAMPLE_RATE_HZ)),
            carrier_hz=float(raw.get("carrier_hz", 250.0)),
            beat_hz=float(raw.get("beat_hz", 0.0)),
            ear_assignment=raw.get("ear_assignment", "left_lower"),
            modulation_depth=float(raw.get("modulation_depth", 1.0)),
            envelope_shape=raw.get("envelope_shape", "sine"),
            duty_cycle=float(raw.get("duty_cycle", 0.5)),
            level_dbfs=float(raw.get("level_dbfs", -18.0)),
            fade_in_s=float(raw.get("fade_in_s", 0.05)),
            fade_out_s=float(raw.get("fade_out_s", 0.05)),
            nonbeat_mode=raw.get("nonbeat_mode", "carrier_tone"),
            layers=tuple(AudioLayerSpec.from_dict(item) for item in raw.get("layers", ())),
            seed=int(raw.get("seed", 0)),
            generator_version=str(raw.get("generator_version", GENERATOR_VERSION)),
            description=str(raw.get("description", "")),
        )

    def spec_sha256(self) -> str:
        """Deterministic SHA-256 digest of the canonical stimulus parameters."""
        canonical = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True, slots=True)
class SynthesizedAudio:
    """Immutable deterministic stereo PCM buffer with provenance hashes and level diagnostics."""

    spec: StereoStimulusSpec
    samples: npt.NDArray[np.float64]
    sample_rate_hz: int
    pcm_sha256: str
    peak_dbfs: float
    rms_left_dbfs: float
    rms_right_dbfs: float
    channel_correlation: float


def synthesize_stereo(spec: StereoStimulusSpec) -> SynthesizedAudio:
    """Deterministically synthesize a stereo float64 buffer (shape: n_samples x 2, L/R)."""
    if not isinstance(spec, StereoStimulusSpec):
        raise ConfigurationError("synthesize_stereo expects a StereoStimulusSpec.")

    num_samples = max(1, int(round(spec.duration_s * spec.sample_rate_hz)))
    t = np.arange(num_samples, dtype=np.float64) / float(spec.sample_rate_hz)
    amp = _dbfs_to_linear(spec.level_dbfs)

    if spec.kind == StimulusKind.BINAURAL:
        left = amp * np.sin(2.0 * math.pi * spec.left_frequency_hz * t)
        right = amp * np.sin(2.0 * math.pi * spec.right_frequency_hz * t)
    elif spec.kind == StimulusKind.MONAURAL:
        f_low = spec.carrier_hz - 0.5 * spec.beat_hz
        f_high = spec.carrier_hz + 0.5 * spec.beat_hz
        # Scale by 0.5 so peak amplitude matches the requested level_dbfs without clipping.
        mono = 0.5 * amp * (np.sin(2.0 * math.pi * f_low * t) + np.sin(2.0 * math.pi * f_high * t))
        left = mono
        right = mono.copy()
    elif spec.kind == StimulusKind.AMPLITUDE_MODULATED:
        carrier = np.sin(2.0 * math.pi * spec.carrier_hz * t)
        if spec.envelope_shape == "sine":
            mod = 1.0 - 0.5 * spec.modulation_depth * (1.0 - np.cos(2.0 * math.pi * spec.beat_hz * t))
        else:
            phase = np.mod(spec.beat_hz * t, 1.0)
            pulse = np.where(
                phase < spec.duty_cycle,
                0.5 * (1.0 - np.cos(2.0 * math.pi * phase / spec.duty_cycle)),
                0.0,
            )
            mod = (1.0 - spec.modulation_depth) + spec.modulation_depth * pulse
        mono = amp * mod * carrier
        left = mono
        right = mono.copy()
    else:  # NONBEAT_CONTROL
        if spec.nonbeat_mode == "silence":
            left = np.zeros(num_samples, dtype=np.float64)
            right = np.zeros(num_samples, dtype=np.float64)
        else:
            mono = amp * np.sin(2.0 * math.pi * spec.carrier_hz * t)
            left = mono
            right = mono.copy()

    stereo = np.column_stack((left, right)).astype(np.float64)

    # Mix any deterministic ambient noise layers (music/narration layers carry asset hashes for external mixing).
    for layer in spec.layers:
        if layer.kind == "ambient_noise":
            assert layer.noise_color is not None
            noise = _generate_colored_noise(num_samples, layer.noise_color, layer.seed + spec.seed)
            stereo = stereo + _dbfs_to_linear(layer.gain_dbfs) * noise

    fade_in_samples = int(round(spec.fade_in_s * spec.sample_rate_hz))
    fade_out_samples = int(round(spec.fade_out_s * spec.sample_rate_hz))
    envelope = _raised_cosine_envelope(num_samples, fade_in_samples, fade_out_samples)
    stereo = np.ascontiguousarray(stereo * envelope[:, None], dtype="<f8")

    peak = float(np.max(np.abs(stereo))) if stereo.size else 0.0
    if not math.isfinite(peak):
        raise ConfigurationError("Synthesized stereo audio contains non-finite values.")
    if peak > HARD_HEADROOM_PEAK:
        raise ConfigurationError(
            f"Combined stimulus + layers peak ({_linear_to_dbfs(peak):.2f} dBFS) exceeds -3.0 dBFS headroom cap. "
            "Reduce level_dbfs or layer gain_dbfs."
        )

    rms_l = float(np.sqrt(np.mean(stereo[:, 0] ** 2)))
    rms_r = float(np.sqrt(np.mean(stereo[:, 1] ** 2)))
    std_l = float(np.std(stereo[:, 0]))
    std_r = float(np.std(stereo[:, 1]))
    if std_l > 0.0 and std_r > 0.0:
        corr = float(np.corrcoef(stereo[:, 0], stereo[:, 1])[0, 1])
    else:
        corr = 1.0 if std_l == std_r == 0.0 else 0.0

    pcm_sha = hashlib.sha256(stereo.tobytes(order="C")).hexdigest()
    stereo.setflags(write=False)
    return SynthesizedAudio(
        spec=spec,
        samples=stereo,
        sample_rate_hz=spec.sample_rate_hz,
        pcm_sha256=pcm_sha,
        peak_dbfs=_linear_to_dbfs(peak),
        rms_left_dbfs=_linear_to_dbfs(rms_l),
        rms_right_dbfs=_linear_to_dbfs(rms_r),
        channel_correlation=corr,
    )


def write_wav_pcm16(audio: SynthesizedAudio, destination: Path) -> str:
    """Atomically export SynthesizedAudio as a standard 16-bit stereo WAV file and return its SHA-256."""
    if not isinstance(audio, SynthesizedAudio):
        raise ConfigurationError("write_wav_pcm16 expects a SynthesizedAudio instance.")
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(audio.samples, -1.0, 1.0)
    pcm16 = np.rint(clipped * 32767.0).astype("<i2")

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            delete=False,
            dir=target.parent,
            suffix=".tmp",
        ) as handle:
            tmp_path = Path(handle.name)
            with wave.open(handle, "wb") as wav_file:
                wav_file.setnchannels(2)
                wav_file.setsampwidth(2)
                wav_file.setframerate(audio.sample_rate_hz)
                wav_file.writeframes(pcm16.tobytes(order="C"))
            handle.flush()
            os.fsync(handle.fileno())
        digest = hashlib.sha256(tmp_path.read_bytes()).hexdigest()
        os.replace(tmp_path, target)
        tmp_path = None
        return digest
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


@dataclass(frozen=True, slots=True)
class PlaybackPreflightRecord:
    """Explicit L/R stereo routing, comfort level, and safety preflight record."""

    output_device_name: str
    connection_type: Literal["wired_headphones", "usb_dac_wired", "bluetooth", "speakers", "other"]
    left_ear_confirmed: bool
    right_ear_confirmed: bool
    swapped_detected: bool
    mono_crossfeed_suspected: bool
    approved_level_dbfs: float
    non_auditory_stop_verified: bool
    checked_at_utc: str
    bluetooth_warning_acknowledged: bool = False
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.output_device_name, str) or not self.output_device_name.strip():
            raise ConfigurationError("output_device_name is required for playback preflight.")
        if self.connection_type not in ("wired_headphones", "usb_dac_wired", "bluetooth", "speakers", "other"):
            raise ConfigurationError("Invalid connection_type in PlaybackPreflightRecord.")
        for flag_name in (
            "left_ear_confirmed",
            "right_ear_confirmed",
            "swapped_detected",
            "mono_crossfeed_suspected",
            "non_auditory_stop_verified",
            "bluetooth_warning_acknowledged",
        ):
            if type(getattr(self, flag_name)) is not bool:
                raise ConfigurationError(f"PlaybackPreflightRecord.{flag_name} must be a boolean.")
        if isinstance(self.approved_level_dbfs, bool) or not math.isfinite(self.approved_level_dbfs):
            raise ConfigurationError("approved_level_dbfs must be finite.")
        if self.approved_level_dbfs > MAX_SAFE_LEVEL_DBFS:
            raise ConfigurationError(
                f"approved_level_dbfs ({self.approved_level_dbfs} dBFS) exceeds safety cap ({MAX_SAFE_LEVEL_DBFS})."
            )
        try:
            parsed = datetime.fromisoformat(self.checked_at_utc)
        except ValueError as error:
            raise ConfigurationError("checked_at_utc must be a UTC ISO-8601 timestamp.") from error
        if parsed.tzinfo is None or parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
            raise ConfigurationError("checked_at_utc must specify UTC.")

    @property
    def is_cleared_for_open_loop(self) -> bool:
        """Basic safety clearance for any non-binaural auditory session."""
        bt_ok = self.connection_type != "bluetooth" or self.bluetooth_warning_acknowledged
        return self.non_auditory_stop_verified and bt_ok

    @property
    def is_cleared_for_binaural(self) -> bool:
        """Strict stereo isolation clearance required before binaural-beat conditions."""
        return (
            self.is_cleared_for_open_loop
            and self.connection_type != "speakers"
            and self.left_ear_confirmed
            and self.right_ear_confirmed
            and not self.swapped_detected
            and not self.mono_crossfeed_suspected
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_device_name": self.output_device_name,
            "connection_type": self.connection_type,
            "left_ear_confirmed": self.left_ear_confirmed,
            "right_ear_confirmed": self.right_ear_confirmed,
            "swapped_detected": self.swapped_detected,
            "mono_crossfeed_suspected": self.mono_crossfeed_suspected,
            "approved_level_dbfs": float(self.approved_level_dbfs),
            "non_auditory_stop_verified": self.non_auditory_stop_verified,
            "checked_at_utc": self.checked_at_utc,
            "bluetooth_warning_acknowledged": self.bluetooth_warning_acknowledged,
            "notes": self.notes,
        }
