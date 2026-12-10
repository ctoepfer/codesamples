#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
#
# Run PackScope from a project-local virtual environment, creating or refreshing
# it when needed.
#
# Usage:
#   ./packscope.sh <cli-command> [args...]     e.g. ./packscope.sh doctor
#   ./packscope.sh example <name> [args...]    e.g. ./packscope.sh example muse_mu02_capture --name Muse-1A2B
#   ./packscope.sh test [pytest args...]       run the test suite (installs the dev extra)
#   ./packscope.sh setup                       force a reinstall, then exit
#   ./packscope.sh help                        show this help and the CLI's own help
#
# Environment:
#   PACKSCOPE_EXTRAS   comma-separated optional extras, e.g. "brainflow,reporting"
#                      (serial, brainflow, lsl, webcam, reporting, dev)
#   PACKSCOPE_VENV     virtual environment path (default: <project>/.venv)
#   PACKSCOPE_PYTHON   interpreter used to create the venv (default: python3, needs >= 3.11)

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${PACKSCOPE_VENV:-$PROJECT_DIR/.venv}"
BASE_PYTHON="${PACKSCOPE_PYTHON:-python3}"
EXTRAS="${PACKSCOPE_EXTRAS:-}"
STAMP_FILE="$VENV_DIR/.packscope-install-stamp"

die() { printf 'packscope.sh: %s\n' "$*" >&2; exit 1; }
log() { printf 'packscope.sh: %s\n' "$*" >&2; }

usage() { sed -n '4,19p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

add_extra() {
  case ",$EXTRAS," in
    *",$1,"*) ;;
    *) EXTRAS="${EXTRAS:+$EXTRAS,}$1" ;;
  esac
}

pyproject_hash() { sha256sum "$PROJECT_DIR/pyproject.toml" | cut -d' ' -f1; }

# Stamp format: line 1 = pyproject.toml hash, line 2 = comma-separated installed extras.
# Extras accumulate, so `test` (dev) and a later plain run do not reinstall back and forth.
needs_install() {
  [[ -f "$STAMP_FILE" ]] || return 0
  local stamped_hash installed extra requested
  stamped_hash="$(sed -n 1p "$STAMP_FILE")"
  installed="$(sed -n 2p "$STAMP_FILE")"
  [[ "$stamped_hash" == "$(pyproject_hash)" ]] || return 0
  IFS=',' read -r -a requested <<< "$EXTRAS"
  for extra in "${requested[@]}"; do
    [[ -z "$extra" || ",$installed," == *",$extra,"* ]] || return 0
  done
  return 1
}

ensure_venv() {
  local force="${1:-0}"
  if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    command -v "$BASE_PYTHON" >/dev/null 2>&1 || die "'$BASE_PYTHON' not found; set PACKSCOPE_PYTHON."
    "$BASE_PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 11))' \
      || die "PackScope needs Python >= 3.11; '$BASE_PYTHON' is $("$BASE_PYTHON" -V 2>&1)."
    log "creating virtual environment at $VENV_DIR"
    "$BASE_PYTHON" -m venv "$VENV_DIR"
    force=1
  fi

  if [[ -f "$STAMP_FILE" ]]; then
    local previous
    previous="$(sed -n 2p "$STAMP_FILE")"
    IFS=',' read -r -a previous_extras <<< "$previous"
    for extra in "${previous_extras[@]}"; do
      [[ -n "$extra" ]] && add_extra "$extra"
    done
  fi

  if [[ "$force" == 1 ]] || needs_install; then
    local target="$PROJECT_DIR"
    [[ -n "$EXTRAS" ]] && target="$PROJECT_DIR[$EXTRAS]"
    log "installing packscope${EXTRAS:+ with extras [$EXTRAS]}"
    "$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip
    "$VENV_DIR/bin/python" -m pip install --quiet -e "$target"
    printf '%s\n%s\n' "$(pyproject_hash)" "$EXTRAS" > "$STAMP_FILE"
  fi
}

PY="$VENV_DIR/bin/python"

case "${1:-help}" in
  help | -h | --help)
    usage
    if [[ -x "$PY" ]]; then
      printf '\n'
      "$PY" -m packscope --help
    fi
    ;;
  setup)
    ensure_venv 1
    log "ready: $PY"
    ;;
  example)
    shift
    name="${1:-}"
    if [[ -z "$name" ]]; then
      printf 'Available examples:\n'
      for file in "$PROJECT_DIR"/examples/*.py; do
        printf '  %s\n' "$(basename "$file" .py)"
      done
      exit 0
    fi
    shift
    script="$PROJECT_DIR/examples/${name%.py}.py"
    [[ -f "$script" ]] || die "no example '$name'; run '$0 example' to list them."
    ensure_venv
    exec "$PY" "$script" "$@"
    ;;
  test)
    shift
    add_extra dev
    ensure_venv
    cd "$PROJECT_DIR"
    exec "$PY" -m pytest "$@"
    ;;
  *)
    ensure_venv
    exec "$PY" -m packscope "$@"
    ;;
esac
