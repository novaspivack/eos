#!/usr/bin/env bash
# Opt-In $0 Local Wake-on-Alert Upstream Drift Radar Sidecar Template
#
# Zero secrets, zero LLM tokens on quiet/clean ticks.
# Runs `cns upstream check --card --json` ONLY when explicitly opted in via:
#   1. CNS_UPSTREAM_SIDECAR_OPT_IN=1 (or --opt-in), AND
#   2. cns/upstream_watch.yaml (or eos/upstream_watch.yaml) has `enabled: true`.
#
# Usage:
#   CNS_UPSTREAM_SIDECAR_OPT_IN=1 ./examples/integrations/upstream-radar-sidecar.sh [/path/to/repo]

set -euo pipefail

OPT_IN="${CNS_UPSTREAM_SIDECAR_OPT_IN:-0}"
REPO_ROOT=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --opt-in)
      OPT_IN="1"
      shift
      ;;
    --)
      shift
      if [ "$#" -gt 0 ] && [ -z "${REPO_ROOT}" ]; then
        REPO_ROOT="$1"
      fi
      break
      ;;
    *)
      if [ -z "${REPO_ROOT}" ]; then
        REPO_ROOT="$1"
      fi
      shift
      ;;
  esac
done
if [ -z "${REPO_ROOT}" ]; then
  REPO_ROOT="$(pwd)"
fi

if [ "${OPT_IN}" != "1" ]; then
  printf '{"ok":true,"skipped":true,"reason":"opt_in_not_enabled"}\n'
  exit 0
fi

if [ -f "${REPO_ROOT}/cns/epic.py" ]; then
  EPIC_PY="${REPO_ROOT}/cns/epic.py"
elif [ -f "${REPO_ROOT}/eos/epic.py" ]; then
  EPIC_PY="${REPO_ROOT}/eos/epic.py"
elif [ -f "${REPO_ROOT}/framework/epic.py" ]; then
  EPIC_PY="${REPO_ROOT}/framework/epic.py"
else
  EPIC_PY=""
fi

if [ -n "${EPIC_PY}" ]; then
  OUT_JSON="$(python3 "${EPIC_PY}" upstream check --repo "${REPO_ROOT}" --card --json)"
elif command -v cns >/dev/null 2>&1; then
  OUT_JSON="$(cns upstream check --repo "${REPO_ROOT}" --card --json)"
else
  printf '{"ok":false,"error":"cns_cli_not_found"}\n' >&2
  exit 1
fi

printf '%s\n' "${OUT_JSON}"

# Wake signal (exit 2) ONLY on actionable drift; exit 0 on disabled / checked_clean.
python3 - "${OUT_JSON}" <<'PY'
import json
import sys

try:
    data = json.loads(sys.argv[1])
except Exception:
    sys.exit(1)

if not data.get("enabled"):
    sys.exit(0)
if int(data.get("actionable", 0) or 0) > 0:
    sys.exit(2)
sys.exit(0)
PY
