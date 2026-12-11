<!-- SPDX-License-Identifier: Apache-2.0 -->
# Binary Recording Segment Format Evaluation: Chunked `.npy` vs. Raw `.f64`

**Status:** Decided for Phase 1 recording (`npy_chunked`, `<f8`, `allow_pickle=False`).  
**Date:** 2026-12-11  
**Context:** Resolves the open D03/R04 storage decision between chunked NumPy `.npy` files and headerless raw `.f64` binary streams for continuous EEG capture in PackScope and Hemiscope.

## Evaluation Criteria & Empirical Measurements

Benchmarked locally on Linux x86_64 (`Python 3.12.3`, `numpy 1.26.4`) over 20 write/read iterations per payload size using C-contiguous little-endian IEEE-754 `float64` (`<f8`):

| Workload (10 s chunk) | `.npy` Size & Overhead | `.npy` Write / Read | Raw `.f64` Size | Raw `.f64` Write / Read |
| --- | --- | --- | --- | --- |
| Muse MU-02 (`4 ch × 256 Hz`) | `82,048 B` (`+128 B` / `0.156%`) | `0.51 ms` / `0.13 ms` | `81,920 B` | `0.32 ms` / `0.05 ms` |
| OpenBCI Cyton (`8 ch × 250 Hz`) | `160,128 B` (`+128 B` / `0.080%`) | `0.56 ms` / `0.13 ms` | `160,000 B` | `0.62 ms` / `0.05 ms` |
| 32-ch Workstation (`32 ch × 500 Hz`) | `1,280,128 B` (`+128 B` / `0.010%`) | `10.21 ms` / `1.37 ms` | `1,280,000 B` | `11.19 ms` / `0.86 ms` |

### Truncation & Integrity Detection (without reading `manifest.json`)

Removing trailing bytes from a `4 × 100` `<f8` block:

| Truncation | `.npy` (`np.load(..., allow_pickle=False)`) | Raw `.f64` (without sidecar `sample_count`) |
| --- | --- | --- |
| `-1 byte` | Detected (`ValueError`) | Detected (non-multiple of `channels × 8`) |
| `-7 bytes` | Detected (`ValueError`) | Detected (non-multiple of `channels × 8`) |
| `-32 bytes` (`1` complete 4-ch sample) | **Detected (`ValueError`)** | **Undetected** without sidecar `sample_count` |

## Comparison Matrix

| Criterion | Chunked Atomic `.npy` (`<f8`, `allow_pickle=False`) | Raw `.f64` + Sidecar Metadata |
| --- | --- | --- |
| **Crash recovery** | Each finalized chunk is written atomically (`NamedTemporaryFile` → `fsync` → `os.replace`) and indexed in `manifest.json` (`status="recording"`). At most one in-flight chunk is lost; partial `*.tmp` files are cleanly ignored/reported by recovery. | Supports byte-level streaming `append`/`flush`, salvaging partial chunks down to the last flushed sample, **but** requires careful `fsync` + tail-truncation math and risks silent partial-row reads if interrupted mid-write. |
| **Self-describing metadata** | Embeds magic header (`\x93NUMPY`), format version, exact endianness & dtype (`<f8`), memory order (`fortran_order=False`), and exact 2-D/1-D shape in 128 bytes. | Zero embedded metadata; detached or corrupted sidecar makes channel count, orientation (`channels × samples` vs. `samples × channels`), and dtype ambiguous. |
| **Integrity verification** | Header length check catches any truncation standalone; paired with per-file SHA-256 checksums in `manifest.json`. | Relies entirely on external manifest checksum and sample count to catch whole-sample truncation. |
| **Cross-language portability** | Open `NEP 1` spec (unchanged since 2007); native in Python, Julia, R (`RcppCNPy`), MATLAB (`npy-matlab`), Rust (`ndarray-npy`), and ~25 lines to parse in C/JS without NumPy. | Trivially readable via `fread`/`DataView` in any language **only** when the sidecar schema is preserved and parsed alongside it. |
| **Security & safety** | Always read with `allow_pickle=False` and validated dtype (`<f8`, finite values only) so untrusted files cannot execute arbitrary code. | Pure numeric bytes (no pickle surface). |

## Decision

Adopt **chunked atomic `.npy` (`<f8`, `allow_pickle=False`)** as the Phase 1 binary segment format (`SegmentFormat.NPY_CHUNKED = "npy_chunked"`):

1. Each committed EEG segment writes separate, unambiguous `<f8` `.npy` files under `segments/`:
   - `<segment_id>.samples.npy` — shape `(channels, samples)`, C-order `<f8`
   - `<segment_id>.timestamps.npy` — shape `(samples,)`, C-order `<f8` (session/mapped monotonic timestamps)
   - `<segment_id>.raw_timestamps.npy` — optional shape `(samples,)`, C-order `<f8` (preserved raw board/LSL timestamps when present)
2. Separating `samples` and `timestamps` prevents accidental ingestion of timestamp rows as EEG channels when external scripts inspect `.npy` files directly.
3. Every committed `.npy` file is written atomically (`fsync` + `os.replace`) and recorded with its SHA-256 digest, exact shape, units, channel roles, clock domain, and `close_reason` in `manifest.json`.
4. Continuous metadata streams (`events.jsonl` carrying both experimental events and `ClockSyncObservation` records, plus optional `gaze.jsonl`) use append-only UTF-8 JSONL (`allow_nan=False`) so individual events survive crashes and any truncated trailing line is explicitly surfaced by `recover_recording()` rather than silently discarded.
5. `SegmentFormat` remains an explicit field in `manifest.json`, keeping future archival or streaming extensions straightforward if a high-channel (>64 ch, >1 kHz) use case ever warrants streaming `.f64` or EDF+ direct capture.
