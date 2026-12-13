"""Shared clean-room helpers and result schemas for the SwarmCNS Advanced Test Lab.

Contains only bench-agnostic subprocess, Git, CLI, and result-formatting utilities
so ``suites/autopilot`` and ``suites/orchestration`` remain completely decoupled.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence


@dataclass(frozen=True)
class SuiteSpec:
    """Metadata and execution hooks for one modular test-lab suite."""

    suite_id: str
    bench: str
    epic_id: str
    title: str
    stopping_conditions: dict[str, Any]
    provision: Callable[..., dict[str, Any]]
    run_deterministic: Callable[..., dict[str, Any]]
    live_prompt: Callable[[Path], str]


def clean_subprocess_env(
    extra_env: dict[str, str] | None = None,
    *,
    repo_root: Path | None = None,
) -> dict[str, str]:
    """Return a deterministic offline environment isolated from host user config."""
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    if repo_root is not None:
        iso_home = (repo_root / ".cns-local" / "global_home").resolve()
        iso_home.mkdir(parents=True, exist_ok=True)
        env["CNS_GLOBAL_HOME"] = str(iso_home)
        env["EOS_GLOBAL_HOME"] = str(iso_home)
    if extra_env:
        env.update(extra_env)
    return env


def apply_isolated_cns_env(repo_root: Path) -> None:
    """Bind in-process SwarmCNS global home into ``repo_root/.cns-local``."""
    iso_home = (repo_root / ".cns-local" / "global_home").resolve()
    iso_home.mkdir(parents=True, exist_ok=True)
    os.environ["CNS_GLOBAL_HOME"] = str(iso_home)
    os.environ["EOS_GLOBAL_HOME"] = str(iso_home)


def run_cmd(
    cmd: Sequence[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    repo_root: Path | None = None,
    timeout: float = 60.0,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a command cleanly with ``shell=False`` and optional strict exit check."""
    proc = subprocess.run(
        list(cmd),
        cwd=str(cwd),
        env=clean_subprocess_env(env, repo_root=repo_root),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def run_git(
    cwd: Path,
    *args: str,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Execute a Git CLI subcommand inside ``cwd``."""
    return run_cmd(["git", "-C", str(cwd), *args], cwd=cwd, env=env, check=check)


def snapshot_process_cns_state() -> dict[str, Any]:
    """Capture process-level SwarmCNS globals and env vars before in-process lab execution."""
    state: dict[str, Any] = {
        "CNS_GLOBAL_HOME": os.environ.get("CNS_GLOBAL_HOME"),
        "EOS_GLOBAL_HOME": os.environ.get("EOS_GLOBAL_HOME"),
        "cns_config": None,
        "epic_owner": None,
    }
    cfg_mod = sys.modules.get("cns_config")
    if cfg_mod is not None:
        state["cns_config"] = (
            getattr(cfg_mod, "_TOOL_DIR", None),
            getattr(cfg_mod, "DEFAULT_CONFIG_PATH", None),
            getattr(cfg_mod, "FOOTERS_DIR", None),
        )
    ep_mod = sys.modules.get("epic")
    if ep_mod is not None:
        state["epic_owner"] = getattr(ep_mod, "OWNER_NAME", None)
    return state


def restore_process_cns_state(state: dict[str, Any]) -> None:
    """Restore process-level SwarmCNS globals and env vars after in-process lab execution."""
    for key in ("CNS_GLOBAL_HOME", "EOS_GLOBAL_HOME"):
        prev = state.get(key)
        if prev is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = prev
    cfg_mod = sys.modules.get("cns_config")
    if cfg_mod is not None:
        prev_cfg = state.get("cns_config")
        if prev_cfg is not None:
            cfg_mod._TOOL_DIR, cfg_mod.DEFAULT_CONFIG_PATH, cfg_mod.FOOTERS_DIR = prev_cfg
        else:
            base_dir = Path(cfg_mod.__file__).resolve().parent
            cfg_mod._TOOL_DIR = base_dir
            cfg_mod.DEFAULT_CONFIG_PATH = base_dir / "cns_repo_config.yaml"
            cfg_mod.FOOTERS_DIR = base_dir / "footers"
    ep_mod = sys.modules.get("epic")
    if ep_mod is not None and state.get("epic_owner") is not None:
        ep_mod.OWNER_NAME = state["epic_owner"]
    reset_cns_caches()


def _bind_repo_config_paths(repo_root: Path, cns_config: Any, epic_mod: Any = None) -> None:
    resolved = repo_root.expanduser().resolve()
    cns_dir = resolved / "cns"
    if cns_dir.is_dir():
        cns_config._TOOL_DIR = cns_dir
        cns_config.DEFAULT_CONFIG_PATH = cns_dir / "cns_repo_config.yaml"
        cns_config.FOOTERS_DIR = cns_dir / "footers"
    cns_config._CONFIG = None
    if epic_mod is not None:
        try:
            epic_mod.OWNER_NAME = str(cns_config.load_config().get("approval_authority", "Project Owner"))
        except Exception:  # noqa: BLE001
            pass


def run_epic(
    repo_root: Path,
    python_bin: str,
    *args: str,
    env: dict[str, str] | None = None,
    timeout: float = 60.0,
    check: bool = True,
    in_process: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Execute ``cns/epic.py`` inside the disposable lab repository (in-process by default for speed)."""
    resolved_root = repo_root.expanduser().resolve()
    if not in_process or env is not None:
        epic_py = resolved_root / "cns" / "epic.py"
        return run_cmd(
            [python_bin, str(epic_py), *args],
            cwd=resolved_root,
            env=env,
            repo_root=resolved_root,
            timeout=timeout,
            check=check,
        )

    saved_state = snapshot_process_cns_state()
    cns_config, _cns_board, epic_mod = ensure_repo_cns_imports(resolved_root, include_autopilot=False)
    _bind_repo_config_paths(resolved_root, cns_config, epic_mod)
    reset_cns_caches()

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    prev_cwd = Path.cwd()
    rc = 0
    try:
        os.chdir(resolved_root)
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = int(epic_mod.main(list(args)) or 0)
            except SystemExit as exc:
                code = exc.code
                rc = int(code) if isinstance(code, int) else (1 if code else 0)
    finally:
        os.chdir(prev_cwd)
        restore_process_cns_state(saved_state)

    proc = subprocess.CompletedProcess(
        args=[python_bin, str(resolved_root / "cns" / "epic.py"), *args],
        returncode=rc,
        stdout=out_buf.getvalue(),
        stderr=err_buf.getvalue(),
    )
    if check and rc != 0:
        raise RuntimeError(
            f"Command failed ({rc}): {' '.join(proc.args)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def run_epic_json(
    repo_root: Path,
    python_bin: str,
    *args: str,
    env: dict[str, str] | None = None,
    timeout: float = 60.0,
    check: bool = True,
) -> dict[str, Any]:
    """Execute ``cns/epic.py ... --json`` and parse its JSON payload."""
    proc = run_epic(repo_root, python_bin, *args, "--json", env=env, timeout=timeout, check=check)
    text = (proc.stdout or "").strip()
    if not text:
        return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    return json.loads(text)


def ensure_repo_cns_imports(repo_root: Path, *, include_autopilot: bool = False) -> tuple[Any, ...]:
    """Import SwarmCNS modules from source framework/ and bind config paths to ``repo_root``."""
    apply_isolated_cns_env(repo_root)
    cns_source_root = Path(__file__).resolve().parents[3]
    fw_dir = str((cns_source_root / "framework").resolve())
    if fw_dir not in sys.path:
        sys.path.insert(0, fw_dir)
    if include_autopilot:
        mod_parent = str((cns_source_root / "modules").resolve())
        if mod_parent not in sys.path:
            sys.path.insert(0, mod_parent)
    import cns_board  # noqa: PLC0415
    import cns_config  # noqa: PLC0415
    import epic as epic_mod  # noqa: PLC0415

    _bind_repo_config_paths(repo_root, cns_config, epic_mod)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return cns_config, cns_board, epic_mod


def import_autopilot_module() -> Any:
    """Import ``modules/autopilot/autopilot.py`` safely regardless of ``sys.modules['autopilot']``."""
    existing = sys.modules.get("autopilot")
    if existing is not None and hasattr(existing, "dispatch_epic"):
        return existing
    cns_source_root = Path(__file__).resolve().parents[3]
    root_str = str(cns_source_root.resolve())
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    from modules.autopilot import autopilot  # noqa: PLC0415

    return autopilot


def reset_cns_caches() -> None:
    """Clear in-process SwarmCNS module caches if already imported."""
    if "cns_config" in sys.modules:
        sys.modules["cns_config"]._CONFIG = None
    if "cns_board" in sys.modules:
        sys.modules["cns_board"].clear_caches()
    if "epic" in sys.modules:
        sys.modules["epic"].clear_path_caches()
    if "cns_mandates" in sys.modules:
        sys.modules["cns_mandates"].clear_governance_cache()


def write_0600_json(path: Path, payload: Any) -> None:
    """Write JSON atomically with ``0o600`` permissions."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if os.name != "nt":
        os.chmod(path, 0o600)


def check_record(name: str, passed: bool, detail: str = "") -> dict[str, Any]:
    """Build a uniform per-check telemetry record."""
    return {
        "name": name,
        "passed": bool(passed),
        "detail": detail,
    }


def make_suite_result(
    spec: SuiteSpec,
    *,
    started_at: float,
    checks: list[dict[str, Any]],
    why_stopped: str,
    cost_usd: float = 0.0,
    blocked: bool = False,
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble normalized Telemetry Scorecard entry for one suite."""
    all_passed = bool(checks) and all(bool(c.get("passed")) for c in checks)
    status = "blocked" if blocked else ("passed" if all_passed else "failed")
    return {
        "suite_id": spec.suite_id,
        "bench": spec.bench,
        "epic_id": spec.epic_id,
        "title": spec.title,
        "status": status,
        "passed": status == "passed",
        "cost_usd": round(float(cost_usd), 4),
        "wall_seconds": round(time.monotonic() - started_at, 3),
        "why_stopped": why_stopped,
        "checks": checks,
        "checks_passed": sum(1 for c in checks if c.get("passed")),
        "checks_total": len(checks),
        "metrics": metrics or {},
    }


def reset_lab_budget_state(repo_root: Path, python_bin: str) -> None:
    """Reset per-repo usage ledger and reservations so each suite starts with $0.00."""
    run_epic(repo_root, python_bin, "usage", "reset", check=False)
    res_file = repo_root / ".cns-local" / "budget_reservations.json"
    if res_file.is_file():
        res_file.unlink()


def validate_epic_strict(repo_root: Path, python_bin: str, epic_dir: str) -> None:
    """Run ``epic.py checkpoint`` and ``epic.py validate --strict`` on ``epic_dir``."""
    run_epic(repo_root, python_bin, "checkpoint", "--epic", epic_dir)
    run_epic(repo_root, python_bin, "validate", "--strict", "--epic", epic_dir)
