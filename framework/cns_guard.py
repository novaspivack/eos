"""Pure-Python Destructive-Command Guard & Temporary Edit-Scope Freeze for EOS v1.9.1.

Pure Python 3.9+ stdlib (+ sibling EOS core modules ``_atomic``, ``cns_security``,
``cns_mandates`` with pure-stdlib fallbacks). 100% offline: ZERO network imports,
ZERO ``eval``/``exec``/``subprocess``/``shell=True``, ZERO ``framework -> modules``
imports, and ZERO nested ``epic_lock`` / ``board_lock`` acquisitions.

Provides:
  1. Pure 48-state 5-outcome finite decision gate (Lean 4 ``decide`` ready for
     ``DestructiveGuardGateMatrix.lean``):
     - ``evaluate_destructive_guard_gate``
  2. Fast pure-Python shell command analyzer & repo-aware checker:
     - ``analyze_shell_command``
     - ``check_command_safety``
  3. Temporary directory edit-scope freeze stored in ``0o600``
     ``.eos-local/guard_freeze.json`` with symlink-safe containment inside repo:
     - ``freeze_edit_scope``
     - ``unfreeze_edit_scope``
     - ``get_freeze_status``
     - ``check_path_against_freeze``
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import fnmatch
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shlex
import stat
import tempfile
import threading
from typing import Any, Iterator, Mapping, Sequence

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from ._atomic import atomic_write_json  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        atomic_write_json = None  # type: ignore[assignment]

try:
    import cns_mandates  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_mandates  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_mandates = None  # type: ignore[assignment]

try:
    import cns_security  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_security  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_security = None  # type: ignore[assignment]

try:
    import cns_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_config = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Constants & Exceptions
# ---------------------------------------------------------------------------

SCHEMA_VERSION = 1
GUARD_FREEZE_REL_PATH = ".cns-local/guard_freeze.json"
GUARD_LOCK_REL_PATH = ".cns-local/guard.lock"

VALID_COMMAND_RISKS: tuple[str, ...] = ("safe", "caution", "destructive")
DESTRUCTIVE_GUARD_GATE_DECISIONS: tuple[str, ...] = (
    "allow",
    "warn",
    "block_destructive",
    "block_out_of_freeze",
    "block_protected_immutable",
)

_SAFE_TEMP_PREFIXES: tuple[str, ...] = ("/tmp/", "/var/tmp/", "/private/tmp/", "/var/folders/")

_PROTECTED_IMMUTABLE_FRAGMENTS: tuple[str, ...] = (
    "cns_ai_constitution.md",
    "cns_ai_constitution.yaml",
    "constitution.yaml",
    "constitution.md",
    "mandates.yaml",
    "master_policy.yaml",
    "holdout.paths",
    "check_cns_invariants.py",
    "export_cns_tables_to_lean.py",
    "run_tlc.py",
    "cns_autopilot_kernel.py",
    "cns_trust.py",
    "cns_skills.py",
    "cns_security.py",
    "cns_privacy.py",
    "cns_secret_patterns.py",
    "cns_publish_audit.py",
    "cns_mandates.py",
    "cns_guard.py",
    "cns_repo_config.yaml",
    "cns_local_streams.yaml",
    "cns/upstream_watch.yaml",
    "eos/upstream_watch.yaml",
    ".cns-local/privacy_policy.yaml",
    ".eos-local/privacy_policy.yaml",
    "repo_privacy_ledger.json",
    "privacy_exceptions.json",
    ".cns-local/policy.json",
    ".cns-local/approvals.json",
    ".cns-local/kill_switch.json",
    ".cns-local/admitted_skills.json",
    ".cns-local/skill_waivers.json",
    ".cns-local/guard_freeze.json",
    ".eos-local/policy.json",
    ".eos-local/approvals.json",
    ".eos-local/kill_switch.json",
    ".eos-local/admitted_skills.json",
    ".eos-local/skill_waivers.json",
    ".eos-local/guard_freeze.json",
)

_PROTECTED_DIR_PREFIXES: tuple[str, ...] = (
    ".git",
    ".github/workflows",
    "framework/cns_templates/constitution",
)

_EOS_SOURCE_ONLY_PROTECTED_DIR_PREFIXES: tuple[str, ...] = (
    "formal/lean",
    "formal/tla",
)

_MUTATING_VERBS: frozenset[str] = frozenset(
    {
        "rm",
        "rmdir",
        "unlink",
        "shred",
        "mv",
        "cp",
        "ln",
        "touch",
        "mkdir",
        "chmod",
        "chown",
        "chgrp",
        "truncate",
        "tee",
        "dd",
        "install",
    }
)

_READONLY_VERBS: frozenset[str] = frozenset(
    {
        "ls",
        "cat",
        "head",
        "tail",
        "less",
        "more",
        "grep",
        "egrep",
        "fgrep",
        "rg",
        "ag",
        "stat",
        "file",
        "wc",
        "diff",
        "pwd",
        "which",
        "whereis",
        "echo",
        "printf",
        "true",
        "false",
        "test",
        "[",
        "pytest",
        "py.test",
        "ruff",
        "mypy",
        "flake8",
        "black",
    }
)

_FORK_BOMB_RE = re.compile(r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:")
_PIPE_TO_SHELL_RE = re.compile(
    r"\b(?:curl|wget)\b[^|\n]{0,300}\|\s*(?:sudo\s+)?(?:(?:ba|z|da|k)?sh|python[23]?|perl|ruby)\b",
    re.IGNORECASE,
)
_SQL_DROP_TRUNCATE_RE = re.compile(
    r"\b(?:DROP\s+(?:TABLE|DATABASE|SCHEMA|INDEX|VIEW)|TRUNCATE\s+(?:TABLE\s+)?[A-Za-z_\"`[])",
    re.IGNORECASE,
)
_SQL_DELETE_RE = re.compile(
    r"\bDELETE\s+FROM\s+[A-Za-z0-9_.\"`[\]]+(?!\s+WHERE\b)\s*(?:;|\"|'|\Z)",
    re.IGNORECASE,
)
_REDIRECT_WRITE_RE = re.compile(r"(?:^|[^0-9])(?:1|2|&)?>>?\s*([^\s;&|]+)")
_INPROC_LOCKS_GUARD = threading.Lock()
_INPROC_LOCKS: dict[str, threading.Lock] = {}


class GuardError(RuntimeError):
    """Base exception for EOS Destructive-Command Guard & Freeze errors."""


class GuardStorageError(GuardError):
    """Raised when ``.eos-local/guard_freeze.json`` is symlinked, unsafe, or corrupt."""


class GuardBlockedError(GuardError):
    """Raised when a command or path operation is blocked by the guard."""


# ---------------------------------------------------------------------------
# 1. Pure 48-State 5-Outcome Finite Decision Gate (Lean 4 `decide` Ready)
# ---------------------------------------------------------------------------


def evaluate_destructive_guard_gate(
    command_risk: str,
    inside_freeze_scope: bool,
    freeze_active: bool,
    explicit_human_approval: bool,
    is_constitution_or_protected: bool,
) -> str:
    """Evaluate the 48-state 5-outcome pure finite destructive-command guard gate.

    Exported to ``formal/lean/CnsFormal/DestructiveGuardGateMatrix.lean``.

    Priority order:
      1. ``block_protected_immutable`` — unconditional whenever
         ``is_constitution_or_protected`` is True (non-overridable).
      2. ``block_destructive`` — whenever ``command_risk == "destructive"`` and
         ``explicit_human_approval`` is False.
      3. ``block_out_of_freeze`` — whenever ``freeze_active`` is True and
         ``inside_freeze_scope`` is False.
      4. ``warn`` — when ``command_risk == "destructive"`` with
         ``explicit_human_approval`` OR ``command_risk == "caution"`` without
         ``explicit_human_approval``.
      5. ``allow`` — otherwise.
    """
    if command_risk not in VALID_COMMAND_RISKS:
        raise ValueError(
            f"Invalid command_risk {command_risk!r}; expected one of {', '.join(VALID_COMMAND_RISKS)}"
        )

    protected = bool(is_constitution_or_protected)
    in_scope = bool(inside_freeze_scope)
    frozen = bool(freeze_active)
    approved = bool(explicit_human_approval)

    if protected:
        return "block_protected_immutable"
    if command_risk == "destructive" and not approved:
        return "block_destructive"
    if frozen and not in_scope:
        return "block_out_of_freeze"
    if command_risk == "destructive":
        return "warn"
    if command_risk == "caution" and not approved:
        return "warn"
    return "allow"


# ---------------------------------------------------------------------------
# 2. Safe Path, Locking & Freeze Storage Helpers
# ---------------------------------------------------------------------------


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _INPROC_LOCKS_GUARD:
        lock = _INPROC_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INPROC_LOCKS[key] = lock
        return lock


def _resolve_safe_repo_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if os.path.islink(str(raw)) or raw.is_symlink():
        raise GuardStorageError(f"Refusing symlinked repo_root: {raw}")
    if raw.exists() and not raw.is_dir():
        raise GuardStorageError(f"repo_root is not a directory: {raw}")
    return raw.resolve()


def _has_symlink_between(ancestor: Path, target: Path) -> bool:
    try:
        rel = target.relative_to(ancestor)
    except ValueError:
        return True
    cur = ancestor
    if os.path.islink(str(cur)) or cur.is_symlink():
        return True
    for part in rel.parts:
        cur = cur / part
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                return True
        except OSError:
            return True
    return False


def _ensure_safe_local_dir(root: Path, *, create: bool) -> Path:
    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        if os.path.islink(str(cand)) or cand.is_symlink():
            raise GuardStorageError(f"Refusing symlinked {cand_name} directory: {cand}")
    if cns_config is not None:
        local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    else:
        local_dir = root / ".eos-local" if (root / ".eos-local").exists() and not (root / ".cns-local").exists() else root / ".cns-local"
    if local_dir.exists():
        if not local_dir.is_dir():
            raise GuardStorageError(f"{local_dir.name} exists and is not a directory: {local_dir}")
        resolved = local_dir.resolve()
        if not resolved.is_relative_to(root):
            raise GuardStorageError(f"{local_dir.name} escapes repo_root: {resolved}")
        return resolved
    if not create:
        return local_dir
    local_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(local_dir, 0o700)
        except OSError:
            pass
    resolved = local_dir.resolve()
    if not resolved.is_relative_to(root):
        raise GuardStorageError(f"{local_dir.name} escapes repo_root: {resolved}")
    return resolved


@contextlib.contextmanager
def _guard_lock(root: Path) -> Iterator[Path]:
    local_dir = _ensure_safe_local_dir(root, create=True)
    lock_path = local_dir / "guard.lock"
    if os.path.islink(str(lock_path)) or lock_path.is_symlink():
        raise GuardStorageError(f"Refusing symlinked guard.lock: {lock_path}")
    inproc = _inproc_lock_for(lock_path)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            if os.name != "nt" and hasattr(os, "fchmod"):
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
            if _fcntl is not None:
                _fcntl.flock(fd, _fcntl.LOCK_EX)
            yield lock_path
        finally:
            if _fcntl is not None:
                try:
                    _fcntl.flock(fd, _fcntl.LOCK_UN)
                except OSError:
                    pass
            os.close(fd)


def _write_json_0600(path: Path, data: Mapping[str, Any]) -> Path:
    if atomic_write_json is not None:
        written = atomic_write_json(path, dict(data), indent=2, ensure_ascii=False, mode=0o600)
    else:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, raw_tmp = tempfile.mkstemp(prefix=".eos-guard.", suffix=".tmp", dir=str(target.parent))
        tmp_path = Path(raw_tmp)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(dict(data), fh, indent=2, ensure_ascii=False)
                fh.write("\n")
                fh.flush()
            if os.name != "nt":
                os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, target)
            written = target
        except BaseException:
            try:
                tmp_path.unlink()
            except OSError:
                pass
            raise
    if os.name != "nt":
        try:
            os.chmod(written, 0o600)
        except OSError:
            pass
    return written


def _read_freeze_file(root: Path, *, create_dir: bool = False) -> tuple[Path, dict[str, Any]]:
    local_dir = _ensure_safe_local_dir(root, create=create_dir)
    freeze_path = local_dir / "guard_freeze.json"
    if (
        not create_dir
        and not freeze_path.exists()
        and not freeze_path.is_symlink()
        and local_dir.name == ".cns-local"
    ):
        legacy_dir = root / ".eos-local"
        legacy_freeze = legacy_dir / "guard_freeze.json"
        if legacy_freeze.exists() or legacy_freeze.is_symlink():
            if os.path.islink(str(legacy_dir)) or legacy_dir.is_symlink():
                raise GuardStorageError(f"Refusing symlinked .eos-local directory: {legacy_dir}")
            local_dir = legacy_dir.resolve()
            if not local_dir.is_relative_to(root):
                raise GuardStorageError(f".eos-local escapes repo_root: {local_dir}")
            freeze_path = legacy_freeze
    if os.path.islink(str(freeze_path)) or freeze_path.is_symlink():
        raise GuardStorageError(f"Refusing symlinked guard_freeze.json: {freeze_path}")
    if not freeze_path.exists():
        return freeze_path, {"schema_version": SCHEMA_VERSION, "active": False, "scope_path": ""}
    if freeze_path.is_dir():
        raise GuardStorageError(f"Expected file at {freeze_path}, found directory")
    resolved = freeze_path.resolve()
    if not resolved.is_relative_to(local_dir.resolve()):
        raise GuardStorageError(f"guard_freeze.json escapes {local_dir.name}: {resolved}")
    if os.name != "nt":
        try:
            mode_bits = stat.S_IMODE(freeze_path.stat().st_mode)
            if mode_bits & 0o077:
                os.chmod(freeze_path, 0o600)
        except OSError:
            pass
    try:
        raw = freeze_path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as exc:
        raise GuardStorageError(f"Failed to read {freeze_path}: {exc}") from exc
    if not raw:
        return freeze_path, {"schema_version": SCHEMA_VERSION, "active": False, "scope_path": ""}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GuardStorageError(f"Corrupt JSON in {freeze_path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise GuardStorageError(f"Invalid guard_freeze.json format: expected object, got {type(loaded).__name__}")
    return freeze_path, loaded


def _resolve_repo_relative_scope(root: Path, raw_path: Path | str) -> tuple[str, Path]:
    raw_str = str(raw_path or "").strip()
    if not raw_str or "\x00" in raw_str:
        raise GuardStorageError(f"Invalid freeze scope path: {raw_path!r}")
    p = Path(raw_str).expanduser()
    cand = p if p.is_absolute() else (root / p)
    # Reject any lexical parent traversal or symlink chain inside or outside repo
    if os.path.islink(str(cand)) or cand.is_symlink():
        raise GuardStorageError(f"Refusing symlinked freeze path: {cand}")
    try:
        resolved = cand.resolve()
    except OSError as exc:
        raise GuardStorageError(f"Failed to resolve freeze path {raw_path!r}: {exc}") from exc
    if not (resolved == root or resolved.is_relative_to(root)):
        raise GuardStorageError(f"Freeze scope path escapes repo_root: {raw_path!r}")
    if _has_symlink_between(root, resolved):
        raise GuardStorageError(f"Refusing freeze path traversing symlink: {raw_path!r}")
    rel = resolved.relative_to(root).as_posix()
    return (rel if rel else "."), resolved


def freeze_edit_scope(
    repo_root: Path | str,
    path: Path | str,
    *,
    actor: str = "human",
    reason: str = "",
) -> dict[str, Any]:
    """Activate a temporary directory/path edit-scope freeze in ``.eos-local/guard_freeze.json``."""
    root = _resolve_safe_repo_root(repo_root)
    rel_scope, resolved_scope = _resolve_repo_relative_scope(root, path)
    clean_actor = str(actor or "human").strip() or "human"
    clean_reason = " ".join(str(reason or "").strip().splitlines())
    now_iso = _utc_iso()

    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "active": True,
        "scope_path": rel_scope,
        "resolved_path": str(resolved_scope),
        "actor": clean_actor,
        "reason": clean_reason,
        "frozen_at_utc": now_iso,
        "unfrozen_at_utc": None,
    }
    with _guard_lock(root):
        freeze_path, _ = _read_freeze_file(root, create_dir=True)
        _write_json_0600(freeze_path, record)

    return {
        "ok": True,
        "active": True,
        "scope_path": rel_scope,
        "resolved_path": str(resolved_scope),
        "actor": clean_actor,
        "reason": clean_reason,
        "frozen_at_utc": now_iso,
        "path": str(freeze_path),
    }


def unfreeze_edit_scope(
    repo_root: Path | str,
    *,
    actor: str = "human",
) -> dict[str, Any]:
    """Deactivate the temporary edit-scope freeze in ``.eos-local/guard_freeze.json``."""
    root = _resolve_safe_repo_root(repo_root)
    clean_actor = str(actor or "human").strip() or "human"
    now_iso = _utc_iso()

    with _guard_lock(root):
        freeze_path, prev = _read_freeze_file(root, create_dir=True)
        was_active = bool(prev.get("active"))
        prev_scope = str(prev.get("scope_path") or "")
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "active": False,
            "scope_path": "",
            "previous_scope_path": prev_scope,
            "actor": clean_actor,
            "reason": str(prev.get("reason") or ""),
            "frozen_at_utc": prev.get("frozen_at_utc"),
            "unfrozen_at_utc": now_iso,
        }
        if freeze_path.exists() or was_active:
            _write_json_0600(freeze_path, record)

    return {
        "ok": True,
        "active": False,
        "was_active": was_active,
        "previous_scope_path": prev_scope,
        "actor": clean_actor,
        "unfrozen_at_utc": now_iso,
        "path": str(freeze_path),
    }


def get_freeze_status(repo_root: Path | str) -> dict[str, Any]:
    """Return current temporary edit-scope freeze status from ``.eos-local/guard_freeze.json``."""
    root = _resolve_safe_repo_root(repo_root)
    freeze_path, doc = _read_freeze_file(root)
    active = bool(doc.get("active"))
    scope_path = str(doc.get("scope_path") or "").strip() if active else ""
    if active and not scope_path:
        active = False
    return {
        "ok": True,
        "active": active,
        "scope_path": scope_path,
        "resolved_path": str(doc.get("resolved_path") or "") if active else "",
        "actor": str(doc.get("actor") or ""),
        "reason": str(doc.get("reason") or ""),
        "frozen_at_utc": doc.get("frozen_at_utc"),
        "unfrozen_at_utc": doc.get("unfrozen_at_utc"),
        "path": str(freeze_path),
    }


def check_path_against_freeze(repo_root: Path | str, path: Path | str) -> dict[str, Any]:
    """Check whether ``path`` is permitted under any active edit-scope freeze."""
    root = _resolve_safe_repo_root(repo_root)
    status = get_freeze_status(root)
    freeze_active = bool(status["active"])
    scope_path = str(status["scope_path"] or "")

    raw_s = str(path or "").strip()
    if not freeze_active:
        return {
            "ok": True,
            "freeze_active": False,
            "inside_freeze_scope": True,
            "allowed": True,
            "scope_path": "",
            "target_path": raw_s,
            "reason": "No edit-scope freeze active.",
        }

    if not raw_s or "\x00" in raw_s:
        return {
            "ok": False,
            "freeze_active": True,
            "inside_freeze_scope": False,
            "allowed": False,
            "scope_path": scope_path,
            "target_path": raw_s,
            "reason": f"Invalid target path {path!r} while freeze is active on {scope_path!r}.",
        }

    try:
        rel_target, resolved_target = _resolve_repo_relative_scope(root, raw_s)
        rel_scope, resolved_scope = _resolve_repo_relative_scope(root, scope_path)
    except GuardStorageError as exc:
        return {
            "ok": False,
            "freeze_active": True,
            "inside_freeze_scope": False,
            "allowed": False,
            "scope_path": scope_path,
            "target_path": raw_s,
            "reason": str(exc),
        }

    inside = (
        rel_scope == "."
        or resolved_target == resolved_scope
        or resolved_target.is_relative_to(resolved_scope)
    )
    return {
        "ok": inside,
        "freeze_active": True,
        "inside_freeze_scope": inside,
        "allowed": inside,
        "scope_path": rel_scope,
        "target_path": rel_target,
        "reason": (
            ""
            if inside
            else f"Path {rel_target!r} is outside active edit-scope freeze {rel_scope!r}."
        ),
    }


# ---------------------------------------------------------------------------
# 3. Pure-Python Shell Command Analyzer & Repo-Aware Command Safety Check
# ---------------------------------------------------------------------------


def _split_shell_segments(cmd: str) -> list[str]:
    """Split a shell command on unquoted ``&&``, ``||``, ``;``, ``|``, and newlines."""
    segments: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    n = len(cmd)
    i = 0
    while i < n:
        ch = cmd[i]
        if escaped:
            buf.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\" and not in_single:
            buf.append(ch)
            escaped = True
            i += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            i += 1
            continue
        if not in_single and not in_double:
            if ch in ("\n", ";"):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf.clear()
                i += 1
                continue
            if ch in ("&", "|"):
                if i + 1 < n and cmd[i + 1] == ch:
                    seg = "".join(buf).strip()
                    if seg:
                        segments.append(seg)
                    buf.clear()
                    i += 2
                    continue
                if ch == "|":
                    seg = "".join(buf).strip()
                    if seg:
                        segments.append(seg)
                    buf.clear()
                    i += 1
                    continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def _tokenize_segment(seg: str) -> list[str]:
    try:
        return shlex.split(seg, posix=True)
    except ValueError:
        return seg.split()


def _strip_env_and_wrappers(tokens: list[str]) -> list[str]:
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if idx == 0 and "=" in tok and not tok.startswith("-"):
            idx += 1
            continue
        if tok in ("sudo", "env", "command", "nohup", "time"):
            idx += 1
            while idx < len(tokens) and tokens[idx].startswith("-"):
                idx += 1
            while idx < len(tokens) and "=" in tokens[idx] and not tokens[idx].startswith("-"):
                idx += 1
            continue
        break
    return tokens[idx:]


def _is_safe_temp_path(target: str) -> bool:
    raw = target.replace("\\", "/").strip()
    if not raw or any(ch in raw for ch in ("*", "?", "[", "{", "$", "~")):
        return False
    raw_segs = [seg for seg in raw.split("/") if seg]
    if ".." in raw_segs:
        return False
    norm = posixpath.normpath(raw)
    if not norm.startswith("/"):
        return False
    for pfx in _SAFE_TEMP_PREFIXES:
        if norm.startswith(pfx):
            rest = norm[len(pfx) :].strip("/")
            # `/tmp` or `/tmp/*` alone is NOT a safe specific target; `/tmp/foo.txt` or `/tmp/dir/a` is.
            if rest and rest != ".":
                return True
    return False


def _is_broad_or_root_target(target: str) -> bool:
    s = str(target or "").strip().replace("\\", "/")
    if not s:
        return True
    # Normalize trailing slash for checks except "/"
    norm = "/" if s == "/" else s.rstrip("/")
    if norm.startswith("/") and not any(ch in norm for ch in ("*", "?", "[", "$", "~")):
        norm = posixpath.normpath(norm)
    if norm in ("/", "/*", "~", "~/", "~/*", "$HOME", "${HOME}", ".", "./", "..", "../", "*", "./*"):
        return True
    if norm.startswith(("$HOME/", "${HOME}/", "~/")):
        return True
    if any(ch in norm for ch in ("*", "?", "[")):
        return True
    system_roots = {
        "/bin",
        "/boot",
        "/dev",
        "/etc",
        "/home",
        "/lib",
        "/lib64",
        "/opt",
        "/proc",
        "/root",
        "/run",
        "/sbin",
        "/srv",
        "/sys",
        "/tmp",
        "/usr",
        "/var",
        "/Applications",
        "/Library",
        "/System",
        "/Users",
        "/Volumes",
        "/private",
        "/private/tmp",
        "/private/var",
    }
    for pfx in (
        "/bin/",
        "/boot/",
        "/dev/",
        "/etc/",
        "/lib/",
        "/lib64/",
        "/opt/",
        "/proc/",
        "/root/",
        "/sbin/",
        "/sys/",
        "/usr/",
        "/system/",
        "/library/",
        "/applications/",
        "/users/",
        "/home/",
        "/volumes/",
    ):
        if norm.lower().startswith(pfx):
            return True
    if norm.lower().startswith("/var/") and not norm.lower().startswith("/var/folders/"):
        return True
    return False


def _is_protected_path_token(raw_path: str, repo_root: Path | None = None) -> bool:
    s = str(raw_path or "").strip().replace("\\", "/")
    if not s or s.startswith("-"):
        return False
    while s.startswith("./"):
        s = s[2:]
    low = s.lower().rstrip("/")
    if not low:
        return False

    for frag in _PROTECTED_IMMUTABLE_FRAGMENTS:
        if low == frag or low.endswith("/" + frag):
            return True
    for pfx in _PROTECTED_DIR_PREFIXES:
        if low == pfx or low.startswith(pfx + "/") or ("/" + pfx + "/") in low or low.endswith("/" + pfx):
            return True
    in_eos_src = cns_mandates is None or cns_mandates.is_eos_source_repo(repo_root)
    if in_eos_src:
        for pfx in _EOS_SOURCE_ONLY_PROTECTED_DIR_PREFIXES:
            if low == pfx or low.startswith(pfx + "/") or ("/" + pfx + "/") in low or low.endswith("/" + pfx):
                return True

    rel_candidate = low
    is_repo_relative = not (
        s.startswith(("/", "~", "$"))
        or any(ch in low for ch in ("*", "?", "["))
    )
    if repo_root is not None:
        try:
            p = Path(raw_path).expanduser()
            if p.is_absolute():
                resolved_root = repo_root.resolve()
                resolved_p = p.resolve()
                if resolved_p.is_relative_to(resolved_root):
                    rel_candidate = resolved_p.relative_to(resolved_root).as_posix().lower()
                    is_repo_relative = bool(rel_candidate) and not any(
                        ch in rel_candidate for ch in ("*", "?", "[")
                    )
        except OSError:
            pass

    if is_repo_relative and cns_mandates is not None:
        try:
            if cns_mandates.is_constitutional_immutable_path(rel_candidate, repo_root=repo_root):
                return True
            if cns_mandates.classify_artifact_path(rel_candidate, repo_root=repo_root) == "L4":
                return True
        except Exception:
            pass
    if is_repo_relative and cns_security is not None:
        try:
            for pat in getattr(cns_security, "DEFAULT_PROTECTED_PATHS", ()):
                if cns_security._matches_protected_pattern(rel_candidate, pat, case_insensitive=True):
                    return True
        except Exception:
            pass
    return False


def _extract_redirect_targets(seg: str) -> list[str]:
    targets: list[str] = []
    for m in _REDIRECT_WRITE_RE.finditer(seg):
        tok = m.group(1).strip().strip("'\"")
        if tok and not tok.startswith("&") and tok != "/dev/null":
            targets.append(tok)
    return targets


def _analyze_rm_command(
    args: list[str],
    *,
    matched_rules: list[str],
    reasons: list[str],
    target_paths: list[str],
    repo_root: Path | None,
) -> tuple[str, bool]:
    recursive = False
    force = False
    targets: list[str] = []
    end_of_flags = False
    for tok in args:
        if not end_of_flags and tok == "--":
            end_of_flags = True
            continue
        if not end_of_flags and tok.startswith("--"):
            low = tok.lower()
            if low == "--recursive":
                recursive = True
            elif low == "--force":
                force = True
            continue
        if not end_of_flags and tok.startswith("-") and len(tok) > 1:
            flags = tok[1:]
            if "r" in flags or "R" in flags:
                recursive = True
            if "f" in flags:
                force = True
            continue
        targets.append(tok)

    target_paths.extend(targets)
    protected_hit = any(_is_protected_path_token(t, repo_root=repo_root) for t in targets)
    if protected_hit:
        matched_rules.append("protected_path_delete")
        reasons.append("Refusing deletion of protected or constitutional path.")

    if not targets:
        return ("caution" if (recursive or force) else "safe"), protected_hit

    if recursive:
        for t in targets:
            if _is_safe_temp_path(t):
                continue
            # Recursive rm on root, home, wildcard, system path, or workspace/relative path
            if _is_broad_or_root_target(t) or not Path(t).is_absolute() or force:
                matched_rules.append("rm_recursive_destructive")
                reasons.append(f"Destructive recursive rm targeting {t!r}.")
                return "destructive", protected_hit
        # Specific /tmp/... subdir cleanup
        matched_rules.append("rm_recursive_temp")
        reasons.append("Recursive rm targeting temporary directory.")
        return "caution", protected_hit

    return "safe", protected_hit


def _analyze_git_command(
    args: list[str],
    *,
    matched_rules: list[str],
    reasons: list[str],
    target_paths: list[str],
    repo_root: Path | None,
) -> tuple[str, bool, bool]:
    """Return ``(risk, protected_hit, is_mutating)`` for a git command."""
    # Skip leading git global flags like -C <dir>, -c k=v, --git-dir=...
    i = 0
    while i < len(args):
        tok = args[i]
        if tok in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        break
    if i >= len(args):
        return "safe", False, False

    subcmd = args[i].lower()
    sub_args = args[i + 1 :]
    low_args = [a.lower() for a in sub_args]

    if subcmd in ("status", "diff", "log", "show", "rev-parse", "ls-files", "branch") and not any(
        a in ("-d", "-D", "--delete", "-m", "-M") for a in sub_args
    ):
        return "safe", False, False

    if subcmd == "reset":
        if "--hard" in low_args or "--merge" in low_args:
            matched_rules.append("git_reset_hard")
            reasons.append("Destructive git reset --hard discards uncommitted changes.")
            return "destructive", False, True
        return "caution", False, True

    if subcmd == "clean":
        has_dry_run = ("-n" in sub_args) or ("--dry-run" in low_args) or any(
            a.startswith("-") and not a.startswith("--") and "n" in a[1:] for a in sub_args
        )
        if has_dry_run:
            return "safe", False, False
        has_force = ("--force" in low_args) or any(
            a.startswith("-") and not a.startswith("--") and "f" in a[1:] for a in sub_args
        )
        has_dir_or_x = any(
            a in ("--force", "-d", "-x", "-X")
            or (a.startswith("-") and not a.startswith("--") and any(c in a[1:] for c in ("d", "x", "X")))
            for a in sub_args
        )
        if has_force and has_dir_or_x:
            matched_rules.append("git_clean_fdx")
            reasons.append("Destructive git clean permanently removes untracked files/directories.")
            return "destructive", False, True
        return "caution", False, True

    if subcmd == "push":
        has_force_with_lease = any(a.startswith("--force-with-lease") or a.startswith("--force-if-includes") for a in low_args)
        has_force_flag = any(
            a == "--force" or a == "-f" or (a.startswith("-") and not a.startswith("--") and "f" in a[1:])
            for a in sub_args
        )
        pos_args = [a for a in sub_args if not a.startswith("-")]
        targets_main_or_master = any(
            p in ("main", "master") or p.endswith(":main") or p.endswith(":master")
            or p.endswith("/main") or p.endswith("/master")
            for p in pos_args
        )
        if has_force_flag:
            matched_rules.append("git_push_force")
            reasons.append("Destructive git push --force / -f can rewrite remote history.")
            return "destructive", False, False
        if has_force_with_lease and targets_main_or_master:
            matched_rules.append("git_push_force_main")
            reasons.append("Force-pushing main/master is blocked.")
            return "destructive", False, False
        if "git_push" not in matched_rules:
            matched_rules.append("git_push")
        return "safe", False, False

    if subcmd == "branch":
        if "-D" in sub_args:
            matched_rules.append("git_branch_force_delete")
            reasons.append("Destructive git branch -D deletes a branch without merge check.")
            return "destructive", False, False
        if "-d" in sub_args or "--delete" in low_args:
            return "caution", False, False
        return "safe", False, False

    if subcmd in ("checkout", "restore"):
        # e.g. `git checkout -- .` or `git restore .`
        non_flag = [a for a in sub_args if not a.startswith("-")]
        if subcmd == "checkout" and ("-b" in sub_args or "-B" in sub_args):
            return ("destructive" if "-B" in sub_args else "safe"), False, False
        if "--" in sub_args:
            after_dash = sub_args[sub_args.index("--") + 1 :]
            if any(p in (".", "./", "*", "..") for p in after_dash):
                matched_rules.append("git_discard_worktree")
                reasons.append("Destructive git checkout/restore discards local working tree changes.")
                return "destructive", False, True
            target_paths.extend(after_dash)
            prot = any(_is_protected_path_token(p, repo_root=repo_root) for p in after_dash)
            return "caution", prot, True
        if subcmd == "restore" and any(p in (".", "./", "*", "..") for p in non_flag):
            matched_rules.append("git_restore_worktree")
            reasons.append("Destructive git restore . discards working tree changes.")
            return "destructive", False, True
        return "safe", False, False

    if subcmd == "add":
        add_targets = [a for a in sub_args if not a.startswith("-") and a not in (".", "-A")]
        target_paths.extend(add_targets)
        return "safe", False, False

    return "safe", False, False


_RISK_RANK = {"safe": 0, "caution": 1, "destructive": 2}


def _extract_shell_c_payload(args: Sequence[str]) -> str | None:
    """Return the inline script argument for ``sh/bash/zsh -c`` or combined flags like ``-lc`` / ``-ec``."""
    skip_next = False
    for idx, tok in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        if tok == "--":
            break
        if tok in ("-o", "+o"):
            skip_next = True
            continue
        if tok == "-c" or (tok.startswith("-") and not tok.startswith("--") and "c" in tok[1:]):
            if idx + 1 < len(args):
                return args[idx + 1]
            return ""
    return None


def _analyze_find_command(
    args: list[str],
    *,
    matched_rules: list[str],
    reasons: list[str],
    target_paths: list[str],
    repo_root: Path | None,
    depth: int,
) -> tuple[str, bool, bool]:
    """Return ``(risk, protected_hit, is_mutating)`` for a ``find`` command."""
    root_paths: list[str] = []
    idx = 0
    while idx < len(args):
        tok = args[idx]
        if tok in ("(", ")", "!", ",", ";") or tok.startswith("-"):
            break
        root_paths.append(tok)
        idx += 1
    if not root_paths:
        root_paths = ["."]

    overall_risk = "safe"
    protected_hit = False
    is_mutating = False

    i = idx
    while i < len(args):
        tok = args[i]
        low = tok.lower()
        if low == "-delete":
            is_mutating = True
            target_paths.extend(root_paths)
            for rp in root_paths:
                if _is_protected_path_token(rp, repo_root=repo_root):
                    protected_hit = True
                    matched_rules.append("protected_path_delete")
                    reasons.append(f"Refusing find -delete on protected path {rp!r}.")
                if _is_safe_temp_path(rp):
                    overall_risk = _max_risk(overall_risk, "caution")
                    matched_rules.append("find_delete_temp")
                    reasons.append(f"find -delete targeting temporary directory {rp!r}.")
                else:
                    overall_risk = _max_risk(overall_risk, "destructive")
                    matched_rules.append("find_delete_destructive")
                    reasons.append(f"Destructive find -delete targeting {rp!r}.")
            i += 1
            continue

        if low in ("-fprint", "-fprint0", "-fprintf", "-fls"):
            is_mutating = True
            if i + 1 < len(args):
                out_path = args[i + 1]
                target_paths.append(out_path)
                if _is_protected_path_token(out_path, repo_root=repo_root):
                    protected_hit = True
                    matched_rules.append("protected_path_redirect")
                    reasons.append(f"Refusing find {low} output to protected path {out_path!r}.")
            i += 3 if low == "-fprintf" else 2
            continue

        if low in ("-exec", "-execdir", "-ok", "-okdir"):
            inner_tokens: list[str] = []
            j = i + 1
            while j < len(args) and args[j] not in (";", "\\;", "+"):
                inner_tokens.append(args[j])
                j += 1
            if inner_tokens:
                if depth >= 4:
                    is_mutating = True
                    overall_risk = _max_risk(overall_risk, "destructive")
                    matched_rules.append("find_exec_nesting_limit")
                    reasons.append("Nested find -exec exceeded inspection depth.")
                else:
                    for rp in root_paths:
                        expanded = [t.replace("{}", rp) for t in inner_tokens]
                        sub_cmd = shlex.join(expanded)
                        nested = _analyze_command_internal(sub_cmd, repo_root=repo_root, depth=depth + 1)
                        overall_risk = _max_risk(overall_risk, nested["command_risk"])
                        protected_hit = protected_hit or nested["is_constitution_or_protected"]
                        is_mutating = is_mutating or nested["is_mutating"]
                        matched_rules.extend(nested["matched_rules"])
                        reasons.extend(nested["reasons"])
                        target_paths.extend(nested["target_paths"])
                        inner_verb = Path(expanded[0]).name.lower() if expanded else ""
                        if inner_verb and inner_verb not in _READONLY_VERBS and not nested["is_mutating"]:
                            is_mutating = True
                            overall_risk = _max_risk(overall_risk, "caution")
                            matched_rules.append("find_exec_command")
                            reasons.append(f"find {low} executes non-readonly command {inner_verb!r}.")
            i = j + 1
            continue

        i += 1

    return overall_risk, protected_hit, is_mutating


def _max_risk(a: str, b: str) -> str:
    return a if _RISK_RANK[a] >= _RISK_RANK[b] else b


def _analyze_command_internal(
    cmd: str,
    *,
    repo_root: Path | None = None,
    depth: int = 0,
) -> dict[str, Any]:
    raw_cmd = str(cmd or "").strip()
    if not raw_cmd:
        return {
            "command": "",
            "command_risk": "safe",
            "is_constitution_or_protected": False,
            "matched_rules": [],
            "target_paths": [],
            "is_mutating": False,
            "reasons": [],
        }

    overall_risk = "safe"
    protected_hit = False
    is_mutating = False
    matched_rules: list[str] = []
    reasons: list[str] = []
    target_paths: list[str] = []

    if _FORK_BOMB_RE.search(raw_cmd):
        overall_risk = "destructive"
        matched_rules.append("fork_bomb")
        reasons.append("Detected shell fork bomb pattern.")

    if _PIPE_TO_SHELL_RE.search(raw_cmd):
        overall_risk = "destructive"
        matched_rules.append("pipe_remote_to_shell")
        reasons.append("Detected remote download piped directly to shell/interpreter.")

    if _SQL_DROP_TRUNCATE_RE.search(raw_cmd):
        overall_risk = "destructive"
        matched_rules.append("sql_drop_or_truncate")
        reasons.append("Detected destructive SQL DROP/TRUNCATE statement.")

    if _SQL_DELETE_RE.search(raw_cmd):
        overall_risk = "destructive"
        matched_rules.append("sql_unqualified_delete")
        reasons.append("Detected SQL DELETE FROM without WHERE clause.")

    for seg in _split_shell_segments(raw_cmd):
        redir_targets = _extract_redirect_targets(seg)
        if redir_targets:
            is_mutating = True
            target_paths.extend(redir_targets)
            for rt in redir_targets:
                if _is_protected_path_token(rt, repo_root=repo_root):
                    protected_hit = True
                    matched_rules.append("protected_path_redirect")
                    reasons.append(f"Refusing shell redirection into protected path {rt!r}.")

        tokens = _strip_env_and_wrappers(_tokenize_segment(seg))
        if not tokens:
            continue
        verb_raw = tokens[0]
        verb = Path(verb_raw).name.lower()
        args = tokens[1:]

        # Inspect nested `sh -c "..."`, `bash -lc "..."`, `sh -ec "..."`, etc. (bounded depth)
        if verb in ("sh", "bash", "zsh", "dash", "ksh"):
            c_payload = _extract_shell_c_payload(args)
            if c_payload is not None:
                if depth < 4:
                    nested = _analyze_command_internal(c_payload, repo_root=repo_root, depth=depth + 1)
                    overall_risk = _max_risk(overall_risk, nested["command_risk"])
                    protected_hit = protected_hit or nested["is_constitution_or_protected"]
                    is_mutating = is_mutating or nested["is_mutating"]
                    matched_rules.extend(nested["matched_rules"])
                    reasons.extend(nested["reasons"])
                    target_paths.extend(nested["target_paths"])
                else:
                    is_mutating = True
                    overall_risk = _max_risk(overall_risk, "destructive")
                    matched_rules.append("shell_nesting_limit")
                    reasons.append("Nested shell -c invocation exceeded inspection depth.")
                continue

        if verb == "find":
            f_risk, f_prot, f_mut = _analyze_find_command(
                args,
                matched_rules=matched_rules,
                reasons=reasons,
                target_paths=target_paths,
                repo_root=repo_root,
                depth=depth,
            )
            overall_risk = _max_risk(overall_risk, f_risk)
            protected_hit = protected_hit or f_prot
            is_mutating = is_mutating or f_mut
            continue

        if verb == "rm":
            is_mutating = True
            r_risk, r_prot = _analyze_rm_command(
                args,
                matched_rules=matched_rules,
                reasons=reasons,
                target_paths=target_paths,
                repo_root=repo_root,
            )
            overall_risk = _max_risk(overall_risk, r_risk)
            protected_hit = protected_hit or r_prot
            continue

        if verb == "git":
            g_risk, g_prot, g_mut = _analyze_git_command(
                args,
                matched_rules=matched_rules,
                reasons=reasons,
                target_paths=target_paths,
                repo_root=repo_root,
            )
            overall_risk = _max_risk(overall_risk, g_risk)
            protected_hit = protected_hit or g_prot
            is_mutating = is_mutating or g_mut
            continue

        if verb == "dd":
            is_mutating = True
            for a in args:
                if a.startswith("of="):
                    dest = a[3:].strip()
                    if dest:
                        target_paths.append(dest)
                    if dest.startswith("/dev/") and dest != "/dev/null":
                        overall_risk = _max_risk(overall_risk, "destructive")
                        matched_rules.append("dd_block_device")
                        reasons.append(f"Destructive dd writing directly to device {dest!r}.")
                    elif _is_protected_path_token(dest, repo_root=repo_root):
                        protected_hit = True
                        matched_rules.append("protected_path_dd")
                        reasons.append(f"Refusing dd writing to protected path {dest!r}.")
                    elif not _is_safe_temp_path(dest):
                        overall_risk = _max_risk(overall_risk, "caution")
            continue

        if verb == "mkfs" or verb.startswith("mkfs.") or verb in ("fdisk", "parted", "wipefs", "diskutil"):
            if verb == "diskutil" and args and args[0].lower() in ("list", "info"):
                continue
            is_mutating = True
            overall_risk = _max_risk(overall_risk, "destructive")
            matched_rules.append("disk_format_command")
            reasons.append(f"Destructive filesystem/disk command {verb!r}.")
            continue

        if verb in ("chmod", "chown", "chgrp"):
            is_mutating = True
            has_recursive = any(
                a == "-R" or a == "--recursive" or (a.startswith("-") and not a.startswith("--") and "R" in a[1:])
                for a in args
            )
            non_flag = [a for a in args if not a.startswith("-")]
            # First positional arg is mode (chmod) or owner (chown)
            path_args = non_flag[1:] if len(non_flag) >= 2 else []
            mode_arg = non_flag[0] if non_flag else ""
            target_paths.extend(path_args)
            for pa in path_args:
                if _is_protected_path_token(pa, repo_root=repo_root):
                    protected_hit = True
                    matched_rules.append("protected_path_perm_change")
                    reasons.append(f"Refusing permission/ownership change on protected path {pa!r}.")
                if has_recursive and (
                    _is_broad_or_root_target(pa)
                    or (verb == "chmod" and mode_arg in ("777", "000", "a+rwx") and pa.startswith("/"))
                ):
                    overall_risk = _max_risk(overall_risk, "destructive")
                    matched_rules.append("recursive_permission_nuke")
                    reasons.append(f"Destructive recursive {verb} {mode_arg} on {pa!r}.")
            continue

        if verb in ("rmdir", "unlink", "shred", "truncate", "mv", "cp", "touch", "mkdir", "tee"):
            is_mutating = True
            path_args = [a for a in args if not a.startswith("-")]
            if verb == "truncate":
                # skip size arg after -s
                filtered: list[str] = []
                skip_next = False
                for a in args:
                    if skip_next:
                        skip_next = False
                        continue
                    if a in ("-s", "--size", "-r", "--reference"):
                        skip_next = True
                        continue
                    if not a.startswith("-"):
                        filtered.append(a)
                path_args = filtered
            if verb in ("mv", "cp") and len(path_args) >= 2:
                # Both source (for mv) and destination (for mv/cp) matter for protected/freeze checks
                check_targets = path_args if verb == "mv" else [path_args[-1]]
            else:
                check_targets = path_args
            target_paths.extend(check_targets)
            for ct in check_targets:
                if _is_protected_path_token(ct, repo_root=repo_root):
                    protected_hit = True
                    matched_rules.append("protected_path_mutate")
                    reasons.append(f"Refusing {verb} on protected path {ct!r}.")
            if verb in ("shred", "truncate") and not all(_is_safe_temp_path(t) for t in check_targets):
                overall_risk = _max_risk(overall_risk, "caution")
            continue

        if verb in ("sed", "perl", "ruby"):
            in_place = any(a == "-i" or a.startswith("-i") or a == "--in-place" for a in args)
            if in_place:
                is_mutating = True
                # Last non-flag argument(s) after expression
                non_flag = [a for a in args if not a.startswith("-")]
                file_args = non_flag[1:] if len(non_flag) >= 2 else []
                target_paths.extend(file_args)
                for fa in file_args:
                    if _is_protected_path_token(fa, repo_root=repo_root):
                        protected_hit = True
                        matched_rules.append("protected_path_inplace_edit")
                        reasons.append(f"Refusing in-place edit of protected path {fa!r}.")
            continue

        if verb in _READONLY_VERBS:
            continue

    dedup_rules = list(dict.fromkeys(matched_rules))
    dedup_reasons = list(dict.fromkeys(reasons))
    dedup_targets = list(dict.fromkeys(t for t in target_paths if t))
    return {
        "command": raw_cmd,
        "command_risk": overall_risk,
        "is_constitution_or_protected": protected_hit,
        "matched_rules": dedup_rules,
        "target_paths": dedup_targets,
        "is_mutating": is_mutating,
        "reasons": dedup_reasons,
    }


def _resolve_repo_push_policy(repo_root: Path) -> str:
    """Resolve effective ``push_policy`` for ``repo_root`` without external side effects."""
    if cns_config is not None:
        try:
            return str(cns_config.resolve_push_policy(repo_root=repo_root))
        except (OSError, ValueError, cns_config.SwarmCNSConfigError):
            return "no_push"
    for rel in ("cns/cns_repo_config.yaml", "eos/cns_repo_config.yaml", "framework/cns_repo_config.yaml", "cns_repo_config.yaml"):
        cand = repo_root / rel
        if cand.is_file() and not cand.is_symlink():
            try:
                for ln in cand.read_text(encoding="utf-8", errors="replace").splitlines():
                    m = re.match(r"^\s*push_policy\s*:\s*['\"]?([A-Za-z0-9_-]+)['\"]?\s*$", ln)
                    if m:
                        return m.group(1).strip().lower()
            except OSError:
                pass
    return "no_push"


def analyze_shell_command(cmd: str) -> dict[str, Any]:
    """Classify a shell command using pure Python without executing anything."""
    res = _analyze_command_internal(cmd, repo_root=None, depth=0)
    res["matched_rules"] = [r for r in res["matched_rules"] if r != "git_push"]
    return res


def check_command_safety(
    repo_root: Path | str,
    cmd: str,
    *,
    explicit_human_approval: bool = False,
    target_paths: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Evaluate a shell command against destructive rules, protected paths, and active freeze."""
    root = _resolve_safe_repo_root(repo_root)
    analysis = _analyze_command_internal(cmd, repo_root=root, depth=0)
    is_git_push = any(
        r in ("git_push", "git_push_force", "git_push_force_main")
        for r in analysis["matched_rules"]
    )
    analysis["matched_rules"] = [r for r in analysis["matched_rules"] if r != "git_push"]
    freeze_state = get_freeze_status(root)
    freeze_active = bool(freeze_state["active"])
    freeze_scope = str(freeze_state["scope_path"] or "")

    combined_targets: list[str] = list(analysis["target_paths"])
    for extra in target_paths or ():
        s = str(extra or "").strip()
        if s and s not in combined_targets:
            combined_targets.append(s)

    protected_hit = bool(analysis["is_constitution_or_protected"])
    for tp in target_paths or ():
        if _is_protected_path_token(str(tp), repo_root=root):
            protected_hit = True
            if "protected_path_target" not in analysis["matched_rules"]:
                analysis["matched_rules"].append("protected_path_target")
            analysis["reasons"].append(f"Refusing target on protected path {tp!r}.")

    inside_freeze_scope = True
    out_of_freeze_paths: list[str] = []
    if freeze_active:
        should_check_freeze = bool(analysis["is_mutating"]) or bool(target_paths)
        if should_check_freeze and combined_targets:
            for tp in combined_targets:
                chk = check_path_against_freeze(root, tp)
                if not chk["inside_freeze_scope"]:
                    inside_freeze_scope = False
                    out_of_freeze_paths.append(tp)
                    if chk["reason"] and chk["reason"] not in analysis["reasons"]:
                        analysis["reasons"].append(chk["reason"])
        elif target_paths:
            # Explicit target_paths provided and empty -> nothing out of scope
            pass

    decision = evaluate_destructive_guard_gate(
        command_risk=analysis["command_risk"],
        inside_freeze_scope=inside_freeze_scope,
        freeze_active=freeze_active,
        explicit_human_approval=bool(explicit_human_approval),
        is_constitution_or_protected=protected_hit,
    )
    allowed = decision in ("allow", "warn")

    warnings: list[str] = []
    eff_push_policy = _resolve_repo_push_policy(root) if is_git_push else None
    if (
        is_git_push
        and not explicit_human_approval
        and eff_push_policy in ("no_push", "push_on_release", "deny", "disabled", "false", "0")
    ):
        adv_msg = (
            f"Advisory: push_policy={eff_push_policy!r} denies autonomous git push; "
            f"confirm explicit approval or release-gate authorization before pushing."
        )
        warnings.append(adv_msg)
        analysis["matched_rules"].append("push_policy_advisory")
        analysis["reasons"].append(adv_msg)

    return {
        "ok": allowed,
        "allowed": allowed,
        "decision": decision,
        "command": analysis["command"],
        "command_risk": analysis["command_risk"],
        "freeze_active": freeze_active,
        "freeze_scope": freeze_scope,
        "inside_freeze_scope": inside_freeze_scope,
        "explicit_human_approval": bool(explicit_human_approval),
        "is_constitution_or_protected": protected_hit,
        "matched_rules": list(dict.fromkeys(analysis["matched_rules"])),
        "target_paths": combined_targets,
        "out_of_freeze_paths": out_of_freeze_paths,
        "reasons": list(dict.fromkeys(analysis["reasons"])),
        "warnings": warnings,
        "push_policy": eff_push_policy,
    }


_MCP_CONFIG_CANDIDATES: tuple[str, ...] = (
    ".mcp.json",
    ".cursor/mcp.json",
    ".vscode/mcp.json",
    ".cline/mcp.json",
)
_MCP_READONLY_ARG_FLAGS: frozenset[str] = frozenset({"--read-only", "--readonly", "-r", "readonly", "ro"})


def _read_repo_readonly_personas(root: Path) -> list[str]:
    cfg: dict[str, Any] = {}
    if cns_config is not None:
        try:
            cfg = cns_config.load_repo_config(repo_root=root) or {}
        except Exception:
            cfg = {}
    personas = cfg.get("personas")
    if not isinstance(personas, Mapping):
        return []
    out: list[str] = []
    for pname, pspec in personas.items():
        if isinstance(pspec, Mapping) and pspec.get("can_edit_code") is False:
            clean = str(pname or "").strip()
            if clean:
                out.append(clean)
    return sorted(out)


def _classify_mcp_server_root_write(
    srv_name: str,
    srv_cfg: Mapping[str, Any],
    repo_root: Path,
) -> str | None:
    """Return ``'filesystem'`` or ``'git'`` if ``srv_cfg`` looks like a root-write MCP server, else ``None``."""
    name_low = str(srv_name or "").strip().lower()
    cmd = str(srv_cfg.get("command") or "").strip()
    raw_args = srv_cfg.get("args")
    args_list = [str(a).strip() for a in raw_args if str(a).strip()] if isinstance(raw_args, (list, tuple)) else []
    tokens = [tok.lower() for tok in [cmd, *args_list] if tok]
    joined = " ".join(tokens)

    if any(flag in tokens for flag in _MCP_READONLY_ARG_FLAGS):
        return None
    if srv_cfg.get("readOnly") is True or srv_cfg.get("read_only") is True:
        return None

    is_fs = (
        "filesystem" in name_low
        or "server-filesystem" in joined
        or "mcp-server-filesystem" in joined
    )
    is_git = (
        name_low == "git"
        or "git" in re.split(r"[^a-z0-9]+", name_low)
        or "server-git" in joined
        or "mcp-server-git" in joined
    )
    if not (is_fs or is_git):
        return None

    # Check if mounted at repo root, workspace root, ancestor, or unrestricted path
    root_str = str(repo_root)
    broad_tokens = {".", "./", "/", "~", "${workspacefolder}", "${workspaceroot}", root_str.lower()}
    if is_git:
        return "git"
    # For filesystem server: check args (skip flags starting with '-' and package/script entrypoints)
    path_args = [
        a for a in args_list
        if not a.startswith("-")
        and "filesystem" not in a.lower()
        and not a.lower().endswith((".js", ".mjs", ".cjs", ".py"))
    ]
    if not path_args:
        return "filesystem"
    for pa in path_args:
        pa_low = pa.lower().rstrip("/") or "/"
        if pa_low in broad_tokens or pa.startswith("../") or pa == "..":
            return "filesystem"
        try:
            p = Path(pa).expanduser()
            if p.is_absolute():
                rp = p.resolve()
                if rp == repo_root or repo_root.is_relative_to(rp):
                    return "filesystem"
        except OSError:
            continue
    return None


def check_mcp_sibling_configs(repo_root: Path | str) -> dict[str, Any]:
    """Audit repo ``.mcp.json`` (and sibling IDE MCP configs) for root-write bypasses.

    Silent (returns zero findings) when no repo MCP config file exists so clean repos
    keep ``eos doctor --strict`` at exit 0. Emits loud warnings when root-write
    ``filesystem`` or ``git`` MCP servers are co-mounted alongside an active ``/freeze``
    or read-only personas (``can_edit_code: false``).
    """
    root = _resolve_safe_repo_root(repo_root)
    freeze_state = get_freeze_status(root)
    freeze_active = bool(freeze_state.get("active"))
    freeze_scope = str(freeze_state.get("scope_path") or "")
    readonly_personas = _read_repo_readonly_personas(root)

    findings: list[dict[str, Any]] = []
    warnings: list[str] = []
    co_mounted_servers: list[dict[str, Any]] = []
    configs_checked: list[str] = []

    for rel_cfg in _MCP_CONFIG_CANDIDATES:
        cfg_path = root / rel_cfg
        if os.path.islink(str(cfg_path)) or cfg_path.is_symlink():
            msg = f"Sibling MCP config `{rel_cfg}` is a symlink (refusing to follow)."
            warnings.append(msg)
            findings.append({
                "code": "DOC-19",
                "category": "mcp_sibling_config_symlink",
                "severity": "warning",
                "path": rel_cfg,
                "summary": msg,
                "recommendation": f"Replace symlinked `{rel_cfg}` with a regular file.",
                "auto_fixable": False,
            })
            continue
        if not cfg_path.is_file():
            continue
        configs_checked.append(rel_cfg)
        try:
            raw_bytes = cfg_path.read_bytes()
        except OSError as exc:
            findings.append({
                "code": "DOC-19",
                "category": "mcp_sibling_config_unreadable",
                "severity": "warning",
                "path": rel_cfg,
                "summary": f"Failed to read `{rel_cfg}`: {exc}",
                "recommendation": f"Check file permissions on `{rel_cfg}`.",
                "auto_fixable": False,
            })
            continue
        if len(raw_bytes) > 256 * 1024:
            continue
        try:
            parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            findings.append({
                "code": "DOC-19",
                "category": "mcp_sibling_config_invalid",
                "severity": "warning",
                "path": rel_cfg,
                "summary": f"Invalid JSON in `{rel_cfg}`: {exc}",
                "recommendation": f"Fix JSON syntax in `{rel_cfg}`.",
                "auto_fixable": False,
            })
            continue
        if not isinstance(parsed, Mapping):
            continue

        servers = parsed.get("mcpServers") if isinstance(parsed.get("mcpServers"), Mapping) else parsed.get("servers")
        if not isinstance(servers, Mapping):
            continue

        flagged_here: list[dict[str, str]] = []
        for srv_name, srv_cfg in servers.items():
            if not isinstance(srv_cfg, Mapping):
                continue
            kind = _classify_mcp_server_root_write(str(srv_name), srv_cfg, root)
            if kind is not None:
                entry = {"config": rel_cfg, "server": str(srv_name), "kind": kind}
                flagged_here.append(entry)
                co_mounted_servers.append(entry)

        if flagged_here and (freeze_active or readonly_personas):
            srv_desc = ", ".join(f"{e['server']} ({e['kind']})" for e in flagged_here)
            guard_ctx: list[str] = []
            if freeze_active:
                guard_ctx.append(f"active /freeze ({freeze_scope or '.'})")
            if readonly_personas:
                guard_ctx.append(f"read-only personas ({', '.join(readonly_personas)})")
            ctx_str = " and ".join(guard_ctx)
            msg = (
                f"Sibling MCP config `{rel_cfg}` co-mounts root-write server(s) [{srv_desc}] "
                f"alongside {ctx_str}, which can bypass EOS edit-scope/persona containment."
            )
            warnings.append(msg)
            findings.append({
                "code": "DOC-19",
                "category": "mcp_sibling_config_bypass",
                "severity": "warning",
                "path": rel_cfg,
                "summary": msg,
                "recommendation": (
                    f"Remove root-write filesystem/git MCP servers from `{rel_cfg}` or restrict them "
                    "to read-only / frozen directories while /freeze or read-only personas are configured."
                ),
                "auto_fixable": False,
                "details": {
                    "servers": flagged_here,
                    "freeze_active": freeze_active,
                    "freeze_scope": freeze_scope,
                    "readonly_personas": readonly_personas,
                },
            })

    return {
        "ok": len(findings) == 0,
        "has_mcp_config": bool(configs_checked),
        "configs_checked": configs_checked,
        "freeze_active": freeze_active,
        "freeze_scope": freeze_scope,
        "readonly_personas": readonly_personas,
        "co_mounted_servers": co_mounted_servers,
        "warnings": warnings,
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# 5. Claim-Scope & Claim-Epoch Git Hook Installer (S1-06)
# ---------------------------------------------------------------------------

CLAIM_HOOK_START = "# >>> cns-claim-edit-hook >>>"
CLAIM_HOOK_END = "# <<< cns-claim-edit-hook <<<"
_VALID_CLAIM_HOOK_MODES: tuple[str, ...] = ("pre-commit", "pre-push", "both")
_CLAIM_SCAN_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".cns-local",
        ".eos-local",
        ".cns-site",
        ".eos-site",
        ".cns-board",
        ".eos-board",
        ".lake",
    }
)


def _normalize_claim_relpath(raw: str) -> str:
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = posixpath.normpath(s) if s else ""
    if s in (".", ""):
        return ""
    if s.startswith("/"):
        s = s.lstrip("/")
    return s.rstrip("/")


def _is_cns_claim_metadata_path(rel_path: str) -> bool:
    norm = _normalize_claim_relpath(rel_path)
    if not norm:
        return True
    wrapped = f"/{norm}"
    return (
        "/_cns/" in wrapped
        or norm.startswith("_cns/")
        or "/_eos/" in wrapped
        or norm.startswith("_eos/")
    )


def _match_claim_glob(path_str: str, pattern: str) -> bool:
    norm_p = _normalize_claim_relpath(path_str)
    norm_pat = _normalize_claim_relpath(pattern)
    if not norm_p or not norm_pat:
        return False
    if norm_p == norm_pat:
        return True
    if not any(ch in norm_pat for ch in ("*", "?", "[")):
        return norm_p.startswith(norm_pat + "/")
    if "**" not in norm_pat:
        return fnmatch.fnmatchcase(norm_p, norm_pat)
    # Translate glob with '**' into anchored regex
    regex_parts: list[str] = ["^"]
    idx = 0
    n = len(norm_pat)
    while idx < n:
        ch = norm_pat[idx]
        if ch == "*":
            if idx + 1 < n and norm_pat[idx + 1] == "*":
                if idx + 2 < n and norm_pat[idx + 2] == "/":
                    regex_parts.append("(?:.*/)?")
                    idx += 3
                    continue
                regex_parts.append(".*")
                idx += 2
                continue
            regex_parts.append("[^/]*")
        elif ch == "?":
            regex_parts.append("[^/]")
        else:
            regex_parts.append(re.escape(ch))
        idx += 1
    regex_parts.append("$")
    return bool(re.match("".join(regex_parts), norm_p))


def _unquote_yaml_scalar(raw: str) -> str:
    s = str(raw or "").strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def _parse_card_frontmatter_pure(text: str) -> dict[str, Any]:
    """Pure-stdlib YAML frontmatter parser for claim_epoch / status / agent / owns_paths."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        return {}
    fm_lines = lines[1:end_idx]
    out: dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        raw_ln = fm_lines[i]
        stripped = raw_ln.strip()
        if not stripped or stripped.startswith("#") or raw_ln.startswith((" ", "\t")):
            i += 1
            continue
        if ":" not in raw_ln:
            i += 1
            continue
        key_part, val_part = raw_ln.split(":", 1)
        key = key_part.strip()
        val = val_part.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            items = [_unquote_yaml_scalar(p) for p in inner.split(",") if _unquote_yaml_scalar(p)] if inner else []
            out[key] = items
            i += 1
            continue
        if val == "" or val.startswith("#"):
            # Possibly block list
            block_items: list[str] = []
            j = i + 1
            while j < len(fm_lines):
                sub = fm_lines[j]
                sub_st = sub.strip()
                if not sub_st or sub_st.startswith("#"):
                    j += 1
                    continue
                if sub.startswith((" ", "\t")) and sub_st.startswith("- "):
                    item_val = _unquote_yaml_scalar(sub_st[2:].strip())
                    if item_val:
                        block_items.append(item_val)
                    j += 1
                    continue
                break
            out[key] = block_items if block_items else ""
            i = j
            continue
        out[key] = _unquote_yaml_scalar(val)
        i += 1
    return out


def _scan_claim_cards_pure(root: Path) -> list[dict[str, Any]]:
    """Walk ``root`` without subprocesses to collect work cards with status/agent/claim_epoch/owns_paths."""
    cards: list[dict[str, Any]] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in _CLAIM_SCAN_SKIP_DIRS)
        cur = Path(dirpath)
        if cur.name != "work" or cur.parent.name not in ("_cns", "_eos"):
            continue
        epic_dir = cur.parent.parent
        epic_name = epic_dir.name
        for fn in sorted(filenames):
            if not fn.endswith(".md"):
                continue
            fp = cur / fn
            if fp.is_symlink():
                continue
            try:
                resolved = fp.resolve()
                if not resolved.is_relative_to(root) or not fp.is_file():
                    continue
                txt = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            fm = _parse_card_frontmatter_pure(txt)
            cid = str(fm.get("id") or fp.stem).strip()
            status = str(fm.get("status") or "").strip().lower()
            agent = str(fm.get("agent") or fm.get("owner") or "").strip()
            raw_ep = fm.get("claim_epoch")
            try:
                claim_epoch = int(str(raw_ep).strip()) if raw_ep not in (None, "") else 0
            except ValueError:
                claim_epoch = 0
            raw_owns = fm.get("owns_paths")
            owns_paths = (
                [_normalize_claim_relpath(x) for x in raw_owns if _normalize_claim_relpath(x)]
                if isinstance(raw_owns, list)
                else []
            )
            try:
                card_rel = fp.relative_to(root).as_posix()
            except ValueError:
                card_rel = fn
            cards.append(
                {
                    "id": cid,
                    "epic": epic_name,
                    "status": status,
                    "agent": agent,
                    "claim_epoch": claim_epoch,
                    "owns_paths": owns_paths,
                    "card_rel": card_rel,
                }
            )
    return cards


def _load_reservations_pure(root: Path) -> dict[str, dict[str, Any]]:
    for bname in (".cns-board", ".eos-board"):
        bdir = root / bname
        if bdir.is_symlink() or not bdir.is_dir():
            continue
        rpath = bdir / "reservations.json"
        if rpath.is_symlink() or not rpath.is_file():
            continue
        try:
            data = json.loads(rpath.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if isinstance(data, Mapping):
            res_map = data.get("reservations") if isinstance(data.get("reservations"), Mapping) else data
            if isinstance(res_map, Mapping):
                return {str(k): dict(v) for k, v in res_map.items() if isinstance(v, Mapping)}
    return {}


def check_staged_claim_scope(
    repo_root: Path | str,
    staged_paths: Sequence[str],
    *,
    agent: str | None = None,
    card_id: str | None = None,
    expected_claim_epoch: int | None = None,
) -> dict[str, Any]:
    """Verify staged/changed paths against active card claims' ``owns_paths`` and ``claim_epoch``.

    Pure-Python (zero ``subprocess`` calls). Used directly by tests/CLI and mirrored
    by the opt-in Git hook installed via ``install_claim_hook()``.
    """
    root = _resolve_safe_repo_root(repo_root)
    norm_staged = [p for p in (_normalize_claim_relpath(x) for x in staged_paths) if p]
    if not norm_staged:
        return {
            "ok": True,
            "reason": "no staged files",
            "active_claims": [],
            "out_of_scope_paths": [],
            "stale_epoch_errors": [],
        }

    all_cards = _scan_claim_cards_pure(root)
    active_claims = [c for c in all_cards if c["status"] == "in_progress"]
    reservations = _load_reservations_pure(root)

    eff_agent = str(agent if agent is not None else (os.environ.get("CNS_AGENT_ID") or os.environ.get("EOS_AGENT_ID") or "")).strip()
    eff_card = str(card_id if card_id is not None else (os.environ.get("CNS_CARD_ID") or os.environ.get("EOS_CARD_ID") or "")).strip()
    eff_epoch = expected_claim_epoch
    if eff_epoch is None:
        raw_env_ep = str(os.environ.get("CNS_CLAIM_EPOCH") or os.environ.get("EOS_CLAIM_EPOCH") or "").strip()
        if raw_env_ep:
            try:
                eff_epoch = int(raw_env_ep)
            except ValueError:
                return {
                    "ok": False,
                    "reason": f"Invalid CNS_CLAIM_EPOCH value {raw_env_ep!r}; expected integer.",
                    "active_claims": active_claims,
                    "out_of_scope_paths": [],
                    "stale_epoch_errors": [f"invalid claim_epoch {raw_env_ep!r}"],
                }

    stale_epoch_errors: list[str] = []
    target_claims: list[dict[str, Any]] = []

    if eff_card:
        matched_cards = [c for c in all_cards if c["id"] == eff_card or f"{c['epic']}/{c['id']}" == eff_card]
        if not matched_cards:
            stale_epoch_errors.append(f"Target card {eff_card!r} not found.")
        else:
            for mc in matched_cards:
                if mc["status"] != "in_progress":
                    stale_epoch_errors.append(
                        f"Card {mc['id']} is not active (status={mc['status']}, claim_epoch={mc['claim_epoch']}, holder={mc['agent'] or 'none'})."
                    )
                if eff_agent and mc["agent"] and mc["agent"] != eff_agent:
                    stale_epoch_errors.append(
                        f"Card {mc['id']} is held by {mc['agent']!r}, not {eff_agent!r} (claim_epoch={mc['claim_epoch']})."
                    )
                if eff_epoch is not None and mc["claim_epoch"] != eff_epoch:
                    stale_epoch_errors.append(
                        f"StaleClaimEpochError on {mc['id']}: expected claim_epoch={eff_epoch}, actual claim_epoch={mc['claim_epoch']} (holder={mc['agent'] or 'none'})."
                    )
                target_claims.append(mc)
    elif eff_agent:
        agent_claims = [c for c in active_claims if c["agent"] == eff_agent]
        if eff_epoch is not None:
            if not agent_claims:
                stale_epoch_errors.append(
                    f"StaleClaimEpochError: agent {eff_agent!r} holds no active claim matching claim_epoch={eff_epoch}."
                )
            else:
                for ac in agent_claims:
                    if ac["claim_epoch"] != eff_epoch:
                        stale_epoch_errors.append(
                            f"StaleClaimEpochError on {ac['id']}: expected claim_epoch={eff_epoch}, actual claim_epoch={ac['claim_epoch']} (holder={ac['agent'] or 'none'})."
                        )
        target_claims = agent_claims
        if not agent_claims and active_claims:
            stale_epoch_errors.append(
                f"Agent {eff_agent!r} holds no active claim while other active claim(s) exist "
                f"(possible displaced/reclaimed claim)."
            )
    else:
        target_claims = active_claims
        if eff_epoch is not None:
            if not active_claims:
                stale_epoch_errors.append(
                    f"StaleClaimEpochError: expected claim_epoch={eff_epoch}, but no active claimed card exists."
                )
            elif all(c["claim_epoch"] != eff_epoch for c in active_claims):
                epochs_str = ", ".join(f"{c['id']}={c['claim_epoch']}" for c in active_claims[:5])
                stale_epoch_errors.append(
                    f"StaleClaimEpochError: expected claim_epoch={eff_epoch}, live claim_epoch(s): {epochs_str}."
                )

    # Check board card reservations for stale epochs
    for rkey, rval in reservations.items():
        if not rkey.startswith("card:"):
            continue
        res_ep = rval.get("claim_epoch")
        if isinstance(res_ep, int) and res_ep > 0:
            sub = rkey[len("card:") :]
            for tc in target_claims:
                if sub == f"{tc['epic']}/{tc['id']}" or sub == tc["id"]:
                    if res_ep != tc["claim_epoch"]:
                        stale_epoch_errors.append(
                            f"StaleClaimEpochError in board reservation for {tc['id']}: reservation claim_epoch={res_ep} != live card claim_epoch={tc['claim_epoch']}."
                        )

    if stale_epoch_errors:
        return {
            "ok": False,
            "reason": stale_epoch_errors[0],
            "active_claims": target_claims,
            "out_of_scope_paths": [],
            "stale_epoch_errors": stale_epoch_errors,
        }

    if not target_claims:
        return {
            "ok": True,
            "reason": "no active claims",
            "active_claims": [],
            "out_of_scope_paths": [],
            "stale_epoch_errors": [],
        }

    # Check non-metadata staged files against target_claims owns_paths
    combined_owns: list[str] = []
    for tc in target_claims:
        for pat in tc["owns_paths"]:
            if pat not in combined_owns:
                combined_owns.append(pat)

    non_meta = [p for p in norm_staged if not _is_cns_claim_metadata_path(p)]
    out_of_scope = [
        p for p in non_meta if not any(_match_claim_glob(p, pat) for pat in combined_owns)
    ]
    if out_of_scope:
        claims_desc = ", ".join(f"{c['id']} (epoch={c['claim_epoch']}, owns={c['owns_paths']})" for c in target_claims[:4])
        reason = (
            f"Staged edit(s) outside active claim owns_paths ({', '.join(out_of_scope[:5])}); "
            f"active claim(s): {claims_desc}. Unstage out-of-scope files or update card owns_paths."
        )
        return {
            "ok": False,
            "reason": reason,
            "active_claims": target_claims,
            "out_of_scope_paths": out_of_scope,
            "stale_epoch_errors": [],
        }

    return {
        "ok": True,
        "reason": "all staged paths within active claim owns_paths and claim_epoch valid",
        "active_claims": target_claims,
        "out_of_scope_paths": [],
        "stale_epoch_errors": [],
    }


def _resolve_git_hooks_dir_pure(root: Path) -> Path:
    dot_git = root / ".git"
    if os.path.islink(str(dot_git)) or dot_git.is_symlink():
        res = dot_git.resolve()
        if not res.is_dir():
            raise GuardStorageError(f"Symlinked .git does not point to a directory: {dot_git}")
        git_dir = res
    elif dot_git.is_dir():
        git_dir = dot_git.resolve()
    elif dot_git.is_file():
        raw_txt = dot_git.read_text(encoding="utf-8", errors="replace").strip()
        if not raw_txt.startswith("gitdir:"):
            raise GuardStorageError(f"Malformed .git pointer file: {dot_git}")
        raw_target = raw_txt.split(":", 1)[1].strip()
        cand = Path(raw_target)
        git_dir = cand.resolve() if cand.is_absolute() else (root / cand).resolve()
        commondir_file = git_dir / "commondir"
        if commondir_file.is_file():
            cd_raw = commondir_file.read_text(encoding="utf-8", errors="replace").strip()
            cd_path = Path(cd_raw)
            git_dir = cd_path.resolve() if cd_path.is_absolute() else (git_dir / cd_path).resolve()
    else:
        raise GuardStorageError(f"Not a Git repository (missing .git): {root}")
    return git_dir / "hooks"


def _build_claim_hook_block(mode: str) -> str:
    py_exe = os.environ.get("PYTHON") or ""
    if not py_exe:
        import sys as _sys

        py_exe = _sys.executable or "/usr/bin/python3"
    q_py = shlex.quote(str(Path(py_exe).resolve()) if py_exe else "/usr/bin/python3")
    hook_mode = "pre-push" if mode == "pre-push" else "pre-commit"
    py_lines = [
        "import fnmatch, json, os, posixpath, re, subprocess, sys",
        "from pathlib import Path",
        "root = Path(os.environ['CNS_REPO_ROOT']).resolve()",
        "mode = os.environ.get('CNS_HOOK_MODE', 'pre-commit')",
        "SKIP = {'.git','.hg','.svn','.venv','venv','node_modules','__pycache__','.pytest_cache','.cns-local','.eos-local','.cns-site','.eos-site','.cns-board','.eos-board','.lake'}",
        "def norm_p(raw):",
        "    s = str(raw or '').strip().replace('\\\\', '/')",
        "    while s.startswith('./'): s = s[2:]",
        "    s = posixpath.normpath(s) if s else ''",
        "    return '' if s in ('.', '') else s.lstrip('/').rstrip('/')",
        "def is_meta(rel):",
        "    n = norm_p(rel)",
        "    w = '/' + n",
        "    return not n or '/_cns/' in w or n.startswith('_cns/') or '/_eos/' in w or n.startswith('_eos/')",
        "def match_glob(p, pat):",
        "    np, npat = norm_p(p), norm_p(pat)",
        "    if not np or not npat: return False",
        "    if np == npat: return True",
        "    if not any(c in npat for c in '*?['): return np.startswith(npat + '/')",
        "    if '**' not in npat: return fnmatch.fnmatchcase(np, npat)",
        "    out, i, n = ['^'], 0, len(npat)",
        "    while i < n:",
        "        c = npat[i]",
        "        if c == '*':",
        "            if i + 1 < n and npat[i+1] == '*':",
        "                if i + 2 < n and npat[i+2] == '/': out.append('(?:.*/)?'); i += 3; continue",
        "                out.append('.*'); i += 2; continue",
        "            out.append('[^/]*')",
        "        elif c == '?': out.append('[^/]')",
        "        else: out.append(re.escape(c))",
        "        i += 1",
        "    return bool(re.match(''.join(out) + '$', np))",
        "def unq(v):",
        "    s = str(v or '').strip()",
        "    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] and s[0] in ('\"', \"'\") else s",
        "def parse_fm(txt):",
        "    lines = txt.splitlines()",
        "    if not lines or lines[0].strip() != '---': return {}",
        "    end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)",
        "    if end is None: return {}",
        "    fm, out, i = lines[1:end], {}, 0",
        "    while i < len(fm):",
        "        ln = fm[i]; st = ln.strip()",
        "        if not st or st.startswith('#') or ln.startswith((' ', '\\t')) or ':' not in ln: i += 1; continue",
        "        k, v = ln.split(':', 1); k, v = k.strip(), v.strip()",
        "        if v.startswith('[') and v.endswith(']'):",
        "            inn = v[1:-1].strip()",
        "            out[k] = [unq(x) for x in inn.split(',') if unq(x)] if inn else []",
        "            i += 1; continue",
        "        if v == '' or v.startswith('#'):",
        "            items, j = [], i + 1",
        "            while j < len(fm):",
        "                sub = fm[j]; sst = sub.strip()",
        "                if not sst or sst.startswith('#'): j += 1; continue",
        "                if sub.startswith((' ', '\\t')) and sst.startswith('- '):",
        "                    iv = unq(sst[2:].strip())",
        "                    if iv: items.append(iv)",
        "                    j += 1; continue",
        "                break",
        "            out[k] = items if items else ''; i = j; continue",
        "        out[k] = unq(v); i += 1",
        "    return out",
        "def git_paths():",
        "    if mode == 'pre-push':",
        "        stdin_lines = [ln.strip() for ln in sys.stdin.read().splitlines() if ln.strip()]",
        "        paths = []",
        "        for ln in stdin_lines:",
        "            parts = ln.split()",
        "            if len(parts) < 4: continue",
        "            _, lsha, _, rsha = parts[:4]",
        "            if re.fullmatch(r'0+', lsha): continue",
        "            if re.fullmatch(r'0+', rsha):",
        "                cmd = ['git', '-C', str(root), 'diff-tree', '--no-commit-id', '--name-only', '-r', '--root', '-z', lsha]",
        "            else:",
        "                cmd = ['git', '-C', str(root), 'diff', '--no-renames', '--name-only', '-z', f'{rsha}..{lsha}']",
        "            p = subprocess.run(cmd, capture_output=True, check=False)",
        "            if p.returncode == 0:",
        "                for ch in p.stdout.split(b'\\x00'):",
        "                    if ch:",
        "                        np = norm_p(ch.decode('utf-8', 'replace'))",
        "                        if np and np not in paths: paths.append(np)",
        "        return paths",
        "    p = subprocess.run(['git', '-C', str(root), '-c', 'core.quotepath=false', 'diff', '--cached', '--name-only', '--diff-filter=ACDMRTUXB', '-z'], capture_output=True, check=False)",
        "    if p.returncode != 0:",
        "        sys.stderr.write('ERROR [cns-claim-hook]: git diff --cached failed\\n')",
        "        sys.exit(1)",
        "    return [norm_p(c.decode('utf-8', 'replace')) for c in p.stdout.split(b'\\x00') if c and norm_p(c.decode('utf-8', 'replace'))]",
        "staged = git_paths()",
        "if not staged: sys.exit(0)",
        "all_cards = []",
        "for dp, dns, fns in os.walk(root, followlinks=False):",
        "    dns[:] = sorted(d for d in dns if d not in SKIP)",
        "    cur = Path(dp)",
        "    if cur.name != 'work' or cur.parent.name not in ('_cns', '_eos'): continue",
        "    ep_name = cur.parent.parent.name",
        "    for fn in sorted(fns):",
        "        if not fn.endswith('.md'): continue",
        "        fp = cur / fn",
        "        if fp.is_symlink(): continue",
        "        try: fm = parse_fm(fp.read_text(encoding='utf-8', errors='replace'))",
        "        except OSError: continue",
        "        raw_ep = fm.get('claim_epoch')",
        "        try: ep_num = int(str(raw_ep).strip()) if raw_ep not in (None, '') else 0",
        "        except ValueError: ep_num = 0",
        "        owns = [norm_p(x) for x in (fm.get('owns_paths') if isinstance(fm.get('owns_paths'), list) else []) if norm_p(x)]",
        "        all_cards.append({'id': str(fm.get('id') or fp.stem).strip(), 'epic': ep_name, 'status': str(fm.get('status') or '').strip().lower(), 'agent': str(fm.get('agent') or fm.get('owner') or '').strip(), 'claim_epoch': ep_num, 'owns_paths': owns, 'card_rel': fp.relative_to(root).as_posix()})",
        "active = [c for c in all_cards if c['status'] == 'in_progress']",
        "eff_agent = str(os.environ.get('CNS_AGENT_ID') or os.environ.get('EOS_AGENT_ID') or '').strip()",
        "eff_card = str(os.environ.get('CNS_CARD_ID') or os.environ.get('EOS_CARD_ID') or '').strip()",
        "raw_env_ep = str(os.environ.get('CNS_CLAIM_EPOCH') or os.environ.get('EOS_CLAIM_EPOCH') or '').strip()",
        "eff_epoch = None",
        "if raw_env_ep:",
        "    try: eff_epoch = int(raw_env_ep)",
        "    except ValueError:",
        "        sys.stderr.write(f'ERROR [cns-claim-hook]: invalid CNS_CLAIM_EPOCH={raw_env_ep!r}\\n'); sys.exit(1)",
        "errs = []",
        "targets = []",
        "if eff_card:",
        "    matched = [c for c in all_cards if c['id'] == eff_card or f\"{c['epic']}/{c['id']}\" == eff_card]",
        "    if not matched: errs.append(f'Target card {eff_card!r} not found.')",
        "    for mc in matched:",
        "        if mc['status'] != 'in_progress': errs.append(f\"Card {mc['id']} is not active (status={mc['status']}, claim_epoch={mc['claim_epoch']}, holder={mc['agent'] or 'none'}).\")",
        "        if eff_agent and mc['agent'] and mc['agent'] != eff_agent: errs.append(f\"Card {mc['id']} is held by {mc['agent']!r}, not {eff_agent!r} (claim_epoch={mc['claim_epoch']}).\")",
        "        if eff_epoch is not None and mc['claim_epoch'] != eff_epoch: errs.append(f\"StaleClaimEpochError on {mc['id']}: expected claim_epoch={eff_epoch}, actual claim_epoch={mc['claim_epoch']} (holder={mc['agent'] or 'none'}).\")",
        "        targets.append(mc)",
        "elif eff_agent:",
        "    ac = [c for c in active if c['agent'] == eff_agent]",
        "    if eff_epoch is not None:",
        "        if not ac: errs.append(f'StaleClaimEpochError: agent {eff_agent!r} holds no active claim matching claim_epoch={eff_epoch}.')",
        "        for c in ac:",
        "            if c['claim_epoch'] != eff_epoch: errs.append(f\"StaleClaimEpochError on {c['id']}: expected claim_epoch={eff_epoch}, actual claim_epoch={c['claim_epoch']} (holder={c['agent'] or 'none'}).\")",
        "    targets = ac",
        "    if not ac and active and eff_epoch is None:",
        "        errs.append(f'Agent {eff_agent!r} holds no active claim while other active claim(s) exist (possible displaced/reclaimed claim).')",
        "else:",
        "    targets = active",
        "    if eff_epoch is not None:",
        "        if not active: errs.append(f'StaleClaimEpochError: expected claim_epoch={eff_epoch}, but no active claimed card exists.')",
        "        elif all(c['claim_epoch'] != eff_epoch for c in active):",
        "            errs.append(f'StaleClaimEpochError: expected claim_epoch={eff_epoch}, live claim_epoch(s): ' + ', '.join(f\"{c['id']}={c['claim_epoch']}\" for c in active[:5]))",
        "for bname in ('.cns-board', '.eos-board'):",
        "    rp = root / bname / 'reservations.json'",
        "    if rp.is_file() and not rp.is_symlink():",
        "        try: rdata = json.loads(rp.read_text(encoding='utf-8', errors='replace'))",
        "        except Exception: rdata = {}",
        "        rmap = rdata.get('reservations') if isinstance(rdata, dict) and isinstance(rdata.get('reservations'), dict) else (rdata if isinstance(rdata, dict) else {})",
        "        for rk, rv in rmap.items():",
        "            if not str(rk).startswith('card:') or not isinstance(rv, dict): continue",
        "            rep = rv.get('claim_epoch')",
        "            if isinstance(rep, int) and rep > 0:",
        "                sub = str(rk)[5:]",
        "                for tc in targets:",
        "                    if sub in (f\"{tc['epic']}/{tc['id']}\", tc['id']) and rep != tc['claim_epoch']:",
        "                        errs.append(f\"StaleClaimEpochError in board reservation for {tc['id']}: reservation claim_epoch={rep} != live card claim_epoch={tc['claim_epoch']}.\")",
        "if errs:",
        "    sys.stderr.write('ERROR [cns-claim-hook]: ' + errs[0] + '\\n')",
        "    sys.exit(1)",
        "if not targets: sys.exit(0)",
        "owns = []",
        "for tc in targets:",
        "    for pat in tc['owns_paths']:",
        "        if pat not in owns: owns.append(pat)",
        "oos = [p for p in staged if not is_meta(p) and not any(match_glob(p, pat) for pat in owns)]",
        "if oos:",
        "    desc = ', '.join(f\"{c['id']}(epoch={c['claim_epoch']})\" for c in targets[:4])",
        "    sys.stderr.write(f\"ERROR [cns-claim-hook]: edit(s) outside active claim owns_paths: {', '.join(oos[:8])}. Active claim(s): {desc}. Unstage out-of-scope files or update card owns_paths.\\n\")",
        "    sys.exit(1)",
    ]
    q_py_script = shlex.quote("\n".join(py_lines))
    lines = [
        CLAIM_HOOK_START,
        f"# Enforces active claim owns_paths and claim_epoch ({hook_mode})",
        f'_cns_hook_mode="{hook_mode}"',
        '_cns_repo_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"',
        '_cns_py=""',
        'if command -v python3 >/dev/null 2>&1; then',
        '  _cns_py="$(command -v python3)"',
        f"elif [ -x {q_py} ]; then",
        f"  _cns_py={q_py}",
        "fi",
        'if [ -z "$_cns_py" ]; then',
        '  echo "ERROR [cns-claim-hook]: python3 not found (failing closed)" >&2',
        "  exit 1",
        "fi",
        f'CNS_HOOK_MODE="$_cns_hook_mode" CNS_REPO_ROOT="$_cns_repo_root" "$_cns_py" -c {q_py_script}',
        "if [ $? -ne 0 ]; then exit 1; fi",
        CLAIM_HOOK_END,
    ]
    return "\n".join(lines)


def _write_hook_0755(hook_path: Path, text: str) -> None:
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    fd, raw_tmp = tempfile.mkstemp(prefix=".cns-hook.", suffix=".tmp", dir=str(hook_path.parent))
    tmp_path = Path(raw_tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        if os.name != "nt":
            os.chmod(tmp_path, 0o755)
        os.replace(tmp_path, hook_path)
        if os.name != "nt":
            os.chmod(hook_path, 0o755)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def install_claim_hook(
    repo_root: Path | str,
    *,
    hook: str = "pre-commit",
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Opt-in installer for SwarmCNS ``pre-commit`` / ``pre-push`` claim-scope & claim-epoch Git hooks.

    Idempotently inserts or updates a delimited pure-Python/POSIX block checking
    staged/pushed files against active claimed cards' ``owns_paths`` and ``claim_epoch``.
    Refuses symlinked hooks and refuses modifying existing unmanaged hooks unless ``force=True``.
    """
    hook_mode = str(hook or "pre-commit").strip().lower()
    if hook_mode not in _VALID_CLAIM_HOOK_MODES:
        raise GuardError(f"Invalid hook {hook!r}; expected one of {', '.join(_VALID_CLAIM_HOOK_MODES)}")

    root = _resolve_safe_repo_root(repo_root)
    hooks_dir = _resolve_git_hooks_dir_pure(root)
    targets = ["pre-commit", "pre-push"] if hook_mode == "both" else [hook_mode]
    installed: list[dict[str, str]] = []

    for target_hook in targets:
        hook_path = hooks_dir / target_hook
        block = _build_claim_hook_block(target_hook)
        if os.path.islink(str(hook_path)) or hook_path.is_symlink():
            raise GuardStorageError(f"Refusing symlinked git hook: {hook_path}")
        if hook_path.exists():
            existing = hook_path.read_text(encoding="utf-8", errors="replace")
            has_start = CLAIM_HOOK_START in existing
            has_end = CLAIM_HOOK_END in existing
            if has_start != has_end:
                raise GuardStorageError(f"Malformed existing cns-claim-edit-hook markers in {hook_path}")
            if has_start and has_end:
                s_idx = existing.index(CLAIM_HOOK_START)
                e_idx = existing.index(CLAIM_HOOK_END) + len(CLAIM_HOOK_END)
                if e_idx < s_idx:
                    raise GuardStorageError(f"Reversed cns-claim-edit-hook markers in {hook_path}")
                updated = existing[:s_idx] + block + existing[e_idx:]
                if not updated.endswith("\n"):
                    updated += "\n"
                action = "unchanged" if updated == existing else "updated"
            else:
                is_cns_managed = ("cns-privacy-hook" in existing) or ("eos-privacy-hook" in existing)
                if existing.strip() and not is_cns_managed and not force:
                    raise GuardBlockedError(
                        f"Existing custom git hook at {hook_path}; pass force=True (--force) to append SwarmCNS claim guard."
                    )
                body = existing
                if not body.lstrip().startswith("#!"):
                    body = "#!/bin/sh\n" + body
                if body and not body.endswith("\n"):
                    body += "\n"
                if body and not body.endswith("\n\n"):
                    body += "\n"
                updated = body + block + "\n"
                action = "appended"
        else:
            updated = "#!/bin/sh\n\n" + block + "\n"
            action = "created"

        if not dry_run and action != "unchanged":
            _write_hook_0755(hook_path, updated)
        installed.append(
            {
                "hook": target_hook,
                "path": str(hook_path),
                "action": f"dry_run:{action}" if dry_run else action,
            }
        )

    return {
        "ok": True,
        "repo_root": str(root),
        "hooks_dir": str(hooks_dir),
        "hook": hook_mode,
        "dry_run": bool(dry_run),
        "force": bool(force),
        "installed": installed,
    }


__all__ = [
    "CLAIM_HOOK_END",
    "CLAIM_HOOK_START",
    "DESTRUCTIVE_GUARD_GATE_DECISIONS",
    "GUARD_FREEZE_REL_PATH",
    "GUARD_LOCK_REL_PATH",
    "GuardBlockedError",
    "GuardError",
    "GuardStorageError",
    "SCHEMA_VERSION",
    "VALID_COMMAND_RISKS",
    "analyze_shell_command",
    "check_command_safety",
    "check_mcp_sibling_configs",
    "check_path_against_freeze",
    "check_staged_claim_scope",
    "evaluate_destructive_guard_gate",
    "freeze_edit_scope",
    "get_freeze_status",
    "install_claim_hook",
    "unfreeze_edit_scope",
]
