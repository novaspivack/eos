"""Single-Orchestrator Background Swarm Chains engine for SwarmCNS (v2.3.0).

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config``) + sibling ``framework/``
modules only. Zero ``urllib`` / ``http`` / ``socket`` / ``requests`` imports,
zero ``shell=True``, zero AppleScript GUI automation, zero ``framework/ -> modules/`` imports,
and zero nested locks.

Capabilities:
1. Pure formalizable 512-state launch gate ``evaluate_chain_launch_gate()``.
2. Fail-closed declarative manifest validation (Kahn DAG acyclicity, disjoint
   ``owns_paths`` for concurrent streams, ``PRIV-06`` visibility inheritance)
   with TOCTOU-safe ``0o600`` ``O_NOFOLLOW`` approval snapshots and
   ``hmac.compare_digest`` verification.
3. Pluggable 3-tier adapter SPI aligned with ``modules/autopilot/runners.py``
   (stdin-only prompts, mandatory edit-mode flags, unconditional credential env
   scrubbing, safe ``PATH`` lookup, and compact Reporting Protocol footer).
4. Pure-stdlib Python trampoline ``run_stream_trampoline()`` holding an exclusive
   ``fcntl.flock`` on ``.pidlock`` (immune to OS PID reuse), enforcing timeouts,
   forwarding ``SIGTERM`` -> ``SIGKILL`` to child PGIDs, writing ``0o600`` logs
   and ``.exit.json`` receipts, and lazily ingesting untrusted follow-ons.
5. Dedicated ``chain_lock`` never nested with ``epic_lock``, ``board_lock``,
   ``followon_lock``, or ``worktree_lineage_lock``, plus ``<= 5s`` cancel and
   private-chain board message redaction.
"""

from __future__ import annotations

import argparse
from collections import deque
import contextlib
from datetime import datetime, timezone
import errno
import hashlib
import hmac
import inspect
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Iterator, Mapping, Sequence
import uuid

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_bytes, atomic_write_json, atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_bytes, atomic_write_json, atomic_write_text

try:
    import cns_autopilot_kernel
    import cns_board
    import cns_config
    import cns_control_loops
    import cns_mandates
    import cns_privacy
    import cns_secret_patterns
    import cns_sentinel
    import cns_service
    import cns_worktree
except ImportError:  # pragma: no cover - package-relative fallback
    from . import (
        cns_autopilot_kernel,
        cns_board,
        cns_config,
        cns_control_loops,
        cns_mandates,
        cns_privacy,
        cns_secret_patterns,
        cns_sentinel,
        cns_service,
        cns_worktree,
    )


class ChainError(RuntimeError):
    """Base error for SwarmCNS chain planning, approval, and execution."""


class ChainValidationError(ChainError, ValueError):
    """Raised when a chain manifest, stream spec, or identifier is invalid."""


class ChainSecurityError(ChainError, PermissionError):
    """Raised when symlink, containment, argv, or privilege guardrails fail."""


class ChainApprovalError(ChainError, ValueError):
    """Raised when chain approval confirmation or TOCTOU digest checks fail."""


class ChainExecutionError(ChainError, RuntimeError):
    """Raised when worktree spawn or stream execution fails."""


CHAIN_UPSTREAM_STATES: tuple[str, ...] = ("ready", "pending", "blocked", "awaiting_decision")

CHAIN_LAUNCH_DECISIONS: tuple[str, ...] = (
    "deny_kill_switch",
    "deny_unapproved_or_drifted",
    "deny_board_paused",
    "halt_upstream_blocked",
    "wait_human_decision",
    "wait_upstream_pending",
    "deny_max_streams",
    "wait_concurrency_cap",
    "deny_worktree_not_ready",
    "deny_adapter_disallowed",
    "allow_launch",
)

VALID_CHAIN_MODES: tuple[str, ...] = ("background", "chats", "notify_only")
VALID_WORKTREE_MODES: tuple[str, ...] = ("isolated", "none")
VALID_VISIBILITIES: tuple[str, ...] = ("public", "repo_private", "local_private")
TERMINAL_OR_HALTED_CHAIN_STATUSES: frozenset[str] = frozenset(
    {"completed", "halted_blocked", "awaiting_decision", "cancelled", "failed"}
)
ACTIVE_STREAM_STATUSES: frozenset[str] = frozenset({"launching", "running"})

CHAIN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_HEX_PREFIX_RE = re.compile(r"^[0-9a-fA-F]{8,64}$")
_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")

DEFAULT_MAX_STREAMS = 8
HARD_MAX_STREAMS = 32
DEFAULT_MAX_CONCURRENT = 2
HARD_MAX_CONCURRENT = 8
DEFAULT_POLL_INTERVAL_SECONDS = 30
DEFAULT_TIMEOUT_SECONDS = 1800.0
MAX_TIMEOUT_SECONDS = 86400.0
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
MAX_TAIL_BYTES = 64 * 1024

_VISIBILITY_RANK: dict[str, int] = {
    "public": 0,
    "repo_private": 1,
    "local_private": 2,
}

_FORBIDDEN_CREDENTIAL_SUFFIXES: tuple[str, ...] = (
    "_TOKEN",
    "_SECRET",
    "_API_KEY",
    "_PASSWORD",
    "_PRIVATE_KEY",
    "_CREDENTIALS",
)

_SAFE_CHAIN_INTERNAL_ENV_KEYS: frozenset[str] = frozenset(
    {
        "CNS_REPO_ROOT",
        "CNS_WORKTREE_PATH",
        "CNS_CHAIN_ID",
        "CNS_STREAM_ID",
        "CNS_RUN_ID",
        "CNS_CHAIN_RECEIPT_PATH",
        "CNS_CHAIN_WORKTREE_MODE",
        "CNS_RUN_TOKEN",
    }
)

_PRIVATE_PATH_PREFIXES: tuple[str, ...] = (
    ".cns-local/",
    ".eos-local/",
    "internal/private/",
    "internal/founder-private/",
)

ADAPTER_ALIASES: dict[str, str] = {
    "claude": "claude",
    "claude-code": "claude",
    "codex": "codex",
    "chatgpt": "codex",
    "openai-codex": "codex",
    "gemini": "gemini",
    "cursor-agent": "cursor-agent",
    "opencode": "opencode",
    "print_only": "print_only",
    "antigravity": "antigravity",
    "notify_only": "notify_only",
}

BACKGROUND_ADAPTER_ARGVS: dict[str, tuple[str, ...]] = {
    "claude": ("claude", "-p", "--permission-mode", "acceptEdits", "--output-format", "json"),
    "codex": ("codex", "exec", "-s", "workspace-write", "-"),
    "gemini": ("gemini", "-p", "", "--approval-mode", "auto_edit"),
    "cursor-agent": ("cursor-agent", "-p", "--output-format", "json"),
    "opencode": ("opencode", "run"),
}

VALID_ADAPTERS: frozenset[str] = frozenset(ADAPTER_ALIASES.values())

_CHAIN_INPROC_LOCK_GUARD = threading.Lock()
_CHAIN_INPROC_LOCKS: dict[str, threading.Lock] = {}
_CHAIN_HELD_TLS = threading.local()


# ---------------------------------------------------------------------------
# Pure Formalizable Gate Matrix (512 states -> ChainLaunchGateMatrix.lean)
# ---------------------------------------------------------------------------


def evaluate_chain_launch_gate(
    approved_digest_valid: bool,
    kill_switch_or_frozen: bool,
    board_paused: bool,
    upstream_state: str,
    within_stream_limit: bool,
    within_concurrency_cap: bool,
    worktree_ready: bool,
    adapter_allowed: bool,
) -> str:
    """Evaluate the deterministic 512-state Chain Launch Gate (fail-closed).

    Priority order:
      1. ``kill_switch_or_frozen`` -> ``"deny_kill_switch"``
      2. ``not approved_digest_valid`` -> ``"deny_unapproved_or_drifted"``
      3. ``board_paused`` -> ``"deny_board_paused"``
      4. ``upstream_state == "blocked"`` -> ``"halt_upstream_blocked"``
      5. ``upstream_state == "awaiting_decision"`` -> ``"wait_human_decision"``
      6. ``upstream_state == "pending"`` -> ``"wait_upstream_pending"``
      7. ``not within_stream_limit`` -> ``"deny_max_streams"``
      8. ``not within_concurrency_cap`` -> ``"wait_concurrency_cap"``
      9. ``not worktree_ready`` -> ``"deny_worktree_not_ready"``
     10. ``not adapter_allowed`` -> ``"deny_adapter_disallowed"``
     11. Otherwise -> ``"allow_launch"``
    """
    if bool(kill_switch_or_frozen):
        return "deny_kill_switch"
    if not bool(approved_digest_valid):
        return "deny_unapproved_or_drifted"
    if bool(board_paused):
        return "deny_board_paused"

    ust = str(upstream_state or "").strip().lower()
    if ust == "blocked":
        return "halt_upstream_blocked"
    if ust == "awaiting_decision":
        return "wait_human_decision"
    if ust == "pending":
        return "wait_upstream_pending"
    if ust != "ready":
        return "halt_upstream_blocked"

    if not bool(within_stream_limit):
        return "deny_max_streams"
    if not bool(within_concurrency_cap):
        return "wait_concurrency_cap"
    if not bool(worktree_ready):
        return "deny_worktree_not_ready"
    if not bool(adapter_allowed):
        return "deny_adapter_disallowed"
    return "allow_launch"


# ---------------------------------------------------------------------------
# Basic Helpers, Host Detection, Path Containment & Dedicated chain_lock
# ---------------------------------------------------------------------------


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local_host() -> str:
    node = str(platform.node() or "").strip()
    if not node and hasattr(os, "uname"):
        try:
            node = str(os.uname().nodename or "").strip()
        except OSError:
            node = ""
    return (node.split(".", 1)[0] or "localhost")


def _has_control_chars(value: str, *, allow_whitespace_controls: bool = False) -> bool:
    for ch in value:
        code = ord(ch)
        if allow_whitespace_controls and ch in ("\n", "\r", "\t"):
            continue
        if code < 0x20 or (0x7F <= code <= 0x9F):
            return True
    return False


def _validate_chain_token(raw: Any, label: str) -> str:
    if not isinstance(raw, str):
        raise ChainValidationError(f"{label} must be a string")
    clean = raw.strip()
    if (
        not clean
        or "\x00" in clean
        or "/" in clean
        or "\\" in clean
        or ".." in clean
        or _has_control_chars(clean)
        or not CHAIN_ID_RE.fullmatch(clean)
    ):
        raise ChainValidationError(
            f"Invalid {label} {raw!r}; must match {CHAIN_ID_RE.pattern}"
        )
    return clean


def _realpath_path(path: Path | str) -> Path:
    return Path(os.path.realpath(os.fspath(path)))


def _assert_no_symlinks_to(boundary_root: Path, target: Path, *, label: str = "path") -> None:
    resolved_root = _realpath_path(boundary_root)
    cur = target
    checked: list[Path] = []
    for _ in range(16):
        checked.append(cur)
        if cur == boundary_root or cur == resolved_root:
            break
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    for p in reversed(checked):
        if os.path.islink(str(p)) or p.is_symlink():
            raise ChainSecurityError(f"Refusing symlinked {label}: {p}")
    if target.exists():
        resolved_target = _realpath_path(target)
        if not resolved_target.is_relative_to(resolved_root):
            raise ChainSecurityError(f"Path {target} escapes boundary {resolved_root}")


def _read_bytes_nofollow(
    path: Path,
    *,
    boundary_root: Path,
    max_bytes: int = MAX_MANIFEST_BYTES,
    label: str = "file",
) -> bytes:
    _assert_no_symlinks_to(boundary_root, path, label=label)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise ChainSecurityError(f"Cannot safely open {label} {path}: {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ChainSecurityError(f"{label} is not a regular file: {path}")
        if st.st_size > max_bytes:
            raise ChainSecurityError(f"{label} exceeds {max_bytes} bytes: {path}")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ChainSecurityError(f"{label} exceeds {max_bytes} bytes: {path}")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def _write_bytes_0600_nofollow(
    path: Path,
    data: bytes,
    *,
    boundary_root: Path,
    label: str = "file",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    _assert_no_symlinks_to(boundary_root, path, label=label)
    atomic_write_bytes(path, data, mode=0o600)
    if os.name != "nt":
        try:
            if stat.S_IMODE(path.stat().st_mode) != 0o600:
                os.chmod(path, 0o600)
        except OSError as exc:
            raise ChainSecurityError(f"Failed to enforce 0o600 permissions on {path}: {exc}") from exc
    return path


def _write_json_0600_nofollow(
    path: Path,
    data: Any,
    *,
    boundary_root: Path,
    label: str = "json",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    _assert_no_symlinks_to(boundary_root, path, label=label)
    atomic_write_json(path, data, indent=2, ensure_ascii=False, mode=0o600)
    if os.name != "nt":
        try:
            if stat.S_IMODE(path.stat().st_mode) != 0o600:
                os.chmod(path, 0o600)
        except OSError as exc:
            raise ChainSecurityError(f"Failed to enforce 0o600 permissions on {path}: {exc}") from exc
    return path


def _resolve_chain_dirs(primary: Path) -> dict[str, Path]:
    bdir = cns_board.board_dir(primary)
    local_dir = cns_config.resolve_repo_state_dir(primary, ".cns-local", ".eos-local")
    draft_chains = bdir / "chains"
    local_chains = local_dir / "chains"
    return {
        "primary": primary,
        "board_dir": bdir,
        "local_dir": local_dir,
        "draft_chains": draft_chains,
        "local_chains": local_chains,
        "locks_dir": local_chains / "locks",
        "receipts_dir": local_chains / "receipts",
        "logs_dir": local_chains / "logs",
    }


def _chain_inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _CHAIN_INPROC_LOCK_GUARD:
        lk = _CHAIN_INPROC_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _CHAIN_INPROC_LOCKS[key] = lk
        return lk


@contextlib.contextmanager
def chain_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire dedicated ``.cns-local/chains/.chain.lock`` (NEVER nested with other locks)."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    dirs = _resolve_chain_dirs(primary)
    local_chains = dirs["local_chains"]
    local_chains.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(dirs["local_dir"], 0o700)
        except OSError:
            pass
    lock_path = local_chains / ".chain.lock"
    _assert_no_symlinks_to(primary, lock_path, label="chain_lock")

    held: list[str] = getattr(_CHAIN_HELD_TLS, "locks", None)
    if held is None:
        held = []
        _CHAIN_HELD_TLS.locks = held
    if "chain_lock" in held:
        raise ChainError("Re-entrant chain_lock acquisition is forbidden")

    inproc = _chain_inproc_lock_for(lock_path)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            if os.name != "nt":
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX)
            held.append("chain_lock")
            try:
                yield lock_path
            finally:
                if "chain_lock" in held:
                    held.remove("chain_lock")
                if _fcntl is not None:
                    try:
                        _fcntl.flock(fd, _fcntl.LOCK_UN)
                    except OSError:
                        pass
        finally:
            os.close(fd)


# ---------------------------------------------------------------------------
# Adapter Validation, Credential Scrubbing, Safe PATH & Reporting Protocol
# ---------------------------------------------------------------------------


def normalize_adapter_name(raw: Any) -> str:
    clean = str(raw or "").strip().lower()
    if clean not in ADAPTER_ALIASES:
        raise ChainValidationError(
            f"Unsupported chain adapter {raw!r}; expected one of {sorted(ADAPTER_ALIASES)}"
        )
    return ADAPTER_ALIASES[clean]


def is_adapter_allowed_for_mode(adapter: str, mode: str) -> bool:
    try:
        canon = normalize_adapter_name(adapter)
    except ChainValidationError:
        return False
    if mode == "background":
        return canon in BACKGROUND_ADAPTER_ARGVS or canon in ("print_only", "notify_only")
    if mode == "chats":
        return canon in ("antigravity", "notify_only", "print_only")
    if mode == "notify_only":
        return canon in ("notify_only", "print_only")
    return False


def validate_chain_argv(argv: Sequence[str], *, adapter: str) -> tuple[str, ...]:
    """Validate adapter argv against shell wrappers, privilege escalation, and human-only flags."""
    if not isinstance(argv, (list, tuple)) or isinstance(argv, (str, bytes)) or not argv:
        raise ChainSecurityError("Adapter argv must be a non-empty sequence of strings")
    check_argv = list(argv)
    prompt_indices: tuple[int, ...] = ()
    if adapter == "gemini" and len(check_argv) >= 3 and check_argv[1] == "-p" and check_argv[2] == "":
        # cns_autopilot_kernel rejects empty strings; validate the -p slot via a benign token
        # while preserving the exact ["gemini", "-p", "", ...] contract for Popen.
        check_argv[2] = "stdin"
        prompt_indices = (2,)
    ok, _parts, err = cns_autopilot_kernel.validate_command_argv_safety(
        check_argv,
        prompt_arg_indices=prompt_indices,
    )
    if not ok:
        raise ChainSecurityError(f"Unsafe adapter argv for {adapter!r}: {err}")
    return tuple(str(t) for t in argv)


def resolve_adapter_argv(adapter: str) -> tuple[str, ...]:
    canon = normalize_adapter_name(adapter)
    if canon == "print_only":
        py = sys.executable or "python3"
        argv = (py, "-c", "import sys; _ = sys.stdin.read(); print('cns-chain print_only ok')")
        return validate_chain_argv(argv, adapter=canon)
    if canon in BACKGROUND_ADAPTER_ARGVS:
        return validate_chain_argv(BACKGROUND_ADAPTER_ARGVS[canon], adapter=canon)
    raise ChainValidationError(f"Adapter {canon!r} does not execute via background CLI trampoline")


def is_forbidden_env_key(key: str) -> bool:
    clean = str(key or "").strip()
    if not clean or not _ENV_KEY_RE.fullmatch(clean):
        return True
    upper = clean.upper()
    if upper in _SAFE_CHAIN_INTERNAL_ENV_KEYS:
        return False
    if upper in cns_autopilot_kernel.FORBIDDEN_CREDENTIAL_ENVS:
        return True
    return any(upper.endswith(sfx) for sfx in _FORBIDDEN_CREDENTIAL_SUFFIXES)


def scrub_forbidden_env(env: Mapping[str, str]) -> dict[str, str]:
    """Unconditionally strip forbidden credential variables from ``env``."""
    cleaned: dict[str, str] = {}
    for raw_k, raw_v in env.items():
        k = str(raw_k or "").strip()
        if not k or is_forbidden_env_key(k):
            continue
        cleaned[k] = str(raw_v)
    for forbidden in cns_autopilot_kernel.FORBIDDEN_CREDENTIAL_ENVS:
        cleaned.pop(forbidden, None)
    return cleaned


def build_safe_lookup_path(
    raw_path: str | None,
    *,
    primary_root: Path,
    worktree_path: Path | None = None,
) -> str:
    """Strip relative entries (``.``, ``""``) and repo-inside directories from ``PATH``."""
    resolved_primary = _realpath_path(primary_root)
    resolved_wt = _realpath_path(worktree_path) if worktree_path is not None else None
    src = os.environ.get("PATH", "") if raw_path is None else raw_path
    kept: list[str] = []
    for seg in src.split(os.pathsep):
        cand = seg.strip()
        if not cand or cand in (".", ".."):
            continue
        p = Path(cand)
        if not p.is_absolute():
            continue
        try:
            resolved_seg = _realpath_path(p)
        except OSError:
            continue
        if resolved_seg == resolved_primary or resolved_seg.is_relative_to(resolved_primary):
            continue
        if resolved_wt is not None and (
            resolved_seg == resolved_wt or resolved_seg.is_relative_to(resolved_wt)
        ):
            continue
        if cand not in kept:
            kept.append(cand)
    if not kept:
        return "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
    return os.pathsep.join(kept)


def build_chain_runner_env(
    *,
    primary_root: Path,
    worktree_path: Path,
    chain_id: str,
    stream_id: str,
    run_id: str,
    receipt_path: Path,
    worktree_mode: str,
    allow_env: Sequence[str] = (),
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    src = os.environ if base_env is None else base_env
    safe_tmp = str(src.get("TMPDIR") or "/tmp")
    safe_home = str(src.get("HOME") or str(Path.home()))
    safe_path = build_safe_lookup_path(
        src.get("PATH"),
        primary_root=primary_root,
        worktree_path=worktree_path,
    )
    env: dict[str, str] = {
        "PATH": safe_path,
        "HOME": safe_home,
        "TMPDIR": safe_tmp,
        "TMP": safe_tmp,
        "TEMP": safe_tmp,
        "LANG": str(src.get("LANG") or "C.UTF-8"),
        "LC_ALL": str(src.get("LC_ALL") or "C.UTF-8"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "NO_COLOR": "1",
        "CNS_REPO_ROOT": str(primary_root),
        "CNS_WORKTREE_PATH": str(worktree_path),
        "CNS_CHAIN_ID": chain_id,
        "CNS_STREAM_ID": stream_id,
        "CNS_RUN_ID": run_id,
        "CNS_CHAIN_RECEIPT_PATH": str(receipt_path),
        "CNS_CHAIN_WORKTREE_MODE": worktree_mode,
        "CNS_RUN_TOKEN": uuid.uuid4().hex,
    }
    if src.get("PYTHONPATH"):
        env["PYTHONPATH"] = str(src["PYTHONPATH"])
    for raw_key in allow_env or ():
        key = str(raw_key or "").strip()
        if not key or is_forbidden_env_key(key):
            continue
        if key in src:
            env[key] = str(src[key])
    return scrub_forbidden_env(env)


def build_reporting_protocol_footer(
    *,
    chain_id: str,
    stream_id: str,
    run_id: str,
    receipt_path: Path,
) -> str:
    """Return the compact Reporting Protocol footer injected into worker stdin prompts."""
    return (
        "\n\n---\n"
        "SwarmCNS Chain Reporting Protocol:\n"
        f"- Chain: {chain_id} | Stream: {stream_id} | Run: {run_id}\n"
        f"- Receipt path (CNS_CHAIN_RECEIPT_PATH): {receipt_path}\n"
        "- If you finish with explicit, implied, bug, or human-decision follow-ons, "
        "write a JSON array to `CNS_CHAIN_RECEIPT_PATH` OR emit a fenced block at the end of stdout:\n"
        "```cns-followons\n"
        "[\n"
        "  {\n"
        '    "kind": "explicit|implied|bug|decision",\n'
        '    "severity": "P0|P1|P2|P3",\n'
        '    "title": "Short actionable title (<= 200 chars)",\n'
        '    "summary": "Context, impact, and verification notes (<= 1200 chars)",\n'
        '    "recommendation": "Recommended next step (<= 1200 chars)",\n'
        '    "options": ["Option A (Recommended)", "Option B"],\n'
        '    "tags": ["chain"],\n'
        '    "owns_paths": ["path/or/dir"]\n'
        "  }\n"
        "]\n"
        "```\n"
        "- CLI fallback (when available): `cns followon add --kind <kind> --severity <sev> --title \"...\"`\n"
        "- Guardrails: NEVER run `git push`, `rm -rf`, `git reset --hard`, or delete files autonomously.\n"
    )


# ---------------------------------------------------------------------------
# Manifest Validation, PRIV-06 Visibility Inheritance & Canonical Digests
# ---------------------------------------------------------------------------


def _normalize_visibility(raw: Any, *, default: str = "public") -> str:
    if raw is None or str(raw).strip() == "":
        return default
    clean = str(raw).strip().lower()
    if clean == "private":
        return "local_private"
    if clean not in VALID_VISIBILITIES:
        raise ChainValidationError(
            f"Invalid visibility {raw!r}; expected one of {', '.join(VALID_VISIBILITIES)}"
        )
    return clean


def _stricter_visibility(a: str, b: str) -> str:
    return a if _VISIBILITY_RANK[a] >= _VISIBILITY_RANK[b] else b


def _normalize_rel_path_pattern(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ChainValidationError(f"owns_paths entries must be strings (got {type(raw).__name__})")
    if "\x00" in raw or _has_control_chars(raw):
        raise ChainValidationError(f"owns_paths entry contains control chars: {raw!r}")
    s = raw.strip().replace("\\", "/")
    if not s:
        raise ChainValidationError("owns_paths entries must not be empty")
    if s.startswith("/") or s.startswith("~") or _WINDOWS_DRIVE_RE.match(s):
        raise ChainValidationError(f"owns_paths entry must be repo-relative: {raw!r}")
    parts = [p for p in s.split("/") if p]
    if any(p == ".." for p in parts):
        raise ChainValidationError(f"owns_paths entry cannot contain '..': {raw!r}")
    if ".git" in parts:
        raise ChainValidationError(f"owns_paths entry cannot target .git: {raw!r}")
    norm = cns_board.normalize_owned_path(s)
    if not norm:
        raise ChainValidationError(f"owns_paths entry normalized to empty: {raw!r}")
    return norm


def _is_private_rel_path(rel_path: str, policy: dict[str, Any]) -> bool:
    norm = rel_path.lstrip("./").replace("\\", "/").lower()
    if any(norm == p.rstrip("/") or norm.startswith(p) for p in _PRIVATE_PATH_PREFIXES):
        return True
    storage_root = str(policy.get("private_storage_root") or "").strip().strip("/").replace("\\", "/").lower()
    if storage_root and (norm == storage_root or norm.startswith(storage_root + "/")):
        return True
    return False


def _resolve_epic_candidate(primary: Path, raw_epic: str) -> Path | None:
    clean = raw_epic.strip().replace("\\", "/")
    if not clean:
        return None
    if clean.startswith("/") or _WINDOWS_DRIVE_RE.match(clean) or ".." in clean.split("/"):
        raise ChainValidationError(f"Invalid stream epic path/id {raw_epic!r}")
    cand = (primary / clean).resolve()
    if not cand.is_relative_to(primary):
        raise ChainValidationError(f"Stream epic escapes repo_root: {raw_epic!r}")
    if cand.is_dir():
        return cand
    specs_cand = (primary / "specs" / clean).resolve()
    if specs_cand.is_relative_to(primary) and specs_cand.is_dir():
        return specs_cand
    return cand


def _check_stream_privacy(
    primary: Path,
    epic_ref: str | None,
    owns_paths: Sequence[str],
    policy: dict[str, Any],
    configured_streams: list[dict[str, Any]],
) -> str:
    vis = "public"
    for p in owns_paths:
        if _is_private_rel_path(p, policy):
            return "local_private"
    if epic_ref:
        if _is_private_rel_path(epic_ref, policy):
            return "local_private"
        ep_dir = _resolve_epic_candidate(primary, epic_ref)
        if ep_dir is not None:
            try:
                if cns_privacy.is_epic_in_private_stream(
                    primary,
                    ep_dir,
                    policy=policy,
                    configured_streams=configured_streams,
                ):
                    return "local_private"
            except Exception as exc:
                raise ChainSecurityError(
                    f"Fail-closed privacy check error for epic {epic_ref!r}: {exc}"
                ) from exc
    return vis


def _compute_dag_topo_and_reachability(
    streams: list[dict[str, Any]],
) -> tuple[list[str], dict[str, set[str]]]:
    """Run Kahn topological sort and compute transitive dependencies per stream."""
    id_to_deps: dict[str, list[str]] = {}
    dependents: dict[str, list[str]] = {}
    in_degree: dict[str, int] = {}
    order_index: dict[str, int] = {}

    for idx, st in enumerate(streams):
        sid = st["id"]
        order_index[sid] = idx
        id_to_deps[sid] = list(st["depends_on"])
        dependents.setdefault(sid, [])
        in_degree[sid] = len(st["depends_on"])

    for sid, deps in id_to_deps.items():
        for dep in deps:
            if dep not in id_to_deps:
                raise ChainValidationError(f"Stream {sid!r} depends_on unknown stream {dep!r}")
            if dep == sid:
                raise ChainValidationError(f"Stream {sid!r} cannot depend on itself")
            dependents[dep].append(sid)

    q: deque[str] = deque(sorted((sid for sid, deg in in_degree.items() if deg == 0), key=order_index.__getitem__))
    topo: list[str] = []
    ancestors: dict[str, set[str]] = {sid: set() for sid in id_to_deps}

    while q:
        cur = q.popleft()
        topo.append(cur)
        for nxt in sorted(dependents[cur], key=order_index.__getitem__):
            ancestors[nxt].add(cur)
            ancestors[nxt].update(ancestors[cur])
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                q.append(nxt)

    if len(topo) != len(streams):
        cyclic = sorted(sid for sid, deg in in_degree.items() if deg > 0)
        raise ChainValidationError(f"Cycle detected in chain DAG involving streams: {', '.join(cyclic)}")

    return topo, ancestors


def validate_and_normalize_manifest(
    repo_root: Path | str,
    raw_manifest: Mapping[str, Any],
    *,
    mode_override: str | None = None,
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Validate and normalize a chain manifest (fail-closed), returning ``(normalized, topo_order, warnings)``."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    if not isinstance(raw_manifest, Mapping):
        raise ChainValidationError("Chain manifest must be a JSON object")

    schema_ver = raw_manifest.get("schema_version")
    if isinstance(schema_ver, bool) or schema_ver != 1:
        raise ChainValidationError(f"schema_version must be 1 (got {schema_ver!r})")

    chain_id = _validate_chain_token(raw_manifest.get("chain_id"), "chain_id")
    raw_title = raw_manifest.get("title")
    title = str(raw_title if raw_title is not None else chain_id).strip() or chain_id
    if "\x00" in title or _has_control_chars(title):
        raise ChainValidationError("Chain title contains forbidden control characters")
    title = title[:200]

    raw_mode = mode_override if mode_override is not None else raw_manifest.get("mode", "background")
    mode = str(raw_mode or "background").strip().lower()
    if mode not in VALID_CHAIN_MODES:
        raise ChainValidationError(
            f"Invalid chain mode {raw_mode!r}; expected one of {', '.join(VALID_CHAIN_MODES)}"
        )

    default_adapter_raw = raw_manifest.get("adapter", "print_only" if mode == "background" else mode)
    if mode == "chats" and raw_manifest.get("adapter") is None:
        default_adapter_raw = "antigravity"
    elif mode == "notify_only" and raw_manifest.get("adapter") is None:
        default_adapter_raw = "notify_only"
    default_adapter = normalize_adapter_name(default_adapter_raw)

    warnings_out: list[str] = []
    if mode == "chats":
        warnings_out.append(
            f"Manifest '{chain_id}' uses opt-in mode='chats', which requires an active Antigravity IDE "
            "loopback session and falls back to notify_only inside launchd/systemd OS sidecars."
        )

    raw_max_streams = raw_manifest.get("max_streams", DEFAULT_MAX_STREAMS)
    if isinstance(raw_max_streams, bool) or not isinstance(raw_max_streams, int) or not (1 <= raw_max_streams <= HARD_MAX_STREAMS):
        raise ChainValidationError(f"max_streams must be an integer in 1..{HARD_MAX_STREAMS} (got {raw_max_streams!r})")

    worktree_mode = str(raw_manifest.get("worktree_mode") or "isolated").strip().lower()
    if worktree_mode not in VALID_WORKTREE_MODES:
        raise ChainValidationError(
            f"Invalid worktree_mode {worktree_mode!r}; expected one of {', '.join(VALID_WORKTREE_MODES)}"
        )

    raw_max_conc = raw_manifest.get("max_concurrent", DEFAULT_MAX_CONCURRENT)
    if isinstance(raw_max_conc, bool) or not isinstance(raw_max_conc, int) or not (1 <= raw_max_conc <= HARD_MAX_CONCURRENT):
        raise ChainValidationError(
            f"max_concurrent must be an integer in 1..{HARD_MAX_CONCURRENT} (got {raw_max_conc!r})"
        )
    max_concurrent = raw_max_conc
    if worktree_mode == "none" and max_concurrent > 1:
        max_concurrent = 1
        warnings_out.append("Clamped max_concurrent=1 because worktree_mode='none'.")

    raw_poll = raw_manifest.get("poll_interval_seconds", DEFAULT_POLL_INTERVAL_SECONDS)
    if isinstance(raw_poll, bool) or not isinstance(raw_poll, (int, float)) or not (1 <= float(raw_poll) <= 3600):
        raise ChainValidationError(f"poll_interval_seconds must be in 1..3600 (got {raw_poll!r})")

    require_ci_green = bool(raw_manifest.get("require_ci_green", False))
    verify_head = bool(raw_manifest.get("verify_head", False))
    halt_on_blocked = bool(raw_manifest.get("halt_on_blocked", True))

    declared_vis = _normalize_visibility(raw_manifest.get("visibility"), default="public")
    effective_vis = declared_vis

    raw_streams = raw_manifest.get("streams")
    if not isinstance(raw_streams, list) or not raw_streams:
        raise ChainValidationError("streams must be a non-empty list")
    if len(raw_streams) > raw_max_streams:
        raise ChainValidationError(
            f"streams count ({len(raw_streams)}) exceeds max_streams ({raw_max_streams})"
        )

    try:
        policy = cns_privacy.load_privacy_policy(primary)
        configured_streams = cns_privacy._load_all_configured_streams(primary)
    except Exception as exc:
        raise ChainSecurityError(f"Failed to load privacy policy for {primary}: {exc}") from exc

    norm_streams: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, raw_s in enumerate(raw_streams):
        if not isinstance(raw_s, Mapping):
            raise ChainValidationError(f"streams[{idx}] must be an object")
        sid = _validate_chain_token(raw_s.get("id"), f"streams[{idx}].id")
        if sid in seen_ids:
            raise ChainValidationError(f"Duplicate stream id {sid!r}")
        seen_ids.add(sid)

        s_title = str(raw_s.get("title") if raw_s.get("title") is not None else sid).strip() or sid
        if "\x00" in s_title or _has_control_chars(s_title):
            raise ChainValidationError(f"Stream {sid!r} title contains control characters")

        raw_epic = raw_s.get("epic")
        s_epic = str(raw_epic).strip() if raw_epic is not None and str(raw_epic).strip() else None
        if s_epic and ("\x00" in s_epic or _has_control_chars(s_epic)):
            raise ChainValidationError(f"Stream {sid!r} epic contains control characters")

        raw_deps = raw_s.get("depends_on") or []
        if not isinstance(raw_deps, list):
            raise ChainValidationError(f"Stream {sid!r} depends_on must be a list")
        deps: list[str] = []
        for dep in raw_deps:
            dep_id = _validate_chain_token(dep, f"streams[{sid}].depends_on")
            if dep_id not in deps:
                deps.append(dep_id)

        s_adapter = normalize_adapter_name(raw_s.get("adapter") or default_adapter)
        if not is_adapter_allowed_for_mode(s_adapter, mode):
            raise ChainValidationError(
                f"Stream {sid!r} adapter {s_adapter!r} is disallowed under mode={mode!r}"
            )
        if s_adapter in BACKGROUND_ADAPTER_ARGVS or s_adapter == "print_only":
            resolve_adapter_argv(s_adapter)

        raw_owns = raw_s.get("owns_paths") or []
        if not isinstance(raw_owns, list):
            raise ChainValidationError(f"Stream {sid!r} owns_paths must be a list")
        owns_paths = [_normalize_rel_path_pattern(p) for p in raw_owns]

        raw_sent = raw_s.get("sentinel_slug")
        sentinel_slug = cns_sentinel.validate_slug(str(raw_sent)) if raw_sent is not None and str(raw_sent).strip() else None
        raw_emit = raw_s.get("emit_sentinel_slug")
        emit_sentinel_slug = cns_sentinel.validate_slug(str(raw_emit)) if raw_emit is not None and str(raw_emit).strip() else None

        raw_timeout = raw_s.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
        if isinstance(raw_timeout, bool) or not isinstance(raw_timeout, (int, float)) or not (1.0 <= float(raw_timeout) <= MAX_TIMEOUT_SECONDS):
            raise ChainValidationError(f"Stream {sid!r} timeout_seconds must be in 1..{int(MAX_TIMEOUT_SECONDS)}")

        raw_prompt = raw_s.get("prompt", "")
        if not isinstance(raw_prompt, str):
            raise ChainValidationError(f"Stream {sid!r} prompt must be a string")
        if "\x00" in raw_prompt or _has_control_chars(raw_prompt, allow_whitespace_controls=True):
            raise ChainValidationError(f"Stream {sid!r} prompt contains forbidden control characters")

        raw_allow_env = raw_s.get("allow_env") or []
        if not isinstance(raw_allow_env, list):
            raise ChainValidationError(f"Stream {sid!r} allow_env must be a list")
        allow_env = [str(k).strip() for k in raw_allow_env if str(k).strip()]

        s_vis_declared = _normalize_visibility(raw_s.get("visibility"), default="public")
        s_vis_inherited = _check_stream_privacy(primary, s_epic, owns_paths, policy, configured_streams)
        effective_vis = _stricter_visibility(effective_vis, _stricter_visibility(s_vis_declared, s_vis_inherited))

        s_card = str(raw_s.get("card") or "").strip() or None
        s_awaiting_dec = bool(raw_s.get("awaiting_decision", False))
        s_dec_prompt = str(raw_s.get("decision_prompt") or "").strip() or None

        norm_streams.append(
            {
                "id": sid,
                "title": s_title[:200],
                "epic": s_epic,
                "card": s_card,
                "depends_on": deps,
                "base_from_upstream": bool(raw_s.get("base_from_upstream", False)),
                "sentinel_slug": sentinel_slug,
                "emit_sentinel_slug": emit_sentinel_slug,
                "adapter": s_adapter,
                "owns_paths": owns_paths,
                "allow_env": allow_env,
                "timeout_seconds": float(raw_timeout),
                "prompt": raw_prompt,
                "awaiting_decision": s_awaiting_dec,
                "decision_prompt": s_dec_prompt,
            }
        )

    topo_order, ancestors = _compute_dag_topo_and_reachability(norm_streams)

    if max_concurrent > 1:
        for i in range(len(norm_streams)):
            sa = norm_streams[i]
            if not sa["owns_paths"]:
                continue
            for j in range(i + 1, len(norm_streams)):
                sb = norm_streams[j]
                if not sb["owns_paths"]:
                    continue
                if sb["id"] in ancestors[sa["id"]] or sa["id"] in ancestors[sb["id"]]:
                    continue
                overlaps = cns_board.find_path_overlaps(sa["owns_paths"], sb["owns_paths"])
                if overlaps:
                    raise ChainValidationError(
                        f"Concurrent streams {sa['id']!r} and {sb['id']!r} have overlapping owns_paths "
                        f"({overlaps[0][0]!r} vs {overlaps[0][1]!r}); sequence via depends_on or set max_concurrent=1"
                    )

    normalized: dict[str, Any] = {
        "schema_version": 1,
        "chain_id": chain_id,
        "title": title,
        "mode": mode,
        "adapter": default_adapter,
        "max_streams": raw_max_streams,
        "max_concurrent": max_concurrent,
        "poll_interval_seconds": float(raw_poll),
        "require_ci_green": require_ci_green,
        "verify_head": verify_head,
        "halt_on_blocked": halt_on_blocked,
        "worktree_mode": worktree_mode,
        "visibility": effective_vis,
        "streams": norm_streams,
    }
    return normalized, topo_order, warnings_out


def canonical_manifest_bytes(normalized_manifest: Mapping[str, Any]) -> bytes:
    return (
        json.dumps(normalized_manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")


def compute_sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Lazy Follow-On Integration & Privacy-Safe Board/Webhook Notifications
# ---------------------------------------------------------------------------


def _import_cns_followon() -> Any | None:
    try:
        import cns_followon  # type: ignore[import-not-found]
        return cns_followon
    except ImportError:
        try:
            from . import cns_followon  # type: ignore[no-redef]
            return cns_followon
        except ImportError:
            return None


def _ingest_followons_lazily(
    primary: Path,
    *,
    stdout_tail: str,
    receipt_path: Path,
    stream_meta: Mapping[str, Any],
    chain_id: str,
    run_id: str,
    visibility: str,
    worktree_path: Path,
) -> dict[str, Any]:
    mod = _import_cns_followon()
    if mod is None:
        return {"available": False, "ingested": 0}
    fn = getattr(mod, "ingest_untrusted_runner_followons", None)
    if not callable(fn):
        return {"available": False, "ingested": 0}
    receipt_items: list[dict[str, Any]] | None = None
    if receipt_path is not None and receipt_path.is_file() and not receipt_path.is_symlink():
        try:
            raw_receipt = receipt_path.read_bytes()[:65536]
            parsed_receipt = json.loads(raw_receipt.decode("utf-8", errors="replace"))
            if isinstance(parsed_receipt, list):
                receipt_items = [x for x in parsed_receipt if isinstance(x, Mapping)]
            elif isinstance(parsed_receipt, Mapping) and isinstance(parsed_receipt.get("followons"), list):
                receipt_items = [x for x in parsed_receipt["followons"] if isinstance(x, Mapping)]
        except (OSError, ValueError):
            receipt_items = None

    worktree_diff_paths: list[str] = []
    if worktree_path is not None and worktree_path.is_dir() and not worktree_path.is_symlink():
        try:
            proc = subprocess.run(
                ["git", "-C", str(worktree_path), "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    if len(line) > 3:
                        rel_p = line[3:].strip().split(" -> ")[-1].strip()
                        if rel_p:
                            worktree_diff_paths.append(rel_p)
        except (OSError, subprocess.SubprocessError):
            worktree_diff_paths = []

    candidate_kwargs: dict[str, Any] = {
        "repo_root": primary,
        "items": receipt_items,
        "stdout_text": stdout_tail,
        "receipt_path": receipt_path,
        "source_epic": stream_meta.get("epic") or "",
        "source_card": stream_meta.get("card") or "",
        "source_stream": stream_meta.get("id") or "",
        "source_chain": chain_id,
        "source_run_id": run_id,
        "created_by": f"chain:{chain_id}/{stream_meta.get('id')}",
        "stream_owns_paths": list(stream_meta.get("owns_paths") or []),
        "worktree_diff_paths": worktree_diff_paths,
        "stream_visibility": visibility,
        "visibility": visibility,
        "worktree_path": worktree_path,
    }
    try:
        sig = inspect.signature(fn)
        has_varkw = any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        )
        call_kwargs = (
            candidate_kwargs
            if has_varkw
            else {k: v for k, v in candidate_kwargs.items() if k in sig.parameters}
        )
        res = fn(**call_kwargs)
        return res if isinstance(res, dict) else {"available": True, "result": res}
    except Exception as exc:
        return {"available": True, "ingested": 0, "error": str(exc)}


def _add_bug_followon_lazily(
    primary: Path,
    *,
    chain_id: str,
    stream_meta: Mapping[str, Any],
    run_id: str,
    visibility: str,
    error_summary: str,
) -> None:
    mod = _import_cns_followon()
    if mod is None:
        return
    fn = getattr(mod, "add_followon", None)
    if not callable(fn):
        return
    safe_err = cns_secret_patterns.redact_secrets(error_summary)[:1000]
    candidate_kwargs: dict[str, Any] = {
        "repo_root": primary,
        "kind": "bug",
        "severity": "P1",
        "title": f"Chain stream {chain_id}/{stream_meta.get('id')} blocked",
        "summary": safe_err or "Background chain stream exited non-zero or timed out.",
        "source_epic": stream_meta.get("epic"),
        "source_card": stream_meta.get("card"),
        "source_stream": stream_meta.get("id"),
        "source_chain": chain_id,
        "source_run_id": run_id,
        "created_by": f"chain:{chain_id}",
        "visibility": visibility,
        "owns_paths": list(stream_meta.get("owns_paths") or []),
        "unblocks_chain": chain_id,
        "unblocks_stream": stream_meta.get("id"),
    }
    try:
        sig = inspect.signature(fn)
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
        call_kwargs = (
            candidate_kwargs
            if has_varkw
            else {k: v for k, v in candidate_kwargs.items() if k in sig.parameters}
        )
        fn(**call_kwargs)
    except Exception as exc:
        sys.stderr.write(f"WARN: failed to record chain bug follow-on for {chain_id}: {exc}\n")


def _open_decision_followons_for_chain(primary: Path, chain_id: str) -> list[dict[str, Any]]:
    mod = _import_cns_followon()
    if mod is None:
        return []
    fn = getattr(mod, "list_followons", None)
    if not callable(fn):
        return []
    try:
        sig = inspect.signature(fn)
        kw: dict[str, Any] = {}
        if "repo_root" in sig.parameters:
            kw["repo_root"] = primary
        if "status" in sig.parameters:
            kw["status"] = "open"
        if "include_private" in sig.parameters:
            kw["include_private"] = True
        if "exclude_private" in sig.parameters:
            kw["exclude_private"] = False
        res = fn(**kw) if "repo_root" in sig.parameters else fn(primary, **kw)
        items = res.get("followons") if isinstance(res, dict) else res
        if not isinstance(items, list):
            return []
        return [
            dict(it)
            for it in items
            if isinstance(it, dict)
            and str(it.get("kind") or "").lower() == "decision"
            and str(it.get("status") or "").lower() == "open"
            and str(it.get("unblocks_chain") or "").strip() == chain_id
        ]
    except Exception as exc:
        sys.stderr.write(f"WARN: failed to query follow-ons for {chain_id}: {exc}\n")
        return []


def _format_board_summary(
    *,
    chain_id: str,
    stream_id: str | None,
    visibility: str,
    event_label: str,
    public_detail: str,
) -> str:
    if visibility in ("repo_private", "local_private"):
        opaque_chain = hashlib.sha256(chain_id.encode("utf-8")).hexdigest()[:8]
        opaque_stream = (
            hashlib.sha256(stream_id.encode("utf-8")).hexdigest()[:6]
            if stream_id
            else "chain"
        )
        return (
            f"[cns-chain] ref=private-{opaque_chain}/{opaque_stream} "
            f"status={event_label} (details redacted: {visibility})"
        )
    cleaned = cns_secret_patterns.redact_secrets(public_detail)
    target = f"{chain_id}/{stream_id}" if stream_id else chain_id
    return f"[cns-chain:{target}] {event_label}: {cleaned}"[:1800]


def _post_board_notice_safe(
    primary: Path,
    *,
    chain_id: str,
    stream_id: str | None,
    visibility: str,
    event_label: str,
    public_detail: str,
    kind: str = "handoff",
) -> None:
    msg = _format_board_summary(
        chain_id=chain_id,
        stream_id=stream_id,
        visibility=visibility,
        event_label=event_label,
        public_detail=public_detail,
    )
    try:
        cns_board.post_message(
            primary,
            from_agent=f"chain-{hashlib.sha256(chain_id.encode('utf-8')).hexdigest()[:8]}"
            if visibility != "public"
            else f"chain:{chain_id}",
            message=msg,
            kind=kind,
            sender_type="agent",
            allow_offline=True,
            update_presence=False,
        )
    except cns_board.BoardPausedError:
        try:
            cns_board.post_message(
                primary,
                from_agent="chain-control",
                message=msg,
                kind="escalation",
                sender_type="agent",
                allow_offline=True,
                update_presence=False,
            )
        except Exception as exc:
            sys.stderr.write(f"WARN: board escalation post skipped for {chain_id}: {exc}\n")
    except Exception as exc:
        sys.stderr.write(f"WARN: board post skipped for {chain_id}: {exc}\n")


def _emit_chain_webhook_safe(
    primary: Path,
    *,
    event_name: str,
    chain_id: str,
    stream_id: str | None,
    visibility: str,
    summary: str,
) -> None:
    if visibility != "public":
        return
    try:
        import cns_webhooks  # type: ignore[import-not-found]
    except ImportError:
        try:
            from . import cns_webhooks  # type: ignore[no-redef]
        except ImportError:
            return
    supported = getattr(cns_webhooks, "SUPPORTED_EVENTS", ())
    eff_event = event_name if event_name in supported else "custom"
    try:
        cns_webhooks.dispatch_event(
            primary,
            eff_event,
            actor="cns-chain",
            summary=cns_secret_patterns.redact_secrets(summary)[:400],
            metadata={"chain_event": event_name, "chain_id": chain_id, "stream_id": stream_id},
            raise_on_error=False,
        )
    except Exception as exc:
        sys.stderr.write(f"WARN: chain webhook dispatch skipped for {chain_id}: {exc}\n")


# ---------------------------------------------------------------------------
# State & Snapshot Helpers (O_NOFOLLOW + Single-Read Verification)
# ---------------------------------------------------------------------------


def _draft_path(dirs: dict[str, Path], chain_id: str) -> Path:
    return dirs["draft_chains"] / f"{chain_id}.json"


def _approved_path(dirs: dict[str, Path], chain_id: str) -> Path:
    return dirs["local_chains"] / f"{chain_id}.approved.json"


def _state_path(dirs: dict[str, Path], chain_id: str) -> Path:
    return dirs["local_chains"] / f"{chain_id}.state.json"


def _pidlock_path(dirs: dict[str, Path], chain_id: str, stream_id: str, run_id: str) -> Path:
    return dirs["locks_dir"] / f"{chain_id}_{stream_id}_{run_id}.pidlock"


def _exit_receipt_path(dirs: dict[str, Path], chain_id: str, stream_id: str) -> Path:
    return dirs["receipts_dir"] / chain_id / f"{stream_id}.exit.json"


def _followons_receipt_path(dirs: dict[str, Path], chain_id: str, stream_id: str) -> Path:
    return dirs["receipts_dir"] / chain_id / f"{stream_id}.followons.json"


def _stream_log_paths(dirs: dict[str, Path], chain_id: str, stream_id: str) -> tuple[Path, Path]:
    ldir = dirs["logs_dir"] / chain_id
    return (ldir / f"{stream_id}.out.log", ldir / f"{stream_id}.err.log")


def _verify_approved_snapshot(
    primary: Path,
    chain_id: str,
    *,
    expected_state_sha: str | None = None,
) -> tuple[bool, dict[str, Any] | None, str | None, str]:
    """Read draft + approved bytes once (`O_NOFOLLOW`), verify via `hmac.compare_digest`, parse approved."""
    dirs = _resolve_chain_dirs(primary)
    dpath = _draft_path(dirs, chain_id)
    apath = _approved_path(dirs, chain_id)
    if not dpath.exists() or not apath.exists():
        return (False, None, None, "missing_draft_or_approved_snapshot")
    try:
        draft_bytes = _read_bytes_nofollow(dpath, boundary_root=primary, label="draft_manifest")
        approved_bytes = _read_bytes_nofollow(apath, boundary_root=primary, label="approved_manifest")
    except ChainSecurityError as exc:
        return (False, None, None, f"unsafe_manifest_file: {exc}")

    draft_sha = compute_sha256_hex(draft_bytes)
    approved_sha = compute_sha256_hex(approved_bytes)
    if not hmac.compare_digest(draft_sha, approved_sha):
        return (False, None, approved_sha, "draft_drifted_from_approved_snapshot")
    if expected_state_sha and not hmac.compare_digest(approved_sha, expected_state_sha):
        return (False, None, approved_sha, "state_digest_mismatch")

    try:
        parsed = json.loads(approved_bytes.decode("utf-8"))
        normalized, _topo, _warns = validate_and_normalize_manifest(primary, parsed)
    except (UnicodeDecodeError, json.JSONDecodeError, ChainError) as exc:
        return (False, None, approved_sha, f"invalid_approved_manifest: {exc}")

    if normalized["chain_id"] != chain_id:
        return (False, None, approved_sha, "chain_id_mismatch")
    return (True, normalized, approved_sha, "ok")


def _load_state_unlocked(primary: Path, chain_id: str) -> dict[str, Any] | None:
    dirs = _resolve_chain_dirs(primary)
    spath = _state_path(dirs, chain_id)
    if not spath.exists():
        return None
    raw_bytes = _read_bytes_nofollow(spath, boundary_root=primary, label="chain_state")
    try:
        loaded = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ChainError(f"Corrupt chain state JSON at {spath}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ChainError(f"Chain state must be a JSON object: {spath}")
    return loaded


def _save_state_unlocked(primary: Path, chain_id: str, state: Mapping[str, Any]) -> Path:
    dirs = _resolve_chain_dirs(primary)
    spath = _state_path(dirs, chain_id)
    return _write_json_0600_nofollow(spath, dict(state), boundary_root=primary, label="chain_state")


def _init_state_from_manifest(
    manifest: Mapping[str, Any],
    *,
    approved_sha: str,
    canonical_sha: str,
    actor: str,
) -> dict[str, Any]:
    now = _utc_iso()
    streams_map: dict[str, dict[str, Any]] = {}
    for st in manifest["streams"]:
        streams_map[st["id"]] = {
            "id": st["id"],
            "title": st["title"],
            "status": "pending",
            "adapter": st["adapter"],
            "depends_on": list(st["depends_on"]),
            "owns_paths": list(st["owns_paths"]),
            "epoch": 0,
            "run_id": None,
            "pid": None,
            "pgid": None,
            "host": None,
            "pidlock_path": None,
            "worktree_path": None,
            "branch": None,
            "started_at": None,
            "completed_at": None,
            "exit_code": None,
            "timed_out": False,
            "duration_seconds": None,
            "error_summary": "",
        }
    return {
        "schema_version": 1,
        "chain_id": manifest["chain_id"],
        "title": manifest["title"],
        "status": "approved",
        "mode": manifest["mode"],
        "visibility": manifest["visibility"],
        "max_streams": manifest["max_streams"],
        "max_concurrent": manifest["max_concurrent"],
        "worktree_mode": manifest["worktree_mode"],
        "manifest_sha256": approved_sha,
        "canonical_sha256": canonical_sha,
        "approved_by": actor,
        "approved_at": now,
        "updated_at": now,
        "cancel_reason": "",
        "cancelled_at": None,
        "last_gate_decisions": {},
        "streams": streams_map,
    }


def _is_pidlock_held(primary: Path, raw_pidlock_path: str | None) -> bool:
    raw = str(raw_pidlock_path or "").strip()
    if not raw or "\x00" in raw:
        return False
    p = Path(raw)
    if not p.is_absolute():
        return False
    dirs = _resolve_chain_dirs(primary)
    locks_dir = dirs["locks_dir"]
    try:
        if p.is_symlink() or not p.is_file():
            return False
        if not _realpath_path(p).is_relative_to(_realpath_path(locks_dir)):
            return False
    except OSError:
        return False
    if _fcntl is None:
        return True
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(p), flags)
    except OSError:
        return False
    try:
        try:
            _fcntl.flock(fd, _fcntl.LOCK_EX | _fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EACCES, errno.EWOULDBLOCK):
                return True
            return False
        try:
            _fcntl.flock(fd, _fcntl.LOCK_UN)
        except OSError:
            pass
        return False
    finally:
        os.close(fd)


def _is_pgid_alive(pgid: int, pid: int | None = None) -> bool:
    if pgid <= 1:
        return False
    if hasattr(os, "killpg"):
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return False
        if pid is not None and pid > 1:
            proc_stat = Path(f"/proc/{pid}/stat")
            try:
                if proc_stat.is_file():
                    raw = proc_stat.read_text(encoding="utf-8", errors="replace")
                    rparen = raw.rfind(")")
                    if rparen != -1:
                        rest = raw[rparen + 2 :].split()
                        if rest and rest[0] == "Z":
                            return False
            except OSError:
                pass
        return True
    if pid is not None and pid > 1:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    return False


# ---------------------------------------------------------------------------
# Public Planning & Approval API
# ---------------------------------------------------------------------------


def plan_chain(
    repo_root: Path | str,
    manifest: Mapping[str, Any] | Path | str | None = None,
    *,
    manifest_path: Path | str | None = None,
    mode: str | None = None,
    save: bool = False,
) -> dict[str, Any]:
    """Validate and preview a chain manifest (dry-run by default), optionally saving to `.cns-board/chains/`."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    raw_obj: Mapping[str, Any]
    if isinstance(manifest, (Path, str)) and manifest_path is None:
        manifest_path = manifest
        manifest = None
    if manifest_path is not None:
        mpath = Path(manifest_path).expanduser()
        if not mpath.is_absolute():
            mpath = (primary / mpath).resolve()
        if mpath.is_symlink():
            raise ChainSecurityError(f"Refusing symlinked manifest_path: {mpath}")
        if not mpath.is_file():
            raise ChainValidationError(f"Chain manifest file not found: {mpath}")
        try:
            raw_obj = json.loads(mpath.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ChainValidationError(f"Failed to parse chain manifest {mpath}: {exc}") from exc
    elif isinstance(manifest, Mapping):
        raw_obj = dict(manifest)
    else:
        raise ChainValidationError("Either manifest mapping or manifest_path is required")

    normalized, topo_order, warnings_out = validate_and_normalize_manifest(
        primary,
        raw_obj,
        mode_override=mode,
    )
    cbytes = canonical_manifest_bytes(normalized)
    sha256_hex = compute_sha256_hex(cbytes)
    dirs = _resolve_chain_dirs(primary)
    dpath = _draft_path(dirs, normalized["chain_id"])

    if save:
        dirs["draft_chains"].mkdir(parents=True, exist_ok=True)
        _assert_no_symlinks_to(primary, dpath, label="draft_manifest")
        atomic_write_bytes(dpath, cbytes, mode=0o600)

    return {
        "ok": True,
        "chain_id": normalized["chain_id"],
        "title": normalized["title"],
        "mode": normalized["mode"],
        "visibility": normalized["visibility"],
        "max_streams": normalized["max_streams"],
        "max_concurrent": normalized["max_concurrent"],
        "worktree_mode": normalized["worktree_mode"],
        "manifest_sha256": sha256_hex,
        "saved": bool(save),
        "draft_path": str(dpath),
        "topo_order": topo_order,
        "warnings": warnings_out,
        "manifest": normalized,
    }


def approve_chain(
    repo_root: Path | str,
    chain_id: str,
    *,
    confirm_sha: str,
    actor: str = "owner",
) -> dict[str, Any]:
    """Verify exact draft manifest SHA-256 and write ``0o600`` ``.approved.json`` snapshot."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    clean_id = _validate_chain_token(chain_id, "chain_id")
    clean_sha = str(confirm_sha or "").strip().lower()
    if not _HEX_PREFIX_RE.fullmatch(clean_sha):
        raise ChainApprovalError(
            "confirm_sha must be an 8..64 character hexadecimal SHA-256 prefix or full digest"
        )
    clean_actor = str(actor or "owner").strip() or "owner"

    dirs = _resolve_chain_dirs(primary)
    dpath = _draft_path(dirs, clean_id)
    if not dpath.is_file():
        raise ChainApprovalError(f"Draft manifest not found at {dpath}; run `cns chain plan --save` first")

    draft_bytes = _read_bytes_nofollow(dpath, boundary_root=primary, label="draft_manifest")
    raw_sha = compute_sha256_hex(draft_bytes)
    try:
        parsed = json.loads(draft_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ChainValidationError(f"Draft manifest {dpath} is not valid JSON: {exc}") from exc

    normalized, topo_order, warnings_out = validate_and_normalize_manifest(primary, parsed)
    if normalized["chain_id"] != clean_id:
        raise ChainValidationError(
            f"Draft manifest chain_id {normalized['chain_id']!r} does not match {clean_id!r}"
        )
    canon_sha = compute_sha256_hex(canonical_manifest_bytes(normalized))

    matched_raw = hmac.compare_digest(raw_sha[: len(clean_sha)], clean_sha)
    matched_canon = hmac.compare_digest(canon_sha[: len(clean_sha)], clean_sha)
    if not (matched_raw or matched_canon):
        raise ChainApprovalError(
            f"SHA-256 mismatch for chain {clean_id!r}: expected prefix {clean_sha}, "
            f"got draft={raw_sha[:16]}..."
        )

    with chain_lock(primary):
        apath = _approved_path(dirs, clean_id)
        _write_bytes_0600_nofollow(apath, draft_bytes, boundary_root=primary, label="approved_manifest")
        existing = _load_state_unlocked(primary, clean_id)
        if existing and existing.get("manifest_sha256") == raw_sha and existing.get("status") not in ("cancelled",):
            existing["approved_by"] = clean_actor
            existing["approved_at"] = _utc_iso()
            existing["updated_at"] = _utc_iso()
            state = existing
        else:
            state = _init_state_from_manifest(
                normalized,
                approved_sha=raw_sha,
                canonical_sha=canon_sha,
                actor=clean_actor,
            )
        spath = _save_state_unlocked(primary, clean_id, state)

    return {
        "ok": True,
        "chain_id": clean_id,
        "mode": normalized["mode"],
        "visibility": normalized["visibility"],
        "manifest_sha256": raw_sha,
        "canonical_sha256": canon_sha,
        "approved_path": str(apath),
        "state_path": str(spath),
        "topo_order": topo_order,
        "warnings": warnings_out,
    }


# ---------------------------------------------------------------------------
# Pure-Stdlib Python Trampoline (run_stream_trampoline)
# ---------------------------------------------------------------------------


def _read_tail_text(path: Path, *, max_bytes: int = MAX_TAIL_BYTES) -> str:
    try:
        with path.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            start = max(0, size - max_bytes)
            fh.seek(start, os.SEEK_SET)
            return fh.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def run_stream_trampoline(
    repo_root: Path | str,
    *,
    chain_id: str,
    stream_id: str,
    run_id: str,
) -> dict[str, Any]:
    """Execute one approved chain stream inside a PID-reuse-immune ``.pidlock`` trampoline."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    clean_chain = _validate_chain_token(chain_id, "chain_id")
    clean_stream = _validate_chain_token(stream_id, "stream_id")
    clean_run = _validate_chain_token(run_id, "run_id")

    dirs = _resolve_chain_dirs(primary)
    dirs["locks_dir"].mkdir(parents=True, exist_ok=True)
    (dirs["receipts_dir"] / clean_chain).mkdir(parents=True, exist_ok=True)
    (dirs["logs_dir"] / clean_chain).mkdir(parents=True, exist_ok=True)

    pidlock_path = _pidlock_path(dirs, clean_chain, clean_stream, clean_run)
    _assert_no_symlinks_to(primary, pidlock_path, label="pidlock")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    pidlock_fd = os.open(str(pidlock_path), flags, 0o600)
    try:
        if os.name != "nt":
            try:
                os.fchmod(pidlock_fd, 0o600)
            except OSError:
                pass
        if _fcntl is not None:
            try:
                _fcntl.flock(pidlock_fd, _fcntl.LOCK_EX | _fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ChainExecutionError(
                    f"Stream {clean_chain}/{clean_stream} run {clean_run} is already locked"
                ) from exc

        my_pid = os.getpid()
        my_pgid = os.getpgrp() if hasattr(os, "getpgrp") else my_pid
        os.ftruncate(pidlock_fd, 0)
        os.lseek(pidlock_fd, 0, os.SEEK_SET)
        os.write(pidlock_fd, f"{my_pid}:{my_pgid}:{clean_run}\n".encode("utf-8"))

        with chain_lock(primary):
            state = _load_state_unlocked(primary, clean_chain)
            if state is None:
                raise ChainExecutionError(f"Chain state not found for {clean_chain!r}")
            expected_sha = str(state.get("manifest_sha256") or "")

        valid_snap, manifest, _sha, reason = _verify_approved_snapshot(
            primary,
            clean_chain,
            expected_state_sha=expected_sha or None,
        )
        if not valid_snap or manifest is None:
            raise ChainSecurityError(
                f"Refusing trampoline launch for {clean_chain}/{clean_stream}: {reason}"
            )

        stream_meta = next((s for s in manifest["streams"] if s["id"] == clean_stream), None)
        if stream_meta is None:
            raise ChainValidationError(f"Stream {clean_stream!r} missing from approved manifest")

        started_at = _utc_iso()
        host_name = _local_host()
        out_log_path, err_log_path = _stream_log_paths(dirs, clean_chain, clean_stream)
        followons_receipt_path = _followons_receipt_path(dirs, clean_chain, clean_stream)
        exit_receipt_path = _exit_receipt_path(dirs, clean_chain, clean_stream)
        _assert_no_symlinks_to(primary, out_log_path, label="stdout_log")
        _assert_no_symlinks_to(primary, err_log_path, label="stderr_log")
        _assert_no_symlinks_to(primary, followons_receipt_path, label="followons_receipt")
        _assert_no_symlinks_to(primary, exit_receipt_path, label="exit_receipt")

        # Re-check global kill switch and autopilot freeze outside chain_lock before transitioning to running.
        ks_active = bool(cns_board.get_kill_switch_state(primary).get("active"))
        frozen = bool(cns_mandates.is_autopilot_frozen(primary))
        if ks_active or frozen:
            raise ChainExecutionError(
                f"Refusing trampoline launch for {clean_chain}/{clean_stream}: "
                + ("kill switch is active" if ks_active else "autopilot is frozen")
            )

        with chain_lock(primary):
            state = _load_state_unlocked(primary, clean_chain)
            if state is None:
                raise ChainExecutionError(f"Chain state not found for {clean_chain!r}")
            chain_st = str(state.get("status") or "").lower()
            if chain_st == "cancelled":
                raise ChainExecutionError(
                    f"Refusing trampoline launch for {clean_chain}/{clean_stream}: chain is cancelled"
                )
            srec = (state.get("streams") or {}).get(clean_stream) or {}
            cur_st = str(srec.get("status") or "").lower()
            cur_run = str(srec.get("run_id") or "")
            if cur_st != "launching" or (cur_run and cur_run != clean_run):
                raise ChainExecutionError(
                    f"Refusing trampoline launch for {clean_chain}/{clean_stream}: "
                    f"expected status='launching' and run_id={clean_run!r}, "
                    f"found status={cur_st!r}, run_id={cur_run!r}"
                )
            wt_raw = srec.get("worktree_path")
            srec.update(
                {
                    "status": "running",
                    "run_id": clean_run,
                    "pid": my_pid,
                    "pgid": my_pgid,
                    "host": host_name,
                    "pidlock_path": str(pidlock_path),
                    "started_at": started_at,
                    "stdout_log": str(out_log_path),
                    "stderr_log": str(err_log_path),
                }
            )
            state.setdefault("streams", {})[clean_stream] = srec
            state["status"] = "running"
            state["updated_at"] = started_at
            _save_state_unlocked(primary, clean_chain, state)

        if manifest["worktree_mode"] == "isolated":
            if not wt_raw:
                raise ChainExecutionError(f"Missing isolated worktree_path for {clean_chain}/{clean_stream}")
            cwd = Path(str(wt_raw)).resolve()
            if not cwd.is_dir():
                raise ChainExecutionError(f"Worktree directory does not exist: {cwd}")
        else:
            cwd = primary

        adapter = stream_meta["adapter"]
        raw_argv = resolve_adapter_argv(adapter)
        clean_env = build_chain_runner_env(
            primary_root=primary,
            worktree_path=cwd,
            chain_id=clean_chain,
            stream_id=clean_stream,
            run_id=clean_run,
            receipt_path=followons_receipt_path,
            worktree_mode=manifest["worktree_mode"],
            allow_env=stream_meta.get("allow_env") or (),
        )

        # Resolve executable safely using sanitized PATH (never repo-local or relative).
        resolved_exe: str | None = None
        if adapter == "print_only":
            resolved_exe = raw_argv[0]
        else:
            exe_tok = raw_argv[0]
            if os.path.isabs(exe_tok):
                resolved_exe = exe_tok if Path(exe_tok).is_file() else None
            else:
                resolved_exe = shutil.which(exe_tok, path=clean_env["PATH"])

        full_prompt = stream_meta["prompt"] + build_reporting_protocol_footer(
            chain_id=clean_chain,
            stream_id=clean_stream,
            run_id=clean_run,
            receipt_path=followons_receipt_path,
        )

        t0 = time.monotonic()
        timed_out = False
        cancelled = False
        exit_code = 1
        child_proc: subprocess.Popen[bytes] | None = None
        sigterm_flag = False

        def _kill_child_tree() -> None:
            if child_proc is None or child_proc.poll() is not None:
                return
            try:
                child_proc.terminate()
            except OSError:
                pass
            for _ in range(10):
                if child_proc.poll() is not None:
                    return
                time.sleep(0.02)
            try:
                child_proc.kill()
            except OSError:
                pass

        def _on_sigterm(_signum: int, _frame: Any) -> None:
            nonlocal sigterm_flag
            sigterm_flag = True
            _kill_child_tree()

        prev_sigterm = signal.getsignal(signal.SIGTERM)
        signal.signal(signal.SIGTERM, _on_sigterm)
        try:
            out_flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
            out_fd = os.open(str(out_log_path), out_flags, 0o600)
            err_fd = os.open(str(err_log_path), out_flags, 0o600)
            with os.fdopen(out_fd, "wb") as out_fh, os.fdopen(err_fd, "wb") as err_fh:
                if os.name != "nt":
                    try:
                        os.chmod(out_log_path, 0o600)
                        os.chmod(err_log_path, 0o600)
                    except OSError:
                        pass
                if not resolved_exe:
                    err_fh.write(
                        f"Chain adapter executable {raw_argv[0]!r} not found on safe PATH\n".encode("utf-8")
                    )
                    err_fh.flush()
                    exit_code = 127
                else:
                    spawn_argv = [resolved_exe, *raw_argv[1:]]
                    popen_kwargs: dict[str, Any] = {
                        "stdin": subprocess.PIPE,
                        "stdout": out_fh,
                        "stderr": err_fh,
                        "cwd": str(cwd),
                        "env": clean_env,
                        "shell": False,
                        "close_fds": True,
                    }
                    child_proc = subprocess.Popen(spawn_argv, **popen_kwargs)
                    if child_proc.stdin is not None:
                        try:
                            child_proc.stdin.write(full_prompt.encode("utf-8"))
                            child_proc.stdin.flush()
                        except BrokenPipeError:
                            pass
                        finally:
                            try:
                                child_proc.stdin.close()
                            except OSError:
                                pass

                    deadline = time.monotonic() + float(stream_meta["timeout_seconds"])
                    while True:
                        rc = child_proc.poll()
                        if rc is not None:
                            exit_code = int(rc)
                            break
                        if sigterm_flag:
                            cancelled = True
                            _kill_child_tree()
                            exit_code = 143
                            break
                        if time.monotonic() >= deadline:
                            timed_out = True
                            _kill_child_tree()
                            exit_code = 124
                            break
                        time.sleep(0.05)
        finally:
            signal.signal(signal.SIGTERM, prev_sigterm)

        duration = round(max(0.0, time.monotonic() - t0), 3)
        completed_at = _utc_iso()
        if sigterm_flag:
            cancelled = True
        receipt = {
            "schema_version": 1,
            "chain_id": clean_chain,
            "stream_id": clean_stream,
            "run_id": clean_run,
            "adapter": adapter,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "cancelled": cancelled,
            "duration_seconds": duration,
            "started_at": started_at,
            "completed_at": completed_at,
            "stdout_log": str(out_log_path),
            "stderr_log": str(err_log_path),
            "followons_receipt_path": str(followons_receipt_path),
        }
        _write_json_0600_nofollow(exit_receipt_path, receipt, boundary_root=primary, label="exit_receipt")

        stdout_tail = _read_tail_text(out_log_path)
        followon_res = _ingest_followons_lazily(
            primary,
            stdout_tail=stdout_tail,
            receipt_path=followons_receipt_path,
            stream_meta=stream_meta,
            chain_id=clean_chain,
            run_id=clean_run,
            visibility=manifest["visibility"],
            worktree_path=cwd,
        )
        receipt["followon_ingest"] = followon_res
        return receipt
    finally:
        if _fcntl is not None:
            try:
                _fcntl.flock(pidlock_fd, _fcntl.LOCK_UN)
            except OSError:
                pass
        os.close(pidlock_fd)


# ---------------------------------------------------------------------------
# Chain Tick, Watch, Cancel, Status, Active PGIDs & Service Setup
# ---------------------------------------------------------------------------


def collect_active_chain_pgids(repo_root: Path | str) -> list[dict[str, Any]]:
    """Lock-free ``O_NOFOLLOW`` scan of ``.cns-local/chains/*.state.json`` verifying live ``.pidlock``s."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    dirs = _resolve_chain_dirs(primary)
    chains_dir = dirs["local_chains"]
    if chains_dir.is_symlink() or not chains_dir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for spath in sorted(chains_dir.glob("*.state.json")):
        if spath.is_symlink() or not spath.is_file():
            continue
        try:
            raw = _read_bytes_nofollow(spath, boundary_root=primary, label="chain_state")
            doc = json.loads(raw.decode("utf-8"))
        except (ChainSecurityError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(doc, dict):
            continue
        cid = str(doc.get("chain_id") or "").strip()
        streams = doc.get("streams")
        if not isinstance(streams, dict):
            continue
        for sid, srec in sorted(streams.items()):
            if not isinstance(srec, dict):
                continue
            if str(srec.get("status") or "").lower() not in ACTIVE_STREAM_STATUSES:
                continue
            pid = srec.get("pid")
            pgid = srec.get("pgid")
            plock = srec.get("pidlock_path")
            out.append(
                {
                    "chain_id": cid,
                    "stream_id": str(sid),
                    "run_id": str(srec.get("run_id") or ""),
                    "pid": pid if (isinstance(pid, int) and not isinstance(pid, bool)) else None,
                    "pgid": pgid if (isinstance(pgid, int) and not isinstance(pgid, bool)) else None,
                    "host": str(srec.get("host") or ""),
                    "pidlock_path": str(plock or ""),
                    "pidlock_held": _is_pidlock_held(primary, plock),
                }
            )
    return out


def _spawn_trampoline_detached(
    primary: Path,
    *,
    chain_id: str,
    stream_id: str,
    run_id: str,
) -> tuple[int, int]:
    py = sys.executable or "python3"
    script_path = Path(__file__).resolve()
    argv = [
        py,
        str(script_path),
        "_run-stream",
        "--repo",
        str(primary),
        "--chain",
        chain_id,
        "--stream",
        stream_id,
        "--run-id",
        run_id,
    ]
    base_env = {
        k: v
        for k, v in os.environ.items()
        if not is_forbidden_env_key(k)
    }
    base_env["PYTHONDONTWRITEBYTECODE"] = "1"
    base_env["PYTHONUNBUFFERED"] = "1"
    base_env["CNS_REPO_ROOT"] = str(primary)
    kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "cwd": str(primary),
        "env": base_env,
        "shell": False,
        "close_fds": True,
    }
    if os.name != "nt":
        kwargs["start_new_session"] = True
    else:
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    proc = subprocess.Popen(argv, **kwargs)
    pid = int(proc.pid)
    pgid = pid
    if hasattr(os, "getpgid"):
        try:
            pgid = int(os.getpgid(pid))
        except OSError:
            pgid = pid
    return pid, pgid


def _reconcile_running_streams(
    primary: Path,
    chain_id: str,
    manifest: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Inspect active streams' ``.pidlock`` + ``.exit.json`` under ``chain_lock``, returning post-lock actions."""
    dirs = _resolve_chain_dirs(primary)
    stream_by_id = {s["id"]: s for s in manifest["streams"]}
    post_actions: list[dict[str, Any]] = []

    with chain_lock(primary):
        state = _load_state_unlocked(primary, chain_id)
        if state is None:
            return []
        streams_state = state.get("streams") or {}
        changed = False
        for sid, srec in sorted(streams_state.items()):
            st = str(srec.get("status") or "").lower()
            if st not in ACTIVE_STREAM_STATUSES:
                continue
            smeta_cur = stream_by_id.get(sid) or {}
            if manifest.get("mode") == "chats" or str(smeta_cur.get("adapter") or "").lower() == "antigravity":
                # Live IDE chat streams do not run under a trampoline .pidlock or write .exit.json receipts.
                continue
            plock = srec.get("pidlock_path")
            if plock and _is_pidlock_held(primary, plock):
                continue

            receipt_path = _exit_receipt_path(dirs, chain_id, sid)
            receipt: dict[str, Any] | None = None
            receipt_corrupt_err: str | None = None
            if receipt_path.exists():
                try:
                    raw_rec = _read_bytes_nofollow(receipt_path, boundary_root=primary, label="exit_receipt")
                    parsed_rec = json.loads(raw_rec.decode("utf-8"))
                    if not isinstance(parsed_rec, dict):
                        raise json.JSONDecodeError("Expected JSON object", "", 0)
                    rec_run_id = str(parsed_rec.get("run_id") or "").strip()
                    cur_run_id = str(srec.get("run_id") or "").strip()
                    if not cur_run_id or rec_run_id == cur_run_id:
                        receipt = parsed_rec
                except (ChainSecurityError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    receipt_corrupt_err = str(exc)

            if receipt_corrupt_err is not None:
                srec["status"] = "blocked"
                srec["completed_at"] = _utc_iso()
                srec["error_summary"] = f"Corrupted exit receipt: {receipt_corrupt_err}"
                changed = True
                post_actions.append(
                    {
                        "type": "stream_blocked",
                        "stream": stream_by_id.get(sid, {"id": sid}),
                        "run_id": srec.get("run_id") or "",
                        "error_summary": srec["error_summary"],
                    }
                )
                continue

            if receipt is None:
                # Guard: if still 'launching', allow live pid OR a 30s startup grace window while
                # worktree creation / detached trampoline spawn finishes on a concurrent tick.
                if st == "launching":
                    pid = srec.get("pid")
                    if isinstance(pid, int) and pid > 1:
                        alive = _is_pgid_alive(int(srec.get("pgid") or pid), pid)
                        if alive:
                            continue
                    elif pid is None:
                        started_raw = str(srec.get("started_at") or "").strip()
                        if started_raw:
                            try:
                                started_dt = datetime.fromisoformat(started_raw.replace("Z", "+00:00"))
                                age_sec = (datetime.now(timezone.utc) - started_dt).total_seconds()
                                if age_sec < 30.0:
                                    continue
                            except ValueError:
                                pass
                srec["status"] = "blocked"
                srec["completed_at"] = _utc_iso()
                srec["error_summary"] = "Stream trampoline exited before writing exit receipt."
                changed = True
                post_actions.append(
                    {
                        "type": "stream_blocked",
                        "stream": stream_by_id.get(sid, {"id": sid}),
                        "run_id": srec.get("run_id") or "",
                        "error_summary": srec["error_summary"],
                    }
                )
                continue

            rc = receipt.get("exit_code")
            timed_out = bool(receipt.get("timed_out", False))
            cancelled = bool(receipt.get("cancelled", False))
            srec["exit_code"] = rc
            srec["timed_out"] = timed_out
            srec["duration_seconds"] = receipt.get("duration_seconds")
            srec["completed_at"] = receipt.get("completed_at") or _utc_iso()
            changed = True

            if cancelled or state.get("status") == "cancelled":
                srec["status"] = "cancelled"
                srec["error_summary"] = "Cancelled"
            elif rc == 0 and not timed_out:
                srec["status"] = "completed"
                srec["error_summary"] = ""
                post_actions.append(
                    {
                        "type": "stream_completed",
                        "stream": stream_by_id.get(sid, {"id": sid}),
                        "run_id": srec.get("run_id") or "",
                        "duration_seconds": srec["duration_seconds"],
                    }
                )
            else:
                srec["status"] = "blocked"
                stream_timeout = stream_by_id.get(sid, {}).get("timeout_seconds", "")
                srec["error_summary"] = (
                    f"Timed out after {stream_timeout}s"
                    if timed_out
                    else f"Stream exited with code {rc}"
                )
                post_actions.append(
                    {
                        "type": "stream_blocked",
                        "stream": stream_by_id.get(sid, {"id": sid}),
                        "run_id": srec.get("run_id") or "",
                        "error_summary": srec["error_summary"],
                    }
                )
        if changed:
            state["updated_at"] = _utc_iso()
            _save_state_unlocked(primary, chain_id, state)

    return post_actions


def _execute_post_reconcile_actions(
    primary: Path,
    chain_id: str,
    manifest: Mapping[str, Any],
    actions: Sequence[Mapping[str, Any]],
) -> None:
    vis = manifest["visibility"]
    for act in actions:
        smeta = act["stream"]
        sid = str(smeta.get("id") or "")
        emit_slug = smeta.get("emit_sentinel_slug")
        if act["type"] == "stream_completed":
            if emit_slug:
                sentinel_agent = "chain:private" if vis != "public" else f"chain:{chain_id}/{sid}"
                sentinel_notes = (
                    "Private chain stream completed"
                    if vis != "public"
                    else f"Chain stream {chain_id}/{sid} completed"
                )
                try:
                    cns_sentinel.set_sentinel(
                        primary,
                        emit_slug,
                        status="READY",
                        ci_verified_green=False,
                        by_agent=sentinel_agent,
                        notes=sentinel_notes,
                        broadcast=False,
                    )
                except Exception as exc:
                    sys.stderr.write(f"WARN: failed to emit READY sentinel {emit_slug}: {exc}\n")
            _post_board_notice_safe(
                primary,
                chain_id=chain_id,
                stream_id=sid,
                visibility=vis,
                event_label="completed",
                public_detail=f"Stream {sid} completed in {act.get('duration_seconds')}s",
                kind="handoff",
            )
            _emit_chain_webhook_safe(
                primary,
                event_name="chain_stream_completed",
                chain_id=chain_id,
                stream_id=sid,
                visibility=vis,
                summary=f"Chain {chain_id} stream {sid} completed.",
            )
        elif act["type"] == "stream_blocked":
            err = str(act.get("error_summary") or "Stream blocked")
            if emit_slug:
                sentinel_agent = "chain:private" if vis != "public" else f"chain:{chain_id}/{sid}"
                sentinel_err = (
                    "Private chain stream blocked (see local logs)"
                    if vis != "public"
                    else err[:300]
                )
                try:
                    cns_sentinel.set_sentinel(
                        primary,
                        emit_slug,
                        status="BLOCKED",
                        error_summary=sentinel_err,
                        by_agent=sentinel_agent,
                        broadcast=False,
                    )
                except Exception as exc:
                    sys.stderr.write(f"WARN: failed to emit BLOCKED sentinel {emit_slug}: {exc}\n")
            _add_bug_followon_lazily(
                primary,
                chain_id=chain_id,
                stream_meta=smeta,
                run_id=str(act.get("run_id") or ""),
                visibility=vis,
                error_summary=err,
            )
            _post_board_notice_safe(
                primary,
                chain_id=chain_id,
                stream_id=sid,
                visibility=vis,
                event_label="blocked",
                public_detail=err,
                kind="warning",
            )
            _emit_chain_webhook_safe(
                primary,
                event_name="chain_halted_blocked",
                chain_id=chain_id,
                stream_id=sid,
                visibility=vis,
                summary=f"Chain {chain_id} stream {sid} blocked: {err}",
            )


def _compute_stream_upstream_state(
    primary: Path,
    manifest: Mapping[str, Any],
    stream_meta: Mapping[str, Any],
    streams_state: Mapping[str, Mapping[str, Any]],
    open_decisions: Sequence[Mapping[str, Any]],
) -> tuple[str, str | None]:
    """Return ``(upstream_state, sentinel_reason)`` for a pending/waiting stream."""
    for dep_id in stream_meta.get("depends_on") or ():
        dep_rec = streams_state.get(dep_id) or {}
        dep_st = str(dep_rec.get("status") or "pending").lower()
        if dep_st in ("blocked", "failed", "cancelled"):
            return ("blocked", f"Upstream stream {dep_id!r} is {dep_st}")
        if dep_st == "awaiting_decision":
            return ("awaiting_decision", f"Upstream stream {dep_id!r} is awaiting human decision")
        if dep_st != "completed":
            return ("pending", f"Upstream stream {dep_id!r} is {dep_st}")

    sslug = stream_meta.get("sentinel_slug")
    if sslug:
        sres = cns_sentinel.check_sentinel(
            primary,
            sslug,
            require_ci=bool(manifest.get("require_ci_green", False)),
            verify_head=bool(manifest.get("verify_head", False)),
        )
        if sres.get("blocked"):
            return ("blocked", str(sres.get("reason") or f"Sentinel {sslug!r} is BLOCKED"))
        if not sres.get("ready"):
            return ("pending", str(sres.get("reason") or f"Sentinel {sslug!r} is not READY"))

    sid = stream_meta["id"]
    if any(str(d.get("unblocks_stream") or "").strip() in ("", sid) for d in open_decisions):
        return ("awaiting_decision", "Open human decision follow-on blocks stream launch")

    if bool(stream_meta.get("awaiting_decision", False)):
        srec = streams_state.get(sid) or {}
        if not srec.get("decision_cleared"):
            return ("awaiting_decision", str(stream_meta.get("decision_prompt") or "Awaiting human decision"))

    return ("ready", None)


def _finalize_chain_status_unlocked(state: dict[str, Any], manifest: Mapping[str, Any]) -> None:
    if str(state.get("status") or "").lower() == "cancelled":
        return
    streams_state = state.get("streams") or {}
    statuses = [str(s.get("status") or "pending").lower() for s in streams_state.values()]
    if statuses and all(st == "completed" for st in statuses):
        state["status"] = "completed"
    elif manifest.get("halt_on_blocked", True) and any(st in ("blocked", "failed") for st in statuses):
        state["status"] = "halted_blocked"
    elif any(st == "awaiting_decision" for st in statuses) and not any(st in ACTIVE_STREAM_STATUSES for st in statuses):
        state["status"] = "awaiting_decision"
    elif any(st in ACTIVE_STREAM_STATUSES for st in statuses) or any(st == "pending" for st in statuses):
        if state.get("status") != "approved" or any(st in ACTIVE_STREAM_STATUSES or st == "completed" for st in statuses):
            state["status"] = "running"
    elif any(st == "ready_for_handoff" for st in statuses):
        state["status"] = "awaiting_decision"
    state["updated_at"] = _utc_iso()


def _tick_single_chain(primary: Path, chain_id: str) -> dict[str, Any]:
    clean_id = _validate_chain_token(chain_id, "chain_id")
    dirs = _resolve_chain_dirs(primary)

    # 1. Read global guardrails outside chain_lock.
    ks_state = cns_board.get_kill_switch_state(primary)
    ks_active = bool(ks_state.get("active"))
    frozen = bool(cns_mandates.is_autopilot_frozen(primary))
    ctrl_state = cns_board.get_control_state(primary)
    board_paused = bool(ctrl_state.get("paused"))

    with chain_lock(primary):
        state = _load_state_unlocked(primary, clean_id)
        expected_sha = str(state.get("manifest_sha256") or "") if state else None
        chain_cancelled = bool(state and str(state.get("status") or "").lower() == "cancelled")

    valid_snap, manifest, _snap_sha, drift_reason = _verify_approved_snapshot(
        primary,
        clean_id,
        expected_state_sha=expected_sha or None,
    )

    # 2. If valid manifest, reconcile any finished/dead running streams (locks separated).
    if manifest is not None and not chain_cancelled:
        post_actions = _reconcile_running_streams(primary, clean_id, manifest)
        if post_actions:
            _execute_post_reconcile_actions(primary, clean_id, manifest, post_actions)

    # 3. Handle kill-switch / unapproved-or-drifted / paused fail-closed gate before any launch.
    if not valid_snap or manifest is None:
        gate = evaluate_chain_launch_gate(
            approved_digest_valid=False,
            kill_switch_or_frozen=(ks_active or frozen or chain_cancelled),
            board_paused=board_paused,
            upstream_state="ready",
            within_stream_limit=True,
            within_concurrency_cap=True,
            worktree_ready=True,
            adapter_allowed=True,
        )
        return {
            "ok": False,
            "chain_id": clean_id,
            "decision": gate,
            "reason": drift_reason,
            "launched": [],
        }

    open_decisions = _open_decision_followons_for_chain(primary, clean_id)
    topo_order, _ancestors = _compute_dag_topo_and_reachability(manifest["streams"])
    stream_by_id = {s["id"]: s for s in manifest["streams"]}
    launched: list[dict[str, Any]] = []
    gate_decisions: dict[str, str] = {}

    # 4. Evaluate candidates in topological order.
    for sid in topo_order:
        smeta = stream_by_id[sid]
        with chain_lock(primary):
            state = _load_state_unlocked(primary, clean_id)
            if state is None:
                return {"ok": False, "chain_id": clean_id, "decision": "deny_unapproved_or_drifted", "launched": launched}
            chain_cancelled = str(state.get("status") or "").lower() == "cancelled"
            streams_state = state.get("streams") or {}
            srec = streams_state.get(sid) or {}
            cur_st = str(srec.get("status") or "pending").lower()
            if cur_st not in ("pending", "awaiting_decision"):
                continue
            running_cnt = sum(
                1 for r in streams_state.values() if str(r.get("status") or "").lower() in ACTIVE_STREAM_STATUSES
            )
            launched_or_done_cnt = sum(
                1
                for r in streams_state.values()
                if str(r.get("status") or "").lower() in ("launching", "running", "completed", "ready_for_handoff")
            )
            chain_halted_blocked = bool(
                manifest.get("halt_on_blocked", True)
                and any(str(r.get("status") or "").lower() in ("blocked", "failed") for r in streams_state.values())
            )
            snapshot_streams = {k: dict(v) for k, v in streams_state.items()}

        if chain_halted_blocked:
            gate_decisions[sid] = "halt_upstream_blocked"
            continue

        ust, _ust_reason = _compute_stream_upstream_state(
            primary,
            manifest,
            smeta,
            snapshot_streams,
            open_decisions,
        )
        within_stream_limit = launched_or_done_cnt < int(manifest["max_streams"])
        within_conc_cap = running_cnt < int(manifest["max_concurrent"])
        adapter_ok = is_adapter_allowed_for_mode(smeta["adapter"], manifest["mode"])

        decision = evaluate_chain_launch_gate(
            approved_digest_valid=valid_snap,
            kill_switch_or_frozen=(ks_active or frozen or chain_cancelled),
            board_paused=board_paused,
            upstream_state=ust,
            within_stream_limit=within_stream_limit,
            within_concurrency_cap=within_conc_cap,
            worktree_ready=True,
            adapter_allowed=adapter_ok,
        )
        gate_decisions[sid] = decision

        if decision == "halt_upstream_blocked":
            with chain_lock(primary):
                state = _load_state_unlocked(primary, clean_id)
                if state:
                    srec = state["streams"][sid]
                    if manifest.get("halt_on_blocked", True):
                        srec["status"] = "blocked"
                        srec["error_summary"] = _ust_reason or "Upstream blocked"
                        state["status"] = "halted_blocked"
                    state["last_gate_decisions"] = {**state.get("last_gate_decisions", {}), **gate_decisions}
                    state["updated_at"] = _utc_iso()
                    _save_state_unlocked(primary, clean_id, state)
            continue

        if decision == "wait_human_decision":
            with chain_lock(primary):
                state = _load_state_unlocked(primary, clean_id)
                if state and state["streams"][sid].get("status") != "awaiting_decision":
                    state["streams"][sid]["status"] = "awaiting_decision"
                    state["last_gate_decisions"] = {**state.get("last_gate_decisions", {}), **gate_decisions}
                    _finalize_chain_status_unlocked(state, manifest)
                    _save_state_unlocked(primary, clean_id, state)
            _emit_chain_webhook_safe(
                primary,
                event_name="chain_decision_needed",
                chain_id=clean_id,
                stream_id=sid,
                visibility=manifest["visibility"],
                summary=f"Chain {clean_id} stream {sid} awaiting human decision.",
            )
            continue

        if decision != "allow_launch":
            continue

        # Claim launch slot under chain_lock, then release BEFORE worktree/spawn/board/RPC!
        run_id = f"run-{uuid.uuid4().hex[:12]}"
        upstream_branch: str | None = None
        upstream_worktree: str | None = None
        with chain_lock(primary):
            state = _load_state_unlocked(primary, clean_id)
            if state is None or str(state.get("status") or "").lower() == "cancelled":
                continue
            streams_state = state["streams"]
            srec = streams_state[sid]
            if str(srec.get("status") or "").lower() not in ("pending", "awaiting_decision"):
                continue
            running_now = sum(
                1 for r in streams_state.values() if str(r.get("status") or "").lower() in ACTIVE_STREAM_STATUSES
            )
            if running_now >= int(manifest["max_concurrent"]):
                gate_decisions[sid] = "wait_concurrency_cap"
                continue
            next_epoch = int(srec.get("epoch") or 0) + 1
            srec["status"] = "launching"
            srec["epoch"] = next_epoch
            srec["run_id"] = run_id
            srec["started_at"] = _utc_iso()
            srec["error_summary"] = ""
            if smeta.get("base_from_upstream") and len(smeta.get("depends_on") or ()) == 1:
                up_id = smeta["depends_on"][0]
                up_rec = streams_state.get(up_id) or {}
                if up_rec.get("status") == "completed":
                    upstream_branch = up_rec.get("branch")
                    upstream_worktree = up_rec.get("worktree_path")
            state["status"] = "running"
            state["last_gate_decisions"] = {**state.get("last_gate_decisions", {}), **gate_decisions}
            state["updated_at"] = _utc_iso()
            _save_state_unlocked(primary, clean_id, state)

        # Outside chain_lock: handle mode=notify_only, mode=chats, or mode=background!
        if manifest["mode"] == "notify_only" or smeta["adapter"] == "notify_only":
            _post_board_notice_safe(
                primary,
                chain_id=clean_id,
                stream_id=sid,
                visibility=manifest["visibility"],
                event_label="ready_for_handoff",
                public_detail=f"Manual IDE handoff ready for stream {sid}: {smeta['prompt'][:240]}",
                kind="handoff",
            )
            with chain_lock(primary):
                state = _load_state_unlocked(primary, clean_id)
                if state:
                    state["streams"][sid]["status"] = "ready_for_handoff"
                    _finalize_chain_status_unlocked(state, manifest)
                    _save_state_unlocked(primary, clean_id, state)
            launched.append({"stream_id": sid, "run_id": run_id, "mode": "notify_only", "status": "ready_for_handoff"})
            continue

        if manifest["mode"] == "chats" or smeta["adapter"] == "antigravity":
            rpc_res = cns_control_loops.invoke_antigravity_conversation_service(
                "StartConversation",
                {
                    "text": smeta["prompt"],
                    "metadata": {
                        "chain_id": clean_id,
                        "stream_id": sid,
                        "run_id": run_id,
                    },
                },
                timeout_seconds=5,
            )
            if rpc_res.get("ok"):
                with chain_lock(primary):
                    state = _load_state_unlocked(primary, clean_id)
                    if state:
                        state["streams"][sid]["status"] = "running"
                        _save_state_unlocked(primary, clean_id, state)
                launched.append({"stream_id": sid, "run_id": run_id, "mode": "chats", "status": "running"})
            else:
                # Honest fallback to notify_only when Antigravity loopback is unavailable.
                _post_board_notice_safe(
                    primary,
                    chain_id=clean_id,
                    stream_id=sid,
                    visibility=manifest["visibility"],
                    event_label="ready_for_handoff",
                    public_detail=(
                        f"Antigravity loopback unavailable ({rpc_res.get('error_code')}); "
                        f"handoff prompt ready for stream {sid}."
                    ),
                    kind="handoff",
                )
                with chain_lock(primary):
                    state = _load_state_unlocked(primary, clean_id)
                    if state:
                        state["streams"][sid]["status"] = "ready_for_handoff"
                        _finalize_chain_status_unlocked(state, manifest)
                        _save_state_unlocked(primary, clean_id, state)
                launched.append(
                    {
                        "stream_id": sid,
                        "run_id": run_id,
                        "mode": "chats_fallback_notify_only",
                        "status": "ready_for_handoff",
                    }
                )
            continue

        # Background mode: spawn worktree (outside chain_lock), record path, then spawn trampoline!
        wt_path_str: str | None = None
        wt_branch: str | None = None
        if manifest["worktree_mode"] == "isolated":
            try:
                wt_res = cns_worktree.spawn_chain_worktree(
                    primary,
                    clean_id,
                    sid,
                    epoch=next_epoch,
                    upstream_branch=upstream_branch,
                    upstream_worktree=upstream_worktree,
                )
                wt_path_str = str(wt_res["worktree"])
                wt_branch = str(wt_res["branch"])
            except Exception as exc:
                with chain_lock(primary):
                    state = _load_state_unlocked(primary, clean_id)
                    if state:
                        state["streams"][sid]["status"] = "blocked"
                        state["streams"][sid]["error_summary"] = f"Worktree spawn failed: {exc}"
                        _finalize_chain_status_unlocked(state, manifest)
                        _save_state_unlocked(primary, clean_id, state)
                continue
        else:
            wt_path_str = str(primary)

        plock = _pidlock_path(dirs, clean_id, sid, run_id)
        with chain_lock(primary):
            state = _load_state_unlocked(primary, clean_id)
            if state is None or str(state.get("status") or "").lower() == "cancelled":
                continue
            state["streams"][sid]["worktree_path"] = wt_path_str
            state["streams"][sid]["branch"] = wt_branch
            state["streams"][sid]["pidlock_path"] = str(plock)
            state["streams"][sid]["host"] = _local_host()
            _save_state_unlocked(primary, clean_id, state)

        try:
            pid, pgid = _spawn_trampoline_detached(
                primary,
                chain_id=clean_id,
                stream_id=sid,
                run_id=run_id,
            )
        except OSError as exc:
            with chain_lock(primary):
                state = _load_state_unlocked(primary, clean_id)
                if state:
                    state["streams"][sid]["status"] = "blocked"
                    state["streams"][sid]["error_summary"] = f"Trampoline spawn failed: {exc}"
                    _finalize_chain_status_unlocked(state, manifest)
                    _save_state_unlocked(primary, clean_id, state)
            continue

        with chain_lock(primary):
            state = _load_state_unlocked(primary, clean_id)
            if state:
                srec = state["streams"][sid]
                if str(srec.get("status") or "").lower() == "launching":
                    srec["pid"] = pid
                    srec["pgid"] = pgid
                _save_state_unlocked(primary, clean_id, state)

        launched.append(
            {
                "stream_id": sid,
                "run_id": run_id,
                "pid": pid,
                "pgid": pgid,
                "worktree": wt_path_str,
                "branch": wt_branch,
                "status": "launching",
            }
        )

    # 5. Finalize chain status under brief chain_lock.
    with chain_lock(primary):
        final_state = _load_state_unlocked(primary, clean_id)
        if final_state is not None:
            if gate_decisions:
                final_state["last_gate_decisions"] = {
                    **final_state.get("last_gate_decisions", {}),
                    **gate_decisions,
                }
            _finalize_chain_status_unlocked(final_state, manifest)
            _save_state_unlocked(primary, clean_id, final_state)

    return {
        "ok": True,
        "chain_id": clean_id,
        "status": final_state["status"] if final_state else "unknown",
        "decision": "allow_launch" if launched else (next(iter(gate_decisions.values()), "idle")),
        "gate_decisions": gate_decisions,
        "launched": launched,
        "state": final_state,
    }


def tick_chain(
    repo_root: Path | str,
    *,
    chain_id: str | None = None,
    all_chains: bool = False,
) -> dict[str, Any]:
    """Execute one deterministic ``$0`` poll tick for one chain or all approved/active chains."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    if chain_id is not None and not all_chains:
        return _tick_single_chain(primary, chain_id)

    dirs = _resolve_chain_dirs(primary)
    local_chains = dirs["local_chains"]
    target_ids: list[str] = []
    if local_chains.is_dir() and not local_chains.is_symlink():
        for spath in sorted(local_chains.glob("*.state.json")):
            if spath.is_symlink() or not spath.is_file():
                continue
            cid = spath.name[: -len(".state.json")]
            if CHAIN_ID_RE.fullmatch(cid):
                target_ids.append(cid)
    if chain_id is not None:
        clean_id = _validate_chain_token(chain_id, "chain_id")
        if clean_id not in target_ids:
            target_ids.append(clean_id)

    results = [_tick_single_chain(primary, cid) for cid in target_ids]
    return {
        "ok": True,
        "ticked_count": len(results),
        "results": results,
    }


def start_chain(
    repo_root: Path | str,
    chain_id: str,
    *,
    approve_sha: str | None = None,
    watch: bool = False,
    interval_seconds: float = 15.0,
    max_ticks: int = 240,
) -> dict[str, Any]:
    """Optionally approve exact SHA-256, run initial tick, and optionally watch until terminal state."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    clean_id = _validate_chain_token(chain_id, "chain_id")
    approval_res: dict[str, Any] | None = None
    if approve_sha is not None and str(approve_sha).strip():
        approval_res = approve_chain(primary, clean_id, confirm_sha=approve_sha)

    tick_res = tick_chain(primary, chain_id=clean_id)
    if watch:
        watch_res = watch_chain(
            primary,
            clean_id,
            interval_seconds=interval_seconds,
            max_ticks=max_ticks,
        )
        return {
            **watch_res,
            "approval": approval_res,
            "initial_tick": tick_res,
        }
    return {
        **tick_res,
        "approval": approval_res,
    }


def watch_chain(
    repo_root: Path | str,
    chain_id: str,
    *,
    interval_seconds: float = 15.0,
    max_ticks: int = 240,
) -> dict[str, Any]:
    """Poll ``tick_chain`` until the chain completes, blocks, awaits decision, or hits ``max_ticks``."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    clean_id = _validate_chain_token(chain_id, "chain_id")
    sleep_sec = max(0.05, float(interval_seconds))
    ticks = 0
    last_res: dict[str, Any] = {}
    for _ in range(max(1, int(max_ticks))):
        ticks += 1
        last_res = tick_chain(primary, chain_id=clean_id)
        st = str(last_res.get("status") or "").lower()
        dec = str(last_res.get("decision") or "")
        if st in TERMINAL_OR_HALTED_CHAIN_STATUSES:
            break
        if dec in ("deny_kill_switch", "deny_unapproved_or_drifted", "deny_board_paused"):
            break
        time.sleep(sleep_sec)
    return {
        "ok": bool(last_res.get("ok", True)),
        "chain_id": clean_id,
        "ticks": ticks,
        "status": last_res.get("status"),
        "decision": last_res.get("decision"),
        "state": last_res.get("state"),
    }


def get_chain_status(
    repo_root: Path | str,
    chain_id: str | None = None,
    *,
    exclude_private: bool = False,
) -> dict[str, Any]:
    """Inspect chain state(s) safely without mutating disk (respecting ``exclude_private``)."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    dirs = _resolve_chain_dirs(primary)
    local_chains = dirs["local_chains"]

    chains: list[dict[str, Any]] = []
    if chain_id is not None:
        clean_id = _validate_chain_token(chain_id, "chain_id")
        st = _load_state_unlocked(primary, clean_id)
        if st is not None:
            if not (exclude_private and st.get("visibility") in ("repo_private", "local_private")):
                chains.append(st)
    elif local_chains.is_dir() and not local_chains.is_symlink():
        for spath in sorted(local_chains.glob("*.state.json")):
            if spath.is_symlink() or not spath.is_file():
                continue
            cid = spath.name[: -len(".state.json")]
            if not CHAIN_ID_RE.fullmatch(cid):
                continue
            try:
                st = _load_state_unlocked(primary, cid)
            except ChainError:
                continue
            if st is None:
                continue
            if exclude_private and st.get("visibility") in ("repo_private", "local_private"):
                continue
            chains.append(st)

    active_count = sum(1 for c in chains if str(c.get("status") or "").lower() in ("approved", "running"))
    halted_count = sum(1 for c in chains if str(c.get("status") or "").lower() == "halted_blocked")
    awaiting_count = sum(1 for c in chains if str(c.get("status") or "").lower() == "awaiting_decision")

    out: dict[str, Any] = {
        "ok": True,
        "repo_root": str(primary),
        "chains": chains,
        "count": len(chains),
        "active_count": active_count,
        "halted_count": halted_count,
        "awaiting_decision_count": awaiting_count,
    }
    if chain_id is not None:
        out["chain"] = chains[0] if chains else None
    return out


def cancel_chain(
    repo_root: Path | str,
    chain_id: str,
    *,
    reason: str = "Cancelled by operator",
    actor: str = "owner",
    grace_seconds: float = 3.0,
) -> dict[str, Any]:
    """Cancel a chain and terminate active trampoline PGIDs within ``<= 5s`` (verified via ``.pidlock``)."""
    t0 = time.monotonic()
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    clean_id = _validate_chain_token(chain_id, "chain_id")
    clean_reason = str(reason or "Cancelled by operator").strip() or "Cancelled by operator"
    eff_grace = max(0.05, min(3.0, float(grace_seconds)))

    targets: list[dict[str, Any]] = []
    visibility = "public"
    with chain_lock(primary):
        state = _load_state_unlocked(primary, clean_id)
        if state is None:
            raise ChainError(f"Chain {clean_id!r} not found")
        visibility = str(state.get("visibility") or "public")
        state["status"] = "cancelled"
        state["cancel_reason"] = clean_reason
        state["cancelled_at"] = _utc_iso()
        state["cancelled_by"] = str(actor or "owner")
        state["updated_at"] = _utc_iso()
        for sid, srec in sorted((state.get("streams") or {}).items()):
            st = str(srec.get("status") or "").lower()
            if st in ACTIVE_STREAM_STATUSES:
                targets.append(
                    {
                        "stream_id": sid,
                        "run_id": srec.get("run_id"),
                        "pid": srec.get("pid"),
                        "pgid": srec.get("pgid"),
                        "host": str(srec.get("host") or ""),
                        "pidlock_path": srec.get("pidlock_path"),
                    }
                )
                srec["status"] = "cancelled"
                srec["completed_at"] = _utc_iso()
                srec["error_summary"] = clean_reason
            elif st in ("pending", "awaiting_decision", "ready_for_handoff"):
                srec["status"] = "cancelled"
                srec["error_summary"] = clean_reason
        _save_state_unlocked(primary, clean_id, state)

    local_host = _local_host()
    self_pid = os.getpid()
    parent_pid = os.getppid()
    self_pgid = os.getpgrp() if hasattr(os, "getpgrp") else None
    try:
        parent_pgid = os.getpgid(parent_pid) if (hasattr(os, "getpgid") and parent_pid > 1) else None
    except OSError:
        parent_pgid = None

    terminated: list[dict[str, Any]] = []
    escalated_sigkill: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    pending_pgids: dict[int, list[dict[str, Any]]] = {}

    for tgt in targets:
        pid = tgt.get("pid")
        pgid = tgt.get("pgid")
        host = str(tgt.get("host") or "").strip().split(".", 1)[0]
        plock = tgt.get("pidlock_path")
        valid_pid = isinstance(pid, int) and not isinstance(pid, bool) and pid > 1
        valid_pgid = isinstance(pgid, int) and not isinstance(pgid, bool) and pgid > 1
        skip_reason: str | None = None
        if host and host != local_host:
            skip_reason = "remote_host"
        elif not _is_pidlock_held(primary, plock):
            skip_reason = "pidlock_not_held"
        elif not valid_pid or not valid_pgid:
            skip_reason = "missing_pid_or_pgid"
        elif pid == self_pid or pid == parent_pid:
            skip_reason = "protected_self_or_parent_pid"
        elif (self_pgid is not None and pgid == self_pgid) or (parent_pgid is not None and pgid == parent_pgid):
            skip_reason = "protected_self_or_parent_pgid"

        if skip_reason is not None:
            skipped.append({**tgt, "reason": skip_reason})
            continue

        if hasattr(os, "killpg"):
            try:
                os.killpg(int(pgid), signal.SIGTERM)
                pending_pgids.setdefault(int(pgid), []).append(tgt)
            except ProcessLookupError:
                skipped.append({**tgt, "reason": "process_group_not_found"})
            except PermissionError:
                skipped.append({**tgt, "reason": "permission_denied"})
        else:
            try:
                os.kill(int(pid), signal.SIGTERM)
                terminated.append({**tgt, "signal": "SIGTERM"})
            except OSError:
                skipped.append({**tgt, "reason": "process_not_found"})

    if pending_pgids:
        deadline = time.monotonic() + eff_grace
        while pending_pgids:
            for pgid in list(pending_pgids.keys()):
                items = pending_pgids[pgid]
                if not any(_is_pgid_alive(pgid, int(it["pid"])) for it in items):
                    for it in items:
                        terminated.append({**it, "signal": "SIGTERM"})
                    del pending_pgids[pgid]
            if not pending_pgids:
                break
            rem = deadline - time.monotonic()
            if rem <= 0.0:
                break
            time.sleep(min(0.02, rem))

        if pending_pgids and hasattr(os, "killpg"):
            sigkill = getattr(signal, "SIGKILL", signal.SIGTERM)
            for pgid, items in list(pending_pgids.items()):
                if not any(_is_pgid_alive(pgid, int(it["pid"])) for it in items):
                    for it in items:
                        terminated.append({**it, "signal": "SIGTERM"})
                    continue
                try:
                    os.killpg(pgid, sigkill)
                except (ProcessLookupError, PermissionError):
                    pass
                for _ in range(10):
                    if not any(_is_pgid_alive(pgid, int(it["pid"])) for it in items):
                        break
                    time.sleep(0.01)
                for it in items:
                    escalated_sigkill.append({**it, "signal": "SIGKILL"})

    _post_board_notice_safe(
        primary,
        chain_id=clean_id,
        stream_id=None,
        visibility=visibility,
        event_label="cancelled",
        public_detail=clean_reason,
        kind="warning",
    )

    return {
        "ok": True,
        "chain_id": clean_id,
        "status": "cancelled",
        "reason": clean_reason,
        "terminated": terminated,
        "escalated_sigkill": escalated_sigkill,
        "skipped": skipped,
        "elapsed_ms": round((time.monotonic() - t0) * 1000.0, 2),
    }


def setup_chain_service(
    repo_root: Path | str,
    *,
    os_name: str | None = None,
    target_dir: Path | str | None = None,
    home_dir: Path | str | None = None,
    dry_run: bool = True,
    interval_seconds: int = 30,
    subprocess_runner: Callable[..., Any] | None = None,
    python_executable: str | None = None,
    epic_script: Path | str | None = None,
    cns_bin: str | None = None,
) -> dict[str, Any]:
    """Install (or dry-run preview) the opt-in ``$0`` ``chain`` OS sidecar service."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    dirs = _resolve_chain_dirs(primary)
    setup_warnings: list[str] = []

    if dirs["draft_chains"].is_dir() and not dirs["draft_chains"].is_symlink():
        for mfile in sorted(dirs["draft_chains"].glob("*.json")):
            if mfile.is_symlink() or not mfile.is_file():
                continue
            try:
                raw = json.loads(_read_bytes_nofollow(mfile, boundary_root=primary, label="draft_manifest").decode("utf-8"))
                if isinstance(raw, dict) and str(raw.get("mode") or "").lower() == "chats":
                    setup_warnings.append(
                        f"Manifest '{raw.get('chain_id') or mfile.stem}' uses mode='chats'; "
                        "inside launchd/systemd OS sidecars without IDE loopback env vars it will fall back to notify_only."
                    )
            except (ChainSecurityError, UnicodeDecodeError, json.JSONDecodeError):
                continue

    res = cns_service.install_services(
        primary,
        os_name=os_name,
        services=("chain",),
        target_dir=target_dir,
        home_dir=home_dir,
        dry_run=dry_run,
        interval_seconds=interval_seconds,
        subprocess_runner=subprocess_runner,
        python_executable=python_executable,
        epic_script=epic_script,
        cns_bin=cns_bin,
    )
    combined_warnings = [*setup_warnings, *(res.get("warnings") or [])]
    res["warnings"] = combined_warnings
    return res


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cns_chain", description="SwarmCNS chain trampoline entrypoint")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("_run-stream", help="internal pure-stdlib stream trampoline")
    p_run.add_argument("--repo", type=Path, required=True)
    p_run.add_argument("--chain", required=True)
    p_run.add_argument("--stream", required=True)
    p_run.add_argument("--run-id", required=True)

    ns = parser.parse_args(list(argv) if argv is not None else None)
    if ns.cmd == "_run-stream":
        rec = run_stream_trampoline(
            ns.repo,
            chain_id=ns.chain,
            stream_id=ns.stream,
            run_id=ns.run_id,
        )
        return int(rec.get("exit_code", 0))
    return 2


if __name__ == "__main__":  # pragma: no cover
    _fw_dir = str(Path(__file__).resolve().parent)
    if _fw_dir not in sys.path:
        sys.path.insert(0, _fw_dir)
    raise SystemExit(main())


__all__ = [
    "ADAPTER_ALIASES",
    "BACKGROUND_ADAPTER_ARGVS",
    "CHAIN_ID_RE",
    "CHAIN_LAUNCH_DECISIONS",
    "CHAIN_UPSTREAM_STATES",
    "ChainApprovalError",
    "ChainError",
    "ChainExecutionError",
    "ChainSecurityError",
    "ChainValidationError",
    "VALID_ADAPTERS",
    "VALID_CHAIN_MODES",
    "VALID_VISIBILITIES",
    "VALID_WORKTREE_MODES",
    "approve_chain",
    "build_chain_runner_env",
    "build_reporting_protocol_footer",
    "build_safe_lookup_path",
    "cancel_chain",
    "canonical_manifest_bytes",
    "chain_lock",
    "collect_active_chain_pgids",
    "evaluate_chain_launch_gate",
    "get_chain_status",
    "is_adapter_allowed_for_mode",
    "is_forbidden_env_key",
    "main",
    "normalize_adapter_name",
    "plan_chain",
    "resolve_adapter_argv",
    "run_stream_trampoline",
    "scrub_forbidden_env",
    "setup_chain_service",
    "start_chain",
    "tick_chain",
    "validate_and_normalize_manifest",
    "validate_chain_argv",
    "watch_chain",
]
