"""Two-Tier Batch & Cross-Epic Preflight Coherence Gate (SwarmCNS v2.4.0, EPIC_039_PFL).

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config``) + sibling ``framework/`` modules only.
ZERO network imports, ZERO subprocesses in Tier 1 Light, ZERO nested locks, and strict
``PRIV-06`` pre-partitioning before dependency graph construction or receipt hashing.

Provides:
  - Pure 256-state finite evaluator ``evaluate_preflight_gate(...)`` (Lean 4 ``#74`` contract)
  - Fast ``< 200 ms`` Tier 1 Light & Tier 2 Deep ``run_preflight_check(...)``
  - Deterministic ``preflight_ok:<sha16>`` receipt computation & validation
  - Human-readable ``format_preflight_text(result)`` formatter
"""

from __future__ import annotations

from collections import defaultdict
import heapq
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat
import time
from typing import Any, Iterable, Mapping, Sequence

try:
    import yaml as _pyyaml
except ImportError:  # pragma: no cover - fallback to cns_config pure-stdlib YAML
    _pyyaml = None  # type: ignore[assignment]

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board  # type: ignore[no-redef]

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config  # type: ignore[no-redef]

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy  # type: ignore[no-redef]

try:
    import cns_secret_patterns
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_secret_patterns  # type: ignore[no-redef]

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security  # type: ignore[no-redef]


PREFLIGHT_SCHEMA_VERSION = 1

PREFLIGHT_DECISIONS: tuple[str, ...] = (
    "deny_privacy_partition_error",
    "allow_preflight_off",
    "allow_skipped",
    "allow_receipt_cached",
    "deny_hard_blocker",
    "deny_warning_strict",
    "allow_with_warnings",
    "allow_clean",
)

VALID_PREFLIGHT_MODES: tuple[str, ...] = ("light", "deep", "off")
VALID_BLOCK_ON_MODES: tuple[str, ...] = ("hard_only", "warn_only")

HARD_BLOCKER_CODES: tuple[str, ...] = (
    "PRIVACY_PARTITION_ERROR",
    "KILL_SWITCH_ACTIVE",
    "BOARD_PAUSED",
    "MISSING_PREREQUISITE",
    "CYCLIC_DEPENDENCY",
    "OWNS_PATHS_COLLISION",
    "BLOCKED_OR_AWAITING",
)

WARNING_CODES: tuple[str, ...] = (
    "CROSS_EPIC_MIX",
    "OUT_OF_SEQUENCE_EPIC",
    "FAST_FILED_OR_THIN_AC",
    "UNVETTED_DRAFT",
    "SHARED_ADDITIVE_OVERLAP",
    "READS_OWNS_OVERLAP",
    "UPSTREAM_UNVERIFIED_PREREQ",
)

_DONE_STATUSES: frozenset[str] = frozenset({"done", "complete", "completed", "shipped"})
_ARCHIVED_STATUSES: frozenset[str] = frozenset({"archived", "dropped", "rejected", "cancelled", "canceled"})
_EPIC_DONE_STATUSES: frozenset[str] = frozenset({"complete", "completed", "done", "shipped", "archived"})
_ACTIVE_CARD_STATUSES: frozenset[str] = frozenset({"todo", "in_progress", "blocked"})
_SCAN_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
        "venv",
        ".cns-worktrees",
        ".eos-worktrees",
        "examples",
        "_cns",
        "_eos",
    }
)
_EPIC_DIR_NAME_RE = re.compile(r"^EPIC_\d+(?:_|$)", re.IGNORECASE)
_RECEIPT_TOKEN_RE = re.compile(r"^preflight_ok:([0-9a-f]{16})$")
_STAGE_NUM_RE = re.compile(r"^S(\d+)$", re.IGNORECASE)
_HOME_TAIL_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+)(?=/|\b|$)")
_ACCEPTANCE_HEADING_RE = re.compile(r"^##\s+Acceptance\b", re.IGNORECASE)
_NEXT_H2_RE = re.compile(r"^##\s+")
_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_FAST_READ_BYTES = 4096
_MAX_FRONTMATTER_READ_BYTES = 65536
_YAML_C_LOADER = getattr(_pyyaml, "CSafeLoader", None) if _pyyaml is not None else None
_FORBIDDEN_SHARED_ADDITIVE_EXACT: frozenset[str] = frozenset({".", "*", "**", "**/*", "/", "~"})
_FORBIDDEN_SHARED_ADDITIVE_PREFIXES: tuple[str, ...] = (
    ".git",
    "_cns",
    "_eos",
    ".cns-local",
    ".eos-local",
    ".cns-board",
    ".eos-board",
)


class PreflightError(RuntimeError):
    """Base error for SwarmCNS preflight coherence gate operations."""


# ---------------------------------------------------------------------------
# 1. Pure 256-State Finite Gate (Lean 4 #74 Contract)
# ---------------------------------------------------------------------------


def evaluate_preflight_gate(
    privacy_partition_ok: bool,
    preflight_enabled: bool,
    skip_requested: bool,
    force_requested: bool,
    has_valid_receipt: bool,
    has_hard_blocker: bool,
    has_warning: bool,
    block_on_warnings: bool,
) -> dict[str, Any]:
    """Evaluate the 256-state pure finite preflight coherence gate (2^8 = 256 states).

    Deterministic fail-closed precedence:
      1. ``!privacy_partition_ok`` -> ``deny_privacy_partition_error`` (``allow=False``)
      2. ``!preflight_enabled`` -> ``allow_preflight_off`` (``allow=True``)
      3. ``skip_requested`` -> ``allow_skipped`` (``allow=True``)
      4. ``has_valid_receipt and not force_requested`` -> ``allow_receipt_cached`` (``allow=True``)
      5. ``has_hard_blocker`` -> ``deny_hard_blocker`` (``allow=False``)
      6. ``has_warning and block_on_warnings`` -> ``deny_warning_strict`` (``allow=False``)
      7. ``has_warning`` -> ``allow_with_warnings`` (``allow=True``)
      8. else -> ``allow_clean`` (``allow=True``)
    """
    if not bool(privacy_partition_ok):
        decision = "deny_privacy_partition_error"
        allow = False
    elif not bool(preflight_enabled):
        decision = "allow_preflight_off"
        allow = True
    elif bool(skip_requested):
        decision = "allow_skipped"
        allow = True
    elif bool(has_valid_receipt) and not bool(force_requested):
        decision = "allow_receipt_cached"
        allow = True
    elif bool(has_hard_blocker):
        decision = "deny_hard_blocker"
        allow = False
    elif bool(has_warning) and bool(block_on_warnings):
        decision = "deny_warning_strict"
        allow = False
    elif bool(has_warning):
        decision = "allow_with_warnings"
        allow = True
    else:
        decision = "allow_clean"
        allow = True

    return {
        "decision": decision,
        "allow": allow,
        "exit_code": 0 if allow else 2,
    }


# ---------------------------------------------------------------------------
# 2. Fast Lock-Free / Subprocess-Free Filesystem Helpers
# ---------------------------------------------------------------------------


def _resolve_primary_root_fast(repo_root: Path | str) -> Path:
    """Resolve primary repo root without spawning any ``git`` subprocess."""
    root = Path(repo_root).expanduser().resolve()
    if root.is_file():
        root = root.parent
    git_entry = root / ".git"
    try:
        if git_entry.is_symlink():
            return root
        if git_entry.is_file():
            raw = git_entry.read_text(encoding="utf-8", errors="replace")[:4096]
            first = raw.splitlines()[0].strip() if raw.splitlines() else ""
            if first.lower().startswith("gitdir:"):
                raw_gd = first[7:].strip()
                if raw_gd and "\x00" not in raw_gd and "\n" not in raw_gd:
                    gd = Path(raw_gd)
                    if not gd.is_absolute():
                        gd = root / gd
                    gd_res = Path(os.path.realpath(str(gd)))
                    cfile = gd_res / "commondir"
                    if cfile.is_file() and not cfile.is_symlink():
                        raw_cd = cfile.read_text(encoding="utf-8", errors="replace").strip()
                        if raw_cd and "\x00" not in raw_cd:
                            cd = Path(raw_cd)
                            if not cd.is_absolute():
                                cd = gd_res / cd
                            cd_res = Path(os.path.realpath(str(cd)))
                            if cd_res.name == ".git":
                                return cd_res.parent
    except OSError:
        return root
    return root


def _read_bounded_nofollow(path: Path, max_bytes: int = _FAST_READ_BYTES) -> tuple[bytes, int, int]:
    """Read up to ``max_bytes`` from a regular non-symlink file, returning ``(data, mtime_ns, size)``."""
    fd = os.open(str(path), os.O_RDONLY | _O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"Not a regular file: {path}")
        chunks: list[bytes] = []
        remaining = max_bytes
        while remaining > 0:
            chunk = os.read(fd, remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks), int(st.st_mtime_ns), int(st.st_size)
    finally:
        os.close(fd)


def _yaml_load_fast(yaml_text: str) -> dict[str, Any]:
    if not yaml_text.strip():
        return {}
    if _YAML_C_LOADER is not None and _pyyaml is not None:
        loaded = _pyyaml.load(yaml_text, Loader=_YAML_C_LOADER)
    else:
        loaded = cns_config.yaml_safe_load(yaml_text)
    return dict(loaded) if isinstance(loaded, dict) else {}


def _split_front_matter_text(text: str) -> tuple[str | None, str]:
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return "\n".join(lines[1:idx]), "\n".join(lines[idx + 1 :])
    return None, text


def _read_frontmatter_fast(path: Path) -> tuple[dict[str, Any], str, int, int]:
    """Read frontmatter + prefix body using a single 4 KiB syscall when possible."""
    raw, mtime_ns, size = _read_bounded_nofollow(path, _FAST_READ_BYTES)
    text = raw.decode("utf-8", errors="replace")
    fm_text, body = _split_front_matter_text(text)
    if fm_text is None and text.startswith("---") and size > _FAST_READ_BYTES:
        raw, mtime_ns, size = _read_bounded_nofollow(path, _MAX_FRONTMATTER_READ_BYTES)
        text = raw.decode("utf-8", errors="replace")
        fm_text, body = _split_front_matter_text(text)
    if fm_text is None:
        return {}, body, mtime_ns, size
    try:
        meta = _yaml_load_fast(fm_text)
    except Exception:
        meta = {}
    return meta, body, mtime_ns, size


def _coerce_str_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [raw]
    elif isinstance(raw, (list, tuple, set)):
        items = list(raw)
    else:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        s = str(item or "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _coerce_arg_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        return parts
    if isinstance(raw, (list, tuple, set)):
        out: list[str] = []
        for item in raw:
            s = str(item or "").strip()
            if s:
                out.append(s)
        return out
    return []


# ---------------------------------------------------------------------------
# 3. Lock-Free Board Pause & Kill-Switch Probes
# ---------------------------------------------------------------------------


def _probe_state_json_lockfree(
    root: Path,
    dir_candidates: tuple[str, ...],
    filename: str,
) -> tuple[bool, dict[str, Any] | None, str | None]:
    """Read ``<state_dir>/<filename>`` lock-free with symlink/escape checks.

    Returns ``(exists_or_error, parsed_dict, fail_closed_reason)``.
    """
    chosen_dir: Path | None = None
    for dname in dir_candidates:
        dcand = root / dname
        if os.path.islink(str(dcand)) or dcand.is_symlink():
            return True, None, f"Symlinked {dname} directory; fail-closed active"
        if dcand.is_dir():
            fcand = dcand / filename
            if os.path.islink(str(fcand)) or fcand.is_symlink():
                return True, None, f"Symlinked {dname}/{filename}; fail-closed active"
            if fcand.exists():
                chosen_dir = dcand
                break
            if chosen_dir is None:
                chosen_dir = dcand

    if chosen_dir is None:
        return False, None, None

    target = chosen_dir / filename
    if not target.exists():
        return False, None, None
    try:
        resolved = target.resolve()
        if not resolved.is_relative_to(root):
            return True, None, f"{filename} resolves outside repo root; fail-closed active"
        raw, _m, _s = _read_bounded_nofollow(target, 262144)
        text = raw.decode("utf-8", errors="strict")
    except (OSError, UnicodeDecodeError) as exc:
        return True, None, f"Unreadable {filename} ({exc}); fail-closed active"

    if not text.strip():
        return True, {}, None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return True, None, f"Corrupt {filename} ({exc}); fail-closed active"
    if not isinstance(data, dict):
        return True, None, f"Non-object {filename} ({type(data).__name__}); fail-closed active"
    return True, data, None


def _check_kill_switch_and_board_pause(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    ks_exists, ks_data, ks_err = _probe_state_json_lockfree(
        root, (".cns-local", ".eos-local"), "kill_switch.json"
    )
    if ks_err:
        ks_info = {"active": True, "reason": ks_err, "corrupted": True}
    elif ks_exists and ks_data is not None:
        ks_info = {
            "active": bool(ks_data.get("active", False)),
            "reason": str(ks_data.get("reason") or "kill-switch active").strip(),
            "corrupted": False,
        }
    else:
        ks_info = {"active": False, "reason": "", "corrupted": False}

    ctrl_exists, ctrl_data, ctrl_err = _probe_state_json_lockfree(
        root, (".cns-board", ".eos-board"), "control.json"
    )
    if ctrl_err:
        ctrl_info = {"paused": True, "reason": ctrl_err, "corrupted": True}
    elif ctrl_exists and ctrl_data is not None:
        ctrl_info = {
            "paused": bool(ctrl_data.get("paused", False)),
            "reason": str(ctrl_data.get("reason") or "board paused").strip(),
            "corrupted": False,
        }
    else:
        ctrl_info = {"paused": False, "reason": "", "corrupted": False}

    return ks_info, ctrl_info


# ---------------------------------------------------------------------------
# 4. Privacy Partitioning & Scrubbing (PRIV-06)
# ---------------------------------------------------------------------------


def _scrub_diagnostic_text(
    text: str,
    root: Path,
    private_tokens: Iterable[str],
    *,
    exclude_private: bool,
) -> str:
    out = cns_secret_patterns.redact_secrets(str(text or ""))
    out = _HOME_TAIL_RE.sub("[REDACTED]", out)
    try:
        home_str = str(Path.home())
    except Exception:
        home_str = ""
    if home_str and len(home_str) > 1:
        out = out.replace(home_str, "[REDACTED]")
    root_str = str(root)
    if root_str and root_str != "/":
        out = out.replace(root_str, ".")
    if exclude_private:
        ordered = sorted({str(tok) for tok in private_tokens if tok and len(str(tok)) >= 3}, key=len, reverse=True)
        for tok in ordered:
            out = out.replace(tok, "[REDACTED_PRIVATE]")
    return out


def _collect_private_scope_fast(
    root: Path,
) -> tuple[bool, dict[str, Any], list[dict[str, Any]], set[str], list[str], str | None]:
    """Load privacy policy & configured streams offline without running subprocesses."""
    try:
        policy = cns_privacy.load_privacy_policy(root)
        all_streams = list(cns_privacy._load_all_configured_streams(root))
    except cns_privacy.PrivacyPolicyError as exc:
        return False, {}, [], set(), [], str(exc)
    except Exception as exc:
        return False, {}, [], set(), [], f"Failed to load privacy partition: {exc}"

    priv_names: set[str] = set()
    priv_prefixes: list[str] = []
    seen_p: set[str] = set()

    def _add_pref(raw: str) -> None:
        norm = cns_board.normalize_owned_path(raw)
        if norm and norm not in seen_p:
            seen_p.add(norm)
            priv_prefixes.append(norm)

    priv_root = str(policy.get("private_storage_root") or cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT)
    for extra in (
        priv_root,
        ".cns-local/private",
        ".cns-local/streams",
        ".eos-local/private",
        ".eos-local/streams",
        "internal/private",
        "internal/founder-private",
    ):
        _add_pref(extra)

    for st in all_streams:
        if not isinstance(st, dict) or not bool(st.get("private", False)):
            continue
        sid = str(st.get("id") or st.get("name") or "").strip()
        if sid:
            priv_names.add(sid)
        for rp in cns_privacy._stream_paths(st, root):
            _add_pref(rp)
            cand_name = Path(rp).name
            if cand_name:
                priv_names.add(cand_name)

    return True, policy, all_streams, priv_names, priv_prefixes, None


def _rel_is_under_private_prefix(rel_posix: str, priv_prefixes: Sequence[str]) -> bool:
    norm = cns_board.normalize_owned_path(rel_posix)
    if not norm:
        return False
    for pref in priv_prefixes:
        if norm == pref or norm.startswith(pref + "/"):
            return True
    return False


def _is_meta_private(meta: Mapping[str, Any]) -> bool:
    if bool(meta.get("private", False)):
        return True
    raw_vis = meta.get("visibility")
    if raw_vis is True:
        return True
    vis = str(raw_vis or "").strip().lower()
    return vis in ("private", "local_private")


# ---------------------------------------------------------------------------
# 5. Fast Epic & Card Discovery (Tier 1 < 200ms)
# ---------------------------------------------------------------------------


def _safe_within_root(root: Path, cand: Path) -> bool:
    cur = cand
    while True:
        if cur.is_symlink() or os.path.islink(str(cur)):
            return False
        if cur == root or cur.parent == cur:
            break
        cur = cur.parent
    try:
        return Path(os.path.realpath(str(cand))).is_relative_to(root)
    except OSError:
        return False


def _discover_epic_dirs_fast(
    root: Path,
    *,
    all_streams: Sequence[Mapping[str, Any]],
    priv_prefixes: Sequence[str],
    exclude_private: bool,
) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()

    def _add(cand: Path) -> None:
        if not _safe_within_root(root, cand):
            return
        res = Path(os.path.realpath(str(cand)))
        if res in seen:
            return
        try:
            rel = res.relative_to(root).as_posix()
        except ValueError:
            rel = "."
        if exclude_private and rel != "." and _rel_is_under_private_prefix(rel, priv_prefixes):
            return
        seen.add(res)
        found.append(res)

    if any((root / m / "work").is_dir() or (root / m / "EPIC.md").is_file() for m in ("_cns", "_eos")):
        _add(root)

    base_rels: list[str] = ["specs", "internal/specs"]
    for st in all_streams:
        if not isinstance(st, dict):
            continue
        if exclude_private and bool(st.get("private", False)):
            continue
        for rp in cns_privacy._stream_paths(dict(st), root):
            norm = cns_board.normalize_owned_path(rp)
            if not norm or norm.startswith("/") or ".." in norm.split("/"):
                continue
            if exclude_private and _rel_is_under_private_prefix(norm, priv_prefixes):
                continue
            if norm not in base_rels:
                base_rels.append(norm)

    if not exclude_private:
        for pref in priv_prefixes:
            if pref not in base_rels:
                base_rels.append(pref)

    try:
        with os.scandir(str(root)) as it:
            for de in sorted(it, key=lambda d: d.name):
                if de.is_dir(follow_symlinks=False) and _EPIC_DIR_NAME_RE.match(de.name):
                    if de.name not in base_rels:
                        base_rels.append(de.name)
    except OSError:
        pass

    bases: list[Path] = []
    for rel in base_rels:
        base = root / rel
        if os.path.islink(str(base)) or not base.is_dir():
            continue
        if not _safe_within_root(root, base):
            continue
        res_base = Path(os.path.realpath(str(base)))
        if any(res_base == b or b in res_base.parents for b in bases):
            continue
        bases.append(res_base)

    for base in bases:
        for dirpath, dirnames, _files in os.walk(str(base), followlinks=False):
            cur = Path(dirpath)
            if exclude_private:
                try:
                    rel_cur = cur.relative_to(root).as_posix()
                except ValueError:
                    rel_cur = ""
                if rel_cur and _rel_is_under_private_prefix(rel_cur, priv_prefixes):
                    dirnames[:] = []
                    continue
            has_cns = (cur / "_cns" / "work").is_dir() or (cur / "_cns" / "EPIC.md").is_file()
            has_eos = (cur / "_eos" / "work").is_dir() or (cur / "_eos" / "EPIC.md").is_file()
            is_epic = has_cns or has_eos
            if is_epic:
                _add(cur)
            kept: list[str] = []
            for d in sorted(dirnames):
                if d in _SCAN_SKIP_DIRS:
                    continue
                if is_epic and not (_EPIC_DIR_NAME_RE.match(d) or d == "specs"):
                    continue
                child = cur / d
                if os.path.islink(str(child)):
                    continue
                kept.append(d)
            dirnames[:] = kept

    found.sort(key=lambda p: str(p))
    return found


def _resolve_epic_meta_dir_fast(ep_dir: Path) -> Path | None:
    for m in ("_cns", "_eos"):
        cand = ep_dir / m
        if cand.is_dir() and not os.path.islink(str(cand)):
            return cand
    return None


def _stage_rank(stage: str, card_id: str) -> int:
    s = str(stage or "").strip().upper()
    if not s and "-" in card_id:
        s = card_id.split("-", 1)[0].strip().upper()
    m = _STAGE_NUM_RE.match(s)
    if m:
        return int(m.group(1))
    return 999


def _extract_acceptance_lines(body: str) -> tuple[bool, bool, list[str]]:
    in_acc = False
    closed_by_next_h2 = False
    acc_lines: list[str] = []
    for ln in body.splitlines():
        s = ln.strip()
        if not in_acc:
            if _ACCEPTANCE_HEADING_RE.match(s):
                in_acc = True
            continue
        if _NEXT_H2_RE.match(s):
            closed_by_next_h2 = True
            break
        acc_lines.append(s)
    return in_acc, closed_by_next_h2, acc_lines


def _check_acceptance_thin(card_path: Path, body_prefix: str, size: int) -> bool:
    """Return True if card acceptance section is missing, placeholder, or too thin."""
    in_acc, closed_by_next_h2, acc_lines = _extract_acceptance_lines(body_prefix)
    if size > _FAST_READ_BYTES and (not in_acc or not closed_by_next_h2):
        try:
            raw_full, _, _ = _read_bounded_nofollow(card_path, _MAX_FRONTMATTER_READ_BYTES)
            _fm, full_body = _split_front_matter_text(raw_full.decode("utf-8", errors="replace"))
            in_acc, closed_by_next_h2, acc_lines = _extract_acceptance_lines(full_body)
        except OSError:
            pass

    if not in_acc:
        return True

    joined = "\n".join(acc_lines).strip()
    if not joined:
        return True
    low = joined.lower()
    if "<what 'done' means" in low or "<acceptance" in low:
        return True
    # Strip markdown list/checkbox boilerplate
    cleaned_chars: list[str] = []
    for ln in acc_lines:
        item = re.sub(r"^(?:[-*+]|\d+[.)])\s*(?:\[[ xX]\]\s*)?", "", ln).strip()
        if item:
            cleaned_chars.append(item)
    meaningful = " ".join(cleaned_chars).strip()
    return len(meaningful) < 8


def _validate_shared_additive_patterns(raw_paths: Sequence[str]) -> set[str]:
    valid: set[str] = set()
    protected_norm = {cns_board.normalize_owned_path(p).lower() for p in cns_security.DEFAULT_PROTECTED_PATHS}
    for raw in raw_paths:
        norm = cns_board.normalize_owned_path(raw)
        if not norm or norm in _FORBIDDEN_SHARED_ADDITIVE_EXACT:
            continue
        if norm.startswith("/") or norm.startswith("~") or ".." in Path(norm).parts:
            continue
        if "*" in norm and (norm.endswith("/*") or norm.endswith("/**") or norm.startswith("*")):
            continue
        low = norm.lower()
        if any(low == p or low.startswith(p + "/") for p in _FORBIDDEN_SHARED_ADDITIVE_PREFIXES):
            continue
        if any(low == p or low.startswith(p + "/") for p in protected_norm if p):
            continue
        valid.add(norm)
    return valid


def _path_covered_by_shared_additive(path_str: str, shared_patterns: set[str]) -> bool:
    if not shared_patterns:
        return False
    norm = cns_board.normalize_owned_path(path_str)
    if not norm:
        return False
    for sp in shared_patterns:
        if norm == sp or norm.startswith(sp + "/"):
            return True
    return False


def _load_verify_receipts_index(root: Path) -> set[str]:
    """Read verified card UIDs/IDs from ``.cns-local/verify_receipts.jsonl`` (or legacy) lock-free."""
    verified: set[str] = set()
    for dname in (".cns-local", ".eos-local"):
        ldir = root / dname
        if os.path.islink(str(ldir)) or not ldir.is_dir():
            continue
        mpath = ldir / "verify_receipts.jsonl"
        if os.path.islink(str(mpath)) or not mpath.is_file():
            continue
        try:
            raw, _, _ = _read_bounded_nofollow(mpath, 2 * 1024 * 1024)
        except OSError:
            continue
        for line in raw.decode("utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                row = json.loads(s)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            ep = str(row.get("epic_id") or row.get("epic") or "").strip()
            cid = str(row.get("card_id") or row.get("card") or "").strip()
            uid = str(row.get("card_uid") or row.get("uid") or "").strip()
            if uid:
                verified.add(uid)
            if ep and cid:
                verified.add(f"{ep}/{cid}")
            if cid:
                verified.add(cid)
    return verified


# ---------------------------------------------------------------------------
# 6. Core Preflight Runner
# ---------------------------------------------------------------------------


def _compute_preflight_receipt(
    *,
    tier: str,
    privacy_partition: str,
    target_uids: Sequence[str],
    card_digests: Mapping[str, str],
    hard_codes: Sequence[str],
    block_on: str = "hard_only",
    warning_codes: Sequence[str] = (),
) -> str:
    payload = {
        "schema": PREFLIGHT_SCHEMA_VERSION,
        "tier": tier,
        "privacy_partition": privacy_partition,
        "block_on": str(block_on or "hard_only"),
        "target_uids": sorted(set(target_uids)),
        "card_digests": [[k, card_digests[k]] for k in sorted(card_digests)],
        "hard_codes": sorted(set(hard_codes)),
        "warning_codes": sorted(set(warning_codes)) if str(block_on or "") == "warn_only" else [],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return f"preflight_ok:{digest}"


def _resolve_dep_ref(raw_dep: str, own_epic_id: str, cards_by_uid: Mapping[str, dict[str, Any]], cards_by_id: Mapping[str, list[dict[str, Any]]]) -> str:
    dep = str(raw_dep or "").strip()
    if "/" in dep:
        return dep
    same_uid = f"{own_epic_id}/{dep}"
    if same_uid in cards_by_uid:
        return same_uid
    matches = cards_by_id.get(dep) or []
    if len(matches) == 1:
        return str(matches[0]["uid"])
    return same_uid


def run_preflight_check(
    repo_root: Path | str,
    *,
    cards: Sequence[str] | str | None = None,
    epics: Sequence[str] | str | None = None,
    specs: Sequence[str] | str | None = None,
    mode: str | None = None,
    block_on: str | None = None,
    skip_preflight: bool = False,
    force_preflight: bool = False,
    receipt_token: str | None = None,
    exclude_private: bool = False,
    deep: bool = False,
) -> dict[str, Any]:
    """Run Two-Tier Batch & Cross-Epic Preflight Coherence Gate on ``repo_root``."""
    t0 = time.perf_counter()
    root = _resolve_primary_root_fast(repo_root)

    # Load repo config safely (never raises on missing config)
    repo_cfg = cns_config.load_repo_config(repo_root=root)
    pf_cfg = repo_cfg.get("preflight") if isinstance(repo_cfg.get("preflight"), dict) else {}

    cfg_mode = str(pf_cfg.get("mode") or "light").strip().lower()
    if cfg_mode not in VALID_PREFLIGHT_MODES:
        cfg_mode = "light"
    eff_mode = str(mode or "").strip().lower() if mode is not None else cfg_mode
    if deep:
        eff_mode = "deep"
    if eff_mode not in VALID_PREFLIGHT_MODES:
        eff_mode = "light"

    cfg_block_on = str(pf_cfg.get("block_on") or "hard_only").strip().lower()
    if cfg_block_on not in VALID_BLOCK_ON_MODES:
        cfg_block_on = "hard_only"
    eff_block_on = str(block_on or "").strip().lower() if block_on is not None else cfg_block_on
    if eff_block_on not in VALID_BLOCK_ON_MODES:
        eff_block_on = "hard_only"

    preflight_enabled = eff_mode != "off"
    tier = "deep" if eff_mode == "deep" else ("off" if not preflight_enabled else "light")
    block_on_warnings = eff_block_on == "warn_only"
    privacy_partition = "public" if exclude_private else "full"

    # 1. Privacy partition pre-check (PRIV-06)
    priv_ok, policy, all_streams, priv_names, priv_prefixes, priv_err = _collect_private_scope_fast(root)
    if not priv_ok:
        gate = evaluate_preflight_gate(
            privacy_partition_ok=False,
            preflight_enabled=preflight_enabled,
            skip_requested=bool(skip_preflight),
            force_requested=bool(force_preflight),
            has_valid_receipt=False,
            has_hard_blocker=True,
            has_warning=False,
            block_on_warnings=block_on_warnings,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        msg = _scrub_diagnostic_text(priv_err or "Privacy partition check failed", root, priv_names, exclude_private=exclude_private)
        return {
            "ok": False,
            "decision": gate["decision"],
            "allow": gate["allow"],
            "exit_code": gate["exit_code"],
            "tier": tier,
            "mode": eff_mode,
            "block_on": eff_block_on,
            "privacy_partition": privacy_partition,
            "exclude_private": bool(exclude_private),
            "receipt": None,
            "receipt_matched": False,
            "recommend_deep": False,
            "hard_blockers": [{"code": "PRIVACY_PARTITION_ERROR", "severity": "hard", "target": "", "message": msg}],
            "hard_blocker_codes": ["PRIVACY_PARTITION_ERROR"],
            "warnings": [],
            "warning_codes": [],
            "target_cards": [],
            "reads_paths_overlaps": [],
            "upstream_evidence_checks": [],
            "suggested_serialization_order": [],
            "elapsed_ms": elapsed_ms,
            "epics_scanned": 0,
            "cards_evaluated": 0,
        }

    # Short-circuit cleanly when preflight is disabled or explicitly skipped
    if not preflight_enabled or skip_preflight:
        gate = evaluate_preflight_gate(
            privacy_partition_ok=True,
            preflight_enabled=preflight_enabled,
            skip_requested=bool(skip_preflight),
            force_requested=bool(force_preflight),
            has_valid_receipt=False,
            has_hard_blocker=False,
            has_warning=False,
            block_on_warnings=block_on_warnings,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": bool(gate["allow"]),
            "decision": gate["decision"],
            "allow": gate["allow"],
            "exit_code": gate["exit_code"],
            "tier": tier,
            "mode": eff_mode,
            "block_on": eff_block_on,
            "privacy_partition": privacy_partition,
            "exclude_private": bool(exclude_private),
            "receipt": None,
            "receipt_matched": False,
            "recommend_deep": False,
            "hard_blockers": [],
            "hard_blocker_codes": [],
            "warnings": [],
            "warning_codes": [],
            "target_cards": [],
            "reads_paths_overlaps": [],
            "upstream_evidence_checks": [],
            "suggested_serialization_order": [],
            "elapsed_ms": elapsed_ms,
            "epics_scanned": 0,
            "cards_evaluated": 0,
        }

    # 2. Discover & parse epics/cards (PRIV-06 pre-partitioned, bounded 4 KiB reads)
    hard_blockers: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    private_tokens_for_scrub: set[str] = set(priv_names) | set(priv_prefixes)

    ks_info, ctrl_info = _check_kill_switch_and_board_pause(root)
    if ks_info.get("active"):
        hard_blockers.append(
            {
                "code": "KILL_SWITCH_ACTIVE",
                "severity": "hard",
                "target": ".cns-local/kill_switch.json",
                "message": _scrub_diagnostic_text(
                    ks_info.get("reason") or "Kill-switch is active.",
                    root,
                    private_tokens_for_scrub,
                    exclude_private=exclude_private,
                ),
            }
        )
    if ctrl_info.get("paused"):
        hard_blockers.append(
            {
                "code": "BOARD_PAUSED",
                "severity": "hard",
                "target": ".cns-board/control.json",
                "message": _scrub_diagnostic_text(
                    ctrl_info.get("reason") or "Board control plane is paused.",
                    root,
                    private_tokens_for_scrub,
                    exclude_private=exclude_private,
                ),
            }
        )

    epic_dirs = _discover_epic_dirs_fast(
        root,
        all_streams=all_streams,
        priv_prefixes=priv_prefixes,
        exclude_private=exclude_private,
    )

    epics_by_id: dict[str, dict[str, Any]] = {}
    cards_by_uid: dict[str, dict[str, Any]] = {}
    cards_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for ep_dir in epic_dirs:
        meta_dir = _resolve_epic_meta_dir_fast(ep_dir)
        if meta_dir is None:
            continue
        try:
            rel_ep = ep_dir.relative_to(root).as_posix()
        except ValueError:
            rel_ep = ep_dir.name

        ep_meta: dict[str, Any] = {}
        ep_mtime_ns = 0
        ep_md = meta_dir / "EPIC.md"
        if ep_md.is_file() and not os.path.islink(str(ep_md)):
            try:
                ep_meta, _ep_body, ep_mtime_ns, _ = _read_frontmatter_fast(ep_md)
            except OSError:
                ep_meta = {}

        epic_id = str(ep_meta.get("id") or ep_dir.name).strip() or ep_dir.name
        ep_is_priv = (
            _is_meta_private(ep_meta)
            or _rel_is_under_private_prefix(rel_ep, priv_prefixes)
            or cns_privacy.is_epic_in_private_stream(
                root,
                ep_dir,
                policy=policy,
                configured_streams=all_streams,
            )
        )
        if ep_is_priv:
            private_tokens_for_scrub.add(epic_id)
            private_tokens_for_scrub.add(rel_ep)
            if exclude_private:
                continue

        ep_status = str(ep_meta.get("status") or "active").strip().lower()
        ep_deps = _coerce_str_list(ep_meta.get("depends_on"))
        ep_shared_additive = _coerce_str_list(ep_meta.get("shared_additive_paths"))

        ep_rec = {
            "epic_id": epic_id,
            "epic_dir": ep_dir,
            "rel_path": rel_ep,
            "status": ep_status,
            "depends_on": ep_deps,
            "shared_additive_paths": ep_shared_additive,
            "mtime_ns": ep_mtime_ns,
            "cards": [],
        }
        epics_by_id[epic_id] = ep_rec

        work_dir = meta_dir / "work"
        if not work_dir.is_dir() or os.path.islink(str(work_dir)):
            continue
        try:
            with os.scandir(str(work_dir)) as it:
                card_entries = sorted(
                    (de for de in it if de.name.endswith(".md")),
                    key=lambda d: d.name,
                )
        except OSError:
            continue

        for de in card_entries:
            if de.is_symlink():
                continue
            cpath = Path(de.path)
            try:
                cmeta, cbody, cmtime, csize = _read_frontmatter_fast(cpath)
            except OSError:
                continue

            cid = str(cmeta.get("id") or de.name[:-3]).strip() or de.name[:-3]
            uid = f"{epic_id}/{cid}"
            c_is_priv = _is_meta_private(cmeta) or cns_privacy.card_matches_private_policy(
                card_meta=cmeta,
                repo_root=root,
                policy=policy,
            )
            if c_is_priv:
                private_tokens_for_scrub.add(uid)
                private_tokens_for_scrub.add(cid)
                try:
                    private_tokens_for_scrub.add(cpath.relative_to(root).as_posix())
                except ValueError:
                    pass
                if exclude_private:
                    continue

            cstatus = str(cmeta.get("status") or "todo").strip().lower()
            cstage = str(cmeta.get("stage") or "").strip().upper()
            if not cstage and "-" in cid:
                cstage = cid.split("-", 1)[0].strip().upper()

            owns_raw = _coerce_str_list(cmeta.get("owns_paths"))
            reads_raw = _coerce_str_list(cmeta.get("reads_paths"))
            deps_raw = _coerce_str_list(cmeta.get("depends_on"))
            specs_raw = _coerce_str_list(cmeta.get("specs") or cmeta.get("spec") or cmeta.get("source_spec"))
            card_shared_additive = _coerce_str_list(cmeta.get("shared_additive_paths"))
            ev_raw = _coerce_str_list(cmeta.get("evidence"))
            ev_hashes = cmeta.get("evidence_hashes")
            has_ev_hashes = bool(isinstance(ev_hashes, (dict, list)) and len(ev_hashes) > 0)

            card_rec = {
                "uid": uid,
                "card_id": cid,
                "epic_id": epic_id,
                "epic_rel": rel_ep,
                "epic_status": ep_status,
                "path": cpath,
                "mtime_ns": cmtime,
                "size": csize,
                "status": cstatus,
                "stage": cstage,
                "stage_rank": _stage_rank(cstage, cid),
                "owns_paths": cns_board.normalize_owned_paths(owns_raw),
                "reads_paths": cns_board.normalize_owned_paths(reads_raw),
                "depends_on_raw": deps_raw,
                "specs": specs_raw,
                "shared_additive_paths": card_shared_additive,
                "awaiting": str(cmeta.get("awaiting") or "").strip(),
                "quarantine": bool(cmeta.get("quarantine") is True),
                "fast_filed": bool(cmeta.get("fast_filed") is True),
                "review_status": str(cmeta.get("review_status") or "unreviewed").strip().lower(),
                "has_evidence": bool(ev_raw or has_ev_hashes),
                "body_prefix": cbody,
            }
            cards_by_uid[uid] = card_rec
            cards_by_id[cid].append(card_rec)
            ep_rec["cards"].append(card_rec)

    # Resolve depends_on UIDs cleanly after full partition map is built
    for crec in cards_by_uid.values():
        crec["depends_on"] = [
            _resolve_dep_ref(d, crec["epic_id"], cards_by_uid, cards_by_id)
            for d in crec["depends_on_raw"]
        ]

    # 3. Select target cards
    req_cards = _coerce_arg_list(cards)
    req_epics = _coerce_arg_list(epics)
    req_specs = _coerce_arg_list(specs)

    selected_epic_ids: set[str] = set()
    if req_epics:
        for ep_tok in req_epics:
            norm_tok = cns_board.normalize_owned_path(ep_tok)
            for eid, erec in epics_by_id.items():
                if ep_tok == eid or norm_tok == erec["rel_path"] or norm_tok == Path(erec["rel_path"]).name:
                    selected_epic_ids.add(eid)

    selected_cards: list[dict[str, Any]] = []
    seen_uids: set[str] = set()

    def _add_selected(crec: dict[str, Any]) -> None:
        uid = crec["uid"]
        if uid not in seen_uids:
            seen_uids.add(uid)
            selected_cards.append(crec)

    if req_cards:
        for tok in req_cards:
            if "/" in tok:
                if tok in cards_by_uid:
                    _add_selected(cards_by_uid[tok])
            else:
                for cand in cards_by_id.get(tok, []):
                    if selected_epic_ids and cand["epic_id"] not in selected_epic_ids:
                        continue
                    _add_selected(cand)
    elif req_epics:
        for eid in sorted(selected_epic_ids):
            for crec in epics_by_id[eid]["cards"]:
                if crec["status"] not in _DONE_STATUSES and crec["status"] not in _ARCHIVED_STATUSES:
                    _add_selected(crec)
    elif req_specs:
        req_specs_norm = {cns_board.normalize_owned_path(s) for s in req_specs}
        for crec in cards_by_uid.values():
            if crec["status"] in _DONE_STATUSES or crec["status"] in _ARCHIVED_STATUSES:
                continue
            card_specs_norm = {cns_board.normalize_owned_path(s) for s in crec["specs"]}
            if req_specs_norm & card_specs_norm or any(
                any(rs in cs or cs in rs for rs in req_specs_norm) for cs in card_specs_norm
            ):
                _add_selected(crec)
    else:
        for erec in epics_by_id.values():
            if erec["status"] in _EPIC_DONE_STATUSES:
                continue
            for crec in erec["cards"]:
                if crec["status"] in _ACTIVE_CARD_STATUSES:
                    _add_selected(crec)

    selected_cards.sort(key=lambda c: (c["epic_id"], c["stage_rank"], c["card_id"], c["uid"]))
    target_uids = [c["uid"] for c in selected_cards]
    target_uid_set = set(target_uids)

    # 4. Build shared_additive_paths set (config + involved epics/cards)
    cfg_shared: list[str] = []
    cfg_shared.extend(_coerce_str_list(repo_cfg.get("shared_additive_paths")))
    for sec_key in ("board", "worktree", "merge"):
        sec_val = repo_cfg.get(sec_key)
        if isinstance(sec_val, dict):
            cfg_shared.extend(_coerce_str_list(sec_val.get("shared_additive_paths")))
    for crec in selected_cards:
        cfg_shared.extend(crec["shared_additive_paths"])
        cfg_shared.extend(epics_by_id[crec["epic_id"]]["shared_additive_paths"])
    valid_shared_additive = _validate_shared_additive_patterns(cfg_shared)

    # 5. Tier 1 Hard Blockers & Soft Warnings
    # 5a. BLOCKED_OR_AWAITING & MISSING_PREREQUISITE
    for crec in selected_cards:
        uid = crec["uid"]
        if crec["status"] == "blocked" or crec["awaiting"] or crec["quarantine"]:
            reasons: list[str] = []
            if crec["status"] == "blocked":
                reasons.append("status=blocked")
            if crec["awaiting"]:
                reasons.append(f"awaiting={crec['awaiting']}")
            if crec["quarantine"]:
                reasons.append("quarantine=true")
            hard_blockers.append(
                {
                    "code": "BLOCKED_OR_AWAITING",
                    "severity": "hard",
                    "target": uid,
                    "message": _scrub_diagnostic_text(
                        f"{uid} is blocked/awaiting ({', '.join(reasons)}).",
                        root,
                        private_tokens_for_scrub,
                        exclude_private=exclude_private,
                    ),
                }
            )

        for dep_uid in crec["depends_on"]:
            dep_card = cards_by_uid.get(dep_uid)
            if dep_card is None:
                hard_blockers.append(
                    {
                        "code": "MISSING_PREREQUISITE",
                        "severity": "hard",
                        "target": uid,
                        "message": _scrub_diagnostic_text(
                            f"{uid} depends on missing/unknown prerequisite {dep_uid}.",
                            root,
                            private_tokens_for_scrub,
                            exclude_private=exclude_private,
                        ),
                    }
                )
            elif dep_card["status"] not in _DONE_STATUSES and dep_uid not in target_uid_set:
                hard_blockers.append(
                    {
                        "code": "MISSING_PREREQUISITE",
                        "severity": "hard",
                        "target": uid,
                        "message": _scrub_diagnostic_text(
                            f"{uid} depends on {dep_uid} (status={dep_card['status']}), which is neither done nor in batch.",
                            root,
                            private_tokens_for_scrub,
                            exclude_private=exclude_private,
                        ),
                    }
                )

    # 5b. CYCLIC_DEPENDENCY (3-color DFS across selected cards)
    color: dict[str, int] = {}
    cycle_reported: set[tuple[str, ...]] = set()
    stack: list[str] = []

    def _dfs_cycle(u: str) -> None:
        color[u] = 1
        stack.append(u)
        u_card = cards_by_uid.get(u)
        if u_card is not None:
            for v in u_card["depends_on"]:
                if v not in target_uid_set:
                    continue
                v_col = color.get(v, 0)
                if v_col == 1:
                    idx = stack.index(v)
                    cyc = tuple(stack[idx:] + [v])
                    canon = tuple(sorted(set(stack[idx:])))
                    if canon not in cycle_reported:
                        cycle_reported.add(canon)
                        hard_blockers.append(
                            {
                                "code": "CYCLIC_DEPENDENCY",
                                "severity": "hard",
                                "target": v,
                                "message": _scrub_diagnostic_text(
                                    f"Dependency cycle detected: {' -> '.join(cyc)}.",
                                    root,
                                    private_tokens_for_scrub,
                                    exclude_private=exclude_private,
                                ),
                            }
                        )
                elif v_col == 0:
                    _dfs_cycle(v)
        stack.pop()
        color[u] = 2

    for uid in target_uids:
        if color.get(uid, 0) == 0:
            _dfs_cycle(uid)

    # 5c. OWNS_PATHS_COLLISION (batch vs batch AND batch vs active in_progress)
    in_progress_others = [
        c
        for c in cards_by_uid.values()
        if c["status"] == "in_progress"
        and c["uid"] not in target_uid_set
        and c["epic_status"] not in _EPIC_DONE_STATUSES
    ]

    def _check_pair_owns(card_a: dict[str, Any], card_b: dict[str, Any], *, vs_active: bool) -> None:
        if not card_a["owns_paths"] or not card_b["owns_paths"]:
            return
        shared_for_pair = set(valid_shared_additive)
        if card_b["shared_additive_paths"]:
            shared_for_pair |= _validate_shared_additive_patterns(card_b["shared_additive_paths"])
        hard_paths: list[str] = []
        additive_paths: list[str] = []
        for pa in card_a["owns_paths"]:
            for pb in card_b["owns_paths"]:
                if cns_board.paths_overlap(pa, pb):
                    if _path_covered_by_shared_additive(pa, shared_for_pair) and _path_covered_by_shared_additive(
                        pb, shared_for_pair
                    ):
                        if pa not in additive_paths:
                            additive_paths.append(pa)
                    else:
                        pair_label = pa if pa == pb else f"{pa} <-> {pb}"
                        if pair_label not in hard_paths:
                            hard_paths.append(pair_label)
        if hard_paths:
            ctx = "active in_progress card" if vs_active else "selected card"
            hard_blockers.append(
                {
                    "code": "OWNS_PATHS_COLLISION",
                    "severity": "hard",
                    "target": card_a["uid"],
                    "message": _scrub_diagnostic_text(
                        f"{card_a['uid']} owns_paths collides with {ctx} {card_b['uid']} on: {', '.join(hard_paths)}.",
                        root,
                        private_tokens_for_scrub,
                        exclude_private=exclude_private,
                    ),
                }
            )
        elif additive_paths:
            warnings.append(
                {
                    "code": "SHARED_ADDITIVE_OVERLAP",
                    "severity": "warn",
                    "target": card_a["uid"],
                    "message": _scrub_diagnostic_text(
                        f"{card_a['uid']} shares additive path(s) {', '.join(additive_paths)} with {card_b['uid']}.",
                        root,
                        private_tokens_for_scrub,
                        exclude_private=exclude_private,
                    ),
                }
            )

    for i in range(len(selected_cards)):
        for j in range(i + 1, len(selected_cards)):
            _check_pair_owns(selected_cards[i], selected_cards[j], vs_active=False)
        for active_other in in_progress_others:
            _check_pair_owns(selected_cards[i], active_other, vs_active=True)

    # 5d. Soft Warnings: CROSS_EPIC_MIX, OUT_OF_SEQUENCE_EPIC, FAST_FILED_OR_THIN_AC, UNVETTED_DRAFT
    distinct_epics = sorted({c["epic_id"] for c in selected_cards})
    if len(distinct_epics) >= 2:
        warnings.append(
            {
                "code": "CROSS_EPIC_MIX",
                "severity": "warn",
                "target": ", ".join(distinct_epics),
                "message": _scrub_diagnostic_text(
                    f"Batch spans {len(distinct_epics)} epics ({', '.join(distinct_epics)}); Tier 2 Deep preflight recommended.",
                    root,
                    private_tokens_for_scrub,
                    exclude_private=exclude_private,
                ),
            }
        )

    # OUT_OF_SEQUENCE_EPIC: epic.depends_on unfinished OR stage jumps ahead of unfinished earlier stage in same epic
    warned_out_of_seq: set[str] = set()
    for eid in distinct_epics:
        erec = epics_by_id[eid]
        for up_eid in erec["depends_on"]:
            up_ep = epics_by_id.get(up_eid)
            if up_ep is not None and up_ep["status"] not in _EPIC_DONE_STATUSES:
                # Check if upstream epic still has unfinished cards not in batch
                unfinished = [
                    c["uid"]
                    for c in up_ep["cards"]
                    if c["status"] not in _DONE_STATUSES
                    and c["status"] not in _ARCHIVED_STATUSES
                    and c["uid"] not in target_uid_set
                ]
                if unfinished or up_ep["cards"] == []:
                    warned_out_of_seq.add(eid)
                    warnings.append(
                        {
                            "code": "OUT_OF_SEQUENCE_EPIC",
                            "severity": "warn",
                            "target": eid,
                            "message": _scrub_diagnostic_text(
                                f"{eid} depends on earlier active epic {up_eid} which still has unfinished work.",
                                root,
                                private_tokens_for_scrub,
                                exclude_private=exclude_private,
                            ),
                        }
                    )

    for crec in selected_cards:
        eid = crec["epic_id"]
        srank = crec["stage_rank"]
        if eid not in warned_out_of_seq and 1 < srank < 999:
            earlier_open = [
                other["uid"]
                for other in epics_by_id[eid]["cards"]
                if other["stage_rank"] < srank
                and other["status"] in _ACTIVE_CARD_STATUSES
                and other["uid"] not in target_uid_set
            ]
            if earlier_open:
                warned_out_of_seq.add(crec["uid"])
                warnings.append(
                    {
                        "code": "OUT_OF_SEQUENCE_EPIC",
                        "severity": "warn",
                        "target": crec["uid"],
                        "message": _scrub_diagnostic_text(
                            f"{crec['uid']} (stage {crec['stage']}) runs ahead of unfinished earlier-stage card(s): {', '.join(earlier_open[:3])}.",
                            root,
                            private_tokens_for_scrub,
                            exclude_private=exclude_private,
                        ),
                    }
                )

        if crec["fast_filed"] or _check_acceptance_thin(crec["path"], crec["body_prefix"], crec["size"]):
            why = "fast_filed=true" if crec["fast_filed"] else "thin/placeholder acceptance criteria"
            warnings.append(
                {
                    "code": "FAST_FILED_OR_THIN_AC",
                    "severity": "warn",
                    "target": crec["uid"],
                    "message": _scrub_diagnostic_text(
                        f"{crec['uid']} has {why}.",
                        root,
                        private_tokens_for_scrub,
                        exclude_private=exclude_private,
                    ),
                }
            )

        if crec["review_status"] == "draft":
            warnings.append(
                {
                    "code": "UNVETTED_DRAFT",
                    "severity": "warn",
                    "target": crec["uid"],
                    "message": _scrub_diagnostic_text(
                        f"{crec['uid']} has review_status=draft.",
                        root,
                        private_tokens_for_scrub,
                        exclude_private=exclude_private,
                    ),
                }
            )

    # 6. Build deterministic digest map across selected + referenced + active in-progress cards
    digest_cards: dict[str, dict[str, Any]] = {c["uid"]: c for c in selected_cards}
    for c in in_progress_others:
        digest_cards[c["uid"]] = c
    for crec in selected_cards:
        for dep_uid in crec["depends_on"]:
            if dep_uid in cards_by_uid:
                digest_cards[dep_uid] = cards_by_uid[dep_uid]

    card_digests: dict[str, str] = {
        uid: f"{c['mtime_ns']}:{c['size']}:{c['status']}:{c['review_status']}:{int(c['fast_filed'])}:{int(c['quarantine'])}:{c['awaiting']}"
        for uid, c in digest_cards.items()
    }
    hard_codes = sorted({str(b["code"]) for b in hard_blockers})
    warning_codes = sorted({str(w["code"]) for w in warnings})
    block_on_warnings = eff_block_on == "warn_only"

    live_receipt = _compute_preflight_receipt(
        tier=tier,
        privacy_partition=privacy_partition,
        target_uids=target_uids,
        card_digests=card_digests,
        hard_codes=hard_codes,
        block_on=eff_block_on,
        warning_codes=warning_codes,
    )

    clean_token = str(receipt_token or "").strip()
    receipt_matched = bool(
        clean_token
        and _RECEIPT_TOKEN_RE.match(clean_token)
        and hmac.compare_digest(clean_token, live_receipt)
        and not hard_blockers
        and not (block_on_warnings and warnings)
    )

    # 7. Tier 2 Deep checks (only when tier == "deep" and not short-circuited by cached receipt unless forced)
    reads_paths_overlaps: list[dict[str, Any]] = []
    upstream_evidence_checks: list[dict[str, Any]] = []
    suggested_serialization_order: list[str] = []

    run_deep_details = tier == "deep" and (bool(force_preflight) or not receipt_matched)
    if run_deep_details:
        # 7a. reads_paths cross-card overlap map
        for i in range(len(selected_cards)):
            ca = selected_cards[i]
            for j in range(len(selected_cards)):
                if i == j:
                    continue
                cb = selected_cards[j]
                if ca["reads_paths"] and cb["owns_paths"]:
                    rw_paths = sorted(
                        {
                            pa
                            for pa in ca["reads_paths"]
                            for pb in cb["owns_paths"]
                            if cns_board.paths_overlap(pa, pb)
                        }
                    )
                    if rw_paths:
                        reads_paths_overlaps.append(
                            {
                                "kind": "read_write_overlap",
                                "reader_uid": ca["uid"],
                                "writer_uid": cb["uid"],
                                "paths": rw_paths,
                            }
                        )
                        warnings.append(
                            {
                                "code": "READS_OWNS_OVERLAP",
                                "severity": "warn",
                                "target": ca["uid"],
                                "message": _scrub_diagnostic_text(
                                    f"{ca['uid']} reads_paths overlaps {cb['uid']} owns_paths on: {', '.join(rw_paths)}.",
                                    root,
                                    private_tokens_for_scrub,
                                    exclude_private=exclude_private,
                                ),
                            }
                        )
                if i < j and ca["reads_paths"] and cb["reads_paths"]:
                    rr_paths = sorted(
                        {
                            pa
                            for pa in ca["reads_paths"]
                            for pb in cb["reads_paths"]
                            if cns_board.paths_overlap(pa, pb)
                        }
                    )
                    if rr_paths:
                        reads_paths_overlaps.append(
                            {
                                "kind": "shared_read_overlap",
                                "reader_uid": ca["uid"],
                                "peer_uid": cb["uid"],
                                "paths": rr_paths,
                            }
                        )

            if ca["reads_paths"]:
                for active_other in in_progress_others:
                    raw_paths = sorted(
                        {
                            pa
                            for pa in ca["reads_paths"]
                            for pb in active_other["owns_paths"]
                            if cns_board.paths_overlap(pa, pb)
                        }
                    )
                    if raw_paths:
                        reads_paths_overlaps.append(
                            {
                                "kind": "read_active_write_overlap",
                                "reader_uid": ca["uid"],
                                "writer_uid": active_other["uid"],
                                "paths": raw_paths,
                            }
                        )
                        warnings.append(
                            {
                                "code": "READS_OWNS_OVERLAP",
                                "severity": "warn",
                                "target": ca["uid"],
                                "message": _scrub_diagnostic_text(
                                    f"{ca['uid']} reads_paths overlaps active card {active_other['uid']} owns_paths on: {', '.join(raw_paths)}.",
                                    root,
                                    private_tokens_for_scrub,
                                    exclude_private=exclude_private,
                                ),
                            }
                        )

        # 7b. Upstream prerequisite evidence check
        receipt_verified_set = _load_verify_receipts_index(root)
        checked_up: set[str] = set()
        for crec in selected_cards:
            for dep_uid in crec["depends_on"]:
                if dep_uid in checked_up:
                    continue
                dep_card = cards_by_uid.get(dep_uid)
                if dep_card is None or dep_card["status"] not in _DONE_STATUSES:
                    continue
                checked_up.add(dep_uid)
                has_ev = bool(dep_card["has_evidence"])
                has_rcpt = (dep_uid in receipt_verified_set) or (dep_card["card_id"] in receipt_verified_set)
                upstream_evidence_checks.append(
                    {
                        "uid": dep_uid,
                        "status": dep_card["status"],
                        "has_evidence": has_ev,
                        "has_receipt": has_rcpt,
                    }
                )
                if not has_ev and not has_rcpt:
                    warnings.append(
                        {
                            "code": "UPSTREAM_UNVERIFIED_PREREQ",
                            "severity": "warn",
                            "target": dep_uid,
                            "message": _scrub_diagnostic_text(
                                f"Upstream done prerequisite {dep_uid} lacks evidence hashes or verify receipt.",
                                root,
                                private_tokens_for_scrub,
                                exclude_private=exclude_private,
                            ),
                        }
                    )

        # 7c. Suggested deterministic serialization order (topological sort)
        adj: dict[str, set[str]] = {uid: set() for uid in target_uids}
        indeg: dict[str, int] = {uid: 0 for uid in target_uids}
        for crec in selected_cards:
            v = crec["uid"]
            for u in crec["depends_on"]:
                if u in adj and u != v and v not in adj[u]:
                    adj[u].add(v)
                    indeg[v] += 1
        # Add writer -> reader edges when they don't invert an explicit depends_on edge
        for ov in reads_paths_overlaps:
            if ov.get("kind") == "read_write_overlap":
                writer = str(ov["writer_uid"])
                reader = str(ov["reader_uid"])
                if writer in adj and reader in adj and writer != reader:
                    if writer not in adj[reader] and reader not in adj[writer]:
                        adj[writer].add(reader)
                        indeg[reader] += 1

        sort_key = {
            c["uid"]: (c["epic_id"], c["stage_rank"], c["card_id"], c["uid"])
            for c in selected_cards
        }
        heap: list[tuple[tuple[str, int, str, str], str]] = []
        for uid in target_uids:
            if indeg[uid] == 0:
                heapq.heappush(heap, (sort_key[uid], uid))
        topo_order: list[str] = []
        while heap:
            _k, u = heapq.heappop(heap)
            topo_order.append(u)
            for v in sorted(adj[u]):
                indeg[v] -= 1
                if indeg[v] == 0:
                    heapq.heappush(heap, (sort_key[v], v))
        if len(topo_order) < len(target_uids):
            rem = [uid for uid in target_uids if uid not in set(topo_order)]
            topo_order.extend(rem)
        suggested_serialization_order = topo_order

    # 8. Evaluate pure 256-state gate
    gate = evaluate_preflight_gate(
        privacy_partition_ok=True,
        preflight_enabled=preflight_enabled,
        skip_requested=bool(skip_preflight),
        force_requested=bool(force_preflight),
        has_valid_receipt=receipt_matched,
        has_hard_blocker=bool(hard_blockers),
        has_warning=bool(warnings),
        block_on_warnings=block_on_warnings,
    )

    recommend_deep = (tier == "light") and (len(distinct_epics) >= 2)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "ok": bool(gate["allow"]),
        "decision": gate["decision"],
        "allow": gate["allow"],
        "exit_code": gate["exit_code"],
        "tier": tier,
        "mode": eff_mode,
        "block_on": eff_block_on,
        "privacy_partition": privacy_partition,
        "exclude_private": bool(exclude_private),
        "receipt": live_receipt if gate["allow"] else None,
        "receipt_matched": receipt_matched,
        "recommend_deep": recommend_deep,
        "hard_blockers": hard_blockers,
        "hard_blocker_codes": hard_codes,
        "warnings": warnings,
        "warning_codes": sorted({str(w["code"]) for w in warnings}),
        "target_cards": target_uids,
        "reads_paths_overlaps": reads_paths_overlaps,
        "upstream_evidence_checks": upstream_evidence_checks,
        "suggested_serialization_order": suggested_serialization_order,
        "elapsed_ms": elapsed_ms,
        "epics_scanned": len(epics_by_id),
        "cards_evaluated": len(selected_cards),
    }


def format_preflight_text(result: Mapping[str, Any]) -> str:
    """Format a ``run_preflight_check`` result dict into crisp human-readable CLI text."""
    tier = str(result.get("tier") or "light")
    decision = str(result.get("decision") or "unknown")
    allow = bool(result.get("allow", False))
    exit_code = int(result.get("exit_code", 0 if allow else 2))
    elapsed_ms = result.get("elapsed_ms", 0.0)
    epics_scanned = int(result.get("epics_scanned", 0))
    cards_evaluated = int(result.get("cards_evaluated", 0))

    lines = [
        f"Preflight [{tier}]: {decision} (allow={allow}, exit={exit_code}, "
        f"elapsed={elapsed_ms}ms, epics={epics_scanned}, cards={cards_evaluated})"
    ]
    receipt = result.get("receipt")
    if receipt:
        suffix = " [cached match]" if result.get("receipt_matched") else ""
        lines.append(f"Receipt: {receipt}{suffix}")

    hard_blockers = list(result.get("hard_blockers") or [])
    if hard_blockers:
        lines.append(f"Hard blockers ({len(hard_blockers)}):")
        for item in hard_blockers:
            target = f" [{item.get('target')}]" if item.get("target") else ""
            lines.append(f"  - {item.get('code')}{target}: {item.get('message')}")

    warnings = list(result.get("warnings") or [])
    if warnings:
        lines.append(f"Warnings ({len(warnings)}):")
        for item in warnings:
            target = f" [{item.get('target')}]" if item.get("target") else ""
            lines.append(f"  - {item.get('code')}{target}: {item.get('message')}")

    if result.get("recommend_deep"):
        lines.append("Tip: Multi-epic batch detected; run with --deep-preflight for Tier 2 seam checks.")

    order = list(result.get("suggested_serialization_order") or [])
    if order:
        lines.append(f"Suggested order: {' -> '.join(str(u) for u in order)}")

    return "\n".join(lines)


__all__ = [
    "HARD_BLOCKER_CODES",
    "PREFLIGHT_DECISIONS",
    "PREFLIGHT_SCHEMA_VERSION",
    "PreflightError",
    "VALID_BLOCK_ON_MODES",
    "VALID_PREFLIGHT_MODES",
    "WARNING_CODES",
    "evaluate_preflight_gate",
    "format_preflight_text",
    "run_preflight_check",
]
