"""Pure-stdlib native Git worktree engine, IDE auto-discovery, and merge gate for EOS.

Pure Python 3.10+ stdlib + sibling EOS modules (``_atomic``, ``cns_diff``,
``cns_config``) only. Zero third-party dependencies, zero network imports,
zero ``shell=True``, and zero nested locks.

Capabilities:
1. Pure formalizable release gate ``evaluate_worktree_release_gate()`` (32 states
   -> 6 deterministic decisions).
2. IDE worktree auto-discovery (``git worktree list --porcelain -z``) and
   ``--git-common-dir`` primary checkout resolution handling ``.git`` files vs.
   directories, detached HEAD, active Git ops, and linked-worktree ``_eos/``
   split-brain detection.
3. Sibling worktree spawn, bind, and boundary validation unified with
   ``cns_diff.is_path_inside_worktree_boundary()``.
4. Symlink-safe ``.eos-local/worktree_env_allowlist`` bootstrapping.
5. Squash-merge-safe ``verify_branch_merged()`` supporting both Git >= 2.38
   ``merge-tree --write-tree`` and Git < 2.38 ``cherry`` / ``patch-id``
   equivalence fallbacks without mutating any working tree.
6. Non-destructive ``gc_worktrees()`` defaulting to dry-run and never using
   ``--force``.
7. Pure-stdlib commit signature verification helpers (``verify-commit --raw``)
   failing closed on unsigned/untrusted/bad commits.
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
from collections.abc import Iterator, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json

try:
    import cns_config
    import cns_diff
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config, cns_diff


class WorktreeError(ValueError):
    """Raised when worktree path validation, spawn, bind, or allowlist copy fails."""


WORKTREE_RELEASE_GATE_DECISIONS: tuple[str, ...] = (
    "allow_no_worktree",
    "allow_clean_merged",
    "allow_accepted_override",
    "block_missing_worktree",
    "block_dirty_worktree",
    "block_unmerged_worktree",
)

WORKTREE_COW_SEED_GATE_DECISIONS: tuple[str, ...] = (
    "noop_disabled",
    "deny_untrusted_seed_config",
    "deny_active_git_op",
    "deny_unsafe_seed_path",
    "deny_symlink_escape",
    "deny_secret_or_env_path",
    "allow_cow_cloned",
    "allow_safe_copy_fallback",
    "deny_cow_unsupported_no_fallback",
)

WORKTREE_PROVIDERS: tuple[str, ...] = (
    "antigravity",
    "claude-code",
    "cursor",
    "devin",
    "eos",
    "manual",
)

CLOSED_CARD_STATUSES: frozenset[str] = frozenset({"done", "dropped", "moved"})
DEFAULT_BRANCH_PREFIX: str = "eos"
DEFAULT_MAX_WORKTREES: int = 40
WORKTREE_LINEAGE_FILENAME: str = "worktree_lineage.json"
WORKTREE_LINEAGE_LOCK_FILENAME: str = "worktree_lineage.lock"
PRE_DECISION_REF_PREFIX: str = "refs/eos/pre-decision"
_LINEAGE_INPROC_LOCK_GUARD = threading.Lock()
_LINEAGE_INPROC_LOCKS: dict[str, threading.Lock] = {}
_LINEAGE_HELD_TLS = threading.local()
_GIT_TIMEOUT_SECONDS: float = 15.0
_MAX_PATCH_ID_LOG_COMMITS: int = 200

_FORBIDDEN_ALLOWLIST_PREFIXES: frozenset[str] = frozenset(
    {
        ".git",
        "_cns",
        ".cns-board",
        ".cns-local",
        ".cns-site",
        ".cns-chat",
        "_eos",
        ".eos-board",
        ".eos-local",
        ".eos-site",
        ".eos-chat",
        ".ssh",
        ".aws",
        ".kube",
        ".gnupg",
    }
)
_COW_SECRET_EXACT_NAMES: frozenset[str] = frozenset(
    {
        ".env",
        ".npmrc",
        ".pypirc",
        ".netrc",
        ".htpasswd",
    }
)
_COW_SECRET_SUFFIXES: tuple[str, ...] = (".pem", ".key", ".p12")
_COW_GLOB_CHARS: tuple[str, ...] = ("*", "?", "[", "]")
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_HEX_OID_RE = re.compile(r"^[0-9a-fA-F]{40,64}$")
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_GOOD_GPG_RE = re.compile(r"(?m)^\[GNUPG:\]\s*(?:GOODSIG|VALIDSIG)\b")
_BAD_GPG_RE = re.compile(r"(?m)^\[GNUPG:\]\s*(?:BADSIG|ERRSIG|REVKEYSIG|EXPKEYSIG|EXPSIG|NO_PUBKEY)\b")


def evaluate_worktree_cow_seed_gate(
    cow_opted_in: bool,
    repo_trusted_or_local_seed: bool,
    paths_lexical_safe: bool,
    no_symlink_escape: bool,
    no_secret_or_env_match: bool,
    no_active_git_op: bool,
    cow_copy_succeeded: bool,
    allow_safe_copy_fallback: bool,
) -> dict[str, Any]:
    """Pure 256-state finite gate for worktree copy-on-write seeding (Lean 4 decidable)."""
    if not bool(cow_opted_in):
        return {"decision": "noop_disabled", "allow": False}
    if not bool(repo_trusted_or_local_seed):
        return {"decision": "deny_untrusted_seed_config", "allow": False}
    if not bool(no_active_git_op):
        return {"decision": "deny_active_git_op", "allow": False}
    if not bool(paths_lexical_safe):
        return {"decision": "deny_unsafe_seed_path", "allow": False}
    if not bool(no_symlink_escape):
        return {"decision": "deny_symlink_escape", "allow": False}
    if not bool(no_secret_or_env_match):
        return {"decision": "deny_secret_or_env_path", "allow": False}
    if bool(cow_copy_succeeded):
        return {"decision": "allow_cow_cloned", "allow": True}
    if bool(allow_safe_copy_fallback):
        return {"decision": "allow_safe_copy_fallback", "allow": True}
    return {"decision": "deny_cow_unsupported_no_fallback", "allow": False}


def evaluate_worktree_release_gate(
    worktree_configured: bool,
    worktree_exists: bool,
    is_dirty: bool,
    merge_verified: bool,
    accept_worktree_override: bool,
) -> str:
    """Pure finite release gate for card worktree checks (Lean 4 decidable)."""
    if not bool(worktree_configured):
        return "allow_no_worktree"
    if bool(accept_worktree_override):
        return "allow_accepted_override"
    if not bool(worktree_exists):
        return "block_missing_worktree"
    if bool(is_dirty):
        return "block_dirty_worktree"
    if not bool(merge_verified):
        return "block_unmerged_worktree"
    return "allow_clean_merged"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 32 or (0x7F <= code <= 0x9F):
            return True
    return False


def _realpath_path(path: Path | str) -> Path:
    return Path(os.path.realpath(os.fspath(path)))


def _run_git(
    cwd: Path | str,
    args: list[str],
    *,
    timeout: float = _GIT_TIMEOUT_SECONDS,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute git with list argv only (zero shell=True)."""
    cmd = ["git", "-C", str(cwd), *args]
    try:
        return subprocess.run(
            cmd,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return subprocess.CompletedProcess(cmd, returncode=127, stdout="", stderr=str(exc))


def _coerce_existing_dir(path: Path | str) -> Path:
    raw = str(path or "").strip()
    if not raw or _has_control_chars(raw):
        raise WorktreeError("Repository path must be a non-empty valid path")
    p = Path(raw).expanduser()
    if p.is_file():
        p = p.parent
    if p.exists():
        return _realpath_path(p)
    for anc in p.parents:
        if anc.exists():
            return _realpath_path(anc)
    return _realpath_path(p)


def _resolve_git_rev_parse_path(base: Path, raw_out: str) -> Path | None:
    clean = str(raw_out or "").strip()
    if not clean or _has_control_chars(clean):
        return None
    cand = Path(clean)
    if not cand.is_absolute():
        cand = base / cand
    return _realpath_path(cand)


def resolve_git_dir(path: Path | str) -> Path | None:
    """Resolve the git admin directory for ``path`` (handling ``.git`` file vs. directory)."""
    base = _coerce_existing_dir(path)
    if not base.is_dir():
        return None
    proc = _run_git(base, ["rev-parse", "--git-dir"])
    if proc.returncode != 0:
        return None
    return _resolve_git_rev_parse_path(base, proc.stdout)


def resolve_git_common_dir(path: Path | str) -> Path | None:
    """Resolve the shared ``--git-common-dir`` for ``path``."""
    base = _coerce_existing_dir(path)
    if not base.is_dir():
        return None
    proc = _run_git(base, ["rev-parse", "--git-common-dir"])
    if proc.returncode != 0:
        return None
    return _resolve_git_rev_parse_path(base, proc.stdout)


def resolve_primary_repo_root(path: Path | str) -> Path:
    """Resolve the primary Git checkout root via ``--git-common-dir``."""
    base = _coerce_existing_dir(path)
    if not base.is_dir():
        return base
    proc = _run_git(base, ["rev-parse", "--git-common-dir", "--show-toplevel"])
    if proc.returncode != 0:
        return base
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        return base
    common_dir = _resolve_git_rev_parse_path(base, lines[0])
    top_dir = _resolve_git_rev_parse_path(base, lines[1]) if len(lines) >= 2 else None
    if common_dir is not None and common_dir.name == ".git":
        return _realpath_path(common_dir.parent)
    if top_dir is not None:
        return top_dir
    return base


def get_worktree_settings(repo_root: Path | str) -> dict[str, Any]:
    """Read optional ``worktree:`` configuration from the target repo's ``cns_repo_config.yaml``."""
    primary = resolve_primary_repo_root(repo_root)
    cfg = cns_config.load_repo_config(repo_root=primary)
    raw = cfg.get("worktree") if isinstance(cfg, dict) else None
    return dict(raw) if isinstance(raw, dict) else {}


def classify_worktree_provider(
    worktree_path: Path | str,
    branch: str | None = None,
    *,
    branch_prefix: str = DEFAULT_BRANCH_PREFIX,
) -> str:
    """Heuristically classify worktree provider (informational only; never a security boundary)."""
    norm = str(worktree_path or "").replace("\\", "/").lower()
    br = str(branch or "").strip().lower()
    pfx = (branch_prefix or DEFAULT_BRANCH_PREFIX).strip().lower()
    base_name = Path(norm).name if norm else ""

    if (
        "/.gemini/antigravity/worktrees/" in norm
        or "/antigravity/worktrees/" in norm
        or br.startswith(("antigravity/", "swarm-"))
    ):
        return "antigravity"
    if "/.claude/worktrees/" in norm or "/claude/worktrees/" in norm or br.startswith("claude/"):
        return "claude-code"
    if "/.cursor/worktrees/" in norm or "/cursor/worktrees/" in norm or br.startswith("cursor/"):
        return "cursor"
    if "/.devin/worktrees/" in norm or "/devin/worktrees/" in norm or br.startswith(("devin/", "devin-")):
        return "devin"
    if (pfx and br.startswith(f"{pfx}/")) or br.startswith("eos/") or "-wt-" in base_name:
        return "eos"
    return "manual"


_ACTIVE_GIT_OP_MARKERS: tuple[str, ...] = (
    "rebase-merge",
    "rebase-apply",
    "MERGE_HEAD",
    "REBASE_HEAD",
    "CHERRY_PICK_HEAD",
    "BISECT_LOG",
)


def _fast_resolve_worktree_git_dirs(wt_path: Path) -> tuple[Path | None, Path | None]:
    """Resolve ``(git_dir, common_dir)`` from ``.git`` without spawning git subprocesses when safe."""
    git_entry = wt_path / ".git"
    try:
        if git_entry.is_symlink():
            return (None, None)
        if git_entry.is_dir():
            gdir = _realpath_path(git_entry)
            cfile = gdir / "commondir"
            if cfile.is_file() and not cfile.is_symlink():
                raw_cd = cfile.read_text(encoding="utf-8", errors="replace").strip()
                if raw_cd and not _has_control_chars(raw_cd):
                    cpath = Path(raw_cd)
                    if not cpath.is_absolute():
                        cpath = gdir / cpath
                    return (gdir, _realpath_path(cpath))
            return (gdir, gdir)
        if git_entry.is_file():
            raw = git_entry.read_text(encoding="utf-8", errors="replace")[:4096]
            first_line = raw.splitlines()[0].strip() if raw.splitlines() else ""
            if first_line.lower().startswith("gitdir:"):
                raw_gd = first_line[7:].strip()
                if raw_gd and not _has_control_chars(raw_gd):
                    gd_path = Path(raw_gd)
                    if not gd_path.is_absolute():
                        gd_path = wt_path / gd_path
                    gdir = _realpath_path(gd_path)
                    if gdir.is_dir():
                        cfile = gdir / "commondir"
                        if cfile.is_file() and not cfile.is_symlink():
                            raw_cd = cfile.read_text(encoding="utf-8", errors="replace").strip()
                            if raw_cd and not _has_control_chars(raw_cd):
                                cpath = Path(raw_cd)
                                if not cpath.is_absolute():
                                    cpath = gdir / cpath
                                return (gdir, _realpath_path(cpath))
                        return (gdir, gdir)
    except OSError:
        return (None, None)
    return (None, None)


def _detect_active_git_op_in_dir(git_dir: Path | None) -> str | None:
    if git_dir is None or not git_dir.is_dir():
        return None
    for marker in _ACTIVE_GIT_OP_MARKERS:
        try:
            os.lstat(git_dir / marker)
            return marker
        except OSError:
            continue
    return None


def detect_active_git_op(worktree_path: Path | str) -> str | None:
    """Detect in-progress Git operations (merge, rebase, cherry-pick, bisect) inside ``worktree_path``."""
    wt = _coerce_existing_dir(worktree_path)
    git_dir, _ = _fast_resolve_worktree_git_dirs(wt)
    if git_dir is None:
        git_dir = resolve_git_dir(worktree_path)
    return _detect_active_git_op_in_dir(git_dir)


def check_git_index_lock_preflight(
    repo_root: Path | str,
    *,
    stale_seconds: float = 120.0,
) -> dict[str, Any]:
    """Fast O(1) ``os.lstat`` preflight checking ``.git/index.lock`` (primary & linked worktrees).

    Never spawns subprocesses, never mutates files, and never follows symlinked
    ``.git`` or ``index.lock`` entries.
    """
    stale_threshold = max(0.0, float(stale_seconds))
    raw = str(repo_root or "").strip()
    if not raw or _has_control_chars(raw):
        return {
            "ok": True,
            "present": False,
            "stale": False,
            "is_git": False,
            "lock_path": None,
            "git_dir": None,
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": False,
            "is_regular_file": False,
            "nlink": 0,
            "warning": None,
            "recommendation": None,
        }

    base = Path(raw).expanduser()
    dot_git = base / ".git"
    try:
        dot_st = os.lstat(dot_git)
    except OSError:
        return {
            "ok": True,
            "present": False,
            "stale": False,
            "is_git": False,
            "lock_path": None,
            "git_dir": None,
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": False,
            "is_regular_file": False,
            "nlink": 0,
            "warning": None,
            "recommendation": None,
        }

    if stat.S_ISLNK(dot_st.st_mode):
        return {
            "ok": False,
            "present": False,
            "stale": False,
            "is_git": False,
            "lock_path": None,
            "git_dir": None,
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": True,
            "is_regular_file": False,
            "nlink": int(dot_st.st_nlink),
            "warning": f"Git entry {dot_git} is a symlink (refusing to follow).",
            "recommendation": "Inspect and replace symlinked .git with a real directory or gitdir file.",
        }

    git_dir: Path | None = None
    if stat.S_ISDIR(dot_st.st_mode):
        git_dir = dot_git
    elif stat.S_ISREG(dot_st.st_mode):
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(str(dot_git), flags)
        except OSError:
            fd = -1
        if fd >= 0:
            try:
                raw_bytes = os.read(fd, 4096)
            finally:
                os.close(fd)
            text = raw_bytes.decode("utf-8", errors="replace")
            for ln in text.splitlines():
                if ln.lower().startswith("gitdir:"):
                    raw_gd = ln.split(":", 1)[1].strip()
                    if raw_gd and not _has_control_chars(raw_gd):
                        cand = Path(raw_gd)
                        if not cand.is_absolute():
                            cand = base / cand
                        git_dir = Path(os.path.normpath(str(cand)))
                    break

    if git_dir is None:
        return {
            "ok": True,
            "present": False,
            "stale": False,
            "is_git": False,
            "lock_path": None,
            "git_dir": None,
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": False,
            "is_regular_file": False,
            "nlink": 0,
            "warning": None,
            "recommendation": None,
        }

    try:
        gd_st = os.lstat(git_dir)
    except OSError:
        return {
            "ok": True,
            "present": False,
            "stale": False,
            "is_git": False,
            "lock_path": None,
            "git_dir": str(git_dir),
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": False,
            "is_regular_file": False,
            "nlink": 0,
            "warning": None,
            "recommendation": None,
        }

    if stat.S_ISLNK(gd_st.st_mode):
        return {
            "ok": False,
            "present": False,
            "stale": False,
            "is_git": False,
            "lock_path": None,
            "git_dir": str(git_dir),
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": True,
            "is_regular_file": False,
            "nlink": int(gd_st.st_nlink),
            "warning": f"Git admin directory {git_dir} is a symlink (refusing to follow).",
            "recommendation": "Inspect the linked worktree gitdir pointer and run `git worktree repair` if needed.",
        }

    if not stat.S_ISDIR(gd_st.st_mode):
        return {
            "ok": True,
            "present": False,
            "stale": False,
            "is_git": False,
            "lock_path": None,
            "git_dir": str(git_dir),
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": False,
            "is_regular_file": False,
            "nlink": 0,
            "warning": None,
            "recommendation": None,
        }

    lock_path = git_dir / "index.lock"
    try:
        lock_st = os.lstat(lock_path)
    except OSError:
        return {
            "ok": True,
            "present": False,
            "stale": False,
            "is_git": True,
            "lock_path": str(lock_path),
            "git_dir": str(git_dir),
            "age_seconds": None,
            "stale_seconds": stale_threshold,
            "is_symlink": False,
            "is_regular_file": False,
            "nlink": 0,
            "warning": None,
            "recommendation": None,
        }

    is_symlink = stat.S_ISLNK(lock_st.st_mode)
    is_regular = stat.S_ISREG(lock_st.st_mode)
    nlink = int(lock_st.st_nlink)
    age_seconds = max(0.0, time.time() - (lock_st.st_mtime_ns / 1e9))
    stale = bool(is_regular and not is_symlink and age_seconds >= stale_threshold)

    if is_symlink:
        warning = f"Git index.lock at {lock_path} is a symlink (refusing to follow); inspect manually."
        recommendation = "Inspect and remove the symlinked index.lock manually after verifying no git process is active."
    elif not is_regular:
        warning = f"Non-regular Git index.lock entry detected at {lock_path}; inspect manually."
        recommendation = "Inspect the non-regular index.lock entry manually."
    elif stale:
        warning = (
            f"Stale Git index.lock detected at {lock_path} "
            f"(age {age_seconds:.0f}s >= {stale_threshold:.0f}s). "
            "Verify no git process is running, then run `python3 eos/epic.py doctor --fix-stale-locks`."
        )
        recommendation = "Verify no git writer is running, then run `python3 eos/epic.py doctor --fix-stale-locks`."
    else:
        warning = (
            f"Active or recent Git index.lock detected at {lock_path} "
            f"(age {age_seconds:.1f}s < {stale_threshold:.0f}s). "
            "Wait for the concurrent git command to finish before retrying."
        )
        recommendation = "Wait for the active git operation to complete, or run `python3 eos/epic.py doctor` after 120s."

    return {
        "ok": False,
        "present": True,
        "stale": stale,
        "is_git": True,
        "lock_path": str(lock_path),
        "git_dir": str(git_dir),
        "age_seconds": round(age_seconds, 3),
        "stale_seconds": stale_threshold,
        "is_symlink": is_symlink,
        "is_regular_file": is_regular,
        "nlink": nlink,
        "warning": warning,
        "recommendation": recommendation,
    }


def _is_eos_state_relpath(rel_path: str) -> bool:
    norm = str(rel_path or "").replace("\\", "/").strip()
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.lstrip("/").rstrip("/")
    if not norm:
        return False
    return norm in ("_cns", "_eos") or norm.startswith(("_cns/", "_eos/")) or "/_cns/" in f"/{norm}" or "/_eos/" in f"/{norm}" or norm.endswith(("/_cns", "/_eos"))


def _is_untracked_eos_bytecode(code: str, rel_path: str) -> bool:
    """Return True only for untracked Python bytecode emitted under vendored ``cns/`` or ``eos/`` by running ``epic.py``."""
    if code != "??":
        return False
    norm = str(rel_path or "").replace("\\", "/").strip()
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.lstrip("/")
    if not norm.startswith(("cns/", "eos/")):
        return False
    parts = [p for p in norm.rstrip("/").split("/") if p]
    if "__pycache__" not in parts:
        return False
    if norm.endswith("/"):
        return parts[-1] == "__pycache__"
    return parts[-1].endswith((".pyc", ".pyo"))


def _inspect_porcelain_status(wt_path: Path, *, is_primary: bool) -> tuple[int, list[str]]:
    """Return ``(dirty_file_count, dirty_eos_files)`` using NUL-delimited ``git status``."""
    if not wt_path.is_dir():
        return (0, [])
    proc = _run_git(wt_path, ["status", "--porcelain=v1", "-z", "-uall"])
    if proc.returncode != 0:
        return (0, [])
    tokens = proc.stdout.split("\x00")
    dirty_count = 0
    dirty_eos: list[str] = []
    idx = 0
    n = len(tokens)
    while idx < n:
        entry = tokens[idx]
        idx += 1
        if not entry:
            continue
        if len(entry) < 4:
            continue
        code = entry[:2]
        rel = entry[3:]
        if _is_untracked_eos_bytecode(code, rel):
            continue
        dirty_count += 1
        if not is_primary and _is_eos_state_relpath(rel) and rel not in dirty_eos:
            dirty_eos.append(rel)
        if code[0] in ("R", "C") and idx < n:
            orig_rel = tokens[idx]
            idx += 1
            if not is_primary and orig_rel and _is_eos_state_relpath(orig_rel) and orig_rel not in dirty_eos:
                dirty_eos.append(orig_rel)
    return (dirty_count, dirty_eos)


def resolve_default_target_branch(repo_root: Path | str, preferred: str | None = None) -> str | None:
    """Resolve a valid commit-bearing target branch (explicit, origin/HEAD, main, master, or HEAD)."""
    primary = resolve_primary_repo_root(repo_root)
    if preferred:
        clean_pref = str(preferred).strip()
        if clean_pref and not _has_control_chars(clean_pref) and not clean_pref.startswith("-"):
            check = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{clean_pref}^{{commit}}"])
            if check.returncode == 0:
                return clean_pref
            return None

    sym = _run_git(primary, ["symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"])
    candidates: list[str] = []
    if sym.returncode == 0 and sym.stdout.strip():
        remote_head = sym.stdout.strip()
        if remote_head.startswith("origin/"):
            candidates.append(remote_head[len("origin/") :])
        candidates.append(remote_head)
    candidates.extend(["main", "master", "HEAD"])
    for cand in candidates:
        check = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}"])
        if check.returncode == 0:
            return cand
    return None


def _parse_worktree_porcelain_stanzas(primary: Path) -> list[dict[str, Any]]:
    proc = _run_git(primary, ["worktree", "list", "--porcelain", "-z"])
    if proc.returncode == 0:
        tokens = proc.stdout.split("\x00")
        stanzas: list[list[str]] = []
        cur: list[str] = []
        for tok in tokens:
            if tok == "":
                if cur:
                    stanzas.append(cur)
                    cur = []
            else:
                cur.append(tok)
        if cur:
            stanzas.append(cur)
    else:
        fallback = _run_git(primary, ["worktree", "list", "--porcelain"])
        if fallback.returncode != 0:
            return []
        stanzas = []
        cur = []
        for ln in fallback.stdout.splitlines():
            if not ln.strip():
                if cur:
                    stanzas.append(cur)
                    cur = []
            else:
                cur.append(ln)
        if cur:
            stanzas.append(cur)

    parsed: list[dict[str, Any]] = []
    for idx, lines in enumerate(stanzas):
        rec: dict[str, Any] = {
            "index": idx,
            "raw_path": "",
            "head_sha": None,
            "branch": None,
            "branch_ref": None,
            "detached": False,
            "bare": False,
            "locked": False,
            "lock_reason": None,
            "prunable": False,
            "prunable_reason": None,
        }
        for item in lines:
            if item.startswith("worktree "):
                rec["raw_path"] = item[len("worktree ") :]
            elif item.startswith("HEAD "):
                sha = item[len("HEAD ") :].strip()
                rec["head_sha"] = sha if sha and not set(sha) == {"0"} else None
            elif item.startswith("branch "):
                ref = item[len("branch ") :].strip()
                rec["branch_ref"] = ref
                rec["branch"] = ref[len("refs/heads/") :] if ref.startswith("refs/heads/") else ref
            elif item == "detached":
                rec["detached"] = True
            elif item == "bare":
                rec["bare"] = True
            elif item == "locked" or item.startswith("locked "):
                rec["locked"] = True
                reason = item[len("locked") :].strip()
                rec["lock_reason"] = reason or None
            elif item == "prunable" or item.startswith("prunable "):
                rec["prunable"] = True
                reason = item[len("prunable") :].strip()
                rec["prunable_reason"] = reason or None
        if rec["raw_path"]:
            parsed.append(rec)
    return parsed


def _resolve_safe_worktree_local_dir(primary: Path) -> Path:
    for cand_name in (".cns-local", ".eos-local"):
        cand = primary / cand_name
        if cand.is_symlink():
            raise WorktreeError(f"Refusing symlinked {cand_name} directory: {cand}")
    local_dir = cns_config.resolve_repo_state_dir(primary, ".cns-local", ".eos-local")
    if local_dir.exists() and not _realpath_path(local_dir).is_relative_to(primary):
        raise WorktreeError(f"{local_dir.name} escapes repository root: {local_dir}")
    return local_dir


def worktree_lineage_path(repo_root: Path | str) -> Path:
    """Return the symlink-checked path to ``.cns-local/worktree_lineage.json`` (or ``.eos-local/...``)."""
    primary = resolve_primary_repo_root(repo_root)
    cns_local = _resolve_safe_worktree_local_dir(primary)
    lineage_file = cns_local / WORKTREE_LINEAGE_FILENAME
    if lineage_file.is_symlink():
        raise WorktreeError(f"Refusing symlinked worktree_lineage.json: {lineage_file}")
    if lineage_file.exists() and not _realpath_path(lineage_file).is_relative_to(primary):
        raise WorktreeError(f"worktree_lineage.json escapes repository root: {lineage_file}")
    return lineage_file


def worktree_lineage_lock_path(repo_root: Path | str) -> Path:
    """Return the symlink-checked path to ``.cns-local/worktree_lineage.lock`` (or ``.eos-local/...``)."""
    primary = resolve_primary_repo_root(repo_root)
    cns_local = _resolve_safe_worktree_local_dir(primary)
    lock_file = cns_local / WORKTREE_LINEAGE_LOCK_FILENAME
    if lock_file.is_symlink():
        raise WorktreeError(f"Refusing symlinked worktree_lineage.lock: {lock_file}")
    if lock_file.exists() and not _realpath_path(lock_file).is_relative_to(primary):
        raise WorktreeError(f"worktree_lineage.lock escapes repository root: {lock_file}")
    return lock_file


def _lineage_inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _LINEAGE_INPROC_LOCK_GUARD:
        lk = _LINEAGE_INPROC_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _LINEAGE_INPROC_LOCKS[key] = lk
        return lk


@contextlib.contextmanager
def worktree_lineage_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/worktree_lineage.lock`` (never nest with other EOS locks)."""
    primary = resolve_primary_repo_root(repo_root)
    lock_path = worktree_lineage_lock_path(primary)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    held: list[str] = getattr(_LINEAGE_HELD_TLS, "locks", None)
    if held is None:
        held = []
        _LINEAGE_HELD_TLS.locks = held
    if "worktree_lineage_lock" in held:
        yield lock_path
        return

    inproc = _lineage_inproc_lock_for(lock_path)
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
            held.append("worktree_lineage_lock")
            try:
                yield lock_path
            finally:
                if "worktree_lineage_lock" in held:
                    held.remove("worktree_lineage_lock")
                if _fcntl is not None:
                    try:
                        _fcntl.flock(fd, _fcntl.LOCK_UN)
                    except OSError:
                        pass
        finally:
            os.close(fd)


def load_worktree_lineage(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.eos-local/worktree_lineage.json`` safely with ``O_NOFOLLOW``."""
    path = worktree_lineage_path(repo_root)
    if not path.exists():
        return {"version": 1, "worktrees": {}}
    if not path.is_file():
        raise WorktreeError(f"worktree_lineage.json is not a regular file: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise WorktreeError(f"Failed to open {path}: {exc}") from exc
    with os.fdopen(fd, "r", encoding="utf-8") as fh:
        raw = fh.read()
    if not raw.strip():
        return {"version": 1, "worktrees": {}}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise WorktreeError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise WorktreeError(f"worktree_lineage.json must be a JSON object, got {type(loaded).__name__}")
    worktrees = loaded.get("worktrees")
    if worktrees is None:
        worktrees = {}
    elif not isinstance(worktrees, dict):
        raise WorktreeError("worktree_lineage.json 'worktrees' field must be a JSON object")
    clean_worktrees: dict[str, dict[str, Any]] = {}
    for k, v in worktrees.items():
        if isinstance(k, str) and isinstance(v, dict):
            clean_worktrees[k] = dict(v)
    return {"version": int(loaded.get("version") or 1), "worktrees": clean_worktrees}


def _resolve_parent_branch_for_base(
    primary: Path,
    base_ref: str,
    *,
    explicit_parent_branch: str | None = None,
) -> str | None:
    if explicit_parent_branch is not None:
        clean_pb = str(explicit_parent_branch).strip()
        if clean_pb:
            if _has_control_chars(clean_pb):
                raise WorktreeError(f"Invalid parent_branch {explicit_parent_branch!r}")
            return clean_pb
    clean_ref = str(base_ref or "HEAD").strip()
    if clean_ref and clean_ref != "HEAD" and not _HEX_OID_RE.match(clean_ref):
        ab = _run_git(primary, ["rev-parse", "--abbrev-ref", clean_ref])
        if ab.returncode == 0 and ab.stdout.strip() and ab.stdout.strip() != "HEAD":
            return ab.stdout.strip()
    sym = _run_git(primary, ["symbolic-ref", "--quiet", "--short", "HEAD"])
    if sym.returncode == 0 and sym.stdout.strip():
        return sym.stdout.strip()
    return resolve_default_target_branch(primary)


def record_worktree_lineage(
    repo_root: Path | str,
    worktree_path: Path | str,
    *,
    base_commit: str | None = None,
    parent_branch: str | None = None,
    card_uid: str | None = None,
) -> dict[str, Any]:
    """Atomically record ``forked_from`` lineage metadata into ``.eos-local/worktree_lineage.json`` (0o600)."""
    primary = resolve_primary_repo_root(repo_root)
    wt_resolved = validate_worktree_path(primary, worktree_path)

    eff_parent = _resolve_parent_branch_for_base(
        primary,
        "HEAD",
        explicit_parent_branch=parent_branch,
    )

    eff_base: str | None = None
    if base_commit is not None and str(base_commit).strip():
        clean_base = str(base_commit).strip()
        if _has_control_chars(clean_base) or clean_base.startswith("-"):
            raise WorktreeError(f"Invalid base_commit {base_commit!r}")
        chk = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{clean_base}^{{commit}}"])
        eff_base = chk.stdout.strip() if (chk.returncode == 0 and chk.stdout.strip()) else clean_base
    elif wt_resolved.is_dir():
        head_proc = _run_git(wt_resolved, ["rev-parse", "--verify", "--quiet", "HEAD^{commit}"])
        head_sha = head_proc.stdout.strip() if head_proc.returncode == 0 else ""
        if head_sha and eff_parent:
            mb_proc = _run_git(primary, ["merge-base", eff_parent, head_sha])
            if mb_proc.returncode == 0 and mb_proc.stdout.strip():
                eff_base = mb_proc.stdout.strip()
        if not eff_base and head_sha:
            eff_base = head_sha

    clean_uid: str | None = None
    if card_uid is not None and str(card_uid).strip():
        clean_uid = str(card_uid).strip()
        if _has_control_chars(clean_uid):
            raise WorktreeError(f"Invalid card_uid {card_uid!r}")

    with worktree_lineage_lock(primary):
        data = load_worktree_lineage(primary)
        wt_key = str(wt_resolved)
        data["worktrees"][wt_key] = {
            "worktree": wt_key,
            "base_commit": eff_base,
            "parent_branch": eff_parent,
            "card_uid": clean_uid,
            "recorded_at": _utc_iso(),
        }
        atomic_write_json(worktree_lineage_path(primary), data, mode=0o600)
    return {
        "base_commit": eff_base,
        "parent_branch": eff_parent,
        "card_uid": clean_uid,
    }


def _validate_decision_ref_id(decision_id: str) -> str:
    clean = str(decision_id or "").strip()
    if (
        not clean
        or _has_control_chars(clean)
        or "/" in clean
        or "\\" in clean
        or ".." in clean
        or clean.startswith("-")
        or clean.startswith(".")
        or clean.endswith(".")
        or not _SAFE_TOKEN_RE.fullmatch(clean)
    ):
        raise WorktreeError(f"Invalid decision_id {decision_id!r} for pre-decision ref")
    return clean


def pre_decision_ref_name(decision_id: str) -> str:
    """Return canonical Git ref ``refs/eos/pre-decision/<DEC-ID>``."""
    return f"{PRE_DECISION_REF_PREFIX}/{_validate_decision_ref_id(decision_id)}"


def resolve_pre_decision_ref(repo_root: Path | str, decision_id: str) -> str | None:
    """Return the commit SHA pointed to by ``refs/eos/pre-decision/<DEC-ID>``, or None."""
    primary = resolve_primary_repo_root(repo_root)
    ref_name = pre_decision_ref_name(decision_id)
    proc = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{ref_name}^{{commit}}"])
    if proc.returncode != 0:
        return None
    sha = proc.stdout.strip()
    return sha or None


def stamp_pre_decision_ref(
    repo_root: Path | str,
    decision_id: str,
    *,
    target_sha: str = "HEAD",
) -> dict[str, Any]:
    """Atomically stamp ``refs/eos/pre-decision/<DEC-ID>`` under ``worktree_lineage_lock``."""
    primary = resolve_primary_repo_root(repo_root)
    clean_dec = _validate_decision_ref_id(decision_id)
    ref_name = pre_decision_ref_name(clean_dec)
    clean_target = str(target_sha or "HEAD").strip()
    if not clean_target or _has_control_chars(clean_target) or clean_target.startswith("-"):
        raise WorktreeError(f"Invalid target_sha {target_sha!r}")

    if resolve_git_common_dir(primary) is None:
        return {"ok": False, "decision_id": clean_dec, "ref": ref_name, "sha": None, "reason": "not_a_git_repo"}

    with worktree_lineage_lock(primary):
        rev = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{clean_target}^{{commit}}"])
        if rev.returncode != 0 or not rev.stdout.strip():
            return {
                "ok": False,
                "decision_id": clean_dec,
                "ref": ref_name,
                "sha": None,
                "reason": "unresolvable_target_commit",
            }
        sha = rev.stdout.strip()
        upd = _run_git(primary, ["update-ref", ref_name, sha])
        if upd.returncode != 0:
            err = (upd.stderr or upd.stdout or "git update-ref failed").strip()
            return {
                "ok": False,
                "decision_id": clean_dec,
                "ref": ref_name,
                "sha": None,
                "reason": err,
            }
    return {
        "ok": True,
        "decision_id": clean_dec,
        "ref": ref_name,
        "sha": sha,
    }


def get_worktree_lineage(repo_root: Path | str, worktree_path: Path | str) -> dict[str, Any] | None:
    """Return recorded ``forked_from`` metadata for ``worktree_path``, or None if absent."""
    primary = resolve_primary_repo_root(repo_root)
    wt_resolved = _realpath_path(worktree_path)
    data = load_worktree_lineage(primary)
    rec = data["worktrees"].get(str(wt_resolved))
    if not isinstance(rec, dict):
        return None
    return {
        "base_commit": rec.get("base_commit"),
        "parent_branch": rec.get("parent_branch"),
        "card_uid": rec.get("card_uid"),
    }


def _safe_load_lineage_map(primary: Path) -> dict[str, dict[str, Any]]:
    try:
        return load_worktree_lineage(primary).get("worktrees", {})
    except WorktreeError:
        return {}


def discover_worktrees(
    repo_root: Path | str,
    *,
    target_branch: str | None = None,
) -> list[dict[str, Any]]:
    """Discover all registered worktrees sharing ``--git-common-dir`` with ``repo_root``."""
    primary = resolve_primary_repo_root(repo_root)
    primary_common = resolve_git_common_dir(primary)
    if primary_common is None:
        return []

    stanzas = _parse_worktree_porcelain_stanzas(primary)
    eff_target = resolve_default_target_branch(primary, target_branch)
    eff_target_sha = ""
    if eff_target:
        tsha_proc = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{eff_target}^{{commit}}"])
        if tsha_proc.returncode == 0:
            eff_target_sha = tsha_proc.stdout.strip()
    cfg = get_worktree_settings(primary)
    branch_prefix = str(cfg.get("branch_prefix") or DEFAULT_BRANCH_PREFIX).strip() or DEFAULT_BRANCH_PREFIX
    lineage_map = _safe_load_lineage_map(primary)

    results: list[dict[str, Any]] = []
    for rec in stanzas:
        raw_path = str(rec["raw_path"])
        if _has_control_chars(raw_path):
            continue
        wt_path = _realpath_path(raw_path)
        exists = wt_path.is_dir()
        git_entry = wt_path / ".git"
        if git_entry.is_file():
            git_entry_type = "file"
        elif git_entry.is_dir():
            git_entry_type = "dir"
        else:
            git_entry_type = "missing"

        is_primary = bool(rec["index"] == 0 and not rec["bare"]) or (wt_path == primary and git_entry_type == "dir")
        is_linked = bool(not is_primary and not rec["bare"])

        shares_common = False
        active_op: str | None = None
        if exists and not rec["bare"]:
            fast_git_dir, fast_common_dir = _fast_resolve_worktree_git_dirs(wt_path)
            if fast_common_dir is not None:
                shares_common = fast_common_dir == primary_common
            else:
                wt_common = resolve_git_common_dir(wt_path)
                shares_common = wt_common is not None and wt_common == primary_common
            if fast_git_dir is not None:
                active_op = _detect_active_git_op_in_dir(fast_git_dir)
            else:
                active_op = detect_active_git_op(wt_path)
        dirty_count, dirty_eos_files = (
            _inspect_porcelain_status(wt_path, is_primary=is_primary)
            if exists and not rec["bare"]
            else (0, [])
        )

        ahead_commits = 0
        head_sha = rec["head_sha"]
        if eff_target and head_sha and not rec["bare"]:
            if eff_target_sha and head_sha == eff_target_sha:
                ahead_commits = 0
            else:
                cnt_proc = _run_git(primary, ["rev-list", "--count", f"{eff_target}..{head_sha}"])
                if cnt_proc.returncode == 0:
                    try:
                        ahead_commits = max(0, int(cnt_proc.stdout.strip() or "0"))
                    except ValueError:
                        ahead_commits = 0

        provider = classify_worktree_provider(wt_path, rec["branch"], branch_prefix=branch_prefix)
        forked_from: dict[str, Any] | None = None
        lin_rec = lineage_map.get(str(wt_path))
        if isinstance(lin_rec, dict):
            forked_from = {
                "base_commit": lin_rec.get("base_commit"),
                "parent_branch": lin_rec.get("parent_branch"),
                "card_uid": lin_rec.get("card_uid"),
            }
        elif is_linked and eff_target and head_sha:
            if eff_target_sha and head_sha == eff_target_sha:
                forked_from = {
                    "base_commit": eff_target_sha,
                    "parent_branch": eff_target,
                    "card_uid": None,
                }
            else:
                mb_proc = _run_git(primary, ["merge-base", eff_target, head_sha])
                if mb_proc.returncode == 0 and mb_proc.stdout.strip():
                    forked_from = {
                        "base_commit": mb_proc.stdout.strip(),
                        "parent_branch": eff_target,
                        "card_uid": None,
                    }
        results.append(
            {
                "path": str(wt_path),
                "raw_path": raw_path,
                "exists": exists,
                "is_primary": is_primary,
                "is_linked": is_linked,
                "git_entry_type": git_entry_type,
                "shares_common_dir": shares_common,
                "head_sha": head_sha,
                "branch": rec["branch"],
                "branch_ref": rec["branch_ref"],
                "detached": bool(rec["detached"]),
                "bare": bool(rec["bare"]),
                "locked": bool(rec["locked"]),
                "lock_reason": rec["lock_reason"],
                "prunable": bool(rec["prunable"]),
                "prunable_reason": rec["prunable_reason"],
                "provider": provider,
                "active_git_op": active_op,
                "in_progress_git_op": active_op is not None,
                "dirty_files": dirty_count,
                "is_dirty": bool(dirty_count > 0 or active_op is not None),
                "ahead_commits": ahead_commits,
                "target_branch": eff_target,
                "split_brain_eos_diff": bool(is_linked and len(dirty_eos_files) > 0),
                "dirty_eos_files": dirty_eos_files,
                "forked_from": forked_from,
            }
        )
    return results


def _reject_unsafe_raw_worktree_input(raw_path: Path | str, *, label: str = "worktree path") -> str:
    if raw_path is None:
        raise WorktreeError(f"{label} must not be None")
    raw = str(raw_path).strip()
    if not raw:
        raise WorktreeError(f"{label} must not be empty")
    if _has_control_chars(raw):
        raise WorktreeError(f"{label} contains forbidden control characters")
    if raw.startswith("~"):
        raise WorktreeError(f"{label} must not use '~' home expansion: {raw!r}")
    parts = [p for p in re.split(r"[/\\]+", raw) if p]
    if ".." in parts or ".." in Path(raw).parts:
        raise WorktreeError(f"{label} must not contain '..' traversal: {raw!r}")
    return raw


def validate_worktree_path(repo_root: Path | str, candidate_path: Path | str) -> Path:
    """Validate ``candidate_path`` via ``cns_diff.is_path_inside_worktree_boundary()`` and ``--git-common-dir``."""
    raw = _reject_unsafe_raw_worktree_input(candidate_path, label="worktree path")
    primary = resolve_primary_repo_root(repo_root)
    primary_common = resolve_git_common_dir(primary)
    if primary_common is None:
        raise WorktreeError(f"Repository {primary} has no valid git common dir")

    cand_obj = Path(raw)
    if not cand_obj.is_absolute():
        cand_obj = primary / cand_obj
    resolved_cand = _realpath_path(cand_obj)

    if not cns_diff.is_path_inside_worktree_boundary(primary, resolved_cand):
        raise WorktreeError(f"Worktree path {raw!r} is outside registered worktree boundary for {primary}")

    if resolved_cand.exists():
        cand_common = resolve_git_common_dir(resolved_cand)
        if cand_common is None or cand_common != primary_common:
            raise WorktreeError(
                f"Worktree path {raw!r} does not share --git-common-dir with primary checkout {primary}"
            )
    return resolved_cand


def detect_current_linked_worktree(
    cwd: Path | str,
    primary_root: Path | str | None = None,
) -> dict[str, Any] | None:
    """Auto-detect if ``cwd`` sits inside a registered linked worktree (for IDE auto-bind)."""
    cwd_path = _coerce_existing_dir(cwd)
    if not cwd_path.is_dir():
        return None
    primary = resolve_primary_repo_root(primary_root if primary_root is not None else cwd_path)
    primary_common = resolve_git_common_dir(primary)
    cwd_common = resolve_git_common_dir(cwd_path)
    if primary_common is None or cwd_common is None or cwd_common != primary_common:
        return None

    for wt in discover_worktrees(primary):
        if not wt["is_linked"] or not wt["exists"]:
            continue
        wt_root = Path(wt["path"])
        if cwd_path == wt_root or cwd_path.is_relative_to(wt_root):
            return wt
    return None


def _validate_git_branch_name(branch: str) -> str:
    clean = str(branch or "").strip()
    if (
        not clean
        or _has_control_chars(clean)
        or any(ch.isspace() for ch in clean)
        or clean.startswith(("/", "-"))
        or clean.endswith(("/", "."))
        or clean.endswith(".lock")
        or ".." in clean
        or "//" in clean
        or "@{" in clean
        or any(ch in clean for ch in ("~", "^", ":", "?", "*", "[", "\\"))
    ):
        raise WorktreeError(f"Invalid git branch name {branch!r}")
    return clean


def _validate_safe_id_token(value: str, label: str) -> str:
    clean = str(value or "").strip()
    if not clean or _has_control_chars(clean) or "/" in clean or "\\" in clean or ".." in clean:
        raise WorktreeError(f"Invalid {label} {value!r}")
    if not _SAFE_TOKEN_RE.match(clean):
        raise WorktreeError(f"Invalid {label} {value!r}: allowed characters [A-Za-z0-9._-]")
    return clean


def _is_secret_or_env_relpath(rel_path: str, *, include_env_variants: bool = True) -> bool:
    """Return True if any path segment matches secret, credential, key, or internal CNS/Git dirs."""
    norm = str(rel_path or "").strip().replace("\\", "/")
    if not norm:
        return False
    parts = [p.lower() for p in norm.split("/") if p]
    for seg in parts:
        if seg in _FORBIDDEN_ALLOWLIST_PREFIXES or seg in _COW_SECRET_EXACT_NAMES:
            if not include_env_variants and seg == ".env":
                continue
            return True
        if include_env_variants and seg.startswith(".env."):
            return True
        if seg.endswith(_COW_SECRET_SUFFIXES):
            return True
    return False


def _validate_allowlist_entry(raw_entry: str) -> str:
    if _has_control_chars(raw_entry):
        raise WorktreeError(f"Allowlist entry contains control characters: {raw_entry!r}")
    norm = raw_entry.strip().replace("\\", "/")
    if not norm:
        raise WorktreeError("Allowlist entry must not be empty")
    if norm.startswith("/") or norm.startswith("~") or _WINDOWS_DRIVE_RE.match(norm):
        raise WorktreeError(f"Allowlist entry must be repo-relative (got {raw_entry!r})")
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.rstrip("/")
    if not norm or norm == ".":
        raise WorktreeError(f"Allowlist entry must name a concrete subpath (got {raw_entry!r})")
    parts = [p for p in norm.split("/") if p]
    if not parts or any(p in ("..", ".") for p in parts):
        raise WorktreeError(f"Allowlist entry contains forbidden path traversal: {raw_entry!r}")
    if any(p.lower() in _FORBIDDEN_ALLOWLIST_PREFIXES for p in parts) or _is_secret_or_env_relpath(
        norm, include_env_variants=False
    ):
        raise WorktreeError(f"Allowlist entry targets forbidden CNS/Git/secret path: {raw_entry!r}")
    return "/".join(parts)


def _assert_no_symlinks_under(root: Path, rel_parts: list[str], *, label: str) -> Path:
    resolved_root = _realpath_path(root)
    cur = root
    for part in rel_parts:
        cur = cur / part
        if cur.is_symlink():
            raise WorktreeError(f"Refusing symlink component in {label}: {cur}")
    if cur.exists():
        resolved_cur = _realpath_path(cur)
        if not resolved_cur.is_relative_to(resolved_root):
            raise WorktreeError(f"Path {cur} escapes root {resolved_root}")
        if resolved_cur.is_dir():
            for dirpath, dirnames, filenames in os.walk(resolved_cur, followlinks=False):
                dp = Path(dirpath)
                if dp.is_symlink():
                    raise WorktreeError(f"Refusing symlink directory in {label}: {dp}")
                for dname in dirnames:
                    dpath = dp / dname
                    if dpath.is_symlink():
                        raise WorktreeError(f"Refusing symlink directory in {label}: {dpath}")
                for fname in filenames:
                    fpath = dp / fname
                    if fpath.is_symlink():
                        raise WorktreeError(f"Refusing symlink file in {label}: {fpath}")
                    if not _realpath_path(fpath).is_relative_to(resolved_root):
                        raise WorktreeError(f"File {fpath} escapes root {resolved_root}")
    return cur


def sync_worktree_env_allowlist(
    primary_root: Path | str,
    worktree_path: Path | str,
) -> dict[str, Any]:
    """Safely copy allowlisted non-secret local env paths from ``primary_root`` to ``worktree_path``.

    Reads ``<primary_root>/.eos-local/worktree_env_allowlist`` strictly from the
    primary checkout, rejects symlinks on any path component, rejects traversal /
    absolute paths / ``.git`` / ``_eos`` / ``.eos-board`` / ``.eos-local``,
    and copies regular files/directories without overwriting existing targets.
    """
    primary = resolve_primary_repo_root(primary_root)
    wt_resolved = validate_worktree_path(primary, worktree_path)
    if not wt_resolved.is_dir():
        raise WorktreeError(f"Target worktree directory does not exist: {wt_resolved}")

    cns_local = _resolve_safe_worktree_local_dir(primary)
    allowlist_file = cns_local / "worktree_env_allowlist"
    if allowlist_file.is_symlink():
        raise WorktreeError(f"Refusing symlinked worktree_env_allowlist: {allowlist_file}")
    if not allowlist_file.exists():
        return {"present": False, "copied": [], "skipped": []}
    if not allowlist_file.is_file():
        raise WorktreeError(f"worktree_env_allowlist is not a regular file: {allowlist_file}")
    if not _realpath_path(allowlist_file).is_relative_to(_realpath_path(cns_local)):
        raise WorktreeError(f"worktree_env_allowlist resolves outside {cns_local.name}: {allowlist_file}")

    raw_text = allowlist_file.read_text(encoding="utf-8")
    validated_entries: list[tuple[str, Path, Path]] = []
    seen: set[str] = set()
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        rel = _validate_allowlist_entry(stripped)
        if rel in seen:
            continue
        seen.add(rel)
        parts = rel.split("/")
        src = _assert_no_symlinks_under(primary, parts, label=f"allowlist source {rel!r}")
        dst = _assert_no_symlinks_under(wt_resolved, parts, label=f"allowlist destination {rel!r}")
        validated_entries.append((rel, src, dst))

    copied: list[str] = []
    skipped: list[dict[str, str]] = []
    for rel, src, dst in validated_entries:
        if not src.exists():
            skipped.append({"entry": rel, "reason": "missing"})
            continue
        if src.is_file():
            if dst.exists() or dst.is_symlink():
                skipped.append({"entry": rel, "reason": "exists"})
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst, follow_symlinks=False)
            copied.append(rel)
        elif src.is_dir():
            copied_any = False
            skipped_any = False
            for dirpath, dirnames, filenames in os.walk(src, followlinks=False):
                dp = Path(dirpath)
                dirnames[:] = [
                    d
                    for d in dirnames
                    if not (dp / d).is_symlink()
                    and not _is_secret_or_env_relpath(
                        (dp / d).relative_to(primary).as_posix(),
                        include_env_variants=True,
                    )
                ]
                rel_sub = dp.relative_to(src)
                dst_dir = dst / rel_sub
                dst_dir.mkdir(parents=True, exist_ok=True)
                for fname in filenames:
                    src_file = dp / fname
                    if _is_secret_or_env_relpath(
                        src_file.relative_to(primary).as_posix(),
                        include_env_variants=True,
                    ):
                        skipped_any = True
                        continue
                    dst_file = dst_dir / fname
                    if dst_file.exists() or dst_file.is_symlink():
                        skipped_any = True
                        continue
                    if src_file.is_file() and not src_file.is_symlink():
                        shutil.copy2(src_file, dst_file, follow_symlinks=False)
                        copied_any = True
            if copied_any:
                copied.append(rel)
            elif skipped_any:
                skipped.append({"entry": rel, "reason": "exists"})
        else:
            skipped.append({"entry": rel, "reason": "unsupported_type"})

    return {"present": True, "copied": copied, "skipped": skipped}


def _validate_cow_seed_lexical_path(raw_entry: Any) -> str:
    """Validate lexical safety of a single ``seed_paths`` entry before any filesystem access."""
    if not isinstance(raw_entry, str):
        raise WorktreeError(f"COW seed path must be a string (got {type(raw_entry).__name__})")
    if _has_control_chars(raw_entry):
        raise WorktreeError(f"COW seed path contains control characters: {raw_entry!r}")
    stripped = raw_entry.strip()
    if not stripped:
        raise WorktreeError("COW seed path must not be empty")
    if stripped.startswith("-"):
        raise WorktreeError(f"COW seed path must not start with '-': {raw_entry!r}")
    norm = stripped.replace("\\", "/")
    if norm.startswith("/") or norm.startswith("~") or _WINDOWS_DRIVE_RE.match(norm):
        raise WorktreeError(f"COW seed path must be repo-relative (got {raw_entry!r})")
    if any(ch in norm for ch in _COW_GLOB_CHARS):
        raise WorktreeError(f"COW seed path must not contain glob wildcards: {raw_entry!r}")
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.rstrip("/")
    if not norm or norm == ".":
        raise WorktreeError(f"COW seed path must name a concrete subpath (got {raw_entry!r})")
    if norm.startswith("-"):
        raise WorktreeError(f"COW seed path must not start with '-': {raw_entry!r}")
    parts = [p for p in norm.split("/") if p]
    if not parts or any(p in ("..", ".") for p in parts):
        raise WorktreeError(f"COW seed path contains forbidden traversal: {raw_entry!r}")
    return "/".join(parts)


def _cow_copy_regular_file(
    src_file: Path,
    dst_file: Path,
    *,
    allow_fallback: bool,
) -> tuple[str, bool]:
    """Copy a single regular file using OS COW clone, falling back to ``shutil.copy2`` if allowed."""
    cmd = (
        ["cp", "-c", "--", str(src_file), str(dst_file)]
        if sys.platform == "darwin"
        else ["cp", "--reflink=always", "--", str(src_file), str(dst_file)]
    )
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            shell=False,
            timeout=30.0,
        )
        if proc.returncode == 0:
            return ("cow", True)
    except (OSError, subprocess.SubprocessError):
        pass
    if allow_fallback:
        shutil.copy2(src_file, dst_file, follow_symlinks=False)
        return ("fallback", True)
    return ("failed", False)


def seed_worktree_cow(
    src_root: Path | str,
    dst_worktree: Path | str,
    seed_paths: Sequence[str] | None,
    *,
    clone_mode: str = "standard",
    repo_trusted: bool = True,
    allow_fallback: bool = True,
) -> dict[str, Any]:
    """Safely seed non-secret directories/files into a linked worktree via OS copy-on-write.

    100% no-op unless ``clone_mode == "cow"`` and ``seed_paths`` is non-empty.
    """
    eff_mode = str(clone_mode or "standard").strip().lower() or "standard"
    raw_entries = list(seed_paths) if seed_paths is not None else []
    if eff_mode != "cow" or not raw_entries:
        gate = evaluate_worktree_cow_seed_gate(
            cow_opted_in=False,
            repo_trusted_or_local_seed=bool(repo_trusted),
            paths_lexical_safe=True,
            no_symlink_escape=True,
            no_secret_or_env_match=True,
            no_active_git_op=True,
            cow_copy_succeeded=False,
            allow_safe_copy_fallback=bool(allow_fallback),
        )
        return {
            "ok": True,
            "decision": gate["decision"],
            "allow": gate["allow"],
            "clone_mode": eff_mode,
            "seeded": [],
            "skipped": [],
            "blocked_secrets": [],
            "cow_files": 0,
            "fallback_files": 0,
            "active_git_op": None,
        }

    if not bool(repo_trusted):
        gate = evaluate_worktree_cow_seed_gate(
            cow_opted_in=True,
            repo_trusted_or_local_seed=False,
            paths_lexical_safe=True,
            no_symlink_escape=True,
            no_secret_or_env_match=True,
            no_active_git_op=True,
            cow_copy_succeeded=False,
            allow_safe_copy_fallback=bool(allow_fallback),
        )
        return {
            "ok": False,
            "decision": gate["decision"],
            "allow": gate["allow"],
            "clone_mode": eff_mode,
            "error": "Refusing COW seed from untrusted repository configuration",
            "seeded": [],
            "skipped": [],
            "blocked_secrets": [],
            "cow_files": 0,
            "fallback_files": 0,
            "active_git_op": None,
        }

    src_base = Path(src_root).expanduser()
    dst_base = Path(dst_worktree).expanduser()
    for candidate_dir in (src_base, dst_base):
        if candidate_dir.is_dir():
            gdir, _ = _fast_resolve_worktree_git_dirs(candidate_dir)
            active_op = _detect_active_git_op_in_dir(gdir)
            if active_op is not None:
                gate = evaluate_worktree_cow_seed_gate(
                    cow_opted_in=True,
                    repo_trusted_or_local_seed=True,
                    paths_lexical_safe=True,
                    no_symlink_escape=True,
                    no_secret_or_env_match=True,
                    no_active_git_op=False,
                    cow_copy_succeeded=False,
                    allow_safe_copy_fallback=bool(allow_fallback),
                )
                return {
                    "ok": False,
                    "decision": gate["decision"],
                    "allow": gate["allow"],
                    "clone_mode": eff_mode,
                    "error": f"Active Git operation in progress ({active_op}); COW seed refused",
                    "seeded": [],
                    "skipped": [],
                    "blocked_secrets": [],
                    "cow_files": 0,
                    "fallback_files": 0,
                    "active_git_op": active_op,
                }

    normalized_entries: list[str] = []
    seen: set[str] = set()
    for raw_item in raw_entries:
        try:
            rel = _validate_cow_seed_lexical_path(raw_item)
        except WorktreeError as exc:
            gate = evaluate_worktree_cow_seed_gate(
                cow_opted_in=True,
                repo_trusted_or_local_seed=True,
                paths_lexical_safe=False,
                no_symlink_escape=True,
                no_secret_or_env_match=True,
                no_active_git_op=True,
                cow_copy_succeeded=False,
                allow_safe_copy_fallback=bool(allow_fallback),
            )
            return {
                "ok": False,
                "decision": gate["decision"],
                "allow": gate["allow"],
                "clone_mode": eff_mode,
                "error": str(exc),
                "seeded": [],
                "skipped": [],
                "blocked_secrets": [],
                "cow_files": 0,
                "fallback_files": 0,
                "active_git_op": None,
            }
        if rel not in seen:
            seen.add(rel)
            normalized_entries.append(rel)

    if src_base.is_symlink() or dst_base.is_symlink() or not src_base.is_dir() or not dst_base.is_dir():
        gate = evaluate_worktree_cow_seed_gate(
            cow_opted_in=True,
            repo_trusted_or_local_seed=True,
            paths_lexical_safe=True,
            no_symlink_escape=False,
            no_secret_or_env_match=True,
            no_active_git_op=True,
            cow_copy_succeeded=False,
            allow_safe_copy_fallback=bool(allow_fallback),
        )
        return {
            "ok": False,
            "decision": gate["decision"],
            "allow": gate["allow"],
            "clone_mode": eff_mode,
            "error": "Source or destination worktree is missing or symlinked",
            "seeded": [],
            "skipped": [],
            "blocked_secrets": [],
            "cow_files": 0,
            "fallback_files": 0,
            "active_git_op": None,
        }

    resolved_src_root = _realpath_path(src_base)
    resolved_dst_root = _realpath_path(dst_base)

    # Check symlink escapes across all declared path prefixes before touching anything.
    entry_pairs: list[tuple[str, Path, Path]] = []
    for rel in normalized_entries:
        parts = rel.split("/")
        cur_src = src_base
        cur_dst = dst_base
        for part in parts:
            cur_src = cur_src / part
            cur_dst = cur_dst / part
            if cur_src.is_symlink() or cur_dst.is_symlink():
                gate = evaluate_worktree_cow_seed_gate(
                    cow_opted_in=True,
                    repo_trusted_or_local_seed=True,
                    paths_lexical_safe=True,
                    no_symlink_escape=False,
                    no_secret_or_env_match=True,
                    no_active_git_op=True,
                    cow_copy_succeeded=False,
                    allow_safe_copy_fallback=bool(allow_fallback),
                )
                return {
                    "ok": False,
                    "decision": gate["decision"],
                    "allow": gate["allow"],
                    "clone_mode": eff_mode,
                    "error": f"Refusing symlink component in COW seed path {rel!r}",
                    "seeded": [],
                    "skipped": [],
                    "blocked_secrets": [],
                    "cow_files": 0,
                    "fallback_files": 0,
                    "active_git_op": None,
                }
        if cur_src.exists() and not _realpath_path(cur_src).is_relative_to(resolved_src_root):
            gate = evaluate_worktree_cow_seed_gate(
                cow_opted_in=True,
                repo_trusted_or_local_seed=True,
                paths_lexical_safe=True,
                no_symlink_escape=False,
                no_secret_or_env_match=True,
                no_active_git_op=True,
                cow_copy_succeeded=False,
                allow_safe_copy_fallback=bool(allow_fallback),
            )
            return {
                "ok": False,
                "decision": gate["decision"],
                "allow": gate["allow"],
                "clone_mode": eff_mode,
                "error": f"COW seed source {rel!r} escapes {resolved_src_root}",
                "seeded": [],
                "skipped": [],
                "blocked_secrets": [],
                "cow_files": 0,
                "fallback_files": 0,
                "active_git_op": None,
            }
        if cur_dst.exists() and not _realpath_path(cur_dst).is_relative_to(resolved_dst_root):
            gate = evaluate_worktree_cow_seed_gate(
                cow_opted_in=True,
                repo_trusted_or_local_seed=True,
                paths_lexical_safe=True,
                no_symlink_escape=False,
                no_secret_or_env_match=True,
                no_active_git_op=True,
                cow_copy_succeeded=False,
                allow_safe_copy_fallback=bool(allow_fallback),
            )
            return {
                "ok": False,
                "decision": gate["decision"],
                "allow": gate["allow"],
                "clone_mode": eff_mode,
                "error": f"COW seed destination {rel!r} escapes {resolved_dst_root}",
                "seeded": [],
                "skipped": [],
                "blocked_secrets": [],
                "cow_files": 0,
                "fallback_files": 0,
                "active_git_op": None,
            }
        entry_pairs.append((rel, cur_src, cur_dst))

    # Reject declared entries targeting secret/env/internal paths.
    for rel, _src, _dst in entry_pairs:
        if _is_secret_or_env_relpath(rel, include_env_variants=True):
            gate = evaluate_worktree_cow_seed_gate(
                cow_opted_in=True,
                repo_trusted_or_local_seed=True,
                paths_lexical_safe=True,
                no_symlink_escape=True,
                no_secret_or_env_match=False,
                no_active_git_op=True,
                cow_copy_succeeded=False,
                allow_safe_copy_fallback=bool(allow_fallback),
            )
            return {
                "ok": False,
                "decision": gate["decision"],
                "allow": gate["allow"],
                "clone_mode": eff_mode,
                "error": f"Refusing secret or internal path in COW seed_from: {rel!r}",
                "seeded": [],
                "skipped": [],
                "blocked_secrets": [rel],
                "cow_files": 0,
                "fallback_files": 0,
                "active_git_op": None,
            }

    seeded: list[str] = []
    skipped: list[dict[str, str]] = []
    blocked_secrets: list[str] = []
    cow_files = 0
    fallback_files = 0

    for rel, src_entry, dst_entry in entry_pairs:
        try:
            st_entry = os.lstat(src_entry)
        except OSError:
            skipped.append({"entry": rel, "reason": "missing"})
            continue

        if stat.S_ISLNK(st_entry.st_mode):
            skipped.append({"entry": rel, "reason": "symlink"})
            continue

        if stat.S_ISREG(st_entry.st_mode):
            if dst_entry.exists() or dst_entry.is_symlink():
                skipped.append({"entry": rel, "reason": "exists"})
                continue
            dst_entry.parent.mkdir(parents=True, exist_ok=True)
            mode_used, ok_copy = _cow_copy_regular_file(
                src_entry, dst_entry, allow_fallback=bool(allow_fallback)
            )
            if not ok_copy:
                gate = evaluate_worktree_cow_seed_gate(
                    cow_opted_in=True,
                    repo_trusted_or_local_seed=True,
                    paths_lexical_safe=True,
                    no_symlink_escape=True,
                    no_secret_or_env_match=True,
                    no_active_git_op=True,
                    cow_copy_succeeded=False,
                    allow_safe_copy_fallback=False,
                )
                return {
                    "ok": False,
                    "decision": gate["decision"],
                    "allow": gate["allow"],
                    "clone_mode": eff_mode,
                    "error": f"COW copy failed for {rel!r} with fallback disabled",
                    "seeded": seeded,
                    "skipped": skipped,
                    "blocked_secrets": blocked_secrets,
                    "cow_files": cow_files,
                    "fallback_files": fallback_files,
                    "active_git_op": None,
                }
            if mode_used == "cow":
                cow_files += 1
            else:
                fallback_files += 1
            seeded.append(rel)
            continue

        if not stat.S_ISDIR(st_entry.st_mode):
            skipped.append({"entry": rel, "reason": "non_regular"})
            continue

        copied_any = False
        skipped_any = False
        for dirpath, dirnames, filenames in os.walk(src_entry, followlinks=False):
            dp = Path(dirpath)
            if dp.is_symlink() or not _realpath_path(dp).is_relative_to(resolved_src_root):
                dirnames[:] = []
                continue

            kept_dirs: list[str] = []
            for dname in dirnames:
                dpath = dp / dname
                sub_rel = dpath.relative_to(src_base).as_posix()
                if dpath.is_symlink():
                    skipped.append({"entry": sub_rel, "reason": "symlink"})
                    skipped_any = True
                    continue
                if _is_secret_or_env_relpath(sub_rel, include_env_variants=True):
                    skipped.append({"entry": sub_rel, "reason": "secret_or_env_blocked"})
                    blocked_secrets.append(sub_rel)
                    skipped_any = True
                    continue
                kept_dirs.append(dname)
            dirnames[:] = kept_dirs

            rel_sub = dp.relative_to(src_entry)
            dst_dir = dst_entry / rel_sub
            if dst_dir.is_symlink():
                continue
            dst_dir.mkdir(parents=True, exist_ok=True)

            for fname in filenames:
                src_file = dp / fname
                file_rel = src_file.relative_to(src_base).as_posix()
                try:
                    fst = os.lstat(src_file)
                except OSError:
                    skipped.append({"entry": file_rel, "reason": "missing"})
                    skipped_any = True
                    continue
                if stat.S_ISLNK(fst.st_mode):
                    skipped.append({"entry": file_rel, "reason": "symlink"})
                    skipped_any = True
                    continue
                if not stat.S_ISREG(fst.st_mode):
                    skipped.append({"entry": file_rel, "reason": "non_regular"})
                    skipped_any = True
                    continue
                if _is_secret_or_env_relpath(file_rel, include_env_variants=True):
                    skipped.append({"entry": file_rel, "reason": "secret_or_env_blocked"})
                    blocked_secrets.append(file_rel)
                    skipped_any = True
                    continue
                if not _realpath_path(src_file).is_relative_to(resolved_src_root):
                    skipped.append({"entry": file_rel, "reason": "symlink_escape"})
                    skipped_any = True
                    continue

                dst_file = dst_dir / fname
                if dst_file.exists() or dst_file.is_symlink():
                    skipped.append({"entry": file_rel, "reason": "exists"})
                    skipped_any = True
                    continue

                mode_used, ok_copy = _cow_copy_regular_file(
                    src_file, dst_file, allow_fallback=bool(allow_fallback)
                )
                if not ok_copy:
                    gate = evaluate_worktree_cow_seed_gate(
                        cow_opted_in=True,
                        repo_trusted_or_local_seed=True,
                        paths_lexical_safe=True,
                        no_symlink_escape=True,
                        no_secret_or_env_match=True,
                        no_active_git_op=True,
                        cow_copy_succeeded=False,
                        allow_safe_copy_fallback=False,
                    )
                    return {
                        "ok": False,
                        "decision": gate["decision"],
                        "allow": gate["allow"],
                        "clone_mode": eff_mode,
                        "error": f"COW copy failed for {file_rel!r} with fallback disabled",
                        "seeded": seeded,
                        "skipped": skipped,
                        "blocked_secrets": blocked_secrets,
                        "cow_files": cow_files,
                        "fallback_files": fallback_files,
                        "active_git_op": None,
                    }
                if mode_used == "cow":
                    cow_files += 1
                else:
                    fallback_files += 1
                copied_any = True

        if copied_any:
            seeded.append(rel)
        elif skipped_any:
            skipped.append({"entry": rel, "reason": "no_eligible_files"})

    cow_succeeded = fallback_files == 0
    gate = evaluate_worktree_cow_seed_gate(
        cow_opted_in=True,
        repo_trusted_or_local_seed=True,
        paths_lexical_safe=True,
        no_symlink_escape=True,
        no_secret_or_env_match=True,
        no_active_git_op=True,
        cow_copy_succeeded=cow_succeeded,
        allow_safe_copy_fallback=bool(allow_fallback),
    )
    return {
        "ok": bool(gate["allow"]),
        "decision": gate["decision"],
        "allow": gate["allow"],
        "clone_mode": eff_mode,
        "seeded": seeded,
        "skipped": skipped,
        "blocked_secrets": blocked_secrets,
        "cow_files": cow_files,
        "fallback_files": fallback_files,
        "active_git_op": None,
    }


def spawn_worktree(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    epoch: int = 1,
    base_ref: str = "HEAD",
    worktree_root: Path | str | None = None,
    branch_prefix: str | None = None,
    *,
    sync_allowlist: bool = True,
    card_uid: str | None = None,
    parent_branch: str | None = None,
    record_lineage: bool = True,
    clone_mode: str | None = None,
    seed_from: Sequence[str] | None = None,
    repo_trusted: bool | None = None,
    allow_cow_fallback: bool = True,
) -> dict[str, Any]:
    """Create a sibling worktree ``../<repo>-wt-<epic_slug>-<card_slug>-e<epoch>`` on ``<branch_prefix>/<epic_id>/<card_id>``."""
    primary = resolve_primary_repo_root(repo_root)
    if resolve_git_common_dir(primary) is None:
        raise WorktreeError(f"Repository {primary} is not a Git repository")

    safe_epic = _validate_safe_id_token(epic_id, "epic_id")
    safe_card = _validate_safe_id_token(card_id, "card_id")
    epoch_num = int(epoch)
    if epoch_num < 1:
        raise WorktreeError(f"epoch must be >= 1 (got {epoch!r})")

    cfg = get_worktree_settings(primary)
    eff_prefix = (branch_prefix if branch_prefix is not None else cfg.get("branch_prefix")) or DEFAULT_BRANCH_PREFIX
    eff_prefix = str(eff_prefix).strip().strip("/")
    base_branch = _validate_git_branch_name(f"{eff_prefix}/{safe_epic}/{safe_card}")
    if epoch_num > 1:
        branch_name = _validate_git_branch_name(f"{base_branch}-e{epoch_num}")
    else:
        ref_chk = _run_git(primary, ["show-ref", "--verify", "--quiet", f"refs/heads/{base_branch}"])
        if ref_chk.returncode == 0:
            branch_name = _validate_git_branch_name(f"{base_branch}-e{epoch_num}")
        else:
            branch_name = base_branch

    clean_base_ref = str(base_ref or "HEAD").strip()
    if not clean_base_ref or _has_control_chars(clean_base_ref) or clean_base_ref.startswith("-"):
        raise WorktreeError(f"Invalid base_ref {base_ref!r}")
    base_proc = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{clean_base_ref}^{{commit}}"])
    if base_proc.returncode != 0 or not base_proc.stdout.strip():
        raise WorktreeError(f"Cannot resolve base_ref {clean_base_ref!r} to a commit in {primary}")
    base_sha = base_proc.stdout.strip()

    eff_root_arg = worktree_root if worktree_root is not None else cfg.get("root")
    if eff_root_arg is not None and str(eff_root_arg).strip():
        raw_root = _reject_unsafe_raw_worktree_input(eff_root_arg, label="worktree_root")
        root_obj = Path(raw_root)
        if not root_obj.is_absolute():
            root_obj = primary / root_obj
        parent_dir = _realpath_path(root_obj)
    else:
        parent_dir = _realpath_path(primary.parent)

    epic_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", safe_epic).strip(".-") or "epic"
    card_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", safe_card).strip(".-") or "card"
    dir_name = f"{primary.name}-wt-{epic_slug}-{card_slug}-e{epoch_num}"
    if len(dir_name) > 200:
        epic_hash = hashlib.sha256(safe_epic.encode("utf-8")).hexdigest()[:8]
        short_epic = (epic_slug[:48].rstrip(".-") or "epic") + f"-{epic_hash}"
        dir_name = f"{primary.name}-wt-{short_epic}-{card_slug}-e{epoch_num}"
    wt_dir = parent_dir / dir_name
    if wt_dir.exists() or wt_dir.is_symlink():
        raise WorktreeError(f"Target worktree path already exists: {wt_dir}")

    parent_dir.mkdir(parents=True, exist_ok=True)
    add_proc = _run_git(primary, ["worktree", "add", "-b", branch_name, str(wt_dir), base_sha])
    if add_proc.returncode != 0:
        detail = (add_proc.stderr or add_proc.stdout or "git worktree add failed").strip()
        raise WorktreeError(f"Failed to spawn worktree at {wt_dir}: {detail}")

    allowlist_res: dict[str, Any] = {"present": False, "copied": [], "skipped": []}
    if sync_allowlist:
        allowlist_res = sync_worktree_env_allowlist(primary, wt_dir)

    eff_clone_mode = (
        str(clone_mode if clone_mode is not None else cfg.get("clone_mode", "standard")).strip().lower()
        or "standard"
    )
    raw_seed_from = seed_from if seed_from is not None else cfg.get("seed_from")
    eff_seed_from = (
        [str(x) for x in raw_seed_from if str(x or "").strip()]
        if isinstance(raw_seed_from, (list, tuple))
        else []
    )
    if repo_trusted is None:
        if eff_clone_mode == "cow":
            try:
                import cns_trust as _cns_trust  # noqa: PLC0415

                eff_repo_trusted = bool(_cns_trust.verify_repo_security(primary).get("ok", False))
            except Exception:
                eff_repo_trusted = False
        else:
            eff_repo_trusted = True
    else:
        eff_repo_trusted = bool(repo_trusted)
    cow_seed_res = seed_worktree_cow(
        primary,
        wt_dir,
        eff_seed_from,
        clone_mode=eff_clone_mode,
        repo_trusted=eff_repo_trusted,
        allow_fallback=allow_cow_fallback,
    )

    resolved_wt = _realpath_path(wt_dir)
    eff_card_uid = (
        str(card_uid).strip()
        if card_uid is not None and str(card_uid).strip()
        else f"{safe_epic}/{safe_card}"
    )
    eff_parent_branch = _resolve_parent_branch_for_base(
        primary,
        clean_base_ref,
        explicit_parent_branch=parent_branch,
    )
    if record_lineage:
        forked_from = record_worktree_lineage(
            primary,
            resolved_wt,
            base_commit=base_sha,
            parent_branch=eff_parent_branch,
            card_uid=eff_card_uid,
        )
    else:
        forked_from = {
            "base_commit": base_sha,
            "parent_branch": eff_parent_branch,
            "card_uid": eff_card_uid,
        }
    return {
        "worktree": str(resolved_wt),
        "branch": branch_name,
        "head_sha": base_sha,
        "base_ref": clean_base_ref,
        "base_sha": base_sha,
        "epoch": epoch_num,
        "provider": "eos",
        "primary_root": str(primary),
        "allowlist_sync": allowlist_res,
        "cow_seed": cow_seed_res,
        "forked_from": forked_from,
    }


def spawn_chain_worktree(
    repo_root: Path | str,
    chain_id: str,
    stream_id: str,
    *,
    epoch: int = 1,
    base_ref: str = "HEAD",
    upstream_branch: str | None = None,
    upstream_worktree: Path | str | None = None,
    worktree_root: Path | str | None = None,
    branch_prefix: str = "cns-chain",
    sync_allowlist: bool = True,
    parent_branch: str | None = None,
    record_lineage: bool = True,
    clone_mode: str | None = None,
    seed_from: Sequence[str] | None = None,
    repo_trusted: bool | None = None,
    allow_cow_fallback: bool = True,
) -> dict[str, Any]:
    """Spawn an isolated worktree for a SwarmCNS chain stream using ``branch_prefix="cns-chain"``.

    When ``base_ref == "HEAD"`` and a single completed ``upstream_branch`` (and optional
    clean ``upstream_worktree``) is provided, propagates ``base_ref`` from that upstream
    branch; otherwise defaults cleanly to primary ``HEAD``.
    """
    primary = resolve_primary_repo_root(repo_root)
    safe_chain = _validate_safe_id_token(chain_id, "chain_id")
    safe_stream = _validate_safe_id_token(stream_id, "stream_id")
    clean_prefix = str(branch_prefix or "cns-chain").strip().strip("/")
    if not clean_prefix or _has_control_chars(clean_prefix) or clean_prefix.startswith("-"):
        raise WorktreeError(f"Invalid branch_prefix {branch_prefix!r}")

    eff_base_ref = str(base_ref or "HEAD").strip() or "HEAD"
    eff_parent_branch = parent_branch
    propagated_from_upstream = False

    if eff_base_ref == "HEAD" and upstream_branch is not None and str(upstream_branch).strip():
        cand_branch = str(upstream_branch).strip()
        if not _has_control_chars(cand_branch) and not cand_branch.startswith("-"):
            rev = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{cand_branch}^{{commit}}"])
            if rev.returncode == 0 and rev.stdout.strip():
                upstream_clean = True
                if upstream_worktree is not None and str(upstream_worktree).strip():
                    try:
                        up_wt_path = validate_worktree_path(primary, upstream_worktree)
                        if up_wt_path.is_dir():
                            dirty_cnt, _ = _inspect_porcelain_status(up_wt_path, is_primary=False)
                            active_op = detect_active_git_op(up_wt_path)
                            if dirty_cnt > 0 or active_op is not None:
                                upstream_clean = False
                        else:
                            upstream_clean = False
                    except WorktreeError:
                        upstream_clean = False
                if upstream_clean:
                    eff_base_ref = cand_branch
                    if eff_parent_branch is None:
                        eff_parent_branch = cand_branch
                    propagated_from_upstream = True

    res = spawn_worktree(
        primary,
        safe_chain,
        safe_stream,
        epoch=epoch,
        base_ref=eff_base_ref,
        worktree_root=worktree_root,
        branch_prefix=clean_prefix,
        sync_allowlist=sync_allowlist,
        card_uid=f"chain:{safe_chain}/{safe_stream}",
        parent_branch=eff_parent_branch,
        record_lineage=record_lineage,
        clone_mode=clone_mode,
        seed_from=seed_from,
        repo_trusted=repo_trusted,
        allow_cow_fallback=allow_cow_fallback,
    )
    res["chain_id"] = safe_chain
    res["stream_id"] = safe_stream
    res["propagated_from_upstream"] = propagated_from_upstream
    return res


def bind_worktree(
    repo_root: Path | str,
    candidate_path: Path | str,
    *,
    card_uid: str | None = None,
    base_commit: str | None = None,
    parent_branch: str | None = None,
    record_lineage: bool = False,
) -> dict[str, Any]:
    """Validate and normalize an existing registered worktree and return its metadata."""
    primary = resolve_primary_repo_root(repo_root)
    resolved = validate_worktree_path(primary, candidate_path)
    if not resolved.is_dir():
        raise WorktreeError(f"Worktree directory does not exist: {resolved}")

    matched: dict[str, Any] | None = None
    for wt in sorted(
        discover_worktrees(primary),
        key=lambda item: (len(Path(item["path"]).parts), len(str(item["path"]))),
        reverse=True,
    ):
        wt_root = Path(wt["path"])
        if resolved == wt_root or resolved.is_relative_to(wt_root):
            matched = wt
            break
    if matched is None:
        raise WorktreeError(f"Worktree path {resolved} is not registered in git worktree list for {primary}")
    if not matched["shares_common_dir"]:
        raise WorktreeError(f"Worktree {matched['path']} does not share --git-common-dir with {primary}")

    forked_from = matched.get("forked_from")
    should_record = bool(
        record_lineage
        or (card_uid is not None and str(card_uid).strip())
        or (base_commit is not None and str(base_commit).strip())
        or (parent_branch is not None and str(parent_branch).strip())
    )
    if should_record and matched.get("is_linked"):
        existing_ff = forked_from if isinstance(forked_from, dict) else {}
        forked_from = record_worktree_lineage(
            primary,
            matched["path"],
            base_commit=base_commit if base_commit is not None else existing_ff.get("base_commit"),
            parent_branch=parent_branch if parent_branch is not None else existing_ff.get("parent_branch"),
            card_uid=card_uid if card_uid is not None else existing_ff.get("card_uid"),
        )

    return {
        "worktree": matched["path"],
        "branch": matched["branch"],
        "head_sha": matched["head_sha"],
        "provider": matched["provider"],
        "is_primary": matched["is_primary"],
        "is_linked": matched["is_linked"],
        "detached": matched["detached"],
        "is_dirty": matched["is_dirty"],
        "dirty_files": matched["dirty_files"],
        "active_git_op": matched["active_git_op"],
        "split_brain_eos_diff": matched["split_brain_eos_diff"],
        "primary_root": str(primary),
        "forked_from": forked_from,
    }


def bind_current_worktree(
    cwd: Path | str,
    repo_root: Path | str | None = None,
    *,
    card_uid: str | None = None,
    base_commit: str | None = None,
    parent_branch: str | None = None,
    record_lineage: bool = False,
) -> dict[str, Any] | None:
    """Auto-bind when invoked inside an existing linked IDE/CLI worktree; None if on primary."""
    wt = detect_current_linked_worktree(cwd, primary_root=repo_root)
    if wt is None:
        return None
    return bind_worktree(
        repo_root if repo_root is not None else wt["path"],
        wt["path"],
        card_uid=card_uid,
        base_commit=base_commit,
        parent_branch=parent_branch,
        record_lineage=record_lineage,
    )


def _compute_diff_patch_id(primary: Path, diff_args: list[str]) -> str | None:
    diff_proc = _run_git(primary, diff_args)
    if diff_proc.returncode != 0 or not diff_proc.stdout.strip():
        return None
    pid_proc = _run_git(primary, ["patch-id", "--stable"], input_text=diff_proc.stdout)
    if pid_proc.returncode != 0:
        return None
    for ln in pid_proc.stdout.splitlines():
        parts = ln.strip().split()
        if parts:
            return parts[0]
    return None


def _verify_squash_fallback_lt_238(
    primary: Path,
    target_ref: str,
    head_sha: str,
    merge_base: str,
) -> tuple[bool, str | None]:
    """Pure read-only Git < 2.38 squash/rebase equivalence fallback."""
    diff_identical = _run_git(primary, ["diff", "--quiet", target_ref, head_sha])
    if diff_identical.returncode == 0:
        return (True, "identical_tree")

    diff_empty = _run_git(primary, ["diff", "--quiet", merge_base, head_sha])
    if diff_empty.returncode == 0:
        return (True, "no_net_diff")

    cherry_proc = _run_git(primary, ["cherry", target_ref, head_sha])
    if cherry_proc.returncode == 0:
        non_empty = [ln.strip() for ln in cherry_proc.stdout.splitlines() if ln.strip()]
        if non_empty and all(ln.startswith("-") for ln in non_empty):
            return (True, "cherry_equivalent")

    branch_pid = _compute_diff_patch_id(primary, ["diff", "--full-index", merge_base, head_sha])
    if not branch_pid:
        return (False, None)

    log_proc = _run_git(
        primary,
        ["log", "-p", "--full-index", f"-n{_MAX_PATCH_ID_LOG_COMMITS}", f"{merge_base}..{target_ref}"],
    )
    if log_proc.returncode != 0 or not log_proc.stdout.strip():
        return (False, None)
    pid_proc = _run_git(primary, ["patch-id", "--stable"], input_text=log_proc.stdout)
    if pid_proc.returncode != 0:
        return (False, None)
    for ln in pid_proc.stdout.splitlines():
        parts = ln.strip().split()
        if parts and parts[0] == branch_pid:
            return (True, "squash_patch_id")
    return (False, None)


def verify_branch_merged(
    repo_root: Path | str,
    worktree_path: Path | str,
    branch: str | None = None,
    head_sha: str | None = None,
    target_branch: str | None = None,
    *,
    _force_merge_tree_unsupported: bool = False,
) -> dict[str, Any]:
    """Verify whether a worktree's commit is merged (ancestor or squash/rebase tree equivalent)."""
    primary = resolve_primary_repo_root(repo_root)

    def _fail(method: str, *, active_op: str | None = None, dirty_files: int = 0, ahead: int = 0, eff_head: str | None = None, eff_target: str | None = None) -> dict[str, Any]:
        return {
            "merged": False,
            "method": method,
            "equivalence_detail": None,
            "target_branch": eff_target,
            "head_sha": eff_head,
            "ahead_commits": ahead,
            "dirty_files": dirty_files,
            "active_git_op": active_op,
        }

    try:
        wt_path = validate_worktree_path(primary, worktree_path)
    except WorktreeError:
        return _fail("outside_boundary")
    if not wt_path.is_dir():
        return _fail("missing")

    active_op = detect_active_git_op(wt_path)
    dirty_files, _dirty_eos = _inspect_porcelain_status(wt_path, is_primary=(wt_path == primary))

    eff_target = resolve_default_target_branch(primary, target_branch)
    if not eff_target:
        return _fail("missing_target", active_op=active_op, dirty_files=dirty_files)

    eff_head: str | None = None
    if head_sha:
        clean_sha = str(head_sha).strip()
        if not clean_sha or _has_control_chars(clean_sha) or clean_sha.startswith("-"):
            return _fail("invalid_head", active_op=active_op, dirty_files=dirty_files, eff_target=eff_target)
        chk = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{clean_sha}^{{commit}}"])
        if chk.returncode == 0:
            eff_head = chk.stdout.strip()
    elif branch:
        clean_br = str(branch).strip()
        if clean_br and not _has_control_chars(clean_br) and not clean_br.startswith("-"):
            chk = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{clean_br}^{{commit}}"])
            if chk.returncode == 0:
                eff_head = chk.stdout.strip()
    if eff_head is None:
        chk = _run_git(wt_path, ["rev-parse", "--verify", "--quiet", "HEAD^{commit}"])
        if chk.returncode == 0 and chk.stdout.strip():
            eff_head = chk.stdout.strip()

    if eff_head is None:
        return _fail("unborn_head", active_op=active_op, dirty_files=dirty_files, eff_target=eff_target)

    ahead = 0
    cnt_proc = _run_git(primary, ["rev-list", "--count", f"{eff_target}..{eff_head}"])
    if cnt_proc.returncode == 0:
        try:
            ahead = max(0, int(cnt_proc.stdout.strip() or "0"))
        except ValueError:
            ahead = 0

    if active_op is not None:
        return _fail("in_progress_git_op", active_op=active_op, dirty_files=dirty_files, ahead=ahead, eff_head=eff_head, eff_target=eff_target)
    if dirty_files > 0:
        return _fail("dirty", active_op=None, dirty_files=dirty_files, ahead=ahead, eff_head=eff_head, eff_target=eff_target)

    anc = _run_git(primary, ["merge-base", "--is-ancestor", eff_head, eff_target])
    if anc.returncode == 0:
        return {
            "merged": True,
            "method": "ancestor",
            "equivalence_detail": "is_ancestor",
            "target_branch": eff_target,
            "head_sha": eff_head,
            "ahead_commits": ahead,
            "dirty_files": 0,
            "active_git_op": None,
        }

    mb_proc = _run_git(primary, ["merge-base", eff_target, eff_head])
    if mb_proc.returncode != 0 or not mb_proc.stdout.strip():
        return _fail("unmerged", ahead=ahead, eff_head=eff_head, eff_target=eff_target)
    merge_base = mb_proc.stdout.strip()

    target_tree_proc = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{eff_target}^{{tree}}"])
    target_tree_oid = target_tree_proc.stdout.strip() if target_tree_proc.returncode == 0 else ""

    merge_tree_unsupported = bool(_force_merge_tree_unsupported)
    if not merge_tree_unsupported and target_tree_oid:
        mt_proc = _run_git(primary, ["merge-tree", "--write-tree", eff_target, eff_head])
        if mt_proc.returncode == 0:
            first_line = next((ln.strip() for ln in mt_proc.stdout.splitlines() if ln.strip()), "")
            if first_line and _HEX_OID_RE.match(first_line) and first_line == target_tree_oid:
                return {
                    "merged": True,
                    "method": "tree_equivalent",
                    "equivalence_detail": "merge_tree_write_tree",
                    "target_branch": eff_target,
                    "head_sha": eff_head,
                    "ahead_commits": ahead,
                    "dirty_files": 0,
                    "active_git_op": None,
                }
        else:
            err_low = (mt_proc.stderr or "").lower()
            if mt_proc.returncode == 129 or "usage:" in err_low or "unrecognized" in err_low or "unknown option" in err_low:
                merge_tree_unsupported = True

    eq_ok, eq_detail = _verify_squash_fallback_lt_238(primary, eff_target, eff_head, merge_base)
    if eq_ok:
        return {
            "merged": True,
            "method": "tree_equivalent",
            "equivalence_detail": eq_detail,
            "target_branch": eff_target,
            "head_sha": eff_head,
            "ahead_commits": ahead,
            "dirty_files": 0,
            "active_git_op": None,
        }

    return _fail("unmerged", ahead=ahead, eff_head=eff_head, eff_target=eff_target)


def check_worktree(
    repo_root: Path | str,
    worktree_path: Path | str,
    *,
    target_branch: str | None = None,
    accept_worktree_override: bool = False,
) -> dict[str, Any]:
    """Evaluate worktree existence, dirty/split-brain state, merge verification, and release gate."""
    primary = resolve_primary_repo_root(repo_root)
    try:
        resolved = validate_worktree_path(primary, worktree_path)
    except WorktreeError as exc:
        decision = evaluate_worktree_release_gate(
            worktree_configured=True,
            worktree_exists=False,
            is_dirty=False,
            merge_verified=False,
            accept_worktree_override=accept_worktree_override,
        )
        return {
            "decision": decision,
            "worktree": str(worktree_path),
            "exists": False,
            "in_boundary": False,
            "is_dirty": False,
            "merge_verified": False,
            "split_brain_eos_diff": False,
            "dirty_eos_files": [],
            "error": str(exc),
        }

    wt_info = next(
        (w for w in discover_worktrees(primary, target_branch=target_branch) if Path(w["path"]) == resolved),
        None,
    )
    exists = resolved.is_dir() and wt_info is not None and wt_info["exists"]
    is_dirty = bool(wt_info["is_dirty"]) if wt_info is not None else False
    split_brain = bool(wt_info["split_brain_eos_diff"]) if wt_info is not None else False
    dirty_eos = list(wt_info["dirty_eos_files"]) if wt_info is not None else []

    merge_res = (
        verify_branch_merged(
            primary,
            resolved,
            branch=wt_info["branch"] if wt_info else None,
            head_sha=wt_info["head_sha"] if wt_info else None,
            target_branch=target_branch,
        )
        if exists
        else {"merged": False, "method": "missing", "ahead_commits": 0, "dirty_files": 0, "active_git_op": None}
    )
    merge_ok = bool(merge_res.get("merged"))
    decision = evaluate_worktree_release_gate(
        worktree_configured=True,
        worktree_exists=exists,
        is_dirty=is_dirty,
        merge_verified=merge_ok,
        accept_worktree_override=accept_worktree_override,
    )
    return {
        "decision": decision,
        "worktree": str(resolved),
        "exists": exists,
        "in_boundary": True,
        "provider": wt_info["provider"] if wt_info else "manual",
        "branch": wt_info["branch"] if wt_info else None,
        "head_sha": wt_info["head_sha"] if wt_info else None,
        "is_dirty": is_dirty,
        "dirty_files": wt_info["dirty_files"] if wt_info else 0,
        "active_git_op": wt_info["active_git_op"] if wt_info else None,
        "split_brain_eos_diff": split_brain,
        "dirty_eos_files": dirty_eos,
        "merge_verified": merge_ok,
        "merge": merge_res,
    }


def _match_bound_card_id(
    wt: dict[str, Any],
    card_statuses: dict[str, str] | None,
    card_worktrees: dict[str, str] | None,
) -> str | None:
    wt_path = wt["path"]
    if card_worktrees:
        for cid, raw_cwt in card_worktrees.items():
            if not raw_cwt:
                continue
            try:
                if str(_realpath_path(raw_cwt)) == wt_path:
                    return cid
            except OSError:
                continue
    if card_statuses:
        if wt_path in card_statuses:
            return wt_path
        branch = str(wt.get("branch") or "")
        if "/" in branch:
            tail = branch.rsplit("/", 1)[-1]
            if tail in card_statuses:
                return tail
    return None


def gc_worktrees(
    repo_root: Path | str,
    card_statuses: dict[str, str] | None = None,
    active_presence_worktrees: set[str] | list[str] | tuple[str, ...] | None = None,
    target_branch: str | None = None,
    confirm: bool = False,
    *,
    dry_run: bool | None = None,
    card_worktrees: dict[str, str] | None = None,
) -> dict[str, Any]:
    """List (default dry-run) or non-destructively remove clean, merged, unlocked, non-active worktrees."""
    primary = resolve_primary_repo_root(repo_root)
    effective_confirm = (not bool(dry_run)) if dry_run is not None else bool(confirm)

    active_set: set[str] = set()
    for p in active_presence_worktrees or ():
        s = str(p or "").strip()
        if s and not _has_control_chars(s):
            active_set.add(str(_realpath_path(Path(s).expanduser())))

    eligible: list[dict[str, Any]] = []
    eligible_pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    removed: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    skipped_active_prunable = False

    for wt in discover_worktrees(primary, target_branch=target_branch):
        wt_path = wt["path"]
        is_prunable_missing = bool(wt["prunable"] or not wt["exists"])
        if wt["is_primary"] or wt["bare"]:
            skipped.append({"path": wt_path, "reason": "primary_or_bare"})
            continue
        if wt["locked"]:
            skipped.append({"path": wt_path, "reason": "locked"})
            continue
        if wt["active_git_op"] is not None:
            skipped.append({"path": wt_path, "reason": f"active_git_op:{wt['active_git_op']}"})
            continue
        if wt["dirty_files"] > 0:
            skipped.append({"path": wt_path, "reason": f"dirty:{wt['dirty_files']}"})
            continue
        if wt_path in active_set:
            if is_prunable_missing:
                skipped_active_prunable = True
            skipped.append({"path": wt_path, "reason": "active_presence"})
            continue

        bound_card = _match_bound_card_id(wt, card_statuses, card_worktrees)
        if bound_card is not None and card_statuses is not None:
            status = str(card_statuses.get(bound_card) or "").strip().lower()
            if status not in CLOSED_CARD_STATUSES:
                if is_prunable_missing:
                    skipped_active_prunable = True
                skipped.append({"path": wt_path, "reason": f"active_card:{bound_card}:{status or 'unknown'}"})
                continue

        if wt["prunable"] and not wt["exists"]:
            merge_res = {"merged": True, "method": "prunable"}
        else:
            merge_res = verify_branch_merged(
                primary,
                wt_path,
                branch=wt["branch"],
                head_sha=wt["head_sha"],
                target_branch=target_branch,
            )
            if not merge_res["merged"]:
                skipped.append({"path": wt_path, "reason": f"unmerged:{merge_res['method']}"})
                continue

        entry = {
            "path": wt_path,
            "branch": wt["branch"],
            "provider": wt["provider"],
            "bound_card": bound_card,
            "merge_method": merge_res["method"],
            "prunable": wt["prunable"],
        }
        eligible.append(entry)
        eligible_pairs.append((wt, entry))

    if effective_confirm:
        prunable_entries: list[dict[str, Any]] = []
        for wt, entry in eligible_pairs:
            if wt["exists"]:
                rm_proc = _run_git(primary, ["worktree", "remove", entry["path"]])
                if rm_proc.returncode == 0:
                    removed.append(entry)
                else:
                    err = (rm_proc.stderr or rm_proc.stdout or "worktree remove failed").strip()
                    skipped.append({"path": entry["path"], "reason": f"remove_failed:{err}"})
            else:
                prunable_entries.append(entry)

        if prunable_entries:
            if skipped_active_prunable:
                for entry in prunable_entries:
                    skipped.append({"path": entry["path"], "reason": "skipped_prune_active_prunable"})
            else:
                prune_proc = _run_git(primary, ["worktree", "prune"])
                if prune_proc.returncode == 0:
                    removed.extend(prunable_entries)
                else:
                    err = (prune_proc.stderr or prune_proc.stdout or "worktree prune failed").strip()
                    for entry in prunable_entries:
                        skipped.append({"path": entry["path"], "reason": f"remove_failed:{err}"})

    return {
        "dry_run": not effective_confirm,
        "eligible": eligible,
        "removed": removed,
        "skipped": skipped,
    }


def _detect_signature_format(output: str) -> str | None:
    low = output.lower()
    if "[gnupg:]" in low or "gpg:" in low:
        if "gpgsm" in low or "x.509" in low:
            return "x509"
        return "gpg"
    if 'good "git" signature' in low or "ssh" in low:
        return "ssh"
    return None


def verify_commit_signature(repo_root: Path | str, rev: str = "HEAD") -> dict[str, Any]:
    """Verify a commit's GPG/SSH/X.509 signature via ``git verify-commit --raw`` (fail-closed)."""
    clean_rev = str(rev or "").strip()
    if not clean_rev or _has_control_chars(clean_rev) or clean_rev.startswith("-"):
        return {
            "rev": str(rev or ""),
            "signed": False,
            "valid": False,
            "format": None,
            "reason": "invalid_rev",
        }
    primary = resolve_primary_repo_root(repo_root)
    proc = _run_git(primary, ["verify-commit", "--raw", clean_rev])
    combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part).strip()
    low = combined.lower()
    sig_format = _detect_signature_format(combined)

    if proc.returncode != 0:
        has_sig_evidence = (
            "[gnupg:]" in low
            or ("signature" in low and "no signature" not in low)
        )
        if "no signature" in low or not has_sig_evidence:
            reason = "no_signature"
            signed = False
        elif _BAD_GPG_RE.search(combined):
            reason = "bad_or_untrusted_signature"
            signed = True
        else:
            reason = combined.splitlines()[-1].strip() if combined else f"git_exit_{proc.returncode}"
            signed = has_sig_evidence
        return {
            "rev": clean_rev,
            "signed": signed,
            "valid": False,
            "format": sig_format,
            "reason": reason,
        }

    if not combined:
        return {
            "rev": clean_rev,
            "signed": False,
            "valid": False,
            "format": None,
            "reason": "empty_verification_output",
        }

    if _BAD_GPG_RE.search(combined) or "no signature" in low or "bad signature" in low:
        return {
            "rev": clean_rev,
            "signed": True,
            "valid": False,
            "format": sig_format,
            "reason": "bad_or_untrusted_signature",
        }

    good_sig = bool(
        _GOOD_GPG_RE.search(combined)
        or 'good "git" signature' in low
        or "good signature" in low
    )
    if not good_sig:
        return {
            "rev": clean_rev,
            "signed": True,
            "valid": False,
            "format": sig_format,
            "reason": "unrecognized_verification_output",
        }

    return {
        "rev": clean_rev,
        "signed": True,
        "valid": True,
        "format": sig_format or "unknown",
        "reason": "verified",
    }


def verify_commits_signed(repo_root: Path | str, revs: list[str]) -> dict[str, Any]:
    """Verify signatures across all ``revs``; fails closed on any unsigned or untrusted commit."""
    primary = resolve_primary_repo_root(repo_root)
    results: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []
    for rev in revs:
        res = verify_commit_signature(primary, rev)
        results.append(res)
        if not res["valid"]:
            failed.append({"rev": res["rev"], "reason": res["reason"]})

    checked = len(results)
    if checked == 0:
        summary = "0 commit(s) checked"
    elif failed:
        summary = f"{checked - len(failed)}/{checked} commit(s) verified signed; {len(failed)} failed"
    else:
        summary = f"all {checked} commit(s) verified signed"

    return {
        "ok": len(failed) == 0,
        "checked": checked,
        "failed": failed,
        "results": results,
        "summary": summary,
    }


def commits_touching_paths(
    repo_root: Path | str,
    paths: list[str],
    rev_range: str = "HEAD",
    max_count: int = 20,
) -> list[str]:
    """Return commit SHAs (up to ``max_count``) touching any of ``paths`` in ``rev_range``."""
    clean_range = str(rev_range or "HEAD").strip()
    if not clean_range or _has_control_chars(clean_range) or clean_range.startswith("-"):
        raise WorktreeError(f"Invalid rev_range {rev_range!r}")
    limit = max(1, int(max_count))
    clean_paths: list[str] = []
    for p in paths:
        s = str(p or "").strip()
        if not s or _has_control_chars(s) or s.startswith("-"):
            raise WorktreeError(f"Invalid path filter {p!r}")
        clean_paths.append(s)
    if not clean_paths:
        return []

    primary = resolve_primary_repo_root(repo_root)
    proc = _run_git(
        primary,
        ["log", "--format=%H", f"-n{limit}", clean_range, "--", *clean_paths],
    )
    if proc.returncode != 0:
        return []
    return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
