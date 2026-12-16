#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="${1:-$(pwd)}"
IMAGE="${CNS_QA_IMAGE:-python:3.12-slim}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_DIR="$(cd "${SCRIPT_DIR}/../../../framework" && pwd)"

PYTHONPATH="${FRAMEWORK_DIR}" /usr/bin/python3 - "${REPO_ROOT}" "${IMAGE}" <<'PY'
import json
import sys
from pathlib import Path
import cns_plan_gate
import cns_sandbox

repo_root = Path(sys.argv[1]).resolve()
image = sys.argv[2]

# Reap any stale containers left by crashed prior runs first
reap_res = cns_sandbox.reap_orphan_containers(repo_root)
if reap_res["reaped_count"]:
    print(f"Reaped {reap_res['reaped_count']} orphan QA container(s)")

res = cns_plan_gate.run_devcontainer_qa_gate(
    repo_root,
    image=image,
    command_argv=["python3", "-m", "pytest", "-q"],
    timeout_seconds=120,
)
print(json.dumps({"ok": res["ok"], "decision": res["decision"], "receipt_recorded": res["receipt_recorded"]}, indent=2))
if not res["ok"]:
    if res.get("remediation"):
        print(f"Remediation: {res['remediation']}", file=sys.stderr)
    sys.exit(int(res.get("exit_code") or 1))
PY
