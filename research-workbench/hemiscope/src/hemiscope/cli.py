# SPDX-License-Identifier: Apache-2.0
"""Independent command-line entry point for Hemiscope deterministic synthesis and N-of-1 studies."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from hemiscope.protocol import ListeningProtocol, Nof1Condition, Nof1CrossoverStudy, ProtocolStage, StageKind
from hemiscope.synthesis import (
    DEFAULT_SAMPLE_RATE_HZ,
    StereoStimulusSpec,
    StimulusKind,
    synthesize_stereo,
    write_wav_pcm16,
)
from packscope.errors import ConfigurationError


def _default_nof1_protocol(exposure_s: float = 600.0) -> ListeningProtocol:
    return ListeningProtocol(
        protocol_id="hemiscope-standard-3stage",
        version="1.0",
        name="Baseline / Exposure / Recovery",
        stages=(
            ProtocolStage("baseline", StageKind.BASELINE, 300.0, "closed", "Sit comfortably with eyes closed."),
            ProtocolStage(
                "exposure",
                StageKind.EXPOSURE,
                exposure_s,
                "closed",
                "Listen passively; stop if uncomfortable.",
            ),
            ProtocolStage("recovery", StageKind.RECOVERY, 300.0, "closed", "Rest quietly after audio ends."),
        ),
    )


def _default_nof1_conditions(
    *,
    carrier_hz: float = 250.0,
    beat_hz: float = 10.0,
    duration_s: float = 600.0,
    level_dbfs: float = -18.0,
) -> tuple[Nof1Condition, ...]:
    return (
        Nof1Condition(
            condition_code="C-01",
            condition_label=f"binaural_{beat_hz:g}hz_{carrier_hz:g}hz",
            stimulus=StereoStimulusSpec(
                stimulus_id="stim-binaural",
                kind=StimulusKind.BINAURAL,
                duration_s=duration_s,
                carrier_hz=carrier_hz,
                beat_hz=beat_hz,
                level_dbfs=level_dbfs,
            ),
            is_control=False,
        ),
        Nof1Condition(
            condition_code="C-02",
            condition_label=f"monaural_{beat_hz:g}hz_{carrier_hz:g}hz",
            stimulus=StereoStimulusSpec(
                stimulus_id="stim-monaural",
                kind=StimulusKind.MONAURAL,
                duration_s=duration_s,
                carrier_hz=carrier_hz,
                beat_hz=beat_hz,
                level_dbfs=level_dbfs,
            ),
            is_control=False,
        ),
        Nof1Condition(
            condition_code="C-03",
            condition_label=f"nonbeat_control_{carrier_hz:g}hz",
            stimulus=StereoStimulusSpec(
                stimulus_id="stim-nonbeat-control",
                kind=StimulusKind.NONBEAT_CONTROL,
                duration_s=duration_s,
                carrier_hz=carrier_hz,
                beat_hz=0.0,
                level_dbfs=level_dbfs,
            ),
            is_control=True,
        ),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hemiscope",
        description="Hemiscope deterministic stereo synthesis and blinded N-of-1 crossover CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    synth = sub.add_parser("synthesize", help="Deterministically synthesize a stereo WAV stimulus.")
    synth.add_argument("--kind", choices=[k.value for k in StimulusKind], required=True)
    synth.add_argument("--carrier-hz", type=float, default=250.0)
    synth.add_argument("--beat-hz", type=float, default=0.0)
    synth.add_argument("--duration-s", type=float, default=5.0)
    synth.add_argument("--sample-rate-hz", type=int, default=DEFAULT_SAMPLE_RATE_HZ)
    synth.add_argument("--level-dbfs", type=float, default=-18.0)
    synth.add_argument("--output", type=Path, required=True)

    init_cmd = sub.add_parser("init-nof1", help="Initialize a blinded 3-condition N-of-1 crossover study.")
    init_cmd.add_argument("--study-dir", type=Path, required=True)
    init_cmd.add_argument("--study-id", required=True)
    init_cmd.add_argument("--participant", required=True)
    init_cmd.add_argument("--blocks", type=int, default=3)
    init_cmd.add_argument("--seed", type=int, default=42)
    init_cmd.add_argument("--carrier-hz", type=float, default=250.0)
    init_cmd.add_argument("--beat-hz", type=float, default=10.0)
    init_cmd.add_argument("--exposure-s", type=float, default=600.0)

    status_cmd = sub.add_parser("status", help="Show blinded N-of-1 schedule progress (never reveals labels).")
    status_cmd.add_argument("--study-dir", type=Path, required=True)

    unblind_cmd = sub.add_parser("unblind", help="Unblind an N-of-1 crossover study and print summary JSON.")
    unblind_cmd.add_argument("--study-dir", type=Path, required=True)
    unblind_cmd.add_argument("--force", action="store_true", help="Allow early unblinding with remaining sessions.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "synthesize":
            spec = StereoStimulusSpec(
                stimulus_id=args.output.stem,
                kind=StimulusKind(args.kind),
                duration_s=args.duration_s,
                sample_rate_hz=args.sample_rate_hz,
                carrier_hz=args.carrier_hz,
                beat_hz=args.beat_hz,
                level_dbfs=args.level_dbfs,
            )
            audio = synthesize_stereo(spec)
            wav_sha = write_wav_pcm16(audio, args.output)
            print(
                json.dumps(
                    {
                        "output": str(args.output),
                        "wav_sha256": wav_sha,
                        "pcm_sha256": audio.pcm_sha256,
                        "spec_sha256": spec.spec_sha256(),
                        "peak_dbfs": round(audio.peak_dbfs, 3),
                        "channel_correlation": round(audio.channel_correlation, 6),
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
            return 0

        if args.command == "init-nof1":
            study = Nof1CrossoverStudy.create(
                study_id=args.study_id,
                participant_code=args.participant,
                protocol=_default_nof1_protocol(exposure_s=args.exposure_s),
                conditions=_default_nof1_conditions(
                    carrier_hz=args.carrier_hz,
                    beat_hz=args.beat_hz,
                    duration_s=args.exposure_s,
                ),
                blocks_per_series=args.blocks,
                seed=args.seed,
            )
            sched_path, key_path = study.save(args.study_dir)
            nxt = study.next_planned_session()
            print(
                json.dumps(
                    {
                        "study_id": study.study_id,
                        "schedule_file": str(sched_path),
                        "blinding_key_file": str(key_path),
                        "planned_session_count": len(study.planned_sessions),
                        "next_session": None if nxt is None else nxt.to_dict(),
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
            return 0

        if args.command == "status":
            study = Nof1CrossoverStudy.load(args.study_dir)
            nxt = study.next_planned_session()
            print(
                json.dumps(
                    {
                        "study_id": study.study_id,
                        "participant_code": study.participant_code,
                        "total_sessions": len(study.planned_sessions),
                        "completed_sessions": sum(1 for s in study.planned_sessions if s.status == "completed"),
                        "remaining_sessions": sum(1 for s in study.planned_sessions if s.status == "planned"),
                        "next_session": None if nxt is None else nxt.to_dict(),
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
            return 0

        if args.command == "unblind":
            study = Nof1CrossoverStudy.load(args.study_dir)
            report = study.unblind(force=args.force)
            print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
            return 0
    except ConfigurationError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
