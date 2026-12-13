"""Time-travel pre-claim Git refs, fail-closed dirty archival, and secret-safe Negative Memory for EOS.

Pure Python 3.10+ stdlib + sibling EOS modules (``_atomic``, ``cns_diff``,
``cns_privacy``, ``cns_security``, ``cns_site``, ``cns_device``).
Zero third-party deps, zero network imports, zero ``shell=True``, zero nested locks.

Security & safety guarantees:
1. Pure formalizable policy gate ``evaluate_rewind_gate()`` enforces fail-closed
   precedence: unclaimed card -> outside worktree boundary -> missing checkpoint
   ref -> unarchived dirty work -> allow rewind (archived or clean).
2. Lightweight Git refs under ``refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>``
   plus atomic ``0o600`` pre-claim untracked-file manifests under
   ``.eos-local/attempts/<EPIC>/<CARD>/pre_claim_untracked_e<N>.json``.
3. Archive-before-reset: dirty worktrees are archived (bounded secret-redacted
   dirty diff, bounded ``git diff HEAD`` patch, failing ``verify-*.log`` tail,
   retry-loop signature, and count-only diffstat) with ``mode=0o600`` BEFORE any
   ``git reset --hard`` runs.
4. Safe untracked cleanup: NEVER runs blind ``git clean -fd``. Only removes
   post-claim non-symlink regular files absent from the pre-claim untracked
   manifest while preserving pre-existing untracked files, protected EOS paths,
   and symlinks (or all untracked files when no manifest exists).
5. Secret-safe Negative Memory: strips host home paths, delegates secret
   redaction to ``cns_diff.redact_diff_text()`` and control/bidi sanitization to
   ``cns_security.sanitize_untrusted_text()``, drops sensitive/non-relative
   paths, verifies final text against ``cns_site.check_public_secret_hygiene()``
   (failing closed on any hit), and enforces ``cns_privacy`` private-card
   isolation.
"""

from __future__ import annotations

import inspect
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

try:
    from _atomic import atomic_write_json, atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json, atomic_write_text

try:
    import cns_device
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_device

try:
    import cns_diff
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_diff

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security

try:
    import cns_site
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_site


REWIND_GATE_DECISIONS: tuple[str, ...] = (
    "allow_rewind_clean",
    "allow_rewind_archived",
    "deny_unclaimed_card",
    "deny_missing_checkpoint_ref",
    "deny_outside_worktree_boundary",
    "block_unarchived_dirty_work",
)

VALID_FAILURE_CATEGORIES: tuple[str, ...] = (
    "verify_fail",
    "retry_loop",
    "stalled_dirty",
    "manual_rewind",
)

PRE_CLAIM_REF_PREFIX: str = "refs/eos/pre-claim"
NEGATIVE_MEMORY_HEADING: str = "## Prior Attempt Summary (Do Not Repeat)"
MAX_DIFF_BYTES: int = cns_diff.MAX_DIFF_BYTES
MAX_NEGATIVE_MEMORY_REASON_CHARS: int = 280
MAX_NEGATIVE_MEMORY_FILES: int = 10
DEFAULT_MAX_NEGATIVE_MEMORY_ENTRIES: int = 5
MAX_VERIFY_LOG_TAIL_BYTES: int = 4096
MAX_VERIFY_LOG_TAIL_LINES: int = 60

_GIT_TIMEOUT_SECONDS: float = 10.0
_SAFE_COMPONENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_EPOCH_REF_RE = re.compile(r"^refs/eos/pre-claim/[^/]+/[^/]+/epoch_(\d+)$")
_EPOCH_JSON_RE = re.compile(r"^epoch_(\d+)\.json$")
_SHA_HEX_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")
_HOST_HOME_POSIX_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+(?=/|$|\s)|/home/[A-Za-z0-9._-]+(?=/|$|\s))")
_HOST_HOME_WIN_RE = re.compile(r"[A-Za-z]:\\+Users\\+[A-Za-z0-9._-]+(?=\\|/|$|\s)", re.IGNORECASE)
_NEGATIVE_MEMORY_HEADING_RE = re.compile(
    r"^##\s+Prior Attempt Summary \(Do Not Repeat\)\s*$",
    re.IGNORECASE,
)
_HISTORY_HEADING_RE = re.compile(r"^##\s+History\s*$", re.IGNORECASE)
_H2_HEADING_RE = re.compile(r"^##(?!#)\s+")
_STATUS_LINE_RE = re.compile(r"^Status:\s*(.+)$", re.MULTILINE)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 32 or (0x7F <= code <= 0x9F):
            return True
    return False


def _realpath_path(path: Path | str) -> Path:
    return Path(os.path.realpath(os.fspath(Path(path).expanduser())))


def _strip_dot_slash(path: str) -> str:
    norm = str(path or "").replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def _is_protected_eos_path(rel_path: str) -> bool:
    norm = _strip_dot_slash(rel_path).rstrip("/")
    if not norm:
        return True
    parts = PurePosixPath(norm).parts
    if not parts:
        return True
    if parts[0] in (".git", ".cns-local", "_cns", ".cns-board", ".cns-site", ".cns-chat", ".cns.lock", ".eos-local", "_eos", ".eos-board", ".eos-site", ".eos-chat", ".eos.lock"):
        return True
    if any(p in parts for p in ("_cns", "_eos", ".git", ".cns-local", ".eos-local", ".cns-board", ".eos-board")):
        return True
    if norm.endswith(("/.cns.lock", "/.eos.lock")):
        return True
    return False


def _sanitize_ref_component(value: str, label: str) -> str:
    """Validate and return a strict Git-ref-safe component (no traversal, flags, or wildcards)."""
    clean = str(value or "").strip()
    if (
        not clean
        or _has_control_chars(clean)
        or "/" in clean
        or "\\" in clean
        or ".." in clean
        or "@{" in clean
        or clean.startswith(".")
        or clean.startswith("-")
        or clean.endswith(".")
        or clean.lower().endswith(".lock")
        or not _SAFE_COMPONENT_RE.fullmatch(clean)
    ):
        raise ValueError(f"Invalid {label} {value!r} for pre-claim ref/archive path")
    return clean


def _validate_epoch(epoch: int) -> int:
    if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 0:
        raise ValueError(f"epoch must be a non-negative integer, got {epoch!r}")
    return epoch


def _resolve_primary_root(repo_root: Path | str) -> Path:
    """Resolve the primary Git checkout root via ``--git-common-dir``."""
    base = _realpath_path(repo_root)
    if base.is_file():
        base = base.parent
    for cand in (base, *base.parents):
        git_entry = cand / ".git"
        if git_entry.is_dir():
            return _realpath_path(cand)
        if git_entry.is_file():
            break
    else:
        return base

    try:
        proc = subprocess.run(
            ["git", "-C", str(base), "rev-parse", "--git-common-dir", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return base
    if proc.returncode != 0:
        return base
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if len(lines) < 2:
        return base
    common_raw, top_raw = lines[0], lines[1]
    common_dir = Path(common_raw)
    if not common_dir.is_absolute():
        common_dir = _realpath_path(base / common_dir)
    else:
        common_dir = _realpath_path(common_dir)
    if common_dir.name == ".git":
        return _realpath_path(common_dir.parent)
    return _realpath_path(top_raw)


def _git_run(
    cwd: Path,
    args: list[str],
    *,
    text: bool = True,
    timeout: float = _GIT_TIMEOUT_SECONDS,
) -> subprocess.CompletedProcess[Any] | None:
    try:
        return subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=text,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _has_git_head(wt: Path) -> bool:
    proc = _git_run(wt, ["rev-parse", "--verify", "--quiet", "HEAD"])
    return bool(proc is not None and proc.returncode == 0)


def _git_current_branch(wt: Path) -> str | None:
    proc = _git_run(wt, ["rev-parse", "--abbrev-ref", "HEAD"])
    if proc is None or proc.returncode != 0:
        return None
    br = proc.stdout.strip()
    return br or None


def _has_symlink_component(path: Path, *, stop_at: Path) -> bool:
    """Return True if ``path`` or any ancestor below ``stop_at`` is a symlink."""
    cur = path
    while True:
        try:
            if cur.is_symlink():
                return True
        except OSError:
            return True
        if cur == stop_at or cur.parent == cur:
            break
        cur = cur.parent
    return False


def _attempts_dir(primary_root: Path, safe_epic: str, safe_card: str) -> Path:
    resolved_primary = _realpath_path(primary_root)
    for cand_name in (".cns-local", ".eos-local"):
        cand = resolved_primary / cand_name
        if cand.is_symlink():
            raise ValueError(f"Refusing symlinked attempts path component: {cand}")
    try:
        import cns_config as _mg_cfg  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_config as _mg_cfg  # type: ignore[no-redef]
    cns_local = _mg_cfg.resolve_repo_state_dir(resolved_primary, ".cns-local", ".eos-local")
    attempts_base = cns_local / "attempts"
    epic_dir = attempts_base / safe_epic
    target = epic_dir / safe_card
    for comp in (cns_local, attempts_base, epic_dir, target):
        if comp.is_symlink():
            raise ValueError(f"Refusing symlinked attempts path component: {comp}")
        if comp.exists():
            res_comp = _realpath_path(comp)
            if not res_comp.is_relative_to(resolved_primary) or res_comp != comp:
                raise ValueError(f"Attempts directory component escapes repository root: {comp}")
    return target


def _validated_attempt_file(attempts_dir: Path, primary_root: Path, filename: str) -> Path:
    resolved_primary = _realpath_path(primary_root)
    cand = attempts_dir / filename
    if cand.is_symlink():
        raise ValueError(f"Refusing symlinked attempt artifact: {cand}")
    res = _realpath_path(cand)
    if not res.is_relative_to(attempts_dir) or not res.is_relative_to(resolved_primary):
        raise ValueError(f"Attempt artifact escapes attempts directory: {cand}")
    return cand


def _pre_claim_manifest_path(primary_root: Path, safe_epic: str, safe_card: str, epoch: int) -> Path:
    adir = _attempts_dir(primary_root, safe_epic, safe_card)
    return _validated_attempt_file(adir, primary_root, f"pre_claim_untracked_e{epoch}.json")


def _attempt_json_path(primary_root: Path, safe_epic: str, safe_card: str, epoch: int) -> Path:
    adir = _attempts_dir(primary_root, safe_epic, safe_card)
    return _validated_attempt_file(adir, primary_root, f"epoch_{epoch}.json")


def _attempt_patch_path(primary_root: Path, safe_epic: str, safe_card: str, epoch: int) -> Path:
    adir = _attempts_dir(primary_root, safe_epic, safe_card)
    return _validated_attempt_file(adir, primary_root, f"epoch_{epoch}.patch")


def evaluate_rewind_gate(
    card_claimed: bool,
    worktree_in_boundary: bool,
    ref_exists: bool,
    has_dirty_work: bool,
    dirty_archived_ok: bool,
) -> str:
    """Pure finite policy gate for card worktree rewind (Lean 4 decidable)."""
    if not bool(card_claimed):
        return "deny_unclaimed_card"
    if not bool(worktree_in_boundary):
        return "deny_outside_worktree_boundary"
    if not bool(ref_exists):
        return "deny_missing_checkpoint_ref"
    if bool(has_dirty_work) and not bool(dirty_archived_ok):
        return "block_unarchived_dirty_work"
    if bool(has_dirty_work):
        return "allow_rewind_archived"
    return "allow_rewind_clean"


def pre_claim_ref_name(epic_id: str, card_id: str, epoch: int) -> str:
    """Return the canonical lightweight Git ref name for a claim epoch."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    ep = _validate_epoch(epoch)
    return f"{PRE_CLAIM_REF_PREFIX}/{safe_epic}/{safe_card}/epoch_{ep}"


def _parse_status_porcelain_z(raw_bytes: bytes, *, include_internal: bool = False) -> list[tuple[str, str]]:
    if not raw_bytes:
        return []
    tokens = raw_bytes.decode("utf-8", errors="replace").split("\x00")
    entries: list[tuple[str, str]] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        idx += 1
        if not tok or len(tok) < 4:
            continue
        xy = tok[:2]
        rel_path = tok[3:]
        if xy[0] in ("R", "C") or xy[1] in ("R", "C"):
            if idx < len(tokens):
                idx += 1
        norm = _strip_dot_slash(rel_path)
        if not norm:
            continue
        if not include_internal and _is_protected_eos_path(norm):
            continue
        entries.append((xy, norm))
    entries.sort(key=lambda item: item[1])
    return entries


def _list_untracked_files(wt_path: Path) -> tuple[bool, list[str]]:
    proc = _git_run(
        wt_path,
        ["-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        text=False,
    )
    if proc is None or proc.returncode != 0:
        return (False, [])
    entries = _parse_status_porcelain_z(proc.stdout or b"", include_internal=False)
    untracked = sorted({rel for xy, rel in entries if xy == "??"})
    return (True, untracked)


def _has_dirty_work(wt_path: Path) -> bool:
    proc = _git_run(
        wt_path,
        ["-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        text=False,
    )
    if proc is None or proc.returncode != 0:
        return True
    return bool(_parse_status_porcelain_z(proc.stdout or b"", include_internal=False))


def stamp_pre_claim_ref(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    epoch: int,
    target_sha: str = "HEAD",
    worktree_path: Path | str | None = None,
) -> dict[str, Any]:
    """Stamp ``refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>`` and snapshot pre-claim untracked files."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    ep = _validate_epoch(epoch)
    ref_name = pre_claim_ref_name(safe_epic, safe_card, ep)

    clean_target = str(target_sha or "HEAD").strip()
    if not clean_target or _has_control_chars(clean_target) or clean_target.startswith("-"):
        raise ValueError(f"Invalid target_sha {target_sha!r}")

    resolved_primary = _resolve_primary_root(repo_root)
    # Validate attempts path containment before creating refs or writing manifest.
    manifest_path = _pre_claim_manifest_path(resolved_primary, safe_epic, safe_card, ep)
    if worktree_path is not None:
        raw_wt = str(worktree_path).strip()
        if not raw_wt or _has_control_chars(raw_wt):
            raise ValueError(f"Invalid worktree_path {worktree_path!r}")
        if not cns_diff.is_path_inside_worktree_boundary(resolved_primary, raw_wt):
            raise ValueError(f"worktree_path is outside worktree boundary: {worktree_path!r}")
        wt_cand = Path(raw_wt).expanduser()
        if not wt_cand.is_absolute():
            wt_cand = resolved_primary / wt_cand
        eff_wt = _realpath_path(wt_cand)
    else:
        eff_wt = resolved_primary

    if not eff_wt.is_dir():
        return {
            "ok": False,
            "ref_name": ref_name,
            "target_sha": None,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "worktree": str(eff_wt),
            "manifest_path": None,
            "untracked_count": 0,
            "untracked_files": [],
            "error": f"Worktree directory does not exist: {eff_wt}",
        }

    rev_proc = _git_run(eff_wt, ["rev-parse", "--verify", "--quiet", f"{clean_target}^{{commit}}"])
    if rev_proc is None or rev_proc.returncode != 0 or not rev_proc.stdout.strip():
        return {
            "ok": False,
            "ref_name": ref_name,
            "target_sha": None,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "worktree": str(eff_wt),
            "manifest_path": None,
            "untracked_count": 0,
            "untracked_files": [],
            "error": f"Cannot resolve commit for target_sha={clean_target!r}",
        }
    resolved_sha = rev_proc.stdout.strip()

    upd_proc = _git_run(resolved_primary, ["update-ref", ref_name, resolved_sha])
    if upd_proc is None or upd_proc.returncode != 0:
        err_msg = upd_proc.stderr.strip() if upd_proc is not None else "git update-ref failed"
        return {
            "ok": False,
            "ref_name": ref_name,
            "target_sha": resolved_sha,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "worktree": str(eff_wt),
            "manifest_path": None,
            "untracked_count": 0,
            "untracked_files": [],
            "error": err_msg or "git update-ref failed",
        }

    status_ok, untracked_files = _list_untracked_files(eff_wt)
    manifest_payload: dict[str, Any] = {
        "version": 1,
        "epic_id": safe_epic,
        "card_id": safe_card,
        "claim_epoch": ep,
        "ref_name": ref_name,
        "target_sha": resolved_sha,
        "worktree": str(eff_wt),
        "captured_at": _utc_iso(),
        "status_ok": status_ok,
        "untracked_files": untracked_files,
    }
    atomic_write_json(manifest_path, manifest_payload, mode=0o600)

    return {
        "ok": True,
        "ref_name": ref_name,
        "target_sha": resolved_sha,
        "epic_id": safe_epic,
        "card_id": safe_card,
        "claim_epoch": ep,
        "worktree": str(eff_wt),
        "manifest_path": str(manifest_path),
        "untracked_count": len(untracked_files),
        "untracked_files": untracked_files,
    }


def _list_card_pre_claim_refs(primary_root: Path, safe_epic: str, safe_card: str) -> list[tuple[int, str, str]]:
    prefix = f"{PRE_CLAIM_REF_PREFIX}/{safe_epic}/{safe_card}/"
    proc = _git_run(
        primary_root,
        ["for-each-ref", "--format=%(refname)\t%(objectname)", prefix],
    )
    if proc is None or proc.returncode != 0:
        return []
    found: list[tuple[int, str, str]] = []
    for line in proc.stdout.splitlines():
        if "\t" not in line:
            continue
        ref_name, obj_sha = line.split("\t", 1)
        ref_name = ref_name.strip()
        obj_sha = obj_sha.strip()
        m = _EPOCH_REF_RE.fullmatch(ref_name)
        if not m or not obj_sha:
            continue
        found.append((int(m.group(1)), ref_name, obj_sha))
    found.sort(key=lambda item: item[0])
    return found


def latest_pre_claim_ref_info(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
) -> dict[str, Any] | None:
    """Return metadata for the newest pre-claim ref for ``epic_id/card_id``, if any."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    primary_root = _resolve_primary_root(repo_root)
    refs = _list_card_pre_claim_refs(primary_root, safe_epic, safe_card)
    if not refs:
        return None
    ep, ref_name, sha = refs[-1]
    return {"epoch": ep, "ref_name": ref_name, "sha": sha}


def resolve_pre_claim_ref(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    epoch: int | None = None,
) -> str | None:
    """Resolve a card's pre-claim ref (or latest epoch when ``epoch=None``) to its commit SHA."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    primary_root = _resolve_primary_root(repo_root)

    if epoch is not None:
        ep = _validate_epoch(epoch)
        ref_name = pre_claim_ref_name(safe_epic, safe_card, ep)
        proc = _git_run(primary_root, ["rev-parse", "--verify", "--quiet", f"{ref_name}^{{commit}}"])
        if proc is None or proc.returncode != 0:
            return None
        sha = proc.stdout.strip()
        return sha or None

    refs = _list_card_pre_claim_refs(primary_root, safe_epic, safe_card)
    if not refs:
        return None
    _ep, _ref_name, sha = refs[-1]
    return sha or None


def cleanup_pre_claim_refs(
    repo_root: Path | str,
    epic_id: str,
    card_id: str,
    keep_latest: int = 0,
) -> int:
    """Delete pre-claim Git refs for ``epic_id/card_id``, optionally retaining newest ``keep_latest``."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    if isinstance(keep_latest, bool) or not isinstance(keep_latest, int) or keep_latest < 0:
        raise ValueError(f"keep_latest must be a non-negative integer, got {keep_latest!r}")

    primary_root = _resolve_primary_root(repo_root)
    refs = _list_card_pre_claim_refs(primary_root, safe_epic, safe_card)
    if not refs:
        return 0
    to_delete = refs if keep_latest == 0 else refs[:-keep_latest]
    deleted = 0
    for _ep, ref_name, _sha in to_delete:
        proc = _git_run(primary_root, ["update-ref", "-d", ref_name])
        if proc is not None and proc.returncode == 0:
            deleted += 1
    return deleted


def strip_host_paths(text: str | None) -> str:
    """Strip macOS/Linux/Windows local user home directory prefixes from text."""
    if not text:
        return ""
    out = _HOST_HOME_POSIX_RE.sub("[HOST_HOME]", str(text))
    out = _HOST_HOME_WIN_RE.sub("[HOST_HOME]", out)
    return out


def redact_secret_text(text: str | None) -> tuple[str, int]:
    """Delegate inline secret redaction to ``cns_diff.redact_diff_text()``."""
    return cns_diff.redact_diff_text(text)


def compute_secret_safe_diffstat(
    worktree_path: Path | str,
    base_ref: str = "HEAD",
) -> dict[str, Any]:
    """Compute strictly count-only diffstat with ZERO filenames, paths, or raw diff hunks."""
    empty = {
        "files_changed": 0,
        "insertions": 0,
        "deletions": 0,
        "untracked_files": 0,
        "one_line": "diffstat: 0 files changed, +0/-0",
    }
    if worktree_path is None:
        return empty
    raw_wt = str(worktree_path).strip()
    if not raw_wt or _has_control_chars(raw_wt):
        return empty
    clean_base = str(base_ref or "HEAD").strip()
    if not clean_base or _has_control_chars(clean_base) or clean_base.startswith("-"):
        return empty

    wt = _realpath_path(raw_wt)
    if not wt.is_dir():
        return empty
    probe = _git_run(wt, ["rev-parse", "--is-inside-work-tree"])
    if probe is None or probe.returncode != 0 or probe.stdout.strip().lower() != "true":
        return empty

    has_target = False
    if clean_base == "HEAD":
        has_target = _has_git_head(wt)
    else:
        chk = _git_run(wt, ["rev-parse", "--verify", "--quiet", f"{clean_base}^{{commit}}"])
        has_target = bool(chk is not None and chk.returncode == 0)

    numstat_args = (
        ["-c", "core.quotepath=false", "diff", "--numstat", "-z", clean_base]
        if has_target
        else ["-c", "core.quotepath=false", "diff", "--numstat", "-z", "--cached"]
    )
    ns_proc = _git_run(wt, numstat_args, text=False)

    tracked_files: set[str] = set()
    insertions = 0
    deletions = 0
    if ns_proc is not None and ns_proc.returncode == 0 and ns_proc.stdout:
        tokens = ns_proc.stdout.decode("utf-8", errors="replace").split("\x00")
        idx = 0
        while idx < len(tokens):
            tok = tokens[idx]
            idx += 1
            if not tok:
                continue
            parts = tok.split("\t", 2)
            if len(parts) != 3:
                continue
            add_s, rem_s, path_s = parts
            if path_s == "":
                if idx + 1 < len(tokens):
                    path_s = tokens[idx + 1]
                    idx += 2
                else:
                    break
            norm = _strip_dot_slash(path_s)
            if not norm or _is_protected_eos_path(norm):
                continue
            tracked_files.add(norm)
            if add_s != "-" and rem_s != "-":
                try:
                    insertions += max(0, int(add_s or 0))
                    deletions += max(0, int(rem_s or 0))
                except ValueError:
                    pass

    status_ok, untracked_list = _list_untracked_files(wt)
    untracked_count = len(untracked_list) if status_ok else 0
    files_changed = len(tracked_files) + untracked_count
    noun = "file" if files_changed == 1 else "files"
    one_line = f"diffstat: {files_changed} {noun} changed, +{insertions}/-{deletions}"
    return {
        "files_changed": files_changed,
        "insertions": insertions,
        "deletions": deletions,
        "untracked_files": untracked_count,
        "one_line": one_line,
    }


def _truncate_utf8_bytes(text: str, max_bytes: int, suffix: str = "") -> tuple[str, bool]:
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return (text, False)
    suffix_bytes = suffix.encode("utf-8")
    budget = max(0, max_bytes - len(suffix_bytes))
    clipped = encoded[:budget].decode("utf-8", errors="ignore").rstrip()
    return (clipped + suffix, True)


def _read_bounded_verify_log_tail(
    verify_log_path: Path | str | None,
    *,
    primary_root: Path,
    wt_path: Path,
) -> tuple[str, int]:
    if verify_log_path is None:
        return ("", 0)
    raw = str(verify_log_path).strip()
    if not raw or _has_control_chars(raw):
        return ("", 0)
    cand = Path(raw).expanduser()
    if not cand.is_absolute():
        cand = primary_root / cand
    if cand.is_symlink():
        return ("", 0)
    resolved = _realpath_path(cand)
    if not (resolved.is_relative_to(primary_root) or resolved.is_relative_to(wt_path)):
        return ("", 0)
    if not resolved.is_file():
        return ("", 0)
    try:
        text = resolved.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ("", 0)
    lines = text.splitlines()[-MAX_VERIFY_LOG_TAIL_LINES:]
    joined = "\n".join(lines)
    sanitized = cns_security.sanitize_untrusted_text(joined)
    redacted, red_count = redact_secret_text(sanitized)
    stripped = strip_host_paths(redacted)
    bounded, _ = _truncate_utf8_bytes(stripped, MAX_VERIFY_LOG_TAIL_BYTES)
    return (bounded, red_count)


def _sanitize_retry_loop_info(retry_loop_info: dict[str, Any] | None) -> tuple[dict[str, Any] | None, int]:
    if not isinstance(retry_loop_info, dict) or not retry_loop_info:
        return (None, 0)
    out: dict[str, Any] = {}
    total_red = 0
    for key, val in retry_loop_info.items():
        clean_key = cns_security.sanitize_untrusted_text(str(key))[:64]
        if isinstance(val, (bool, int, float)) or val is None:
            out[clean_key] = val
        else:
            s_val = cns_security.sanitize_untrusted_text(str(val))
            red_val, n_red = redact_secret_text(s_val)
            total_red += n_red
            out[clean_key] = strip_host_paths(red_val)[:280]
    return (out, total_red)


def _collect_bounded_patch(
    wt_path: Path,
    dirty_diff: dict[str, Any],
) -> tuple[str, int, bool, list[str], int]:
    """Build a bounded, secret-redacted, host-path-stripped patch from tracked + untracked changes."""
    proc = _git_run(
        wt_path,
        ["-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        text=False,
    )
    entries = _parse_status_porcelain_z(proc.stdout or b"", include_internal=False) if (proc and proc.returncode == 0) else []
    has_head = _has_git_head(wt_path)

    non_sensitive_files: list[str] = []
    sensitive_count = 0
    total_redactions = 0
    sections: list[str] = []

    preview_by_path: dict[str, list[str]] = {}
    for fobj in dirty_diff.get("files") or []:
        if isinstance(fobj, dict) and fobj.get("path"):
            preview_by_path[str(fobj["path"])] = list(fobj.get("diff_lines") or [])

    for xy, rel_path in entries:
        if cns_diff.is_sensitive_path(rel_path):
            sensitive_count += 1
            total_redactions += 1
            sections.append(f"diff --git a/{rel_path} b/{rel_path}\n{cns_diff.SENSITIVE_FILE_MARKER}")
            continue

        non_sensitive_files.append(rel_path)
        if xy == "??":
            lines = preview_by_path.get(rel_path)
            if lines is None:
                cand = wt_path / rel_path
                if cand.is_symlink():
                    lines = [cns_diff.SYMLINK_FILE_MARKER]
                elif cand.is_file():
                    try:
                        raw = cand.read_bytes()[: cns_diff.MAX_UNTRACKED_PREVIEW_BYTES]
                        if b"\x00" in raw:
                            lines = [cns_diff.BINARY_FILE_MARKER]
                        else:
                            txt = raw.decode("utf-8", errors="replace")
                            red_txt, n_red = redact_secret_text(txt)
                            total_redactions += n_red
                            body = red_txt.splitlines()
                            lines = [
                                "--- /dev/null",
                                f"+++ b/{rel_path}",
                                f"@@ -0,0 +1,{len(body)} @@",
                                *(f"+{ln}" for ln in body),
                            ]
                    except OSError:
                        lines = []
                else:
                    lines = []
            sec_text = f"diff --git a/{rel_path} b/{rel_path}\n" + "\n".join(lines)
            red_sec, n_red = redact_secret_text(sec_text)
            total_redactions += n_red
            sections.append(strip_host_paths(red_sec))
        else:
            diff_args = (
                ["diff", "--no-color", "-U3", "HEAD", "--", rel_path]
                if has_head
                else ["diff", "--no-color", "-U3", "--cached", "--", rel_path]
            )
            d_proc = _git_run(wt_path, diff_args, text=False)
            if d_proc is None or d_proc.returncode != 0:
                continue
            raw_bytes = d_proc.stdout or b""
            if b"\x00" in raw_bytes:
                sections.append(f"diff --git a/{rel_path} b/{rel_path}\n{cns_diff.BINARY_FILE_MARKER}")
                continue
            raw_text = raw_bytes.decode("utf-8", errors="replace")
            if not raw_text.strip():
                continue
            red_txt, n_red = redact_secret_text(raw_text)
            total_redactions += n_red
            sections.append(strip_host_paths(red_txt.rstrip()))

    combined = "\n".join(s for s in sections if s)
    if combined:
        combined += "\n"
    bounded, was_truncated = _truncate_utf8_bytes(
        combined,
        MAX_DIFF_BYTES,
        suffix=f"\n... [PATCH TRUNCATED AT {MAX_DIFF_BYTES} BYTES]\n",
    )
    return (bounded, total_redactions, was_truncated, non_sensitive_files, sensitive_count)


def format_negative_memory_entry(
    epoch: int,
    branch: str | None,
    base_ref: str | None,
    files_touched: list[str] | tuple[str, ...] | None,
    failure_category: str,
    reason: str,
    diffstat_line: str = "",
    *,
    repo_root: Path | str | None = None,
) -> str:
    """Format a single secret-safe, bounded Negative Memory Markdown entry."""
    ep = _validate_epoch(epoch)
    raw_cat = str(failure_category or "manual_rewind").strip().lower()
    cat = raw_cat if raw_cat in VALID_FAILURE_CATEGORIES else "manual_rewind"

    def _clean_short(val: str | None, default: str, limit: int = 80) -> str:
        s = cns_security.sanitize_untrusted_text(str(val or ""))
        s, _ = redact_secret_text(s)
        s = strip_host_paths(s)
        s = " ".join(s.replace("`", "").split())
        if not s:
            return default
        return s[:limit]

    clean_branch = _clean_short(branch, "(detached)", limit=80)
    clean_base = _clean_short(base_ref, "(unknown)", limit=64)

    raw_reason = cns_security.sanitize_untrusted_text(str(reason or ""))
    raw_reason, _ = redact_secret_text(raw_reason)
    raw_reason = strip_host_paths(raw_reason)
    if repo_root is not None:
        resolved_root = str(_realpath_path(repo_root))
        if len(resolved_root) > 3:
            raw_reason = raw_reason.replace(resolved_root, "[REPO_ROOT]")
    clean_reason = " ".join(raw_reason.split())
    if not clean_reason:
        clean_reason = "No reason provided"
    if len(clean_reason) > MAX_NEGATIVE_MEMORY_REASON_CHARS:
        clean_reason = clean_reason[: MAX_NEGATIVE_MEMORY_REASON_CHARS - 3].rstrip() + "..."

    safe_files: list[str] = []
    seen_files: set[str] = set()
    for raw_f in files_touched or []:
        if raw_f is None:
            continue
        f_str = str(raw_f).strip()
        if not f_str or _has_control_chars(f_str):
            continue
        f_posix = f_str.replace("\\", "/")
        if f_posix.startswith("/") or f_posix.startswith("~") or re.match(r"^[A-Za-z]:/", f_posix):
            continue
        norm = _strip_dot_slash(f_posix)
        if not norm or ".." in PurePosixPath(norm).parts:
            continue
        if cns_diff.is_sensitive_path(norm) or _is_protected_eos_path(norm):
            continue
        norm_clean = cns_security.sanitize_untrusted_text(norm).replace("`", "").replace("\n", "")
        if norm_clean and norm_clean not in seen_files:
            seen_files.add(norm_clean)
            safe_files.append(norm_clean)

    total_safe = len(safe_files)
    shown_files = safe_files[:MAX_NEGATIVE_MEMORY_FILES]
    if shown_files:
        files_part = f"files ({len(shown_files)}/{total_safe}): {', '.join(f'`{p}`' for p in shown_files)}"
        if total_safe > len(shown_files):
            files_part += f" (+{total_safe - len(shown_files)} more)"
    else:
        files_part = "files: none"

    diffstat_part = ""
    if diffstat_line:
        clean_ds = cns_security.sanitize_untrusted_text(str(diffstat_line))
        clean_ds, _ = redact_secret_text(clean_ds)
        clean_ds = strip_host_paths(clean_ds)
        clean_ds = " ".join(clean_ds.split())[:120]
        if clean_ds:
            diffstat_part = f" | {clean_ds}"

    entry = (
        f"- **Epoch {ep}** (`{cat}`, branch `{clean_branch}`, base `{clean_base}`): "
        f"{clean_reason} | {files_part}{diffstat_part}"
    )

    violations = cns_site.check_public_secret_hygiene(entry, repo_root=repo_root)
    if violations:
        return f"- **Epoch {ep}** (`{cat}`): [REDACTED — see local .eos-local/attempts/ for details]"
    return entry


def upsert_negative_memory_section(
    card_text: str,
    entry_md: str,
    max_entries: int = DEFAULT_MAX_NEGATIVE_MEMORY_ENTRIES,
) -> str:
    """Idempotently insert/append ``entry_md`` under ``## Prior Attempt Summary (Do Not Repeat)``."""
    clean_entry = str(entry_md or "").strip()
    if not clean_entry:
        return card_text
    if not clean_entry.startswith(("- ", "* ")):
        clean_entry = f"- {clean_entry}"
    cap = max(0, int(max_entries))

    normalized = str(card_text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")

    section_start: int | None = None
    section_end: int | None = None
    history_start: int | None = None
    in_fence = False
    fence_marker = ""

    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
                fence_marker = ""
            continue
        if in_fence:
            continue

        if section_start is not None and section_end is None and _H2_HEADING_RE.match(line):
            section_end = idx
        if section_start is None and _NEGATIVE_MEMORY_HEADING_RE.match(line):
            section_start = idx
        elif history_start is None and _HISTORY_HEADING_RE.match(line):
            history_start = idx

    if section_start is not None:
        if section_end is None:
            section_end = len(lines)
        existing_block = lines[section_start + 1 : section_end]
        existing_entries = [ln.strip() for ln in existing_block if ln.strip().startswith(("- ", "* "))]
        if clean_entry not in existing_entries:
            existing_entries.append(clean_entry)
        kept_entries = existing_entries[-cap:] if cap > 0 else []
        new_section = [NEGATIVE_MEMORY_HEADING, "", *kept_entries, ""]
        updated_lines = lines[:section_start] + new_section + lines[section_end:]
    else:
        kept_entries = [clean_entry] if cap > 0 else []
        new_section = [NEGATIVE_MEMORY_HEADING, "", *kept_entries, ""]
        if history_start is not None:
            before = lines[:history_start]
            while before and not before[-1].strip():
                before.pop()
            updated_lines = [*before, "", *new_section, *lines[history_start:]]
        else:
            trimmed = list(lines)
            while trimmed and not trimmed[-1].strip():
                trimmed.pop()
            updated_lines = [*trimmed, "", *new_section[:-1]]

    result = "\n".join(updated_lines).rstrip() + "\n"
    return result


def is_private_card_context(
    card_meta: dict[str, Any] | None,
    *,
    repo_root: Path | str | None = None,
    epic_root: Path | str | None = None,
) -> bool:
    """Return True if Negative Memory must stay strictly local and never enter tracked card Markdown."""
    meta = card_meta if isinstance(card_meta, dict) else {}
    vis = str(meta.get("visibility") or "").strip().lower()
    if vis == "private" or bool(meta.get("private")):
        return True
    if repo_root is not None:
        try:
            if cns_privacy.card_matches_private_policy(card_meta=meta, repo_root=repo_root):
                return True
            if epic_root is not None and cns_privacy.is_epic_in_private_stream(repo_root, epic_root):
                return True
        except Exception:  # noqa: BLE001
            # Fail closed on privacy check errors for safety.
            return True
    return False


def apply_negative_memory_to_card_text(
    card_text: str,
    card_meta: dict[str, Any] | None,
    entry_md: str,
    *,
    repo_root: Path | str | None = None,
    epic_root: Path | str | None = None,
    max_entries: int = DEFAULT_MAX_NEGATIVE_MEMORY_ENTRIES,
) -> tuple[str, bool]:
    """Update ``card_text`` with Negative Memory only when the card is NOT private."""
    if is_private_card_context(card_meta, repo_root=repo_root, epic_root=epic_root):
        return (card_text, False)
    updated = upsert_negative_memory_section(card_text, entry_md, max_entries=max_entries)
    return (updated, updated != card_text)


def archive_failed_attempt(
    primary_root: Path | str,
    worktree_path: Path | str,
    epic_id: str,
    card_id: str,
    epoch: int,
    reason: str = "",
    failure_category: str = "manual_rewind",
    verify_log_path: Path | str | None = None,
    retry_loop_info: dict[str, Any] | None = None,
    decision_rejection_reason: str = "",
) -> dict[str, Any]:
    """Collect and atomically archive dirty diff, patch, verify log tail, and Negative Memory at ``0o600``."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    ep = _validate_epoch(epoch)

    resolved_primary = _resolve_primary_root(primary_root)
    raw_wt = str(worktree_path or "").strip()
    if not raw_wt or _has_control_chars(raw_wt):
        return {
            "ok": False,
            "archived": False,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "error": f"Invalid worktree_path: {worktree_path!r}",
        }
    if not cns_diff.is_path_inside_worktree_boundary(resolved_primary, raw_wt):
        return {
            "ok": False,
            "archived": False,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "error": f"worktree_path is outside worktree boundary: {worktree_path!r}",
        }
    wt_cand = Path(raw_wt).expanduser()
    if not wt_cand.is_absolute():
        wt_cand = resolved_primary / wt_cand
    wt_path = _realpath_path(wt_cand)
    if not wt_path.is_dir():
        return {
            "ok": False,
            "archived": False,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "error": f"Worktree directory does not exist: {wt_path}",
        }

    branch = _git_current_branch(wt_path)
    base_ref_sha = resolve_pre_claim_ref(resolved_primary, safe_epic, safe_card, epoch=ep)
    if not base_ref_sha and _has_git_head(wt_path):
        hp = _git_run(wt_path, ["rev-parse", "--verify", "--quiet", "HEAD"])
        if hp is not None and hp.returncode == 0:
            base_ref_sha = hp.stdout.strip() or None

    dirty_diff = cns_diff.collect_card_dirty_diff(
        resolved_primary,
        epic_id=safe_epic,
        card_id=safe_card,
        card_meta={"worktree": str(wt_path), "branch": branch, "claim_epoch": ep},
    )
    patch_text, patch_redactions, patch_truncated, non_sensitive_files, sensitive_count = _collect_bounded_patch(
        wt_path, dirty_diff
    )
    verify_tail, verify_redactions = _read_bounded_verify_log_tail(
        verify_log_path,
        primary_root=resolved_primary,
        wt_path=wt_path,
    )
    clean_retry_info, retry_redactions = _sanitize_retry_loop_info(retry_loop_info)
    diffstat = compute_secret_safe_diffstat(wt_path, base_ref="HEAD")

    raw_cat = str(failure_category or "manual_rewind").strip().lower()
    clean_category = raw_cat if raw_cat in VALID_FAILURE_CATEGORIES else "manual_rewind"

    combined_reason = str(reason or "").strip()
    clean_rej = str(decision_rejection_reason or "").strip()
    if clean_rej:
        rej_tag = f"Decision rejected: {clean_rej}"
        combined_reason = f"{combined_reason}; {rej_tag}" if combined_reason else rej_tag

    sanitized_reason = cns_security.sanitize_untrusted_text(combined_reason)
    sanitized_reason, reason_redactions = redact_secret_text(sanitized_reason)
    sanitized_reason = strip_host_paths(sanitized_reason)
    sanitized_reason = " ".join(sanitized_reason.split())[:MAX_NEGATIVE_MEMORY_REASON_CHARS]

    sanitized_rej = cns_security.sanitize_untrusted_text(clean_rej)
    sanitized_rej, rej_redactions = redact_secret_text(sanitized_rej)
    sanitized_rej = strip_host_paths(sanitized_rej)
    sanitized_rej = " ".join(sanitized_rej.split())[:MAX_NEGATIVE_MEMORY_REASON_CHARS]

    total_redactions = (
        int(dirty_diff.get("redaction_count") or 0)
        + patch_redactions
        + verify_redactions
        + retry_redactions
        + reason_redactions
        + rej_redactions
    )

    neg_entry_md = format_negative_memory_entry(
        epoch=ep,
        branch=branch,
        base_ref=base_ref_sha,
        files_touched=non_sensitive_files,
        failure_category=clean_category,
        reason=sanitized_reason,
        diffstat_line=diffstat["one_line"],
        repo_root=resolved_primary,
    )

    try:
        json_path = _attempt_json_path(resolved_primary, safe_epic, safe_card, ep)
        patch_path = _attempt_patch_path(resolved_primary, safe_epic, safe_card, ep)
        attempts_root = json_path.parent
        resolved_attempts = _realpath_path(attempts_root) if attempts_root.exists() else attempts_root
        expected_parent = _attempts_dir(resolved_primary, safe_epic, safe_card)
        if attempts_root.exists() and (attempts_root.is_symlink() or resolved_attempts != expected_parent):
            raise ValueError(f"Attempts directory escapes expected path: {attempts_root}")

        local_name = expected_parent.parent.parent.name
        patch_rel = f"{local_name}/attempts/{safe_epic}/{safe_card}/{patch_path.name}"
        json_rel = f"{local_name}/attempts/{safe_epic}/{safe_card}/{json_path.name}"

        record: dict[str, Any] = {
            "version": 1,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "archived_at": _utc_iso(),
            "worktree": str(wt_path),
            "branch": branch,
            "base_ref": base_ref_sha,
            "failure_category": clean_category,
            "reason": sanitized_reason,
            "decision_rejection_reason": sanitized_rej,
            "files_touched": non_sensitive_files[:25],
            "sensitive_files_count": sensitive_count,
            "diffstat": diffstat,
            "patch_path": str(patch_path),
            "patch_rel_path": patch_rel,
            "patch_bytes": len(patch_text.encode("utf-8")),
            "patch_truncated": patch_truncated,
            "redaction_count": total_redactions,
            "verify_log_tail": verify_tail,
            "retry_loop_info": clean_retry_info,
            "negative_memory_entry": neg_entry_md,
            "dirty_diff_summary": {
                "ok": bool(dirty_diff.get("ok")),
                "decision": str(dirty_diff.get("decision") or ""),
                "total_files": int(dirty_diff.get("total_files") or 0),
                "shown_files": int(dirty_diff.get("shown_files") or 0),
                "truncated": bool(dirty_diff.get("truncated")),
                "redaction_count": int(dirty_diff.get("redaction_count") or 0),
            },
        }

        atomic_write_text(patch_path, patch_text, encoding="utf-8", mode=0o600)
        atomic_write_json(json_path, record, mode=0o600)
    except (OSError, ValueError, TypeError) as exc:
        return {
            "ok": False,
            "archived": False,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "error": str(exc),
        }

    if not json_path.is_file() or not patch_path.is_file():
        return {
            "ok": False,
            "archived": False,
            "epic_id": safe_epic,
            "card_id": safe_card,
            "claim_epoch": ep,
            "error": "Archive verification failed: expected .json and .patch files missing after write",
        }

    return {
        "ok": True,
        "archived": True,
        "epic_id": safe_epic,
        "card_id": safe_card,
        "claim_epoch": ep,
        "json_path": str(json_path),
        "patch_path": str(patch_path),
        "json_rel_path": json_rel,
        "patch_rel_path": patch_rel,
        "diffstat": diffstat,
        "files_touched": non_sensitive_files,
        "redaction_count": total_redactions,
        "negative_memory_entry": neg_entry_md,
        "record": record,
    }


def _archive_files_exist(primary_root: Path, safe_epic: str, safe_card: str, epoch: int) -> bool:
    try:
        jp = _attempt_json_path(primary_root, safe_epic, safe_card, epoch)
        pp = _attempt_patch_path(primary_root, safe_epic, safe_card, epoch)
    except ValueError:
        return False
    return jp.is_file() and not jp.is_symlink() and pp.is_file() and not pp.is_symlink()


def _load_pre_claim_untracked_manifest(
    primary_root: Path,
    safe_epic: str,
    safe_card: str,
    epoch: int,
) -> tuple[bool, set[str]]:
    try:
        mpath = _pre_claim_manifest_path(primary_root, safe_epic, safe_card, epoch)
    except ValueError:
        return (False, set())
    if not mpath.is_file() or mpath.is_symlink():
        return (False, set())
    resolved = _realpath_path(mpath)
    expected_dir = _realpath_path(mpath.parent)
    if not resolved.is_relative_to(expected_dir):
        return (False, set())
    try:
        data = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return (False, set())
    if not isinstance(data, dict) or not isinstance(data.get("untracked_files"), list):
        return (False, set())
    pre_existing: set[str] = set()
    for item in data["untracked_files"]:
        if isinstance(item, str) and item.strip():
            pre_existing.add(_strip_dot_slash(item.strip()))
    return (True, pre_existing)


def _prune_empty_parents(start_dir: Path, *, stop_at: Path) -> None:
    cur = start_dir
    while cur != stop_at and cur.is_relative_to(stop_at):
        if cur.is_symlink() or _is_protected_eos_path(cur.relative_to(stop_at).as_posix()):
            break
        try:
            cur.rmdir()
        except OSError:
            break
        cur = cur.parent


def reset_worktree_to_pre_claim(
    primary_root: Path | str,
    worktree_path: Path | str,
    pre_claim_ref: str,
    epic_id: str,
    card_id: str,
    epoch: int,
    gate_decision: str,
    allow_primary_reset: bool = False,
) -> dict[str, Any]:
    """Reset worktree to ``pre_claim_ref`` post-archive and safely clean only post-claim untracked files."""
    if gate_decision not in ("allow_rewind_clean", "allow_rewind_archived"):
        return {
            "ok": False,
            "reset": False,
            "decision": gate_decision,
            "error": f"Rewind blocked by gate decision: {gate_decision}",
        }

    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    ep = _validate_epoch(epoch)

    resolved_primary = _resolve_primary_root(primary_root)
    raw_wt = str(worktree_path or "").strip()
    if not raw_wt or _has_control_chars(raw_wt):
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_outside_worktree_boundary",
            "error": f"Invalid worktree_path: {worktree_path!r}",
        }
    if not cns_diff.is_path_inside_worktree_boundary(resolved_primary, raw_wt):
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_outside_worktree_boundary",
            "error": f"worktree_path is outside worktree boundary: {worktree_path!r}",
        }

    wt_cand = Path(raw_wt).expanduser()
    if not wt_cand.is_absolute():
        wt_cand = resolved_primary / wt_cand
    resolved_wt = _realpath_path(wt_cand)
    if not resolved_wt.is_dir():
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_outside_worktree_boundary",
            "error": f"Worktree directory does not exist: {resolved_wt}",
        }

    top_proc = _git_run(resolved_wt, ["rev-parse", "--show-toplevel"])
    if top_proc is None or top_proc.returncode != 0 or not top_proc.stdout.strip():
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_outside_worktree_boundary",
            "error": f"Cannot resolve git toplevel for worktree: {resolved_wt}",
        }
    wt_toplevel = _realpath_path(top_proc.stdout.strip())
    if not wt_toplevel.is_dir() or not cns_diff.is_path_inside_worktree_boundary(resolved_primary, wt_toplevel):
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_outside_worktree_boundary",
            "error": f"worktree toplevel is outside worktree boundary: {wt_toplevel}",
        }

    if not bool(allow_primary_reset) and (
        wt_toplevel == resolved_primary or resolved_wt.is_relative_to(resolved_primary)
    ):
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_primary_checkout_reset",
            "error": "Refusing to reset primary checkout without allow_primary_reset=True",
        }

    clean_ref = str(pre_claim_ref or "").strip()
    if not clean_ref or _has_control_chars(clean_ref) or clean_ref.startswith("-"):
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_missing_checkpoint_ref",
            "error": f"Invalid pre_claim_ref: {pre_claim_ref!r}",
        }
    rev_proc = _git_run(wt_toplevel, ["rev-parse", "--verify", "--quiet", f"{clean_ref}^{{commit}}"])
    if rev_proc is None or rev_proc.returncode != 0 or not rev_proc.stdout.strip():
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_missing_checkpoint_ref",
            "error": f"Missing checkpoint ref: {pre_claim_ref!r}",
        }
    resolved_sha = rev_proc.stdout.strip()
    if not _SHA_HEX_RE.fullmatch(resolved_sha):
        return {
            "ok": False,
            "reset": False,
            "decision": "deny_missing_checkpoint_ref",
            "error": f"Unexpected commit SHA from git rev-parse: {resolved_sha!r}",
        }

    # Verify archive existence before any destructive reset if dirty work is present or gate requires archive.
    archive_ok = _archive_files_exist(resolved_primary, safe_epic, safe_card, ep)
    if gate_decision == "allow_rewind_archived" and not archive_ok:
        return {
            "ok": False,
            "reset": False,
            "decision": "block_unarchived_dirty_work",
            "error": "Refusing reset: archive files missing for dirty worktree",
        }
    if gate_decision == "allow_rewind_clean" and _has_dirty_work(wt_toplevel) and not archive_ok:
        return {
            "ok": False,
            "reset": False,
            "decision": "block_unarchived_dirty_work",
            "error": "Refusing reset: worktree became dirty without an archive",
        }

    reset_proc = _git_run(wt_toplevel, ["reset", "--hard", resolved_sha])
    if reset_proc is None or reset_proc.returncode != 0:
        err = reset_proc.stderr.strip() if reset_proc is not None else "git reset --hard failed"
        return {
            "ok": False,
            "reset": False,
            "decision": gate_decision,
            "error": err or "git reset --hard failed",
        }

    manifest_found, pre_existing = _load_pre_claim_untracked_manifest(resolved_primary, safe_epic, safe_card, ep)
    status_ok, current_untracked = _list_untracked_files(wt_toplevel)

    removed_untracked: list[str] = []
    preserved_untracked: list[str] = []
    skipped_untracked: list[str] = []

    if not status_ok:
        preserved_untracked = []
    elif not manifest_found:
        # Legacy claim without manifest: never blindly destroy untracked files.
        preserved_untracked = list(current_untracked)
    else:
        for rel_path in current_untracked:
            if _is_protected_eos_path(rel_path):
                preserved_untracked.append(rel_path)
                continue
            if rel_path in pre_existing:
                preserved_untracked.append(rel_path)
                continue
            if (
                not rel_path
                or _has_control_chars(rel_path)
                or rel_path.startswith("/")
                or ".." in PurePosixPath(rel_path).parts
            ):
                skipped_untracked.append(rel_path)
                preserved_untracked.append(rel_path)
                continue

            cand = wt_toplevel / rel_path
            if _has_symlink_component(cand, stop_at=wt_toplevel):
                skipped_untracked.append(rel_path)
                preserved_untracked.append(rel_path)
                continue

            resolved_cand = _realpath_path(cand)
            if resolved_cand == wt_toplevel or not resolved_cand.is_relative_to(wt_toplevel):
                skipped_untracked.append(rel_path)
                preserved_untracked.append(rel_path)
                continue

            if cand.is_file() and not cand.is_symlink():
                try:
                    cand.unlink()
                    removed_untracked.append(rel_path)
                    _prune_empty_parents(cand.parent, stop_at=wt_toplevel)
                except OSError:
                    preserved_untracked.append(rel_path)
            else:
                preserved_untracked.append(rel_path)

    return {
        "ok": True,
        "reset": True,
        "decision": gate_decision,
        "worktree": str(wt_toplevel),
        "pre_claim_ref": clean_ref,
        "reset_sha": resolved_sha,
        "manifest_found": manifest_found,
        "removed_untracked": removed_untracked,
        "preserved_untracked": preserved_untracked,
        "skipped_untracked": skipped_untracked,
    }


def load_card_attempts(
    primary_root: Path | str,
    epic_id: str,
    card_id: str,
    include_patch: bool = False,
) -> list[dict[str, Any]]:
    """Load local attempt/rewind records for ``epic_id/card_id`` from ``.eos-local/attempts/``."""
    try:
        safe_epic = _sanitize_ref_component(epic_id, "epic_id")
        safe_card = _sanitize_ref_component(card_id, "card_id")
    except ValueError:
        return []

    resolved_primary = _resolve_primary_root(primary_root)
    try:
        attempts_dir = _attempts_dir(resolved_primary, safe_epic, safe_card)
    except ValueError:
        return []
    if not attempts_dir.is_dir() or attempts_dir.is_symlink():
        return []
    resolved_dir = _realpath_path(attempts_dir)
    expected_dir = _attempts_dir(resolved_primary, safe_epic, safe_card)
    if not resolved_dir.is_relative_to(expected_dir):
        return []

    records: list[tuple[int, dict[str, Any]]] = []
    for entry in sorted(resolved_dir.iterdir()):
        if not entry.is_file() or entry.is_symlink():
            continue
        m = _EPOCH_JSON_RE.fullmatch(entry.name)
        if not m:
            continue
        ep_num = int(m.group(1))
        resolved_entry = _realpath_path(entry)
        if not resolved_entry.is_relative_to(resolved_dir):
            continue
        try:
            data = json.loads(resolved_entry.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        rec = dict(data)
        if include_patch:
            patch_file = resolved_dir / f"epoch_{ep_num}.patch"
            patch_text = ""
            if patch_file.is_file() and not patch_file.is_symlink():
                res_patch = _realpath_path(patch_file)
                if res_patch.is_relative_to(resolved_dir):
                    try:
                        raw_patch = res_patch.read_text(encoding="utf-8", errors="replace")
                        red_patch, _ = redact_secret_text(raw_patch)
                        patch_text, _ = _truncate_utf8_bytes(strip_host_paths(red_patch), MAX_DIFF_BYTES)
                    except OSError:
                        patch_text = ""
            rec["patch_text"] = patch_text
        records.append((int(rec.get("claim_epoch") if isinstance(rec.get("claim_epoch"), int) else ep_num), rec))

    records.sort(key=lambda item: item[0])
    return [item[1] for item in records]


def invalidate_verify_receipt(
    verify_log_path: Path | str,
    *,
    epoch: int,
    primary_root: Path | str | None = None,
) -> bool:
    """Mark a pre-rewind ``verify-*.log`` receipt as ``INVALIDATED_BY_REWIND`` so it cannot pass ``gh check-pr``."""
    ep = _validate_epoch(epoch)
    cand = Path(verify_log_path).expanduser()
    if primary_root is not None and not cand.is_absolute():
        cand = _resolve_primary_root(primary_root) / cand
    if cand.is_symlink() or not cand.is_file():
        return False
    resolved = _realpath_path(cand)
    if primary_root is not None:
        resolved_primary = _realpath_path(primary_root)
        if not resolved.is_relative_to(resolved_primary):
            return False
    try:
        text = resolved.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False

    new_status = f"Status: INVALIDATED_BY_REWIND (epoch {ep})"
    if _STATUS_LINE_RE.search(text):
        updated = _STATUS_LINE_RE.sub(new_status, text, count=1)
    else:
        updated = f"{new_status}\n{text}"
    if "Rewound-At-Epoch:" not in updated:
        updated = updated.replace("\n\n", f"\nRewound-At-Epoch: {ep}\n\n", 1) if "\n\n" in updated else f"Rewound-At-Epoch: {ep}\n{updated}"

    atomic_write_text(resolved, updated, encoding="utf-8")
    return True


def invalidate_card_receipt_fields(*, new_epoch: int, rewound_at_epoch: int) -> dict[str, Any]:
    """Return card front-matter updates invalidating stale pre-rewind verification receipts."""
    return {
        "evidence_hashes": None,
        "rewound_at_epoch": _validate_epoch(rewound_at_epoch),
        "claim_epoch": _validate_epoch(new_epoch),
        "agent": None,
        "started": None,
        "claimed_at": None,
        "owner_pid": None,
    }


def record_rewind_usage_event(
    primary_root: Path | str,
    *,
    epic_id: str,
    card_id: str,
    actor: str = "",
    tokens: int = 0,
    cost_usd: float = 0.0,
    claim_epoch: int | None = None,
) -> dict[str, Any]:
    """Record a ``rework_rewind`` event in ``.eos-local/usage_ledger.json`` via ``cns_device``."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    resolved_primary = _resolve_primary_root(primary_root)
    kwargs: dict[str, Any] = {
        "kind": "rework_rewind",
        "card_uid": f"{safe_epic}/{safe_card}",
        "actor": str(actor or "").strip(),
        "tokens": tokens,
        "cost_usd": cost_usd,
    }
    params = inspect.signature(cns_device.record_usage_event).parameters
    if "attempt_outcome" in params:
        kwargs["attempt_outcome"] = "rework_rewind"
    if claim_epoch is not None and "claim_epoch" in params:
        kwargs["claim_epoch"] = _validate_epoch(claim_epoch)
    return cns_device.record_usage_event(resolved_primary, **kwargs)


def detect_unrecorded_human_commits(
    repo_root: Path | str,
    pre_claim_ref: str,
    branch_or_head: str = "HEAD",
    *,
    recorded_agent_commits: tuple[str, ...] | list[str] | set[str] = (),
    agent_emails: tuple[str, ...] | list[str] | set[str] = (),
) -> list[dict[str, str]]:
    """Inspect ``git log <pre_claim_ref>..<branch_or_head>`` for unrecorded human commits.

    Any commit in the range whose SHA is not in ``recorded_agent_commits`` (and whose
    author email is not in ``agent_emails``) is returned so the Human-Commit Guard
    can fail closed before any destructive branch rewind.
    """
    clean_base = str(pre_claim_ref or "").strip()
    clean_head = str(branch_or_head or "HEAD").strip()
    if (
        not clean_base
        or not clean_head
        or _has_control_chars(clean_base)
        or _has_control_chars(clean_head)
        or clean_base.startswith("-")
        or clean_head.startswith("-")
    ):
        return []
    target_dir = _realpath_path(repo_root)
    if not target_dir.is_dir():
        return []
    chk_base = _git_run(target_dir, ["rev-parse", "--verify", "--quiet", f"{clean_base}^{{commit}}"])
    chk_head = _git_run(target_dir, ["rev-parse", "--verify", "--quiet", f"{clean_head}^{{commit}}"])
    if chk_base is None or chk_base.returncode != 0 or chk_head is None or chk_head.returncode != 0:
        return []

    proc = _git_run(
        target_dir,
        ["log", "--format=%H%x00%an%x00%ae%x00%s", f"{clean_base}..{clean_head}"],
    )
    if proc is None or proc.returncode != 0:
        return []

    recorded_norm = {str(s).strip().lower() for s in (recorded_agent_commits or ()) if str(s).strip()}
    agent_email_norm = {str(e).strip().lower() for e in (agent_emails or ()) if str(e).strip()}
    out: list[dict[str, str]] = []
    for raw_ln in (proc.stdout or "").splitlines():
        if not raw_ln:
            continue
        parts = raw_ln.split("\x00", 3)
        sha = parts[0].strip() if len(parts) > 0 else ""
        author = parts[1].strip() if len(parts) > 1 else ""
        email = parts[2].strip() if len(parts) > 2 else ""
        subject = parts[3].strip() if len(parts) > 3 else ""
        if not sha:
            continue
        sha_low = sha.lower()
        if any(sha_low == rec or sha_low.startswith(rec) or rec.startswith(sha_low) for rec in recorded_norm):
            continue
        if email and email.lower() in agent_email_norm:
            continue
        out.append(
            {
                "sha": sha,
                "author": author,
                "email": email,
                "subject": subject,
            }
        )
    return out


def rewind_worktree(
    primary_root: Path | str,
    worktree_path: Path | str,
    epic_id: str,
    card_id: str,
    epoch: int,
    *,
    card_claimed: bool = True,
    reason: str = "",
    failure_category: str = "manual_rewind",
    verify_log_path: Path | str | None = None,
    retry_loop_info: dict[str, Any] | None = None,
    allow_primary_reset: bool = False,
    keep_worktree: bool = False,
    decision_rejection_reason: str = "",
    enforce_human_commit_guard: bool = False,
    recorded_agent_commits: tuple[str, ...] | list[str] | set[str] = (),
) -> dict[str, Any]:
    """Execute fail-closed Phase A (archive) + Phase B (gate & worktree reset)."""
    safe_epic = _sanitize_ref_component(epic_id, "epic_id")
    safe_card = _sanitize_ref_component(card_id, "card_id")
    ep = _validate_epoch(epoch)
    resolved_primary = _resolve_primary_root(primary_root)

    in_boundary = cns_diff.is_path_inside_worktree_boundary(resolved_primary, worktree_path)
    ref_name = pre_claim_ref_name(safe_epic, safe_card, ep)
    ref_sha = resolve_pre_claim_ref(resolved_primary, safe_epic, safe_card, epoch=ep)
    ref_exists = bool(ref_sha)

    wt_cand = Path(str(worktree_path or "")).expanduser()
    if not wt_cand.is_absolute():
        wt_cand = resolved_primary / wt_cand
    wt_resolved = _realpath_path(wt_cand) if in_boundary else wt_cand
    has_dirty = _has_dirty_work(wt_resolved) if (in_boundary and wt_resolved.is_dir()) else False

    if enforce_human_commit_guard and card_claimed and in_boundary and ref_exists and wt_resolved.is_dir():
        human_commits = detect_unrecorded_human_commits(
            wt_resolved,
            ref_name,
            "HEAD",
            recorded_agent_commits=recorded_agent_commits,
        )
        if human_commits:
            return {
                "ok": False,
                "decision": "conflict_human_work",
                "archived": False,
                "reset": False,
                "human_commits": human_commits,
                "archive": None,
                "reset_result": None,
                "decision_rejection_reason": str(decision_rejection_reason or "").strip(),
            }

    archive_res: dict[str, Any] | None = None
    dirty_archived_ok = False
    if card_claimed and in_boundary and ref_exists:
        archive_res = archive_failed_attempt(
            resolved_primary,
            wt_resolved,
            safe_epic,
            safe_card,
            ep,
            reason=reason,
            failure_category=failure_category,
            verify_log_path=verify_log_path,
            retry_loop_info=retry_loop_info,
            decision_rejection_reason=decision_rejection_reason,
        )
        dirty_archived_ok = bool(archive_res.get("ok"))

    gate_decision = evaluate_rewind_gate(
        card_claimed=card_claimed,
        worktree_in_boundary=in_boundary,
        ref_exists=ref_exists,
        has_dirty_work=has_dirty,
        dirty_archived_ok=dirty_archived_ok,
    )

    if gate_decision not in ("allow_rewind_clean", "allow_rewind_archived"):
        return {
            "ok": False,
            "decision": gate_decision,
            "archived": bool(archive_res and archive_res.get("ok")),
            "reset": False,
            "archive": archive_res,
            "reset_result": None,
            "decision_rejection_reason": str(decision_rejection_reason or "").strip(),
        }

    if keep_worktree:
        return {
            "ok": True,
            "decision": gate_decision,
            "archived": bool(archive_res and archive_res.get("ok")),
            "reset": False,
            "keep_worktree": True,
            "archive": archive_res,
            "reset_result": None,
            "decision_rejection_reason": str(decision_rejection_reason or "").strip(),
        }

    reset_res = reset_worktree_to_pre_claim(
        resolved_primary,
        wt_resolved,
        ref_name,
        safe_epic,
        safe_card,
        ep,
        gate_decision,
        allow_primary_reset=allow_primary_reset,
    )
    return {
        "ok": bool(reset_res.get("ok")),
        "decision": str(reset_res.get("decision") or gate_decision),
        "archived": bool(archive_res and archive_res.get("ok")),
        "reset": bool(reset_res.get("reset")),
        "archive": archive_res,
        "reset_result": reset_res,
        "decision_rejection_reason": str(decision_rejection_reason or "").strip(),
    }


__all__ = [
    "DEFAULT_MAX_NEGATIVE_MEMORY_ENTRIES",
    "MAX_DIFF_BYTES",
    "MAX_NEGATIVE_MEMORY_FILES",
    "MAX_NEGATIVE_MEMORY_REASON_CHARS",
    "MAX_VERIFY_LOG_TAIL_BYTES",
    "MAX_VERIFY_LOG_TAIL_LINES",
    "NEGATIVE_MEMORY_HEADING",
    "PRE_CLAIM_REF_PREFIX",
    "REWIND_GATE_DECISIONS",
    "VALID_FAILURE_CATEGORIES",
    "apply_negative_memory_to_card_text",
    "archive_failed_attempt",
    "cleanup_pre_claim_refs",
    "compute_secret_safe_diffstat",
    "detect_unrecorded_human_commits",
    "evaluate_rewind_gate",
    "format_negative_memory_entry",
    "invalidate_card_receipt_fields",
    "invalidate_verify_receipt",
    "is_private_card_context",
    "latest_pre_claim_ref_info",
    "load_card_attempts",
    "pre_claim_ref_name",
    "record_rewind_usage_event",
    "redact_secret_text",
    "reset_worktree_to_pre_claim",
    "resolve_pre_claim_ref",
    "rewind_worktree",
    "stamp_pre_claim_ref",
    "strip_host_paths",
    "upsert_negative_memory_section",
]
