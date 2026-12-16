"""Minimal Autopilot isolated worktree runner wrapper for external agent-framework workers.

Pure Python 3.10+ stdlib. Enforces:
1. Linked Git worktree isolation check (refuses primary checkout by default).
2. Fail-closed environment scrubbing before spawning external worker subprocesses (``shell=False``).
3. ``cns verify`` receipt capture bound to the worktree state.

Zero side effects on import.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

DEFAULT_CNS_BIN = "~/.cns/bin/cns"

_SENSITIVE_ENV_PREFIXES: tuple[str, ...] = (
    "AWS_",
    "GITHUB_",
    "OPENROUTER_",
    "ANTHROPIC_",
    "OPENAI_",
    "GEMINI_",
    "AZURE_",
    "GCP_",
    "DOCKER_",
    "COLIMA_",
    "SSH_",
    "DYLD_",
)
_SENSITIVE_ENV_SUFFIXES: tuple[str, ...] = (
    "_TOKEN",
    "_KEY",
    "_SECRET",
    "_PASSWORD",
    "_CREDENTIAL",
    "_CREDENTIALS",
)
_SENSITIVE_ENV_EXACT: frozenset[str] = frozenset(
    {
        "LD_PRELOAD",
        "LD_LIBRARY_PATH",
        "KUBECONFIG",
        "GOOGLE_APPLICATION_CREDENTIALS",
    }
)


def is_sensitive_env_var(name: str) -> bool:
    """Return True if ``name`` is a secret, runtime socket, or dynamic linker variable."""
    upper = str(name or "").strip().upper()
    if not upper:
        return True
    if upper in _SENSITIVE_ENV_EXACT:
        return True
    return upper.startswith(_SENSITIVE_ENV_PREFIXES) or upper.endswith(_SENSITIVE_ENV_SUFFIXES)


def build_scrubbed_worker_env(
    base_env: Mapping[str, str] | None = None,
    *,
    worktree_path: Path | str,
    agent_handle: str,
    extra_allow_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Scrub host secrets/socket vars fail-closed while preserving basic execution env."""
    src = base_env if base_env is not None else os.environ
    scrubbed: dict[str, str] = {}
    for k, v in src.items():
        if not is_sensitive_env_var(k):
            scrubbed[str(k)] = str(v)

    scrubbed.setdefault("PATH", "/usr/bin:/bin:/usr/local/bin")
    scrubbed["CNS_AGENT"] = str(agent_handle).strip()
    scrubbed["CNS_WORKTREE"] = str(Path(worktree_path).expanduser().resolve())
    scrubbed["PYTHONNOUSERSITE"] = "1"
    if isinstance(extra_allow_env, Mapping):
        for k, v in extra_allow_env.items():
            if not is_sensitive_env_var(str(k)):
                scrubbed[str(k)] = str(v)
    return scrubbed


def is_isolated_worktree(worktree_path: Path | str) -> bool:
    """Return True iff ``worktree_path`` is a linked Git worktree (``.git`` file pointing to worktrees)."""
    wt = Path(worktree_path).expanduser().resolve()
    git_entry = wt / ".git"
    if not git_entry.is_file() or git_entry.is_symlink():
        return False
    try:
        first_line = git_entry.read_text(encoding="utf-8", errors="replace").splitlines()[0].strip()
    except (OSError, IndexError):
        return False
    return first_line.lower().startswith("gitdir:") and "/worktrees/" in first_line.replace("\\", "/")


def run_worker_in_isolated_worktree(
    worktree_path: Path | str,
    worker_argv: Sequence[str],
    *,
    epic_ref: str,
    card_id: str,
    agent_handle: str = "framework-worker",
    cns_bin: str = DEFAULT_CNS_BIN,
    require_worktree_isolation: bool = True,
    timeout_seconds: int = 300,
    extra_allow_env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Execute an external framework worker inside an isolated worktree and capture ``cns verify``."""
    wt = Path(worktree_path).expanduser().resolve()
    if not wt.is_dir():
        raise FileNotFoundError(f"Worktree directory does not exist: {wt}")
    if not worker_argv:
        raise ValueError("worker_argv must not be empty")
    if require_worktree_isolation and not is_isolated_worktree(wt):
        return {
            "ok": False,
            "outcome_state": "refused",
            "reason": f"Refusing primary checkout or non-worktree directory: {wt}",
            "worker_returncode": 1,
            "verify_captured": False,
        }

    worker_env = build_scrubbed_worker_env(
        worktree_path=wt,
        agent_handle=agent_handle,
        extra_allow_env=extra_allow_env,
    )
    worker_proc = subprocess.run(
        list(worker_argv),
        cwd=str(wt),
        env=worker_env,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )

    resolved_cns = str(Path(cns_bin).expanduser()) if cns_bin.startswith("~") else cns_bin
    verify_proc = subprocess.run(
        [
            resolved_cns,
            "--repo",
            str(wt),
            "verify",
            card_id,
            "--epic",
            epic_ref,
            "--json",
        ],
        cwd=str(wt),
        env=worker_env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    verify_payload: dict[str, Any] = {}
    try:
        parsed = json.loads(verify_proc.stdout)
        if isinstance(parsed, dict):
            verify_payload = parsed
    except json.JSONDecodeError:
        verify_payload = {"raw_stdout": verify_proc.stdout}

    ok = worker_proc.returncode == 0 and verify_proc.returncode == 0
    return {
        "ok": ok,
        "outcome_state": "done" if ok else "failed",
        "worktree": str(wt),
        "agent_handle": agent_handle,
        "worker_returncode": int(worker_proc.returncode),
        "verify_returncode": int(verify_proc.returncode),
        "verify_captured": bool(verify_payload),
        "verify_receipt": verify_payload,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run an external framework worker inside an isolated SwarmCNS worktree.")
    parser.add_argument("--worktree", required=True, help="Path to linked Git worktree")
    parser.add_argument("--epic", required=True, help="Epic ID or path")
    parser.add_argument("--card", required=True, help="Card ID (e.g. S1-01)")
    parser.add_argument("--agent", default="framework-worker", help="Agent handle")
    parser.add_argument("--cns-bin", default=DEFAULT_CNS_BIN, help="Path to cns CLI binary")
    parser.add_argument("worker_cmd", nargs=argparse.REMAINDER, help="Worker command after --")
    ns = parser.parse_args(list(argv) if argv is not None else None)
    cmd = [tok for tok in ns.worker_cmd if tok != "--"]
    res = run_worker_in_isolated_worktree(
        ns.worktree,
        cmd,
        epic_ref=ns.epic,
        card_id=ns.card,
        agent_handle=ns.agent,
        cns_bin=ns.cns_bin,
    )
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
