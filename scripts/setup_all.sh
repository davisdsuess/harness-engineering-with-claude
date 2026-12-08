#!/usr/bin/env bash
# Task 1, part 1: stand up all four systems.
#
# For each system: copy the reference solution/ out of the course repo into work/<system>
# (so the pinned upstream checkout is never modified by runs), create a dedicated venv
# (System 1 pins anthropic==0.39.0, System 2 pins anthropic==0.69.0, so they cannot share
# one), and install the package with its dev extras.
#
# Usage: scripts/setup_all.sh [--fresh] [system1 system2 ...]
source "$(dirname "$0")/common.sh"

FRESH=0
TARGETS=()
for arg in "$@"; do
  case "$arg" in
    --fresh) FRESH=1 ;;
    system[1-4]) TARGETS+=("$arg") ;;
    *) die "unknown argument: $arg" ;;
  esac
done
[[ ${#TARGETS[@]} -gt 0 ]] || TARGETS=("${SYSTEMS[@]}")

"$PYTHON" -c 'import sys; assert sys.version_info >= (3, 10), sys.version' \
  || die "Python 3.10+ required (found $("$PYTHON" --version)). Set PYTHON=/path/to/python3.x"

if [[ ! -e "$UPSTREAM/.git" ]]; then
  log "fetching the course repo (git submodule)"
  git -C "$REPO_ROOT" submodule update --init --recursive
fi

for sys in "${TARGETS[@]}"; do
  src="$(system_src "$sys")"
  dst="$WORK/$sys"
  [[ -d "$src" ]] || die "missing upstream folder: $src"

  if [[ $FRESH -eq 1 && -d "$dst" ]]; then
    log "$sys: removing old work dir (--fresh)"
    rm -rf "$dst"
  fi

  log "$sys: syncing reference solution -> work/$sys"
  mkdir -p "$dst"
  # Copy code + fixtures, but keep the work dir's own venv, runs/ and data/ outputs.
  rsync -a --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
    --exclude '*.egg-info' --exclude 'runs/' "$src/" "$dst/"

  if [[ ! -x "$dst/.venv/bin/python" ]]; then
    log "$sys: creating venv with $("$PYTHON" --version)"
    "$PYTHON" -m venv "$dst/.venv"
  fi

  log "$sys: pip install -e \".[dev]\""
  mkdir -p "$EVIDENCE/$sys"
  {
    evidence_header "$sys" "environment setup (pip install -e \".[dev]\")"
    (cd "$dst" && .venv/bin/python -m pip install --quiet --upgrade pip \
      && .venv/bin/python -m pip install --quiet -e ".[dev]") 2>&1
    echo
    echo "# Installed packages (pip freeze)"
    "$dst/.venv/bin/python" -m pip freeze --exclude-editable 2>&1
  } 2>&1 | scrub > "$EVIDENCE/$sys/setup.log"
done

log "setup complete. Next: make test"
