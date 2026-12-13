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


__all__ = [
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
    "evaluate_destructive_guard_gate",
    "freeze_edit_scope",
    "get_freeze_status",
    "unfreeze_edit_scope",
]
