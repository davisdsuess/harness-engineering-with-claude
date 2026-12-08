# shellcheck shell=bash
# Shared helpers for every script in scripts/. Source it, don't run it.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$REPO_ROOT/upstream"
WORK="$REPO_ROOT/work"
EVIDENCE="$REPO_ROOT/evidence"
PYTHON="${PYTHON:-python3}"

# Each system: work-dir name -> path of the final-exercise solution/ inside the course repo.
declare -a SYSTEMS=(system1 system2 system3 system4)
system_src() {
  case "$1" in
    system1) echo "$UPSTREAM/Build a Claims Intake Agent with a stop_reason-Driven Loop/exercises/03-dynamic-decomposition/solution" ;;
    system2) echo "$UPSTREAM/Engineer a Long-Conversation Context Strategy for a Retail Support Copilot/04-assemble-and-locate/solution" ;;
    system3) echo "$UPSTREAM/Configure Claude Code for a Multi-Surface Monorepo Team/04-plan-mode-and-explore-decision-doc/solution" ;;
    system4) echo "$UPSTREAM/Build a Multi-Shift Quality Monitoring System with Claude Orchestration/04-fork-scratchpad/solution" ;;
    *) echo "unknown system: $1" >&2; return 1 ;;
  esac
}
system_title() {
  case "$1" in
    system1) echo "System 1: Insurance Claims Intake Agent (stop_reason-driven agentic loop)" ;;
    system2) echo "System 2: Retail Support Context Strategy (position-aware context assembly)" ;;
    system3) echo "System 3: E-Commerce Team Claude Code Config (CLAUDE.md hierarchy, rules, command, skill)" ;;
    system4) echo "System 4: Multi-Shift Quality Monitoring (Layer 3 orchestration)" ;;
  esac
}
system_expected_tests() {
  case "$1" in
    system1) echo 30 ;; system2) echo 30 ;; system3) echo 35 ;; system4) echo 33 ;;
  esac
}

# Load .env (API key, base URL, model overrides) if present. Never committed.
if [[ -f "$REPO_ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$REPO_ROOT/.env"
  set +a
fi

# Replace absolute local paths in logs so committed evidence does not leak the machine layout.
scrub() { sed -e "s|$REPO_ROOT|<repo>|g" -e "s|$HOME|~|g"; }

log()  { printf '\033[1;34m==>\033[0m %s\n' "$*" >&2; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }

require_work() {
  local sys="$1"
  [[ -x "$WORK/$sys/.venv/bin/python" ]] || die "$sys is not set up yet. Run: make setup"
}

require_api_key() {
  [[ -n "${ANTHROPIC_API_KEY:-}" ]] || die "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and fill it in."
  if [[ "${ANTHROPIC_API_KEY}" == voc-* && -z "${ANTHROPIC_BASE_URL:-}" ]]; then
    die "A Vocareum (voc-) key needs ANTHROPIC_BASE_URL=https://claude.vocareum.com, or every call fails with 401."
  fi
}

# Header written at the top of every evidence log, so each log is identifiable to its system.
evidence_header() {
  local sys="$1" what="$2"
  local src rel
  src="$(system_src "$sys")"
  rel="${src#"$REPO_ROOT"/}"
  cat <<EOF
################################################################################
# $(system_title "$sys")
# Evidence : $what
# Source   : $rel
# Commit   : $(git -C "$UPSTREAM" rev-parse --short HEAD 2>/dev/null || echo unknown) (udacity/cd15315-Claude-AI-Engineer-Harness-Engineering)
# Work dir : work/$sys
# Python   : $("$WORK/$sys/.venv/bin/python" -c 'import sys; print(sys.version.split()[0])' 2>/dev/null || echo n/a)
# Host     : $(uname -sm)
# When     : $(date -u +%Y-%m-%dT%H:%M:%SZ)
################################################################################

EOF
}
