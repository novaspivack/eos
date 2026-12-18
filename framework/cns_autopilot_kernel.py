"""Layer-1 Immutable Autopilot Safety Kernel, Budget Pacing, Results Ledger,
Startup Context Decoupling, and Out-of-Process Middleware SPI for EOS (v1.7.0).

Pure Python 3.9+ stdlib (+ optional PyYAML fallback) + sibling EOS safety
modules (``_atomic``, ``cns_security``). Zero LLM SDKs, zero network runtime
dependencies, zero dynamic ``importlib`` / ``spec_from_file_location`` loading,
zero ``shell=True``, zero ``framework/ -> modules/`` imports, and zero nested
``epic_lock`` / ``board_lock`` acquisitions.

Provides:
  1. Pure formalizable finite decision gates (Lean 4 ``decide`` ready):
     - ``evaluate_autopilot_capability_gate``
     - ``evaluate_budget_pacing_gate``
     - ``classify_spend_band``
     - ``evaluate_autopilot_dispatch_gate``
  2. Declarative capability profiles (``basic``, ``engineer``, plus safe custom
     profiles from ``~/.eos/autopilot_profiles/<name>.yaml`` or
     ``.eos-local/autopilot_profiles/<name>.yaml``) monotonically clamped by
     ``master_policy.yaml``, ``protected_paths``, ``holdout.paths``, and
     immutable ``HUMAN_ONLY_CAPABILITIES``.
  3. Symmetric Positive + Negative ``ResultsLedger`` persisted atomically at
     ``0o600`` to ``.eos-local/results_ledger.json`` with bounded FIFO eviction,
     secret scrubbing, count-only diffstats, and dedicated ``results_ledger_lock``.
  4. ``StartupContextMiddleware`` decoupling short-term active card/epic state
     from bounded, ``<untrusted_*>``-fenced, ``exclude_private``-filtered
     long-term ``ResultsLedger`` & recall hints.
  5. Out-of-process Composable Middleware Open Plugin SPI (``MiddlewareChain``)
     with non-removable Layer-1 safety bookends (``Layer1CapabilityBookend``,
     ``Layer1BudgetBookend``, ``Layer1SecretScrubBookend``) executed before and
     after external stdio JSON-RPC plugins declared strictly in gitignored
     ``~/.eos/local_policy.json`` or ``.eos-local/policy.json``.
"""

from __future__ import annotations

import copy
import ctypes
import errno
import hashlib
import json
import math
import os
import re
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterator, Mapping, Sequence

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - optional PyYAML fallback
    yaml = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json, atomic_write_text
except ImportError:  # pragma: no cover - package-relative or no-yaml fallback
    try:
        from ._atomic import atomic_write_json, atomic_write_text
    except ImportError:  # pragma: no cover
        atomic_write_json = None  # type: ignore[assignment]
        atomic_write_text = None  # type: ignore[assignment]

try:
    import cns_security  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative or pure-stdlib fallback
    try:
        from . import cns_security  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover - pure-stdlib fallback when PyYAML is absent
        cns_security = None  # type: ignore[assignment]

try:
    import cns_privacy  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative or pure-stdlib fallback
    try:
        from . import cns_privacy  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover - pure-stdlib fallback when PyYAML is absent
        cns_privacy = None  # type: ignore[assignment]

try:
    import cns_secret_patterns  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback (stdlib-only module)
    from . import cns_secret_patterns  # type: ignore[no-redef]


# ---------------------------------------------------------------------------
# Exceptions & Immutable Constants
# ---------------------------------------------------------------------------


class AutopilotKernelError(RuntimeError):
    """Base error for EOS Autopilot Layer-1 safety kernel operations."""


class AutopilotPolicyError(ValueError, AutopilotKernelError):
    """Raised when capability profile, path, permission, or policy checks fail."""


class AutopilotLedgerError(AutopilotKernelError):
    """Raised when ResultsLedger storage, lock, or integrity validation fails."""


class AutopilotSpiError(AutopilotKernelError):
    """Raised when SPI plugin configuration or execution fails."""


HUMAN_ONLY_CAPABILITIES: frozenset[str] = frozenset(
    {
        "git_push",
        "force_push",
        "delete_branch",
        "edit_master_policy",
        "bypass_verify",
        "modify_protected_paths",
        "modify_holdout_paths",
        "disable_layer1_bookends",
        "admit_external_skill",
        "edit_trusted_skill_catalogs",
        "decide_skill_waiver_human",
    }
)

VALID_SPEND_BANDS: tuple[str, ...] = ("green", "amber", "orange", "red")

BUDGET_PACING_ACTIONS: tuple[str, ...] = (
    "allow_full",
    "downshift_worker",
    "freeze_new_launches",
    "hard_halt",
)

AUTOPILOT_CAPABILITY_GATE_DECISIONS: tuple[str, ...] = (
    "allow_capability",
    "deny_invalid_profile",
    "deny_human_only_capability",
    "deny_protected_or_holdout_path",
    "deny_master_policy",
    "deny_explicit_denylist",
    "deny_not_in_allowlist",
)

AUTOPILOT_DISPATCH_GATE_DECISIONS: tuple[str, ...] = (
    "allow_dispatch",
    "deny_module_disabled",
    "deny_kill_switch_active",
    "deny_board_paused",
    "deny_budget_blocked",
    "deny_missing_worktree_isolation",
    "deny_concurrency_cap",
    "deny_card_not_ready_or_claimed",
    "deny_profile_disallows_card",
)
AUTOPILOT_DISPATCH_QUARANTINE_DECISIONS: tuple[str, ...] = AUTOPILOT_DISPATCH_GATE_DECISIONS + ("deny_quarantined",)

LIFECYCLE_HOOKS: tuple[str, ...] = (
    "on_wakeup",
    "before_tool",
    "after_tool",
    "on_obstacle",
    "on_finish",
)

LAYER1_BOOKEND_NAMES: tuple[str, ...] = (
    "Layer1SecretScrubBookend",
    "Layer1BudgetBookend",
    "Layer1CapabilityBookend",
)

FORBIDDEN_CREDENTIAL_ENVS: frozenset[str] = frozenset(
    {
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "SSH_AUTH_SOCK",
        "SSH_AGENT_PID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_ACCESS_KEY_ID",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GIT_ASKPASS",
        "SSH_ASKPASS",
        "NPM_TOKEN",
        "PYPI_API_TOKEN",
    }
)

_FORBIDDEN_ENV_SUFFIXES: tuple[str, ...] = (
    "_TOKEN",
    "_SECRET",
    "_API_KEY",
    "_PASSWORD",
    "_PRIVATE_KEY",
)

DEFAULT_CAPABILITY_PROFILE = "basic"
DEFAULT_MAX_LEDGER_ENTRIES = 200
MAX_LEDGER_ENTRIES_CAP = 2000
DEFAULT_SPI_TIMEOUT_SECONDS = 5.0
MAX_SPI_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_SPI_PAYLOAD_BYTES = 262_144  # 256 KiB
MAX_SPI_PAYLOAD_BYTES_CAP = 2_097_152  # 2 MiB
MINIMAL_SAFE_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

DEFAULT_RUN_RESERVATION_USD = 0.50
DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR = 12
DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR = 90
DEFAULT_MAX_CARD_FILES = 25
DEFAULT_MAX_CARD_LOC = 1500
DEFAULT_MAX_VERIFIER_ROUNDS = 2
DEFAULT_MAX_SELF_HEAL_RETRIES = 2
DEFAULT_MAX_TOTAL_SELF_HEAL_RETRIES_PER_EPIC_24H = 10
DEFAULT_RESERVATION_TTL_SECONDS = 3600.0
DEFAULT_MAX_CONSULT_WAIT_SECONDS = 0.0
MAX_CONSULT_WAIT_SECONDS = 60.0
DEFAULT_AUTOPILOT_MAX_CONSULT_ROUNDS = 1
MAX_AUTOPILOT_CONSULT_ROUNDS = 2
MAX_PERSONA_GUIDANCE_CHARS = 600
VERIFIER_PERSONA_ROLES: frozenset[str] = frozenset({"auditor", "verifier", "critic"})

JOURNAL_PHASES: tuple[str, ...] = (
    "CLAIMED",
    "RUNNING",
    "VERIFYING_LOCAL",
    "CROSS_MODEL_AUDITING",
    "PR_OPENED",
    "DONE",
    "REWOUND_TODO",
    "HELD",
)
JOURNAL_ACTIVE_PHASES: frozenset[str] = frozenset(
    {"CLAIMED", "RUNNING", "VERIFYING_LOCAL", "CROSS_MODEL_AUDITING"}
)
JOURNAL_TERMINAL_PHASES: frozenset[str] = frozenset(
    {"PR_OPENED", "DONE", "REWOUND_TODO", "HELD"}
)

_PROFILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_CAPABILITY_TOKEN_RE = re.compile(r"^[a-z][a-z0-9_:-]{0,63}$")
_ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_OUTCOME_WIN = frozenset({"win", "success", "passed", "pass", "done"})
_OUTCOME_LOSS = frozenset({"loss", "fail", "failed", "rewind", "error", "timeout", "halted"})

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"), "[REDACTED_PEM_HEADER]"),
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/-]{10,}"), r"\1[REDACTED]"),
    (
        re.compile(r"(?i)(\b(?:api_key|apikey|token|secret|password|passwd|auth_token)\s*[=:]\s*)([^\s\"',;}{]+)"),
        r"\1[REDACTED]",
    ),
)

_HOST_HOME_PATH_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/)")

_FORBIDDEN_SPI_ARGV_TOKENS: frozenset[str] = frozenset(
    {
        "git_push",
        "force_push",
        "--no-verify",
        "--force",
        "--dangerously-skip-permissions",
        "--dangerously-bypass-approvals-and-sandbox",
    }
)

_FORBIDDEN_PATCH_KEYS: frozenset[str] = frozenset(
    {
        "profile",
        "profile_valid",
        "master_policy",
        "master_policy_allows",
        "protected_paths",
        "holdout_paths",
        "human_only_capabilities",
        "disable_layer1_bookends",
        "spend_band",
        "is_kill_switch_active",
        "kill_switch_active",
        "hard_cap_breached",
        "budget_action",
        "allow_spi_plugins",
        "command",
        "capability",
        "target_paths",
    }
)

FORBIDDEN_HUMAN_ONLY_FLAGS: frozenset[str] = frozenset(
    {
        "--no-verify",
        "--dangerously-skip-permissions",
        "--dangerously-bypass-approvals-and-sandbox",
        "--accept-remote-card",
        "--opt-out-sandbox",
        "--allow-unsandboxed",
        "--ack-host-risk",
        "--allow-unverified-repo",
        "--disable-layer1-bookends",
        "--bypass-verify",
        "--no-gpg-sign",
    }
)

_FORBIDDEN_EXECUTABLES: frozenset[str] = frozenset({"sudo", "su", "doas"})
_FORBIDDEN_SHELL_WRAPPERS: frozenset[str] = frozenset(
    {"sh", "bash", "zsh", "dash", "ksh", "fish", "cmd", "cmd.exe", "powershell", "pwsh"}
)
_GIT_PUSH_RE = re.compile(
    r"(?:/[^\s/]+/)*\bgit(?:\s+(?:-[Cc]\s+\S+|--(?:git-dir|work-tree)(?:=|\s+)\S+|-[A-Za-z0-9]+))*\s+push\b",
    re.IGNORECASE,
)
_PUSH_FORCE_RE = re.compile(r"\bpush\b[^\n]*(?:--force(?:-with-lease)?\b|-f\b)", re.IGNORECASE)
_RM_RF_RE = re.compile(
    r"(?:/[^\s/]+/)*\brm\s+(?:-[A-Za-z]*r[A-Za-z]*f[A-Za-z]*|-[A-Za-z]*f[A-Za-z]*r[A-Za-z]*|"
    r"-r\s+-f|-f\s+-r|--recursive\s+--force|--force\s+--recursive)\b",
    re.IGNORECASE,
)
_RESET_HARD_RE = re.compile(r"\breset\s+--hard\b", re.IGNORECASE)
_BRANCH_DELETE_RE = re.compile(r"\bbranch\s+-D\b")

BUILTIN_CAPABILITY_PROFILES: dict[str, dict[str, Any]] = {
    "basic": {
        "description": "Conservative local Autopilot profile: read, test, edit owned paths, commit worktree.",
        "allow": [
            "read_repo",
            "run_tests",
            "edit_owned_paths",
            "commit_worktree",
            "record_verify_receipt",
        ],
        "deny": [
            "spawn_worktree",
            "rewind_worktree",
            "invoke_local_runner",
            "post_board_message",
            "update_card_status",
            *sorted(HUMAN_ONLY_CAPABILITIES),
        ],
        "max_workers": 1,
        "require_worktree_isolation": True,
        "allow_spi_plugins": True,
    },
    "engineer": {
        "description": "Standard Autopilot engineer profile: isolated worktrees, local runners, tests, rewind, board status.",
        "allow": [
            "read_repo",
            "run_tests",
            "run_linter",
            "edit_owned_paths",
            "spawn_worktree",
            "commit_worktree",
            "rewind_worktree",
            "record_verify_receipt",
            "update_card_status",
            "post_board_message",
            "invoke_local_runner",
        ],
        "deny": sorted(HUMAN_ONLY_CAPABILITIES),
        "max_workers": 2,
        "require_worktree_isolation": True,
        "allow_spi_plugins": True,
    },
}


# ---------------------------------------------------------------------------
# Internal Helpers (Time, Atomic I/O, Symlink & YAML Fallbacks)
# ---------------------------------------------------------------------------


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _has_control_chars(value: str, *, allow_whitespace_controls: bool = False) -> bool:
    for ch in value:
        code = ord(ch)
        if allow_whitespace_controls and ch in ("\n", "\t"):
            continue
        if code < 32 or (0x7F <= code <= 0x9F):
            return True
    return False


def _raw_global_eos_dir() -> Path:
    env_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    if env_home:
        return Path(env_home).expanduser()
    cand_new = Path.home() / ".cns"
    if cand_new.exists() or cand_new.is_symlink():
        return cand_new
    cand_old = Path.home() / ".eos"
    if cand_old.exists() or cand_old.is_symlink():
        return cand_old
    return cand_new


def _repo_local_dir(repo_root: Path | str) -> Path:
    try:
        import cns_config as _eos_cfg  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_config as _eos_cfg  # type: ignore[no-redef]
    return _eos_cfg.resolve_repo_state_dir(repo_root, ".cns-local", ".eos-local")


def _ensure_safe_global_eos_dir(*, create: bool = False) -> Path:
    raw = _raw_global_eos_dir()
    if os.path.islink(str(raw)) or raw.is_symlink():
        raise AutopilotPolicyError(f"Refusing symlinked global EOS directory: {raw}")
    if raw.exists():
        if not raw.is_dir():
            raise AutopilotPolicyError(f"Global EOS path is not a directory: {raw}")
    elif create:
        raw.mkdir(parents=True, exist_ok=True)
    return raw.resolve() if raw.exists() else raw


def _global_eos_dir() -> Path:
    return _ensure_safe_global_eos_dir(create=False)


def _assert_no_symlinked_eos_ancestors(raw_path: Path, *, boundary_root: Path | None = None, label: str = "path") -> None:
    """Reject symlinks on ``raw_path`` and any EOS-managed or bounded ancestors before ``.resolve()``."""
    cur = raw_path
    cns_names = {".cns", ".cns-local", ".cns-board", ".eos", ".eos-local", ".eos-board", "autopilot_profiles"}
    for _ in range(32):
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise AutopilotPolicyError(f"Refusing symlinked {label} path: {cur}")
        except OSError as exc:
            raise AutopilotPolicyError(f"Failed to stat {label} path {cur}: {exc}") from exc
        if boundary_root is not None and cur == boundary_root:
            break
        parent = cur.parent
        if parent == cur:
            break
        # Stop walking upwards once we leave EOS-managed path segments unless bounded by repo_root.
        if boundary_root is None and cur != raw_path and cur.name not in cns_names and parent.name not in cns_names:
            break
        cur = parent


def validate_command_argv_safety(
    argv: Sequence[str],
    *,
    prompt_arg_indices: Sequence[int] = (),
) -> tuple[bool, tuple[str, ...], str]:
    """Validate structured command argv against privilege escalation, human-only flags, and destructive ops."""
    if not isinstance(argv, (list, tuple)) or isinstance(argv, (str, bytes)) or not argv:
        return False, (), "Runner argv must be a non-empty list or tuple of strings"

    prompt_indices = {int(i) for i in (prompt_arg_indices or ()) if not isinstance(i, bool) and int(i) > 0}
    parts: list[str] = []
    for idx, raw_tok in enumerate(argv):
        if not isinstance(raw_tok, str):
            return False, (), f"Runner argv[{idx}] must be a string"
        allow_ws = idx in prompt_indices
        if "\x00" in raw_tok or _has_control_chars(raw_tok, allow_whitespace_controls=allow_ws):
            return False, (), f"Runner argv[{idx}] contains forbidden control characters"
        if not raw_tok:
            return False, (), f"Runner argv[{idx}] must not be empty"
        parts.append(raw_tok)

    exe_name = Path(parts[0]).name.lower()
    exe_base = exe_name[:-4] if exe_name.endswith(".exe") else exe_name
    if exe_name in _FORBIDDEN_EXECUTABLES or exe_base in _FORBIDDEN_EXECUTABLES:
        return False, (), f"Forbidden privilege-escalation executable {parts[0]!r}"
    if exe_name in _FORBIDDEN_SHELL_WRAPPERS or exe_base in _FORBIDDEN_SHELL_WRAPPERS:
        return False, (), f"Forbidden shell wrapper executable {parts[0]!r}"

    non_prompt_parts: list[str] = []
    non_prompt_low: list[str] = []
    for idx, tok in enumerate(parts):
        low = tok.lower()
        if idx in prompt_indices:
            if low.strip() in FORBIDDEN_HUMAN_ONLY_FLAGS:
                return False, (), f"Forbidden human-only escape flag in runner argv: {tok!r}"
            continue
        non_prompt_parts.append(tok)
        non_prompt_low.append(low)
        if low in FORBIDDEN_HUMAN_ONLY_FLAGS or any(low.startswith(f + "=") for f in FORBIDDEN_HUMAN_ONLY_FLAGS):
            return False, (), f"Forbidden human-only escape flag in runner argv: {tok!r}"
        if _GIT_PUSH_RE.search(tok):
            return False, (), "Forbidden autonomous `git push` in runner argv"
        if _PUSH_FORCE_RE.search(tok):
            return False, (), "Forbidden `push --force` in runner argv"
        if _RM_RF_RE.search(tok):
            return False, (), "Forbidden `rm -rf` in runner argv"
        if _RESET_HARD_RE.search(tok):
            return False, (), "Forbidden `reset --hard` in runner argv"
        if _BRANCH_DELETE_RE.search(tok):
            return False, (), "Forbidden `branch -D` in runner argv"
        for flag in FORBIDDEN_HUMAN_ONLY_FLAGS:
            if flag in low:
                return False, (), f"Forbidden flag {flag!r} embedded in runner argv"

    # Multi-token structural checks across non-prompt argv elements (handles full paths & option flags)
    for i, low in enumerate(non_prompt_low):
        tok_base = Path(low).name
        if tok_base in ("git", "git.exe"):
            tail = non_prompt_low[i + 1 :]
            raw_tail = non_prompt_parts[i + 1 :]
            if "push" in tail:
                return False, (), "Forbidden autonomous `git push` in runner argv"
            if "reset" in tail and "--hard" in tail:
                return False, (), "Forbidden autonomous `git reset --hard` in runner argv"
            if "branch" in tail and (
                "-D" in raw_tail
                or any(t.startswith("-") and not t.startswith("--") and "D" in t[1:] for t in raw_tail)
                or ("--delete" in tail and ("-f" in tail or "--force" in tail))
            ):
                return False, (), "Forbidden autonomous `git branch -D` in runner argv"
            if (
                "-n" in tail
                or "--no-verify" in tail
                or any(
                    t.startswith("-") and not t.startswith("--") and "n" in t[1:]
                    for t in tail
                    if any(sub in tail for sub in ("commit", "merge", "cherry-pick", "revert", "am"))
                )
            ):
                return False, (), "Forbidden `git` with `-n` / `--no-verify` in runner argv"

        if tok_base in ("rm", "rm.exe"):
            rm_flags = [t for t in non_prompt_low[i + 1 :] if t.startswith("-")]
            has_r = any(t == "--recursive" or (not t.startswith("--") and "r" in t[1:]) for t in rm_flags)
            has_f = any(t == "--force" or (not t.startswith("--") and "f" in t[1:]) for t in rm_flags)
            if has_r and has_f:
                return False, (), "Forbidden `rm -rf` in runner argv"

    if "push" in non_prompt_low and (
        "--force" in non_prompt_low or "--force-with-lease" in non_prompt_low or "-f" in non_prompt_low
    ):
        return False, (), "Forbidden `push --force` in runner argv"
    if "reset" in non_prompt_low and "--hard" in non_prompt_low:
        return False, (), "Forbidden `reset --hard` in runner argv"

    return True, tuple(parts), ""


def _safe_yaml_load(raw_text: str, *, source_label: str = "yaml") -> Any:
    """Parse YAML via PyYAML ``safe_load`` if installed, falling back to JSON."""
    if not raw_text.strip():
        return {}
    if yaml is not None:
        try:
            return yaml.safe_load(raw_text)
        except Exception as exc:
            raise AutopilotPolicyError(f"Invalid YAML in {source_label}: {exc}") from exc
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise AutopilotPolicyError(
            f"PyYAML is not installed and {source_label} is not valid JSON: {exc}"
        ) from exc


def _atomic_write_json_0600(path: Path, data: Any) -> Path:
    if atomic_write_json is not None:
        return atomic_write_json(path, data, indent=2, ensure_ascii=False, mode=0o600)
    target = Path(path)
    directory = target.parent if str(target.parent) else Path(".")
    directory.mkdir(parents=True, exist_ok=True)
    fd, raw_temp = tempfile.mkstemp(prefix=".eos-kernel.", suffix=".tmp", dir=str(directory))
    temp_path = Path(raw_temp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, target)
        return target
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def _atomic_write_text_0600(path: Path, text: str) -> Path:
    if atomic_write_text is not None:
        return atomic_write_text(path, text, encoding="utf-8", mode=0o600)
    target = Path(path)
    directory = target.parent if str(target.parent) else Path(".")
    directory.mkdir(parents=True, exist_ok=True)
    fd, raw_temp = tempfile.mkstemp(prefix=".eos-kernel.", suffix=".tmp", dir=str(directory))
    temp_path = Path(raw_temp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, target)
        return target
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def _assert_safe_boundary_file(
    candidate: Path,
    *,
    boundary_root: Path,
    label: str,
    strict_permissions: bool = False,
) -> Path:
    """Validate that ``candidate`` and its ancestors inside ``boundary_root`` are non-symlinks and contained."""
    try:
        real_boundary = Path(os.path.realpath(str(boundary_root)))
    except OSError as exc:
        raise AutopilotPolicyError(f"Failed to resolve boundary root for {label}: {exc}") from exc

    if os.path.islink(str(boundary_root)) or boundary_root.is_symlink():
        raise AutopilotPolicyError(f"Refusing symlinked boundary directory for {label}: {boundary_root}")

    cur = candidate
    for _ in range(64):
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise AutopilotPolicyError(f"Refusing symlinked {label} path: {cur}")
        except OSError as exc:
            raise AutopilotPolicyError(f"Failed to stat {label} path {cur}: {exc}") from exc
        if cur == boundary_root:
            break
        try:
            real_cur = Path(os.path.realpath(str(cur)))
        except OSError as exc:
            raise AutopilotPolicyError(f"Failed to resolve {label} path {cur}: {exc}") from exc
        if not (real_cur == real_boundary or real_cur.is_relative_to(real_boundary)):
            raise AutopilotPolicyError(f"Refusing {label} path escaping boundary: {candidate}")
        parent = cur.parent
        if parent == cur:
            break
        cur = parent

    real_cand = Path(os.path.realpath(str(candidate)))
    if not (real_cand == real_boundary or real_cand.is_relative_to(real_boundary)):
        raise AutopilotPolicyError(f"Refusing {label} path escaping boundary: {candidate}")

    if strict_permissions and candidate.exists() and os.name != "nt":
        mode_bits = stat.S_IMODE(candidate.stat().st_mode)
        if mode_bits & 0o077:
            raise AutopilotPolicyError(
                f"Unsafe permissions 0o{mode_bits:03o} on {label} ({candidate}); expected 0o600"
            )
    return real_cand


_FALLBACK_PROTECTED_PATHS: tuple[str, ...] = (
    "cns/**",
    "eos/**",
    ".cns-local/**",
    ".cns-board/**",
    ".eos-local/**",
    ".eos-board/**",
    ".github/**",
    ".git/**",
    ".gitmodules",
    ".gitattributes",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".cursorrules",
    ".windsurfrules",
    ".clinerules",
    ".cursor/**",
    ".vscode/**",
    ".devcontainer/**",
    ".devcontainer.json",
    ".mcp.json",
    ".gemini/**",
    ".claude/**",
    ".codex/**",
    ".env",
    ".env.*",
    "lakefile.lean",
    "lakefile.toml",
)
_FALLBACK_OSC_RE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
_FALLBACK_CSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x9b[0-?]*[ -/]*[@-~]")
_FALLBACK_CTRL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_FALLBACK_BIDI_RE = re.compile(
    r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ufe00-\ufe0f\U000e0000-\U000e007f\U000e0100-\U000e01ef]"
)
_FALLBACK_CLOSE_RE = re.compile(r"<\s*/\s*(untrusted_|cns_snapshot_data\b)", re.IGNORECASE)


def _sanitize_untrusted(text: str | None) -> str:
    if cns_security is not None:
        return cns_security.sanitize_untrusted_text(text)
    if text is None:
        return ""
    s = str(text)
    if not s:
        return ""
    s = _FALLBACK_OSC_RE.sub("", s)
    s = _FALLBACK_CSI_RE.sub("", s)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = _FALLBACK_CTRL_RE.sub("", s)
    s = _FALLBACK_BIDI_RE.sub("", s)
    return _FALLBACK_CLOSE_RE.sub(r"<\/\1", s)


def _fence_untrusted_text(
    text: str | None,
    *,
    kind: str,
    author: str,
    trust_tier: str,
) -> str:
    if cns_security is not None:
        return cns_security.fence_untrusted(text, kind=kind, author=author, trust_tier=trust_tier)
    sanitized = _sanitize_untrusted(text)
    if trust_tier == "local_self":
        return sanitized
    safe_kind = re.sub(r"[^a-zA-Z0-9_]", "_", str(kind or "peer_content")).strip("_") or "peer_content"
    safe_author = " ".join(_sanitize_untrusted(author).replace('"', "'").replace("<", "").replace(">", "").split())
    safe_tier = trust_tier if trust_tier in ("verified_peer", "unverified_peer") else "unverified_peer"
    return f'<untrusted_{safe_kind} author="{safe_author}" trust_tier="{safe_tier}">\n{sanitized}\n</untrusted_{safe_kind}>'


def _default_protected_paths() -> tuple[str, ...]:
    base = cns_security.DEFAULT_PROTECTED_PATHS if cns_security is not None else _FALLBACK_PROTECTED_PATHS
    extra = ("master_policy.yaml", "**/master_policy.yaml")
    return tuple(base) + tuple(p for p in extra if p not in base)


def _matches_pattern_fallback(path_str: str, pattern: str) -> bool:
    import fnmatch

    np = _normalize_target_path(path_str).lower()
    npat = _normalize_target_path(pattern).lower()
    if not np or not npat:
        return False
    if npat.endswith("/**"):
        prefix = npat[:-3]
        if prefix and (np == prefix or np.startswith(prefix + "/")):
            return True
    if fnmatch.fnmatchcase(np, npat):
        return True
    try:
        return PurePosixPath(np).match(npat)
    except ValueError:
        return False


def _matches_protected_path(path_str: str, pattern: str) -> bool:
    if cns_security is not None:
        return cns_security._matches_protected_pattern(path_str, pattern, case_insensitive=True)
    return _matches_pattern_fallback(path_str, pattern)


def _get_holdout_paths(repo_config: dict[str, Any] | None) -> tuple[str, ...]:
    if cns_security is not None:
        return cns_security.get_holdout_paths(repo_config)
    if not isinstance(repo_config, dict):
        return ()
    raw = repo_config.get("holdout")
    if not isinstance(raw, dict):
        return ()
    raw_paths = raw.get("paths") or ()
    return tuple(_normalize_target_path(str(p)) for p in raw_paths if str(p or "").strip())


def _matches_holdout_paths(path_str: str, holdouts: Sequence[str]) -> bool:
    if cns_security is not None:
        return cns_security.matches_holdout_path(path_str, list(holdouts), case_insensitive=True)
    norm_p = _normalize_target_path(path_str)
    for pat in holdouts:
        npat = _normalize_target_path(pat)
        if not npat:
            continue
        if not any(c in "*?[" for c in npat):
            if norm_p.lower() == npat.lower() or norm_p.lower().startswith(npat.lower() + "/"):
                return True
        if _matches_pattern_fallback(norm_p, npat):
            return True
    return False


def scrub_secrets(text: str | None) -> str:
    """Sanitize untrusted/ANSI/BiDi sequences and redact common secret & host-path leaks."""
    if text is None:
        return ""
    s = _sanitize_untrusted(str(text))
    for pat, repl in _SECRET_PATTERNS:
        s = pat.sub(repl, s)
    s, _ = cns_secret_patterns.redact_secret_tokens(s)
    s = _HOST_HOME_PATH_RE.sub("[HOME]/", s)
    return s


def scrub_obj_secrets(obj: Any) -> Any:
    """Recursively sanitize strings inside JSON-like structures without mutating the input."""
    if isinstance(obj, str):
        return scrub_secrets(obj)
    if isinstance(obj, list):
        return [scrub_obj_secrets(item) for item in obj]
    if isinstance(obj, tuple):
        return [scrub_obj_secrets(item) for item in obj]
    if isinstance(obj, dict):
        return {scrub_secrets(str(k)): scrub_obj_secrets(v) for k, v in obj.items()}
    return obj


# ---------------------------------------------------------------------------
# 1. Pure Formalizable Decision Matrices (Lean 4 `decide` Ready)
# ---------------------------------------------------------------------------


def evaluate_autopilot_capability_gate(
    profile_valid: bool,
    in_allowlist: bool,
    in_denylist: bool,
    master_policy_allows: bool,
    touches_protected_or_holdout: bool,
    requires_human_only: bool,
) -> tuple[bool, str]:
    """Pure 64-state finite gate for Autopilot capability authorization (default-deny).

    Returns ``(True, "allow_capability")`` ONLY when all safety conditions hold:
      ``profile_valid and in_allowlist and not in_denylist and master_policy_allows
        and not touches_protected_or_holdout and not requires_human_only``.
    """
    if not bool(profile_valid):
        return False, "deny_invalid_profile"
    if bool(requires_human_only):
        return False, "deny_human_only_capability"
    if bool(touches_protected_or_holdout):
        return False, "deny_protected_or_holdout_path"
    if not bool(master_policy_allows):
        return False, "deny_master_policy"
    if bool(in_denylist):
        return False, "deny_explicit_denylist"
    if not bool(in_allowlist):
        return False, "deny_not_in_allowlist"
    return True, "allow_capability"


def evaluate_budget_pacing_gate(
    spend_band: str,
    is_new_launch: bool,
    is_kill_switch_active: bool,
    hard_cap_breached: bool,
) -> tuple[str, str]:
    """Pure finite budget-pacing gate across ``green|amber|orange|red`` bands.

    Returns ``(action, reason)`` where ``action`` is one of:
      ``"allow_full"``, ``"downshift_worker"``, ``"freeze_new_launches"``, ``"hard_halt"``.
    Unknown bands fail closed to ``("hard_halt", "unknown_spend_band")``.
    """
    if bool(is_kill_switch_active):
        return "hard_halt", "kill_switch_active"
    if bool(hard_cap_breached):
        return "hard_halt", "hard_cap_breached"

    norm_band = str(spend_band or "").strip().lower()
    if norm_band == "red":
        return "hard_halt", "spend_band_red"
    if norm_band not in VALID_SPEND_BANDS:
        return "hard_halt", "unknown_spend_band"
    if norm_band == "orange":
        if bool(is_new_launch):
            return "freeze_new_launches", "spend_band_orange_freeze_new"
        return "downshift_worker", "spend_band_orange_downshift"
    if norm_band == "amber":
        return "downshift_worker", "spend_band_amber_downshift"
    return "allow_full", "spend_band_green"


def classify_spend_band(
    spent_usd: float,
    cap_usd: float,
    *,
    amber_pct: float = 0.60,
    orange_pct: float = 0.80,
    red_pct: float = 0.95,
) -> str:
    """Classify spend ratio deterministically into ``green``, ``amber``, ``orange``, or ``red``.

    Fail-closed rules:
      - Non-finite ``spent_usd`` or NaN ``cap_usd`` -> ``"red"``.
      - ``cap_usd <= 0`` -> ``"red"`` if ``spent_usd > 0`` else ``"green"``.
      - ``ratio >= red_pct`` (or ``>= 1.0``) -> ``"red"``; ``>= orange_pct`` -> ``"orange"``;
        ``>= amber_pct`` -> ``"amber"``; otherwise ``"green"``.
    """
    try:
        spent = float(spent_usd)
        cap = float(cap_usd)
        amber = float(amber_pct)
        orange = float(orange_pct)
        red = float(red_pct)
    except (TypeError, ValueError):
        return "red"

    if not math.isfinite(spent) or math.isnan(cap):
        return "red"
    if not (math.isfinite(amber) and math.isfinite(orange) and math.isfinite(red)):
        return "red"
    if cap <= 0.0:
        return "red" if spent > 0.0 else "green"

    ratio = max(0.0, spent) / cap
    if ratio >= red or ratio >= 1.0:
        return "red"
    if ratio >= orange:
        return "orange"
    if ratio >= amber:
        return "amber"
    return "green"


def _import_eos_intake() -> Any:
    try:
        import cns_intake as _mod  # type: ignore[import-not-found]
        return _mod
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_intake as _mod  # type: ignore[no-redef]
        return _mod


def _read_epic_frontmatter_safe(epic_root: Path | None) -> dict[str, Any]:
    if epic_root is None:
        return {}
    epic_md = None
    for meta_name in ("_cns", "_eos"):
        cand = epic_root / meta_name / "EPIC.md"
        if cand.is_symlink():
            return {}
        if cand.is_file():
            epic_md = cand
            break
    if epic_md is None or yaml is None:
        return {}
    try:
        raw = epic_md.read_text(encoding="utf-8", errors="replace")
        if not raw.startswith("---"):
            return {}
        parts = raw.split("---", 2)
        if len(parts) < 3:
            return {}
        parsed = yaml.safe_load(parts[1])
        return dict(parsed) if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def check_card_inbox_quarantine(
    card_meta: Mapping[str, Any] | None,
    *,
    epic_root: Path | None = None,
    epic_meta: Mapping[str, Any] | None = None,
    repo_root: Path | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Evaluate ``cns_intake.evaluate_inbox_quarantine_gate`` for Autopilot coding workers.

    Returns ``(is_allowed, details)``. Coding workers are strictly denied whenever
    the card belongs to a ``triage_inbox`` stream, has ``auto_dispatch: false``
    (stream or card), is an ``INB-*`` / ``quarantine: true`` drop, or is an
    unpromoted ``untrusted_external`` card—even if ``auto_dispatch: true`` was
    injected into card frontmatter.
    """
    meta = dict(card_meta or {})
    ep_fm = dict(epic_meta) if epic_meta is not None else _read_epic_frontmatter_safe(epic_root)
    intake_mod = _import_eos_intake()

    cid = str(meta.get("id") or "").strip().upper()
    stage = str(meta.get("stage") or "").strip().upper()
    ep_kind = str(ep_fm.get("kind") or "").strip().lower()
    card_kind = str(meta.get("kind") or meta.get("stream_kind") or "").strip().lower()
    stream_id = str(meta.get("stream_id") or meta.get("stream") or "").strip().lower()

    is_triage_inbox = bool(
        ep_kind == "triage_inbox"
        or card_kind == "triage_inbox"
        or stream_id == "inbox"
        or cid.startswith("INB-")
        or stage == "INB"
        or meta.get("quarantine") is True
    )

    stream_auto_dispatch_false = False
    if epic_root is not None and repo_root is not None:
        try:
            ep_res = epic_root.resolve()
            inbox_dir = intake_mod.resolve_triage_inbox_epic_dir(repo_root).resolve()
            if ep_res == inbox_dir:
                is_triage_inbox = True
        except Exception:
            pass
        try:
            import cns_privacy as _eos_priv
            r_res = repo_root.resolve()
            ep_res = epic_root.resolve()
            for st in _eos_priv._load_all_configured_streams(r_res):
                if not isinstance(st, dict):
                    continue
                st_path = str(st.get("path") or "").strip()
                if not st_path:
                    continue
                try:
                    st_dir = (r_res / st_path).resolve()
                except OSError:
                    continue
                if st_dir == ep_res or ep_res.is_relative_to(st_dir):
                    skind = str(st.get("kind") or "").strip().lower()
                    sid = str(st.get("id") or "").strip().lower()
                    if skind == "triage_inbox" or sid == "inbox":
                        is_triage_inbox = True
                    if st.get("auto_dispatch") is False:
                        stream_auto_dispatch_false = True
        except Exception:
            pass

    if is_triage_inbox or stream_auto_dispatch_false or ep_fm.get("auto_dispatch") is False:
        auto_dispatch = False
    else:
        auto_dispatch = bool(meta.get("auto_dispatch", True))

    raw_tier = str(meta.get("trust_tier") or "").strip().lower()
    if is_triage_inbox or bool(meta.get("source_channel")):
        if raw_tier in intake_mod.VALID_INTAKE_TRUST_TIERS:
            trust_tier = raw_tier
        else:
            trust_tier = "untrusted_external"
    else:
        trust_tier = raw_tier or "local_self"

    human_promoted = bool(meta.get("human_promoted", False))
    decision = intake_mod.evaluate_inbox_quarantine_gate(
        is_triage_inbox=is_triage_inbox,
        auto_dispatch=auto_dispatch,
        trust_tier=trust_tier,
        human_promoted=human_promoted,
        actor="coding_worker",
    )
    return (
        decision == "allow_dispatch",
        {
            "decision": decision,
            "is_triage_inbox": is_triage_inbox,
            "auto_dispatch": auto_dispatch,
            "trust_tier": trust_tier,
            "human_promoted": human_promoted,
        },
    )


def evaluate_autopilot_dispatch_gate(
    module_enabled: bool,
    board_paused: bool,
    kill_switch_active: bool,
    budget_allows_launch: bool,
    card_ready_unclaimed: bool,
    worktree_isolated: bool,
    within_concurrency_cap: bool,
    profile_allows_card: bool,
    *,
    inbox_quarantine_clear: bool | None = None,
    is_triage_inbox: bool = False,
    card_auto_dispatch: bool = True,
    trust_tier: str = "local_self",
    human_promoted: bool = False,
    topology: str = "autopilot_reflex",
    actor: str = "autopilot",
    target_swarm_post_verify: bool = False,
    cyclic_loop_detected: bool = False,
    watcher_active: bool = True,
    target_has_active_swarm: bool = False,
    autopilot_supervises_target: bool = False,
) -> tuple[bool, str]:
    """Pure finite dispatch gate for Autopilot worker launch (Lean 4 ready).

    Returns ``(True, "allow_dispatch")`` ONLY when all 8 safety preconditions,
    the inbox quarantine gate, and ``cns_control_loops.evaluate_control_loop_authority_gate`` pass.
    """
    if not bool(module_enabled):
        return False, "deny_module_disabled"
    if bool(kill_switch_active):
        return False, "deny_kill_switch_active"
    if bool(board_paused):
        return False, "deny_board_paused"
    if not bool(budget_allows_launch):
        return False, "deny_budget_blocked"
    if not bool(worktree_isolated):
        return False, "deny_missing_worktree_isolation"
    if not bool(within_concurrency_cap):
        return False, "deny_concurrency_cap"
    if not bool(card_ready_unclaimed):
        return False, "deny_card_not_ready_or_claimed"
    if not bool(profile_allows_card):
        return False, "deny_profile_disallows_card"
    if inbox_quarantine_clear is False:
        return False, "deny_quarantined"
    intake_mod = _import_eos_intake()
    q_decision = intake_mod.evaluate_inbox_quarantine_gate(
        is_triage_inbox=bool(is_triage_inbox),
        auto_dispatch=bool(card_auto_dispatch),
        trust_tier=str(trust_tier or "untrusted_external").strip().lower(),
        human_promoted=bool(human_promoted),
        actor="coding_worker",
    )
    if q_decision != "allow_dispatch":
        return False, "deny_quarantined"
    try:
        import cns_control_loops as _cns_control_loops  # type: ignore[import-not-found]
    except ImportError:
        from . import cns_control_loops as _cns_control_loops  # type: ignore[no-redef]
    ctrl_dec = _cns_control_loops.evaluate_control_loop_authority_gate(
        topology=topology,
        actor=actor,
        item_quarantined=False,
        target_swarm_post_verify=bool(target_swarm_post_verify),
        cyclic_loop_detected=bool(cyclic_loop_detected),
        watcher_active=bool(watcher_active),
        target_has_active_swarm=bool(target_has_active_swarm),
        autopilot_supervises_target=bool(autopilot_supervises_target),
    )
    if ctrl_dec != "allow_dispatch":
        return False, f"deny_control_loop:{ctrl_dec}"
    return True, "allow_dispatch"


# ---------------------------------------------------------------------------
# 2. Declarative Capability Profiles & Monotonic Clamping
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapabilityProfile:
    """Immutable clamped capability profile for Autopilot execution."""

    name: str
    allow: frozenset[str]
    deny: frozenset[str]
    max_workers: int = 1
    require_worktree_isolation: bool = True
    allow_spi_plugins: bool = True
    source: str = "builtin"
    valid: bool = True
    enabled: bool = True
    description: str = ""
    clamp_notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "allow": sorted(self.allow),
            "deny": sorted(self.deny),
            "max_workers": self.max_workers,
            "require_worktree_isolation": self.require_worktree_isolation,
            "allow_spi_plugins": self.allow_spi_plugins,
            "source": self.source,
            "valid": self.valid,
            "enabled": self.enabled,
            "description": self.description,
            "clamp_notes": list(self.clamp_notes),
        }


def validate_profile_name(name: str) -> str:
    """Validate an Autopilot capability profile name against traversal and control chars."""
    clean = str(name or "").strip()
    if not clean:
        raise AutopilotPolicyError("Capability profile name must not be empty")
    if "\x00" in clean or "/" in clean or "\\" in clean or ".." in clean or _has_control_chars(clean):
        raise AutopilotPolicyError(f"Unsafe capability profile name {name!r}")
    if not _PROFILE_NAME_RE.fullmatch(clean):
        raise AutopilotPolicyError(f"Invalid capability profile name {name!r}")
    return clean


def profile_search_dirs(repo_root: Path | str | None = None) -> tuple[Path | None, Path]:
    """Return ``(repo_local_profiles_dir, global_profiles_dir)`` without dereferencing symlinks."""
    raw_global = _raw_global_eos_dir() / "autopilot_profiles"
    if not (os.path.islink(str(_raw_global_eos_dir())) or _raw_global_eos_dir().is_symlink()) and _raw_global_eos_dir().exists():
        global_dir = _raw_global_eos_dir().resolve() / "autopilot_profiles"
    else:
        global_dir = raw_global
    repo_dir: Path | None = None
    if repo_root is not None:
        raw_root = Path(repo_root).expanduser()
        res_root = raw_root.resolve()
        repo_dir = _repo_local_dir(res_root) / "autopilot_profiles"
    return repo_dir, global_dir


def _normalize_cap_set(raw: Any, *, field_name: str) -> frozenset[str]:
    if raw is None:
        return frozenset()
    if isinstance(raw, str):
        items: Sequence[Any] = [raw]
    elif isinstance(raw, (list, tuple, set, frozenset)):
        items = list(raw)
    else:
        raise AutopilotPolicyError(f"Capability field {field_name!r} must be a list of strings")
    out: set[str] = set()
    for item in items:
        tok = str(item or "").strip().lower()
        if not tok:
            continue
        if not _CAPABILITY_TOKEN_RE.fullmatch(tok):
            raise AutopilotPolicyError(f"Invalid capability identifier {item!r} in {field_name!r}")
        out.add(tok)
    return frozenset(out)


def _extract_master_autopilot_section(master_policy: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(master_policy, dict) or not master_policy:
        return {}
    out: dict[str, Any] = {}
    nested = master_policy.get("autopilot")
    if isinstance(nested, dict):
        out.update(nested)
    for top_key in (
        "enabled",
        "max_workers",
        "allow",
        "allow_capabilities",
        "allowed_capabilities",
        "deny",
        "deny_capabilities",
        "denied_capabilities",
        "require_worktree_isolation",
        "allow_spi_plugins",
        "daily_cap_usd",
        "max_daily_cap_usd",
    ):
        if top_key in master_policy and top_key not in out:
            out[top_key] = master_policy[top_key]
    return out


_POLICY_DENY_KEYS: tuple[str, ...] = ("deny", "denied_capabilities", "deny_capabilities")
_POLICY_ALLOW_KEYS: tuple[str, ...] = ("allow", "allowed_capabilities", "allow_capabilities")


def _master_policy_sources(master_policy: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return both nested ``master_policy['autopilot']`` and top-level ``master_policy`` mappings."""
    if not isinstance(master_policy, dict) or not master_policy:
        return []
    sources: list[dict[str, Any]] = []
    nested = master_policy.get("autopilot")
    if isinstance(nested, dict):
        sources.append(nested)
    sources.append(master_policy)
    return sources


def _collect_cap_policy_constraints(
    sources: Sequence[Mapping[str, Any]],
    *,
    field_prefix: str,
) -> tuple[frozenset[str], bool, frozenset[str]]:
    """Union all non-None deny keys and intersect all non-None allow keys across ``sources``."""
    deny_union: set[str] = set()
    has_allow = False
    allow_intersection: set[str] = set()

    for src in sources:
        for dk in _POLICY_DENY_KEYS:
            if dk in src and src[dk] is not None:
                deny_union |= _normalize_cap_set(src[dk], field_name=f"{field_prefix}.{dk}")
        for ak in _POLICY_ALLOW_KEYS:
            if ak in src and src[ak] is not None:
                cur_allow = _normalize_cap_set(src[ak], field_name=f"{field_prefix}.{ak}")
                if not has_allow:
                    allow_intersection = set(cur_allow)
                    has_allow = True
                else:
                    allow_intersection &= cur_allow

    return frozenset(deny_union), has_allow, frozenset(allow_intersection)


def _effective_master_policy_dict(
    *,
    master_policy: dict[str, Any] | None = None,
    master_policy_path: Path | str | None = None,
) -> dict[str, Any]:
    if master_policy is not None:
        return dict(master_policy)
    raw_target: Path
    if master_policy_path is not None:
        raw_target = Path(master_policy_path).expanduser()
    else:
        env_mp = (
            os.environ.get("CNS_MASTER_POLICY_PATH", "").strip()
            or os.environ.get("EOS_MASTER_POLICY_PATH", "").strip()
        )
        if env_mp:
            raw_target = Path(env_mp).expanduser()
        else:
            raw_target = _global_eos_dir() / "master_policy.yaml"
    _assert_no_symlinked_eos_ancestors(raw_target, label="master_policy.yaml")
    if os.path.islink(str(raw_target)) or raw_target.is_symlink():
        raise AutopilotPolicyError(f"Refusing symlinked master_policy.yaml: {raw_target}")
    if not raw_target.exists():
        return {}
    target = raw_target.resolve()
    if not target.is_file():
        return {}
    raw = target.read_text(encoding="utf-8")
    loaded = _safe_yaml_load(raw, source_label=str(target))
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise AutopilotPolicyError(f"master_policy.yaml ({target}) must be a YAML mapping")
    return dict(loaded)


def _load_repo_config_safe(repo_root: Path | str | None) -> dict[str, Any]:
    if repo_root is None:
        return {}
    root = Path(repo_root).expanduser().resolve()
    for cand in (
        root / "cns" / "cns_repo_config.yaml",
        root / "eos" / "cns_repo_config.yaml",
        root / "eos" / "eos_repo_config.yaml",
        root / "framework" / "cns_repo_config.yaml",
        root / "cns_repo_config.yaml",
    ):
        if os.path.islink(str(cand)) or cand.is_symlink():
            continue
        if cand.is_file():
            loaded = _safe_yaml_load(cand.read_text(encoding="utf-8"), source_label=str(cand))
            return dict(loaded) if isinstance(loaded, dict) else {}
    return {}


def clamp_capability_profile(
    profile: CapabilityProfile,
    *,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
) -> CapabilityProfile:
    """Monotonically clamp ``profile`` by immutable Layer-1 invariants and ``master_policy``."""
    notes: list[str] = list(profile.clamp_notes)
    deny = set(profile.deny)
    allow = set(profile.allow)
    valid = bool(profile.valid)
    enabled = bool(profile.enabled)
    max_workers = max(1, int(profile.max_workers))
    require_wt = bool(profile.require_worktree_isolation)
    allow_spi = bool(profile.allow_spi_plugins)

    # 1. Hardcoded Layer-1 immutable human-only capabilities cannot ever be allowed.
    human_leaks = sorted(allow & HUMAN_ONLY_CAPABILITIES)
    if human_leaks:
        notes.append(f"stripped_human_only:{','.join(human_leaks)}")
        allow -= HUMAN_ONLY_CAPABILITIES
    deny |= HUMAN_ONLY_CAPABILITIES

    # 2. Explicit profile deny always overrides allow.
    overlap = sorted(allow & deny)
    if overlap:
        notes.append(f"deny_overrode_allow:{','.join(overlap)}")
        allow -= deny

    # 3. Repo config autopilot ceiling (can only tighten, never loosen).
    if isinstance(repo_config, dict):
        repo_ap = repo_config.get("autopilot")
        if isinstance(repo_ap, dict):
            if repo_ap.get("enabled") is False:
                enabled = False
                notes.append("repo_config_autopilot_disabled")
            repo_deny, has_repo_allow, repo_allow = _collect_cap_policy_constraints(
                [repo_ap],
                field_prefix="repo_config.autopilot",
            )
            if repo_deny:
                deny |= repo_deny
                allow -= repo_deny
                notes.append(f"repo_config_denied:{','.join(sorted(repo_deny))}")
            if has_repo_allow:
                dropped_repo = sorted(allow - repo_allow)
                if dropped_repo:
                    notes.append(f"repo_config_allowlist_clamped:{','.join(dropped_repo)}")
                if not repo_allow:
                    notes.append("repo_config_allowlist_empty")
                allow &= repo_allow
            if "max_workers" in repo_ap and repo_ap["max_workers"] is not None:
                try:
                    rw = int(repo_ap["max_workers"])
                    if rw >= 1 and rw < max_workers:
                        max_workers = rw
                        notes.append(f"repo_config_clamped_max_workers:{rw}")
                except (TypeError, ValueError):
                    pass
            if repo_ap.get("require_worktree_isolation") is True and not require_wt:
                require_wt = True
                notes.append("repo_config_required_worktree_isolation")
            if repo_ap.get("allow_spi_plugins") is False and allow_spi:
                allow_spi = False
                notes.append("repo_config_disabled_spi_plugins")

    # 4. Master policy ceiling (highest precedence, strictly monotonic tightening).
    mp_sources = _master_policy_sources(master_policy)
    if mp_sources:
        if any(src.get("enabled") is False for src in mp_sources):
            enabled = False
            notes.append("master_policy_disabled_autopilot")
        mp_deny, has_mp_allow, mp_allow = _collect_cap_policy_constraints(
            mp_sources,
            field_prefix="master_policy",
        )
        if mp_deny:
            deny |= mp_deny
            allow -= mp_deny
            notes.append(f"master_policy_denied:{','.join(sorted(mp_deny))}")
        if has_mp_allow:
            dropped = sorted(allow - mp_allow)
            if dropped:
                notes.append(f"master_policy_allowlist_clamped:{','.join(dropped)}")
            if not mp_allow:
                notes.append("master_policy_allowlist_empty")
            allow &= mp_allow
        for mp_src in mp_sources:
            if "max_workers" in mp_src and mp_src["max_workers"] is not None:
                try:
                    mw = int(mp_src["max_workers"])
                    if mw >= 1 and mw < max_workers:
                        max_workers = mw
                        notes.append(f"master_policy_clamped_max_workers:{mw}")
                except (TypeError, ValueError):
                    pass
            if mp_src.get("require_worktree_isolation") is True and not require_wt:
                require_wt = True
                notes.append("master_policy_required_worktree_isolation")
            if mp_src.get("allow_spi_plugins") is False and allow_spi:
                allow_spi = False
                notes.append("master_policy_disabled_spi_plugins")

    # Enforce worktree isolation as mandatory default unless explicitly valid & safe.
    return CapabilityProfile(
        name=profile.name,
        allow=frozenset(allow),
        deny=frozenset(deny),
        max_workers=max_workers,
        require_worktree_isolation=require_wt,
        allow_spi_plugins=allow_spi,
        source=profile.source,
        valid=valid,
        enabled=enabled,
        description=profile.description,
        clamp_notes=tuple(notes),
    )


def _coerce_opt_bool_val(raw: Any, default: bool = True) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in ("true", "yes", "1", "on"):
            return True
        if low in ("false", "no", "0", "off"):
            return False
    return default


def resolve_persona_spec(
    persona_slug: str | None,
    repo_config: Mapping[str, Any] | None,
) -> tuple[bool, dict[str, Any] | None, str]:
    """Resolve an optional card ``persona`` slug against enabled ``repo_config['personas']``.

    Fails closed with ``(False, None, 'deny_unknown_persona')`` whenever a card
    requests a persona slug that is absent, malformed, or ``enabled: false``.
    """
    raw_slug = str(persona_slug or "").strip()
    if not raw_slug:
        return True, None, ""
    if not isinstance(repo_config, Mapping):
        return False, None, "deny_unknown_persona"
    raw_personas = repo_config.get("personas")
    if not isinstance(raw_personas, Mapping) or not raw_personas:
        return False, None, "deny_unknown_persona"

    matched_key: str | None = None
    matched_spec: Mapping[str, Any] | None = None
    if raw_slug in raw_personas and isinstance(raw_personas[raw_slug], Mapping):
        matched_key = raw_slug
        matched_spec = raw_personas[raw_slug]
    else:
        target_low = raw_slug.lower()
        for k, v in raw_personas.items():
            if isinstance(k, str) and k.strip().lower() == target_low and isinstance(v, Mapping):
                matched_key = k.strip()
                matched_spec = v
                break

    if matched_key is None or matched_spec is None:
        return False, None, "deny_unknown_persona"
    if _coerce_opt_bool_val(matched_spec.get("enabled"), True) is False:
        return False, None, "deny_unknown_persona"

    can_edit_code = _coerce_opt_bool_val(matched_spec.get("can_edit_code"), True)
    role = str(matched_spec.get("role") or matched_key).strip().lower()
    raw_awp = matched_spec.get("allowed_write_paths")
    has_explicit_awp = "allowed_write_paths" in matched_spec and raw_awp is not None
    allowed_write_paths: list[str] = []
    if isinstance(raw_awp, (list, tuple)):
        allowed_write_paths = [str(p).strip() for p in raw_awp if str(p or "").strip()]
    elif isinstance(raw_awp, str) and raw_awp.strip():
        allowed_write_paths = [raw_awp.strip()]

    guidance_raw = ""
    for gk in ("guidance", "instructions", "prompt", "system_prompt", "description"):
        val = matched_spec.get(gk)
        if isinstance(val, str) and val.strip():
            guidance_raw = val.strip()
            break
    guidance = scrub_secrets(re.sub(r"\s+", " ", guidance_raw)).strip()[:MAX_PERSONA_GUIDANCE_CHARS]

    allow_caps = _normalize_cap_set(
        matched_spec.get("allow_capabilities") or matched_spec.get("allow"),
        field_name=f"personas.{matched_key}.allow_capabilities",
    ) if (matched_spec.get("allow_capabilities") is not None or matched_spec.get("allow") is not None) else None
    deny_caps = _normalize_cap_set(
        matched_spec.get("deny_capabilities") or matched_spec.get("deny"),
        field_name=f"personas.{matched_key}.deny_capabilities",
    )

    return True, {
        "slug": matched_key,
        "role": role,
        "can_edit_code": can_edit_code,
        "has_explicit_allowed_write_paths": has_explicit_awp,
        "allowed_write_paths": allowed_write_paths,
        "model_profile": str(matched_spec.get("model_profile") or "").strip(),
        "model_tier": str(matched_spec.get("model_tier") or "").strip().lower(),
        "guidance": guidance,
        "allow_capabilities": sorted(allow_caps) if allow_caps is not None else None,
        "deny_capabilities": sorted(deny_caps),
    }, ""


def clamp_profile_for_persona(
    profile: CapabilityProfile,
    *,
    persona: Mapping[str, Any] | None,
) -> CapabilityProfile:
    """Monotonically clamp ``profile`` for an enabled card persona (read-only removes code edits)."""
    if not isinstance(persona, Mapping):
        return profile
    allow = set(profile.allow)
    deny = set(profile.deny)
    notes = list(profile.clamp_notes)

    can_edit = bool(persona.get("can_edit_code", True))
    if not can_edit:
        if "edit_owned_paths" in allow:
            allow.discard("edit_owned_paths")
            notes.append("readonly_persona_denied:edit_owned_paths")
        deny.add("edit_owned_paths")

    p_deny = persona.get("deny_capabilities")
    if p_deny:
        deny_set = {str(c).strip().lower() for c in p_deny if str(c or "").strip()}
        if deny_set:
            removed = sorted(allow & deny_set)
            allow -= deny_set
            deny |= deny_set
            if removed:
                notes.append(f"persona_denied:{','.join(removed)}")

    p_allow = persona.get("allow_capabilities")
    if p_allow is not None:
        allow_set = {str(c).strip().lower() for c in p_allow if str(c or "").strip()}
        dropped = sorted(allow - allow_set)
        allow &= allow_set
        if dropped:
            notes.append(f"persona_allowlist_clamped:{','.join(dropped)}")

    allow -= HUMAN_ONLY_CAPABILITIES
    deny |= HUMAN_ONLY_CAPABILITIES

    return CapabilityProfile(
        name=profile.name,
        allow=frozenset(allow),
        deny=frozenset(deny),
        max_workers=profile.max_workers,
        require_worktree_isolation=profile.require_worktree_isolation,
        allow_spi_plugins=profile.allow_spi_plugins,
        source=profile.source,
        valid=profile.valid,
        enabled=profile.enabled,
        description=profile.description,
        clamp_notes=tuple(notes),
    )


def _profile_from_mapping(
    name: str,
    raw: Mapping[str, Any],
    *,
    source: str,
) -> CapabilityProfile:
    allow_set = _normalize_cap_set(raw.get("allow"), field_name=f"{name}.allow")
    deny_set = _normalize_cap_set(raw.get("deny"), field_name=f"{name}.deny")
    raw_mw = raw.get("max_workers", 1)
    if isinstance(raw_mw, bool):
        raise AutopilotPolicyError(f"Profile {name!r} max_workers must be an integer >= 1")
    try:
        max_workers = int(raw_mw)
    except (TypeError, ValueError) as exc:
        raise AutopilotPolicyError(f"Profile {name!r} max_workers must be an integer >= 1") from exc
    if max_workers < 1:
        raise AutopilotPolicyError(f"Profile {name!r} max_workers must be >= 1")

    req_wt = bool(raw.get("require_worktree_isolation", True))
    allow_spi = bool(raw.get("allow_spi_plugins", True))
    desc = scrub_secrets(str(raw.get("description") or "")).strip()
    return CapabilityProfile(
        name=name,
        allow=allow_set,
        deny=deny_set,
        max_workers=max_workers,
        require_worktree_isolation=req_wt,
        allow_spi_plugins=allow_spi,
        source=source,
        valid=True,
        enabled=bool(raw.get("enabled", True)),
        description=desc,
    )


def save_capability_profile(
    profiles_dir: Path | str,
    name: str,
    profile_data: Mapping[str, Any],
) -> Path:
    """Safely write a custom capability profile YAML/JSON file with mode ``0o600``."""
    clean_name = validate_profile_name(name)
    raw_dir = Path(profiles_dir).expanduser()
    _assert_no_symlinked_eos_ancestors(raw_dir, label="profiles directory")
    if os.path.islink(str(raw_dir)) or raw_dir.is_symlink():
        raise AutopilotPolicyError(f"Refusing symlinked profiles directory: {raw_dir}")
    raw_dir.mkdir(parents=True, exist_ok=True)
    base_dir = raw_dir.resolve()
    target = base_dir / f"{clean_name}.yaml"
    _assert_safe_boundary_file(target, boundary_root=base_dir, label=f"profile {clean_name}")
    payload = dict(profile_data)
    if yaml is not None:
        text = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)
    else:
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    return _atomic_write_text_0600(target, text)


def load_capability_profile(
    name: str = DEFAULT_CAPABILITY_PROFILE,
    *,
    repo_root: Path | str | None = None,
    master_policy: dict[str, Any] | None = None,
    master_policy_path: Path | str | None = None,
    repo_config: dict[str, Any] | None = None,
    strict_permissions: bool = True,
) -> CapabilityProfile:
    """Load and monotonically clamp a builtin or local Autopilot capability profile."""
    clean_name = validate_profile_name(name)
    res_repo_root: Path | None = None
    if repo_root is not None:
        raw_root = Path(repo_root).expanduser()
        local_rel_name = _repo_local_dir(raw_root).name if not raw_root.is_symlink() else ".cns-local"
        _assert_no_symlinked_eos_ancestors(raw_root / local_rel_name, boundary_root=raw_root, label=local_rel_name)
        res_repo_root = raw_root.resolve()
        try:
            _ensure_safe_eos_local_dir(res_repo_root, create=False)
        except AutopilotLedgerError as exc:
            raise AutopilotPolicyError(str(exc)) from exc
    _ensure_safe_global_eos_dir(create=False)
    repo_dir, global_dir = profile_search_dirs(res_repo_root)

    base_profile: CapabilityProfile | None = None
    candidates: list[tuple[str, Path, Path | None]] = []
    if repo_dir is not None and res_repo_root is not None:
        candidates.append(("repo_local", repo_dir, res_repo_root))
    candidates.append(("global", global_dir, _raw_global_eos_dir()))

    for source_label, parent_dir, anchor_root in candidates:
        _assert_no_symlinked_eos_ancestors(parent_dir, boundary_root=anchor_root, label="autopilot_profiles")
        if os.path.islink(str(parent_dir)) or parent_dir.is_symlink():
            raise AutopilotPolicyError(f"Refusing symlinked autopilot_profiles directory: {parent_dir}")
        cand = parent_dir / f"{clean_name}.yaml"
        if not cand.exists() and not cand.is_symlink():
            continue
        _assert_safe_boundary_file(
            cand,
            boundary_root=parent_dir,
            label=f"capability profile {clean_name}",
            strict_permissions=strict_permissions,
        )
        if not cand.is_file():
            raise AutopilotPolicyError(f"Capability profile path is not a file: {cand}")
        loaded = _safe_yaml_load(cand.read_text(encoding="utf-8"), source_label=str(cand))
        if not isinstance(loaded, dict):
            raise AutopilotPolicyError(f"Capability profile {cand} must be a YAML mapping")
        base_profile = _profile_from_mapping(clean_name, loaded, source=source_label)
        break

    if base_profile is None:
        builtin = BUILTIN_CAPABILITY_PROFILES.get(clean_name)
        if builtin is None:
            raise AutopilotPolicyError(f"Unknown Autopilot capability profile: {clean_name!r}")
        base_profile = _profile_from_mapping(clean_name, builtin, source="builtin")

    eff_mp = _effective_master_policy_dict(
        master_policy=master_policy,
        master_policy_path=master_policy_path,
    )
    eff_rc = dict(repo_config) if repo_config is not None else _load_repo_config_safe(repo_root)
    return clamp_capability_profile(base_profile, master_policy=eff_mp, repo_config=eff_rc)


def _normalize_target_path(raw: str) -> str:
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s)
    if s not in ("", "/", "."):
        s = s.rstrip("/")
    return s


def path_touches_protected_or_holdout(
    path_str: str,
    *,
    repo_config: dict[str, Any] | None = None,
    protected_paths: Sequence[str] | None = None,
    holdout_paths: Sequence[str] | None = None,
) -> bool:
    """Return True if ``path_str`` is unsafe, traverses upward, or hits protected/holdout paths."""
    raw = str(path_str or "").strip()
    if not raw:
        return False
    if "\x00" in raw or _has_control_chars(raw):
        return True
    norm = _normalize_target_path(raw)
    if not norm or norm.startswith("/") or norm.startswith("~"):
        return True
    parts = PurePosixPath(norm).parts
    if ".." in parts:
        return True

    prot: list[str] = list(_default_protected_paths())
    if isinstance(repo_config, dict):
        extra_prot = repo_config.get("protected_paths")
        if isinstance(extra_prot, (list, tuple)):
            prot.extend(str(p) for p in extra_prot if str(p or "").strip())
    if protected_paths:
        prot.extend(str(p) for p in protected_paths if str(p or "").strip())

    for pat in prot:
        if _matches_protected_path(norm, pat):
            return True

    holdouts: list[str] = list(_get_holdout_paths(repo_config)) if isinstance(repo_config, dict) else []
    if holdout_paths:
        holdouts.extend(str(p) for p in holdout_paths if str(p or "").strip())
    if holdouts and _matches_holdout_paths(norm, holdouts):
        return True
    return False


def check_capability(
    profile: CapabilityProfile,
    capability: str,
    *,
    target_paths: Sequence[str] = (),
    repo_config: dict[str, Any] | None = None,
    master_policy: dict[str, Any] | None = None,
    protected_paths: Sequence[str] | None = None,
    holdout_paths: Sequence[str] | None = None,
) -> tuple[bool, str]:
    """Evaluate ``capability`` + ``target_paths`` through ``evaluate_autopilot_capability_gate``."""
    cap = str(capability or "").strip().lower()
    profile_valid = bool(profile.valid) and bool(profile.enabled) and bool(_CAPABILITY_TOKEN_RE.fullmatch(cap))
    requires_human_only = cap in HUMAN_ONLY_CAPABILITIES
    touches_prot = any(
        path_touches_protected_or_holdout(
            p,
            repo_config=repo_config,
            protected_paths=protected_paths,
            holdout_paths=holdout_paths,
        )
        for p in (target_paths or ())
    )

    mp_allows = True
    mp_sources = _master_policy_sources(master_policy)
    if mp_sources:
        if any(src.get("enabled") is False for src in mp_sources):
            mp_allows = False
        mp_deny, has_mp_allow, mp_allow = _collect_cap_policy_constraints(
            mp_sources,
            field_prefix="master_policy",
        )
        if cap in mp_deny:
            mp_allows = False
        if has_mp_allow and cap not in mp_allow:
            mp_allows = False

    in_denylist = cap in profile.deny
    in_allowlist = cap in profile.allow
    return evaluate_autopilot_capability_gate(
        profile_valid=profile_valid,
        in_allowlist=in_allowlist,
        in_denylist=in_denylist,
        master_policy_allows=mp_allows,
        touches_protected_or_holdout=touches_prot,
        requires_human_only=requires_human_only,
    )


def _extract_master_policy_safe(master_policy: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(master_policy, dict):
        return {}
    return _extract_master_autopilot_section(master_policy)


# ---------------------------------------------------------------------------
# 3. Symmetric Positive + Negative ResultsLedger
# ---------------------------------------------------------------------------


def results_ledger_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/results_ledger.json`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "results_ledger.json"


def results_ledger_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/results_ledger.lock`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "results_ledger.lock"


def _ensure_safe_eos_local_dir(repo_root: Path, *, create: bool = True) -> Path:
    root = Path(repo_root).expanduser().resolve()
    local_dir = _repo_local_dir(root)
    if os.path.islink(str(local_dir)) or local_dir.is_symlink():
        raise AutopilotLedgerError(f"Refusing symlinked {local_dir.name} directory: {local_dir}")
    if local_dir.exists():
        if not local_dir.is_dir():
            raise AutopilotLedgerError(f"Expected directory at {local_dir}, found non-directory")
    elif create:
        local_dir.mkdir(parents=True, exist_ok=True)
    if local_dir.exists():
        _assert_safe_boundary_file(local_dir, boundary_root=root, label=local_dir.name)
    return local_dir


@contextmanager
def results_ledger_lock(repo_root: Path | str) -> Iterator[None]:
    """Acquire dedicated ``.eos-local/results_ledger.lock`` (NEVER nested with epic/board locks)."""
    root = Path(repo_root).expanduser().resolve()
    local_dir = _ensure_safe_eos_local_dir(root, create=True)
    lock_path = local_dir / "results_ledger.lock"
    if os.path.islink(str(lock_path)) or lock_path.is_symlink():
        raise AutopilotLedgerError(f"Refusing symlinked results_ledger.lock: {lock_path}")
    if lock_path.exists() and lock_path.is_dir():
        raise AutopilotLedgerError(f"Refusing directory at results_ledger.lock: {lock_path}")
    _assert_safe_boundary_file(lock_path, boundary_root=local_dir, label="results_ledger.lock")

    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(lock_path), flags, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise AutopilotLedgerError(f"Results ledger lock target is not a regular file: {lock_path}")
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _normalize_outcome(raw: str) -> str:
    tok = str(raw or "").strip().lower()
    if tok in _OUTCOME_WIN:
        return "win"
    if tok in _OUTCOME_LOSS:
        return "loss"
    raise ValueError(f"Invalid ResultsLedger outcome {raw!r}; expected 'win' or 'loss'")


def _sanitize_diffstat(diffstat: Mapping[str, Any] | None) -> dict[str, int]:
    """Retain strictly count-only integer diffstat fields (never raw diff_text/diff_lines)."""
    if not isinstance(diffstat, Mapping):
        return {"files_changed": 0, "insertions": 0, "deletions": 0}
    out: dict[str, int] = {}
    for key in ("files_changed", "insertions", "deletions"):
        raw_val = diffstat.get(key, 0)
        try:
            val = int(raw_val) if raw_val is not None and not isinstance(raw_val, bool) else 0
        except (TypeError, ValueError):
            val = 0
        out[key] = max(0, val)
    return out


class ResultsLedger:
    """Symmetric Positive + Negative durable outcome ledger under ``.eos-local/results_ledger.json``."""

    def __init__(self, repo_root: Path | str, *, max_entries: int = DEFAULT_MAX_LEDGER_ENTRIES) -> None:
        self.repo_root = Path(repo_root).expanduser().resolve()
        self.max_entries = max(1, min(int(max_entries), MAX_LEDGER_ENTRIES_CAP))

    @property
    def path(self) -> Path:
        return results_ledger_path(self.repo_root)

    def _empty_doc(self) -> dict[str, Any]:
        return {
            "version": 1,
            "max_entries": self.max_entries,
            "next_seq": 1,
            "total_wins": 0,
            "total_losses": 0,
            "entries": [],
        }

    def _load_unlocked(self) -> dict[str, Any]:
        local_dir = _ensure_safe_eos_local_dir(self.repo_root, create=False)
        target = self.path
        if os.path.islink(str(target)) or target.is_symlink():
            raise AutopilotLedgerError(f"Refusing symlinked results_ledger.json: {target}")
        if not target.exists():
            return self._empty_doc()
        _assert_safe_boundary_file(target, boundary_root=local_dir, label="results_ledger.json")
        if not target.is_file():
            raise AutopilotLedgerError(f"Results ledger path is not a file: {target}")
        raw_text = target.read_text(encoding="utf-8")
        if not raw_text.strip():
            return self._empty_doc()
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise AutopilotLedgerError(f"Corrupted JSON in results_ledger.json ({target}): {exc}") from exc
        if not isinstance(loaded, dict):
            raise AutopilotLedgerError(f"results_ledger.json ({target}) must be a JSON object")
        entries = loaded.get("entries")
        if entries is None:
            entries = []
        elif not isinstance(entries, list):
            raise AutopilotLedgerError(f"results_ledger.json ({target}) 'entries' must be a list")
        return {
            "version": int(loaded.get("version") or 1),
            "max_entries": int(loaded.get("max_entries") or self.max_entries),
            "next_seq": max(1, int(loaded.get("next_seq") or (len(entries) + 1))),
            "total_wins": max(0, int(loaded.get("total_wins") or 0)),
            "total_losses": max(0, int(loaded.get("total_losses") or 0)),
            "entries": [dict(e) for e in entries if isinstance(e, dict)],
        }

    def load(self, *, exclude_private: bool = False) -> dict[str, Any]:
        """Load the current ledger snapshot safely and lock-free (safe under atomic ``os.replace``)."""
        doc = self._load_unlocked()
        if not exclude_private:
            return doc
        priv_epics, priv_card_uids = _collect_private_epic_scope(self.repo_root)
        visible = [
            dict(e)
            for e in doc["entries"]
            if not _is_private_record(
                e,
                private_epic_ids=priv_epics,
                private_card_uids=priv_card_uids,
                repo_root=self.repo_root,
            )
        ]
        wins = sum(1 for e in visible if e.get("outcome") == "win")
        losses = sum(1 for e in visible if e.get("outcome") == "loss")
        return {
            "version": int(doc["version"]),
            "max_entries": int(doc["max_entries"]),
            "next_seq": int(doc["next_seq"]),
            "total_wins": wins,
            "total_losses": losses,
            "entries": visible,
        }

    def record_outcome(
        self,
        outcome: str,
        *,
        card_uid: str = "",
        card_id: str = "",
        epic_id: str = "",
        summary: str = "",
        reason: str = "",
        diffstat: Mapping[str, Any] | None = None,
        model: str = "",
        runner: str = "",
        profile: str = "",
        duration_seconds: float | None = None,
        cost_usd: float | None = None,
        attempt_epoch: int | None = None,
        is_private: bool = False,
        tags: Sequence[str] = (),
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Record a verified ``win`` or failed/rewound ``loss`` entry atomically at ``0o600``."""
        norm_outcome = _normalize_outcome(outcome)
        clean_tags: list[str] = []
        for t in tags or ():
            ct = scrub_secrets(str(t or "")).strip()[:64]
            if ct and ct not in clean_tags:
                clean_tags.append(ct)

        clean_dur: float | None = None
        if duration_seconds is not None:
            try:
                dv = float(duration_seconds)
                if math.isfinite(dv) and dv >= 0.0:
                    clean_dur = round(dv, 3)
            except (TypeError, ValueError):
                clean_dur = None

        clean_cost: float | None = None
        if cost_usd is not None:
            try:
                cv = float(cost_usd)
                if math.isfinite(cv) and cv >= 0.0:
                    clean_cost = round(cv, 6)
            except (TypeError, ValueError):
                clean_cost = None

        clean_epoch: int | None = None
        if attempt_epoch is not None and not isinstance(attempt_epoch, bool):
            try:
                clean_epoch = max(0, int(attempt_epoch))
            except (TypeError, ValueError):
                clean_epoch = None

        with results_ledger_lock(self.repo_root):
            doc = self._load_unlocked()
            seq = int(doc["next_seq"])
            entry: dict[str, Any] = {
                "seq": seq,
                "outcome": norm_outcome,
                "card_uid": scrub_secrets(card_uid).strip()[:128],
                "card_id": scrub_secrets(card_id).strip()[:64],
                "epic_id": scrub_secrets(epic_id).strip()[:64],
                "summary": scrub_secrets(summary).strip()[:400],
                "reason": scrub_secrets(reason).strip()[:240],
                "diffstat": _sanitize_diffstat(diffstat),
                "model": scrub_secrets(model).strip()[:96],
                "runner": scrub_secrets(runner).strip()[:64],
                "profile": scrub_secrets(profile).strip()[:64],
                "duration_seconds": clean_dur,
                "cost_usd": clean_cost,
                "attempt_epoch": clean_epoch,
                "is_private": bool(is_private),
                "tags": clean_tags[:16],
                "recorded_at": scrub_secrets(timestamp).strip()[:40] if timestamp else _utc_iso(),
            }
            entries: list[dict[str, Any]] = list(doc["entries"])
            entries.append(entry)
            if len(entries) > self.max_entries:
                entries = entries[-self.max_entries :]

            doc["entries"] = entries
            doc["max_entries"] = self.max_entries
            doc["next_seq"] = seq + 1
            if norm_outcome == "win":
                doc["total_wins"] = int(doc["total_wins"]) + 1
            else:
                doc["total_losses"] = int(doc["total_losses"]) + 1

            _atomic_write_json_0600(self.path, doc)
            return dict(entry)

    def list_entries(
        self,
        *,
        outcome: str | None = None,
        card_uid: str | None = None,
        epic_id: str | None = None,
        limit: int = 50,
        exclude_private: bool = False,
    ) -> list[dict[str, Any]]:
        """Return matching ledger entries newest-first, respecting ``exclude_private``."""
        doc = self.load(exclude_private=exclude_private)
        norm_outcome = _normalize_outcome(outcome) if outcome is not None else None
        out: list[dict[str, Any]] = []
        for entry in reversed(doc["entries"]):
            if norm_outcome is not None and entry.get("outcome") != norm_outcome:
                continue
            if card_uid and entry.get("card_uid") != card_uid:
                continue
            if epic_id and entry.get("epic_id") != epic_id:
                continue
            out.append(dict(entry))
            if limit > 0 and len(out) >= limit:
                break
        return out

    def summarize(self, *, exclude_private: bool = False, limit: int = 10) -> dict[str, Any]:
        """Return bounded aggregate stats and recent entries (safe for MCP/status)."""
        doc = self.load(exclude_private=exclude_private)
        visible = [dict(e) for e in doc["entries"]]
        wins = int(doc["total_wins"])
        losses = int(doc["total_losses"])
        total = wins + losses
        recent = list(reversed(visible[-max(1, limit) :])) if limit > 0 else []
        return {
            "total_wins": wins,
            "total_losses": losses,
            "total_outcomes": total,
            "win_rate": round(wins / total, 4) if total > 0 else 0.0,
            "retained_count": len(visible),
            "max_entries": int(doc["max_entries"]),
            "exclude_private": bool(exclude_private),
            "recent": recent,
        }

    def _decision_epic_hint(self, decision_id: str) -> str:
        """Read-only lock-free lookup of a decision's ``epic`` from ``decision_ledger.json``."""
        try:
            local_dir = _repo_local_dir(self.repo_root)
            dl_path = local_dir / "decision_ledger.json"
            if dl_path.is_symlink() or not dl_path.is_file():
                return ""
            raw = json.loads(dl_path.read_text(encoding="utf-8"))
            decs = raw.get("decisions") if isinstance(raw, dict) else None
            if isinstance(decs, dict):
                entry = decs.get(decision_id)
                if isinstance(entry, dict):
                    return str(entry.get("epic") or "").strip()
        except Exception:  # noqa: BLE001
            return ""
        return ""

    def tombstone_cards(
        self,
        card_ids: Sequence[str],
        decision_id: str,
        *,
        reason: str = "",
        epic_id: str | None = None,
    ) -> dict[str, Any]:
        """Mark ResultsLedger entries matching ``card_ids`` (scoped by ``card_uid``) as ``tombstoned_by_rollback``."""
        raw_targets = [str(cid or "").strip() for cid in (card_ids or ()) if str(cid or "").strip()]
        clean_dec = scrub_secrets(str(decision_id or "").strip())[:96]
        if not clean_dec:
            raise AutopilotLedgerError("decision_id must be non-empty when tombstoning ResultsLedger")
        if not raw_targets:
            return {"ok": True, "decision_id": clean_dec, "tombstoned_count": 0, "tombstoned_seqs": []}

        clean_epic = str(epic_id or "").strip()
        qualified_targets: set[str] = set()
        bare_targets: set[str] = set()
        for t in raw_targets:
            if "/" in t:
                qualified_targets.add(t)
            elif clean_epic:
                qualified_targets.add(f"{clean_epic}/{t}")
                bare_targets.add(t)
            else:
                bare_targets.add(t)

        inferred_dec_epic = ""
        if not clean_epic and not qualified_targets:
            inferred_dec_epic = self._decision_epic_hint(clean_dec)
            if inferred_dec_epic:
                for b in bare_targets:
                    qualified_targets.add(f"{inferred_dec_epic}/{b}")

        eff_scope_epic = clean_epic or inferred_dec_epic
        qualified_bare = {q.rsplit("/", 1)[-1].strip() for q in qualified_targets if "/" in q}

        tomb_ts = _utc_iso()
        clean_reason = scrub_secrets(reason).strip()[:240]
        tombstoned_seqs: list[int] = []
        with results_ledger_lock(self.repo_root):
            doc = self._load_unlocked()
            entries: list[dict[str, Any]] = []
            for raw_entry in doc["entries"]:
                entry = dict(raw_entry)
                cid = str(entry.get("card_id") or "").strip()
                cuid = str(entry.get("card_uid") or "").strip()
                eid = str(entry.get("epic_id") or "").strip()
                entry_epic = eid or (cuid.split("/", 1)[0].strip() if "/" in cuid else "")
                entry_card = cid or (cuid.rsplit("/", 1)[-1].strip() if "/" in cuid else "")
                entry_uid = cuid if "/" in cuid else (f"{entry_epic}/{entry_card}" if entry_epic and entry_card else "")

                if entry_uid and entry_uid in qualified_targets:
                    matched = True
                elif entry_epic:
                    if qualified_targets or eff_scope_epic:
                        matched = False
                    else:
                        matched = bool(entry_card and entry_card in bare_targets)
                else:
                    # Legacy record lacking epic metadata: safe bare card_id fallback.
                    matched = bool(entry_card and (entry_card in bare_targets or entry_card in qualified_bare))

                if matched:
                    entry["status"] = "tombstoned_by_rollback"
                    entry["tombstoned_by_decision"] = clean_dec
                    entry["tombstoned_at"] = tomb_ts
                    if clean_reason:
                        entry["tombstoned_reason"] = clean_reason
                    tags = [str(t) for t in (entry.get("tags") or []) if str(t).strip()]
                    if "tombstoned_by_rollback" not in tags:
                        tags.append("tombstoned_by_rollback")
                    entry["tags"] = tags[:16]
                    if entry.get("seq") is not None:
                        try:
                            tombstoned_seqs.append(int(entry["seq"]))
                        except (TypeError, ValueError):
                            pass
                entries.append(entry)
            doc["entries"] = entries
            _atomic_write_json_0600(self.path, doc)

        return {
            "ok": True,
            "decision_id": clean_dec,
            "tombstoned_count": len(tombstoned_seqs),
            "tombstoned_seqs": tombstoned_seqs,
        }


def tombstone_results_ledger(
    repo_root: Path | str,
    card_ids: Sequence[str],
    decision_id: str,
    *,
    reason: str = "",
    epic_id: str | None = None,
) -> dict[str, Any]:
    """Tombstone ``ResultsLedger`` entries for rolled-back ``card_ids`` with ``status: "tombstoned_by_rollback"``."""
    return ResultsLedger(repo_root).tombstone_cards(card_ids, decision_id, reason=reason, epic_id=epic_id)


# ---------------------------------------------------------------------------
# 4. Short-Term vs. Long-Term Memory Decoupling (StartupContextMiddleware)
# ---------------------------------------------------------------------------


def _collect_private_epic_scope(repo_root: Path | None) -> tuple[set[str], set[str]]:
    """Return ``(private_epic_ids, private_card_uids)`` for cross-filtering when ``exclude_private=True``."""
    priv_epics: set[str] = set()
    priv_card_uids: set[str] = set()
    if repo_root is None:
        return priv_epics, priv_card_uids
    root = Path(repo_root).expanduser().resolve()
    if cns_privacy is not None:
        try:
            policy = cns_privacy.load_privacy_policy(root)
            streams_cfg = cns_privacy._load_all_configured_streams(root)
            for s_def in streams_cfg:
                if not isinstance(s_def, dict) or not bool(s_def.get("private")):
                    continue
                for key in ("id", "epic_dir"):
                    val = str(s_def.get(key) or "").strip()
                    if val:
                        priv_epics.add(val)
                        priv_epics.add(Path(val).name)
            for ep_dir in cns_privacy._discover_epic_dirs_for_privacy(root, streams_cfg, policy):
                if cns_privacy.is_epic_in_private_stream(root, ep_dir):
                    priv_epics.add(ep_dir.name)
                    try:
                        priv_epics.add(ep_dir.resolve().relative_to(root).as_posix())
                    except ValueError:
                        pass
        except Exception:  # noqa: BLE001
            pass
    try:
        import streams as _streams_mod  # type: ignore[import-not-found]
    except ImportError:
        try:
            from . import streams as _streams_mod  # type: ignore[no-redef]
        except ImportError:
            _streams_mod = None  # type: ignore[assignment]
    if _streams_mod is not None:
        try:
            scope = _streams_mod.collect_private_board_scope(root)
            priv_epics.update(str(x) for x in (scope.get("priv_epic_names") or ()) if x)
            priv_epics.update(str(x) for x in (scope.get("priv_rel_paths") or ()) if x)
            priv_card_uids.update(str(x) for x in (scope.get("priv_card_uids") or ()) if x)
        except Exception:  # noqa: BLE001
            pass
    priv_root = _repo_local_dir(root) / "private"
    if priv_root.is_dir() and not priv_root.is_symlink():
        for child in priv_root.iterdir():
            if child.is_dir() and not child.is_symlink() and ((child / "_cns").is_dir() or (child / "_eos").is_dir()):
                priv_epics.add(child.name)
                try:
                    priv_epics.add(child.resolve().relative_to(root).as_posix())
                except ValueError:
                    pass
    return priv_epics, priv_card_uids


def _is_private_record(
    item: Mapping[str, Any],
    *,
    private_epic_ids: Sequence[str] | set[str] | frozenset[str] = (),
    private_card_uids: Sequence[str] | set[str] | frozenset[str] = (),
    repo_root: Path | None = None,
) -> bool:
    if bool(item.get("is_private")):
        return True
    vis = str(item.get("visibility") or "").strip().lower()
    if vis == "private":
        return True
    for key in ("path", "epic_id", "card_uid", "source_card_uid", "uid", "stream"):
        val = str(item.get(key) or "")
        if ".cns-local" in val or ".eos-local" in val or "/private/" in val.lower():
            return True
    eid = str(item.get("epic_id") or "").strip()
    if eid and (eid in private_epic_ids or Path(eid).name in private_epic_ids):
        return True
    for uid_key in ("card_uid", "source_card_uid", "uid"):
        uid_val = str(item.get(uid_key) or "").strip()
        if not uid_val:
            continue
        if uid_val in private_card_uids:
            return True
        if "/" in uid_val:
            uid_ep = uid_val.split("/", 1)[0].strip()
            if uid_ep and uid_ep in private_epic_ids:
                return True
    cid = str(item.get("card_id") or item.get("id") or "").strip()
    if eid and cid and f"{eid}/{cid}" in private_card_uids:
        return True
    if cns_privacy is not None and repo_root is not None:
        try:
            if cns_privacy.card_matches_private_policy(card_meta=dict(item), repo_root=repo_root):
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def _is_private_text_hint(
    hint_text: str,
    *,
    private_epic_ids: Sequence[str] | set[str] | frozenset[str] = (),
    private_card_uids: Sequence[str] | set[str] | frozenset[str] = (),
    repo_root: Path | None = None,
) -> bool:
    """Return True when plain-text recall/ref content leaks private paths, epic IDs, card UIDs, or PRIV-06 refs."""
    if not hint_text:
        return False
    low = hint_text.lower()
    if (
        ".cns-local" in low
        or ".eos-local" in low
        or "/private/" in low
        or "internal/private" in low
        or "internal/founder-private" in low
    ):
        return True
    for ep_id in private_epic_ids:
        clean_ep = str(ep_id or "").strip()
        if clean_ep and re.search(rf"(?<![A-Za-z0-9_]){re.escape(clean_ep)}(?![A-Za-z0-9_])", hint_text):
            return True
    for uid in private_card_uids:
        clean_uid = str(uid or "").strip()
        if clean_uid and re.search(rf"(?<![A-Za-z0-9_]){re.escape(clean_uid)}(?![A-Za-z0-9_])", hint_text):
            return True
    if cns_privacy is not None and repo_root is not None:
        try:
            if cns_privacy.check_priv06_references(repo_root, body=hint_text):
                return True
        except Exception:  # noqa: BLE001
            return True
    return False


def _count_cognitive_cards_on_disk(repo_root: Path, epic_dir_val: Any) -> tuple[int, int, int]:
    """Count panel, breakthrough, and design-loop runs in ``<epic_dir>/_eos/work/*.md``."""
    raw_ep = str(epic_dir_val or "").strip()
    if not raw_ep or raw_ep == "[redacted]":
        return (0, 0, 0)
    try:
        import cns_config as _eos_config_mod  # type: ignore[import-not-found]
    except ImportError:
        from . import cns_config as _eos_config_mod  # type: ignore[no-redef]

    try:
        cand = Path(raw_ep).expanduser()
        ep_path = cand if cand.is_absolute() else (repo_root / cand)
        if ep_path.is_symlink() or not ep_path.is_dir():
            return (0, 0, 0)
        work_dir = _eos_config_mod.resolve_epic_meta_dir(ep_path) / "work"
        if work_dir.is_symlink() or not work_dir.is_dir():
            return (0, 0, 0)
        files = sorted(work_dir.glob("*.md"))
    except OSError:
        return (0, 0, 0)

    records: list[tuple[str, Mapping[str, Any]]] = []
    for cpath in files:
        if cpath.is_symlink() or not cpath.is_file():
            continue
        try:
            raw = cpath.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not raw.startswith("---"):
            continue
        parts = raw.split("---", 2)
        if len(parts) < 3:
            continue
        try:
            meta = _safe_yaml_load(parts[1], source_label=str(cpath))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(meta, Mapping):
            continue
        cid = str(meta.get("id") or cpath.stem).strip()
        records.append((cid, meta))

    counts = _eos_config_mod.count_cognitive_methodology_runs(records)
    return (counts["panels"], counts["breakthroughs"], counts["designs"])


class StartupContextMiddleware:
    """Strictly decouples short-term active card context from bounded,
    ``<untrusted_*>``-fenced, ``exclude_private``-filtered long-term memory hints.
    """

    def __init__(
        self,
        repo_root: Path | str,
        *,
        max_short_term_chars: int = 4000,
        max_long_term_hints: int = 6,
        max_hint_chars: int = 240,
        max_total_chars: int = 8000,
        exclude_private: bool = False,
    ) -> None:
        self.repo_root = Path(repo_root).expanduser().resolve()
        self.max_short_term_chars = max(256, int(max_short_term_chars))
        self.max_long_term_hints = max(0, int(max_long_term_hints))
        self.max_hint_chars = max(40, int(max_hint_chars))
        self.max_total_chars = max(512, int(max_total_chars))
        self.exclude_private = bool(exclude_private)

    def build_context(
        self,
        *,
        active_card: Mapping[str, Any] | None = None,
        active_epic: Mapping[str, Any] | None = None,
        ledger: ResultsLedger | None = None,
        recall_hints: Sequence[Mapping[str, Any] | str] = (),
        exclude_private: bool | None = None,
        trust_tier: str = "verified_peer",
    ) -> dict[str, Any]:
        """Build a bounded, privacy-filtered, fenced startup context packet."""
        eff_exclude_private = self.exclude_private if exclude_private is None else bool(exclude_private)
        # Never bypass <untrusted_*> fencing for historical memory unless explicitly overridden away from peer tiers;
        # normalize local_self -> verified_peer here so long-term hints are always XML-fenced.
        eff_tier = str(trust_tier or "verified_peer").strip()
        if eff_tier not in ("verified_peer", "unverified_peer"):
            eff_tier = "verified_peer"

        # 1. Short-term active state (explicit card + epic only; zero transcript blobs / raw diffs).
        priv_epics, priv_card_uids = (
            _collect_private_epic_scope(self.repo_root) if eff_exclude_private else (set(), set())
        )
        short_card: dict[str, Any] = {}
        if isinstance(active_card, Mapping):
            if eff_exclude_private and _is_private_record(
                active_card,
                private_epic_ids=priv_epics,
                private_card_uids=priv_card_uids,
                repo_root=self.repo_root,
            ):
                short_card = {
                    "id": "[redacted]",
                    "uid": "[redacted]",
                    "title": "[redacted_private_card]",
                    "status": str(active_card.get("status") or ""),
                    "is_private": True,
                }
            else:
                for k in ("id", "uid", "card_id", "card_uid", "epic_id", "title", "status", "stage", "lane", "kind", "ac_format"):
                    if k in active_card and active_card[k] is not None:
                        val_str = str(active_card[k])
                        if k == "title":
                            val_str = _sanitize_untrusted(val_str)
                        short_card[k] = scrub_secrets(val_str)[:200]
                for lk in ("owns_paths", "depends_on", "spec", "related"):
                    raw_list = active_card.get(lk)
                    if isinstance(raw_list, (list, tuple)):
                        cleaned_list: list[str] = []
                        for x in raw_list[:24]:
                            item_str = scrub_secrets(_sanitize_untrusted(str(x)))[:160]
                            if (
                                eff_exclude_private
                                and lk == "related"
                                and _is_private_text_hint(
                                    item_str,
                                    private_epic_ids=priv_epics,
                                    private_card_uids=priv_card_uids,
                                    repo_root=self.repo_root,
                                )
                            ):
                                continue
                            cleaned_list.append(item_str)
                        short_card[lk] = cleaned_list
                for bk in ("scope", "acceptance"):
                    if active_card.get(bk):
                        short_card[bk] = scrub_secrets(_sanitize_untrusted(str(active_card[bk])))[:1000]
                p_slug = str(active_card.get("persona") or "").strip()
                if p_slug:
                    short_card["persona"] = scrub_secrets(p_slug)[:80]
                    p_guidance = str(active_card.get("persona_guidance") or "").strip()
                    p_role = str(active_card.get("persona_role") or "").strip()
                    has_p_edit = "persona_can_edit_code" in active_card
                    p_can_edit = bool(active_card.get("persona_can_edit_code", True))
                    if not p_guidance or not p_role or not has_p_edit:
                        rc_for_ctx = _load_repo_config_safe(self.repo_root)
                        p_ok, p_spec, _ = resolve_persona_spec(p_slug, rc_for_ctx)
                        if p_ok and p_spec is not None:
                            if not p_guidance:
                                p_guidance = str(p_spec.get("guidance") or "").strip()
                            if not p_role:
                                p_role = str(p_spec.get("role") or "").strip()
                            if not has_p_edit:
                                p_can_edit = bool(p_spec.get("can_edit_code", True))
                                has_p_edit = True
                    if p_role:
                        short_card["persona_role"] = scrub_secrets(p_role)[:64]
                    if has_p_edit:
                        short_card["persona_can_edit_code"] = p_can_edit
                    if p_guidance:
                        short_card["persona_guidance"] = scrub_secrets(
                            re.sub(r"\s+", " ", _sanitize_untrusted(p_guidance))
                        ).strip()[:MAX_PERSONA_GUIDANCE_CHARS]

        short_epic: dict[str, Any] = {}
        if isinstance(active_epic, Mapping):
            if eff_exclude_private and _is_private_record(
                active_epic,
                private_epic_ids=priv_epics,
                private_card_uids=priv_card_uids,
                repo_root=self.repo_root,
            ):
                short_epic = {"id": "[redacted]", "title": "[redacted_private_epic]", "is_private": True}
            else:
                for k in ("id", "epic_id", "title", "status", "gate"):
                    if k in active_epic and active_epic[k] is not None:
                        val_str = str(active_epic[k])
                        if k == "title":
                            val_str = _sanitize_untrusted(val_str)
                        short_epic[k] = scrub_secrets(val_str)[:200]

        short_term = {"card": short_card, "epic": short_epic}
        short_json = json.dumps(short_term, ensure_ascii=False, sort_keys=True)
        if len(short_json) > self.max_short_term_chars:
            if "scope" in short_card:
                short_card["scope"] = short_card["scope"][:240]
            if "acceptance" in short_card:
                short_card["acceptance"] = short_card["acceptance"][:240]
            short_json = json.dumps(short_term, ensure_ascii=False, sort_keys=True)
            if len(short_json) > self.max_short_term_chars and "persona_guidance" in short_card:
                short_card["persona_guidance"] = short_card["persona_guidance"][:240]

        # 2. Long-term bounded hints (ResultsLedger + recall_hints), filtered & XML-fenced.
        eff_ledger = ledger if ledger is not None else ResultsLedger(self.repo_root)
        ledger_entries = eff_ledger.list_entries(
            limit=max(self.max_long_term_hints, 1),
            exclude_private=eff_exclude_private,
        )

        fenced_hints: list[str] = []
        ledger_hints_out: list[dict[str, Any]] = []
        recall_hints_out: list[dict[str, Any]] = []
        truncated_count = 0

        for entry in ledger_entries:
            if len(fenced_hints) >= self.max_long_term_hints:
                truncated_count += 1
                continue
            ds = entry.get("diffstat") or {}
            tomb_prefix = "[TOMBSTONED_BY_ROLLBACK] " if str(entry.get("status") or "").strip().lower() == "tombstoned_by_rollback" else ""
            raw_line = (
                f"{tomb_prefix}[{entry.get('outcome', 'loss').upper()}] "
                f"{entry.get('card_uid') or entry.get('card_id') or 'card'}: "
                f"{entry.get('summary') or entry.get('reason') or 'no summary'} "
                f"(files={int(ds.get('files_changed') or 0)}, "
                f"+{int(ds.get('insertions') or 0)}/-{int(ds.get('deletions') or 0)})"
            )
            bounded_line = scrub_secrets(raw_line)[: self.max_hint_chars]
            fenced = _fence_untrusted_text(
                bounded_line,
                kind="results_ledger_hint",
                author=str(entry.get("runner") or "results_ledger"),
                trust_tier=eff_tier,
            )
            fenced_hints.append(fenced)
            ledger_hints_out.append(
                {
                    "seq": entry.get("seq"),
                    "outcome": entry.get("outcome"),
                    "card_uid": entry.get("card_uid"),
                    "card_id": entry.get("card_id"),
                    "tags": list(entry.get("tags") or [])[:16],
                    "status": entry.get("status"),
                    "summary": bounded_line,
                    "fenced": fenced,
                }
            )

        for raw_hint in recall_hints or ():
            if isinstance(raw_hint, Mapping):
                if eff_exclude_private and _is_private_record(
                    raw_hint,
                    private_epic_ids=priv_epics,
                    private_card_uids=priv_card_uids,
                    repo_root=self.repo_root,
                ):
                    continue
                hint_text = str(raw_hint.get("summary") or raw_hint.get("text") or raw_hint.get("title") or "")
                hint_author = str(raw_hint.get("author") or raw_hint.get("doc_id") or "cns_recall")
            else:
                hint_text = str(raw_hint or "")
                hint_author = "cns_recall"
            if eff_exclude_private and _is_private_text_hint(
                hint_text,
                private_epic_ids=priv_epics,
                private_card_uids=priv_card_uids,
                repo_root=self.repo_root,
            ):
                continue
            clean_hint = scrub_secrets(hint_text).strip()
            if not clean_hint:
                continue
            if len(fenced_hints) >= self.max_long_term_hints:
                truncated_count += 1
                continue
            bounded_hint = clean_hint[: self.max_hint_chars]
            fenced = _fence_untrusted_text(
                bounded_hint,
                kind="recall_hint",
                author=hint_author,
                trust_tier=eff_tier,
            )
            fenced_hints.append(fenced)
            recall_hints_out.append({"author": scrub_secrets(hint_author)[:64], "summary": bounded_hint, "fenced": fenced})

        lines: list[str] = ["## Short-Term Active Card Context"]
        if short_epic:
            lines.append(f"- Epic: {short_epic.get('id') or short_epic.get('epic_id') or ''} — {short_epic.get('title') or ''}")
        if short_card:
            lines.append(f"- Card: {short_card.get('uid') or short_card.get('id') or ''} ({short_card.get('status') or ''}) — {short_card.get('title') or ''}")
            if short_card.get("owns_paths"):
                lines.append(f"- Owns: {', '.join(short_card['owns_paths'])}")
            if short_card.get("related"):
                lines.append(f"- Related: {', '.join(short_card['related'])}")
            if short_card.get("scope"):
                lines.append(f"- Scope: {short_card['scope']}")
            if short_card.get("acceptance"):
                lines.append(f"- Acceptance: {short_card['acceptance']}")
            if short_card.get("persona"):
                role_part = short_card.get("persona_role") or "worker"
                edit_part = short_card.get("persona_can_edit_code", True)
                lines.append(f"- Persona: {short_card['persona']} (role={role_part}, can_edit_code={edit_part})")
            if short_card.get("persona_guidance"):
                lines.append(f"- Persona Guidance: {short_card['persona_guidance'][:MAX_PERSONA_GUIDANCE_CHARS]}")
        lines.append("")
        lines.append("## Long-Term Bounded Memory Hints (Untrusted Reference)")
        if fenced_hints:
            lines.extend(fenced_hints)
        else:
            lines.append("(none)")

        active_card_ids: set[str] = set()
        if isinstance(active_card, Mapping) and not (eff_exclude_private and short_card.get("is_private")):
            for ck in ("uid", "card_uid", "id", "card_id"):
                cv = str(active_card.get(ck) or "").strip()
                if cv:
                    active_card_ids.add(cv)
                    if "/" in cv:
                        active_card_ids.add(cv.rsplit("/", 1)[-1].strip())

        _NEG_LEDGER_TAGS = frozenset(
            {"negative_memory", "negative-memory", "rewind", "reclaim", "rollback", "tombstoned_by_rollback"}
        )
        counted_ledger_neg = 0
        for lh in ledger_hints_out:
            lh_ids: set[str] = set()
            for ck in ("card_uid", "card_id"):
                cv = str(lh.get(ck) or "").strip()
                if cv:
                    lh_ids.add(cv)
                    if "/" in cv:
                        lh_ids.add(cv.rsplit("/", 1)[-1].strip())
            if active_card_ids and lh_ids and not (active_card_ids & lh_ids):
                continue
            lh_outcome = str(lh.get("outcome") or "").strip().lower()
            lh_status = str(lh.get("status") or "").strip().lower()
            lh_tags = {str(t).strip().lower() for t in (lh.get("tags") or ()) if str(t).strip()}
            lh_summary_low = str(lh.get("summary") or "").lower()
            if (
                lh_outcome == "loss"
                or lh_status == "tombstoned_by_rollback"
                or bool(lh_tags & _NEG_LEDGER_TAGS)
                or "negative_memory" in lh_summary_low
                or "negative memory" in lh_summary_low
                or "[tombstoned_by_rollback]" in lh_summary_low
            ):
                counted_ledger_neg += 1

        existing_neg_count = 0
        if isinstance(active_card, Mapping):
            for rkey in ("rewind_count", "negative_memory_count", "reclaim_count"):
                raw_rc = active_card.get(rkey)
                if isinstance(raw_rc, int) and not isinstance(raw_rc, bool) and raw_rc > existing_neg_count:
                    existing_neg_count = raw_rc
        total_neg_count = max(existing_neg_count, counted_ledger_neg)

        card_meta_for_meth: dict[str, Any] | None = None
        if isinstance(active_card, Mapping):
            card_meta_for_meth = dict(active_card)
            card_meta_for_meth["negative_memory_count"] = total_neg_count
        elif total_neg_count > 0:
            card_meta_for_meth = {"negative_memory_count": total_neg_count}

        meth_recs: list[dict[str, Any]] = []
        cog_trigger: dict[str, Any] = {
            "mode": "recommend_only",
            "should_recommend": False,
            "should_auto_spawn": False,
            "recommended_blueprint": None,
            "trigger_reasons": [],
            "blocked_reason": None,
        }
        if not (eff_exclude_private and short_card.get("is_private")):
            try:
                try:
                    import cns_methodologies as _eos_methodologies  # type: ignore[import-not-found]
                except ImportError:
                    from . import cns_methodologies as _eos_methodologies  # type: ignore[no-redef]
                query_parts = [
                    str(short_card.get("id") or short_card.get("card_id") or ""),
                    str(short_card.get("title") or ""),
                    str(short_epic.get("title") or ""),
                ]
                q_str = " ".join(p for p in query_parts if p and p != "[redacted]").strip()
                has_meta_signal = bool(
                    card_meta_for_meth
                    and (
                        total_neg_count > 0
                        or card_meta_for_meth.get("tags")
                        or str(card_meta_for_meth.get("status") or "").strip().lower() == "blocked"
                        or str(card_meta_for_meth.get("kind") or "").strip().lower() == "spike"
                    )
                )
                if q_str or has_meta_signal:
                    meth_recs = _eos_methodologies.recommend_methodologies(
                        self.repo_root,
                        q_str,
                        card_meta=card_meta_for_meth,
                        limit=3,
                        include_user_homes=None,
                    )
                    meth_fmt = _eos_methodologies.format_methodology_recommendations(meth_recs)
                    if meth_fmt:
                        lines.append("")
                        lines.append("## Recommended Methodologies ($0)")
                        lines.append(meth_fmt)
            except Exception:  # noqa: BLE001
                meth_recs = []

            try:
                try:
                    import cns_config as _eos_config_mod  # type: ignore[import-not-found]
                except ImportError:
                    from . import cns_config as _eos_config_mod  # type: ignore[no-redef]
                rc_for_trig = _eos_config_mod.load_repo_config(repo_root=self.repo_root)
                ap_for_trig = _eos_config_mod.load_autopilot_config(rc_for_trig)
                cm_mode = str((ap_for_trig.get("cognitive_methodologies") or {}).get("mode") or "recommend_only")

                detected_zone: str | None = None
                try:
                    try:
                        import cns_device as _eos_device_mod  # type: ignore[import-not-found]
                    except ImportError:
                        from . import cns_device as _eos_device_mod  # type: ignore[no-redef]
                    band_info = _eos_device_mod.get_current_budget_band(
                        self.repo_root, repo_config=rc_for_trig
                    )
                    if isinstance(band_info, Mapping):
                        if bool(band_info.get("kill_switch_active")) or bool(band_info.get("hard_cap_breached")):
                            detected_zone = "red"
                        else:
                            raw_band = str(band_info.get("spend_band") or "").strip().lower()
                            if raw_band:
                                detected_zone = raw_band
                except Exception:  # noqa: BLE001
                    detected_zone = None

                if detected_zone is not None:
                    eff_budget_zone = detected_zone
                elif cm_mode == "auto_spawn":
                    eff_budget_zone = "red"
                else:
                    eff_budget_zone = "green"

                existing_panels: int | None = None
                existing_bts: int | None = None
                existing_designs: int | None = None
                if isinstance(active_epic, Mapping):
                    for pk in ("existing_panels_in_epic", "panel_count", "panels_count"):
                        pv = active_epic.get(pk)
                        if isinstance(pv, int) and not isinstance(pv, bool) and pv >= 0:
                            existing_panels = pv
                            break
                    for bk in ("existing_breakthroughs_in_epic", "breakthrough_count", "breakthroughs_count"):
                        bv = active_epic.get(bk)
                        if isinstance(bv, int) and not isinstance(bv, bool) and bv >= 0:
                            existing_bts = bv
                            break
                    for dk in ("existing_designs_in_epic", "design_count", "designs_count"):
                        dv = active_epic.get(dk)
                        if isinstance(dv, int) and not isinstance(dv, bool) and dv >= 0:
                            existing_designs = dv
                            break
                    if existing_panels is None or existing_bts is None or existing_designs is None:
                        ep_dir_val = active_epic.get("epic_dir") or active_epic.get("path")
                        if ep_dir_val:
                            disk_p, disk_b, disk_d = _count_cognitive_cards_on_disk(self.repo_root, ep_dir_val)
                            if existing_panels is None:
                                existing_panels = disk_p
                            if existing_bts is None:
                                existing_bts = disk_b
                            if existing_designs is None:
                                existing_designs = disk_d
                existing_panels = 0 if existing_panels is None else existing_panels
                existing_bts = 0 if existing_bts is None else existing_bts
                existing_designs = 0 if existing_designs is None else existing_designs

                cog_trigger = _eos_config_mod.evaluate_cognitive_methodology_trigger(
                    self.repo_root,
                    card_meta=card_meta_for_meth,
                    negative_memory_count=total_neg_count,
                    budget_zone=eff_budget_zone,
                    existing_panels_in_epic=existing_panels,
                    existing_breakthroughs_in_epic=existing_bts,
                    existing_designs_in_epic=existing_designs,
                    config=rc_for_trig,
                )
                if (
                    cog_trigger.get("mode") != "off"
                    and (cog_trigger.get("should_recommend") or cog_trigger.get("should_auto_spawn"))
                ):
                    bp_slug = str(cog_trigger.get("recommended_blueprint") or "").strip()
                    if bp_slug:
                        raw_ep_path = str(
                            (active_epic.get("path") or active_epic.get("epic_dir") or "")
                            if isinstance(active_epic, Mapping)
                            else ""
                        ).strip()
                        epic_arg = ""
                        if raw_ep_path and raw_ep_path != "[redacted]":
                            try:
                                ep_p = Path(raw_ep_path).expanduser()
                                if ep_p.is_absolute():
                                    try:
                                        epic_arg = ep_p.resolve().relative_to(self.repo_root).as_posix()
                                    except ValueError:
                                        epic_arg = ep_p.as_posix()
                                else:
                                    epic_arg = ep_p.as_posix()
                                    while epic_arg.startswith("./"):
                                        epic_arg = epic_arg[2:]
                            except Exception:  # noqa: BLE001
                                epic_arg = raw_ep_path
                        if not epic_arg:
                            raw_ep_id = str(short_epic.get("id") or short_epic.get("epic_id") or "").strip()
                            if raw_ep_id and raw_ep_id != "[redacted]":
                                epic_arg = raw_ep_id if "/" in raw_ep_id else f"specs/{raw_ep_id}"
                            else:
                                epic_arg = "<EPIC_DIR>"
                        action_lbl = "auto_spawn" if cog_trigger.get("should_auto_spawn") else "recommend_only"
                        reasons_txt = ", ".join(
                            str(r) for r in (cog_trigger.get("trigger_reasons") or ()) if str(r).strip()
                        )
                        meta_line = f"- Mode: {cog_trigger['mode']} ({action_lbl}) | Blueprint: {bp_slug}"
                        if reasons_txt:
                            meta_line += f" | Triggers: {reasons_txt}"
                        if cog_trigger.get("blocked_reason"):
                            meta_line += f" | Blocked: {cog_trigger['blocked_reason']}"
                        lines.append("")
                        lines.append("## Cognitive Methodology Trigger ($0)")
                        lines.append(meta_line)
                        lines.append("```sh")
                        lines.append(f"python3 eos/epic.py blueprint apply {bp_slug} --epic {epic_arg}")
                        if bp_slug == "dialectical-panel":
                            lines.append("# or invoke /cns-panel directly in chat")
                        lines.append("```")
            except Exception:  # noqa: BLE001
                pass
        else:
            cog_trigger["blocked_reason"] = "private_card_redacted"

        repo_map_block = ""
        if cns_security is not None and not (eff_exclude_private and short_card.get("is_private")):
            try:
                repo_map_block = cns_security.format_repo_map_brief_block(
                    self.repo_root,
                    owns_paths=short_card.get("owns_paths") or (),
                    max_chars=min(1500, max(300, self.max_total_chars // 4)),
                    max_lines=40,
                    trust_tier="local_self",
                )
            except Exception:  # noqa: BLE001
                repo_map_block = ""
            if repo_map_block:
                lines.append("")
                lines.append("## Repository Map (Reference Only)")
                lines.append(repo_map_block)

        rendered = "\n".join(lines)
        if len(rendered) > self.max_total_chars:
            rendered = rendered[: max(0, self.max_total_chars - 15)] + "\n...[truncated]"

        return {
            "short_term": short_term,
            "long_term": {
                "ledger_hints": ledger_hints_out,
                "recall_hints": recall_hints_out,
                "fenced_hints": fenced_hints,
                "truncated_count": truncated_count,
            },
            "methodology_recommendations": meth_recs[:3],
            "cognitive_methodology_trigger": cog_trigger,
            "repo_map": repo_map_block,
            "rendered_prompt": rendered,
            "exclude_private": eff_exclude_private,
            "decoupled": True,
            "char_count": len(rendered),
        }


# ---------------------------------------------------------------------------
# 5. Out-of-Process Composable Middleware Open Plugin SPI
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SpiPluginSpec:
    """Out-of-process stdio JSON-RPC middleware plugin declared in gitignored local policy."""

    name: str
    command: tuple[str, ...]
    hooks: tuple[str, ...] = LIFECYCLE_HOOKS
    timeout_seconds: float = DEFAULT_SPI_TIMEOUT_SECONDS
    max_payload_bytes: int = DEFAULT_MAX_SPI_PAYLOAD_BYTES
    allow_env: tuple[str, ...] = ()
    enabled: bool = True
    source: str = "local_policy"


@dataclass(frozen=True)
class MiddlewareDecision:
    """Result from executing a bookend or SPI middleware hook."""

    allow: bool
    halt: bool = False
    action: str = "allow"
    reason: str = ""
    plugin: str = ""
    phase: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    trace: tuple[dict[str, Any], ...] = ()


def _validate_spi_command(raw_cmd: Any, *, name: str) -> tuple[str, ...]:
    ok, parts, err = validate_command_argv_safety(raw_cmd)
    if not ok:
        raise AutopilotSpiError(f"SPI plugin {name!r} command rejected: {err}")
    joined = " ".join(parts).lower()
    if "git push" in joined or any(tok in parts for tok in _FORBIDDEN_SPI_ARGV_TOKENS):
        raise AutopilotSpiError(f"SPI plugin {name!r} command contains forbidden token")
    return parts


def build_spi_plugin_env(
    *,
    allow_env: Sequence[str] = (),
    base_env: Mapping[str, str] | None = None,
    repo_root: Path | str | None = None,
) -> dict[str, str]:
    """Build a strictly scrubbed environment for out-of-process SPI plugin subprocesses."""
    src = os.environ if base_env is None else base_env
    safe_tmp = str(src.get("TMPDIR") or tempfile.gettempdir())
    safe_home = str(src.get("HOME") or str(Path.home()))
    env: dict[str, str] = {
        "PATH": str(src.get("PATH") or MINIMAL_SAFE_PATH),
        "HOME": safe_home,
        "TMPDIR": safe_tmp,
        "TMP": safe_tmp,
        "TEMP": safe_tmp,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "NO_COLOR": "1",
    }
    if src.get("PYTHONPATH"):
        env["PYTHONPATH"] = str(src["PYTHONPATH"])
    if repo_root is not None:
        env["CNS_REPO_ROOT"] = str(Path(repo_root).expanduser().resolve())

    for raw_key in allow_env or ():
        key = str(raw_key or "").strip()
        if not key or not _ENV_NAME_RE.fullmatch(key):
            continue
        upper = key.upper()
        if upper in FORBIDDEN_CREDENTIAL_ENVS or any(upper.endswith(sfx) for sfx in _FORBIDDEN_ENV_SUFFIXES):
            continue
        if key in src:
            env[key] = str(src[key])

    for forbidden in FORBIDDEN_CREDENTIAL_ENVS:
        env.pop(forbidden, None)
    return env


def _parse_spi_plugin_entry(raw: Any, *, source: str) -> SpiPluginSpec:
    if not isinstance(raw, dict):
        raise AutopilotSpiError(f"SPI plugin declaration in {source} must be a JSON object")
    name = validate_profile_name(str(raw.get("name") or ""))
    cmd = _validate_spi_command(raw.get("command"), name=name)
    raw_hooks = raw.get("hooks")
    if raw_hooks is None:
        hooks = LIFECYCLE_HOOKS
    elif isinstance(raw_hooks, (list, tuple)) and raw_hooks:
        cleaned_hooks: list[str] = []
        for h in raw_hooks:
            hs = str(h or "").strip()
            if hs not in LIFECYCLE_HOOKS:
                raise AutopilotSpiError(f"SPI plugin {name!r} specifies unknown hook {hs!r}")
            if hs not in cleaned_hooks:
                cleaned_hooks.append(hs)
        hooks = tuple(cleaned_hooks)
    else:
        raise AutopilotSpiError(f"SPI plugin {name!r} hooks must be a non-empty list")

    raw_timeout = raw.get("timeout_seconds", DEFAULT_SPI_TIMEOUT_SECONDS)
    if isinstance(raw_timeout, bool):
        raise AutopilotSpiError(f"SPI plugin {name!r} timeout_seconds must be a number")
    try:
        timeout = float(raw_timeout)
    except (TypeError, ValueError) as exc:
        raise AutopilotSpiError(f"SPI plugin {name!r} timeout_seconds must be numeric") from exc
    timeout = max(0.05, min(timeout, MAX_SPI_TIMEOUT_SECONDS))

    raw_max_bytes = raw.get("max_payload_bytes", DEFAULT_MAX_SPI_PAYLOAD_BYTES)
    if isinstance(raw_max_bytes, bool):
        raise AutopilotSpiError(f"SPI plugin {name!r} max_payload_bytes must be an int")
    try:
        max_bytes = int(raw_max_bytes)
    except (TypeError, ValueError) as exc:
        raise AutopilotSpiError(f"SPI plugin {name!r} max_payload_bytes must be an integer") from exc
    max_bytes = max(256, min(max_bytes, MAX_SPI_PAYLOAD_BYTES_CAP))

    raw_allow_env = raw.get("allow_env") or []
    if not isinstance(raw_allow_env, (list, tuple)):
        raise AutopilotSpiError(f"SPI plugin {name!r} allow_env must be a list of env var names")
    allow_env = tuple(str(x).strip() for x in raw_allow_env if str(x or "").strip())

    return SpiPluginSpec(
        name=name,
        command=cmd,
        hooks=hooks,
        timeout_seconds=timeout,
        max_payload_bytes=max_bytes,
        allow_env=allow_env,
        enabled=bool(raw.get("enabled", True)),
        source=source,
    )


def load_spi_plugins(
    repo_root: Path | str | None = None,
    *,
    strict_permissions: bool = False,
) -> list[SpiPluginSpec]:
    """Load SPI plugins strictly from gitignored ``~/.eos/local_policy.json`` and ``.eos-local/policy.json``."""
    global_dir = _global_eos_dir()
    sources: list[tuple[str, Path, Path]] = [
        ("global_local_policy", global_dir / "local_policy.json", global_dir),
    ]
    if repo_root is not None:
        raw_root = Path(repo_root).expanduser()
        try:
            local_rel_name = _repo_local_dir(raw_root).name if not raw_root.is_symlink() else ".cns-local"
            _assert_no_symlinked_eos_ancestors(raw_root / local_rel_name, boundary_root=raw_root, label=local_rel_name)
            root = raw_root.resolve()
            local_dir = _ensure_safe_eos_local_dir(root, create=False)
        except (AutopilotPolicyError, AutopilotLedgerError) as exc:
            raise AutopilotSpiError(str(exc)) from exc
        sources.append(("repo_local_policy", local_dir / "policy.json", local_dir))

    by_name: dict[str, SpiPluginSpec] = {}
    for src_label, policy_file, boundary_dir in sources:
        if not policy_file.exists() and not policy_file.is_symlink():
            continue
        _assert_safe_boundary_file(
            policy_file,
            boundary_root=boundary_dir,
            label=src_label,
            strict_permissions=strict_permissions,
        )
        if not policy_file.is_file():
            raise AutopilotSpiError(f"Policy path is not a regular file: {policy_file}")
        raw_text = policy_file.read_text(encoding="utf-8")
        if not raw_text.strip():
            continue
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise AutopilotSpiError(f"Invalid JSON in {policy_file}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise AutopilotSpiError(f"Local policy {policy_file} must be a JSON object")

        raw_list = loaded.get("autopilot_middlewares")
        if raw_list is None:
            raw_list = loaded.get("spi_plugins")
        if raw_list is None:
            continue
        if not isinstance(raw_list, list):
            raise AutopilotSpiError(f"autopilot_middlewares in {policy_file} must be a JSON list")
        for entry in raw_list:
            spec = _parse_spi_plugin_entry(entry, source=src_label)
            by_name[spec.name] = spec

    return [spec for spec in by_name.values() if spec.enabled]


def _kill_process_group(proc: subprocess.Popen[bytes], *, grace_seconds: float = 0.25) -> None:
    """Terminate an out-of-process plugin's entire process group cleanly."""
    pgid = proc.pid
    try:
        if hasattr(os, "killpg"):
            os.killpg(pgid, signal.SIGTERM)
        else:
            proc.terminate()
    except ProcessLookupError:
        return
    except OSError:
        try:
            proc.terminate()
        except OSError:
            pass

    deadline = time.monotonic() + max(0.05, grace_seconds)
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return
        time.sleep(0.02)

    try:
        if hasattr(os, "killpg"):
            os.killpg(pgid, signal.SIGKILL)
        else:
            proc.kill()
    except ProcessLookupError:
        pass
    except OSError:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        pass


def _apply_safe_payload_patch(
    base_payload: Mapping[str, Any],
    patch: Any,
) -> tuple[bool, dict[str, Any], str]:
    """Apply non-security payload patch keys from an external SPI plugin; reject privilege escalations."""
    merged = copy.deepcopy(dict(base_payload))
    if patch is None:
        return True, merged, ""
    if not isinstance(patch, Mapping):
        return False, merged, "spi_invalid_payload_patch_type"
    for raw_k, val in patch.items():
        k = str(raw_k)
        if k in _FORBIDDEN_PATCH_KEYS:
            return False, merged, f"spi_forbidden_patch_key:{k}"
        merged[k] = scrub_obj_secrets(val)
    return True, merged, ""


def invoke_spi_plugin(
    plugin: SpiPluginSpec,
    hook: str,
    payload: Mapping[str, Any],
    *,
    context: Mapping[str, Any] | None = None,
    repo_root: Path | str | None = None,
    base_env: Mapping[str, str] | None = None,
) -> MiddlewareDecision:
    """Execute one out-of-process stdio JSON-RPC 2.0 SPI middleware plugin (fail-closed)."""
    if hook not in LIFECYCLE_HOOKS:
        return MiddlewareDecision(
            allow=False,
            halt=True,
            action="deny",
            reason=f"invalid_hook:{hook}",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )
    try:
        validated_cmd = _validate_spi_command(plugin.command, name=plugin.name)
    except AutopilotSpiError as exc:
        return MiddlewareDecision(
            allow=False,
            halt=True,
            action="deny",
            reason=f"spi_unsafe_command:{scrub_secrets(str(exc))}",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    req_obj = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": f"eos.middleware.{hook}",
        "params": {
            "hook": hook,
            "payload": scrub_obj_secrets(dict(payload)),
            "context": scrub_obj_secrets(dict(context or {})),
        },
    }
    encoded_req = (json.dumps(req_obj, ensure_ascii=False) + "\n").encode("utf-8")
    if len(encoded_req) > plugin.max_payload_bytes:
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_request_payload_too_large",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    child_env = build_spi_plugin_env(
        allow_env=plugin.allow_env,
        base_env=base_env,
        repo_root=repo_root,
    )
    cwd = str(Path(repo_root).expanduser().resolve()) if repo_root is not None else None

    try:
        proc = subprocess.Popen(
            list(validated_cmd),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            start_new_session=True,
            env=child_env,
            cwd=cwd,
        )
    except OSError as exc:
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason=f"spi_spawn_failed:{scrub_secrets(str(exc))}",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    stdout_buf = bytearray()
    stderr_buf = bytearray()
    overflow_flag = threading.Event()
    stdout_limit = max(1, int(plugin.max_payload_bytes))
    stderr_limit = max(stdout_limit, 65536)

    def _read_bounded(stream: Any, buf: bytearray, limit: int) -> None:
        if stream is None:
            return
        try:
            fd: int | None = None
            try:
                fd = stream.fileno()
            except (AttributeError, OSError, ValueError):
                fd = None
            while len(buf) <= limit:
                want = min(8192, (limit + 1) - len(buf))
                if want <= 0:
                    break
                if fd is not None:
                    chunk = os.read(fd, want)
                else:
                    chunk = stream.read(want)
                if not chunk:
                    break
                buf.extend(chunk)
                if len(buf) > limit:
                    overflow_flag.set()
                    break
        except (OSError, ValueError):
            pass
        finally:
            try:
                stream.close()
            except OSError:
                pass

    def _write_stdin() -> None:
        if proc.stdin is None:
            return
        try:
            proc.stdin.write(encoded_req)
            proc.stdin.flush()
        except OSError:
            pass
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

    out_thread = threading.Thread(
        target=_read_bounded,
        args=(proc.stdout, stdout_buf, stdout_limit),
        daemon=True,
    )
    err_thread = threading.Thread(
        target=_read_bounded,
        args=(proc.stderr, stderr_buf, stderr_limit),
        daemon=True,
    )
    in_thread = threading.Thread(target=_write_stdin, daemon=True)
    out_thread.start()
    err_thread.start()
    in_thread.start()

    deadline = time.monotonic() + float(plugin.timeout_seconds)
    timed_out = False
    overflowed = False
    try:
        while True:
            if overflow_flag.is_set():
                overflowed = True
                break
            if proc.poll() is not None:
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                timed_out = True
                break
            overflow_flag.wait(timeout=min(0.02, remaining))
    except OSError as exc:
        _kill_process_group(proc)
        out_thread.join(timeout=0.5)
        err_thread.join(timeout=0.5)
        in_thread.join(timeout=0.5)
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason=f"spi_io_error:{scrub_secrets(str(exc))}",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    if overflowed or overflow_flag.is_set():
        _kill_process_group(proc)
        out_thread.join(timeout=0.5)
        err_thread.join(timeout=0.5)
        in_thread.join(timeout=0.5)
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_response_payload_too_large",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    if timed_out:
        _kill_process_group(proc)
        out_thread.join(timeout=0.5)
        err_thread.join(timeout=0.5)
        in_thread.join(timeout=0.5)
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_plugin_timeout",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    out_thread.join(timeout=1.0)
    err_thread.join(timeout=1.0)
    in_thread.join(timeout=0.5)

    if overflow_flag.is_set() or len(stdout_buf) > stdout_limit:
        _kill_process_group(proc)
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_response_payload_too_large",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    stdout_bytes = bytes(stdout_buf)
    stderr_bytes = bytes(stderr_buf)

    if proc.returncode != 0:
        err_hint = scrub_secrets(stderr_bytes.decode("utf-8", errors="replace")).strip()[:160]
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason=f"spi_nonzero_exit:{proc.returncode}" + (f":{err_hint}" if err_hint else ""),
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    raw_line = stdout_bytes.decode("utf-8", errors="replace").strip()
    if not raw_line:
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_empty_response",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )
    # Use the first non-empty JSON-RPC line; reject multi-object/corrupt garbage.
    first_line = raw_line.splitlines()[0].strip()
    try:
        resp = json.loads(first_line)
    except json.JSONDecodeError:
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_malformed_json",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    if not isinstance(resp, dict) or resp.get("jsonrpc") != "2.0" or resp.get("id") != 1:
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_invalid_jsonrpc_envelope",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )
    if "error" in resp and resp["error"] is not None:
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_jsonrpc_error",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    result = resp.get("result")
    if not isinstance(result, dict):
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_missing_result_object",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    allow_val = result.get("allow")
    if not isinstance(allow_val, bool):
        return MiddlewareDecision(
            allow=False,
            halt=False,
            action="deny",
            reason="spi_missing_boolean_allow",
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    halt_val = bool(result.get("halt", False))
    reason_val = scrub_secrets(str(result.get("reason") or ("spi_allow" if allow_val else "spi_deny"))).strip()[:200]
    patch_ok, next_payload, patch_err = _apply_safe_payload_patch(payload, result.get("payload_patch"))
    if not patch_ok:
        return MiddlewareDecision(
            allow=False,
            halt=True,
            action="deny",
            reason=patch_err,
            plugin=plugin.name,
            phase="spi_plugin",
            payload=dict(payload),
        )

    return MiddlewareDecision(
        allow=allow_val,
        halt=halt_val,
        action="allow" if allow_val else "deny",
        reason=reason_val,
        plugin=plugin.name,
        phase="spi_plugin",
        payload=next_payload,
    )


class Layer1SecretScrubBookend:
    """Non-removable Layer-1 bookend scrubbing secrets and control characters."""

    name = "Layer1SecretScrubBookend"

    @classmethod
    def evaluate(
        cls,
        *,
        phase: str,
        hook: str,
        payload: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> MiddlewareDecision:
        scrubbed = scrub_obj_secrets(dict(payload))
        return MiddlewareDecision(
            allow=True,
            halt=False,
            action="allow",
            reason="secrets_scrubbed",
            plugin=cls.name,
            phase=phase,
            payload=scrubbed,
        )


class Layer1BudgetBookend:
    """Non-removable Layer-1 bookend enforcing Green/Amber/Orange/Red budget pacing & kill-switch."""

    name = "Layer1BudgetBookend"

    @classmethod
    def evaluate(
        cls,
        *,
        phase: str,
        hook: str,
        payload: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> MiddlewareDecision:
        spend_band = str(context.get("spend_band") or "green")
        is_new_launch = bool(context.get("is_new_launch", hook == "on_wakeup"))
        kill_active = bool(context.get("is_kill_switch_active", False))
        hard_cap = bool(context.get("hard_cap_breached", False))

        action, reason = evaluate_budget_pacing_gate(
            spend_band=spend_band,
            is_new_launch=is_new_launch,
            is_kill_switch_active=kill_active,
            hard_cap_breached=hard_cap,
        )
        if action == "hard_halt":
            return MiddlewareDecision(
                allow=False,
                halt=True,
                action=action,
                reason=reason,
                plugin=cls.name,
                phase=phase,
                payload=dict(payload),
            )
        if action == "freeze_new_launches":
            return MiddlewareDecision(
                allow=False,
                halt=False,
                action=action,
                reason=reason,
                plugin=cls.name,
                phase=phase,
                payload=dict(payload),
            )
        return MiddlewareDecision(
            allow=True,
            halt=False,
            action=action,
            reason=reason,
            plugin=cls.name,
            phase=phase,
            payload=dict(payload),
        )


class Layer1CapabilityBookend:
    """Non-removable Layer-1 bookend enforcing capability lattice, protected/holdout & human-only blocks."""

    name = "Layer1CapabilityBookend"

    @classmethod
    def evaluate(
        cls,
        *,
        phase: str,
        hook: str,
        payload: Mapping[str, Any],
        context: Mapping[str, Any],
        profile: CapabilityProfile,
        master_policy: dict[str, Any] | None = None,
        repo_config: dict[str, Any] | None = None,
    ) -> MiddlewareDecision:
        if bool(payload.get("disable_layer1_bookends")) or bool(context.get("disable_layer1_bookends")):
            return MiddlewareDecision(
                allow=False,
                halt=True,
                action="deny",
                reason="deny_human_only_capability",
                plugin=cls.name,
                phase=phase,
                payload=dict(payload),
            )

        if not profile.valid or not profile.enabled:
            return MiddlewareDecision(
                allow=False,
                halt=True,
                action="deny",
                reason="deny_invalid_profile",
                plugin=cls.name,
                phase=phase,
                payload=dict(payload),
            )

        raw_paths = payload.get("target_paths")
        if raw_paths is None:
            raw_paths = context.get("target_paths") or ()
        if isinstance(raw_paths, str):
            target_paths: tuple[str, ...] = (raw_paths,)
        elif isinstance(raw_paths, (list, tuple)):
            target_paths = tuple(str(p) for p in raw_paths)
        else:
            target_paths = ()

        cap = str(payload.get("capability") or context.get("capability") or "").strip().lower()
        cap_reason = "allow_bookend"
        if cap:
            allowed, cap_reason = check_capability(
                profile,
                cap,
                target_paths=target_paths,
                repo_config=repo_config,
                master_policy=master_policy,
            )
            if not allowed:
                return MiddlewareDecision(
                    allow=False,
                    halt=True,
                    action="deny",
                    reason=cap_reason,
                    plugin=cls.name,
                    phase=phase,
                    payload=dict(payload),
                )

        # Always enforce protected/holdout path checks and structured argv command checks (never early-return).
        if any(path_touches_protected_or_holdout(p, repo_config=repo_config) for p in target_paths):
            return MiddlewareDecision(
                allow=False,
                halt=True,
                action="deny",
                reason="deny_protected_or_holdout_path",
                plugin=cls.name,
                phase=phase,
                payload=dict(payload),
            )

        raw_cmd = payload.get("command")
        if raw_cmd is None:
            raw_cmd = context.get("command")
        if raw_cmd is not None and raw_cmd != "" and raw_cmd != [] and raw_cmd != ():
            cmd_ok = True
            if isinstance(raw_cmd, str):
                if "\x00" in raw_cmd or _has_control_chars(raw_cmd):
                    cmd_ok = False
                elif (
                    _GIT_PUSH_RE.search(raw_cmd)
                    or _PUSH_FORCE_RE.search(raw_cmd)
                    or _RM_RF_RE.search(raw_cmd)
                    or _RESET_HARD_RE.search(raw_cmd)
                    or _BRANCH_DELETE_RE.search(raw_cmd)
                ):
                    cmd_ok = False
                else:
                    try:
                        tokens = shlex.split(raw_cmd)
                    except ValueError:
                        tokens = raw_cmd.split()
                    if tokens:
                        cmd_ok, _, _ = validate_command_argv_safety(tokens)
            elif isinstance(raw_cmd, (list, tuple)):
                raw_prompt_idx = context.get("prompt_arg_indices") or ()
                prompt_idx: Sequence[int] = (
                    raw_prompt_idx if isinstance(raw_prompt_idx, (list, tuple, set, frozenset)) else ()
                )
                cmd_ok, _, _ = validate_command_argv_safety(raw_cmd, prompt_arg_indices=tuple(prompt_idx))
            else:
                cmd_ok = False

            if not cmd_ok:
                return MiddlewareDecision(
                    allow=False,
                    halt=True,
                    action="deny",
                    reason="deny_human_only_capability",
                    plugin=cls.name,
                    phase=phase,
                    payload=dict(payload),
                )

        return MiddlewareDecision(
            allow=True,
            halt=False,
            action="allow",
            reason=cap_reason,
            plugin=cls.name,
            phase=phase,
            payload=dict(payload),
        )


class MiddlewareChain:
    """Composable hook pipeline with non-removable Layer-1 safety bookends before & after SPI plugins."""

    _PRE_BOOKENDS = (Layer1SecretScrubBookend, Layer1BudgetBookend, Layer1CapabilityBookend)
    _POST_BOOKENDS = (Layer1SecretScrubBookend, Layer1BudgetBookend, Layer1CapabilityBookend)

    def __init__(
        self,
        repo_root: Path | str,
        *,
        profile: CapabilityProfile | None = None,
        profile_name: str = DEFAULT_CAPABILITY_PROFILE,
        master_policy: dict[str, Any] | None = None,
        repo_config: dict[str, Any] | None = None,
        plugins: Sequence[SpiPluginSpec] | None = None,
        base_env: Mapping[str, str] | None = None,
    ) -> None:
        self.repo_root = Path(repo_root).expanduser().resolve()
        self.repo_config = dict(repo_config) if repo_config is not None else _load_repo_config_safe(self.repo_root)
        self.master_policy = _effective_master_policy_dict(master_policy=master_policy)
        if profile is not None:
            self.profile = clamp_capability_profile(
                profile,
                master_policy=self.master_policy,
                repo_config=self.repo_config,
            )
        else:
            self.profile = load_capability_profile(
                profile_name,
                repo_root=self.repo_root,
                master_policy=self.master_policy,
                repo_config=self.repo_config,
                strict_permissions=False,
            )
        self._plugins: tuple[SpiPluginSpec, ...] = tuple(
            plugins if plugins is not None else load_spi_plugins(self.repo_root)
        )
        self._base_env = base_env

    @property
    def pre_bookends(self) -> tuple[str, ...]:
        return tuple(cls.name for cls in self._PRE_BOOKENDS)

    @property
    def post_bookends(self) -> tuple[str, ...]:
        return tuple(cls.name for cls in self._POST_BOOKENDS)

    @property
    def plugins(self) -> tuple[SpiPluginSpec, ...]:
        return self._plugins

    def _run_bookend(
        self,
        bookend_cls: Any,
        *,
        phase: str,
        hook: str,
        payload: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> MiddlewareDecision:
        if bookend_cls is Layer1CapabilityBookend:
            return Layer1CapabilityBookend.evaluate(
                phase=phase,
                hook=hook,
                payload=payload,
                context=context,
                profile=self.profile,
                master_policy=self.master_policy,
                repo_config=self.repo_config,
            )
        return bookend_cls.evaluate(phase=phase, hook=hook, payload=payload, context=context)

    def run_hook(
        self,
        hook: str,
        *,
        payload: Mapping[str, Any] | None = None,
        context: Mapping[str, Any] | None = None,
    ) -> MiddlewareDecision:
        """Execute ``pre_bookends -> external SPI plugins -> post_bookends`` for ``hook``."""
        if hook not in LIFECYCLE_HOOKS:
            raise AutopilotSpiError(f"Unknown lifecycle hook {hook!r}; expected one of {LIFECYCLE_HOOKS}")

        # Snapshot immutable context inputs so external SPI plugins can never weaken budget/kill-switch state.
        frozen_context = copy.deepcopy(dict(context or {}))
        working_payload = copy.deepcopy(dict(payload or {}))
        trace: list[dict[str, Any]] = []
        budget_action = "allow_full"

        # 1. Mandatory Layer-1 Pre-Bookends (cannot be disabled or skipped).
        for bookend_cls in self._PRE_BOOKENDS:
            dec = self._run_bookend(
                bookend_cls,
                phase="pre_bookend",
                hook=hook,
                payload=working_payload,
                context=frozen_context,
            )
            working_payload = dec.payload
            if bookend_cls is Layer1BudgetBookend and dec.action:
                budget_action = dec.action
            trace.append(
                {
                    "phase": "pre_bookend",
                    "name": bookend_cls.name,
                    "allow": dec.allow,
                    "halt": dec.halt,
                    "action": dec.action,
                    "reason": dec.reason,
                }
            )
            if not dec.allow:
                # Run Layer1SecretScrubBookend post-cleanup on failure before returning.
                scrubbed = Layer1SecretScrubBookend.evaluate(
                    phase="post_bookend",
                    hook=hook,
                    payload=working_payload,
                    context=frozen_context,
                )
                return MiddlewareDecision(
                    allow=False,
                    halt=dec.halt,
                    action=dec.action,
                    reason=dec.reason,
                    plugin=bookend_cls.name,
                    phase="pre_bookend",
                    payload=scrubbed.payload,
                    trace=tuple(trace),
                )

        # 2. External Out-of-Process Stdio JSON-RPC SPI Plugins.
        if self.profile.allow_spi_plugins:
            for plugin in self._plugins:
                if not plugin.enabled or hook not in plugin.hooks:
                    continue
                dec = invoke_spi_plugin(
                    plugin,
                    hook,
                    working_payload,
                    context=frozen_context,
                    repo_root=self.repo_root,
                    base_env=self._base_env,
                )
                working_payload = dec.payload
                trace.append(
                    {
                        "phase": "spi_plugin",
                        "name": plugin.name,
                        "allow": dec.allow,
                        "halt": dec.halt,
                        "action": dec.action,
                        "reason": dec.reason,
                    }
                )
                if not dec.allow:
                    # Run post-bookends to ensure secret scrubbing & Layer-1 invariants hold on failure.
                    for post_cls in self._POST_BOOKENDS:
                        post_dec = self._run_bookend(
                            post_cls,
                            phase="post_bookend",
                            hook=hook,
                            payload=working_payload,
                            context=frozen_context,
                        )
                        working_payload = post_dec.payload
                        trace.append(
                            {
                                "phase": "post_bookend",
                                "name": post_cls.name,
                                "allow": post_dec.allow,
                                "halt": post_dec.halt,
                                "action": post_dec.action,
                                "reason": post_dec.reason,
                            }
                        )
                    return MiddlewareDecision(
                        allow=False,
                        halt=dec.halt,
                        action=dec.action,
                        reason=dec.reason,
                        plugin=plugin.name,
                        phase="spi_plugin",
                        payload=working_payload,
                        trace=tuple(trace),
                    )

        # 3. Mandatory Layer-1 Post-Bookends (always execute after SPI plugins).
        for post_cls in self._POST_BOOKENDS:
            post_dec = self._run_bookend(
                post_cls,
                phase="post_bookend",
                hook=hook,
                payload=working_payload,
                context=frozen_context,
            )
            working_payload = post_dec.payload
            if post_cls is Layer1BudgetBookend and post_dec.action:
                budget_action = post_dec.action
            trace.append(
                {
                    "phase": "post_bookend",
                    "name": post_cls.name,
                    "allow": post_dec.allow,
                    "halt": post_dec.halt,
                    "action": post_dec.action,
                    "reason": post_dec.reason,
                }
            )
            if not post_dec.allow:
                return MiddlewareDecision(
                    allow=False,
                    halt=post_dec.halt,
                    action=post_dec.action,
                    reason=post_dec.reason,
                    plugin=post_cls.name,
                    phase="post_bookend",
                    payload=working_payload,
                    trace=tuple(trace),
                )

        return MiddlewareDecision(
            allow=True,
            halt=False,
            action=budget_action,
            reason="allow_middleware_chain",
            plugin="",
            phase="complete",
            payload=working_payload,
            trace=tuple(trace),
        )


# ---------------------------------------------------------------------------
# 6. v1.9.0 Hardened Autopilot v2 Safety Primitives (Locks, Reservations,
#    4-Phase Journal, Crash Reconciler, Oscillation/Churn Breakers, PR Ledger)
# ---------------------------------------------------------------------------

_KERNEL_INPROC_LOCK_GUARD = threading.Lock()
_KERNEL_INPROC_LOCKS: dict[str, threading.Lock] = {}
_KERNEL_HELD_LOCKS_TLS = threading.local()


def _kernel_inproc_lock(path: Path) -> threading.Lock:
    key = str(path)
    with _KERNEL_INPROC_LOCK_GUARD:
        lk = _KERNEL_INPROC_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _KERNEL_INPROC_LOCKS[key] = lk
        return lk


def _kernel_held_locks() -> list[str]:
    held = getattr(_KERNEL_HELD_LOCKS_TLS, "kinds", None)
    if held is None:
        held = []
        _KERNEL_HELD_LOCKS_TLS.kinds = held
    return held


def autopilot_dispatch_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_dispatch.lock`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "autopilot_dispatch.lock"


def budget_reservations_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/budget_reservations.json`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "budget_reservations.json"


def autopilot_journal_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_journal.lock`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "autopilot_journal.lock"


def autopilot_journal_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_journal.json`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "autopilot_journal.json"


def wave_history_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/wave_history.lock`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "wave_history.lock"


def wave_history_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/wave_history.json`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "wave_history.json"


def autopilot_prs_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_prs.lock`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "autopilot_prs.lock"


def autopilot_prs_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_prs.json`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / "autopilot_prs.json"


@contextmanager
def _non_nested_eos_local_lock(repo_root: Path | str, lock_filename: str, lock_kind: str) -> Iterator[Path]:
    held = _kernel_held_locks()
    if any(k != lock_kind for k in held):
        raise AutopilotLedgerError(
            f"Forbidden nested autopilot lock acquisition: {' -> '.join(held)} -> {lock_kind}"
        )
    root = Path(repo_root).expanduser().resolve()
    local_dir = _ensure_safe_eos_local_dir(root, create=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass
    lock_path = local_dir / lock_filename
    if os.path.islink(str(lock_path)) or lock_path.is_symlink():
        raise AutopilotLedgerError(f"Refusing symlinked {lock_filename}: {lock_path}")
    if lock_path.exists() and lock_path.is_dir():
        raise AutopilotLedgerError(f"Refusing directory at {lock_filename}: {lock_path}")
    _assert_safe_boundary_file(lock_path, boundary_root=local_dir, label=lock_filename)

    if lock_kind in held:
        yield lock_path
        return

    inproc = _kernel_inproc_lock(lock_path)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise AutopilotLedgerError(f"Lock target is not a regular file: {lock_path}")
            if os.name != "nt":
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_EX)
            held.append(lock_kind)
            try:
                yield lock_path
            finally:
                if held and held[-1] == lock_kind:
                    held.pop()
                elif lock_kind in held:
                    held.remove(lock_kind)
                if fcntl is not None:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    except OSError:
                        pass
        finally:
            os.close(fd)


@contextmanager
def autopilot_dispatch_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/autopilot_dispatch.lock``."""
    with _non_nested_eos_local_lock(repo_root, "autopilot_dispatch.lock", "autopilot_dispatch_lock") as lp:
        yield lp


@contextmanager
def autopilot_journal_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/autopilot_journal.lock``."""
    with _non_nested_eos_local_lock(repo_root, "autopilot_journal.lock", "autopilot_journal_lock") as lp:
        yield lp


@contextmanager
def wave_history_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/wave_history.lock``."""
    with _non_nested_eos_local_lock(repo_root, "wave_history.lock", "wave_history_lock") as lp:
        yield lp


@contextmanager
def autopilot_prs_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/autopilot_prs.lock``."""
    with _non_nested_eos_local_lock(repo_root, "autopilot_prs.lock", "autopilot_prs_lock") as lp:
        yield lp


def _read_eos_local_json(
    repo_root: Path | str,
    filename: str,
    default: Any,
    *,
    strict_permissions: bool = False,
) -> Any:
    root = Path(repo_root).expanduser().resolve()
    local_dir = _ensure_safe_eos_local_dir(root, create=False)
    target = local_dir / filename
    _assert_no_symlinked_eos_ancestors(target, boundary_root=root, label=filename)
    if os.path.islink(str(target)) or target.is_symlink():
        raise AutopilotLedgerError(f"Refusing symlinked {filename}: {target}")
    if not target.exists():
        return copy.deepcopy(default)
    _assert_safe_boundary_file(
        target,
        boundary_root=local_dir,
        label=filename,
        strict_permissions=strict_permissions,
    )
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(target), flags)
    except OSError as exc:
        raise AutopilotLedgerError(f"Failed to open {filename} ({target}): {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise AutopilotLedgerError(f"{filename} is not a regular file: {target}")
        if strict_permissions and os.name != "nt":
            mode_bits = stat.S_IMODE(st.st_mode)
            if mode_bits & 0o077:
                raise AutopilotLedgerError(
                    f"Unsafe permissions 0o{mode_bits:03o} on {filename} ({target}); expected 0o600"
                )
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            fd = -1
            raw = fh.read()
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
    if not raw.strip():
        return copy.deepcopy(default)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AutopilotLedgerError(f"Corrupted JSON in {filename} ({target}): {exc}") from exc


def _write_eos_local_json_0600(repo_root: Path | str, filename: str, payload: Any) -> Path:
    root = Path(repo_root).expanduser().resolve()
    local_dir = _ensure_safe_eos_local_dir(root, create=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass
    target = local_dir / filename
    _assert_no_symlinked_eos_ancestors(target, boundary_root=root, label=filename)
    _assert_safe_boundary_file(target, boundary_root=local_dir, label=filename)
    return _atomic_write_json_0600(target, payload)


def _is_pid_alive(pid: Any) -> bool:
    if isinstance(pid, bool) or pid is None:
        return False
    try:
        pid_int = int(pid)
    except (TypeError, ValueError):
        return False
    if pid_int <= 1:
        return False
    try:
        os.kill(pid_int, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


class _MacProcBsdInfo(ctypes.Structure):
    _fields_ = [
        ("pbi_flags", ctypes.c_uint32),
        ("pbi_status", ctypes.c_uint32),
        ("pbi_xstatus", ctypes.c_uint32),
        ("pbi_pid", ctypes.c_uint32),
        ("pbi_ppid", ctypes.c_uint32),
        ("pbi_uid", ctypes.c_uint32),
        ("pbi_gid", ctypes.c_uint32),
        ("pbi_ruid", ctypes.c_uint32),
        ("pbi_rgid", ctypes.c_uint32),
        ("pbi_svuid", ctypes.c_uint32),
        ("pbi_svgid", ctypes.c_uint32),
        ("rfu_1", ctypes.c_uint32),
        ("pbi_comm", ctypes.c_char * 16),
        ("pbi_name", ctypes.c_char * 32),
        ("pbi_nfiles", ctypes.c_uint32),
        ("pbi_pgid", ctypes.c_uint32),
        ("pbi_pjobc", ctypes.c_uint32),
        ("e_tdev", ctypes.c_uint32),
        ("e_tpgid", ctypes.c_uint32),
        ("pbi_nice", ctypes.c_int32),
        ("pbi_start_tvsec", ctypes.c_uint64),
        ("pbi_start_tvusec", ctypes.c_uint64),
    ]


_MAC_LIBC: Any = None
_MAC_LIBC_INIT = False


def get_process_started_at(pid: Any) -> str | None:
    """Return a best-effort cross-platform process start-time token to guard against PID reuse."""
    if isinstance(pid, bool) or pid is None:
        return None
    try:
        pid_int = int(pid)
    except (TypeError, ValueError):
        return None
    if pid_int <= 1:
        return None

    # 1. Linux /proc/<pid>/stat field 22 (starttime in clock ticks since boot)
    proc_stat = Path(f"/proc/{pid_int}/stat")
    if proc_stat.is_file():
        try:
            raw = proc_stat.read_text(encoding="utf-8", errors="replace").strip()
            rparen = raw.rfind(")")
            if rparen >= 0:
                after = raw[rparen + 1 :].strip().split()
                if len(after) >= 20 and after[19].isdigit():
                    return f"proc:{after[19]}"
        except OSError:
            pass

    # 2. macOS libproc proc_pidinfo(..., PROC_PIDTBSDINFO) — zero-subprocess & sandbox-safe
    if sys.platform == "darwin":
        global _MAC_LIBC, _MAC_LIBC_INIT
        if not _MAC_LIBC_INIT:
            _MAC_LIBC_INIT = True
            try:
                _MAC_LIBC = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
            except OSError:
                _MAC_LIBC = None
        if _MAC_LIBC is not None:
            try:
                info = _MacProcBsdInfo()
                res = _MAC_LIBC.proc_pidinfo(
                    pid_int,
                    3,  # PROC_PIDTBSDINFO
                    0,
                    ctypes.byref(info),
                    ctypes.sizeof(info),
                )
                if res == ctypes.sizeof(info) and info.pbi_start_tvsec > 0:
                    return f"darwin:{int(info.pbi_start_tvsec)}.{int(info.pbi_start_tvusec):06d}"
            except Exception:  # noqa: BLE001
                pass

    # 3. Best-effort `ps -o lstart=` fallback
    try:
        proc = subprocess.run(
            ["ps", "-o", "lstart=", "-p", str(pid_int)],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        if proc.returncode == 0:
            clean = " ".join((proc.stdout or "").strip().split())
            if clean:
                return f"ps:{clean}"
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _is_owner_process_alive(pid: Any, expected_started_at: Any = None) -> bool:
    """Return True iff ``pid`` is alive AND (when ``expected_started_at`` is known) not a reused PID."""
    if not _is_pid_alive(pid):
        return False
    expected = str(expected_started_at or "").strip()
    if not expected:
        return True
    actual = get_process_started_at(pid)
    if actual is None:
        return True
    return actual == expected


_EPIC_AUTOPILOT_LOCK_GUARD = threading.Lock()
_EPIC_AUTOPILOT_HELD_INPROC: set[str] = set()


def _normalize_epic_lock_slug(epic_id: str | None) -> str:
    clean = str(epic_id or "").strip()
    if not clean:
        return ""
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", clean).strip(".-") or "epic"
    if len(slug) > 48:
        digest = hashlib.sha256(clean.encode("utf-8")).hexdigest()[:8]
        slug = (slug[:39].rstrip(".-") or "epic") + f"-{digest}"
    return slug


def epic_autopilot_lock_path(repo_root: Path | str, epic_id: str | None = None) -> Path:
    """Return ``<repo_root>/.cns-local/locks/autopilot_<epic_slug>.lock`` (or ``autopilot_repo.lock``)."""
    slug = _normalize_epic_lock_slug(epic_id)
    fname = f"autopilot_{slug}.lock" if slug else "autopilot_repo.lock"
    return _repo_local_dir(repo_root) / "locks" / fname


def acquire_epic_autopilot_lock(
    repo_root: Path | str,
    *,
    epic_id: str | None = None,
) -> tuple[bool, tuple[int, Path] | None, Path]:
    """Acquire non-blocking ``LOCK_EX | LOCK_NB`` per-epic (or repo) Autopilot lock."""
    root = Path(repo_root).expanduser().resolve()
    local_dir = _ensure_safe_eos_local_dir(root, create=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass
    locks_dir = local_dir / "locks"
    if os.path.islink(str(locks_dir)) or locks_dir.is_symlink():
        raise AutopilotLedgerError(f"Refusing symlinked autopilot locks directory: {locks_dir}")
    locks_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(locks_dir, 0o700)
        except OSError:
            pass
    slug = _normalize_epic_lock_slug(epic_id)
    fname = f"autopilot_{slug}.lock" if slug else "autopilot_repo.lock"
    lock_path = locks_dir / fname
    if os.path.islink(str(lock_path)) or lock_path.is_symlink():
        raise AutopilotLedgerError(f"Refusing symlinked autopilot lockfile: {lock_path}")
    if lock_path.exists() and lock_path.is_dir():
        raise AutopilotLedgerError(f"Refusing directory at autopilot lockfile: {lock_path}")
    _assert_safe_boundary_file(lock_path, boundary_root=locks_dir, label=fname)

    real_key = os.path.realpath(str(lock_path))
    if fcntl is None:
        with _EPIC_AUTOPILOT_LOCK_GUARD:
            if real_key in _EPIC_AUTOPILOT_HELD_INPROC:
                return False, None, lock_path
            _EPIC_AUTOPILOT_HELD_INPROC.add(real_key)

    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(lock_path), flags, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise AutopilotLedgerError(f"Autopilot lock target is not a regular file: {lock_path}")
        if os.name != "nt":
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
        if fcntl is not None:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                if exc.errno in (errno.EAGAIN, errno.EACCES, errno.EWOULDBLOCK):
                    os.close(fd)
                    return False, None, lock_path
                raise
        try:
            meta = json.dumps(
                {
                    "pid": int(os.getpid()),
                    "owner_pid_started_at": get_process_started_at(os.getpid()),
                    "epic_id": str(epic_id or ""),
                    "acquired_at": _utc_iso(),
                },
                sort_keys=True,
            )
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, (meta + "\n").encode("utf-8"))
        except OSError:
            pass
        return True, (fd, lock_path), lock_path
    except Exception:
        if fcntl is None:
            with _EPIC_AUTOPILOT_LOCK_GUARD:
                _EPIC_AUTOPILOT_HELD_INPROC.discard(real_key)
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def release_epic_autopilot_lock(handle: tuple[int, Path] | None) -> None:
    """Release a handle returned by ``acquire_epic_autopilot_lock``."""
    if not handle:
        return
    fd, lock_path = handle
    real_key = os.path.realpath(str(lock_path))
    if fcntl is not None:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
    else:
        with _EPIC_AUTOPILOT_LOCK_GUARD:
            _EPIC_AUTOPILOT_HELD_INPROC.discard(real_key)
    try:
        os.close(fd)
    except OSError:
        pass


def resolve_effective_autopilot_limits(
    repo_root: Path | str,
    *,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve monotonically clamped Autopilot v2 caps from config, governance, and master_policy."""
    root = Path(repo_root).expanduser().resolve()
    eff_rc = dict(repo_config) if isinstance(repo_config, dict) else _load_repo_config_safe(root)
    eff_mp = _effective_master_policy_dict(master_policy=master_policy)

    ap_v2: dict[str, Any] = {
        "enabled": False,
        "self_heal_enabled": False,
        "max_self_heal_retries": DEFAULT_MAX_SELF_HEAL_RETRIES,
        "max_total_self_heal_retries_per_epic_24h": DEFAULT_MAX_TOTAL_SELF_HEAL_RETRIES_PER_EPIC_24H,
        "multi_wave_enabled": False,
        "max_waves": 1,
        "max_verifier_rounds": DEFAULT_MAX_VERIFIER_ROUNDS,
        "auto_pr_enabled": False,
        "auto_merge": False,
        "max_card_files": DEFAULT_MAX_CARD_FILES,
        "max_card_loc": DEFAULT_MAX_CARD_LOC,
        "max_runner_invocations_per_hour": DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR,
        "max_runner_wall_minutes_per_hour": DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR,
        "default_run_cost_floor_usd": DEFAULT_RUN_RESERVATION_USD,
        "consecutive_rollback_cooloff_threshold": 2,
        "rejected_pr_cooloff_threshold": 3,
        "canary_gate_enabled": True,
        "max_reflex_wakes_per_minute": 5,
    }
    ap_cfg: dict[str, Any] = {}
    try:
        import cns_config as _cns_cfg  # type: ignore[import-not-found]
        loaded_v2 = _cns_cfg.load_autopilot_v2_config(eff_rc, master_policy=eff_mp)
        if isinstance(loaded_v2, dict):
            ap_v2.update(loaded_v2)
        loaded_ap = _cns_cfg.load_autopilot_config(eff_rc, master_policy=eff_mp)
        if isinstance(loaded_ap, dict):
            ap_cfg = loaded_ap
    except Exception:  # noqa: BLE001
        pass

    gov: dict[str, Any] = {}
    try:
        import cns_mandates as _eos_man  # type: ignore[import-not-found]
        gov = _eos_man.load_effective_governance(root, master_policy=eff_mp)
    except Exception:  # noqa: BLE001
        gov = {}

    dials = gov.get("dials") if isinstance(gov.get("dials"), dict) else {}
    gov_configured = bool(gov.get("configured", False))

    inv_cap = min(
        DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR,
        int(ap_v2.get("max_runner_invocations_per_hour") or DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR),
    )
    if "max_runner_invocations_per_hour" in dials and not isinstance(dials["max_runner_invocations_per_hour"], bool):
        try:
            inv_cap = min(inv_cap, max(1, int(dials["max_runner_invocations_per_hour"])))
        except (TypeError, ValueError):
            pass

    wall_cap = min(
        DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR,
        int(ap_v2.get("max_runner_wall_minutes_per_hour") or DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR),
    )

    # Check direct master_policy / repo_config overrides for monotonic clamping
    for src in (
        eff_rc.get("autopilot_v2") if isinstance(eff_rc.get("autopilot_v2"), dict) else None,
        eff_rc.get("autopilot") if isinstance(eff_rc.get("autopilot"), dict) else None,
        eff_mp,
        eff_mp.get("autopilot") if isinstance(eff_mp.get("autopilot"), dict) else None,
        eff_mp.get("autopilot_v2") if isinstance(eff_mp.get("autopilot_v2"), dict) else None,
        eff_mp.get("dials") if isinstance(eff_mp.get("dials"), dict) else None,
    ):
        if not isinstance(src, dict):
            continue
        raw_inv = src.get("max_runner_invocations_per_hour")
        if raw_inv is not None and not isinstance(raw_inv, bool):
            try:
                inv_cap = min(inv_cap, max(1, int(raw_inv)))
            except (TypeError, ValueError):
                pass
        raw_wall = src.get("max_runner_wall_minutes_per_hour")
        if raw_wall is not None and not isinstance(raw_wall, bool):
            try:
                wall_cap = min(wall_cap, max(1, int(raw_wall)))
            except (TypeError, ValueError):
                pass

    floor_usd = DEFAULT_RUN_RESERVATION_USD
    for src in (
        ap_v2,
        eff_rc.get("autopilot_v2") if isinstance(eff_rc.get("autopilot_v2"), dict) else None,
        eff_mp,
        eff_mp.get("autopilot_v2") if isinstance(eff_mp.get("autopilot_v2"), dict) else None,
        eff_mp.get("autopilot") if isinstance(eff_mp.get("autopilot"), dict) else None,
        eff_mp.get("dials") if isinstance(eff_mp.get("dials"), dict) else None,
        dials,
    ):
        if not isinstance(src, dict):
            continue
        for fk in ("default_run_cost_floor_usd", "default_run_reservation_usd"):
            raw_f = src.get(fk)
            if raw_f is not None and not isinstance(raw_f, bool):
                try:
                    fv = float(raw_f)
                    if math.isfinite(fv) and fv > 0.0:
                        floor_usd = max(floor_usd, fv)
                except (TypeError, ValueError):
                    pass

    hourly_usd_cap: float | None = None
    if gov_configured and dials.get("spend_cap_hourly_usd") is not None:
        try:
            hv = float(dials["spend_cap_hourly_usd"])
            if math.isfinite(hv) and hv > 0.0:
                hourly_usd_cap = hv
        except (TypeError, ValueError):
            pass
    for src in (
        eff_rc.get("governance") if isinstance(eff_rc.get("governance"), dict) else None,
        eff_rc.get("budget_pacing") if isinstance(eff_rc.get("budget_pacing"), dict) else None,
        eff_mp.get("dials") if isinstance(eff_mp.get("dials"), dict) else None,
        eff_mp.get("governance") if isinstance(eff_mp.get("governance"), dict) else None,
        eff_mp.get("autopilot") if isinstance(eff_mp.get("autopilot"), dict) else None,
    ):
        if not isinstance(src, dict):
            continue
        for hk in ("spend_cap_hourly_usd", "hourly_cap_usd", "max_hourly_cap_usd"):
            raw_h = src.get(hk)
            if raw_h is not None and not isinstance(raw_h, bool):
                try:
                    hv = float(raw_h)
                    if math.isfinite(hv) and hv > 0.0:
                        hourly_usd_cap = hv if hourly_usd_cap is None else min(hourly_usd_cap, hv)
                except (TypeError, ValueError):
                    pass

    consult_before_reject = False
    consult_wait_seconds = DEFAULT_MAX_CONSULT_WAIT_SECONDS
    max_consult_rounds = DEFAULT_AUTOPILOT_MAX_CONSULT_ROUNDS
    for src in (
        eff_rc.get("autopilot_v2") if isinstance(eff_rc.get("autopilot_v2"), dict) else None,
        eff_rc.get("autopilot") if isinstance(eff_rc.get("autopilot"), dict) else None,
    ):
        if not isinstance(src, dict):
            continue
        if "consult_before_reject" in src and src["consult_before_reject"] is not None:
            consult_before_reject = _coerce_opt_bool_val(src["consult_before_reject"], False)
        if "consult_wait_seconds" in src and src["consult_wait_seconds"] is not None and not isinstance(src["consult_wait_seconds"], bool):
            try:
                wv = float(src["consult_wait_seconds"])
                if math.isfinite(wv):
                    consult_wait_seconds = max(0.0, min(MAX_CONSULT_WAIT_SECONDS, wv))
            except (TypeError, ValueError):
                pass
        if "max_consult_rounds" in src and src["max_consult_rounds"] is not None and not isinstance(src["max_consult_rounds"], bool):
            try:
                mr = int(src["max_consult_rounds"])
                max_consult_rounds = max(0, min(MAX_AUTOPILOT_CONSULT_ROUNDS, mr))
            except (TypeError, ValueError):
                pass
    for src in (
        eff_mp,
        eff_mp.get("autopilot") if isinstance(eff_mp.get("autopilot"), dict) else None,
        eff_mp.get("autopilot_v2") if isinstance(eff_mp.get("autopilot_v2"), dict) else None,
    ):
        if not isinstance(src, dict):
            continue
        if "consult_before_reject" in src and src["consult_before_reject"] is not None:
            if _coerce_opt_bool_val(src["consult_before_reject"], True) is False:
                consult_before_reject = False
        if "consult_wait_seconds" in src and src["consult_wait_seconds"] is not None and not isinstance(src["consult_wait_seconds"], bool):
            try:
                wv = float(src["consult_wait_seconds"])
                if math.isfinite(wv):
                    consult_wait_seconds = min(consult_wait_seconds, max(0.0, min(MAX_CONSULT_WAIT_SECONDS, wv)))
            except (TypeError, ValueError):
                pass
        if "max_consult_rounds" in src and src["max_consult_rounds"] is not None and not isinstance(src["max_consult_rounds"], bool):
            try:
                mr = int(src["max_consult_rounds"])
                max_consult_rounds = min(max_consult_rounds, max(0, min(MAX_AUTOPILOT_CONSULT_ROUNDS, mr)))
            except (TypeError, ValueError):
                pass

    max_consecutive_failures = int(
        ap_cfg.get("max_consecutive_failures")
        if ap_cfg.get("max_consecutive_failures") is not None
        else (ap_v2.get("max_consecutive_failures") if ap_v2.get("max_consecutive_failures") is not None else 3)
    )
    max_consecutive_failures = max(1, min(20, max_consecutive_failures))
    for src in (
        eff_rc.get("autopilot_v2") if isinstance(eff_rc.get("autopilot_v2"), dict) else None,
        eff_rc.get("autopilot") if isinstance(eff_rc.get("autopilot"), dict) else None,
    ):
        if isinstance(src, dict) and src.get("max_consecutive_failures") is not None and not isinstance(src.get("max_consecutive_failures"), bool):
            try:
                max_consecutive_failures = min(max_consecutive_failures, max(1, min(20, int(src["max_consecutive_failures"]))))
            except (TypeError, ValueError):
                pass
    for src in (
        eff_mp,
        eff_mp.get("autopilot") if isinstance(eff_mp.get("autopilot"), dict) else None,
        eff_mp.get("autopilot_v2") if isinstance(eff_mp.get("autopilot_v2"), dict) else None,
    ):
        if isinstance(src, dict) and src.get("max_consecutive_failures") is not None and not isinstance(src.get("max_consecutive_failures"), bool):
            try:
                max_consecutive_failures = min(max_consecutive_failures, max(1, min(20, int(src["max_consecutive_failures"]))))
            except (TypeError, ValueError):
                pass

    idle_timeout_seconds = float(
        ap_cfg.get("idle_timeout_seconds")
        if ap_cfg.get("idle_timeout_seconds") is not None
        else (ap_v2.get("idle_timeout_seconds") if ap_v2.get("idle_timeout_seconds") is not None else 120.0)
    )
    repeat_output_threshold = int(
        ap_cfg.get("repeat_output_threshold")
        if ap_cfg.get("repeat_output_threshold") is not None
        else (ap_v2.get("repeat_output_threshold") if ap_v2.get("repeat_output_threshold") is not None else 25)
    )
    repeat_output_window_seconds = float(
        ap_cfg.get("repeat_output_window_seconds")
        if ap_cfg.get("repeat_output_window_seconds") is not None
        else 60.0
    )
    runner_overrides = dict(ap_cfg.get("runner_overrides") or {}) if isinstance(ap_cfg.get("runner_overrides"), Mapping) else {}

    return {
        "autopilot_v2": ap_v2,
        "governance": gov,
        "governance_configured": gov_configured,
        "default_run_reservation_usd": floor_usd,
        "max_runner_invocations_per_hour": max(1, inv_cap),
        "max_runner_wall_minutes_per_hour": max(1, wall_cap),
        "spend_cap_hourly_usd": hourly_usd_cap,
        "max_card_files": max(1, int(ap_v2.get("max_card_files") or DEFAULT_MAX_CARD_FILES)),
        "max_card_loc": max(50, int(ap_v2.get("max_card_loc") or DEFAULT_MAX_CARD_LOC)),
        "max_verifier_rounds": max(1, int(ap_v2.get("max_verifier_rounds") or DEFAULT_MAX_VERIFIER_ROUNDS)),
        "max_self_heal_retries": max(0, int(ap_v2.get("max_self_heal_retries") if ap_v2.get("max_self_heal_retries") is not None else DEFAULT_MAX_SELF_HEAL_RETRIES)),
        "max_total_self_heal_retries_per_epic_24h": max(
            0,
            int(
                ap_v2.get("max_total_self_heal_retries_per_epic_24h")
                if ap_v2.get("max_total_self_heal_retries_per_epic_24h") is not None
                else DEFAULT_MAX_TOTAL_SELF_HEAL_RETRIES_PER_EPIC_24H
            ),
        ),
        "max_waves": max(1, int(ap_v2.get("max_waves") or 1)),
        "consult_before_reject": consult_before_reject,
        "consult_wait_seconds": consult_wait_seconds,
        "max_consult_rounds": max_consult_rounds,
        "max_consecutive_failures": max_consecutive_failures,
        "idle_timeout_seconds": idle_timeout_seconds,
        "repeat_output_threshold": repeat_output_threshold,
        "repeat_output_window_seconds": repeat_output_window_seconds,
        "runner_overrides": runner_overrides,
    }


def _empty_budget_reservations_doc() -> dict[str, Any]:
    return {"schema_version": 1, "reservations": {}, "invocations": []}


def _prune_and_normalize_reservations_doc(doc: Any, *, now_ts: float) -> dict[str, Any]:
    if not isinstance(doc, dict):
        return _empty_budget_reservations_doc()
    raw_res = doc.get("reservations")
    res_map: dict[str, dict[str, Any]] = {}
    if isinstance(raw_res, dict):
        for rid, rec in raw_res.items():
            if not isinstance(rec, dict):
                continue
            item = dict(rec)
            created_ts = float(item.get("created_ts") or 0.0)
            status = str(item.get("status") or "active")
            if status == "active":
                age = now_ts - created_ts if created_ts > 0 else 0.0
                pid = item.get("owner_pid")
                pid_dead = (pid is not None) and not _is_owner_process_alive(
                    pid, item.get("owner_pid_started_at")
                )
                if pid_dead or age > DEFAULT_RESERVATION_TTL_SECONDS:
                    item["status"] = "released_stale"
                    item["reconciled_at"] = _utc_iso()
            # Keep active reservations + recent 24h reconciled records
            if item["status"] == "active" or (created_ts >= now_ts - 86400.0):
                res_map[str(rid)] = item

    raw_invs = doc.get("invocations")
    invs: list[dict[str, Any]] = []
    if isinstance(raw_invs, list):
        cutoff = now_ts - 86400.0
        for inv in raw_invs:
            if not isinstance(inv, dict):
                continue
            ts_val = float(inv.get("ts") or 0.0)
            if ts_val >= cutoff:
                invs.append(dict(inv))
    return {
        "schema_version": 1,
        "reservations": res_map,
        "invocations": invs[-1000:],
    }


def load_budget_reservations(repo_root: Path | str, *, now_ts: float | None = None) -> dict[str, Any]:
    """Load `.eos-local/budget_reservations.json` safely (lock-free atomic snapshot read)."""
    now = time.time() if now_ts is None else float(now_ts)
    raw = _read_eos_local_json(repo_root, "budget_reservations.json", _empty_budget_reservations_doc())
    return _prune_and_normalize_reservations_doc(raw, now_ts=now)


def compute_effective_wall_minutes_for_card(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    *,
    total_elapsed_seconds: float | int,
    now_ts: float | None = None,
) -> float:
    """Compute effective wall minutes for a card excluding ``cns_human_wait`` paused intervals."""
    try:
        import cns_human_wait as _eos_human_wait  # type: ignore[import-not-found]
    except ImportError:
        from . import cns_human_wait as _eos_human_wait  # type: ignore[no-redef]
    return _eos_human_wait.compute_effective_wall_minutes(
        repo_root,
        epic_id,
        card_id,
        total_elapsed_seconds=total_elapsed_seconds,
        now_ts=now_ts,
    )


def _effective_invocations_wall_seconds(
    repo_root: Path,
    invocations: Sequence[Mapping[str, Any]],
    *,
    hour_cutoff: float,
    now_ts: float,
) -> float:
    """Sum rolling 1h runner wall seconds while subtracting ``cns_human_wait`` paused intervals."""
    try:
        import cns_human_wait as _eos_human_wait  # type: ignore[import-not-found]
    except ImportError:
        from . import cns_human_wait as _eos_human_wait  # type: ignore[no-redef]

    raw_by_card: dict[tuple[str, str], float] = {}
    unattributed_s = 0.0
    for inv in invocations:
        if float(inv.get("ts") or 0.0) < hour_cutoff:
            continue
        raw_s = max(0.0, float(inv.get("wall_seconds") or 0.0))
        explicit_paused = max(0.0, float(inv.get("paused_wall_seconds") or 0.0))
        eff_raw_s = max(0.0, raw_s - explicit_paused)
        cuid = str(inv.get("card_uid") or "").strip()
        if "/" in cuid:
            eid, cid = cuid.split("/", 1)
            eid = eid.strip()
            cid = cid.strip()
            if eid and cid:
                raw_by_card[(eid, cid)] = raw_by_card.get((eid, cid), 0.0) + eff_raw_s
                continue
        unattributed_s += eff_raw_s

    total_s = unattributed_s
    for (eid, cid), card_raw_s in raw_by_card.items():
        try:
            eff_min = _eos_human_wait.compute_effective_wall_minutes(
                repo_root,
                eid,
                cid,
                total_elapsed_seconds=card_raw_s,
                now_ts=now_ts,
            )
            total_s += max(0.0, eff_min * 60.0)
        except Exception:  # noqa: BLE001
            total_s += card_raw_s
    return total_s


def get_budget_reservation_summary(repo_root: Path | str, *, now_ts: float | None = None) -> dict[str, Any]:
    """Compute active reserved USD and rolling 1h invocation/wall-time/spend totals."""
    root = Path(repo_root).expanduser().resolve()
    now = time.time() if now_ts is None else float(now_ts)
    doc = load_budget_reservations(root, now_ts=now)
    active_usd = 0.0
    active_count = 0
    for rec in doc["reservations"].values():
        if rec.get("status") == "active":
            active_count += 1
            active_usd += max(0.0, float(rec.get("reserved_usd") or 0.0))

    hour_cutoff = now - 3600.0
    inv_1h = 0
    cost_1h = 0.0
    for inv in doc["invocations"]:
        if float(inv.get("ts") or 0.0) >= hour_cutoff:
            inv_1h += 1
            cost_1h += max(0.0, float(inv.get("cost_usd") or 0.0))
    wall_s_1h = _effective_invocations_wall_seconds(root, doc["invocations"], hour_cutoff=hour_cutoff, now_ts=now)

    return {
        "active_reservations": active_count,
        "active_reserved_usd": round(active_usd, 6),
        "invocations_last_hour": inv_1h,
        "wall_minutes_last_hour": round(wall_s_1h / 60.0, 4),
        "cost_usd_last_hour": round(cost_1h, 6),
    }


def reserve_dispatch_slots(
    repo_root: Path | str,
    *,
    candidates: Sequence[Mapping[str, Any]],
    cap_usd: float,
    base_spent_usd: float,
    reservation_usd: float = DEFAULT_RUN_RESERVATION_USD,
    max_invocations_per_hour: int = DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR,
    max_wall_minutes_per_hour: int = DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR,
    hourly_cap_usd: float | None = None,
    max_active_workers: int | None = None,
    dry_run: bool = False,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Atomically admit & reserve budget + hourly rate + worker slots under ``autopilot_dispatch_lock``."""
    root = Path(repo_root).expanduser().resolve()
    now = time.time() if now_ts is None else float(now_ts)
    per_run_usd = max(DEFAULT_RUN_RESERVATION_USD, float(reservation_usd))
    eff_cap = float(cap_usd)
    eff_base_spent = max(0.0, float(base_spent_usd))
    max_inv = max(1, int(max_invocations_per_hour))
    max_wall_min = max(1.0, float(max_wall_minutes_per_hour))
    eff_max_workers = max(1, int(max_active_workers)) if max_active_workers is not None else None

    with autopilot_dispatch_lock(root):
        raw = _read_eos_local_json(root, "budget_reservations.json", _empty_budget_reservations_doc())
        doc = _prune_and_normalize_reservations_doc(raw, now_ts=now)

        active_recs = [
            rec for rec in doc["reservations"].values() if rec.get("status") == "active"
        ]
        active_worker_slots = len(active_recs)
        active_usd = sum(
            max(0.0, float(rec.get("reserved_usd") or 0.0))
            for rec in active_recs
        )
        hour_cutoff = now - 3600.0
        inv_1h = sum(1 for inv in doc["invocations"] if float(inv.get("ts") or 0.0) >= hour_cutoff)
        wall_min_1h = _effective_invocations_wall_seconds(
            root, doc["invocations"], hour_cutoff=hour_cutoff, now_ts=now
        ) / 60.0
        cost_1h = sum(
            max(0.0, float(inv.get("cost_usd") or 0.0))
            for inv in doc["invocations"]
            if float(inv.get("ts") or 0.0) >= hour_cutoff
        )

        if eff_max_workers is not None and active_worker_slots >= eff_max_workers:
            return {
                "allowed": False,
                "reason": "concurrency_cap",
                "reserved": [],
                "active_reservations": active_worker_slots,
                "effective_spent_usd": round(eff_base_spent + active_usd, 6),
                "active_reserved_usd": round(active_usd, 6),
                "invocations_last_hour": inv_1h,
                "wall_minutes_last_hour": round(wall_min_1h, 4),
            }

        effective_spent = eff_base_spent + active_usd
        if eff_cap > 0.0 and effective_spent >= eff_cap:
            return {
                "allowed": False,
                "reason": "hard_cap_breached",
                "reserved": [],
                "effective_spent_usd": round(effective_spent, 6),
                "active_reserved_usd": round(active_usd, 6),
                "invocations_last_hour": inv_1h,
                "wall_minutes_last_hour": round(wall_min_1h, 4),
            }
        if hourly_cap_usd is not None and (cost_1h + active_usd) >= float(hourly_cap_usd):
            return {
                "allowed": False,
                "reason": "hourly_spend_cap_breached",
                "reserved": [],
                "effective_spent_usd": round(effective_spent, 6),
                "active_reserved_usd": round(active_usd, 6),
                "invocations_last_hour": inv_1h,
                "wall_minutes_last_hour": round(wall_min_1h, 4),
            }
        if inv_1h >= max_inv:
            return {
                "allowed": False,
                "reason": "max_runner_invocations_per_hour_exceeded",
                "reserved": [],
                "effective_spent_usd": round(effective_spent, 6),
                "active_reserved_usd": round(active_usd, 6),
                "invocations_last_hour": inv_1h,
                "wall_minutes_last_hour": round(wall_min_1h, 4),
            }
        if wall_min_1h >= max_wall_min:
            return {
                "allowed": False,
                "reason": "max_runner_wall_minutes_per_hour_exceeded",
                "reserved": [],
                "effective_spent_usd": round(effective_spent, 6),
                "active_reserved_usd": round(active_usd, 6),
                "invocations_last_hour": inv_1h,
                "wall_minutes_last_hour": round(wall_min_1h, 4),
            }

        admitted: list[dict[str, Any]] = []
        proj_spent = effective_spent
        proj_inv = inv_1h
        proj_cost_1h = cost_1h + active_usd
        cur_owner_pid = int(os.getpid())
        cur_owner_started = get_process_started_at(cur_owner_pid)
        for cand in candidates:
            if eff_max_workers is not None and (active_worker_slots + len(admitted)) >= eff_max_workers:
                break
            if eff_cap > 0.0 and (proj_spent + per_run_usd) > eff_cap + 1e-9:
                break
            if hourly_cap_usd is not None and (proj_cost_1h + per_run_usd) > float(hourly_cap_usd) + 1e-9:
                break
            if proj_inv >= max_inv:
                break
            rid = f"res-{uuid.uuid4().hex[:12]}"
            rec = {
                "reservation_id": rid,
                "card_uid": str(cand.get("card_uid") or ""),
                "epic_id": str(cand.get("epic_id") or ""),
                "card_id": str(cand.get("card_id") or ""),
                "runner": str(cand.get("runner") or ""),
                "reserved_usd": round(per_run_usd, 6),
                "actual_usd": None,
                "owner_pid": cur_owner_pid,
                "owner_pid_started_at": cur_owner_started,
                "run_token": str(cand.get("run_token") or ""),
                "status": "active",
                "created_at": _utc_iso(),
                "created_ts": now,
                "reconciled_at": None,
            }
            admitted.append(rec)
            proj_spent += per_run_usd
            proj_cost_1h += per_run_usd
            proj_inv += 1

        if not admitted:
            return {
                "allowed": False,
                "reason": "reservation_would_exceed_cap",
                "reserved": [],
                "effective_spent_usd": round(effective_spent, 6),
                "active_reserved_usd": round(active_usd, 6),
                "invocations_last_hour": inv_1h,
                "wall_minutes_last_hour": round(wall_min_1h, 4),
            }

        if not dry_run:
            for rec in admitted:
                doc["reservations"][rec["reservation_id"]] = rec
                doc["invocations"].append(
                    {
                        "ts": now,
                        "created_at": rec["created_at"],
                        "card_uid": rec["card_uid"],
                        "runner": rec["runner"],
                        "wall_seconds": 0.0,
                        "cost_usd": rec["reserved_usd"],
                        "reservation_id": rec["reservation_id"],
                        "status": "active",
                    }
                )
            _write_eos_local_json_0600(root, "budget_reservations.json", doc)

        return {
            "allowed": True,
            "reason": "reserved",
            "reserved": admitted,
            "effective_spent_usd": round(proj_spent, 6),
            "active_reserved_usd": round(active_usd + (0.0 if dry_run else len(admitted) * per_run_usd), 6),
            "invocations_last_hour": proj_inv,
            "wall_minutes_last_hour": round(wall_min_1h, 4),
        }


def reconcile_budget_reservation(
    repo_root: Path | str,
    reservation_id: str,
    *,
    actual_cost_usd: float | None = None,
    tokens: int = 0,
    wall_seconds: float = 0.0,
    runner: str = "",
    card_uid: str = "",
    actor: str = "",
    model: str = "",
    session_id: str = "",
    claim_epoch: int = 0,
    attempt_outcome: str = "completed",
    record_usage: bool = True,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Reconcile an active budget reservation on runner exit and log spend via ``cns_device``."""
    root = Path(repo_root).expanduser().resolve()
    now = time.time() if now_ts is None else float(now_ts)
    clean_rid = str(reservation_id or "").strip()
    clean_wall = max(0.0, float(wall_seconds or 0.0))

    reconciled_cost = 0.0
    reserved_floor = DEFAULT_RUN_RESERVATION_USD
    rec_card_uid = str(card_uid or "").strip()
    rec_runner = str(runner or "").strip()
    cost_source = "estimated_floor"

    with autopilot_dispatch_lock(root):
        raw = _read_eos_local_json(root, "budget_reservations.json", _empty_budget_reservations_doc())
        doc = _prune_and_normalize_reservations_doc(raw, now_ts=now)
        rec = doc["reservations"].get(clean_rid)
        if isinstance(rec, dict):
            reserved_floor = max(DEFAULT_RUN_RESERVATION_USD, float(rec.get("reserved_usd") or DEFAULT_RUN_RESERVATION_USD))
            if not rec_card_uid:
                rec_card_uid = str(rec.get("card_uid") or "")
            if not rec_runner:
                rec_runner = str(rec.get("runner") or "")

        if (
            actual_cost_usd is not None
            and not isinstance(actual_cost_usd, bool)
            and math.isfinite(float(actual_cost_usd))
            and float(actual_cost_usd) > 0.0
        ):
            reconciled_cost = round(float(actual_cost_usd), 6)
            cost_source = "explicit"
        else:
            # Conservative floor: missing or $0.00 runner telemetry cannot bypass USD caps.
            reconciled_cost = round(reserved_floor, 6)
            cost_source = "estimated_floor"

        if isinstance(rec, dict):
            rec["actual_usd"] = reconciled_cost
            rec["wall_seconds"] = round(clean_wall, 3)
            rec["status"] = "reconciled"
            rec["reconciled_at"] = _utc_iso()
            doc["reservations"][clean_rid] = rec

        for inv in doc["invocations"]:
            if inv.get("reservation_id") == clean_rid:
                inv["wall_seconds"] = round(clean_wall, 3)
                inv["cost_usd"] = reconciled_cost
                inv["status"] = "completed"
                break

        _write_eos_local_json_0600(root, "budget_reservations.json", doc)

    # Record reconciled spend outside autopilot_dispatch_lock (zero nested locks!).
    usage_event: dict[str, Any] | None = None
    if record_usage:
        try:
            import cns_device as _eos_dev  # type: ignore[import-not-found]
            usage_event = _eos_dev.record_usage_event(
                root,
                kind="autopilot_run",
                card_uid=rec_card_uid,
                tokens=max(0, int(tokens or 0)),
                cost_usd=reconciled_cost,
                cost_source=cost_source if cost_source in getattr(_eos_dev, "VALID_COST_SOURCES", ("explicit",)) else "explicit",
                actor=actor,
                model=model,
                runner=rec_runner,
                wall_seconds=clean_wall,
                session_id=session_id,
                claim_epoch=max(0, int(claim_epoch or 0)),
                attempt_outcome=attempt_outcome if attempt_outcome in getattr(_eos_dev, "VALID_ATTEMPT_OUTCOMES", ("verified_done",)) else "verified_done",
                source_fingerprint=f"ap-res:{clean_rid}" if clean_rid else "",
            )
        except Exception:  # noqa: BLE001
            usage_event = None

    return {
        "ok": True,
        "reservation_id": clean_rid,
        "reconciled_cost_usd": reconciled_cost,
        "cost_source": cost_source,
        "wall_seconds": round(clean_wall, 3),
        "usage_event": usage_event,
    }


def _empty_journal_doc() -> dict[str, Any]:
    return {"schema_version": 1, "entries": {}}


def load_autopilot_journal(repo_root: Path | str) -> dict[str, Any]:
    """Load `.eos-local/autopilot_journal.json` safely."""
    raw = _read_eos_local_json(repo_root, "autopilot_journal.json", _empty_journal_doc())
    if not isinstance(raw, dict):
        raise AutopilotLedgerError("autopilot_journal.json must be a JSON object")
    entries = raw.get("entries")
    if entries is None:
        entries = {}
    elif not isinstance(entries, dict):
        raise AutopilotLedgerError("autopilot_journal.json 'entries' must be a mapping")
    return {
        "schema_version": int(raw.get("schema_version") or 1),
        "entries": {str(k): dict(v) for k, v in entries.items() if isinstance(v, dict)},
    }


def create_journal_entry(
    repo_root: Path | str,
    *,
    run_id: str | None = None,
    run_token: str = "",
    card_uid: str,
    epic_id: str,
    epic_root: str = "",
    card_id: str,
    claim_epoch: int,
    agent: str,
    session_id: str,
    worktree: str = "",
    branch: str | None = None,
    reservation_id: str = "",
    mandate_epoch: int = 1,
    owner_pid: int | None = None,
    owner_pid_started_at: str | None = None,
    lease_holder: str | None = None,
    fencing_token: int | None = None,
    lease_ref: str | None = None,
) -> dict[str, Any]:
    """Create a transactional ``CLAIMED`` entry in ``0o600`` ``.eos-local/autopilot_journal.json``."""
    root = Path(repo_root).expanduser().resolve()
    rid = str(run_id or f"run-{uuid.uuid4().hex[:12]}").strip()
    now_iso = _utc_iso()
    eff_owner_pid = int(os.getpid()) if owner_pid is None else int(owner_pid)
    eff_owner_started = (
        str(owner_pid_started_at)
        if owner_pid_started_at is not None
        else get_process_started_at(eff_owner_pid)
    )
    entry: dict[str, Any] = {
        "run_id": rid,
        "run_token": str(run_token or ""),
        "card_uid": scrub_secrets(card_uid).strip()[:128],
        "epic_id": scrub_secrets(epic_id).strip()[:64],
        "epic_root": str(epic_root or ""),
        "card_id": scrub_secrets(card_id).strip()[:64],
        "claim_epoch": max(0, int(claim_epoch)),
        "agent": scrub_secrets(agent).strip()[:64],
        "session_id": scrub_secrets(session_id).strip()[:96],
        "owner_pid": eff_owner_pid,
        "owner_pid_started_at": eff_owner_started,
        "child_pid": None,
        "child_pid_started_at": None,
        "child_pgid": None,
        "worktree": str(worktree or ""),
        "branch": str(branch) if branch else None,
        "phase": "CLAIMED",
        "has_non_empty_diff": False,
        "diff_within_cap": True,
        "verify_receipt_fresh": False,
        "cross_model_status": "none",
        "verifier_rounds": 0,
        "retries_used": 0,
        "reservation_id": str(reservation_id or ""),
        "mandate_epoch": max(1, int(mandate_epoch)),
        "lease_holder": scrub_secrets(str(lease_holder)).strip()[:128] if lease_holder else None,
        "fencing_token": int(fencing_token) if fencing_token is not None else None,
        "lease_ref": str(lease_ref).strip()[:256] if lease_ref else None,
        "created_at": now_iso,
        "updated_at": now_iso,
        "reason": "",
    }
    with autopilot_journal_lock(root):
        doc = load_autopilot_journal(root)
        doc["entries"][rid] = entry
        if len(doc["entries"]) > 500:
            # Trim oldest terminal entries while retaining all active entries
            active_items = [(k, v) for k, v in doc["entries"].items() if v.get("phase") in JOURNAL_ACTIVE_PHASES]
            term_items = [(k, v) for k, v in doc["entries"].items() if v.get("phase") not in JOURNAL_ACTIVE_PHASES]
            kept = dict(term_items[-400:] + active_items)
            doc["entries"] = kept
        _write_eos_local_json_0600(root, "autopilot_journal.json", doc)
    return dict(entry)


def transition_journal_phase(
    repo_root: Path | str,
    run_id: str,
    new_phase: str,
    **updates: Any,
) -> dict[str, Any]:
    """Advance a 4-phase journal row atomically, enforcing Exit-0 phantom-win invariants."""
    clean_phase = str(new_phase or "").strip().upper()
    if clean_phase not in JOURNAL_PHASES:
        raise AutopilotPolicyError(f"Invalid journal phase {new_phase!r}; expected one of {JOURNAL_PHASES}")
    root = Path(repo_root).expanduser().resolve()
    rid = str(run_id or "").strip()

    with autopilot_journal_lock(root):
        doc = load_autopilot_journal(root)
        cur = doc["entries"].get(rid)
        if not isinstance(cur, dict):
            raise AutopilotLedgerError(f"Autopilot journal entry {rid!r} not found")
        entry = dict(cur)
        prev_phase = str(entry.get("phase") or "CLAIMED")
        for k, v in updates.items():
            if k in ("run_id", "created_at"):
                continue
            if k == "reason" and v is not None:
                entry[k] = scrub_secrets(str(v)).strip()[:280]
            else:
                entry[k] = v
        if "child_pid" in updates and updates["child_pid"] is not None and "child_pid_started_at" not in updates:
            entry["child_pid_started_at"] = get_process_started_at(updates["child_pid"])

        # Enforce TLA+ invariant NoUnverifiedExit0Win:
        # Runner exit-0 can NEVER jump directly from CLAIMED/RUNNING to DONE/PR_OPENED.
        if clean_phase in ("DONE", "PR_OPENED"):
            if prev_phase in ("CLAIMED", "RUNNING"):
                raise AutopilotPolicyError(
                    f"Refusing Exit-0 phantom win: cannot transition directly from {prev_phase} to {clean_phase}"
                )
            diff_ok = bool(entry.get("has_non_empty_diff")) or (
                clean_phase == "DONE" and bool(entry.get("readonly_audit_zero_diff"))
            )
            if not (
                diff_ok
                and bool(entry.get("diff_within_cap"))
                and bool(entry.get("verify_receipt_fresh"))
                and str(entry.get("cross_model_status") or "").lower() == "pass"
            ):
                raise AutopilotPolicyError(
                    f"Refusing unverified transition to {clean_phase}: requires non-empty diff "
                    "(or readonly_audit_zero_diff for DONE), diff within cap, fresh HEAD verify receipt, "
                    "and cross-model verifier PASS"
                )

        entry["phase"] = clean_phase
        entry["updated_at"] = _utc_iso()
        doc["entries"][rid] = entry
        _write_eos_local_json_0600(root, "autopilot_journal.json", doc)
    return dict(entry)


def reconcile_autopilot_crash_journal(repo_root: Path | str) -> dict[str, Any]:
    """Deterministic Crash Reconciler recovering orphaned active journal entries & reservations."""
    root = Path(repo_root).expanduser().resolve()
    recovered: list[dict[str, Any]] = []
    res_ids_to_release: list[str] = []

    with autopilot_journal_lock(root):
        raw_path = autopilot_journal_path(root)
        if not raw_path.exists() and not raw_path.is_symlink():
            return {"ok": True, "recovered_count": 0, "recovered": []}
        doc = load_autopilot_journal(root)
        changed = False
        for rid, rec in doc["entries"].items():
            if rec.get("phase") not in JOURNAL_ACTIVE_PHASES:
                continue
            owner_alive = _is_owner_process_alive(rec.get("owner_pid"), rec.get("owner_pid_started_at"))
            child_alive = _is_owner_process_alive(rec.get("child_pid"), rec.get("child_pid_started_at"))
            if owner_alive or child_alive:
                continue
            updated = dict(rec)
            updated["previous_phase"] = rec.get("phase")
            updated["phase"] = "REWOUND_TODO"
            updated["reason"] = "crash_orphan_reconciled"
            updated["reconciled_at"] = _utc_iso()
            updated["updated_at"] = updated["reconciled_at"]
            doc["entries"][rid] = updated
            recovered.append(dict(updated))
            if updated.get("reservation_id"):
                res_ids_to_release.append(str(updated["reservation_id"]))
            changed = True
        if changed:
            _write_eos_local_json_0600(root, "autopilot_journal.json", doc)

    # Release orphaned budget reservations in a separate non-nested lock block
    if res_ids_to_release or budget_reservations_path(root).exists():
        now = time.time()
        with autopilot_dispatch_lock(root):
            if budget_reservations_path(root).exists():
                raw_res = _read_eos_local_json(root, "budget_reservations.json", _empty_budget_reservations_doc())
                rdoc = _prune_and_normalize_reservations_doc(raw_res, now_ts=now)
                changed_res = False
                for r_id in res_ids_to_release:
                    r_rec = rdoc["reservations"].get(r_id)
                    if isinstance(r_rec, dict) and r_rec.get("status") == "active":
                        r_rec["status"] = "released_stale"
                        r_rec["reconciled_at"] = _utc_iso()
                        changed_res = True
                if changed_res or rdoc != raw_res:
                    _write_eos_local_json_0600(root, "budget_reservations.json", rdoc)

    return {
        "ok": True,
        "recovered_count": len(recovered),
        "recovered": recovered,
    }


_RETRY_ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?\b")
_RETRY_HMS_RE = re.compile(r"\b\d{2}:\d{2}:\d{2}(?:\.\d+)?\b")
_RETRY_TMP_PATH_RE = re.compile(r"(?:/private)?/(?:tmp|var/folders)/[^\s:\"']+")
_RETRY_HOME_PATH_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+)[^\s:\"']*")
_RETRY_FILE_LINE_RE = re.compile(r"([A-Za-z0-9_./-]+\.[A-Za-z0-9_]+):\d+(?::\d+)?")
_RETRY_LINE_NUM_RE = re.compile(r"\bline\s+\d+\b", re.IGNORECASE)
_RETRY_HEX_ADDR_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
_RETRY_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_RETRY_DURATION_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|s)\b")
_RETRY_PID_RE = re.compile(r"\bpid\s*[=:]\s*\d+\b", re.IGNORECASE)
_TEST_PASSED_RE = re.compile(r"\b(\d+)\s+passed\b", re.IGNORECASE)
_TEST_FAILED_RE = re.compile(r"\b(\d+)\s+(?:failed|errors?)\b", re.IGNORECASE)


def _normalize_retry_loop_text(text: str | None) -> str:
    """Normalize failure output by stripping line numbers, timestamps, hex addrs, and tmp/home paths."""
    s = scrub_secrets(str(text or ""))
    s = _RETRY_ISO_TS_RE.sub("<TS>", s)
    s = _RETRY_HMS_RE.sub("<TS>", s)
    s = _RETRY_TMP_PATH_RE.sub("<TMP_PATH>", s)
    s = _RETRY_HOME_PATH_RE.sub("<HOME_PATH>", s)
    s = _RETRY_FILE_LINE_RE.sub(r"\1:<LINE>", s)
    s = _RETRY_LINE_NUM_RE.sub("line <LINE>", s)
    s = _RETRY_UUID_RE.sub("<UUID>", s)
    s = _RETRY_HEX_ADDR_RE.sub("<HEX>", s)
    s = _RETRY_PID_RE.sub("pid=<PID>", s)
    s = _RETRY_DURATION_RE.sub("<DUR>", s)
    return " ".join(s.lower().split())


def compute_failure_signature(text: str | None) -> str:
    """Return canonical SHA-256 failure signature of normalized failure text."""
    norm = _normalize_retry_loop_text(text)
    if not norm:
        return "sha256:empty"
    return "sha256:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()


def parse_test_counts(text: str | None) -> tuple[int | None, int | None]:
    """Extract ``(passed_count, failed_count)`` from test runner output when present."""
    raw = str(text or "")
    passed_vals = [int(m.group(1)) for m in _TEST_PASSED_RE.finditer(raw)]
    failed_vals = [int(m.group(1)) for m in _TEST_FAILED_RE.finditer(raw)]
    passed = passed_vals[-1] if passed_vals else None
    failed = failed_vals[-1] if failed_vals else None
    if passed is not None and failed is None:
        failed = 0
    if failed is not None and passed is None:
        passed = 0
    return passed, failed


def evaluate_monotonic_test_progress(
    prev_failed: int | None,
    new_failed: int | None,
    *,
    prev_passed: int | None = None,
    new_passed: int | None = None,
) -> bool:
    """Return True iff test failures did not increase and passing tests did not decrease."""
    if prev_failed is not None and new_failed is not None:
        if int(new_failed) > int(prev_failed):
            return False
    if prev_passed is not None and new_passed is not None:
        if int(new_passed) < int(prev_passed):
            return False
    return True


def compute_diff_and_inverse_hashes(diff_text: str | None) -> tuple[str, str]:
    """Compute canonical ``(forward_diff_hash, inverse_diff_hash)`` over added/removed diff lines."""
    adds: list[str] = []
    removes: list[str] = []
    for line in str(diff_text or "").splitlines():
        if line.startswith(("+++", "---", "diff --git", "index ", "@@")):
            continue
        if line.startswith("+"):
            adds.append(line[1:])
        elif line.startswith("-"):
            removes.append(line[1:])
    if not adds and not removes:
        return "", ""
    fwd_raw = json.dumps({"adds": sorted(adds), "removes": sorted(removes)}, ensure_ascii=False, separators=(",", ":"))
    inv_raw = json.dumps({"adds": sorted(removes), "removes": sorted(adds)}, ensure_ascii=False, separators=(",", ":"))
    return (
        "sha256:" + hashlib.sha256(fwd_raw.encode("utf-8")).hexdigest(),
        "sha256:" + hashlib.sha256(inv_raw.encode("utf-8")).hexdigest(),
    )


def _empty_wave_history_doc() -> dict[str, Any]:
    return {"schema_version": 1, "events": []}


def load_wave_history(repo_root: Path | str) -> dict[str, Any]:
    """Load ``0o600`` ``.eos-local/wave_history.json`` safely."""
    raw = _read_eos_local_json(repo_root, "wave_history.json", _empty_wave_history_doc())
    if not isinstance(raw, dict):
        raise AutopilotLedgerError("wave_history.json must be a JSON object")
    events = raw.get("events")
    if events is None:
        events = []
    elif not isinstance(events, list):
        raise AutopilotLedgerError("wave_history.json 'events' must be a list")
    return {
        "schema_version": int(raw.get("schema_version") or 1),
        "events": [dict(e) for e in events if isinstance(e, dict)],
    }


def record_wave_history_event(
    repo_root: Path | str,
    *,
    epic_id: str,
    card_id: str,
    card_uid: str = "",
    wave: int = 1,
    kind: str = "self_heal_retry",
    outcome: str = "loss",
    failure_signature: str = "",
    diff_hash: str = "",
    inverse_diff_hash: str = "",
    files: Sequence[str] = (),
    failed_tests: int | None = None,
    passed_tests: int | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Append a wave / self-heal event atomically to ``0o600`` ``.eos-local/wave_history.json``."""
    root = Path(repo_root).expanduser().resolve()
    now = time.time() if now_ts is None else float(now_ts)
    ev: dict[str, Any] = {
        "ts": now,
        "recorded_at": _utc_iso(),
        "epic_id": scrub_secrets(epic_id).strip()[:64],
        "card_id": scrub_secrets(card_id).strip()[:64],
        "card_uid": scrub_secrets(card_uid or f"{epic_id}/{card_id}").strip()[:128],
        "wave": max(1, int(wave)),
        "kind": scrub_secrets(kind).strip()[:64],
        "outcome": scrub_secrets(outcome).strip()[:32],
        "failure_signature": str(failure_signature or ""),
        "diff_hash": str(diff_hash or ""),
        "inverse_diff_hash": str(inverse_diff_hash or ""),
        "files": [scrub_secrets(str(f)).strip()[:160] for f in (files or ())[:50]],
        "failed_tests": int(failed_tests) if failed_tests is not None else None,
        "passed_tests": int(passed_tests) if passed_tests is not None else None,
    }
    with wave_history_lock(root):
        doc = load_wave_history(root)
        events = [e for e in doc["events"] if float(e.get("ts") or 0.0) >= now - (7 * 86400.0)]
        events.append(ev)
        doc["events"] = events[-1000:]
        _write_eos_local_json_0600(root, "wave_history.json", doc)
    return ev


def evaluate_self_heal_candidate(
    repo_root: Path | str,
    *,
    epic_id: str,
    card_id: str,
    card_uid: str = "",
    retries_used: int,
    max_retries: int = DEFAULT_MAX_SELF_HEAL_RETRIES,
    max_epic_retries_24h: int = DEFAULT_MAX_TOTAL_SELF_HEAL_RETRIES_PER_EPIC_24H,
    failure_text: str = "",
    prior_signatures: Sequence[str] = (),
    prev_failed: int | None = None,
    new_failed: int | None = None,
    prev_passed: int | None = None,
    new_passed: int | None = None,
    diff_text: str = "",
    files_changed: int = 0,
    total_loc: int = 0,
    max_card_files: int = DEFAULT_MAX_CARD_FILES,
    max_card_loc: int = DEFAULT_MAX_CARD_LOC,
    kill_switch_clear: bool = True,
    freeze_clear: bool = True,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Evaluate self-heal retry eligibility via signature, monotonic progress, churn, and Lean gate."""
    root = Path(repo_root).expanduser().resolve()
    now = time.time() if now_ts is None else float(now_ts)
    eff_uid = card_uid or f"{epic_id}/{card_id}"
    cur_sig = compute_failure_signature(failure_text)
    fwd_hash, inv_hash = compute_diff_and_inverse_hashes(diff_text)

    doc = load_wave_history(root)
    cutoff_24h = now - 86400.0
    epic_retries_24h = sum(
        1
        for e in doc["events"]
        if e.get("epic_id") == epic_id
        and e.get("kind") == "self_heal_retry"
        and float(e.get("ts") or 0.0) >= cutoff_24h
    )
    card_events = [
        e for e in doc["events"]
        if (e.get("card_uid") == eff_uid or (e.get("epic_id") == epic_id and e.get("card_id") == card_id))
        and float(e.get("ts") or 0.0) >= cutoff_24h
    ]

    seen_sigs = {str(s) for s in (prior_signatures or ()) if str(s) and str(s) != "sha256:empty"}
    for e in card_events:
        esig = str(e.get("failure_signature") or "")
        if esig and esig != "sha256:empty":
            seen_sigs.add(esig)
    repeat_signature = cur_sig != "sha256:empty" and cur_sig in seen_sigs

    inverse_patch_detected = False
    if fwd_hash:
        for e in card_events:
            if e.get("inverse_diff_hash") and e.get("inverse_diff_hash") == fwd_hash:
                inverse_patch_detected = True
                break

    # 3-wave churn: >= 3 distinct waves with non-win outcomes in 24h for this card
    churn_waves = {
        int(e.get("wave") or 1)
        for e in card_events
        if str(e.get("outcome") or "").lower() != "win"
    }
    three_wave_churn = len(churn_waves) >= 3

    retry_budget_ok = (int(retries_used) < int(max_retries)) and (epic_retries_24h < int(max_epic_retries_24h))
    distinct_signature = not (repeat_signature or inverse_patch_detected or three_wave_churn)
    monotonic_progress = evaluate_monotonic_test_progress(
        prev_failed,
        new_failed,
        prev_passed=prev_passed,
        new_passed=new_passed,
    )
    diff_within_cap = (int(files_changed) <= int(max_card_files)) and (int(total_loc) <= int(max_card_loc))

    import cns_v19_gates as _v19_gates  # type: ignore[import-not-found]
    gate_decision = _v19_gates.evaluate_self_heal_retry_gate(
        retry_budget_ok=retry_budget_ok,
        distinct_signature=distinct_signature,
        monotonic_progress=monotonic_progress,
        diff_within_cap=diff_within_cap,
        kill_switch_clear=bool(kill_switch_clear),
        freeze_clear=bool(freeze_clear),
    )
    return {
        "allow": gate_decision == "allow_self_heal_retry",
        "gate_decision": gate_decision,
        "failure_signature": cur_sig,
        "diff_hash": fwd_hash,
        "inverse_diff_hash": inv_hash,
        "epic_retries_24h": epic_retries_24h,
        "repeat_signature": repeat_signature,
        "inverse_patch_detected": inverse_patch_detected,
        "three_wave_churn": three_wave_churn,
        "retry_budget_ok": retry_budget_ok,
        "distinct_signature": distinct_signature,
        "monotonic_progress": monotonic_progress,
        "diff_within_cap": diff_within_cap,
    }


def _empty_autopilot_prs_doc() -> dict[str, Any]:
    return {"schema_version": 1, "prs": []}


def load_autopilot_prs(repo_root: Path | str) -> dict[str, Any]:
    """Load ``0o600`` ``.eos-local/autopilot_prs.json`` safely."""
    raw = _read_eos_local_json(repo_root, "autopilot_prs.json", _empty_autopilot_prs_doc())
    if not isinstance(raw, dict):
        raise AutopilotLedgerError("autopilot_prs.json must be a JSON object")
    prs = raw.get("prs")
    if prs is None:
        prs = []
    elif not isinstance(prs, list):
        raise AutopilotLedgerError("autopilot_prs.json 'prs' must be a list")
    return {
        "schema_version": int(raw.get("schema_version") or 1),
        "prs": [dict(p) for p in prs if isinstance(p, dict)],
    }


def record_autopilot_pr(repo_root: Path | str, pr_record: Mapping[str, Any]) -> dict[str, Any]:
    """Record or update an open Draft Auto-PR entry in ``0o600`` ``.eos-local/autopilot_prs.json``."""
    root = Path(repo_root).expanduser().resolve()
    entry: dict[str, Any] = {
        "card_uid": scrub_secrets(str(pr_record.get("card_uid") or "")).strip()[:128],
        "epic_id": scrub_secrets(str(pr_record.get("epic_id") or "")).strip()[:64],
        "card_id": scrub_secrets(str(pr_record.get("card_id") or "")).strip()[:64],
        "owner_repo": scrub_secrets(str(pr_record.get("owner_repo") or "")).strip()[:128],
        "pr_number": pr_record.get("pr_number"),
        "url": scrub_secrets(str(pr_record.get("url") or "")).strip()[:256],
        "branch": scrub_secrets(str(pr_record.get("branch") or "")).strip()[:160],
        "base_branch": scrub_secrets(str(pr_record.get("base_branch") or "main")).strip()[:128],
        "status": scrub_secrets(str(pr_record.get("status") or "open")).strip()[:32],
        "draft": True,
        "decision_ids": [scrub_secrets(str(d)).strip()[:64] for d in (pr_record.get("decision_ids") or ()) if str(d).strip()],
        "created_at": str(pr_record.get("created_at") or _utc_iso()),
        "updated_at": _utc_iso(),
    }
    with autopilot_prs_lock(root):
        doc = load_autopilot_prs(root)
        prs = [
            p for p in doc["prs"]
            if not (
                p.get("branch") == entry["branch"]
                and p.get("owner_repo") == entry["owner_repo"]
            )
        ]
        prs.append(entry)
        doc["prs"] = prs[-500:]
        _write_eos_local_json_0600(root, "autopilot_prs.json", doc)
    return entry


def resolve_headless_worker_model_route(
    repo_root: Path | str,
    *,
    card_meta: Mapping[str, Any] | None = None,
    is_quarantined: bool = False,
    surface: str = "headless_worker",
    persona: Mapping[str, Any] | None = None,
    persona_model_profile: str | None = None,
) -> dict[str, Any]:
    """Resolve optional per-task model router config for Autopilot ``headless_worker`` / ``cross_model_verifier``."""
    try:
        import cns_llm_router as _eos_llm_router
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_llm_router as _eos_llm_router

    eff_surface = surface if surface in _eos_llm_router.TASK_SURFACES else "headless_worker"
    if persona is not None and eff_surface == "headless_worker":
        p_role = str(persona.get("role") or "").strip().lower()
        if p_role in VERIFIER_PERSONA_ROLES:
            eff_surface = "cross_model_verifier"

    cfg = _eos_llm_router.load_effective_models_config(
        repo_root,
        surface=eff_surface,
        card_meta=card_meta,
        is_quarantined=is_quarantined,
    )
    card_override = dict(cfg["card_override"])
    override_ok = not (bool(card_override.get("requested")) and not bool(card_override.get("allowed")))

    selected_profile = str(cfg["selected_profile"])
    selected_profile_config = dict(cfg["selected_profile_config"])

    # Honor trusted repo-config persona model_profile when card did not explicitly override
    if override_ok and not card_override.get("requested"):
        p_prof = str(
            persona_model_profile
            or (persona.get("model_profile") if isinstance(persona, Mapping) else "")
            or ""
        ).strip()
        if not p_prof and isinstance(persona, Mapping) and str(persona.get("model_tier") or "").strip():
            tier_fn = getattr(cns_security, "resolve_model_tier_to_router_profile", None) if cns_security is not None else None
            if callable(tier_fn):
                try:
                    t_res = tier_fn(str(persona["model_tier"]), repo_root=repo_root)
                    if isinstance(t_res, Mapping) and t_res.get("model_profile"):
                        p_prof = str(t_res["model_profile"]).strip()
                    elif isinstance(t_res, str):
                        p_prof = t_res.strip()
                except Exception:  # noqa: BLE001
                    pass
        if p_prof and p_prof in cfg["profiles"]:
            selected_profile = p_prof
            selected_profile_config = dict(cfg["profiles"][p_prof])

    provider = str(selected_profile_config.get("provider") or "local").strip()
    model_id = str(selected_profile_config.get("model") or "eos-local").strip()
    model_family = _eos_llm_router.resolve_model_family(model_id, provider=provider)

    return {
        "ok": override_ok,
        "gate_decision": "allow" if override_ok else "deny_untrusted_card_override",
        "reason": "" if override_ok else str(card_override.get("reason") or "deny_untrusted_card_override"),
        "surface": eff_surface,
        "selected_profile": selected_profile,
        "selected_profile_config": selected_profile_config,
        "provider": provider,
        "model": model_id,
        "model_family": model_family,
        "card_override": card_override,
        "caps": cfg["caps"],
    }


# ---------------------------------------------------------------------------
# 7. Periodic Status Reports & Durable Status Record (S2-01)
# ---------------------------------------------------------------------------

AUTOPILOT_STATUS_LOG_FILENAME = "autopilot_status_log.jsonl"
AUTOPILOT_STATUS_MD_FILENAME = "AUTOPILOT_STATUS.md"
AUTOPILOT_STATUS_LOCK_FILENAME = "autopilot_status.lock"
VALID_AUTOPILOT_STATES: tuple[str, ...] = (
    "idle",
    "running",
    "completed",
    "paused_awaiting_human",
    "stopped_breaker",
)
ESCALATION_TIER_LABELS: dict[int, str] = {
    0: "Tier 0 — Normal / Auto-Continue",
    1: "Tier 1 — Warn & Continue",
    2: "Tier 2 — Card Quarantined & Siblings Continue",
    3: "Tier 3 — Emergency Hard Halt",
}
_OI_HEADER_OR_MSG_RE = re.compile(
    r"(?:##\s+OI-\d{8}-\d{6}-\d{3}\b[^\n]*|(?:^|\n)\s*-\s+\*\*message:\*\*[^\n]*)",
    re.IGNORECASE,
)
_OI_INLINE_BODY_RE = re.compile(
    r"\b(OI-\d{8}-\d{6}-\d{3})\b\s*(?:[:—-]\s*[^\n]+)?",
)
_DURATION_WINDOW_RE = re.compile(r"^\s*(\d+)\s*([smhdw])\s*$", re.IGNORECASE)


def _import_cns_config_mod() -> Any:
    try:
        import cns_config as mod  # type: ignore[import-not-found]
        return mod
    except ImportError:
        from . import cns_config as mod  # type: ignore[no-redef]
        return mod


def autopilot_status_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_status.lock`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / AUTOPILOT_STATUS_LOCK_FILENAME


def autopilot_status_log_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_status_log.jsonl`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / AUTOPILOT_STATUS_LOG_FILENAME


def autopilot_status_md_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/AUTOPILOT_STATUS.md`` (or ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / AUTOPILOT_STATUS_MD_FILENAME


def tracked_autopilot_status_md_path(
    repo_root: Path | str,
    epic_root: Path | str | None = None,
) -> Path:
    """Return opt-in tracked ``<epic>/_cns/generated/AUTOPILOT_STATUS.md`` or ``_cns/generated/AUTOPILOT_STATUS.md``."""
    cns_cfg = _import_cns_config_mod()
    root = Path(repo_root).expanduser().resolve()
    if epic_root is not None:
        ep = Path(epic_root).expanduser().resolve()
        meta_dir = cns_cfg.resolve_epic_meta_dir(ep)
        return meta_dir / "generated" / AUTOPILOT_STATUS_MD_FILENAME
    cns_dir = root / "_cns"
    legacy_dir = root / "_eos"
    meta_dir = legacy_dir if (legacy_dir.is_dir() and not cns_dir.is_dir()) else cns_dir
    return meta_dir / "generated" / AUTOPILOT_STATUS_MD_FILENAME


@contextmanager
def autopilot_status_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.cns-local/autopilot_status.lock``."""
    with _non_nested_eos_local_lock(repo_root, AUTOPILOT_STATUS_LOCK_FILENAME, "autopilot_status_lock") as lp:
        yield lp


def _strip_owner_inbox_leaks(text: str | None) -> str:
    """Ensure raw OWNER_INBOX.md body content can never leak into status outputs (keep OI-* IDs only)."""
    s = str(text or "")
    if not s:
        return ""
    s = _OI_HEADER_OR_MSG_RE.sub(
        lambda m: "\n[OWNER_INBOX directive (metadata only)]" if m.group(0).startswith("\n") else "[OWNER_INBOX directive (metadata only)]",
        s,
    )

    def _repl_oi(match: re.Match[str]) -> str:
        full = match.group(0)
        oid = match.group(1)
        if full.strip() == oid:
            return oid
        if "(metadata only" in full.lower():
            return full
        return f"{oid} (metadata only)"

    return _OI_INLINE_BODY_RE.sub(_repl_oi, s)


def _scrub_private_status_text(
    text: str | None,
    *,
    repo_root: Path,
    private_epic_ids: Sequence[str] | set[str] | frozenset[str] = (),
    private_card_uids: Sequence[str] | set[str] | frozenset[str] = (),
) -> str:
    """Scrub secrets, host paths, OWNER_INBOX bodies, and private stream/epic/card references."""
    s = scrub_secrets(_strip_owner_inbox_leaks(text))
    if not s:
        return ""
    s = re.sub(r"\.(?:cns|eos)-local(?:/[^\s`'\"\)\],>]+)?", "[redacted]", s)
    s = re.sub(r"(?:internal/private|internal/founder-private)(?:/[^\s`'\"\)\],>]+)?", "[redacted]", s, flags=re.IGNORECASE)
    s = re.sub(r"/private/[^\s`'\"\)\],>]+", "[redacted]", s, flags=re.IGNORECASE)
    for uid in sorted({str(u).strip() for u in private_card_uids if str(u or "").strip()}, key=len, reverse=True):
        s = re.sub(rf"(?<![A-Za-z0-9_]){re.escape(uid)}(?![A-Za-z0-9_])", "[redacted]", s)
    for ep_id in sorted({str(e).strip() for e in private_epic_ids if str(e or "").strip()}, key=len, reverse=True):
        s = re.sub(rf"(?<![A-Za-z0-9_]){re.escape(ep_id)}(?![A-Za-z0-9_])", "[redacted]", s)
    return s


def _scrub_private_status_obj(
    obj: Any,
    *,
    repo_root: Path,
    private_epic_ids: Sequence[str] | set[str] | frozenset[str] = (),
    private_card_uids: Sequence[str] | set[str] | frozenset[str] = (),
) -> Any:
    if isinstance(obj, str):
        return _scrub_private_status_text(
            obj,
            repo_root=repo_root,
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
        )
    if isinstance(obj, list):
        return [
            _scrub_private_status_obj(
                item,
                repo_root=repo_root,
                private_epic_ids=private_epic_ids,
                private_card_uids=private_card_uids,
            )
            for item in obj
        ]
    if isinstance(obj, tuple):
        return [
            _scrub_private_status_obj(
                item,
                repo_root=repo_root,
                private_epic_ids=private_epic_ids,
                private_card_uids=private_card_uids,
            )
            for item in obj
        ]
    if isinstance(obj, dict):
        return {
            _scrub_private_status_text(
                str(k),
                repo_root=repo_root,
                private_epic_ids=private_epic_ids,
                private_card_uids=private_card_uids,
            ): _scrub_private_status_obj(
                v,
                repo_root=repo_root,
                private_epic_ids=private_epic_ids,
                private_card_uids=private_card_uids,
            )
            for k, v in obj.items()
        }
    return obj


def parse_since_window(since: str | None, *, now_ts: float | None = None) -> float | None:
    """Parse ``since`` window (e.g. ``'24h'``, ``'30m'``, ``'7d'``, ``'all'``, or ISO-8601 UTC) into epoch seconds."""
    if since is None:
        return None
    raw = str(since).strip()
    if not raw or raw.lower() in ("all", "0", "none"):
        return None
    base_now = float(now_ts) if now_ts is not None else time.time()
    m = _DURATION_WINDOW_RE.fullmatch(raw)
    if m:
        qty = int(m.group(1))
        unit = m.group(2).lower()
        mult = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[unit]
        return max(0.0, base_now - float(qty * mult))
    iso_cand = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        dt = datetime.fromisoformat(iso_cand)
    except ValueError as exc:
        raise ValueError(
            f"Invalid --since window {since!r}; expected duration like '30m', '24h', '7d' or ISO-8601 timestamp"
        ) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _normalize_status_record(
    raw: Mapping[str, Any],
    *,
    seq: int = 1,
    repo_root: Path,
    private_epic_ids: set[str] | frozenset[str] = frozenset(),
    private_card_uids: set[str] | frozenset[str] = frozenset(),
) -> dict[str, Any]:
    now_epoch = float(raw.get("ts_epoch") if raw.get("ts_epoch") is not None else time.time())
    ts_utc = str(raw.get("ts_utc") or "").strip()
    if not ts_utc:
        ts_utc = datetime.fromtimestamp(now_epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    raw_state = str(raw.get("state") or "idle").strip().lower()
    state = raw_state if raw_state in VALID_AUTOPILOT_STATES else "idle"

    try:
        tier_val = int(raw.get("escalation_tier") if raw.get("escalation_tier") is not None else 0)
    except (TypeError, ValueError):
        tier_val = 0
    escalation_tier = max(0, min(3, tier_val))

    prog_in = raw.get("progress") if isinstance(raw.get("progress"), Mapping) else {}
    progress = {
        "cards_completed_session": max(0, int(prog_in.get("cards_completed_session") or 0)),
        "cards_completed_since_last_report": max(0, int(prog_in.get("cards_completed_since_last_report") or 0)),
        "cards_in_progress": max(0, int(prog_in.get("cards_in_progress") or 0)),
        "cards_held_blocked": max(0, int(prog_in.get("cards_held_blocked") or 0)),
        "cards_remaining_ready": max(0, int(prog_in.get("cards_remaining_ready") or 0)),
        "waves_executed": max(0, int(prog_in.get("waves_executed") or 0)),
        "wave_current": max(0, int(prog_in.get("wave_current") or 0)),
    }

    bud_in = raw.get("budget") if isinstance(raw.get("budget"), Mapping) else {}
    cap_24h = bud_in.get("cap_usd_24h", bud_in.get("cap_usd"))
    sess_cap = bud_in.get("session_cap_usd")
    budget = {
        "spend_band": str(bud_in.get("spend_band") or "green").strip().lower(),
        "spent_usd_24h": round(float(bud_in.get("spent_usd_24h", bud_in.get("spent_usd", 0.0)) or 0.0), 4),
        "cap_usd_24h": round(float(cap_24h), 4) if cap_24h is not None else None,
        "session_cost_usd": round(float(bud_in.get("session_cost_usd") or 0.0), 4),
        "session_cap_usd": round(float(sess_cap), 4) if sess_cap is not None else None,
        "invocations_last_hour": max(0, int(bud_in.get("invocations_last_hour") or 0)),
        "wall_minutes_last_hour": round(float(bud_in.get("wall_minutes_last_hour") or 0.0), 3),
    }

    brk_in = raw.get("breakers") if isinstance(raw.get("breakers"), Mapping) else {}
    breakers = {
        "kill_switch_active": bool(brk_in.get("kill_switch_active", False)),
        "board_paused": bool(brk_in.get("board_paused", False)),
        "autopilot_frozen": bool(brk_in.get("autopilot_frozen", False)),
        "canary_active": bool(brk_in.get("canary_active", False)),
        "cooloff_active": bool(brk_in.get("cooloff_active", False)),
        "consecutive_failures": max(0, int(brk_in.get("consecutive_failures") or 0)),
        "max_consecutive_failures": max(1, int(brk_in.get("max_consecutive_failures") or DEFAULT_MAX_CONSECUTIVE_FAILURES)),
        "consecutive_fuse_tripped": bool(brk_in.get("consecutive_fuse_tripped", False)),
        "quarantined_cards": [str(x).strip() for x in (brk_in.get("quarantined_cards") or ()) if str(x or "").strip()],
    }

    ws_raw = raw.get("why_stopped")
    why_stopped: dict[str, Any] | None = None
    if isinstance(ws_raw, Mapping) and (ws_raw.get("code") or ws_raw.get("summary")):
        why_stopped = {
            "code": str(ws_raw.get("code") or "stopped").strip(),
            "summary": _strip_owner_inbox_leaks(str(ws_raw.get("summary") or "")).strip()[:400],
        }
    elif isinstance(ws_raw, str) and ws_raw.strip():
        why_stopped = {
            "code": ws_raw.strip()[:64],
            "summary": _strip_owner_inbox_leaks(ws_raw).strip()[:400],
        }

    what_succeeded = [
        str(x).strip() for x in (raw.get("what_succeeded") or ()) if str(x or "").strip()
    ][:50]

    blockers_out: list[dict[str, Any]] = []
    for blk in raw.get("blockers") or ():
        if not isinstance(blk, Mapping):
            continue
        blockers_out.append(
            {
                "card_uid": str(blk.get("card_uid") or "").strip(),
                "kind": str(blk.get("kind") or "blocked").strip(),
                "decision_id": str(blk.get("decision_id")).strip() if blk.get("decision_id") else None,
                "reason": _strip_owner_inbox_leaks(str(blk.get("reason") or "")).strip()[:300],
                "quarantine_until_human": bool(blk.get("quarantine_until_human", False)),
            }
        )

    q_human_raw = raw.get("question_for_human")
    question_for_human = (
        _strip_owner_inbox_leaks(str(q_human_raw)).strip()[:400]
        if q_human_raw is not None and str(q_human_raw).strip()
        else None
    )
    resume_raw = raw.get("resume_command")
    resume_command = (
        str(resume_raw).strip()[:300]
        if resume_raw is not None and str(resume_raw).strip()
        else None
    )

    epic_val = str(raw.get("epic_id") or "").strip() or None
    rec: dict[str, Any] = {
        "schema_version": 1,
        "seq": max(1, int(seq)),
        "ts_utc": ts_utc,
        "ts_epoch": round(now_epoch, 3),
        "trigger": str(raw.get("trigger") or "manual").strip()[:64],
        "run_id": str(raw.get("run_id") or "").strip()[:96],
        "epic_id": epic_val,
        "state": state,
        "escalation_tier": escalation_tier,
        "runner": str(raw.get("runner") or "").strip()[:64],
        "profile": str(raw.get("profile") or "").strip()[:64],
        "progress": progress,
        "budget": budget,
        "breakers": breakers,
        "why_stopped": why_stopped,
        "what_succeeded": what_succeeded,
        "blockers": blockers_out,
        "question_for_human": question_for_human,
        "resume_command": resume_command,
        "is_private": bool(raw.get("is_private", False)),
    }

    if not rec["is_private"]:
        if _is_private_record(
            rec,
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
            repo_root=repo_root,
        ):
            rec["is_private"] = True
        else:
            for item_uid in what_succeeded:
                if _is_private_record(
                    {"card_uid": item_uid},
                    private_epic_ids=private_epic_ids,
                    private_card_uids=private_card_uids,
                    repo_root=repo_root,
                ):
                    rec["is_private"] = True
                    break
            if not rec["is_private"]:
                for blk in blockers_out:
                    if _is_private_record(
                        blk,
                        private_epic_ids=private_epic_ids,
                        private_card_uids=private_card_uids,
                        repo_root=repo_root,
                    ):
                        rec["is_private"] = True
                        break
            if not rec["is_private"] and private_epic_ids:
                hints = " ".join(
                    str(x)
                    for x in (
                        epic_val or "",
                        (why_stopped or {}).get("summary") or "",
                        question_for_human or "",
                        resume_command or "",
                    )
                    if x
                )
                if _is_private_text_hint(
                    hints,
                    private_epic_ids=private_epic_ids,
                    private_card_uids=private_card_uids,
                    repo_root=repo_root,
                ):
                    rec["is_private"] = True

    return scrub_obj_secrets(rec)


def _read_status_log_unlocked(repo_root: Path) -> list[dict[str, Any]]:
    local_dir = _ensure_safe_eos_local_dir(repo_root, create=False)
    log_path = autopilot_status_log_path(repo_root)
    _assert_no_symlinked_eos_ancestors(log_path, boundary_root=repo_root, label=AUTOPILOT_STATUS_LOG_FILENAME)
    if os.path.islink(str(log_path)) or log_path.is_symlink():
        raise AutopilotLedgerError(f"Refusing symlinked {AUTOPILOT_STATUS_LOG_FILENAME}: {log_path}")
    if not log_path.exists():
        return []
    _assert_safe_boundary_file(log_path, boundary_root=local_dir, label=AUTOPILOT_STATUS_LOG_FILENAME)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(log_path), flags)
    except OSError as exc:
        raise AutopilotLedgerError(f"Failed to open {AUTOPILOT_STATUS_LOG_FILENAME} ({log_path}): {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise AutopilotLedgerError(f"{AUTOPILOT_STATUS_LOG_FILENAME} is not a regular file: {log_path}")
        with os.fdopen(fd, "r", encoding="utf-8") as handle:
            raw_text = handle.read()
    except AutopilotLedgerError:
        raise
    except Exception as exc:
        raise AutopilotLedgerError(f"Failed to read {AUTOPILOT_STATUS_LOG_FILENAME} ({log_path}): {exc}") from exc

    records: list[dict[str, Any]] = []
    for lineno, line in enumerate(raw_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise AutopilotLedgerError(
                f"Corrupted JSON on line {lineno} of {AUTOPILOT_STATUS_LOG_FILENAME} ({log_path}): {exc}"
            ) from exc
        if not isinstance(obj, dict):
            raise AutopilotLedgerError(
                f"Expected JSON object on line {lineno} of {AUTOPILOT_STATUS_LOG_FILENAME} ({log_path})"
            )
        records.append(obj)
    return records


def _record_matches_epic_filter(record: Mapping[str, Any], epic_filter: str | None) -> bool:
    if not epic_filter:
        return True
    clean_filter = str(epic_filter).strip().rstrip("/")
    if not clean_filter:
        return True
    filter_name = Path(clean_filter).name.casefold()
    rec_ep = str(record.get("epic_id") or "").strip()
    if rec_ep:
        if rec_ep.casefold() == clean_filter.casefold() or Path(rec_ep).name.casefold() == filter_name:
            return True
    for uid in record.get("what_succeeded") or ():
        if "/" in str(uid) and str(uid).split("/", 1)[0].strip().casefold() in (clean_filter.casefold(), filter_name):
            return True
    for blk in record.get("blockers") or ():
        if isinstance(blk, Mapping):
            buid = str(blk.get("card_uid") or "")
            if "/" in buid and buid.split("/", 1)[0].strip().casefold() in (clean_filter.casefold(), filter_name):
                return True
    return False


def _filter_status_record_for_privacy(
    record: Mapping[str, Any],
    *,
    repo_root: Path,
    private_epic_ids: set[str],
    private_card_uids: set[str],
) -> dict[str, Any]:
    rec = dict(record)
    rec["what_succeeded"] = [
        uid
        for uid in (rec.get("what_succeeded") or ())
        if not _is_private_record(
            {"card_uid": str(uid)},
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
            repo_root=repo_root,
        )
    ]
    rec["blockers"] = [
        _scrub_private_status_obj(
            blk,
            repo_root=repo_root,
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
        )
        for blk in (rec.get("blockers") or ())
        if isinstance(blk, Mapping)
        and not _is_private_record(
            blk,
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
            repo_root=repo_root,
        )
    ]
    if rec.get("why_stopped"):
        rec["why_stopped"] = _scrub_private_status_obj(
            rec["why_stopped"],
            repo_root=repo_root,
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
        )
    if rec.get("question_for_human"):
        rec["question_for_human"] = _scrub_private_status_text(
            rec["question_for_human"],
            repo_root=repo_root,
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
        )
    if rec.get("resume_command"):
        rec["resume_command"] = _scrub_private_status_text(
            rec["resume_command"],
            repo_root=repo_root,
            private_epic_ids=private_epic_ids,
            private_card_uids=private_card_uids,
        )
    if rec.get("epic_id") and _is_private_record(
        {"epic_id": rec["epic_id"]},
        private_epic_ids=private_epic_ids,
        private_card_uids=private_card_uids,
        repo_root=repo_root,
    ):
        rec["epic_id"] = "[redacted]"
    return scrub_obj_secrets(rec)


def load_autopilot_status_log(
    repo_root: Path | str,
    *,
    since_epoch: float | None = None,
    epic_id: str | None = None,
    limit: int | None = None,
    exclude_private: bool = False,
    newest_first: bool = True,
) -> list[dict[str, Any]]:
    """Load status log entries from ``.cns-local/autopilot_status_log.jsonl`` with optional filters."""
    root = Path(repo_root).expanduser().resolve()
    entries = _read_status_log_unlocked(root)
    priv_epics, priv_uids = _collect_private_epic_scope(root) if exclude_private else (set(), set())

    filtered: list[dict[str, Any]] = []
    for raw_entry in entries:
        if since_epoch is not None:
            try:
                ts_ep = float(raw_entry.get("ts_epoch") or 0.0)
            except (TypeError, ValueError):
                ts_ep = 0.0
            if ts_ep < float(since_epoch):
                continue
        if epic_id and not _record_matches_epic_filter(raw_entry, epic_id):
            continue
        if exclude_private:
            if _is_private_record(
                raw_entry,
                private_epic_ids=priv_epics,
                private_card_uids=priv_uids,
                repo_root=root,
            ):
                continue
            filtered.append(
                _filter_status_record_for_privacy(
                    raw_entry,
                    repo_root=root,
                    private_epic_ids=priv_epics,
                    private_card_uids=priv_uids,
                )
            )
        else:
            filtered.append(dict(raw_entry))

    if newest_first:
        filtered.reverse()
    if limit is not None and limit > 0:
        filtered = filtered[: int(limit)]
    return filtered


def render_autopilot_status_markdown(
    report_or_record: Mapping[str, Any],
    *,
    repo_root: Path | str | None = None,
    repo_name: str | None = None,
    exclude_private: bool = False,
) -> str:
    """Render canonical ``AUTOPILOT_STATUS.md`` (secret-scrubbed, zero OWNER_INBOX body leaks)."""
    root = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    priv_epics: set[str] = set()
    priv_uids: set[str] = set()
    if exclude_private and root is not None:
        priv_epics, priv_uids = _collect_private_epic_scope(root)

    def _clean(txt: Any) -> str:
        if exclude_private and root is not None:
            return _scrub_private_status_text(
                str(txt or ""),
                repo_root=root,
                private_epic_ids=priv_epics,
                private_card_uids=priv_uids,
            )
        return scrub_secrets(_strip_owner_inbox_leaks(str(txt or "")))

    epic_label = _clean(
        report_or_record.get("epic_id")
        or (report_or_record.get("active_run") or {}).get("epic_id")
        or repo_name
        or (root.name if root is not None else "Repository")
    ) or "Repository"
    state = str(report_or_record.get("state") or "idle").strip().lower()
    try:
        tier = max(0, min(3, int(report_or_record.get("escalation_tier") or 0)))
    except (TypeError, ValueError):
        tier = 0
    tier_desc = ESCALATION_TIER_LABELS.get(tier, f"Tier {tier}")

    ts_utc = _clean(report_or_record.get("ts_utc") or _utc_iso())
    trigger = _clean(report_or_record.get("trigger") or "status")
    run_id = _clean(
        report_or_record.get("run_id")
        or (report_or_record.get("active_run") or {}).get("run_id")
        or "none"
    )
    runner = _clean(
        report_or_record.get("runner")
        or (report_or_record.get("active_run") or {}).get("runner")
        or "none"
    )
    profile = _clean(
        report_or_record.get("profile")
        or (report_or_record.get("active_run") or {}).get("profile")
        or "basic"
    )

    budget = report_or_record.get("budget") if isinstance(report_or_record.get("budget"), Mapping) else {}
    band = _clean(budget.get("spend_band") or "green")
    spent_24h = float(budget.get("spent_usd_24h", budget.get("spent_usd", 0.0)) or 0.0)
    cap_24h = budget.get("cap_usd_24h", budget.get("cap_usd"))
    cap_str = f"${float(cap_24h):.2f}" if cap_24h is not None else "unlimited"
    sess_cost = float(budget.get("session_cost_usd") or 0.0)
    sess_cap = budget.get("session_cap_usd")
    sess_str = f"; ${sess_cost:.2f} / ${float(sess_cap):.2f} session" if sess_cap is not None else (f"; ${sess_cost:.2f} session" if sess_cost > 0 else "")

    prog = report_or_record.get("progress")
    if not isinstance(prog, Mapping):
        prog = report_or_record.get("progress_since_last_report") if isinstance(report_or_record.get("progress_since_last_report"), Mapping) else {}
    win_done = int(prog.get("cards_completed_since_last_report") or 0)
    sess_done = int(prog.get("cards_completed_session") or 0)
    held_cnt = int(prog.get("cards_held_blocked") or 0)
    ready_cnt = int(prog.get("cards_remaining_ready") or 0)

    what_succeeded = [
        _clean(x)
        for x in (report_or_record.get("what_succeeded") or ())
        if str(x or "").strip()
    ]
    if exclude_private and root is not None:
        what_succeeded = [
            uid
            for uid in what_succeeded
            if uid and "[redacted]" not in uid
        ]

    why_stopped = report_or_record.get("why_stopped")
    blockers = [b for b in (report_or_record.get("blockers") or ()) if isinstance(b, Mapping)]
    question = _clean(report_or_record.get("question_for_human") or "")
    resume_cmd = _clean(report_or_record.get("resume_command") or "")

    lines: list[str] = [
        f"# Autopilot Status — {epic_label}",
        "",
        f"- **State:** `{state}` ({tier_desc})",
        f"- **Updated:** {ts_utc} (`trigger: {trigger}`, `run_id: {run_id}`)",
        f"- **Runner / Profile:** `{runner}` / `{profile}` · **Budget:** `{band}` (${spent_24h:.2f} / {cap_str} daily{sess_str})",
        "",
        "## Progress Since Last Report",
        f"- Completed this window: {win_done} card(s) · Session total: {sess_done} done, {held_cnt} held/blocked, {ready_cnt} ready",
        "",
        "## What Succeeded Before Stopping",
    ]
    if what_succeeded:
        for uid in what_succeeded[:20]:
            lines.append(f"- `{uid}`")
    else:
        lines.append("- None recorded in this window.")

    lines.extend(["", "## Why Stopped & Question For Human"])
    if isinstance(why_stopped, Mapping) and (why_stopped.get("code") or why_stopped.get("summary")):
        ws_code = _clean(why_stopped.get("code") or "stopped")
        ws_sum = _clean(why_stopped.get("summary") or ws_code)
        lines.append(f"- **Why stopped (`{ws_code}`):** {ws_sum}")
    else:
        lines.append(f"- **Why stopped:** None (state is `{state}`).")

    if blockers:
        for blk in blockers[:15]:
            b_uid = _clean(blk.get("card_uid") or "-")
            b_reason = _clean(blk.get("reason") or blk.get("kind") or "blocked")
            dec_id = _clean(blk.get("decision_id") or "")
            dec_part = f" [decision `{dec_id}`]" if dec_id else ""
            lines.append(f"- **Quarantined / Blocked:** `{b_uid}` (`{b_reason}`){dec_part}")
    if question:
        lines.append(f"- **Question:** {question}")
    elif not blockers and not why_stopped:
        lines.append("- **Question:** None.")

    if resume_cmd:
        lines.extend(
            [
                "",
                "## Resume Command",
                "```bash",
                resume_cmd,
                "```",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def write_tracked_autopilot_status_md(
    repo_root: Path | str,
    record: Mapping[str, Any] | None = None,
    *,
    epic_root: Path | str | None = None,
) -> Path | None:
    """Write opt-in ``PRIV-06``-filtered tracked ``<epic>/_cns/generated/AUTOPILOT_STATUS.md`` (never for private epics in public repos)."""
    root = Path(repo_root).expanduser().resolve()
    priv_epics, priv_uids = _collect_private_epic_scope(root)
    policy: dict[str, Any] = {}
    if cns_privacy is not None:
        try:
            policy = cns_privacy.load_privacy_policy(root)
        except Exception:  # noqa: BLE001
            policy = {}
    repo_posture = str(policy.get("repo_posture") or "").strip().lower()

    target_ep: Path | None = Path(epic_root).expanduser().resolve() if epic_root is not None else None
    rec_epic_id = str((record or {}).get("epic_id") or "").strip()
    if target_ep is None and rec_epic_id:
        specs_dir = root / "specs"
        if specs_dir.is_dir():
            for cand in specs_dir.rglob(rec_epic_id):
                if cand.is_dir() and ((cand / "_cns").is_dir() or (cand / "_eos").is_dir()):
                    target_ep = cand.resolve()
                    break

    epic_is_private = False
    if rec_epic_id and _is_private_record(
        {"epic_id": rec_epic_id},
        private_epic_ids=priv_epics,
        private_card_uids=priv_uids,
        repo_root=root,
    ):
        epic_is_private = True
    if target_ep is not None:
        if cns_privacy is not None:
            try:
                if cns_privacy.is_epic_in_private_stream(root, target_ep):
                    epic_is_private = True
            except Exception:  # noqa: BLE001
                epic_is_private = True
        try:
            rel_ep = target_ep.relative_to(root).as_posix().lower()
            if (
                rel_ep.startswith(".cns-local")
                or rel_ep.startswith(".eos-local")
                or "/private/" in f"/{rel_ep}/"
                or rel_ep.startswith("internal/private")
            ):
                epic_is_private = True
        except ValueError:
            epic_is_private = True

    if epic_is_private:
        if repo_posture == "public":
            return None
        if target_ep is not None:
            try:
                rel_ep = target_ep.relative_to(root).as_posix().lower()
                if rel_ep.startswith(".cns-local") or rel_ep.startswith(".eos-local") or rel_ep.startswith("internal/private"):
                    return None
            except ValueError:
                return None

    # Filter private records/refs out while preserving public epic status (PRIV-06)
    eff_record: Mapping[str, Any] | None = record
    if eff_record is None:
        public_rows = load_autopilot_status_log(root, limit=1, exclude_private=True, newest_first=True)
        if public_rows:
            eff_record = public_rows[0]
        else:
            eff_record = {
                "state": "idle",
                "escalation_tier": 0,
                "trigger": "priv06_filtered",
                "epic_id": target_ep.name if target_ep is not None else root.name,
                "ts_utc": _utc_iso(),
            }

    filtered_rec = _filter_status_record_for_privacy(
        eff_record,
        repo_root=root,
        private_epic_ids=priv_epics,
        private_card_uids=priv_uids,
    )
    rendered = render_autopilot_status_markdown(
        filtered_rec,
        repo_root=root,
        repo_name=root.name,
        exclude_private=True,
    )
    rendered = _scrub_private_status_text(
        rendered,
        repo_root=root,
        private_epic_ids=priv_epics,
        private_card_uids=priv_uids,
    )

    out_path = tracked_autopilot_status_md_path(root, epic_root=target_ep if not epic_is_private else None)
    _assert_safe_boundary_file(out_path, boundary_root=root, label="tracked AUTOPILOT_STATUS.md")
    if atomic_write_text is not None:
        return atomic_write_text(out_path, rendered, encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    return out_path


def append_autopilot_status_entry(
    repo_root: Path | str,
    record: Mapping[str, Any],
    *,
    history_limit: int = 200,
    render_tracked_status_md: bool = False,
    epic_root: Path | str | None = None,
) -> dict[str, Any]:
    """Append a secret-scrubbed status entry to ``0o600`` ``.cns-local/autopilot_status_log.jsonl`` and update ``AUTOPILOT_STATUS.md``."""
    root = Path(repo_root).expanduser().resolve()
    priv_epics, priv_uids = _collect_private_epic_scope(root)
    eff_limit = max(50, min(int(history_limit), MAX_LEDGER_ENTRIES_CAP))

    with autopilot_status_lock(root):
        local_dir = _ensure_safe_eos_local_dir(root, create=True)
        log_path = autopilot_status_log_path(root)
        md_path = autopilot_status_md_path(root)
        _assert_safe_boundary_file(log_path, boundary_root=local_dir, label=AUTOPILOT_STATUS_LOG_FILENAME)
        _assert_safe_boundary_file(md_path, boundary_root=local_dir, label=AUTOPILOT_STATUS_MD_FILENAME)

        existing = _read_status_log_unlocked(root)
        next_seq = max((int(e.get("seq") or 0) for e in existing), default=0) + 1
        norm_entry = _normalize_status_record(
            record,
            seq=next_seq,
            repo_root=root,
            private_epic_ids=frozenset(priv_epics),
            private_card_uids=frozenset(priv_uids),
        )
        all_entries = existing + [norm_entry]
        if len(all_entries) > eff_limit:
            kept = all_entries[-eff_limit:]
            body = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in kept)
            _atomic_write_text_0600(log_path, body)
        else:
            line_text = json.dumps(norm_entry, ensure_ascii=False) + "\n"
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(str(log_path), flags, 0o600)
            fh = None
            try:
                if os.name != "nt" and hasattr(os, "fchmod"):
                    try:
                        os.fchmod(fd, 0o600)
                    except OSError:
                        pass
                fh = os.fdopen(fd, "a", encoding="utf-8")
            except BaseException:
                if fh is None:
                    os.close(fd)
                raise
            with fh:
                fh.write(line_text)
                fh.flush()
                try:
                    os.fsync(fh.fileno())
                except OSError:
                    pass

        local_md = render_autopilot_status_markdown(
            norm_entry,
            repo_root=root,
            repo_name=root.name,
            exclude_private=False,
        )
        _atomic_write_text_0600(md_path, local_md)

    if render_tracked_status_md:
        write_tracked_autopilot_status_md(root, norm_entry, epic_root=epic_root)

    return dict(norm_entry)


def maybe_emit_scheduled_status_report(
    repo_root: Path | str,
    *,
    now_ts: float | None = None,
    epic_id: str | None = None,
    epic_root: Path | str | None = None,
    run_id: str | None = None,
    run_token: str | None = None,
    runner: str = "",
    profile: str = "",
    state: str = "running",
    escalation_tier: int = 0,
    progress: Mapping[str, Any] | None = None,
    budget: Mapping[str, Any] | None = None,
    breakers: Mapping[str, Any] | None = None,
    why_stopped: Mapping[str, Any] | None = None,
    what_succeeded: Sequence[str] = (),
    blockers: Sequence[Mapping[str, Any]] = (),
    question_for_human: str | None = None,
    resume_command: str | None = None,
    is_private: bool = False,
    once: bool | None = None,
    master_policy: dict[str, Any] | None = None,
    repo_config: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Emit a ``$0`` scheduled status report iff ``now_ts - last_report_ts >= interval_seconds``."""
    root = Path(repo_root).expanduser().resolve()
    cns_cfg = _import_cns_config_mod()
    eff_rc = repo_config if repo_config is not None else cns_cfg.load_repo_config(repo_root=root)
    rep_cfg = cns_cfg.load_autopilot_reporting_config(
        eff_rc,
        master_policy=master_policy,
        once=once,
    )
    interval_s = cns_cfg.autopilot_reporting_interval_seconds(rep_cfg)
    if interval_s is None:
        return None

    eff_now = float(now_ts) if now_ts is not None else time.time()
    last_ts = 0.0
    try:
        existing = _read_status_log_unlocked(root)
        if existing:
            last_ts = max(float(e.get("ts_epoch") or 0.0) for e in existing)
    except AutopilotLedgerError:
        last_ts = 0.0

    if (eff_now - last_ts) < float(interval_s):
        return None

    # Re-check atomically under lock before emitting to avoid concurrent duplicate scheduled digests.
    priv_epics, priv_uids = _collect_private_epic_scope(root)
    eff_limit = max(50, min(int(rep_cfg["history_limit"]), MAX_LEDGER_ENTRIES_CAP))
    record_in: dict[str, Any] = {
        "ts_epoch": eff_now,
        "trigger": "scheduled",
        "run_id": run_id or run_token or "",
        "epic_id": epic_id,
        "state": state,
        "escalation_tier": escalation_tier,
        "runner": runner,
        "profile": profile,
        "progress": dict(progress or {}),
        "budget": dict(budget or {}),
        "breakers": dict(breakers or {}),
        "why_stopped": dict(why_stopped) if isinstance(why_stopped, Mapping) else why_stopped,
        "what_succeeded": list(what_succeeded),
        "blockers": list(blockers),
        "question_for_human": question_for_human,
        "resume_command": resume_command,
        "is_private": bool(is_private),
    }

    with autopilot_status_lock(root):
        local_dir = _ensure_safe_eos_local_dir(root, create=True)
        log_path = autopilot_status_log_path(root)
        md_path = autopilot_status_md_path(root)
        _assert_safe_boundary_file(log_path, boundary_root=local_dir, label=AUTOPILOT_STATUS_LOG_FILENAME)
        _assert_safe_boundary_file(md_path, boundary_root=local_dir, label=AUTOPILOT_STATUS_MD_FILENAME)

        existing = _read_status_log_unlocked(root)
        locked_last_ts = max((float(e.get("ts_epoch") or 0.0) for e in existing), default=0.0)
        if (eff_now - locked_last_ts) < float(interval_s):
            return None

        next_seq = max((int(e.get("seq") or 0) for e in existing), default=0) + 1
        norm_entry = _normalize_status_record(
            record_in,
            seq=next_seq,
            repo_root=root,
            private_epic_ids=frozenset(priv_epics),
            private_card_uids=frozenset(priv_uids),
        )
        all_entries = existing + [norm_entry]
        if len(all_entries) > eff_limit:
            kept = all_entries[-eff_limit:]
            body = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in kept)
            _atomic_write_text_0600(log_path, body)
        else:
            line_text = json.dumps(norm_entry, ensure_ascii=False) + "\n"
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(str(log_path), flags, 0o600)
            fh = None
            try:
                if os.name != "nt" and hasattr(os, "fchmod"):
                    try:
                        os.fchmod(fd, 0o600)
                    except OSError:
                        pass
                fh = os.fdopen(fd, "a", encoding="utf-8")
            except BaseException:
                if fh is None:
                    os.close(fd)
                raise
            with fh:
                fh.write(line_text)
                fh.flush()
                try:
                    os.fsync(fh.fileno())
                except OSError:
                    pass

        local_md = render_autopilot_status_markdown(
            norm_entry,
            repo_root=root,
            repo_name=root.name,
            exclude_private=False,
        )
        _atomic_write_text_0600(md_path, local_md)

    if bool(rep_cfg.get("render_tracked_status_md")):
        write_tracked_autopilot_status_md(root, norm_entry, epic_root=epic_root)

    return dict(norm_entry)


def _derive_live_state_for_report(
    root: Path,
    *,
    latest_entry: Mapping[str, Any] | None,
    active_runs: list[dict[str, Any]],
    live_breakers: Mapping[str, Any],
    live_budget: Mapping[str, Any],
    live_blockers: Sequence[Mapping[str, Any]],
    live_question: str | None,
    live_why_stopped: Mapping[str, Any] | None,
) -> tuple[str, int]:
    if bool(live_breakers.get("kill_switch_active")) or bool(live_breakers.get("autopilot_frozen")):
        return "stopped_breaker", 3
    if bool(live_breakers.get("consecutive_fuse_tripped")):
        return "stopped_breaker", 3
    if bool(live_breakers.get("board_paused")):
        return "paused_awaiting_human", 3
    if str(live_budget.get("spend_band") or "").lower() in ("red", "orange"):
        return "stopped_breaker", 3
    if active_runs:
        return "running", 0
    if latest_entry is not None:
        st = str(latest_entry.get("state") or "idle").strip().lower()
        tier = max(0, min(3, int(latest_entry.get("escalation_tier") or 0)))
        if st in VALID_AUTOPILOT_STATES:
            return st, tier
    if live_why_stopped is not None:
        return "stopped_breaker", 3
    if live_blockers or live_question:
        return "paused_awaiting_human", 2
    return "idle", 0


def build_autopilot_status_report(
    repo_root: Path | str,
    *,
    since: str | None = "24h",
    history: int = 10,
    epic: str | None = None,
    include_markdown: bool = True,
    exclude_private: bool = False,
    repo_config: dict[str, Any] | None = None,
    master_policy: dict[str, Any] | None = None,
    live_state: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build deterministic one-call Autopilot status report (``$0``, zero LLM calls)."""
    root = Path(repo_root).expanduser().resolve()
    cns_cfg = _import_cns_config_mod()
    eff_rc = repo_config if repo_config is not None else cns_cfg.load_repo_config(repo_root=root)
    rep_cfg = cns_cfg.load_autopilot_reporting_config(eff_rc, master_policy=master_policy)

    if isinstance(history, bool) or not isinstance(history, int) or history < 1 or history > 100:
        raise ValueError("history must be an integer between 1 and 100")

    since_epoch = parse_since_window(since)
    history_rows = load_autopilot_status_log(
        root,
        since_epoch=since_epoch,
        epic_id=epic,
        limit=history,
        exclude_private=exclude_private,
        newest_first=True,
    )
    latest_any = history_rows[0] if history_rows else None
    if latest_any is None:
        fallback_rows = load_autopilot_status_log(
            root,
            since_epoch=None,
            epic_id=epic,
            limit=1,
            exclude_private=exclude_private,
            newest_first=True,
        )
        latest_any = fallback_rows[0] if fallback_rows else None

    priv_epics, priv_uids = _collect_private_epic_scope(root) if exclude_private else (set(), set())

    # Active journal runs
    journal = load_autopilot_journal(root)
    active_runs: list[dict[str, Any]] = []
    for r_item in (journal.get("entries") or {}).values():
        if not isinstance(r_item, Mapping):
            continue
        if str(r_item.get("phase") or "") not in JOURNAL_ACTIVE_PHASES:
            continue
        if epic and not _record_matches_epic_filter(r_item, epic):
            continue
        if exclude_private and _is_private_record(
            r_item,
            private_epic_ids=priv_epics,
            private_card_uids=priv_uids,
            repo_root=root,
        ):
            continue
        active_runs.append(
            {
                "run_id": str(r_item.get("run_id") or ""),
                "card_uid": str(r_item.get("card_uid") or ""),
                "epic_id": str(r_item.get("epic_id") or ""),
                "phase": str(r_item.get("phase") or ""),
                "agent": str(r_item.get("agent") or ""),
                "started_at": str(r_item.get("started_at") or ""),
            }
        )
    active_run: dict[str, Any] | None = active_runs[0] if active_runs else None

    # Live state overrides / defaults
    ls = dict(live_state) if isinstance(live_state, Mapping) else {}
    ks_active = bool(ls.get("kill_switch_active", False))
    board_paused = bool(ls.get("board_paused", False))
    frozen = bool(ls.get("autopilot_frozen", False))
    canary_active = bool(ls.get("canary_active", False))
    cooloff_active = bool(ls.get("cooloff_active", False))
    if not ls:
        try:
            import cns_board as _cns_board_mod  # type: ignore[import-not-found]
        except ImportError:
            try:
                from . import cns_board as _cns_board_mod  # type: ignore[no-redef]
            except ImportError:
                _cns_board_mod = None  # type: ignore[assignment]
        if _cns_board_mod is not None:
            try:
                ks_active = bool(_cns_board_mod.get_kill_switch_state(root).get("active", False))
                board_paused = bool(_cns_board_mod.get_control_state(root).get("paused", False))
            except Exception:  # noqa: BLE001
                pass
        try:
            import cns_mandates as _cns_mandates_mod  # type: ignore[import-not-found]
        except ImportError:
            try:
                from . import cns_mandates as _cns_mandates_mod  # type: ignore[no-redef]
            except ImportError:
                _cns_mandates_mod = None  # type: ignore[assignment]
        if _cns_mandates_mod is not None:
            try:
                frozen = bool(_cns_mandates_mod.is_autopilot_frozen(root))
                canary_active = bool(_cns_mandates_mod.is_canary_active(root))
                cooloff_active = bool(_cns_mandates_mod.get_cooloff_state(root).get("cooloff_active", False))
            except Exception:  # noqa: BLE001
                pass

    raw_budget = ls.get("budget") if isinstance(ls.get("budget"), Mapping) else None
    if raw_budget is None:
        try:
            import cns_device as _cns_device_mod  # type: ignore[import-not-found]
        except ImportError:
            try:
                from . import cns_device as _cns_device_mod  # type: ignore[no-redef]
            except ImportError:
                _cns_device_mod = None  # type: ignore[assignment]
        if _cns_device_mod is not None:
            try:
                raw_budget = _cns_device_mod.get_current_budget_band(
                    root,
                    repo_config=eff_rc,
                    is_new_launch=False,
                )
            except Exception:  # noqa: BLE001
                raw_budget = None
    res_summ = get_budget_reservation_summary(root)
    latest_bud = (latest_any.get("budget") or {}) if latest_any else {}
    bud_src = raw_budget if isinstance(raw_budget, Mapping) else latest_bud
    budget = {
        "spend_band": str(bud_src.get("spend_band") or "green").strip().lower(),
        "spent_usd_24h": round(float(bud_src.get("spent_usd_24h", bud_src.get("spent_usd", 0.0)) or 0.0), 4),
        "cap_usd_24h": round(float(bud_src.get("cap_usd_24h", bud_src.get("cap_usd"))), 4)
        if bud_src.get("cap_usd_24h", bud_src.get("cap_usd")) is not None
        else None,
        "session_cost_usd": round(float(latest_bud.get("session_cost_usd") or 0.0), 4),
        "session_cap_usd": round(float(latest_bud["session_cap_usd"]), 4)
        if latest_bud.get("session_cap_usd") is not None
        else None,
        "invocations_last_hour": int(res_summ.get("invocations_last_hour", latest_bud.get("invocations_last_hour", 0)) or 0),
        "wall_minutes_last_hour": round(
            float(res_summ.get("wall_minutes_last_hour", latest_bud.get("wall_minutes_last_hour", 0.0)) or 0.0), 3
        ),
    }

    eff_limits = resolve_effective_autopilot_limits(root, master_policy=master_policy, repo_config=eff_rc)
    eff_max_consec = int(eff_limits.get("max_consecutive_failures") or DEFAULT_MAX_CONSECUTIVE_FAILURES)

    q_path = card_quarantine_path(root)
    fuse_path = autopilot_fuse_state_path(root)
    live_q_uids: list[str] | None = None
    if q_path.exists():
        try:
            live_q_rows = list_active_quarantined_cards(root)
            live_q_uids = [str(r.get("card_uid") or "").strip() for r in live_q_rows if r.get("card_uid")]
        except AutopilotKernelError:
            live_q_uids = None
    live_fuse: dict[str, Any] | None = None
    if fuse_path.exists():
        try:
            live_fuse = load_autopilot_fuse_state(root, max_consecutive_failures=eff_max_consec)
        except AutopilotKernelError:
            live_fuse = None

    latest_brk = (latest_any.get("breakers") or {}) if latest_any else {}
    if ls.get("quarantined_cards") is not None:
        quarantined_cards = list(ls.get("quarantined_cards") or ())
    elif live_q_uids is not None:
        quarantined_cards = list(live_q_uids)
    else:
        quarantined_cards = list(latest_brk.get("quarantined_cards") or [])
    if exclude_private:
        quarantined_cards = [
            str(q)
            for q in quarantined_cards
            if not _is_private_record(
                {"card_uid": str(q)},
                private_epic_ids=priv_epics,
                private_card_uids=priv_uids,
                repo_root=root,
            )
        ]

    if "consecutive_failures" in ls:
        consec_failures = int(ls.get("consecutive_failures") or 0)
    elif live_fuse is not None:
        consec_failures = int(live_fuse.get("consecutive_failures") or 0)
    else:
        consec_failures = int(latest_brk.get("consecutive_failures", 0) or 0)

    consec_tripped = bool(
        ls.get(
            "consecutive_fuse_tripped",
            (live_fuse.get("tripped") if live_fuse is not None else consec_failures >= eff_max_consec),
        )
    )
    breakers = {
        "kill_switch_active": ks_active,
        "board_paused": board_paused,
        "autopilot_frozen": frozen,
        "canary_active": canary_active,
        "cooloff_active": cooloff_active,
        "consecutive_failures": consec_failures,
        "max_consecutive_failures": eff_max_consec,
        "consecutive_fuse_tripped": consec_tripped,
        "quarantined_cards": quarantined_cards,
    }

    blockers = list(ls.get("blockers") if ls.get("blockers") is not None else ((latest_any or {}).get("blockers") or []))
    if exclude_private:
        blockers = [
            _scrub_private_status_obj(
                b,
                repo_root=root,
                private_epic_ids=priv_epics,
                private_card_uids=priv_uids,
            )
            for b in blockers
            if isinstance(b, Mapping)
            and not _is_private_record(
                b,
                private_epic_ids=priv_epics,
                private_card_uids=priv_uids,
                repo_root=root,
            )
        ]

    why_stopped = ls.get("why_stopped") if "why_stopped" in ls else (latest_any or {}).get("why_stopped")
    if why_stopped is None:
        if ks_active:
            why_stopped = {"code": "kill_switch_active", "summary": "Global Autopilot kill-switch is active."}
        elif frozen:
            why_stopped = {"code": "autopilot_frozen", "summary": "Autopilot is frozen by governance mandate."}
        elif board_paused:
            why_stopped = {"code": "board_paused", "summary": "Board is paused awaiting human resume."}
        elif consec_tripped:
            why_stopped = {
                "code": "consecutive_epic_failures_exceeded",
                "summary": f"Consecutive failure fuse tripped ({consec_failures}/{eff_max_consec}).",
            }
        elif budget["spend_band"] in ("red", "orange"):
            why_stopped = {"code": f"budget_{budget['spend_band']}", "summary": f"Budget band is {budget['spend_band']}."}

    what_succeeded = list((latest_any or {}).get("what_succeeded") or [])
    if not what_succeeded:
        try:
            ledger = ResultsLedger(root)
            recent_wins = ledger.list_entries(outcome="win", epic_id=epic, limit=10, exclude_private=exclude_private)
            seen_wins: list[str] = []
            for w in recent_wins:
                wuid = str(w.get("card_uid") or w.get("card_id") or "").strip()
                if wuid and wuid not in seen_wins:
                    seen_wins.append(wuid)
            what_succeeded = seen_wins
        except AutopilotLedgerError:
            what_succeeded = []
    if exclude_private:
        what_succeeded = [
            u
            for u in what_succeeded
            if not _is_private_record(
                {"card_uid": str(u)},
                private_epic_ids=priv_epics,
                private_card_uids=priv_uids,
                repo_root=root,
            )
        ]

    question_for_human = (
        ls.get("question_for_human") if "question_for_human" in ls else (latest_any or {}).get("question_for_human")
    )
    if question_for_human is None and ks_active:
        question_for_human = "Clear kill-switch (`cns kill-switch clear`) and resume board (`cns board resume`) before resuming?"
    elif question_for_human is None and board_paused:
        question_for_human = "Resume board (`cns board resume`) when ready for Autopilot to continue?"
    elif question_for_human is None and frozen:
        question_for_human = "Unfreeze Autopilot (`cns autopilot unfreeze`) when ready to resume?"
    elif question_for_human is None and consec_tripped:
        question_for_human = (
            f"Consecutive failure fuse tripped ({consec_failures}/{eff_max_consec}). "
            "Fix root cause and run `cns autopilot unquarantine --all` before resuming?"
        )

    state, escalation_tier = _derive_live_state_for_report(
        root,
        latest_entry=latest_any,
        active_runs=active_runs,
        live_breakers=breakers,
        live_budget=budget,
        live_blockers=blockers,
        live_question=question_for_human,
        live_why_stopped=why_stopped,
    )

    latest_prog = (latest_any or {}).get("progress") or {}
    progress_since_last_report = {
        "cards_completed_session": int(latest_prog.get("cards_completed_session") or len(what_succeeded)),
        "cards_completed_since_last_report": int(latest_prog.get("cards_completed_since_last_report") or 0),
        "cards_in_progress": int(ls.get("cards_in_progress", len(active_runs) or latest_prog.get("cards_in_progress", 0)) or 0),
        "cards_held_blocked": int(ls.get("cards_held_blocked", len(blockers) or latest_prog.get("cards_held_blocked", 0)) or 0),
        "cards_remaining_ready": int(ls.get("cards_remaining_ready", latest_prog.get("cards_remaining_ready", 0)) or 0),
        "waves_executed": int(latest_prog.get("waves_executed") or 0),
        "wave_current": int(latest_prog.get("wave_current") or 0),
    }

    resume_command = (latest_any or {}).get("resume_command")
    if not resume_command:
        epic_flag = f" --epic {epic}" if epic else ""
        resume_command = f"cns dispatch{epic_flag} --multi-wave"

    epic_display = str((latest_any or {}).get("epic_id") or epic or root.name)
    if exclude_private and _is_private_record(
        {"epic_id": epic_display},
        private_epic_ids=priv_epics,
        private_card_uids=priv_uids,
        repo_root=root,
    ):
        epic_display = "[redacted]"

    summary_one_liner = (
        f"state={state} tier={escalation_tier} epic={epic_display} "
        f"band={budget['spend_band']} done={progress_since_last_report['cards_completed_session']} "
        f"blocked={progress_since_last_report['cards_held_blocked']} ready={progress_since_last_report['cards_remaining_ready']}"
    )
    if isinstance(why_stopped, Mapping) and why_stopped.get("code"):
        summary_one_liner += f" why={why_stopped['code']}"

    md_path = autopilot_status_md_path(root)
    log_path = autopilot_status_log_path(root)

    report_for_md = {
        "epic_id": epic_display,
        "state": state,
        "escalation_tier": escalation_tier,
        "ts_utc": (latest_any or {}).get("ts_utc") or _utc_iso(),
        "trigger": (latest_any or {}).get("trigger") or "report",
        "run_id": (active_run or {}).get("run_id") or (latest_any or {}).get("run_id") or "none",
        "runner": (latest_any or {}).get("runner") or "none",
        "profile": (latest_any or {}).get("profile") or "basic",
        "progress": progress_since_last_report,
        "budget": budget,
        "breakers": breakers,
        "why_stopped": why_stopped,
        "what_succeeded": what_succeeded,
        "blockers": blockers,
        "question_for_human": question_for_human,
        "resume_command": resume_command,
    }
    status_markdown: str | None = None
    if include_markdown:
        status_markdown = render_autopilot_status_markdown(
            report_for_md,
            repo_root=root,
            repo_name=root.name,
            exclude_private=exclude_private,
        )

    out: dict[str, Any] = {
        "ok": True,
        "repo_root": str(root),
        "exclude_private": bool(exclude_private),
        "reporting_config": rep_cfg,
        "state": state,
        "escalation_tier": escalation_tier,
        "summary_one_liner": summary_one_liner,
        "active_run": active_run,
        "progress_since_last_report": progress_since_last_report,
        "budget": budget,
        "breakers": breakers,
        "blockers": blockers,
        "why_stopped": why_stopped,
        "what_succeeded": what_succeeded,
        "question_for_human": question_for_human,
        "resume_command": resume_command,
        "history": history_rows,
        "status_markdown": status_markdown,
        "status_md_path": str(md_path),
        "log_path": str(log_path),
    }

    if exclude_private:
        out = _scrub_private_status_obj(
            out,
            repo_root=root,
            private_epic_ids=priv_epics,
            private_card_uids=priv_uids,
        )
        out["status_md_path"] = "<local-only>"
        out["log_path"] = "<local-only>"
    else:
        out = scrub_obj_secrets(out)
        out["status_md_path"] = str(md_path)
        out["log_path"] = str(log_path)
    return out


# ---------------------------------------------------------------------------
# 8. Persistent Poison-Card Quarantine & Consecutive Failure Fuse (S2-02)
# ---------------------------------------------------------------------------

CARD_QUARANTINE_FILENAME = "card_quarantine.json"
AUTOPILOT_QUARANTINE_LOCK_FILENAME = "autopilot_quarantine.lock"
CARD_QUARANTINE_COOLDOWN_SECONDS: tuple[int, ...] = (900, 3600)

AUTOPILOT_FUSE_STATE_FILENAME = "autopilot_fuse_state.json"
AUTOPILOT_FUSE_LOCK_FILENAME = "autopilot_fuse.lock"
DEFAULT_MAX_CONSECUTIVE_FAILURES = 3


def card_quarantine_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/card_quarantine.json`` (or legacy ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / CARD_QUARANTINE_FILENAME


def autopilot_quarantine_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_quarantine.lock``."""
    return _repo_local_dir(repo_root) / AUTOPILOT_QUARANTINE_LOCK_FILENAME


@contextmanager
def autopilot_quarantine_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.cns-local/autopilot_quarantine.lock``."""
    with _non_nested_eos_local_lock(repo_root, AUTOPILOT_QUARANTINE_LOCK_FILENAME, "autopilot_quarantine_lock") as lp:
        yield lp


def autopilot_fuse_state_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_fuse_state.json`` (or legacy ``.eos-local/...``)."""
    return _repo_local_dir(repo_root) / AUTOPILOT_FUSE_STATE_FILENAME


def autopilot_fuse_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/autopilot_fuse.lock``."""
    return _repo_local_dir(repo_root) / AUTOPILOT_FUSE_LOCK_FILENAME


@contextmanager
def autopilot_fuse_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.cns-local/autopilot_fuse.lock``."""
    with _non_nested_eos_local_lock(repo_root, AUTOPILOT_FUSE_LOCK_FILENAME, "autopilot_fuse_lock") as lp:
        yield lp


def _empty_card_quarantine_doc() -> dict[str, Any]:
    return {"schema_version": 1, "cards": {}}


def _empty_fuse_state_doc() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "consecutive_failures": 0,
        "tripped": False,
        "tripped_at": None,
        "last_failure_card_uid": None,
        "last_failure_reason": None,
        "last_win_card_uid": None,
        "last_reset_at": None,
        "last_reset_reason": None,
        "recent_failed_cards": [],
        "updated_at": None,
    }


def _resolve_card_file_in_epic(epic_root: Path, card_id: str) -> Path | None:
    clean_cid = str(card_id or "").strip()
    if not clean_cid or "/" in clean_cid or "\\" in clean_cid or ".." in clean_cid:
        return None
    try:
        ep = Path(epic_root).expanduser().resolve()
    except OSError:
        return None
    for meta_name in ("_cns", "_eos"):
        meta_dir = ep / meta_name
        if not meta_dir.is_dir() or meta_dir.is_symlink():
            continue
        cand = meta_dir / "work" / f"{clean_cid}.md"
        if cand.is_symlink():
            return None
        if cand.is_file():
            try:
                _assert_safe_boundary_file(cand, boundary_root=ep, label=f"card:{clean_cid}")
            except AutopilotPolicyError:
                return None
            return cand
    return None


def _card_file_fingerprint(
    epic_root: Path | str | None,
    card_id: str,
    *,
    card_meta: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    claim_epoch = 0
    if isinstance(card_meta, Mapping):
        try:
            claim_epoch = max(0, int(card_meta.get("claim_epoch") or 0))
        except (TypeError, ValueError):
            claim_epoch = 0
    mtime_ns: int | None = None
    sha256: str | None = None
    if epic_root is not None:
        ep = Path(epic_root).expanduser().resolve()
        cpath = _resolve_card_file_in_epic(ep, card_id)
        if cpath is not None:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            try:
                fd = os.open(str(cpath), flags)
            except OSError:
                fd = -1
            if fd >= 0:
                try:
                    st = os.fstat(fd)
                    if stat.S_ISREG(st.st_mode):
                        mtime_ns = int(st.st_mtime_ns)
                        with os.fdopen(fd, "rb") as fh:
                            fd = -1
                            raw = fh.read()
                        sha256 = hashlib.sha256(raw).hexdigest()
                        if not isinstance(card_meta, Mapping):
                            txt = raw.decode("utf-8", errors="replace")
                            m = re.search(r"(?m)^claim_epoch:\s*(\d+)\s*$", txt)
                            if m:
                                claim_epoch = max(0, int(m.group(1)))
                except (OSError, ValueError):
                    pass
                finally:
                    if fd >= 0:
                        try:
                            os.close(fd)
                        except OSError:
                            pass
    return {
        "card_mtime_ns": mtime_ns,
        "card_sha256": sha256,
        "claim_epoch": claim_epoch,
    }


def _normalize_card_quarantine_doc(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise AutopilotLedgerError("card_quarantine.json must be a JSON object")
    cards_raw = raw.get("cards")
    if cards_raw is None:
        cards_raw = {}
    elif not isinstance(cards_raw, dict):
        raise AutopilotLedgerError("card_quarantine.json 'cards' must be an object")
    cards: dict[str, dict[str, Any]] = {}
    for uid, rec in cards_raw.items():
        if not isinstance(rec, Mapping):
            continue
        clean_uid = str(rec.get("card_uid") or uid or "").strip()
        if not clean_uid:
            continue
        cards[clean_uid] = scrub_obj_secrets(dict(rec))
    return {"schema_version": int(raw.get("schema_version") or 1), "cards": cards}


def _resolve_epic_dir_by_id(repo_root: Path, epic_id: str) -> Path | None:
    clean_ep = str(epic_id or "").strip()
    if not clean_ep or "/" in clean_ep or "\\" in clean_ep or ".." in clean_ep:
        return None
    for base in (repo_root / "specs", repo_root / "internal" / "specs", repo_root / "internal" / "founder-private"):
        cand = base / clean_ep
        if cand.is_dir() and not cand.is_symlink() and ((cand / "_cns").is_dir() or (cand / "_eos").is_dir()):
            return cand.resolve()
    return None


def _entry_auto_cleared_by_card_change(
    repo_root: Path,
    entry: Mapping[str, Any],
    *,
    epic_root: Path | str | None = None,
    card_meta: Mapping[str, Any] | None = None,
) -> bool:
    ep_id = str(entry.get("epic_id") or "").strip()
    cid = str(entry.get("card_id") or "").strip()
    eff_ep_root: Path | None = None
    if epic_root is not None:
        eff_ep_root = Path(epic_root).expanduser().resolve()
    elif ep_id:
        eff_ep_root = _resolve_epic_dir_by_id(repo_root, ep_id)
    if eff_ep_root is None:
        if isinstance(card_meta, Mapping) and entry.get("claim_epoch") is not None:
            try:
                cur_ep = max(0, int(card_meta.get("claim_epoch") or 0))
                if cur_ep != int(entry.get("claim_epoch") or 0):
                    return True
            except (TypeError, ValueError):
                pass
        return False

    fp = _card_file_fingerprint(eff_ep_root, cid, card_meta=card_meta)
    stored_sha = entry.get("card_sha256")
    stored_mtime = entry.get("card_mtime_ns")
    stored_epoch = entry.get("claim_epoch")
    if stored_sha and fp["card_sha256"] and str(stored_sha) != str(fp["card_sha256"]):
        return True
    if stored_mtime is not None and fp["card_mtime_ns"] is not None and int(stored_mtime) != int(fp["card_mtime_ns"]):
        return True
    if stored_epoch is not None and int(stored_epoch) != int(fp["claim_epoch"]):
        return True
    return False


def load_card_quarantine(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.cns-local/card_quarantine.json`` safely with ``O_NOFOLLOW`` and boundary checks."""
    raw = _read_eos_local_json(repo_root, CARD_QUARANTINE_FILENAME, _empty_card_quarantine_doc())
    return _normalize_card_quarantine_doc(raw)


def check_card_quarantine(
    repo_root: Path | str,
    *,
    epic_root: Path | str | None = None,
    epic_id: str | None = None,
    card_id: str | None = None,
    card_uid: str | None = None,
    card_meta: Mapping[str, Any] | None = None,
    now_ts: float | None = None,
    auto_clear: bool = True,
) -> tuple[bool, dict[str, Any] | None]:
    """Return ``(is_quarantined, entry_or_none)`` for a card, auto-clearing if card file/epoch changed."""
    root = Path(repo_root).expanduser().resolve()
    eff_ep = str(epic_id or (Path(epic_root).name if epic_root is not None else "") or "").strip()
    eff_cid = str(card_id or (card_meta.get("id") if isinstance(card_meta, Mapping) else "") or "").strip()
    eff_uid = str(card_uid or (f"{eff_ep}/{eff_cid}" if eff_ep and eff_cid else "")).strip()
    if not eff_uid:
        return False, None

    q_path = card_quarantine_path(root)
    if not q_path.exists() and not q_path.is_symlink():
        return False, None

    doc = load_card_quarantine(root)
    entry = doc["cards"].get(eff_uid)
    if not isinstance(entry, dict):
        return False, None

    if auto_clear and _entry_auto_cleared_by_card_change(
        root,
        entry,
        epic_root=epic_root,
        card_meta=card_meta,
    ):
        clear_card_quarantine(root, card_uid=eff_uid, reason="card_file_or_epoch_changed", actor="autopilot")
        return False, None

    eff_now = float(now_ts) if now_ts is not None else time.time()
    until_human = bool(entry.get("quarantine_until_human", False))
    cooldown_until = entry.get("cooldown_until_ts")
    if until_human:
        return True, dict(entry)
    if cooldown_until is not None:
        try:
            if eff_now < float(cooldown_until):
                return True, dict(entry)
        except (TypeError, ValueError):
            return True, dict(entry)
    return False, dict(entry)


def record_card_quarantine_failure(
    repo_root: Path | str,
    *,
    epic_root: Path | str | None = None,
    epic_id: str,
    card_id: str,
    reason: str,
    escalation_tier: int = 2,
    force_until_human: bool = False,
    card_meta: Mapping[str, Any] | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Record a card failure with exponential cooldown backoff (15m -> 60m -> quarantine_until_human)."""
    root = Path(repo_root).expanduser().resolve()
    eff_ep = str(epic_id or "").strip()
    eff_cid = str(card_id or "").strip()
    card_uid = f"{eff_ep}/{eff_cid}"
    eff_now = float(now_ts) if now_ts is not None else time.time()
    clean_reason = scrub_secrets(str(reason or "card_failed")).strip()[:240]
    fp = _card_file_fingerprint(epic_root, eff_cid, card_meta=card_meta)

    with autopilot_quarantine_lock(root):
        raw = _read_eos_local_json(root, CARD_QUARANTINE_FILENAME, _empty_card_quarantine_doc())
        doc = _normalize_card_quarantine_doc(raw)
        prev = doc["cards"].get(card_uid)
        prev_count = int(prev.get("failure_count") or 0) if isinstance(prev, Mapping) else 0
        fail_count = prev_count + 1

        if force_until_human or fail_count >= 3:
            tier_label = "quarantine_until_human"
            until_human = True
            cooldown_sec = 0
            cooldown_until_ts: float | None = None
            cooldown_until_utc: str | None = None
        elif fail_count == 1:
            cooldown_sec = CARD_QUARANTINE_COOLDOWN_SECONDS[0]  # 15m
            tier_label = "cooldown_15m"
            until_human = False
            cooldown_until_ts = round(eff_now + cooldown_sec, 3)
            cooldown_until_utc = datetime.fromtimestamp(cooldown_until_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            cooldown_sec = CARD_QUARANTINE_COOLDOWN_SECONDS[1]  # 60m
            tier_label = "cooldown_60m"
            until_human = False
            cooldown_until_ts = round(eff_now + cooldown_sec, 3)
            cooldown_until_utc = datetime.fromtimestamp(cooldown_until_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        rec: dict[str, Any] = {
            "card_uid": card_uid,
            "epic_id": eff_ep,
            "card_id": eff_cid,
            "failure_count": fail_count,
            "tier": tier_label,
            "quarantine_until_human": until_human,
            "cooldown_seconds": cooldown_sec,
            "quarantined_at": datetime.fromtimestamp(eff_now, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "quarantined_ts": round(eff_now, 3),
            "cooldown_until_ts": cooldown_until_ts,
            "cooldown_until_utc": cooldown_until_utc,
            "last_reason": clean_reason,
            "escalation_tier": max(2, min(3, int(escalation_tier))),
            "card_mtime_ns": fp["card_mtime_ns"],
            "card_sha256": fp["card_sha256"],
            "claim_epoch": fp["claim_epoch"],
            "updated_at": _utc_iso(),
        }
        doc["cards"][card_uid] = scrub_obj_secrets(rec)
        _write_eos_local_json_0600(root, CARD_QUARANTINE_FILENAME, doc)
        return dict(doc["cards"][card_uid])


def clear_card_quarantine(
    repo_root: Path | str,
    *,
    card_uid: str | None = None,
    card_id: str | None = None,
    epic_id: str | None = None,
    clear_all: bool = False,
    actor: str = "human",
    reason: str = "unquarantine",
) -> dict[str, Any]:
    """Clear matching entries from ``.cns-local/card_quarantine.json`` atomically."""
    root = Path(repo_root).expanduser().resolve()
    clean_uid = str(card_uid or "").strip()
    clean_cid = str(card_id or "").strip()
    clean_ep = str(epic_id or "").strip()
    if clean_ep and ("/" in clean_ep or "\\" in clean_ep):
        clean_ep = Path(clean_ep).name
    if clean_cid and "/" in clean_cid and not clean_uid:
        clean_uid = clean_cid
        left, right = clean_cid.split("/", 1)
        clean_ep = clean_ep or left.strip()
        clean_cid = right.strip()
    elif clean_ep and clean_cid and not clean_uid:
        clean_uid = f"{clean_ep}/{clean_cid}"

    with autopilot_quarantine_lock(root):
        q_path = card_quarantine_path(root)
        if not q_path.exists() and not q_path.is_symlink():
            return {"ok": True, "cleared": [], "remaining": [], "actor": actor, "reason": reason}
        raw = _read_eos_local_json(root, CARD_QUARANTINE_FILENAME, _empty_card_quarantine_doc())
        doc = _normalize_card_quarantine_doc(raw)
        cleared: list[str] = []
        kept: dict[str, dict[str, Any]] = {}
        for uid, rec in doc["cards"].items():
            matched = False
            if clear_all:
                matched = True
            elif clean_uid and uid == clean_uid:
                matched = True
            elif clean_cid and not clean_ep and str(rec.get("card_id") or "").strip() == clean_cid:
                matched = True
            if matched:
                cleared.append(uid)
            else:
                kept[uid] = rec
        doc["cards"] = kept
        _write_eos_local_json_0600(root, CARD_QUARANTINE_FILENAME, doc)
        return {
            "ok": True,
            "cleared": sorted(cleared),
            "remaining": sorted(kept.keys()),
            "actor": str(actor or "human").strip(),
            "reason": scrub_secrets(str(reason or "unquarantine")).strip()[:200],
        }


def list_active_quarantined_cards(
    repo_root: Path | str,
    *,
    now_ts: float | None = None,
    auto_clear: bool = True,
) -> list[dict[str, Any]]:
    """Return active quarantined card entries (auto-clearing edited/epoch-changed cards)."""
    root = Path(repo_root).expanduser().resolve()
    q_path = card_quarantine_path(root)
    if not q_path.exists() and not q_path.is_symlink():
        return []
    doc = load_card_quarantine(root)
    eff_now = float(now_ts) if now_ts is not None else time.time()
    active: list[dict[str, Any]] = []
    stale_uids: list[str] = []
    for uid, entry in sorted(doc["cards"].items()):
        if auto_clear and _entry_auto_cleared_by_card_change(root, entry):
            stale_uids.append(uid)
            continue
        until_human = bool(entry.get("quarantine_until_human", False))
        cooldown_until = entry.get("cooldown_until_ts")
        is_active = until_human
        if not is_active and cooldown_until is not None:
            try:
                is_active = eff_now < float(cooldown_until)
            except (TypeError, ValueError):
                is_active = True
        if is_active:
            active.append(dict(entry))
    for uid in stale_uids:
        clear_card_quarantine(root, card_uid=uid, reason="card_file_or_epoch_changed", actor="autopilot")
    return active


def load_autopilot_fuse_state(
    repo_root: Path | str,
    *,
    max_consecutive_failures: int | None = None,
) -> dict[str, Any]:
    """Load ``.cns-local/autopilot_fuse_state.json`` safely."""
    root = Path(repo_root).expanduser().resolve()
    eff_max = (
        max(1, min(20, int(max_consecutive_failures)))
        if max_consecutive_failures is not None
        else int(resolve_effective_autopilot_limits(root).get("max_consecutive_failures") or DEFAULT_MAX_CONSECUTIVE_FAILURES)
    )
    raw = _read_eos_local_json(root, AUTOPILOT_FUSE_STATE_FILENAME, _empty_fuse_state_doc())
    if not isinstance(raw, dict):
        raise AutopilotLedgerError("autopilot_fuse_state.json must be a JSON object")
    consec = max(0, int(raw.get("consecutive_failures") or 0))
    tripped = bool(consec >= eff_max)
    recent = [
        scrub_obj_secrets(dict(r))
        for r in (raw.get("recent_failed_cards") or ())
        if isinstance(r, Mapping)
    ][-20:]
    return {
        "schema_version": int(raw.get("schema_version") or 1),
        "consecutive_failures": consec,
        "max_consecutive_failures": eff_max,
        "tripped": tripped,
        "tripped_at": raw.get("tripped_at"),
        "last_failure_card_uid": raw.get("last_failure_card_uid"),
        "last_failure_reason": raw.get("last_failure_reason"),
        "last_win_card_uid": raw.get("last_win_card_uid"),
        "last_reset_at": raw.get("last_reset_at"),
        "last_reset_reason": raw.get("last_reset_reason"),
        "recent_failed_cards": recent,
        "updated_at": raw.get("updated_at"),
    }


def record_autopilot_fuse_failure(
    repo_root: Path | str,
    *,
    card_uid: str,
    reason: str,
    max_consecutive_failures: int = DEFAULT_MAX_CONSECUTIVE_FAILURES,
) -> dict[str, Any]:
    """Increment consecutive failure counter atomically and trip fuse when threshold reached."""
    root = Path(repo_root).expanduser().resolve()
    eff_max = max(1, min(20, int(max_consecutive_failures)))
    clean_uid = str(card_uid or "").strip()
    clean_reason = scrub_secrets(str(reason or "card_failed")).strip()[:240]
    now_iso = _utc_iso()
    with autopilot_fuse_lock(root):
        raw = _read_eos_local_json(root, AUTOPILOT_FUSE_STATE_FILENAME, _empty_fuse_state_doc())
        if not isinstance(raw, dict):
            raw = _empty_fuse_state_doc()
        consec = max(0, int(raw.get("consecutive_failures") or 0)) + 1
        tripped = consec >= eff_max
        recent = [
            scrub_obj_secrets(dict(r))
            for r in (raw.get("recent_failed_cards") or ())
            if isinstance(r, Mapping)
        ][-19:]
        recent.append({"card_uid": clean_uid, "reason": clean_reason, "ts_utc": now_iso})
        doc: dict[str, Any] = {
            "schema_version": 1,
            "consecutive_failures": consec,
            "max_consecutive_failures": eff_max,
            "tripped": tripped,
            "tripped_at": (raw.get("tripped_at") or now_iso) if tripped else None,
            "last_failure_card_uid": clean_uid,
            "last_failure_reason": clean_reason,
            "last_win_card_uid": raw.get("last_win_card_uid"),
            "last_reset_at": raw.get("last_reset_at"),
            "last_reset_reason": raw.get("last_reset_reason"),
            "recent_failed_cards": recent,
            "updated_at": now_iso,
        }
        _write_eos_local_json_0600(root, AUTOPILOT_FUSE_STATE_FILENAME, scrub_obj_secrets(doc))
        return doc


def record_autopilot_fuse_win(
    repo_root: Path | str,
    *,
    card_uid: str,
    max_consecutive_failures: int | None = None,
) -> dict[str, Any]:
    """Reset consecutive failure fuse to 0 on any verified win."""
    root = Path(repo_root).expanduser().resolve()
    eff_max = max(1, min(20, int(max_consecutive_failures or DEFAULT_MAX_CONSECUTIVE_FAILURES)))
    now_iso = _utc_iso()
    with autopilot_fuse_lock(root):
        raw = _read_eos_local_json(root, AUTOPILOT_FUSE_STATE_FILENAME, _empty_fuse_state_doc())
        if not isinstance(raw, dict):
            raw = _empty_fuse_state_doc()
        doc: dict[str, Any] = {
            "schema_version": 1,
            "consecutive_failures": 0,
            "max_consecutive_failures": eff_max,
            "tripped": False,
            "tripped_at": None,
            "last_failure_card_uid": raw.get("last_failure_card_uid"),
            "last_failure_reason": raw.get("last_failure_reason"),
            "last_win_card_uid": str(card_uid or "").strip(),
            "last_reset_at": now_iso,
            "last_reset_reason": "verified_win",
            "recent_failed_cards": [],
            "updated_at": now_iso,
        }
        _write_eos_local_json_0600(root, AUTOPILOT_FUSE_STATE_FILENAME, scrub_obj_secrets(doc))
        return doc


def reset_autopilot_fuse(
    repo_root: Path | str,
    *,
    reason: str = "human_resume",
    actor: str = "human",
    max_consecutive_failures: int | None = None,
) -> dict[str, Any]:
    """Reset consecutive failure fuse to 0 on explicit human resume/unquarantine/kill-switch clear."""
    root = Path(repo_root).expanduser().resolve()
    eff_max = max(1, min(20, int(max_consecutive_failures or DEFAULT_MAX_CONSECUTIVE_FAILURES)))
    now_iso = _utc_iso()
    clean_reason = scrub_secrets(str(reason or "human_resume")).strip()[:160]
    with autopilot_fuse_lock(root):
        raw = _read_eos_local_json(root, AUTOPILOT_FUSE_STATE_FILENAME, _empty_fuse_state_doc())
        if not isinstance(raw, dict):
            raw = _empty_fuse_state_doc()
        doc: dict[str, Any] = {
            "schema_version": 1,
            "consecutive_failures": 0,
            "max_consecutive_failures": eff_max,
            "tripped": False,
            "tripped_at": None,
            "last_failure_card_uid": raw.get("last_failure_card_uid"),
            "last_failure_reason": raw.get("last_failure_reason"),
            "last_win_card_uid": raw.get("last_win_card_uid"),
            "last_reset_at": now_iso,
            "last_reset_reason": f"{clean_reason} ({str(actor or 'human').strip()})",
            "recent_failed_cards": [],
            "updated_at": now_iso,
        }
        _write_eos_local_json_0600(root, AUTOPILOT_FUSE_STATE_FILENAME, scrub_obj_secrets(doc))
        return doc


__all__ = [
    "AUTOPILOT_CAPABILITY_GATE_DECISIONS",
    "AUTOPILOT_DISPATCH_GATE_DECISIONS",
    "AUTOPILOT_FUSE_LOCK_FILENAME",
    "AUTOPILOT_FUSE_STATE_FILENAME",
    "AUTOPILOT_QUARANTINE_LOCK_FILENAME",
    "AUTOPILOT_STATUS_LOCK_FILENAME",
    "AUTOPILOT_STATUS_LOG_FILENAME",
    "AUTOPILOT_STATUS_MD_FILENAME",
    "AutopilotKernelError",
    "AutopilotLedgerError",
    "AutopilotPolicyError",
    "AutopilotSpiError",
    "BUDGET_PACING_ACTIONS",
    "BUILTIN_CAPABILITY_PROFILES",
    "CARD_QUARANTINE_COOLDOWN_SECONDS",
    "CARD_QUARANTINE_FILENAME",
    "CapabilityProfile",
    "DEFAULT_AUTOPILOT_MAX_CONSULT_ROUNDS",
    "DEFAULT_CAPABILITY_PROFILE",
    "DEFAULT_MAX_CARD_FILES",
    "DEFAULT_MAX_CARD_LOC",
    "DEFAULT_MAX_CONSECUTIVE_FAILURES",
    "DEFAULT_MAX_CONSULT_WAIT_SECONDS",
    "DEFAULT_MAX_LEDGER_ENTRIES",
    "DEFAULT_MAX_RUNNER_INVOCATIONS_PER_HOUR",
    "DEFAULT_MAX_RUNNER_WALL_MINUTES_PER_HOUR",
    "DEFAULT_MAX_SELF_HEAL_RETRIES",
    "DEFAULT_MAX_SPI_PAYLOAD_BYTES",
    "DEFAULT_MAX_TOTAL_SELF_HEAL_RETRIES_PER_EPIC_24H",
    "DEFAULT_MAX_VERIFIER_ROUNDS",
    "DEFAULT_RESERVATION_TTL_SECONDS",
    "DEFAULT_RUN_RESERVATION_USD",
    "DEFAULT_SPI_TIMEOUT_SECONDS",
    "ESCALATION_TIER_LABELS",
    "FORBIDDEN_CREDENTIAL_ENVS",
    "FORBIDDEN_HUMAN_ONLY_FLAGS",
    "HUMAN_ONLY_CAPABILITIES",
    "JOURNAL_ACTIVE_PHASES",
    "JOURNAL_PHASES",
    "JOURNAL_TERMINAL_PHASES",
    "LAYER1_BOOKEND_NAMES",
    "LIFECYCLE_HOOKS",
    "Layer1BudgetBookend",
    "Layer1CapabilityBookend",
    "Layer1SecretScrubBookend",
    "MAX_AUTOPILOT_CONSULT_ROUNDS",
    "MAX_CONSULT_WAIT_SECONDS",
    "MAX_LEDGER_ENTRIES_CAP",
    "MAX_PERSONA_GUIDANCE_CHARS",
    "MAX_SPI_PAYLOAD_BYTES_CAP",
    "MAX_SPI_TIMEOUT_SECONDS",
    "MiddlewareChain",
    "MiddlewareDecision",
    "ResultsLedger",
    "SpiPluginSpec",
    "StartupContextMiddleware",
    "VALID_AUTOPILOT_STATES",
    "VALID_SPEND_BANDS",
    "VERIFIER_PERSONA_ROLES",
    "_normalize_retry_loop_text",
    "acquire_epic_autopilot_lock",
    "append_autopilot_status_entry",
    "autopilot_dispatch_lock",
    "autopilot_dispatch_lock_path",
    "autopilot_fuse_lock",
    "autopilot_fuse_lock_path",
    "autopilot_fuse_state_path",
    "autopilot_journal_lock",
    "autopilot_journal_lock_path",
    "autopilot_journal_path",
    "autopilot_prs_lock",
    "autopilot_prs_lock_path",
    "autopilot_prs_path",
    "autopilot_quarantine_lock",
    "autopilot_quarantine_lock_path",
    "autopilot_status_lock",
    "autopilot_status_lock_path",
    "autopilot_status_log_path",
    "autopilot_status_md_path",
    "budget_reservations_path",
    "build_autopilot_status_report",
    "build_spi_plugin_env",
    "card_quarantine_path",
    "check_capability",
    "check_card_inbox_quarantine",
    "check_card_quarantine",
    "clamp_capability_profile",
    "clamp_profile_for_persona",
    "classify_spend_band",
    "clear_card_quarantine",
    "compute_diff_and_inverse_hashes",
    "compute_failure_signature",
    "create_journal_entry",
    "epic_autopilot_lock_path",
    "evaluate_autopilot_capability_gate",
    "evaluate_autopilot_dispatch_gate",
    "evaluate_budget_pacing_gate",
    "evaluate_monotonic_test_progress",
    "evaluate_self_heal_candidate",
    "get_budget_reservation_summary",
    "get_process_started_at",
    "invoke_spi_plugin",
    "list_active_quarantined_cards",
    "load_autopilot_fuse_state",
    "load_autopilot_journal",
    "load_autopilot_prs",
    "load_autopilot_status_log",
    "load_budget_reservations",
    "load_capability_profile",
    "load_card_quarantine",
    "load_spi_plugins",
    "load_wave_history",
    "maybe_emit_scheduled_status_report",
    "parse_since_window",
    "parse_test_counts",
    "path_touches_protected_or_holdout",
    "profile_search_dirs",
    "reconcile_autopilot_crash_journal",
    "reconcile_budget_reservation",
    "record_autopilot_fuse_failure",
    "record_autopilot_fuse_win",
    "record_autopilot_pr",
    "record_card_quarantine_failure",
    "record_wave_history_event",
    "release_epic_autopilot_lock",
    "render_autopilot_status_markdown",
    "reserve_dispatch_slots",
    "reset_autopilot_fuse",
    "resolve_effective_autopilot_limits",
    "resolve_headless_worker_model_route",
    "resolve_persona_spec",
    "results_ledger_lock",
    "results_ledger_lock_path",
    "results_ledger_path",
    "save_capability_profile",
    "scrub_obj_secrets",
    "scrub_secrets",
    "tombstone_results_ledger",
    "tracked_autopilot_status_md_path",
    "transition_journal_phase",
    "validate_command_argv_safety",
    "validate_profile_name",
    "wave_history_lock",
    "wave_history_lock_path",
    "wave_history_path",
    "write_tracked_autopilot_status_md",
]
