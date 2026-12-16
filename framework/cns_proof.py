"""Offline-deterministic EOS PR Proof Packet & Blast-Radius Merge Gate engine.

Pure Python 3.9+ stdlib + PyYAML + sibling ``framework/`` modules (zero network
imports, zero ``framework/ -> modules/`` imports, zero ``shell=True``, zero locks).

Provides:
  - Pure formalizable 8-input / 8-verdict gate ``evaluate_pr_proof_gate()``.
  - Declarative ``pr_proof:`` configuration parser (with ``protected_paths``
    non-bypassability).
  - Fail-closed PR diff parser (``--diff-file``, ``--stdin``, or local
    ``git diff --name-only <base>...<head>`` with shallow-clone & traversal rejection).
  - Blast-radius classifier against card ``owns_paths`` and ``security.protected_paths``.
  - Tamper-evident receipt binding, SHA-256 verification, post-verify ``Git HEAD``
    drift detection, PR-mutated receipt detection, and cross-model sign-off check.
  - Sanitized, privacy-aware Markdown Proof Packet, Check-Run JSON, and Dashboard
    proof-readiness projection.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_device
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_device

try:
    import cns_diff
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_diff

try:
    import cns_mandates
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_mandates

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security

try:
    import cns_worktree
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_worktree


PR_COMMENT_MARKER: str = "<!-- eos-pr-summary -->"
MAX_PR_COMMENT_CHARS: int = 65000
SCHEMA_VERSION: int = 1
MERGE_CONFIDENCE_LEVELS: tuple[str, ...] = ("HIGH", "MEDIUM", "LOW")
LARGE_BLAST_RADIUS_MAX_FILES: int = 20
LARGE_BLAST_RADIUS_MAX_LINES: int = 1000

PR_PROOF_GATE_VERDICTS: tuple[str, ...] = (
    "fail_no_linked_cards",
    "fail_protected_scope_creep",
    "fail_incomplete_cards",
    "fail_stale_or_invalid_evidence",
    "fail_cross_model_signoff",
    "fail_scope_creep",
    "pass_with_scope_warning",
    "pass_verified",
)
PR_PROOF_DECISIONS: tuple[str, ...] = PR_PROOF_GATE_VERDICTS

PASSING_VERDICTS: frozenset[str] = frozenset({
    "pass_verified",
    "pass_with_scope_warning",
})

DEFAULT_ALLOWED_UNOWNED_GLOBS: tuple[str, ...] = (
    "specs/**/_cns/generated/**",
    "specs/**/_eos/generated/**",
    "specs/**/evidence/**",
)

_DOCS_EXTENSIONS: frozenset[str] = frozenset({".md", ".rst", ".txt", ".adoc"})
_CARD_ID_RE = re.compile(r"\b([A-Z][A-Z0-9]*-\d+)\b")
_EPIC_CARD_ID_RE = re.compile(r"\b(EPIC_[A-Z0-9_]+|[A-Z0-9_]+)/([A-Z][A-Z0-9]*-\d+)\b")
_UNCHECKED_BOX_RE = re.compile(r"(?m)^\s*[-*]\s+\[\s\]\s+")
_CTRL_OR_BIDI_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]")
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_HOST_HOME_PATH_RE = re.compile(
    r"(?:/(?:Users|home)/[A-Za-z0-9._-]+(?:/[^\s`\"'<>)]*)?|[A-Za-z]:\\Users\\[^\s`\"'<>)]+)"
)
_EOS_LOCAL_PATH_RE = re.compile(r"(?:^|(?<=[\s`\"'=(]))(?:\./)?\.(?:cns|eos)-local(?:/[^\s`\"'<>)]*)?")
_SAFE_GIT_REF_RE = re.compile(r"^[A-Za-z0-9._/^{}~@:-]+$")
_GIT_TIMEOUT_SECONDS: float = 15.0
_MAX_BASE_CONFIG_BYTES: int = 1_048_576
_BASE_REPO_CONFIG_CANDIDATES: tuple[str, ...] = (
    "cns/cns_repo_config.yaml",
    "eos/cns_repo_config.yaml",
    "framework/cns_repo_config.yaml",
    "cns_repo_config.yaml",
)
_ACTOR_TIER_RANK: dict[str, int] = {
    "L0": 0,
    "L1": 1,
    "L2": 2,
    "L3": 3,
    "L4": 4,
    "HUMAN": 5,
}
_PATH_TIER_LOCK_RANK: dict[str, int] = {
    "L1": 1,
    "L2": 2,
    "L3": 3,
    "L4": 4,
    "L0": 5,
}
_ACCEPTANCE_PINS_REL = ".eos-local/acceptance_pins.json"
_CHECKBOX_NORM_RE = re.compile(r"(?m)^(\s*[-*]\s+)\[[xX ]\](\s+)")

_VERIFY_RECEIPT_KV_RE: dict[str, re.Pattern[str]] = {
    "card": re.compile(r"^Card:\s*(.+)$", re.MULTILINE),
    "epic": re.compile(r"^Epic:\s*(.+)$", re.MULTILINE),
    "agent": re.compile(r"^Agent:\s*(.+)$", re.MULTILINE),
    "git_head": re.compile(r"^Git HEAD:\s*(.+)$", re.MULTILINE),
    "owned_files_sha256": re.compile(r"^Owned Files SHA-256:\s*(.+)$", re.MULTILINE),
    "command": re.compile(r"^Command:\s*(.+)$", re.MULTILINE),
    "status": re.compile(r"^Status:\s*(.+)$", re.MULTILINE),
    "exit_code": re.compile(r"^Exit Code:\s*(-?\d+)$", re.MULTILINE),
    "finished": re.compile(r"^Finished \(UTC\):\s*(.+)$", re.MULTILINE),
    "duration_s": re.compile(r"^Duration \(s\):\s*([0-9]+(?:\.[0-9]+)?)$", re.MULTILINE),
    "duration_raw": re.compile(r"^Duration \(s\):\s*(.+)$", re.MULTILINE),
    "receipt_schema": re.compile(r"^Receipt Schema:\s*(.+)$", re.MULTILINE),
    "claim_epoch": re.compile(r"^Claim Epoch:\s*(-?\d+)$", re.MULTILINE),
    "command_argv_json": re.compile(r"^Command Argv JSON:\s*(.+)$", re.MULTILINE),
    "parsed_test_summary": re.compile(r"^Parsed Test Summary:\s*(.+)$", re.MULTILINE),
    "holdout_gate": re.compile(r"^Holdout Gate:\s*(.+)$", re.MULTILINE),
    "reads_files_sha256": re.compile(r"^Reads Files SHA-256:\s*(sha256:[0-9a-f]{64})$", re.MULTILINE),
}

_WALK_SKIP_DIRS: frozenset[str] = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".cns-site",
    ".cns-board",
    ".cns-chat",
    ".cns-local",
    ".eos-site",
    ".eos-board",
    ".eos-chat",
    ".eos-local",
    ".pytest_cache",
    "__pycache__",
    "node_modules",
    "examples",
    "cns",
    "eos",
    ".lake",
})


class ProofPathError(ValueError):
    """Raised when a PR diff path fails normalization or containment checks."""


class ProofDiffError(RuntimeError):
    """Raised when PR diff resolution fails (e.g. shallow clone or missing merge-base)."""

    def __init__(self, message: str, *, code: str = "diff_unavailable") -> None:
        super().__init__(message)
        self.code = code


def _epic_mod():
    try:
        import epic as _ep
        return _ep
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import epic as _ep
        return _ep


def _orchestrator_mod():
    try:
        import cns_orchestrator as _orch
        return _orch
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_orchestrator as _orch
        return _orch


def evaluate_pr_proof_gate(
    has_linked_cards: bool,
    all_cards_done: bool,
    receipts_valid_and_fresh: bool,
    protected_outside_owns: bool,
    non_protected_creep: bool,
    strict_scope: bool,
    require_cross_model: bool,
    cross_model_distinct: bool,
) -> str:
    """Pure 256-state finite decision gate for EOS PR Proof merge verification.

    Precedence (fail-closed):
      1. No linked EOS cards -> ``fail_no_linked_cards``
      2. Protected path modified outside card ``owns_paths`` -> ``fail_protected_scope_creep``
      3. Any linked card incomplete / open deps / unchecked criteria -> ``fail_incomplete_cards``
      4. Missing, spoofed, hash-mismatched, or HEAD-drifted receipt -> ``fail_stale_or_invalid_evidence``
      5. Cross-model sign-off required but writer/auditor not distinct -> ``fail_cross_model_signoff``
      6. Non-protected unowned edits under ``strict_scope`` -> ``fail_scope_creep``
      7. Non-protected unowned edits without ``strict_scope`` -> ``pass_with_scope_warning``
      8. All checks passed cleanly -> ``pass_verified``
    """
    if not bool(has_linked_cards):
        return "fail_no_linked_cards"
    if bool(protected_outside_owns):
        return "fail_protected_scope_creep"
    if not bool(all_cards_done):
        return "fail_incomplete_cards"
    if not bool(receipts_valid_and_fresh):
        return "fail_stale_or_invalid_evidence"
    if bool(require_cross_model) and not bool(cross_model_distinct):
        return "fail_cross_model_signoff"
    if bool(non_protected_creep) and bool(strict_scope):
        return "fail_scope_creep"
    if bool(non_protected_creep):
        return "pass_with_scope_warning"
    return "pass_verified"


def _coerce_bool(val: Any, default: bool) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
    return bool(val)


def _coerce_optional_nonneg_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, str) and not val.strip():
        return None
    try:
        parsed = int(val)
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def load_pr_proof_config(
    cfg: dict[str, Any] | None,
    *,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Load ``pr_proof:`` policy configuration with safe fail-closed defaults."""
    defaults: dict[str, Any] = {
        "strict_scope": False,
        "require_scope_within_owns_paths": False,
        "allowed_unowned_globs": list(DEFAULT_ALLOWED_UNOWNED_GLOBS),
        "require_cross_model": False,
        "require_head_match": True,
        "allow_unlinked_prs": False,
        "case_insensitive": False,
        "require_signed_commits": False,
        "require_verified": True,
        "require_acceptance_unchanged": True,
        "strict_test_weakening": False,
        "max_changed_files": None,
        "max_changed_lines": None,
    }
    if not isinstance(cfg, dict) and repo_root is None:
        return defaults

    if isinstance(cfg, dict):
        cfg_map = cfg
    elif repo_root is not None:
        cfg_map = _load_repo_config_with_fallback(Path(repo_root).expanduser().resolve())
    else:
        cfg_map = {}
    skeptic_cfg = cns_config.load_skeptic_config(cfg_map)
    cm_locked = False
    if repo_root is not None:
        try:
            pol = _orchestrator_mod().effective_policy(repo_root, project_cfg=cfg_map)
            if isinstance(pol, dict):
                if isinstance(pol.get("skeptic"), dict):
                    skeptic_cfg = pol["skeptic"]
                cm_locked = "skeptic.require_different_model_family" in set(pol.get("upstream_locked_true") or ())
        except Exception:
            pass

    raw = cfg_map.get("pr_proof")
    if not isinstance(raw, dict):
        raw = {}

    out = dict(defaults)
    strict_val = (
        _coerce_bool(raw["strict_scope"], False)
        if "strict_scope" in raw and raw["strict_scope"] is not None
        else False
    )
    scope_owns_val = (
        _coerce_bool(raw["require_scope_within_owns_paths"], False)
        if "require_scope_within_owns_paths" in raw and raw["require_scope_within_owns_paths"] is not None
        else False
    )
    eff_strict = bool(strict_val or scope_owns_val)
    out["strict_scope"] = eff_strict
    out["require_scope_within_owns_paths"] = eff_strict

    if "allowed_unowned_globs" in raw and raw["allowed_unowned_globs"] is not None:
        raw_globs = raw["allowed_unowned_globs"]
        if isinstance(raw_globs, (list, tuple)):
            out["allowed_unowned_globs"] = cns_board.normalize_owned_paths(
                [str(g) for g in raw_globs if g is not None and str(g).strip()]
            )

    if cm_locked:
        out["require_cross_model"] = True
    elif "require_cross_model" in raw and raw["require_cross_model"] is not None:
        out["require_cross_model"] = _coerce_bool(raw["require_cross_model"], False)
    elif skeptic_cfg.get("require_different_model_family"):
        out["require_cross_model"] = True

    if "require_head_match" in raw and raw["require_head_match"] is not None:
        out["require_head_match"] = _coerce_bool(raw["require_head_match"], True)

    if "allow_unlinked_prs" in raw and raw["allow_unlinked_prs"] is not None:
        out["allow_unlinked_prs"] = _coerce_bool(raw["allow_unlinked_prs"], False)

    if "case_insensitive" in raw and raw["case_insensitive"] is not None:
        out["case_insensitive"] = _coerce_bool(raw["case_insensitive"], False)

    if "require_verified" in raw and raw["require_verified"] is not None:
        out["require_verified"] = _coerce_bool(raw["require_verified"], True)

    if "require_acceptance_unchanged" in raw and raw["require_acceptance_unchanged"] is not None:
        out["require_acceptance_unchanged"] = _coerce_bool(raw["require_acceptance_unchanged"], True)

    strict_tw_val = (
        _coerce_bool(raw["strict_test_weakening"], False)
        if "strict_test_weakening" in raw and raw["strict_test_weakening"] is not None
        else False
    )
    fail_tw_val = (
        _coerce_bool(raw["fail_on_test_weakening"], False)
        if "fail_on_test_weakening" in raw and raw["fail_on_test_weakening"] is not None
        else False
    )
    out["strict_test_weakening"] = bool(strict_tw_val or fail_tw_val)

    if "max_changed_files" in raw:
        out["max_changed_files"] = _coerce_optional_nonneg_int(raw["max_changed_files"])
    if "max_changed_lines" in raw:
        out["max_changed_lines"] = _coerce_optional_nonneg_int(raw["max_changed_lines"])

    sec_raw = cfg_map.get("security")
    if not isinstance(sec_raw, dict):
        sec_raw = {}
    pr_req_signed = (
        _coerce_bool(raw["require_signed_commits"], False)
        if "require_signed_commits" in raw and raw["require_signed_commits"] is not None
        else False
    )
    sec_req_signed = (
        _coerce_bool(sec_raw["require_signed_commits"], False)
        if "require_signed_commits" in sec_raw and sec_raw["require_signed_commits"] is not None
        else False
    )
    out["require_signed_commits"] = bool(pr_req_signed or sec_req_signed)

    return out


def check_pr_signed_commits(
    repo_root: Path | str,
    base_ref: str | None,
    head_ref: str = "HEAD",
    *,
    require_signed_commits: bool = False,
) -> dict[str, Any]:
    """Verify GPG/SSH/X.509 commit signatures for a PR range (opt-in, fail-closed when enabled).

    When ``require_signed_commits`` is False (default), returns ``enabled=False, ok=True``
    without invoking git. When True, enumerates ``<base_ref>..<head_ref>`` via
    ``git rev-list`` (or falls back to ``[head_ref]`` when ``base_ref`` is empty/None)
    and verifies every commit via ``cns_worktree.verify_commits_signed()``.
    """
    if not bool(require_signed_commits):
        return {
            "enabled": False,
            "ok": True,
            "checked": 0,
            "failed": [],
            "summary": "disabled",
        }

    root = Path(repo_root).expanduser().resolve()
    try:
        safe_head = _validate_git_ref(head_ref or "HEAD", label="head")
    except ProofDiffError as exc:
        msg = sanitize_public_text(str(exc), repo_root=root)
        return {
            "enabled": True,
            "ok": False,
            "checked": 0,
            "failed": [{"rev": str(head_ref or ""), "reason": msg}],
            "summary": f"signed commit check failed: {msg}",
        }

    if not _is_git_repo(root):
        return {
            "enabled": True,
            "ok": False,
            "checked": 0,
            "failed": [{"rev": safe_head, "reason": "not_a_git_repo"}],
            "summary": "signed commit check failed: repository is not a valid git working tree",
        }

    raw_base = str(base_ref or "").strip()
    revs: list[str] = []
    if raw_base:
        try:
            safe_base = _validate_git_ref(raw_base, label="base")
        except ProofDiffError as exc:
            msg = sanitize_public_text(str(exc), repo_root=root)
            return {
                "enabled": True,
                "ok": False,
                "checked": 0,
                "failed": [{"rev": raw_base, "reason": msg}],
                "summary": f"signed commit check failed: {msg}",
            }
        rev_range = f"{safe_base}..{safe_head}"
        try:
            proc = _run_git(root, ["rev-list", rev_range], timeout=_GIT_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError) as exc:
            msg = sanitize_public_text(str(exc), repo_root=root)
            return {
                "enabled": True,
                "ok": False,
                "checked": 0,
                "failed": [{"rev": rev_range, "reason": "git_error"}],
                "summary": f"signed commit check failed: git rev-list error ({msg})",
            }
        if proc.returncode != 0:
            err = sanitize_public_text(proc.stderr.decode("utf-8", errors="replace").strip(), repo_root=root)
            return {
                "enabled": True,
                "ok": False,
                "checked": 0,
                "failed": [{"rev": rev_range, "reason": err or "rev_list_failed"}],
                "summary": f"signed commit check failed: git rev-list {rev_range} failed ({err or 'exit non-zero'})",
            }
        revs = [ln.strip() for ln in proc.stdout.decode("utf-8", errors="replace").splitlines() if ln.strip()]
        if not revs:
            return {
                "enabled": True,
                "ok": False,
                "checked": 0,
                "failed": [{"rev": rev_range, "reason": "no_commits_in_range"}],
                "summary": f"signed commit check failed: 0 commits in range {rev_range}",
            }
    else:
        try:
            proc = _run_git(root, ["rev-list", "-n", "1", safe_head], timeout=_GIT_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError) as exc:
            msg = sanitize_public_text(str(exc), repo_root=root)
            return {
                "enabled": True,
                "ok": False,
                "checked": 0,
                "failed": [{"rev": safe_head, "reason": "git_error"}],
                "summary": f"signed commit check failed: git rev-list error ({msg})",
            }
        if proc.returncode != 0:
            err = sanitize_public_text(proc.stderr.decode("utf-8", errors="replace").strip(), repo_root=root)
            return {
                "enabled": True,
                "ok": False,
                "checked": 0,
                "failed": [{"rev": safe_head, "reason": err or "rev_list_failed"}],
                "summary": f"signed commit check failed: cannot resolve {safe_head} ({err or 'exit non-zero'})",
            }
        revs = [ln.strip() for ln in proc.stdout.decode("utf-8", errors="replace").splitlines() if ln.strip()]
        if not revs:
            return {
                "enabled": True,
                "ok": False,
                "checked": 0,
                "failed": [{"rev": safe_head, "reason": "no_commits_resolved"}],
                "summary": f"signed commit check failed: 0 commits resolved for {safe_head}",
            }

    try:
        sig_res = cns_worktree.verify_commits_signed(root, revs)
    except Exception as exc:
        msg = sanitize_public_text(str(exc), repo_root=root)
        return {
            "enabled": True,
            "ok": False,
            "checked": 0,
            "failed": [{"rev": revs[0], "reason": msg or "verification_error"}],
            "summary": f"signed commit verification failed: {msg}",
        }

    checked = int(sig_res.get("checked") or 0)
    failed_clean = [
        {
            "rev": str(item.get("rev") or ""),
            "reason": sanitize_public_text(str(item.get("reason") or "failed"), repo_root=root),
        }
        for item in (sig_res.get("failed") or [])
        if isinstance(item, dict)
    ]
    results_clean: list[dict[str, Any]] = []
    for item in sig_res.get("results") or []:
        if isinstance(item, dict):
            cleaned_item = dict(item)
            if cleaned_item.get("reason") is not None:
                cleaned_item["reason"] = sanitize_public_text(str(cleaned_item["reason"]), repo_root=root)
            results_clean.append(cleaned_item)

    ok = bool(sig_res.get("ok")) and checked > 0 and len(failed_clean) == 0
    return {
        "enabled": True,
        "ok": ok,
        "checked": checked,
        "failed": failed_clean,
        "results": results_clean,
        "summary": sanitize_public_text(str(sig_res.get("summary") or ""), repo_root=root),
    }


def sanitize_public_text(text: str | None, *, repo_root: Path | None = None) -> str:
    """Strip host paths, ``.eos-local/`` paths, inline secrets, and control/bidi chars."""
    if not text:
        return ""
    s = cns_security.sanitize_untrusted_text(str(text))
    if repo_root is not None:
        try:
            res_root = str(repo_root.resolve())
            if res_root and res_root != "/":
                s = s.replace(res_root + "/", "").replace(res_root, "<repo>")
        except OSError:
            pass
    s = _HOST_HOME_PATH_RE.sub("<host-path>", s)
    s = _EOS_LOCAL_PATH_RE.sub("<local-only>", s)
    s, _ = cns_diff.redact_diff_text(s)
    return s


def normalize_diff_path(raw: str, *, repo_root: Path | None = None) -> str:
    """Validate and normalize a single PR diff path, rejecting escapes and control chars."""
    if raw is None:
        raise ProofPathError("Diff path cannot be None")
    s = str(raw).strip()
    if not s:
        return ""
    if _CTRL_OR_BIDI_RE.search(s):
        raise ProofPathError("Diff path contains forbidden control or bidirectional characters")
    if s.startswith(("/", "\\")) or _WINDOWS_DRIVE_RE.match(s):
        raise ProofPathError(f"Absolute diff path is forbidden: {sanitize_public_text(s, repo_root=repo_root)!r}")

    unix_like = s.replace("\\", "/")
    raw_parts = [p for p in unix_like.split("/") if p]
    if any(part == ".." for part in raw_parts):
        raise ProofPathError(f"Parent traversal ('..') in diff path is forbidden: {s!r}")

    norm = cns_board.normalize_owned_path(unix_like)
    if not norm or norm in (".", "/"):
        raise ProofPathError(f"Empty or root diff path is forbidden: {s!r}")

    if repo_root is not None:
        try:
            resolved_root = repo_root.expanduser().resolve()
            cur = resolved_root
            for seg in norm.split("/"):
                cur = cur / seg
                if cur.is_symlink():
                    target_resolved = cur.resolve()
                    if target_resolved != resolved_root and not target_resolved.is_relative_to(resolved_root):
                        raise ProofPathError(f"Symlink path escapes repository root: {norm!r}")
            cand = resolved_root / norm
            if cand.exists() or cand.is_symlink():
                resolved_cand = cand.resolve()
                if resolved_cand != resolved_root and not resolved_cand.is_relative_to(resolved_root):
                    raise ProofPathError(f"Diff path resolves outside repository root: {norm!r}")
        except ProofPathError:
            raise
        except (OSError, ValueError, RuntimeError) as exc:
            raise ProofPathError(f"Cannot safely resolve diff path {norm!r}: {exc}") from exc

    return norm


def parse_diff_paths(raw_text: str, *, repo_root: Path | None = None) -> list[str]:
    """Parse newline-separated PR file paths into deduplicated normalized repo-relative paths."""
    out: list[str] = []
    seen: set[str] = set()
    for line in str(raw_text or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        norm = normalize_diff_path(stripped, repo_root=repo_root)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out


def _validate_git_ref(ref: str, *, label: str) -> str:
    clean = str(ref or "").strip()
    if not clean:
        raise ProofDiffError(f"Missing required git {label} ref", code="invalid_ref")
    if clean.startswith("-") or _CTRL_OR_BIDI_RE.search(clean) or not _SAFE_GIT_REF_RE.fullmatch(clean):
        raise ProofDiffError(f"Unsafe git {label} ref: {clean!r}", code="invalid_ref")
    return clean


def _run_git(
    repo_root: Path,
    args: list[str],
    *,
    timeout: float = _GIT_TIMEOUT_SECONDS,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def _is_git_repo(repo_root: Path) -> bool:
    try:
        proc = _run_git(repo_root, ["rev-parse", "--is-inside-work-tree"], timeout=5.0)
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0 and proc.stdout.decode("utf-8", errors="replace").strip() == "true"


def collect_git_diff_paths(
    repo_root: Path | str,
    base: str,
    head: str = "HEAD",
) -> list[str]:
    """Collect changed file paths via ``git diff --name-only <base>...<head>`` (fail-closed on shallow clones)."""
    root = Path(repo_root).expanduser().resolve()
    base_ref = _validate_git_ref(base, label="base")
    head_ref = _validate_git_ref(head, label="head")

    if not _is_git_repo(root):
        raise ProofDiffError(
            "Repository is not a valid git working tree; pass --diff-file or run inside a git checkout.",
            code="not_a_git_repo",
        )

    try:
        shallow_proc = _run_git(root, ["rev-parse", "--is-shallow-repository"], timeout=5.0)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProofDiffError(f"Failed checking shallow-clone state: {exc}", code="git_error") from exc
    if shallow_proc.returncode != 0:
        err = shallow_proc.stderr.decode("utf-8", errors="replace").strip()
        raise ProofDiffError(
            f"Failed checking shallow-clone state ({err or 'git error'}); set fetch-depth: 0.",
            code="git_error",
        )
    if shallow_proc.stdout.decode("utf-8", errors="replace").strip().lower() == "true":
        raise ProofDiffError(
            "Shallow git clone detected (--is-shallow-repository=true); set `fetch-depth: 0` in actions/checkout@v4 so merge-base and blast-radius diff can be verified.",
            code="shallow_clone",
        )

    try:
        mb_proc = _run_git(root, ["merge-base", base_ref, head_ref], timeout=10.0)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProofDiffError(f"Failed resolving git merge-base: {exc}", code="missing_merge_base") from exc
    if mb_proc.returncode != 0 or not mb_proc.stdout.strip():
        err = mb_proc.stderr.decode("utf-8", errors="replace").strip()
        raise ProofDiffError(
            f"Cannot resolve merge-base between {base_ref!r} and {head_ref!r} ({err or 'missing history'}); set `fetch-depth: 0`.",
            code="missing_merge_base",
        )

    try:
        diff_proc = _run_git(
            root,
            ["-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", "-z", f"{base_ref}...{head_ref}"],
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProofDiffError(f"Failed executing git diff: {exc}", code="git_diff_failed") from exc
    if diff_proc.returncode != 0:
        err = diff_proc.stderr.decode("utf-8", errors="replace").strip()
        raise ProofDiffError(
            f"git diff {base_ref}...{head_ref} failed ({err or 'exit non-zero'}).",
            code="git_diff_failed",
        )

    raw_items = [
        chunk.decode("utf-8", errors="replace")
        for chunk in diff_proc.stdout.split(b"\x00")
        if chunk
    ]
    out: list[str] = []
    seen: set[str] = set()
    for raw in raw_items:
        norm = normalize_diff_path(raw, repo_root=root)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out


def _collect_git_diff_line_count(
    repo_root: Path,
    base: str | None,
    head: str = "HEAD",
) -> int | None:
    """Return total added+deleted lines across a git diff range, or ``None`` if unavailable."""
    if not _is_git_repo(repo_root):
        return None
    try:
        head_ref = _validate_git_ref(head, label="head")
        if base is not None:
            base_ref = _validate_git_ref(base, label="base")
            proc = _run_git(
                repo_root,
                ["-c", "core.quotepath=false", "diff", "--no-renames", "--numstat", "-z", f"{base_ref}...{head_ref}"],
            )
        else:
            proc = _run_git(
                repo_root,
                ["-c", "core.quotepath=false", "diff-tree", "--no-commit-id", "--numstat", "-r", "--root", "-z", head_ref],
            )
    except (ProofDiffError, OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    total = 0
    for chunk in proc.stdout.split(b"\x00"):
        if not chunk:
            continue
        parts = chunk.decode("utf-8", errors="replace").split("\t", 2)
        if len(parts) < 2:
            continue
        added_s, deleted_s = parts[0].strip(), parts[1].strip()
        if added_s.isdigit():
            total += int(added_s)
        if deleted_s.isdigit():
            total += int(deleted_s)
    return total


def _is_broad_root_wildcard(norm_pat: str) -> bool:
    """Return True if ``norm_pat`` is root-wide or a wildcard with zero literal path prefix segments."""
    if norm_pat in ("", ".", "/"):
        return True
    if cns_board._has_glob(norm_pat):
        prefix = cns_board._static_prefix(norm_pat)
        literal_segs = [s for s in prefix.split("/") if s and s not in (".", "..")]
        return len(literal_segs) == 0
    return False


def _matches_any_pattern(
    path_str: str,
    patterns: list[str] | tuple[str, ...],
    *,
    case_insensitive: bool = False,
    reject_broad_wildcards: bool = False,
) -> bool:
    norm_p = cns_board.normalize_owned_path(path_str)
    if not norm_p:
        return False
    for raw_pat in patterns:
        norm_pat = cns_board.normalize_owned_path(raw_pat)
        if not norm_pat:
            continue
        if reject_broad_wildcards and _is_broad_root_wildcard(norm_pat):
            continue
        if cns_board.paths_overlap(norm_p, norm_pat, case_insensitive=case_insensitive):
            return True
        if not case_insensitive and cns_security._matches_protected_pattern(norm_p, norm_pat):
            return True
        if case_insensitive and cns_security._matches_protected_pattern(norm_p.lower(), norm_pat.lower()):
            return True
    return False


def classify_blast_radius(
    diff_paths: list[str],
    owns_paths: list[str],
    *,
    protected_paths: tuple[str, ...] | list[str] | None = None,
    allowed_unowned_globs: list[str] | tuple[str, ...] | None = None,
    case_insensitive: bool = False,
) -> dict[str, Any]:
    """Classify changed PR paths into ``in_scope``, ``protected_escapes``, ``allowed_unowned``, and ``unowned_non_protected``.

    Protected paths can NEVER be bypassed via ``allowed_unowned_globs``; they are
    only permitted when explicitly covered by a linked card's ``owns_paths`` (excluding
    overly-broad root wildcards like ``.``, ``*``, or ``**``).
    """
    prot_patterns = tuple(protected_paths) if protected_paths is not None else cns_security.DEFAULT_PROTECTED_PATHS
    allow_globs = tuple(allowed_unowned_globs or ())
    norm_owns = cns_board.normalize_owned_paths(owns_paths)

    in_scope: list[str] = []
    protected_escapes: list[str] = []
    allowed_unowned: list[str] = []
    unowned_non_protected: list[str] = []
    sensitive_files: list[str] = []

    for raw in diff_paths:
        p = cns_board.normalize_owned_path(raw)
        if not p:
            continue
        is_prot = _matches_any_pattern(p, prot_patterns, case_insensitive=case_insensitive)
        is_sens = cns_diff.is_sensitive_path(p)
        if is_sens:
            sensitive_files.append(p)

        # Protected paths require explicit non-root-wildcard ownership; non-protected paths
        # match any valid owns_paths entry.
        owned = _matches_any_pattern(
            p,
            norm_owns,
            case_insensitive=case_insensitive,
            reject_broad_wildcards=is_prot,
        )
        if owned:
            in_scope.append(p)
            continue

        if is_prot:
            protected_escapes.append(p)
            continue

        if _matches_any_pattern(p, allow_globs, case_insensitive=case_insensitive):
            allowed_unowned.append(p)
            continue

        unowned_non_protected.append(p)

    return {
        "total_files": len(in_scope) + len(protected_escapes) + len(allowed_unowned) + len(unowned_non_protected),
        "in_scope": in_scope,
        "protected_escapes": protected_escapes,
        "allowed_unowned": allowed_unowned,
        "unowned_non_protected": unowned_non_protected,
        "sensitive_files": sensitive_files,
        "protected_outside_owns": bool(protected_escapes),
        "non_protected_creep": bool(unowned_non_protected),
    }


def parse_verify_receipt(
    receipt_path: Path,
    raw_ref: str,
    recorded_hash: str | None,
    *,
    expected_card_id: str | None = None,
    expected_epic_name: str | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any] | None:
    """Parse an EOS verification receipt log (v1 or v2) and verify binding, PASS/0, and SHA-256."""
    if not receipt_path.is_file():
        return None
    try:
        text = receipt_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    is_receipt = (
        receipt_path.name.startswith("verify-") and receipt_path.suffix == ".log"
    ) or text.lstrip().startswith("EOS Verification Receipt")
    if not is_receipt:
        return None

    # Parse headers strictly before the STDOUT boundary so command output cannot spoof header fields.
    header_text = text.split("\n--- STDOUT ---\n", 1)[0]

    card_m = _VERIFY_RECEIPT_KV_RE["card"].search(header_text)
    epic_m = _VERIFY_RECEIPT_KV_RE["epic"].search(header_text)
    agent_m = _VERIFY_RECEIPT_KV_RE["agent"].search(header_text)
    head_m = _VERIFY_RECEIPT_KV_RE["git_head"].search(header_text)
    owned_sha_m = _VERIFY_RECEIPT_KV_RE["owned_files_sha256"].search(header_text)
    reads_sha_m = _VERIFY_RECEIPT_KV_RE["reads_files_sha256"].search(header_text)
    cmd_m = _VERIFY_RECEIPT_KV_RE["command"].search(header_text)
    status_m = _VERIFY_RECEIPT_KV_RE["status"].search(header_text)
    exit_m = _VERIFY_RECEIPT_KV_RE["exit_code"].search(header_text)
    fin_m = _VERIFY_RECEIPT_KV_RE["finished"].search(header_text)
    dur_m = _VERIFY_RECEIPT_KV_RE["duration_s"].search(header_text)
    dur_raw_m = _VERIFY_RECEIPT_KV_RE["duration_raw"].search(header_text)
    schema_m = _VERIFY_RECEIPT_KV_RE["receipt_schema"].search(header_text)
    epoch_m = _VERIFY_RECEIPT_KV_RE["claim_epoch"].search(header_text)
    argv_m = _VERIFY_RECEIPT_KV_RE["command_argv_json"].search(header_text)
    summary_m = _VERIFY_RECEIPT_KV_RE["parsed_test_summary"].search(header_text)
    holdout_m = _VERIFY_RECEIPT_KV_RE["holdout_gate"].search(header_text)

    parsed_card = card_m.group(1).strip() if card_m else None
    parsed_epic = epic_m.group(1).strip() if epic_m else None
    status = status_m.group(1).strip().upper() if status_m else "UNKNOWN"
    exit_code = int(exit_m.group(1)) if exit_m else None

    import math

    duration_s: float | None = None
    duration_invalid = False
    if dur_m:
        cand_dur = float(dur_m.group(1))
        if math.isfinite(cand_dur) and cand_dur >= 0.0:
            duration_s = cand_dur
        else:
            duration_invalid = True
    elif dur_raw_m:
        duration_invalid = True

    receipt_schema = schema_m.group(1).strip().lower() if schema_m else "v1"
    claim_epoch = int(epoch_m.group(1)) if epoch_m else None

    command_argv: list[str] | None = None
    if argv_m:
        try:
            loaded_argv = json.loads(argv_m.group(1).strip())
            if isinstance(loaded_argv, list) and all(isinstance(x, str) for x in loaded_argv):
                command_argv = list(loaded_argv)
        except (ValueError, TypeError):
            command_argv = None

    parsed_test_summary = (
        sanitize_public_text(summary_m.group(1).strip(), repo_root=repo_root)
        if summary_m
        else None
    )
    holdout_gate = holdout_m.group(1).strip().upper() if holdout_m else None

    epic_mod = _epic_mod()
    actual_hash: str | None = None
    try:
        actual_hash = epic_mod.hash_evidence_target(receipt_path)
    except Exception:
        actual_hash = None

    hash_matches = bool(recorded_hash and actual_hash and recorded_hash == actual_hash)
    card_matches: bool | None = (
        bool(parsed_card and parsed_card == expected_card_id)
        if expected_card_id is not None
        else None
    )
    epic_matches: bool | None = (
        bool(parsed_epic and parsed_epic == expected_epic_name)
        if expected_epic_name is not None
        else None
    )
    status_pass = status == "PASS"
    exit_code_zero = exit_code == 0
    holdout_ok = holdout_gate != "FAIL"

    binding_ok = (card_matches is not False) and (epic_matches is not False)
    valid = bool(
        status_pass
        and exit_code_zero
        and hash_matches
        and binding_ok
        and holdout_ok
        and not duration_invalid
    )

    return {
        "ref": raw_ref,
        "receipt_schema": receipt_schema,
        "card_id": parsed_card,
        "epic_name": parsed_epic,
        "card_matches": card_matches,
        "epic_matches": epic_matches,
        "agent": agent_m.group(1).strip() if agent_m else None,
        "claim_epoch": claim_epoch,
        "status": status,
        "exit_code": exit_code,
        "command": sanitize_public_text(cmd_m.group(1).strip(), repo_root=repo_root) if cmd_m else None,
        "command_argv": command_argv,
        "parsed_test_summary": parsed_test_summary,
        "holdout_gate": holdout_gate,
        "finished_utc": fin_m.group(1).strip() if fin_m else None,
        "duration_s": duration_s,
        "duration_invalid": duration_invalid,
        "git_head": head_m.group(1).strip() if head_m else None,
        "owned_files_sha256": owned_sha_m.group(1).strip() if owned_sha_m else None,
        "reads_files_sha256": reads_sha_m.group(1).strip() if reads_sha_m else None,
        "sha256": actual_hash,
        "recorded_sha256": recorded_hash,
        "hash_matches": hash_matches,
        "valid": valid,
    }


def _normalize_model_family(raw: str | None) -> str:
    clean = str(raw or "").strip()
    if not clean:
        return ""
    fam = _orchestrator_mod().normalize_model_family(clean)
    return "" if fam == "unknown" else fam


def _extract_audit_attribution(
    card: Any,
    epic_mod: Any,
    *,
    require_cross_model: bool = False,
    sk_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract writer vs auditor agent and model-family attribution via shared orchestrator helper."""
    orch_mod = _orchestrator_mod()
    cm = orch_mod.evaluate_card_cross_model_attribution(
        card,
        sk_cfg=sk_cfg,
        require_cross_model_override=require_cross_model,
    )
    writer_agent = cm["writer_agent"]
    auditor_agent = cm["auditor"]
    raw_writer_fam = cm["writer_family"]
    raw_auditor_fam = cm["auditor_family"]
    writer_family = (
        raw_writer_fam
        if raw_writer_fam != "unknown"
        else (cm["raw_writer_model"] if (cm["allow_unknown"] and cm["raw_writer_model"]) else "")
    )
    auditor_family = (
        raw_auditor_fam
        if raw_auditor_fam != "unknown"
        else (cm["raw_auditor_model"] if (cm["allow_unknown"] and cm["raw_auditor_model"]) else "")
    )

    ov_by = str(card.opt("skeptic_override_by") or "").strip() if callable(getattr(card, "opt", None)) else ""
    ov_kind = str(card.opt("skeptic_override_actor_kind") or "").strip() if callable(getattr(card, "opt", None)) else ""
    ov_reason = str(card.opt("skeptic_override_reason") or "").strip() if callable(getattr(card, "opt", None)) else ""
    ov_at = str(card.opt("skeptic_override_at") or "").strip() if callable(getattr(card, "opt", None)) else ""
    has_override = bool(ov_by or ov_reason)
    skeptic_override_info: dict[str, Any] | None = (
        {
            "by": ov_by or None,
            "actor_kind": ov_kind or None,
            "reason": ov_reason or None,
            "at": ov_at or None,
        }
        if has_override
        else None
    )

    if not auditor_agent and not cm["has_auditor_family"]:
        cross_model_distinct = False
        same_model_self_audit = not has_override
        if has_override:
            ov_lbl = f"{ov_kind or 'human'}: {ov_by or 'unknown'}"
            ov_rsn = f" — {ov_reason}" if ov_reason else ""
            reason = f"Skeptic Override ({ov_lbl}{ov_rsn})"
        else:
            reason = "no independent auditor recorded"
    elif cm["same_agent"]:
        cross_model_distinct = False
        same_model_self_audit = True
        reason = f"self-audit ({writer_agent})"
    elif not cm["writer_allowed"]:
        cross_model_distinct = False
        same_model_self_audit = False
        reason = f"disallowed writer model ({cm['raw_writer_model'] or raw_writer_fam})"
    elif not cm["auditor_allowed"]:
        cross_model_distinct = False
        same_model_self_audit = False
        reason = f"disallowed auditor model ({cm['raw_auditor_model'] or raw_auditor_fam})"
    elif cm["attestation_conflict"]:
        cross_model_distinct = False
        same_model_self_audit = False
        reason = f"attestation conflict ({'; '.join(cm['conflict_details'])})"
    elif cm["has_writer_family"] and cm["has_auditor_family"]:
        if cm["same_family"]:
            cross_model_distinct = False
            same_model_self_audit = True
            reason = f"same model family ({writer_family})"
        else:
            cross_model_distinct = True
            same_model_self_audit = False
            reason = f"{writer_family} != {auditor_family}"
    elif require_cross_model:
        # Fail closed when cross-model sign-off is required and model families are missing/unknown.
        cross_model_distinct = False
        same_model_self_audit = False
        missing_parts: list[str] = []
        if not cm["has_writer_family"]:
            missing_parts.append("writer_model_family")
        if not cm["has_auditor_family"]:
            missing_parts.append("auditor_model_family")
        reason = f"missing/unknown {' & '.join(missing_parts)}"
    elif has_override and not auditor_agent:
        cross_model_distinct = False
        same_model_self_audit = False
        reason = f"Skeptic Override ({ov_kind or 'human'}: {ov_by or 'unknown'})"
    else:
        # Advisory mode (require_cross_model=False): distinct agent handles without model families
        cross_model_distinct = True
        same_model_self_audit = False
        reason = f"{writer_agent or 'writer'} != {auditor_agent or 'auditor'}"

    return {
        "writer_agent": writer_agent or None,
        "writer_model_family": writer_family or None,
        "auditor_agent": auditor_agent or None,
        "auditor_model_family": auditor_family or None,
        "cross_model_distinct": cross_model_distinct,
        "same_model_self_audit": same_model_self_audit,
        "skeptic_override": skeptic_override_info,
        "summary": reason,
    }


def _discover_epics(repo_root: Path, epic_mod: Any) -> list[Any]:
    root = repo_root.resolve()
    epics: list[Any] = []
    seen: set[Path] = set()
    for dirpath, dirnames, _ in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        if any((cur / m / "EPIC.md").is_file() and (cur / m / "work").is_dir() for m in ("_cns", "_eos")):
            resolved = cur.resolve()
            if resolved not in seen:
                seen.add(resolved)
                try:
                    epics.append(epic_mod.load_epic(resolved))
                except epic_mod.CnsError:
                    pass
            dirnames[:] = [d for d in dirnames if d not in _WALK_SKIP_DIRS and d not in ("_cns", "_eos")]
            continue
        dirnames[:] = [d for d in dirnames if d not in _WALK_SKIP_DIRS]
    epics.sort(key=lambda ep: str(ep.root))
    return epics


def _extract_pr_card_ids(pr_meta: dict[str, Any] | None) -> list[str]:
    if not isinstance(pr_meta, dict):
        return []
    head_obj = pr_meta.get("head") if isinstance(pr_meta.get("head"), dict) else {}
    blob = "\n".join([
        str(pr_meta.get("title") or ""),
        str(pr_meta.get("body") or ""),
        str(head_obj.get("ref") or ""),
    ])
    found: list[str] = []
    for m in _EPIC_CARD_ID_RE.finditer(blob):
        qual = f"{m.group(1)}/{m.group(2)}"
        if qual not in found:
            found.append(qual)
    for m in _CARD_ID_RE.finditer(blob):
        cid = m.group(1)
        if cid not in found:
            found.append(cid)
    return found


def _commit_message_card_ids(repo_root: Path, base: str | None, head: str | None) -> list[str]:
    if not base or not head or not _is_git_repo(repo_root):
        return []
    try:
        base_ref = _validate_git_ref(base, label="base")
        head_ref = _validate_git_ref(head, label="head")
    except ProofDiffError:
        return []
    try:
        proc = _run_git(repo_root, ["log", "--format=%s%n%b", f"{base_ref}..{head_ref}"], timeout=10.0)
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    txt = proc.stdout.decode("utf-8", errors="replace")
    return list(dict.fromkeys(_CARD_ID_RE.findall(txt)))


def _has_symlink_component(root: Path, rel_path: str) -> bool:
    cur = root
    for seg in PurePosixPath(rel_path).parts:
        if not seg or seg in (".", ".."):
            return True
        cur = cur / seg
        try:
            if cur.is_symlink():
                return True
        except OSError:
            return True
    return False


def compute_owned_files_sha256(
    repo_root: Path | str,
    owns_paths: list[str] | tuple[str, ...],
    *,
    git_rev: str | None = None,
    case_insensitive: bool = False,
) -> str | None:
    """Compute deterministic SHA-256 over sorted existing files matching ``owns_paths``.

    Hashes ``relpath + "\\0" + file_bytes + "\\0"`` for each matching regular file
    in sorted repo-relative path order, returning ``sha256:empty`` when no
    matching files exist. When ``git_rev`` is given, reads committed git blobs at
    that revision (returning ``None`` fail-closed if git inspection fails).
    """
    norm_owns = cns_board.normalize_owned_paths(list(owns_paths or []))
    if not norm_owns:
        return "sha256:empty"

    root = Path(repo_root).expanduser().resolve()
    file_entries: list[tuple[str, bytes]] = []

    if git_rev is not None:
        try:
            safe_rev = _validate_git_ref(git_rev, label="git_rev")
        except ProofDiffError:
            return None
        try:
            tree_proc = _run_git(
                root,
                ["-c", "core.quotepath=false", "ls-tree", "-r", "-z", safe_rev],
                timeout=10.0,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if tree_proc.returncode != 0:
            return None
        rel_to_blob: dict[str, str] = {}
        for chunk in tree_proc.stdout.split(b"\x00"):
            if not chunk:
                continue
            tab_idx = chunk.find(b"\t")
            if tab_idx <= 0:
                continue
            meta_str = chunk[:tab_idx].decode("utf-8", errors="replace")
            path_str = chunk[tab_idx + 1 :].decode("utf-8", errors="replace")
            parts = meta_str.split()
            if len(parts) < 3:
                continue
            mode, obj_type, obj_sha = parts[0], parts[1], parts[2]
            if obj_type != "blob" or not mode.startswith("100"):
                continue
            rel = cns_board.normalize_owned_path(path_str)
            if not rel:
                continue
            if _matches_any_pattern(rel, norm_owns, case_insensitive=case_insensitive):
                rel_to_blob[rel] = obj_sha
        if not rel_to_blob:
            return "sha256:empty"
        for rel in sorted(rel_to_blob):
            blob_sha = rel_to_blob[rel]
            try:
                blob_proc = _run_git(root, ["cat-file", "blob", blob_sha], timeout=10.0)
            except (OSError, subprocess.SubprocessError):
                return None
            if blob_proc.returncode != 0:
                return None
            file_entries.append((rel, blob_proc.stdout))
    else:
        candidates: list[str] = []
        used_git = False
        if _is_git_repo(root):
            try:
                ls_proc = _run_git(
                    root,
                    ["-c", "core.quotepath=false", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                    timeout=10.0,
                )
                if ls_proc.returncode == 0:
                    used_git = True
                    seen_cands: set[str] = set()
                    for chunk in ls_proc.stdout.split(b"\x00"):
                        if not chunk:
                            continue
                        rel = cns_board.normalize_owned_path(chunk.decode("utf-8", errors="replace"))
                        if rel and rel not in seen_cands:
                            seen_cands.add(rel)
                            candidates.append(rel)
            except (OSError, subprocess.SubprocessError):
                used_git = False
        if not used_git:
            skip_dirs = {
                ".git",
                ".hg",
                ".svn",
                ".cns-site",
                ".cns-board",
                ".cns-chat",
                ".cns-local",
                ".eos-site",
                ".eos-board",
                ".eos-chat",
                ".eos-local",
                ".pytest_cache",
                "__pycache__",
                "node_modules",
                ".lake",
            }
            for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
                dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
                for fn in sorted(filenames):
                    fp = Path(dirpath) / fn
                    if fp.is_symlink():
                        continue
                    try:
                        rel = cns_board.normalize_owned_path(fp.relative_to(root).as_posix())
                    except ValueError:
                        continue
                    if rel:
                        candidates.append(rel)
        for rel in sorted(set(candidates)):
            if not _matches_any_pattern(rel, norm_owns, case_insensitive=case_insensitive):
                continue
            if _has_symlink_component(root, rel):
                continue
            cand = root / rel
            try:
                resolved_cand = cand.resolve()
                if resolved_cand != root and not resolved_cand.is_relative_to(root):
                    continue
                if not cand.is_file() or cand.is_symlink():
                    continue
                file_entries.append((rel, cand.read_bytes()))
            except OSError:
                continue

    if not file_entries:
        return "sha256:empty"
    h = hashlib.sha256()
    for rel, data in sorted(file_entries, key=lambda item: item[0]):
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(data)
        h.update(b"\x00")
    return f"sha256:{h.hexdigest()}"


def _check_git_head_drift(
    repo_root: Path,
    receipt_git_head: str | None,
    head_ref: str,
    card_owns_paths: list[str],
    diff_paths: list[str],
    *,
    case_insensitive: bool = False,
    receipt_relpath: str | None = None,
    receipt_owned_sha256: str | None = None,
) -> tuple[bool, list[str], str | None]:
    """Return ``(drifted, drifted_files, reason)`` checking commits from ``receipt_git_head..head_ref``."""
    head_sha = str(receipt_git_head or "").strip()
    if not head_sha or head_sha.lower() == "unknown":
        return True, [], "missing receipt Git HEAD"
    try:
        safe_rec = _validate_git_ref(head_sha, label="receipt Git HEAD")
        safe_head = _validate_git_ref(head_ref, label="head")
    except ProofDiffError as exc:
        return True, [], str(exc)

    rec_rev_proc = _run_git(repo_root, ["rev-parse", "--verify", "--quiet", f"{safe_rec}^{{commit}}"], timeout=10.0)
    head_rev_proc = _run_git(repo_root, ["rev-parse", "--verify", "--quiet", f"{safe_head}^{{commit}}"], timeout=10.0)
    if rec_rev_proc.returncode != 0 or head_rev_proc.returncode != 0:
        return True, [], f"unable to resolve Git HEAD {safe_rec[:12]} or {safe_head}"
    rec_sha = rec_rev_proc.stdout.decode("utf-8", errors="replace").strip()
    resolved_head_sha = head_rev_proc.stdout.decode("utf-8", errors="replace").strip()

    anc_proc = _run_git(repo_root, ["merge-base", "--is-ancestor", rec_sha, resolved_head_sha], timeout=10.0)
    if anc_proc.returncode != 0:
        return True, [], f"receipt Git HEAD {safe_rec[:12]} is not an ancestor of {safe_head}"

    if rec_sha == resolved_head_sha:
        return False, [], None

    diff_proc = _run_git(
        repo_root,
        ["-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", "-z", f"{rec_sha}..{resolved_head_sha}"],
        timeout=10.0,
    )
    if diff_proc.returncode != 0:
        return True, [], f"failed diffing {safe_rec[:12]}..{safe_head}"

    changed_since = [
        cns_board.normalize_owned_path(chunk.decode("utf-8", errors="replace"))
        for chunk in diff_proc.stdout.split(b"\x00")
        if chunk
    ]
    changed_since = [p for p in changed_since if p]
    if not changed_since:
        return False, [], None

    norm_owns = cns_board.normalize_owned_paths(card_owns_paths)
    drifted: list[str] = []
    if norm_owns:
        for p in changed_since:
            if _matches_any_pattern(p, norm_owns, case_insensitive=case_insensitive):
                drifted.append(p)
    else:
        pr_code_set = {
            p for p in diff_paths
            if "/_eos/" not in f"/{p}" and not p.startswith("_eos/")
        }
        for p in changed_since:
            if p in pr_code_set:
                drifted.append(p)

    if not drifted:
        return False, [], None

    # Allow normal 1-commit PR flow: edit -> verify -> release -> single commit -> check-pr,
    # ONLY when receipt_git_head == receipt_commit^1, zero later commits touched owns_paths,
    # and Owned Files SHA-256 (when present) matches committed git blobs at receipt_commit.
    clean_rec_rel = str(receipt_relpath or "").strip()
    if (
        norm_owns
        and clean_rec_rel
        and not clean_rec_rel.startswith("-")
        and not _CTRL_OR_BIDI_RE.search(clean_rec_rel)
        and ".." not in PurePosixPath(clean_rec_rel).parts
    ):
        rc_proc = _run_git(
            repo_root,
            ["log", "-n", "1", "--format=%H", resolved_head_sha, "--", clean_rec_rel],
            timeout=10.0,
        )
        receipt_commit = rc_proc.stdout.decode("utf-8", errors="replace").strip() if rc_proc.returncode == 0 else ""
        if receipt_commit:
            parent_proc = _run_git(
                repo_root,
                ["rev-parse", "--verify", "--quiet", f"{receipt_commit}^1"],
                timeout=10.0,
            )
            parent_sha = parent_proc.stdout.decode("utf-8", errors="replace").strip() if parent_proc.returncode == 0 else ""
            if parent_sha and parent_sha == rec_sha:
                after_proc = _run_git(
                    repo_root,
                    ["-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", "-z", f"{receipt_commit}..{resolved_head_sha}"],
                    timeout=10.0,
                )
                if after_proc.returncode != 0:
                    return True, drifted, f"failed diffing {receipt_commit[:12]}..{safe_head}"
                changed_after = [
                    cns_board.normalize_owned_path(chunk.decode("utf-8", errors="replace"))
                    for chunk in after_proc.stdout.split(b"\x00")
                    if chunk
                ]
                drifted_after = [
                    p for p in changed_after
                    if p and _matches_any_pattern(p, norm_owns, case_insensitive=case_insensitive)
                ]
                if drifted_after:
                    return (
                        True,
                        drifted_after,
                        f"{len(drifted_after)} file(s) changed after receipt commit ({receipt_commit[:12]}..{safe_head})",
                    )
                committed_sha = compute_owned_files_sha256(
                    repo_root,
                    norm_owns,
                    git_rev=receipt_commit,
                    case_insensitive=case_insensitive,
                )
                rec_owned_sha = str(receipt_owned_sha256 or "").strip()
                if not rec_owned_sha:
                    return (
                        True,
                        drifted,
                        f"missing Owned Files SHA-256 at receipt commit {receipt_commit[:12]}",
                    )
                if not committed_sha or committed_sha != rec_owned_sha:
                    return (
                        True,
                        drifted,
                        f"owned files SHA-256 mismatch at receipt commit {receipt_commit[:12]}",
                    )
                return False, [], None

    return True, drifted, f"{len(drifted)} file(s) changed after verify ({safe_rec[:12]}..{safe_head})"


def _is_eos_internal_state_path(norm_path: str) -> bool:
    """Return True for ``_eos/`` epic metadata or ephemeral ``.eos-*`` runtime state dirs."""
    if not norm_path:
        return True
    if "/_cns/" in f"/{norm_path}" or norm_path.startswith("_cns/") or "/_eos/" in f"/{norm_path}" or norm_path.startswith("_eos/"):
        return True
    return norm_path.startswith((".cns-board/", ".cns-local/", ".cns-site/", ".cns-chat/", ".eos-board/", ".eos-local/", ".eos-site/", ".eos-chat/"))


def _check_strict_non_eos_head_drift(
    root: Path,
    rec_head: Any,
    current_head: str,
    receipt_relpaths: Sequence[str],
) -> tuple[bool, str | None]:
    """Fail closed when any non-``_eos/`` file changed between ``rec_head`` and ``current_head``."""
    head_sha = str(rec_head or "").strip()
    if not head_sha or head_sha.lower() == "unknown":
        return True, "missing receipt Git HEAD"
    try:
        safe_rec = _validate_git_ref(head_sha, label="receipt Git HEAD")
        safe_head = _validate_git_ref(current_head, label="head")
    except ProofDiffError as exc:
        return True, str(exc)

    rec_rev = _run_git(root, ["rev-parse", "--verify", "--quiet", f"{safe_rec}^{{commit}}"], timeout=10.0)
    if rec_rev.returncode != 0:
        return True, f"unable to resolve Git HEAD {safe_rec[:12]}"
    rec_sha = rec_rev.stdout.decode("utf-8", errors="replace").strip()
    if not rec_sha or rec_sha == current_head:
        return False, None

    dp = _run_git(
        root,
        ["-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", "-z", f"{rec_sha}..{current_head}"],
        timeout=10.0,
    )
    if dp.returncode != 0:
        return True, f"failed diffing {safe_rec[:12]}..{safe_head[:12]}"

    receipt_set = set(receipt_relpaths)
    non_eos_drifted: list[str] = []
    for chunk in dp.stdout.split(b"\x00"):
        if not chunk:
            continue
        np = cns_board.normalize_owned_path(chunk.decode("utf-8", errors="replace"))
        if _is_eos_internal_state_path(np):
            continue
        if np in receipt_set and not np.startswith("-") and not _CTRL_OR_BIDI_RE.search(np) and ".." not in PurePosixPath(np).parts:
            rc_proc = _run_git(
                root,
                ["log", "-n", "1", "--format=%H", current_head, "--", np],
                timeout=10.0,
            )
            receipt_commit = rc_proc.stdout.decode("utf-8", errors="replace").strip() if rc_proc.returncode == 0 else ""
            if receipt_commit:
                parent_proc = _run_git(
                    root,
                    ["rev-parse", "--verify", "--quiet", f"{receipt_commit}^1"],
                    timeout=10.0,
                )
                parent_sha = parent_proc.stdout.decode("utf-8", errors="replace").strip() if parent_proc.returncode == 0 else ""
                if parent_sha and parent_sha == rec_sha:
                    if receipt_commit == current_head:
                        continue
                    after_proc = _run_git(
                        root,
                        ["-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", "-z", f"{receipt_commit}..{current_head}"],
                        timeout=10.0,
                    )
                    if after_proc.returncode == 0:
                        after_paths = [
                            cns_board.normalize_owned_path(c.decode("utf-8", errors="replace"))
                            for c in after_proc.stdout.split(b"\x00")
                            if c
                        ]
                        if all(_is_eos_internal_state_path(p) for p in after_paths):
                            continue
        non_eos_drifted.append(np)

    if non_eos_drifted:
        preview = ", ".join(non_eos_drifted[:3])
        return True, f"{len(non_eos_drifted)} non-_eos/ file(s) changed after verify ({safe_rec[:12]}..{safe_head[:12]}): {preview}"
    return False, None


def _is_verify_receipt_ref(ref: str) -> bool:
    """Return True when ``ref`` looks like a SwarmCNS verification receipt log."""
    clean = str(ref or "").strip()
    if not clean:
        return False
    name = PurePosixPath(clean.replace("\\", "/")).name
    return name.startswith("verify-") and name.endswith(".log")


def _norm_sha256_prefixed(raw: Any, epic_mod: Any) -> str:
    """Normalize ``sha256:<hex>`` or bare ``<hex>`` into canonical ``sha256:<lowercase_hex>``."""
    hex_part = epic_mod.normalize_evidence_digest(str(raw or "").strip())
    return f"sha256:{hex_part}" if hex_part else ""


def _extract_card_receipt_state_from_text(
    card_text: str,
    epic_mod: Any,
) -> dict[str, Any]:
    """Extract card status, normalized verify receipt refs, and recorded hashes from Markdown."""
    fm_txt, _body_txt, _end = epic_mod.split_front_matter(card_text or "")
    meta: dict[str, Any] = {}
    if fm_txt is not None:
        try:
            loaded = cns_config.yaml_safe_load(fm_txt) or {}
            if isinstance(loaded, dict):
                meta = loaded
        except Exception:
            meta = {}
    status = str(meta.get("status") or "").strip().lower()
    raw_ev = meta.get("evidence")
    ev_list = [str(x) for x in raw_ev] if isinstance(raw_ev, list) else []
    ev_hashes_raw = meta.get("evidence_hashes")
    ev_hashes: dict[str, str] = {}
    if isinstance(ev_hashes_raw, dict):
        for k, v in ev_hashes_raw.items():
            if k is not None and v is not None:
                norm_k = cns_board.normalize_owned_path(str(k).strip())
                ev_hashes[norm_k or str(k).strip()] = _norm_sha256_prefixed(v, epic_mod)
    verify_refs: list[str] = []
    for raw_item in ev_list:
        parsed_ref = epic_mod.parse_evidence_ref(raw_item)
        norm_ref = cns_board.normalize_owned_path(parsed_ref or raw_item)
        if _is_verify_receipt_ref(norm_ref):
            if norm_ref not in verify_refs:
                verify_refs.append(norm_ref)
        m_hash = re.search(r"\[(sha256:[0-9a-fA-F]{64}|[0-9a-fA-F]{64})\]", raw_item)
        if m_hash and norm_ref and norm_ref not in ev_hashes:
            ev_hashes[norm_ref] = _norm_sha256_prefixed(m_hash.group(1), epic_mod)
    for k in ev_hashes:
        if _is_verify_receipt_ref(k) and k not in verify_refs:
            verify_refs.append(k)
    return {
        "status": status,
        "verify_refs": verify_refs,
        "evidence_hashes": ev_hashes,
    }


def _load_verify_receipts_mirror_safe(repo_root: Path) -> tuple[bool, dict[str, dict[str, Any]], str | None]:
    """Safely load ``.cns-local/verify_receipts.jsonl`` (or ``.eos-local/...``) keyed by ``receipt_sha256``."""
    try:
        prim = cns_worktree.resolve_primary_repo_root(repo_root)
    except Exception:
        prim = repo_root
    local_dir = cns_config.resolve_repo_state_dir(prim, ".cns-local", ".eos-local")
    if local_dir.is_symlink():
        return True, {}, f"Refusing symlinked {local_dir.name} directory: {local_dir}"
    mirror_path = local_dir / "verify_receipts.jsonl"
    if mirror_path.is_symlink():
        return True, {}, f"Refusing symlinked verify_receipts mirror: {mirror_path}"
    if not mirror_path.is_file():
        return False, {}, None
    rows: dict[str, dict[str, Any]] = {}
    try:
        raw_lines = mirror_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return True, {}, f"Unable to read verify_receipts mirror: {exc}"
    for raw_line in raw_lines:
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
        except ValueError:
            continue
        if isinstance(item, dict):
            sha = str(item.get("receipt_sha256") or "").strip()
            if sha:
                rows[sha] = item
    return True, rows, None


def _git_show_bytes(repo_root: Path, ref: str, rel_path: str) -> bytes | None:
    try:
        safe_ref = _validate_git_ref(ref, label="git_show_ref")
    except ProofDiffError:
        return None
    rel_posix = PurePosixPath(str(rel_path).replace("\\", "/")).as_posix()
    if not rel_posix or rel_posix.startswith("-") or ".." in PurePosixPath(rel_posix).parts:
        return None
    try:
        proc = _run_git(repo_root, ["show", f"{safe_ref}:{rel_posix}"], timeout=10.0)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def _is_git_untracked_or_ignored_path(repo_root: Path, rel_paths: Sequence[str]) -> bool:
    for rel in rel_paths:
        clean = str(rel or "").strip()
        if not clean or clean.startswith("-"):
            continue
        ls_proc = _run_git(repo_root, ["ls-files", "--error-unmatch", "--", clean], timeout=5.0)
        if ls_proc.returncode == 0:
            return False
    return True


def _is_git_ignored_path(repo_root: Path, rel_paths: Sequence[str]) -> bool:
    for rel in rel_paths:
        clean = str(rel or "").strip()
        if not clean or clean.startswith("-"):
            continue
        ig_proc = _run_git(repo_root, ["check-ignore", "-q", "--", clean], timeout=5.0)
        if ig_proc.returncode == 0:
            return True
    return False


def check_receipt_integrity(
    repo_root: Path | str,
    epic_obj: Any,
    card: Any,
    *,
    base_ref: str | None = None,
    head_ref: str | None = None,
    diff_paths: Sequence[str] | None = None,
    strict: bool = False,
    require_hashes: bool = True,
    require_committed_receipts: bool = False,
    require_head_match: bool = True,
    strict_head: bool = False,
    check_mirror: bool = False,
    check_live_owned_sha: bool = False,
    enforce_v2_fields: bool = False,
    case_insensitive: bool = False,
    trusted_receipt_shas: Sequence[str] | Mapping[str, Any] | None = None,
    is_private: bool = False,
    is_epic_private: bool = False,
    tracked_only: bool = False,
    ignored_paths: set[str] | frozenset[str] | None = None,
    epic_mod: Any = None,
) -> dict[str, Any]:
    """Unified verification-receipt integrity checker shared by ``check-pr``, ``validate``, ``stale``, and orchestrator.

    Verifies:
      1. Receipt resolution and absence of missing ``verify-*.log`` evidence refs.
      2. Receipt header parsing (`Card:`, `Epic:`, `Status: PASS`, `Exit Code: 0`,
         `Holdout Gate != FAIL`, valid `Duration (s)`, and SHA-256 match against card
         ``evidence_hashes`` / inline digest).
      3. Optional ``Owned Files SHA-256`` and ``Git HEAD`` drift checks (including
         1-commit PR flow validation and optional ``strict_head`` non-``_cns/`` check).
      4. Optional committed-receipt check (``require_committed_receipts``) and
         local ``.cns-local/verify_receipts.jsonl`` mirror check (``check_mirror``).
      5. Same-PR forged/mutated receipt detection relative to ``base_ref``:
         - Fails closed under ``strict=True`` (and marks ``receipt_or_hash_mutated_from_base=True``)
           when an already-committed receipt file or card receipt SHA-256 from ``base_ref``
           is mutated or replaced in the PR/working tree, or when a receipt is added/replaced
           on a card already ``done``/verified at ``base_ref``, unless matched against an
           independent base-branch receipt or ``trusted_receipt_shas``.
         - Also detects multi-commit post-verify receipt edits where a receipt file is modified
           in a later commit whose ``Git HEAD`` points to an older ancestor.
         - Preserves legitimate 1-commit PR flows where a brand-new card (or ``todo`` card
           with no prior receipt at ``base_ref``) is verified and committed cleanly.
    """
    em = epic_mod if epic_mod is not None else _epic_mod()
    root = Path(repo_root).expanduser().resolve()

    trusted_sha_set: set[str] = set()
    if isinstance(trusted_receipt_shas, Mapping):
        raw_vals = list(trusted_receipt_shas.values())
    elif trusted_receipt_shas is not None:
        raw_vals = list(trusted_receipt_shas)
    else:
        raw_vals = []
    for item in raw_vals:
        norm_sha = _norm_sha256_prefixed(item, em)
        if norm_sha:
            trusted_sha_set.add(norm_sha)

    has_git = _is_git_repo(root)
    eff_head_ref = str(head_ref or "HEAD").strip() or "HEAD"
    resolved_head_sha: str | None = None
    if has_git:
        try:
            safe_head = _validate_git_ref(eff_head_ref, label="head")
            rev_p = _run_git(root, ["rev-parse", "--verify", "--quiet", f"{safe_head}^{{commit}}"], timeout=5.0)
            if rev_p.returncode == 0:
                resolved_head_sha = rev_p.stdout.decode("utf-8", errors="replace").strip() or None
            else:
                has_git = False
        except ProofDiffError:
            has_git = False

    ev_refs = list(card.lst("evidence"))
    raw_ev_hashes = dict(getattr(card, "evidence_hashes", {}) or {})
    ev_hashes: dict[str, str] = {}
    for k, v in raw_ev_hashes.items():
        if k is not None and v is not None:
            ev_hashes[str(k)] = _norm_sha256_prefixed(v, em)

    card_receipts: list[dict[str, Any]] = []
    card_receipt_refs: list[str] = []
    receipt_relpaths: list[str] = []
    missing_evidence_refs: list[str] = []
    unhashed_receipts: list[str] = []
    uncommitted_receipts: list[str] = []
    issues: list[str] = []
    reasons: list[str] = []
    remediation: list[str] = []
    total_verify_duration_s = 0.0

    for raw_ev in ev_refs:
        parsed_ref = em.parse_evidence_ref(raw_ev)
        norm_ref = parsed_ref or raw_ev
        resolved_ev: Path | None = None
        if epic_obj is not None:
            resolved_ev = em.resolve_evidence_path(
                epic_obj,
                norm_ref,
                repo_root=getattr(epic_obj, "repo_root", None) or root,
            )
        else:
            try:
                cand_ev = (root / norm_ref).resolve()
                if cand_ev.is_relative_to(root) and cand_ev.is_file():
                    resolved_ev = cand_ev
            except OSError:
                resolved_ev = None

        if resolved_ev is None:
            looks_like_receipt = _is_verify_receipt_ref(str(norm_ref))
            if tracked_only and not looks_like_receipt:
                ev_cands: list[str] = [str(norm_ref)]
                if epic_obj is not None:
                    try:
                        ep_root = Path(getattr(epic_obj, "root", ""))
                        cand_p = (ep_root / str(norm_ref)).resolve()
                        if cand_p.is_relative_to(root):
                            ev_cands.append(cand_p.relative_to(root).as_posix())
                    except OSError:
                        pass
                if (
                    (ignored_paths and any(c in ignored_paths for c in ev_cands))
                    or (has_git and _is_git_ignored_path(root, ev_cands))
                ):
                    continue
            if parsed_ref is not None or looks_like_receipt:
                missing_evidence_refs.append(str(norm_ref))
            continue

        recorded_hash = ev_hashes.get(norm_ref) or ev_hashes.get(cns_board.normalize_owned_path(norm_ref))
        rec = parse_verify_receipt(
            resolved_ev,
            norm_ref,
            recorded_hash,
            expected_card_id=card.id,
            expected_epic_name=(epic_obj.name if epic_obj is not None else None),
            repo_root=root,
        )
        if rec is None:
            continue

        rec_rel: str | None = None
        try:
            res_ev = resolved_ev.resolve()
            if res_ev.is_relative_to(root):
                rec_rel = res_ev.relative_to(root).as_posix()
                receipt_relpaths.append(rec_rel)
        except OSError:
            rec_rel = None
        rec["_repo_relpath"] = rec_rel
        rec["mutated_from_base"] = False

        if rec.get("duration_s") is not None:
            total_verify_duration_s += float(rec["duration_s"])

        if recorded_hash is None:
            unhashed_receipts.append(norm_ref)

        # Evaluate per-receipt parsing/hash/v2 validity
        eff_hash_ok = bool(rec.get("hash_matches")) or (not require_hashes and recorded_hash is None)
        v2_ok = True
        if enforce_v2_fields and rec.get("receipt_schema") == "v2":
            if rec.get("duration_s") is None:
                v2_ok = False
                issues.append("v2_missing_duration")
                reasons.append(f"v2 verification receipt {norm_ref} is missing Duration (s).")
            if not rec.get("owned_files_sha256"):
                v2_ok = False
                issues.append("v2_missing_owned_sha")
                reasons.append(f"v2 verification receipt {norm_ref} is missing Owned Files SHA-256.")

        if not eff_hash_ok:
            issues.append("receipt_hash_mismatch")
            reasons.append(f"receipt {norm_ref} SHA-256 mismatch or missing evidence_hashes entry")
        if rec.get("card_matches") is False:
            issues.append("receipt_card_mismatch")
            reasons.append(
                f"verification receipt {norm_ref} targets card {rec.get('card_id')!r}, expected {card.id!r}"
            )
        if rec.get("epic_matches") is False:
            issues.append("receipt_epic_mismatch")
            reasons.append(
                f"verification receipt {norm_ref} targets epic {rec.get('epic_name')!r}, expected {getattr(epic_obj, 'name', None)!r}"
            )
        if rec.get("holdout_gate") == "FAIL":
            issues.append("receipt_holdout_failed")
            reasons.append(f"receipt {norm_ref} holdout gate failed")
        if rec.get("duration_invalid"):
            issues.append("receipt_duration_invalid")
            reasons.append(f"receipt {norm_ref} has invalid Duration (s)")
        if rec.get("status") != "PASS" or rec.get("exit_code") != 0:
            issues.append("receipt_failed_status")
            reasons.append(
                f"receipt {norm_ref} failed validation (status={rec.get('status')}, exit_code={rec.get('exit_code')})"
            )

        if not require_hashes and recorded_hash is None:
            rec_eff_valid = bool(
                rec.get("status") == "PASS"
                and rec.get("exit_code") == 0
                and rec.get("card_matches") is not False
                and rec.get("epic_matches") is not False
                and rec.get("holdout_gate") != "FAIL"
                and not rec.get("duration_invalid")
                and v2_ok
            )
        else:
            rec_eff_valid = bool(rec.get("valid")) and v2_ok
        rec["effective_valid"] = rec_eff_valid

        if require_committed_receipts and has_git:
            rel_cands = [c for c in (rec_rel, norm_ref) if c]
            if rel_cands and _is_git_untracked_or_ignored_path(root, rel_cands):
                uncommitted_receipts.append(norm_ref)
                issues.append("uncommitted_receipt")
                reasons.append(f"uncommitted/gitignored verification receipt requires committed proof: {norm_ref}")

        card_receipt_refs.append(norm_ref)
        card_receipts.append(rec)

    if missing_evidence_refs:
        issues.append("missing_evidence")
        reasons.append(
            f"card {card.id} references missing evidence file(s): {', '.join(missing_evidence_refs[:5])}"
        )

    # Check Git HEAD drift & owned_files_sha256 / reads_files_sha256 binding
    card_owns = card.lst("owns_paths")
    norm_owns = cns_board.normalize_owned_paths(card_owns)
    card_reads = card.lst("reads_paths") if hasattr(card, "lst") else []
    norm_reads = cns_board.normalize_owned_paths(card_reads) if card_reads else []
    card_head_drifted = False
    card_drifted_files: list[str] = []

    if require_head_match and has_git and resolved_head_sha and card_receipts:
        diff_list = list(diff_paths) if diff_paths is not None else []
        for rec in card_receipts:
            rec_head = rec.get("git_head")
            rec_rel = rec.get("_repo_relpath")
            fallback_diff_paths = list(diff_list)
            if not fallback_diff_paths and not norm_owns and rec_head and str(rec_head).strip().lower() != "unknown":
                try:
                    safe_rec = _validate_git_ref(str(rec_head), label="receipt Git HEAD")
                    dp = _run_git(
                        root,
                        ["-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", "-z", f"{safe_rec}..{resolved_head_sha}"],
                        timeout=10.0,
                    )
                    if dp.returncode == 0:
                        for chunk in dp.stdout.split(b"\x00"):
                            if not chunk:
                                continue
                            np = cns_board.normalize_owned_path(chunk.decode("utf-8", errors="replace"))
                            if np and np not in receipt_relpaths:
                                fallback_diff_paths.append(np)
                except ProofDiffError:
                    pass

            drifted, dfiles, drift_reason = _check_git_head_drift(
                root,
                rec_head,
                eff_head_ref,
                card_owns,
                fallback_diff_paths,
                case_insensitive=case_insensitive,
                receipt_relpath=rec_rel,
                receipt_owned_sha256=rec.get("owned_files_sha256"),
            )
            if not drifted and check_live_owned_sha and norm_owns and rec.get("owned_files_sha256"):
                live_sha = compute_owned_files_sha256(root, norm_owns, case_insensitive=case_insensitive)
                if not live_sha or live_sha != str(rec.get("owned_files_sha256")).strip():
                    drifted = True
                    drift_reason = f"owned files SHA-256 mismatch against working tree ({str(rec.get('owned_files_sha256'))[:19]} != {str(live_sha)[:19]})"
            elif not drifted and strict_head and norm_owns and rec.get("owned_files_sha256"):
                committed_sha = compute_owned_files_sha256(root, norm_owns, git_rev=resolved_head_sha, case_insensitive=case_insensitive)
                if not committed_sha or committed_sha != str(rec.get("owned_files_sha256")).strip():
                    drifted = True
                    drift_reason = f"owned files SHA-256 mismatch at HEAD {resolved_head_sha[:12]}"

            if not drifted and norm_reads and rec.get("reads_files_sha256"):
                live_reads_sha = (
                    compute_owned_files_sha256(root, norm_reads, case_insensitive=case_insensitive)
                    if check_live_owned_sha
                    else compute_owned_files_sha256(root, norm_reads, git_rev=resolved_head_sha, case_insensitive=case_insensitive)
                )
                if not live_reads_sha or live_reads_sha != str(rec.get("reads_files_sha256")).strip():
                    drifted = True
                    drift_reason = (
                        f"reads_paths contract SHA-256 mismatch "
                        f"({str(rec.get('reads_files_sha256'))[:19]} != {str(live_reads_sha)[:19]})"
                    )
                    issues.append("reads_paths_drifted")

            if strict_head and not drifted:
                strict_drifted, strict_reason = _check_strict_non_eos_head_drift(
                    root,
                    rec_head,
                    resolved_head_sha,
                    receipt_relpaths,
                )
                if strict_drifted:
                    drifted = True
                    drift_reason = strict_reason

            rec["head_drifted"] = drifted
            rec["drifted_files"] = dfiles
            rec["drift_reason"] = drift_reason
            if drifted:
                card_head_drifted = True
                issues.append("receipt_head_drift")
                raw_rsn = drift_reason or f"receipt {rec['ref']} Git HEAD drift detected"
                if "post-verify git head drift" not in raw_rsn.lower():
                    raw_rsn = f"post-verify Git HEAD drift on {rec['ref']}: {raw_rsn}"
                reasons.append(raw_rsn)
                for df in dfiles:
                    if df not in card_drifted_files:
                        card_drifted_files.append(df)
    else:
        for rec in card_receipts:
            rec["head_drifted"] = False
            rec["drifted_files"] = []
            rec["drift_reason"] = None
            if check_live_owned_sha and norm_owns and rec.get("owned_files_sha256"):
                live_sha = compute_owned_files_sha256(root, norm_owns, case_insensitive=case_insensitive)
                if not live_sha or live_sha != str(rec.get("owned_files_sha256")).strip():
                    card_head_drifted = True
                    rec["head_drifted"] = True
                    rec["drift_reason"] = f"owned files SHA-256 mismatch ({str(rec.get('owned_files_sha256'))[:19]} != {str(live_sha)[:19]})"
                    issues.append("owned_files_sha_mismatch")
                    reasons.append(rec["drift_reason"])
            if norm_reads and rec.get("reads_files_sha256") and not rec.get("head_drifted"):
                live_reads_sha = compute_owned_files_sha256(root, norm_reads, case_insensitive=case_insensitive)
                if not live_reads_sha or live_reads_sha != str(rec.get("reads_files_sha256")).strip():
                    card_head_drifted = True
                    rec["head_drifted"] = True
                    rec["drift_reason"] = (
                        f"reads_paths contract SHA-256 mismatch "
                        f"({str(rec.get('reads_files_sha256'))[:19]} != {str(live_reads_sha)[:19]})"
                    )
                    issues.append("reads_paths_drifted")
                    reasons.append(rec["drift_reason"])

    # Optional mirror check (.cns-local/verify_receipts.jsonl)
    mirror_checked = False
    mirror_mismatch = False
    if check_mirror and card_receipts:
        mirror_present, mirror_rows, mirror_err = _load_verify_receipts_mirror_safe(root)
        if mirror_err:
            mirror_checked = True
            mirror_mismatch = True
            issues.append("receipt_mirror_error")
            reasons.append(mirror_err)
        elif mirror_present:
            mirror_checked = True
            for rec in card_receipts:
                r_sha = rec.get("sha256")
                mrow = mirror_rows.get(r_sha) if r_sha else None
                if mrow is not None:
                    if (
                        mrow.get("card_id") != card.id
                        or (epic_obj is not None and mrow.get("epic") != epic_obj.name)
                        or mrow.get("status") != rec.get("status")
                        or mrow.get("exit_code") != rec.get("exit_code")
                        or (
                            rec.get("owned_files_sha256")
                            and mrow.get("owned_files_sha256") != rec.get("owned_files_sha256")
                        )
                        or (
                            rec.get("holdout_gate") is not None
                            and mrow.get("holdout_gate") is not None
                            and mrow.get("holdout_gate") != rec.get("holdout_gate")
                        )
                    ):
                        mirror_mismatch = True
                        issues.append("receipt_mirror_mismatch")
                        reasons.append(f"Verification receipt {rec['ref']} mismatches verify_receipts.jsonl mirror.")
                elif rec.get("receipt_schema") == "v2":
                    mirror_mismatch = True
                    issues.append("receipt_missing_from_mirror")
                    reasons.append(
                        f"v2 verification receipt {rec['ref']} [{str(r_sha or '')[:19]}] was not recorded in verify_receipts.jsonl."
                    )

    # Same-PR forged/mutated receipt detection relative to base_ref (or multi-commit post-verify receipt edits)
    receipt_or_hash_mutated_from_base = False
    forged_or_mutated_receipts: list[dict[str, Any]] = []
    if has_git and resolved_head_sha and (base_ref is not None or require_head_match or strict):
        eff_base_sha: str | None = None
        if base_ref is not None and str(base_ref).strip():
            try:
                eff_base_sha = _resolve_approved_base_commit(root, str(base_ref), eff_head_ref)
            except ProofDiffError:
                eff_base_sha = None

        base_card_state: dict[str, Any] = {"status": "", "verify_refs": [], "evidence_hashes": {}}
        if eff_base_sha and epic_obj is not None:
            card_rel = cns_board.normalize_owned_path(epic_obj.display(card.path))
            base_card_bytes = _git_show_bytes(root, eff_base_sha, card_rel)
            if base_card_bytes is not None:
                base_card_state = _extract_card_receipt_state_from_text(
                    base_card_bytes.decode("utf-8", errors="replace"),
                    em,
                )

        base_verify_refs = set(base_card_state.get("verify_refs") or [])
        base_ev_hashes = dict(base_card_state.get("evidence_hashes") or {})
        base_status = str(base_card_state.get("status") or "")
        card_already_done_or_verified_at_base = bool(eff_base_sha) and (
            base_status == "done" or bool(base_verify_refs) or any(_is_verify_receipt_ref(k) for k in base_ev_hashes)
        )

        # Normalized lookup for current card hashes
        cur_norm_hashes: dict[str, str] = {}
        for hk, hv in ev_hashes.items():
            cur_norm_hashes[cns_board.normalize_owned_path(hk)] = hv
            cur_norm_hashes[hk] = hv

        for rec in card_receipts:
            norm_ref = str(rec.get("ref") or "")
            norm_ref_key = cns_board.normalize_owned_path(norm_ref)
            rec_rel = rec.get("_repo_relpath")
            actual_sha = _norm_sha256_prefixed(rec.get("sha256"), em)
            recorded_sha = _norm_sha256_prefixed(rec.get("recorded_sha256"), em)
            is_trusted = bool(actual_sha and actual_sha in trusted_sha_set)
            mutated_reason: str | None = None

            if eff_base_sha and rec_rel:
                base_rec_bytes = _git_show_bytes(root, eff_base_sha, rec_rel)
                if base_rec_bytes is not None:
                    base_rec_sha = "sha256:" + hashlib.sha256(base_rec_bytes).hexdigest()
                    if actual_sha != base_rec_sha and not is_trusted:
                        mutated_reason = (
                            f"Verification receipt `{norm_ref}` on `{card.id}` was mutated relative to base "
                            f"`{base_ref}` ({base_rec_sha[:19]} -> {actual_sha[:19]}) without matching an independent "
                            "base-branch or CI-written receipt."
                        )
                    elif (
                        norm_ref_key in base_ev_hashes
                        and recorded_sha != base_ev_hashes[norm_ref_key]
                        and not is_trusted
                    ):
                        mutated_reason = (
                            f"Card `{card.id}` recorded SHA-256 for `{norm_ref}` was mutated relative to base "
                            f"`{base_ref}` ({base_ev_hashes[norm_ref_key][:19]} -> {recorded_sha[:19]})."
                        )
                else:
                    if card_already_done_or_verified_at_base and not is_trusted:
                        mutated_reason = (
                            f"Verification receipt `{norm_ref}` was added/replaced on `{card.id}` "
                            f"(already `{base_status or 'verified'}` at base `{base_ref}`) without matching an "
                            "independent base-branch or CI-written receipt."
                        )

            if not mutated_reason and norm_ref_key in base_ev_hashes and not is_trusted:
                if recorded_sha != base_ev_hashes[norm_ref_key]:
                    mutated_reason = (
                        f"Card `{card.id}` recorded SHA-256 for `{norm_ref}` was mutated relative to base "
                        f"`{base_ref}` ({base_ev_hashes[norm_ref_key][:19]} -> {recorded_sha[:19]})."
                    )

            # Catch multi-commit post-verify receipt edits on PR branch (receipt modified in a commit
            # whose parent is NOT receipt's Git HEAD and whose hash is NOT receipt's Git HEAD)
            if not mutated_reason and rec_rel and not is_trusted and not rec_rel.startswith("-"):
                rc_proc = _run_git(
                    root,
                    ["log", "-n", "1", "--format=%H", resolved_head_sha, "--", rec_rel],
                    timeout=10.0,
                )
                latest_rec_commit = rc_proc.stdout.decode("utf-8", errors="replace").strip() if rc_proc.returncode == 0 else ""
                rec_head_raw = str(rec.get("git_head") or "").strip()
                if latest_rec_commit and rec_head_raw and rec_head_raw.lower() != "unknown":
                    try:
                        safe_rh = _validate_git_ref(rec_head_raw, label="receipt Git HEAD")
                        rh_proc = _run_git(root, ["rev-parse", "--verify", "--quiet", f"{safe_rh}^{{commit}}"], timeout=5.0)
                        rec_head_sha = rh_proc.stdout.decode("utf-8", errors="replace").strip() if rh_proc.returncode == 0 else ""
                    except ProofDiffError:
                        rec_head_sha = ""
                    if rec_head_sha and rec_head_sha != latest_rec_commit:
                        p_proc = _run_git(root, ["rev-parse", "--verify", "--quiet", f"{latest_rec_commit}^1"], timeout=5.0)
                        parent_sha = p_proc.stdout.decode("utf-8", errors="replace").strip() if p_proc.returncode == 0 else ""
                        if (
                            parent_sha
                            and parent_sha != rec_head_sha
                            and _git_show_bytes(root, parent_sha, rec_rel) is not None
                        ):
                            mutated_reason = (
                                f"Verification receipt `{norm_ref}` on `{card.id}` was modified in commit "
                                f"{latest_rec_commit[:12]} after verify Git HEAD {rec_head_sha[:12]}."
                            )

            if mutated_reason:
                rec["mutated_from_base"] = True
                receipt_or_hash_mutated_from_base = True
                forged_or_mutated_receipts.append({
                    "ref": "[redacted]" if is_private else norm_ref,
                    "sha256": actual_sha,
                    "reason": "[redacted]" if is_private else mutated_reason,
                })
                issues.append("receipt_mutated_from_base")
                reasons.append(mutated_reason)

        # Also catch removal/replacement of a base-branch verify receipt ref or hash
        if eff_base_sha:
            cur_norm_refs = {cns_board.normalize_owned_path(r) for r in card_receipt_refs}
            for base_ref_item in sorted(base_verify_refs):
                if base_ref_item not in cur_norm_refs:
                    base_bytes = _git_show_bytes(root, eff_base_sha, base_ref_item)
                    base_sha_val = (
                        "sha256:" + hashlib.sha256(base_bytes).hexdigest()
                        if base_bytes is not None
                        else base_ev_hashes.get(base_ref_item, "")
                    )
                    if not (base_sha_val and base_sha_val in trusted_sha_set):
                        msg = (
                            f"Base-branch verification receipt `{base_ref_item}` on `{card.id}` was removed or "
                            f"replaced relative to base `{base_ref}`."
                        )
                        receipt_or_hash_mutated_from_base = True
                        forged_or_mutated_receipts.append({
                            "ref": "[redacted]" if is_private else base_ref_item,
                            "sha256": base_sha_val,
                            "reason": "[redacted]" if is_private else msg,
                        })
                        issues.append("receipt_mutated_from_base")
                        reasons.append(msg)
                elif base_ref_item in base_ev_hashes:
                    cur_h = cur_norm_hashes.get(base_ref_item)
                    if cur_h != base_ev_hashes[base_ref_item] and (not cur_h or cur_h not in trusted_sha_set):
                        msg = (
                            f"Card `{card.id}` hash for `{base_ref_item}` changed relative to base `{base_ref}` "
                            f"({base_ev_hashes[base_ref_item][:19]} -> {str(cur_h or 'missing')[:19]})."
                        )
                        receipt_or_hash_mutated_from_base = True
                        forged_or_mutated_receipts.append({
                            "ref": "[redacted]" if is_private else base_ref_item,
                            "sha256": cur_h or "",
                            "reason": "[redacted]" if is_private else msg,
                        })
                        issues.append("receipt_mutated_from_base")
                        reasons.append(msg)

    mutated_in_pr = False
    if epic_obj is not None:
        mutated_in_pr = _is_receipt_or_status_mutated_in_pr(
            epic_obj,
            card,
            card_receipt_refs,
            list(diff_paths or []),
            repo_root=root,
            base_ref=base_ref,
            has_git=has_git,
        )

    receipts_valid = (
        bool(card_receipts)
        and not missing_evidence_refs
        and all(bool(r.get("effective_valid")) for r in card_receipts)
        and not card_head_drifted
        and not uncommitted_receipts
        and not mirror_mismatch
    )
    ok = receipts_valid and not receipt_or_hash_mutated_from_base

    if not ok:
        if is_private:
            remediation.append("Refresh verification receipt for redacted private card before merging.")
        elif receipt_or_hash_mutated_from_base:
            ep_rel = cns_board.normalize_owned_path(epic_obj.display(epic_obj.root)) if epic_obj is not None else "specs/<EPIC>"
            remediation.append(
                f"Verification receipt or recorded card SHA-256 on `{card.id}` was mutated relative to base "
                f"`{base_ref or 'HEAD'}` without matching an independent base-branch or CI-written receipt; "
                f"restore the committed receipt or re-run `python3 cns/epic.py verify {card.id} --epic {ep_rel} -- <test-command>` cleanly."
            )
        elif missing_evidence_refs:
            remediation.append(
                f"Card `{card.id}` references missing/unresolvable evidence: "
                + ", ".join(f"`{r}`" for r in missing_evidence_refs[:5])
                + "."
            )
        else:
            ep_rel = cns_board.normalize_owned_path(epic_obj.display(epic_obj.root)) if epic_obj is not None else "specs/<EPIC>"
            remediation.append(
                f"Run `python3 cns/epic.py verify {card.id} --epic {ep_rel} -- <test-command>` to refresh verification receipt."
            )

    if is_private:
        for rec in card_receipts:
            rec["ref"] = "[redacted]"
            if "_repo_relpath" in rec:
                rec["_repo_relpath"] = "[redacted]"
            if is_epic_private:
                rec["epic_name"] = "[REDACTED PRIVATE EPIC]"
            if rec.get("agent"):
                rec["agent"] = "[redacted]"
            rec["command"] = "[redacted]"
            rec["drifted_files"] = []
            if rec.get("drift_reason"):
                rec["drift_reason"] = "[redacted]"

    dedup_issues = list(dict.fromkeys(issues))
    dedup_reasons = list(dict.fromkeys(reasons))
    dedup_remediation = list(dict.fromkeys(remediation))
    return {
        "ok": ok,
        "valid": receipts_valid,
        "receipts": card_receipts,
        "receipt_refs": [] if is_private else card_receipt_refs,
        "receipt_relpaths": receipt_relpaths,
        "missing_evidence": [] if is_private else missing_evidence_refs,
        "unhashed_receipts": [] if is_private else unhashed_receipts,
        "uncommitted_receipts": [] if is_private else uncommitted_receipts,
        "head_drifted": card_head_drifted,
        "drifted_files": [] if is_private else card_drifted_files,
        "mutated_in_pr": mutated_in_pr,
        "receipt_or_hash_mutated_from_base": receipt_or_hash_mutated_from_base,
        "forged_or_mutated_receipts": forged_or_mutated_receipts,
        "mirror_checked": mirror_checked,
        "mirror_mismatch": mirror_mismatch,
        "total_verify_duration_s": total_verify_duration_s,
        "current_head": resolved_head_sha,
        "issues": dedup_issues,
        "reasons": dedup_reasons,
        "remediation": dedup_remediation,
    }


def check_receipt_head_freshness(
    repo_root: Path | str,
    card_path: Path | str,
    *,
    require_cross_model: bool = False,
    master_policy: Mapping[str, Any] | None = None,
    strict_head: bool = False,
) -> dict[str, Any]:
    """Check clean tree, valid SHA-256 verify receipt, Git HEAD freshness, and cross-model sign-off.

    Public helper for release gates and Dashboard readiness checks (zero private-helper coupling).
    Returns ``{"ok", "tree_clean", "receipt_sha_valid", "head_matches", "cross_model_ok",
    "receipt_git_head", "current_head", "reasons"}``.
    """
    root = Path(repo_root).expanduser().resolve()
    reasons: list[str] = []

    cfg = cns_config.load_repo_config(repo_root=root)
    proof_cfg = load_pr_proof_config(cfg, repo_root=root)
    sk_cfg = cns_config.load_skeptic_config(cfg)
    cm_locked = False
    mp_dict = dict(master_policy) if isinstance(master_policy, Mapping) else None
    try:
        pol = _orchestrator_mod().effective_policy(
            root,
            master_policy=mp_dict,
            project_cfg=cfg,
        )
        if isinstance(pol, dict):
            if isinstance(pol.get("skeptic"), dict):
                sk_cfg = pol["skeptic"]
            cm_locked = "skeptic.require_different_model_family" in set(pol.get("upstream_locked_true") or ())
    except Exception:
        pass

    eff_require_cm = bool(
        require_cross_model
        or cm_locked
        or sk_cfg.get("require_different_model_family")
        or proof_cfg.get("require_cross_model")
    )
    if mp_dict is not None:
        mp_sk = mp_dict.get("skeptic") if isinstance(mp_dict.get("skeptic"), Mapping) else {}
        if _coerce_bool(mp_sk.get("require_different_model_family"), False) or _coerce_bool(
            mp_dict.get("require_different_model_family"), False
        ):
            eff_require_cm = True

    tree_clean = False
    current_head: str | None = None
    if not _is_git_repo(root):
        reasons.append("repository is not a valid git working tree")
    else:
        head_proc = _run_git(root, ["rev-parse", "--verify", "--quiet", "HEAD^{commit}"], timeout=5.0)
        if head_proc.returncode != 0:
            reasons.append("unable to resolve current Git HEAD")
        else:
            current_head = head_proc.stdout.decode("utf-8", errors="replace").strip() or None

        st_proc = _run_git(
            root,
            ["-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
            timeout=10.0,
        )
        if st_proc.returncode != 0:
            reasons.append("git status check failed")
        else:
            dirty_paths: list[str] = []
            tokens = (st_proc.stdout or b"").split(b"\x00")
            idx = 0
            while idx < len(tokens):
                tok = tokens[idx]
                idx += 1
                if not tok:
                    continue
                entry = tok.decode("utf-8", errors="replace")
                if len(entry) < 4:
                    continue
                xy = entry[:2]
                rel_p = entry[3:]
                if ("R" in xy or "C" in xy) and idx < len(tokens):
                    # Consume original source path token emitted on renames/copies in porcelain -z.
                    idx += 1
                if Path(rel_p).name in (".cns.lock", ".eos.lock"):
                    continue
                dirty_paths.append(rel_p)
            if dirty_paths:
                reasons.append(f"working tree is dirty ({len(dirty_paths)} uncommitted/untracked path(s))")
            else:
                tree_clean = True

    epic_mod = _epic_mod()
    raw_cp = Path(card_path).expanduser()
    cand_cp = raw_cp if raw_cp.is_absolute() else (root / raw_cp)
    resolved_cp: Path | None = None
    try:
        res_cand = cand_cp.resolve()
        if res_cand != root and not res_cand.is_relative_to(root):
            reasons.append("card_path resolves outside repository root")
        elif not cand_cp.is_file():
            reasons.append(f"card file not found: {sanitize_public_text(str(card_path), repo_root=root)}")
        else:
            resolved_cp = res_cand
    except OSError as exc:
        reasons.append(f"unable to inspect card_path: {sanitize_public_text(str(exc), repo_root=root)}")

    if resolved_cp is None:
        return {
            "ok": False,
            "tree_clean": tree_clean,
            "receipt_sha_valid": False,
            "head_matches": False,
            "cross_model_ok": not eff_require_cm,
            "receipt_git_head": None,
            "current_head": current_head,
            "reasons": reasons,
        }

    try:
        card = epic_mod.parse_card(resolved_cp)
    except Exception as exc:
        reasons.append(f"unable to parse card: {sanitize_public_text(str(exc), repo_root=root)}")
        card = None

    if card is None or getattr(card, "error", None):
        if card is not None and getattr(card, "error", None):
            reasons.append(f"invalid card frontmatter: {card.error}")
        return {
            "ok": False,
            "tree_clean": tree_clean,
            "receipt_sha_valid": False,
            "head_matches": False,
            "cross_model_ok": not eff_require_cm,
            "receipt_git_head": None,
            "current_head": current_head,
            "reasons": reasons,
        }

    ep: Any = None
    for parent in resolved_cp.parents:
        if parent == root.parent:
            break
        if (parent / "_cns").is_dir() or (parent / "_eos").is_dir():
            try:
                ep = epic_mod.load_epic(parent)
            except Exception:
                ep = None
            break

    integrity = check_receipt_integrity(
        root,
        ep,
        card,
        head_ref=current_head or "HEAD",
        strict=True,
        require_hashes=True,
        require_head_match=bool(current_head),
        strict_head=strict_head,
        epic_mod=epic_mod,
    )
    card_receipts = list(integrity.get("receipts") or [])
    missing_evidence_refs = list(integrity.get("missing_evidence") or [])

    receipt_sha_valid = False
    if not card_receipts:
        reasons.append(f"card {card.id} has no verification receipt")
    elif missing_evidence_refs:
        reasons.append(
            f"card {card.id} references missing evidence file(s): {', '.join(missing_evidence_refs[:5])}"
        )
    else:
        invalid_recs = [r for r in card_receipts if not (r.get("valid") and r.get("hash_matches"))]
        if invalid_recs:
            for r in invalid_recs:
                if not r.get("hash_matches"):
                    reasons.append(f"receipt {r['ref']} SHA-256 mismatch or missing evidence_hashes entry")
                elif r.get("holdout_gate") == "FAIL":
                    reasons.append(f"receipt {r['ref']} holdout gate failed")
                else:
                    reasons.append(
                        f"receipt {r['ref']} failed validation (status={r.get('status')}, exit_code={r.get('exit_code')})"
                    )
        else:
            receipt_sha_valid = True

    receipt_git_head: str | None = None
    for r in reversed(card_receipts):
        gh = str(r.get("git_head") or "").strip()
        if gh:
            receipt_git_head = gh
            break

    head_matches = bool(current_head and card_receipts and not integrity.get("head_drifted"))
    if head_matches and strict_head and current_head and card_receipts:
        receipt_relpaths = [
            str(r.get("_repo_relpath"))
            for r in card_receipts
            if r.get("_repo_relpath")
        ]
        for r in card_receipts:
            strict_drifted, strict_reason = _check_strict_non_eos_head_drift(
                root,
                r.get("git_head"),
                current_head,
                receipt_relpaths,
            )
            if strict_drifted:
                head_matches = False
                if strict_reason:
                    reasons.append(strict_reason)
    for rsn in integrity.get("reasons") or []:
        low_rsn = rsn.lower()
        if rsn not in reasons and (
            "drift" in low_rsn
            or "git head" in low_rsn
            or "owned files" in low_rsn
            or "changed after" in low_rsn
            or "non-_eos/" in low_rsn
            or "non-_cns/" in low_rsn
            or "mutated" in low_rsn
        ):
            reasons.append(rsn)

    cm_info = _extract_audit_attribution(
        card,
        epic_mod,
        require_cross_model=eff_require_cm,
        sk_cfg=sk_cfg,
    )
    if eff_require_cm:
        cross_model_ok = bool(cm_info.get("cross_model_distinct"))
        if not cross_model_ok:
            reasons.append(f"cross-model sign-off required: {cm_info.get('summary') or 'missing independent auditor'}")
    else:
        cross_model_ok = True

    ok = bool(
        tree_clean
        and receipt_sha_valid
        and head_matches
        and cross_model_ok
        and not integrity.get("receipt_or_hash_mutated_from_base")
    )
    return {
        "ok": ok,
        "tree_clean": tree_clean,
        "receipt_sha_valid": receipt_sha_valid,
        "head_matches": head_matches,
        "cross_model_ok": cross_model_ok,
        "receipt_git_head": receipt_git_head,
        "current_head": current_head,
        "reasons": reasons,
    }


def _is_receipt_or_status_mutated_in_pr(
    ep: Any,
    card: Any,
    receipt_refs: list[str],
    diff_paths: list[str],
    *,
    repo_root: Path,
    base_ref: str | None,
    has_git: bool,
) -> bool:
    rel_card = cns_board.normalize_owned_path(ep.display(card.path))
    diff_set = set(diff_paths)
    for ref in receipt_refs:
        norm_ref = cns_board.normalize_owned_path(ref)
        if norm_ref in diff_set or any(cns_board.paths_overlap(p, norm_ref, case_insensitive=False) for p in diff_paths):
            return True

    if rel_card in diff_set:
        if has_git and base_ref:
            try:
                safe_base = _validate_git_ref(base_ref, label="base")
                show_proc = _run_git(repo_root, ["show", f"{safe_base}:{rel_card}"], timeout=5.0)
                if show_proc.returncode != 0:
                    return True
                old_txt = show_proc.stdout.decode("utf-8", errors="replace")
                m_old = re.search(r"(?m)^status:\s*(\S+)", old_txt)
                old_status = m_old.group(1).strip().strip("\"'") if m_old else ""
                if old_status != card.status:
                    return True
            except ProofDiffError:
                return True
        else:
            return True
    return False


def _is_epic_private(
    repo_root: Path,
    ep: Any,
    *,
    policy: dict[str, Any] | None = None,
    configured_streams: list[dict[str, Any]] | None = None,
) -> bool:
    if cns_privacy.is_epic_in_private_stream(
        repo_root,
        ep.root,
        policy=policy,
        configured_streams=configured_streams,
    ):
        return True
    try:
        res_ep = Path(ep.root).expanduser().resolve()
        rr_res = Path(repo_root).expanduser().resolve()
        for local_name in (".cns-local", ".eos-local"):
            res_local = (rr_res / local_name).resolve()
            if res_ep == res_local or res_ep.is_relative_to(res_local):
                return True
    except OSError:
        pass
    return False


def _is_card_or_epic_private(
    repo_root: Path,
    ep: Any,
    card: Any,
    *,
    policy: dict[str, Any] | None = None,
    configured_streams: list[dict[str, Any]] | None = None,
    epic_is_private: bool | None = None,
) -> bool:
    vis = str(card.opt("visibility") or "").strip().lower()
    if vis == "private":
        return True
    ep_priv = (
        epic_is_private
        if epic_is_private is not None
        else _is_epic_private(repo_root, ep, policy=policy, configured_streams=configured_streams)
    )
    if ep_priv:
        return True
    if cns_privacy.card_matches_private_policy(
        card_meta=card.meta,
        policy=policy,
        repo_root=repo_root,
    ):
        return True
    return False


def _count_history_retries(card: Any, epic_mod: Any) -> int:
    hist_txt = epic_mod.section_text(card.body, "History") or ""
    count = 0
    for line in hist_txt.splitlines():
        low = line.lower()
        if ": fail (" in low or ": timeout (" in low or "reopened" in low:
            count += 1
    return count


def _resolve_linked_cards(
    repo_root: Path,
    epic_mod: Any,
    *,
    epic_path: Path | str | None,
    explicit_card_ids: list[str] | None,
    pr_meta: dict[str, Any] | None,
    auto_discover: bool,
    diff_paths: list[str],
    base_ref: str | None,
    head_ref: str | None,
) -> tuple[list[tuple[Any, Any]], list[str]]:
    """Resolve ``[(Epic, Card), ...]`` plus any explicit missing-card error strings."""
    epics: list[Any] = []
    if epic_path is not None:
        epics = [epic_mod.load_epic(epic_path)]
    else:
        epics = _discover_epics(repo_root, epic_mod)

    loaded: list[tuple[Any, dict[str, Any]]] = []
    for ep in epics:
        try:
            cards, errs = epic_mod.load_cards(ep)
            if not errs:
                loaded.append((ep, cards))
        except Exception:
            continue

    resolved: list[tuple[Any, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    missing_explicit: list[str] = []

    def _add(ep: Any, card: Any) -> None:
        key = (str(ep.root), card.id)
        if key not in seen_keys:
            seen_keys.add(key)
            resolved.append((ep, card))

    if explicit_card_ids:
        for raw_cid in explicit_card_ids:
            cid = str(raw_cid or "").strip()
            if not cid:
                continue
            matched = False
            if "/" in cid:
                ep_name, sub_id = cid.split("/", 1)
                for ep, cards in loaded:
                    if ep.name == ep_name and sub_id in cards and not getattr(cards[sub_id], "error", None):
                        _add(ep, cards[sub_id])
                        matched = True
            else:
                for ep, cards in loaded:
                    if cid in cards and not getattr(cards[cid], "error", None):
                        _add(ep, cards[cid])
                        matched = True
            if not matched:
                missing_explicit.append(cid)
        return resolved, missing_explicit

    # 2. PR metadata (title/body/head.ref)
    if pr_meta:
        pr_cids = _extract_pr_card_ids(pr_meta)
        for cand in pr_cids:
            matched_cand = False
            if "/" in cand:
                ep_name, sub_id = cand.split("/", 1)
                for ep, cards in loaded:
                    if ep.name == ep_name and sub_id in cards and not getattr(cards[sub_id], "error", None):
                        _add(ep, cards[sub_id])
                        matched_cand = True
                if not matched_cand:
                    for ep in epics:
                        if ep.name == ep_name and cns_config.is_safe_existing_card_id(
                            sub_id, work_dir=ep.eos / "trash", require_on_disk=True
                        ):
                            lbl = (
                                "[REDACTED PRIVATE CARD] (trashed)"
                                if _is_epic_private(repo_root, ep)
                                else f"{cand} (trashed)"
                            )
                            if lbl not in missing_explicit:
                                missing_explicit.append(lbl)
                            break
            else:
                for ep, cards in loaded:
                    if cand in cards and not getattr(cards[cand], "error", None):
                        _add(ep, cards[cand])
                        matched_cand = True
                if not matched_cand:
                    for ep in epics:
                        if cns_config.is_safe_existing_card_id(
                            cand, work_dir=ep.eos / "trash", require_on_disk=True
                        ):
                            lbl = (
                                "[REDACTED PRIVATE CARD] (trashed)"
                                if _is_epic_private(repo_root, ep)
                                else f"{cand} (trashed)"
                            )
                            if lbl not in missing_explicit:
                                missing_explicit.append(lbl)
                            break

    if resolved or missing_explicit:
        return resolved, missing_explicit

    # 3. Auto-discover from diff card paths, commit messages, or owns_paths overlap
    if auto_discover:
        diff_set = set(diff_paths)
        for ep, cards in loaded:
            for cid in sorted(cards.keys()):
                c = cards[cid]
                if getattr(c, "error", None):
                    continue
                rel_c = cns_board.normalize_owned_path(ep.display(c.path))
                if rel_c in diff_set:
                    _add(ep, c)

        if not resolved:
            msg_cids = _commit_message_card_ids(repo_root, base_ref, head_ref)
            for cid in msg_cids:
                for ep, cards in loaded:
                    if cid in cards and not getattr(cards[cid], "error", None):
                        _add(ep, cards[cid])

        if not resolved and diff_paths:
            for ep, cards in loaded:
                for cid in sorted(cards.keys()):
                    c = cards[cid]
                    if getattr(c, "error", None):
                        continue
                    owns = cns_board.normalize_owned_paths(c.lst("owns_paths"))
                    if not owns:
                        continue
                    if any(_matches_any_pattern(p, owns, reject_broad_wildcards=True) for p in diff_paths):
                        _add(ep, c)

    return resolved, missing_explicit


def _verdict_label(verdict: str) -> str:
    if verdict == "pass_verified":
        return "PASS"
    if verdict == "pass_with_scope_warning":
        return "PASS (SCOPE WARNING)"
    return "FAIL"


def _truncate_markdown(md: str, max_chars: int) -> str:
    if len(md) <= max_chars:
        return md
    suffix = "\n\n_(Proof Packet truncated deterministically to stay within GitHub's comment size limit.)_\n"
    keep = max(0, max_chars - len(suffix))
    return md[:keep].rstrip() + suffix


_TEST_SKIP_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("pytest.mark.skip", re.compile(r"@?\bpytest\.mark\.skip(?:if)?\b")),
    ("pytest.mark.xfail", re.compile(r"@?\bpytest\.mark\.xfail\b")),
    ("unittest.skip", re.compile(r"@\s*unittest\.skip(?:If|Unless)?\b")),
    ("js_ts_skip", re.compile(r"(?:\b(?:it|test|describe|context|suite)\.skip\s*\(|\b(?:xit|xdescribe|xtest)\s*\()")),
    ("rust_ignore", re.compile(r"#\s*\[\s*ignore\b")),
    ("java_ignore", re.compile(r"@Ignore\b|@Disabled\b")),
    ("go_skip", re.compile(r"\bt\.Skip(?:f|Now)?\s*\(")),
)

_ASSERTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bassert\b"),
    re.compile(r"\bself\.assert[A-Za-z0-9_]*\s*\("),
    re.compile(r"\bassert(?:Equal|NotEqual|True|False|In|NotIn|Raises|IsNone|IsNotNone|AlmostEqual)\s*\("),
    re.compile(r"\bexpect\s*\("),
    re.compile(r"\bpytest\.raises\s*\("),
    re.compile(r"\bassert_eq!\s*\(|\bassert!\s*\("),
)

_NUM_LITERAL_RE = re.compile(r"(?<![A-Za-z0-9_])([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)")
_LOOSEN_GT_RE = re.compile(
    r"(?:>=|>)\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)"
)
_LOOSEN_LT_RE = re.compile(
    r"(?:<=|<)\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)"
)
_LOOSEN_UPPER_KW_RE = re.compile(
    r"\b(?:timeout|tol|abs_tol|rel_tol|rel|max_[A-Za-z0-9_]*|threshold)\s*[:=]\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)",
    re.IGNORECASE,
)
_LOOSEN_LOWER_KW_RE = re.compile(
    r"\b(?:min_[A-Za-z0-9_]*|expected_min[A-Za-z0-9_]*)\s*[:=]\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)",
    re.IGNORECASE,
)


def is_test_file_path(rel_path: str) -> bool:
    """Return True when ``rel_path`` points to a test file (``tests/**``, ``*test*.py``, ``*.test.*``, ``*.spec.*``)."""
    norm = cns_board.normalize_owned_path(rel_path)
    if not norm or _is_eos_internal_state_path(norm):
        return False
    low = norm.lower()
    parts = PurePosixPath(low).parts
    name = PurePosixPath(low).name
    if any(seg in ("tests", "test", "__tests__") for seg in parts[:-1]):
        return True
    if name.endswith(".py") and "test" in name:
        return True
    if ".test." in name or ".spec." in name:
        return True
    if name.endswith(("_test.go", "_test.rs", "_test.ts", "_test.js", "test.java", "spec.scala")):
        return True
    return False


def _count_assertions_in_line(line: str) -> int:
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "//", "/*", "*")):
        return 0
    return sum(len(pat.findall(stripped)) for pat in _ASSERTION_PATTERNS)


def _detect_loosened_threshold_pair(old_line: str, new_line: str) -> dict[str, Any] | None:
    """Detect whether ``old_line -> new_line`` in a test hunk loosens a numeric threshold."""
    old_skel = _NUM_LITERAL_RE.sub("<NUM>", old_line.strip())
    new_skel = _NUM_LITERAL_RE.sub("<NUM>", new_line.strip())
    if not old_skel or old_skel != new_skel:
        return None

    for pat, op_kind in (
        (_LOOSEN_GT_RE, "lower_bound_decreased"),
        (_LOOSEN_LOWER_KW_RE, "min_threshold_decreased"),
    ):
        old_m = list(pat.finditer(old_line))
        new_m = list(pat.finditer(new_line))
        if old_m and len(old_m) == len(new_m):
            for om, nm in zip(old_m, new_m):
                try:
                    ov = float(om.group(1))
                    nv = float(nm.group(1))
                except ValueError:
                    continue
                if nv < ov:
                    return {"kind": op_kind, "old": om.group(1), "new": nm.group(1)}

    for pat, op_kind in (
        (_LOOSEN_LT_RE, "upper_bound_increased"),
        (_LOOSEN_UPPER_KW_RE, "tolerance_or_timeout_increased"),
    ):
        old_m = list(pat.finditer(old_line))
        new_m = list(pat.finditer(new_line))
        if old_m and len(old_m) == len(new_m):
            for om, nm in zip(old_m, new_m):
                try:
                    ov = float(om.group(1))
                    nv = float(nm.group(1))
                except ValueError:
                    continue
                if nv > ov:
                    return {"kind": op_kind, "old": om.group(1), "new": nm.group(1)}
    return None


def analyze_test_weakening_diff(
    repo_root: Path | str,
    *,
    base_ref: str | None = None,
    head_ref: str | None = None,
    diff_patch_text: str | None = None,
    diff_paths: Sequence[str] | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Scan unified PR diff inside test paths for test-weakening signals.

    Detects:
      - Deleted test files
      - Newly added skip/xfail/disabled markers
      - Net-dropped assertion counts per test file
      - Loosened numeric thresholds within test hunks
    """
    root = Path(repo_root).expanduser().resolve()
    patch_text = diff_patch_text
    deleted_files_git: list[str] = []

    if patch_text is None and base_ref and _is_git_repo(root):
        try:
            safe_base = _validate_git_ref(base_ref, label="base")
            safe_head = _validate_git_ref(head_ref or "HEAD", label="head")
            mb_proc = _run_git(root, ["merge-base", safe_base, safe_head], timeout=10.0)
            if mb_proc.returncode == 0 and mb_proc.stdout.strip():
                del_proc = _run_git(
                    root,
                    ["-c", "core.quotepath=false", "diff", "--no-renames", "--diff-filter=D", "--name-only", "-z", f"{safe_base}...{safe_head}"],
                    timeout=10.0,
                )
                if del_proc.returncode == 0:
                    for chunk in del_proc.stdout.split(b"\x00"):
                        if not chunk:
                            continue
                        np = cns_board.normalize_owned_path(chunk.decode("utf-8", errors="replace"))
                        if np and is_test_file_path(np) and np not in deleted_files_git:
                            deleted_files_git.append(np)
                patch_proc = _run_git(
                    root,
                    ["-c", "core.quotepath=false", "diff", "--no-renames", "-U0", f"{safe_base}...{safe_head}"],
                    timeout=15.0,
                )
                if patch_proc.returncode == 0:
                    patch_text = patch_proc.stdout.decode("utf-8", errors="replace")
        except (ProofDiffError, OSError, subprocess.SubprocessError):
            patch_text = None

    findings: list[dict[str, Any]] = []
    deleted_test_files: list[str] = list(deleted_files_git)
    added_skip_markers: list[dict[str, Any]] = []
    net_dropped_assertions: list[dict[str, Any]] = []
    loosened_thresholds: list[dict[str, Any]] = []

    if patch_text:
        cur_file: str | None = None
        cur_old_file: str | None = None
        cur_is_deleted = False
        file_stats: dict[str, dict[str, int]] = {}
        hunk_removed: list[str] = []
        hunk_added: list[str] = []

        def _flush_hunk(target_file: str | None) -> None:
            if not target_file or not is_test_file_path(target_file):
                hunk_removed.clear()
                hunk_added.clear()
                return
            for old_l in hunk_removed:
                for new_l in hunk_added:
                    hit = _detect_loosened_threshold_pair(old_l, new_l)
                    if hit is not None:
                        entry = {
                            "path": target_file,
                            "kind": hit["kind"],
                            "old": hit["old"],
                            "new": hit["new"],
                        }
                        loosened_thresholds.append(entry)
                        break
            hunk_removed.clear()
            hunk_added.clear()

        for raw_line in patch_text.splitlines():
            if raw_line.startswith("diff --git "):
                _flush_hunk(cur_file or cur_old_file)
                cur_file = None
                cur_old_file = None
                cur_is_deleted = False
                m_dg = re.match(r"^diff --git a/(.+?) b/(.+)$", raw_line)
                if m_dg:
                    cur_old_file = cns_board.normalize_owned_path(m_dg.group(1))
                    cur_file = cns_board.normalize_owned_path(m_dg.group(2))
                continue
            if raw_line.startswith("deleted file mode "):
                cur_is_deleted = True
                continue
            if raw_line.startswith("--- "):
                raw_old = raw_line[4:].strip()
                if raw_old.startswith("a/"):
                    cur_old_file = cns_board.normalize_owned_path(raw_old[2:])
                continue
            if raw_line.startswith("+++ "):
                raw_new = raw_line[4:].strip()
                if raw_new == "/dev/null":
                    cur_is_deleted = True
                    if cur_old_file and is_test_file_path(cur_old_file) and cur_old_file not in deleted_test_files:
                        deleted_test_files.append(cur_old_file)
                    cur_file = None
                elif raw_new.startswith("b/"):
                    cur_file = cns_board.normalize_owned_path(raw_new[2:])
                else:
                    cur_file = cns_board.normalize_owned_path(raw_new)
                continue
            if raw_line.startswith("@@ "):
                _flush_hunk(cur_file or cur_old_file)
                continue

            eff_path = cur_file or (cur_old_file if cur_is_deleted else None)
            if not eff_path or not is_test_file_path(eff_path):
                continue

            if cur_is_deleted and eff_path not in deleted_test_files:
                deleted_test_files.append(eff_path)

            if raw_line.startswith("+") and not raw_line.startswith("+++"):
                content = raw_line[1:]
                hunk_added.append(content)
                st = file_stats.setdefault(eff_path, {"added_assertions": 0, "removed_assertions": 0})
                st["added_assertions"] += _count_assertions_in_line(content)
                for marker_name, marker_re in _TEST_SKIP_PATTERNS:
                    if marker_re.search(content):
                        added_skip_markers.append({
                            "path": eff_path,
                            "marker": marker_name,
                            "line": sanitize_public_text(content.strip()[:160], repo_root=root),
                        })
            elif raw_line.startswith("-") and not raw_line.startswith("---"):
                content = raw_line[1:]
                hunk_removed.append(content)
                st = file_stats.setdefault(eff_path, {"added_assertions": 0, "removed_assertions": 0})
                st["removed_assertions"] += _count_assertions_in_line(content)

        _flush_hunk(cur_file or cur_old_file)

        for t_path in sorted(file_stats):
            if t_path in deleted_test_files:
                continue
            st = file_stats[t_path]
            net_drop = st["removed_assertions"] - st["added_assertions"]
            if net_drop > 0:
                net_dropped_assertions.append({
                    "path": t_path,
                    "removed": st["removed_assertions"],
                    "added": st["added_assertions"],
                    "net_dropped": net_drop,
                })

    if diff_paths:
        allowed_diff_set = {cns_board.normalize_owned_path(p) for p in diff_paths}
        deleted_test_files = [p for p in deleted_test_files if not allowed_diff_set or p in allowed_diff_set]

    for df in sorted(set(deleted_test_files)):
        findings.append({
            "path": df,
            "kind": "deleted_test_file",
            "summary": f"Deleted test file `{df}`",
            "details": {},
        })
    for sm in added_skip_markers:
        findings.append({
            "path": sm["path"],
            "kind": "added_skip_marker",
            "summary": f"Added `{sm['marker']}` skip/xfail marker in `{sm['path']}`",
            "details": {"marker": sm["marker"]},
        })
    for nd in net_dropped_assertions:
        findings.append({
            "path": nd["path"],
            "kind": "net_dropped_assertions",
            "summary": (
                f"Net assertion drop in `{nd['path']}` "
                f"(-{nd['removed']}/+{nd['added']}, net -{nd['net_dropped']})"
            ),
            "details": {"removed": nd["removed"], "added": nd["added"], "net_dropped": nd["net_dropped"]},
        })
    for lt in loosened_thresholds:
        findings.append({
            "path": lt["path"],
            "kind": "loosened_threshold",
            "summary": (
                f"Loosened numeric threshold in `{lt['path']}` "
                f"({lt['kind']}: {lt['old']} -> {lt['new']})"
            ),
            "details": {"threshold_kind": lt["kind"], "old": lt["old"], "new": lt["new"]},
        })

    affected_files = sorted({str(item["path"]) for item in findings})
    detected = bool(findings)
    strict_fail = bool(strict and detected)
    summary = (
        f"Detected {len(findings)} test-weakening signal(s) across {len(affected_files)} file(s): "
        + ", ".join(affected_files[:5])
        if detected
        else "none"
    )
    return {
        "detected": detected,
        "strict_fail": strict_fail,
        "files": affected_files,
        "findings": findings,
        "deleted_test_files": sorted(set(deleted_test_files)),
        "added_skip_markers": added_skip_markers,
        "net_dropped_assertions": net_dropped_assertions,
        "loosened_thresholds": loosened_thresholds,
        "summary": sanitize_public_text(summary, repo_root=root),
    }


def compute_merge_confidence(report: Mapping[str, Any]) -> dict[str, Any]:
    """Compute deterministic 1-line ``Merge Confidence`` summary strictly from PR Proof fields.

    Returns ``{"level": "HIGH"|"MEDIUM"|"LOW", "summary_line": str,
    "primary_blocker": str | None, "reasons": list[str]}``.
    """
    rep: Mapping[str, Any] = report if isinstance(report, Mapping) else {}
    verdict = str(rep.get("verdict") or "").strip()
    overall_status = str(rep.get("overall_status") or "").strip()
    passed_val = rep.get("passed")
    br = rep.get("blast_radius") if isinstance(rep.get("blast_radius"), Mapping) else {}
    receipts = rep.get("receipts") if isinstance(rep.get("receipts"), Mapping) else {}
    signed_info = rep.get("signed_commits") if isinstance(rep.get("signed_commits"), Mapping) else {}
    cm = rep.get("cross_model") if isinstance(rep.get("cross_model"), Mapping) else {}
    cards = [c for c in (rep.get("cards") or []) if isinstance(c, Mapping)]

    blockers: list[str] = []
    warnings: list[str] = []

    def _add_blocker(msg: str) -> None:
        clean = " ".join(str(msg).splitlines()).strip()
        if clean and clean not in blockers:
            blockers.append(clean)

    def _add_warning(msg: str) -> None:
        clean = " ".join(str(msg).splitlines()).strip()
        if clean and clean not in warnings:
            warnings.append(clean)

    # --- LOW (hard blockers) ---
    if bool(rep.get("diff_unavailable")):
        if bool(rep.get("is_shallow_clone")):
            _add_blocker("PR diff unavailable (shallow clone missing full history)")
        else:
            _add_blocker("PR diff unavailable")

    holdout_mod = list(br.get("holdout_modified") or [])
    card_holdout_fail = any(
        str(r.get("holdout_gate") or "").strip().upper() == "FAIL"
        for c in cards
        for r in (c.get("verify_receipts") or [])
        if isinstance(r, Mapping)
    )
    if holdout_mod or card_holdout_fail or bool(rep.get("holdout_failed")):
        _add_blocker("holdout scenario violation or failure")

    if (
        bool(rep.get("constitutional_violations"))
        or overall_status == "fail_constitutional_immutable"
    ):
        _add_blocker("constitutional immutable path(s) modified")

    if (
        bool(rep.get("acceptance_tampered"))
        or bool(rep.get("acceptance_tampered_cards"))
        or overall_status == "fail_acceptance_tampered"
    ):
        _add_blocker("card ## Acceptance modified or weakened relative to git base")

    if (
        bool(rep.get("tier_locked_violations"))
        or overall_status == "fail_tier_locked"
    ):
        _add_blocker("above-tier locked path(s) modified")

    prot_escapes = list(br.get("protected_escapes") or [])
    if (
        verdict == "fail_protected_scope_creep"
        or bool(br.get("protected_outside_owns"))
        or bool(prot_escapes)
    ):
        if prot_escapes:
            _add_blocker(f"protected path escape ({len(prot_escapes)} file(s) outside owns_paths)")
        else:
            _add_blocker("protected path modified outside owns_paths")

    if (
        bool(rep.get("persona_violation"))
        or bool(rep.get("persona_violations"))
        or overall_status == "fail_persona_violation"
    ):
        _add_blocker("read-only persona code violation")

    req_signed = bool(rep.get("require_signed_commits")) or bool(signed_info.get("enabled"))
    signed_failed = (
        (req_signed and signed_info.get("ok") is False)
        or (bool(rep.get("require_signed_commits")) and not bool(signed_info.get("ok")))
        or overall_status == "fail_unsigned_commits"
    )
    if signed_failed:
        failed_sigs = list(signed_info.get("failed") or [])
        if failed_sigs:
            _add_blocker(f"unsigned or untrusted commits ({len(failed_sigs)} failed)")
        else:
            _add_blocker("unsigned or untrusted commits")

    if verdict == "fail_no_linked_cards":
        _add_blocker("no linked EOS cards")

    incomplete_card = any(
        not bool(c.get("dropped_non_code_exempt"))
        and (
            c.get("complete") is False
            or (c.get("status") is not None and str(c.get("status")) not in ("done", "moved"))
            or bool(c.get("open_deps"))
            or int(c.get("unchecked_acceptance") or 0) > 0
            or int(c.get("unchecked_remaining") or 0) > 0
        )
        for c in cards
    )
    if verdict == "fail_incomplete_cards" or incomplete_card:
        _add_blocker("linked card(s) incomplete or have open dependencies")

    drifted_count = int(receipts.get("drifted") or 0)
    invalid_count = int(receipts.get("invalid") or 0)
    card_drifted = any(
        bool(c.get("head_drifted"))
        or any(bool(r.get("head_drifted")) for r in (c.get("verify_receipts") or []) if isinstance(r, Mapping))
        for c in cards
    )
    if drifted_count > 0 or card_drifted:
        _add_blocker("post-verify Git HEAD drift on owned files")

    tampered_receipt = any(
        r.get("hash_matches") is False
        for c in cards
        for r in (c.get("verify_receipts") or [])
        if isinstance(r, Mapping)
    )
    mutated_from_base_n = int(receipts.get("forged_or_mutated_from_base") or 0)
    card_mutated_from_base = any(
        bool(c.get("receipt_mutated_from_base"))
        or any(bool(r.get("mutated_from_base")) for r in (c.get("verify_receipts") or []) if isinstance(r, Mapping))
        for c in cards
    )
    all_cards_dropped_exempt = bool(cards) and all(bool(c.get("dropped_non_code_exempt")) for c in cards)
    missing_or_invalid_receipt = (
        verdict == "fail_stale_or_invalid_evidence"
        or invalid_count > 0
        or (bool(cards) and not all_cards_dropped_exempt and "receipts" in rep and int(receipts.get("total") or 0) == 0)
        or any(
            not bool(c.get("dropped_non_code_exempt"))
            and (
                c.get("receipts_valid") is False
                or bool(c.get("missing_evidence"))
                or ("verify_receipts" in c and not list(c.get("verify_receipts") or []))
                or any(
                    r.get("valid") is False
                    for r in (c.get("verify_receipts") or [])
                    if isinstance(r, Mapping)
                )
            )
            for c in cards
        )
    )
    if mutated_from_base_n > 0 or card_mutated_from_base:
        _add_blocker("verification receipt or card hash mutated relative to base branch")
    elif tampered_receipt:
        _add_blocker("verification receipt SHA-256 mismatch or tampering")
    elif missing_or_invalid_receipt and not (drifted_count > 0 or card_drifted):
        _add_blocker("missing, stale, or invalid verification receipt")

    tw_info = rep.get("test_weakening") if isinstance(rep.get("test_weakening"), Mapping) else {}
    if bool(tw_info.get("strict_fail")) or overall_status == "fail_test_weakening":
        tw_files = list(tw_info.get("files") or [])
        _add_blocker(
            f"test-weakening heuristic failed ({len(tw_files)} file(s))"
            if tw_files
            else "test-weakening heuristic failed"
        )

    req_cm = bool(rep.get("require_cross_model")) or bool(cm.get("required"))
    if verdict == "fail_cross_model_signoff" or (req_cm and cm.get("distinct") is False):
        _add_blocker("missing required cross-model auditor sign-off")

    if verdict == "fail_scope_creep":
        _add_blocker("unowned files modified under strict_scope")

    if rep.get("base_policy_error"):
        _add_blocker(f"approved base policy error: {rep['base_policy_error']}")

    if rep.get("blast_radius_ceiling_exceeded"):
        ceil_reasons = list(rep.get("blast_radius_ceiling_reasons") or [])
        _add_blocker(
            ceil_reasons[0]
            if ceil_reasons
            else "blast radius exceeds configured max_changed_files/max_changed_lines ceiling"
        )

    gate_denied = (
        passed_val is False
        or (bool(verdict) and verdict not in PASSING_VERDICTS)
        or (bool(overall_status) and overall_status not in PASSING_VERDICTS)
    )
    if gate_denied and not blockers:
        _add_blocker(f"PR proof gate failed ({overall_status or verdict or 'denied'})")

    # --- MEDIUM (non-blocking advisories & blast-radius warnings) ---
    if rep.get("base_policy_weakening_detected"):
        w_findings = list(rep.get("base_policy_weakening_findings") or [])
        _add_warning(
            f"candidate branch attempted to weaken approved-base policy ({len(w_findings)} finding(s)); base policy enforced"
        )
    mutated_n = int(receipts.get("mutated_in_pr") or 0)
    card_mutated = any(bool(c.get("receipt_mutated_in_pr")) for c in cards)
    if (mutated_n > 0 or card_mutated) and not (mutated_from_base_n > 0 or card_mutated_from_base):
        _add_warning("verification receipt or card status mutated in PR diff")

    if bool(tw_info.get("detected")) and not bool(tw_info.get("strict_fail")):
        tw_files = list(tw_info.get("files") or [])
        _add_warning(
            f"test-weakening signal(s) detected ({len(tw_files)} file(s))"
            if tw_files
            else "test-weakening signal(s) detected"
        )

    unowned = list(br.get("unowned_non_protected") or [])
    if verdict == "pass_with_scope_warning" or bool(br.get("non_protected_creep")) or bool(unowned):
        if unowned:
            _add_warning(f"unowned non-protected file(s) modified ({len(unowned)})")
        else:
            _add_warning("unowned non-protected files modified")

    in_scope = list(br.get("in_scope") or [])
    allowed_unowned = list(br.get("allowed_unowned") or [])
    computed_total_files = len(in_scope) + len(prot_escapes) + len(allowed_unowned) + len(unowned)
    total_files = int(br.get("total_files") if br.get("total_files") is not None else computed_total_files)
    raw_total_lines = (
        br.get("total_lines")
        if br.get("total_lines") is not None
        else br.get("lines_changed")
        if br.get("lines_changed") is not None
        else rep.get("total_lines")
        if rep.get("total_lines") is not None
        else rep.get("lines_changed")
    )
    if raw_total_lines is None:
        added_l = int(br.get("lines_added") or br.get("added_lines") or 0)
        deleted_l = int(br.get("lines_deleted") or br.get("deleted_lines") or 0)
        total_lines = added_l + deleted_l
    else:
        total_lines = int(raw_total_lines or 0)

    if total_files > LARGE_BLAST_RADIUS_MAX_FILES:
        _add_warning(f"large blast radius ({total_files} files > {LARGE_BLAST_RADIUS_MAX_FILES})")
    if total_lines > LARGE_BLAST_RADIUS_MAX_LINES:
        _add_warning(f"large blast radius ({total_lines} lines > {LARGE_BLAST_RADIUS_MAX_LINES})")

    override_cards_count = sum(
        1
        for c in cards
        if isinstance(c.get("cross_model"), Mapping) and bool(c["cross_model"].get("skeptic_override"))
    )
    if override_cards_count > 0:
        _add_warning(f"skeptic QA overridden on {override_cards_count} card(s)")

    if not req_cm and (bool(cm.get("same_model_self_audit")) or cm.get("distinct") is False):
        if override_cards_count == 0:
            _add_warning("single-model or unattributed self-audit (advisory)")

    if blockers:
        level = "LOW"
        primary_blocker: str | None = blockers[0]
        reasons = [*blockers, *[w for w in warnings if w not in blockers]]
        extra_note = f" (+{len(reasons) - 1} more)" if len(reasons) > 1 else ""
        summary_line = sanitize_public_text(f"Merge Confidence: LOW — {primary_blocker}{extra_note}.")
    elif warnings:
        level = "MEDIUM"
        primary_blocker = None
        reasons = list(warnings)
        summary_line = sanitize_public_text(
            f"Merge Confidence: MEDIUM — {'; '.join(reasons[:3])}"
            + (f" (+{len(reasons) - 3} more)." if len(reasons) > 3 else ".")
        )
    else:
        level = "HIGH"
        primary_blocker = None
        reasons = ["all receipts fresh", "clean blast radius", "zero blockers"]
        summary_line = "Merge Confidence: HIGH — all receipts fresh, clean blast radius, zero blockers."

    summary_line = " ".join(summary_line.splitlines()).strip()
    return {
        "level": level,
        "summary_line": summary_line,
        "primary_blocker": primary_blocker,
        "reasons": reasons,
    }


def render_proof_packet_markdown(
    result: dict[str, Any],
    *,
    max_chars: int = MAX_PR_COMMENT_CHARS,
) -> str:
    """Render a scannable, collapsible ``<!-- eos-pr-summary -->`` Markdown Proof Packet."""
    verdict = str(result.get("verdict") or "fail_no_linked_cards")
    passed = bool(result.get("passed")) if "passed" in result else (verdict in PASSING_VERDICTS)
    signed_info = result.get("signed_commits") or {}
    signed_failed = bool(signed_info.get("enabled")) and not bool(signed_info.get("ok"))
    label = "FAIL" if (signed_failed or not passed) else _verdict_label(verdict)
    epics = [str(e) for e in (result.get("epics") or []) if str(e).strip()]
    epic_hdr = ", ".join(f"`{e}`" for e in epics) if epics else "_unlinked_"

    mc_raw = result.get("merge_confidence")
    mc = mc_raw if isinstance(mc_raw, Mapping) and "summary_line" in mc_raw else compute_merge_confidence(result)
    mc_banner = " ".join(sanitize_public_text(str(mc.get("summary_line") or "")).splitlines()).strip()

    cards = list(result.get("cards") or [])
    done_count = sum(1 for c in cards if c.get("status") == "done")
    total_cards = len(cards)

    br = result.get("blast_radius") or {}
    total_files = int(br.get("total_files") or 0)
    in_scope = list(br.get("in_scope") or [])
    prot_escapes = list(br.get("protected_escapes") or [])
    unowned = list(br.get("unowned_non_protected") or [])
    sensitive = list(br.get("sensitive_files") or [])

    cm = result.get("cross_model") or {}
    eff = result.get("efficiency") or {}
    verify_s = float(eff.get("total_verify_duration_s") or 0.0)
    retries = int(eff.get("retry_loops") or 0)

    if cm.get("distinct"):
        pairs = cm.get("pairs") or []
        raw_aud_sum = str(pairs[0].get("summary") or "") if pairs else "distinct writer != auditor"
        auditor_summary = (
            " ".join(sanitize_public_text(raw_aud_sum).splitlines()).replace("`", "'").strip()
            or "distinct writer != auditor"
        )
    elif cm.get("same_model_self_audit"):
        auditor_summary = "Same-Model Self-Audit (non-blocking)" if not cm.get("required") else "Same-Model Self-Audit (FAIL: cross-model required)"
    else:
        pairs = cm.get("pairs") or []
        ov_pair = next((p for p in pairs if isinstance(p, Mapping) and p.get("skeptic_override")), None)
        if ov_pair is not None:
            raw_aud_sum = str(ov_pair.get("summary") or "Skeptic Override")
            auditor_summary = " ".join(sanitize_public_text(raw_aud_sum).splitlines()).replace("`", "'").strip()
        else:
            auditor_summary = "unverified"

    lines: list[str] = [
        PR_COMMENT_MARKER,
        f"### Verified by EOS — `{label}` ({epic_hdr})",
        "",
        f"**{mc_banner}**",
        "",
        (
            f"- **Gate Verdict:** `{label}` (`{verdict}`) · "
            f"**Cards:** `{done_count}/{total_cards} done` · "
            f"**Blast Radius:** `{len(in_scope)}/{total_files} files in owns_paths ({len(prot_escapes)} protected escapes)`"
        ),
        (
            f"- **Auditor Sign-Off:** `{auditor_summary}` · "
            f"**Efficiency:** `{verify_s:.1f}s verify` · `{retries} retry loop(s)`"
        ),
    ]

    if cm.get("same_model_self_audit") and not cm.get("required"):
        lines.append(
            "- **Notice — Same-Model Self-Audit:** Writer and auditor share the same model family "
            "or no independent cross-model auditor was recorded (non-blocking under current policy)."
        )

    ov_pairs = [
        p for p in (cm.get("pairs") or []) if isinstance(p, Mapping) and bool(p.get("skeptic_override"))
    ]
    if ov_pairs:
        lines.append(
            f"- **Notice — Skeptic Override:** `{len(ov_pairs)}` card(s) bypassed Skeptic QA via explicit override "
            "(not cross-model verified; see Auditor column)."
        )

    receipts_info = result.get("receipts") or {}
    forged_n = int(receipts_info.get("forged_or_mutated_from_base") or 0)
    mutated_n = int(receipts_info.get("mutated_in_pr") or 0)
    if forged_n > 0:
        lines.append(
            f"- **Receipt Integrity Gate:** FAIL (`{forged_n}` linked card(s) mutated an already-committed "
            "verification receipt or card hash relative to base without matching an independent base-branch or CI-written receipt)."
        )
    elif mutated_n > 0:
        lines.append(
            f"- **Warning — Receipt/Status Mutated in PR:** `{mutated_n}` linked card(s) "
            "modified a verification receipt or card `status` inside this PR diff; inspect carefully."
        )

    tw_info = result.get("test_weakening") if isinstance(result.get("test_weakening"), Mapping) else {}
    if tw_info.get("detected"):
        tw_files = [str(p) for p in (tw_info.get("files") or []) if str(p).strip()]
        tw_findings = [f for f in (tw_info.get("findings") or []) if isinstance(f, Mapping)]
        tw_preview = "; ".join(sanitize_public_text(str(f.get("summary") or "")) for f in tw_findings[:4])
        extra_tw = f" (+{len(tw_findings) - 4} more)" if len(tw_findings) > 4 else ""
        tw_prefix = "**Test-Weakening Heuristic:** FAIL" if tw_info.get("strict_fail") else "**Warning — Test-Weakening Heuristic:**"
        files_part = ", ".join(f"`{p}`" for p in tw_files[:10])
        lines.append(f"- {tw_prefix} {files_part} ({tw_preview}{extra_tw})")

    if result.get("diff_unavailable"):
        lines.append(
            f"- **Diff Error:** {sanitize_public_text(result.get('diff_error') or 'Git diff unavailable')}"
        )

    if signed_info.get("enabled"):
        if signed_info.get("ok"):
            checked_n = int(signed_info.get("checked") or 0)
            lines.append(f"- **Signed Commits:** PASS (`{checked_n}` commit(s) verified)")
        else:
            failed_commits = list(signed_info.get("failed") or [])
            if failed_commits:
                lines.append(
                    f"- **Signed Commits:** FAIL ({len(failed_commits)} unsigned: "
                    + ", ".join(f"`{str(item.get('rev') or '?')}`" for item in failed_commits[:10])
                    + ")"
                )
            else:
                lines.append(
                    f"- **Signed Commits:** FAIL ({sanitize_public_text(signed_info.get('summary') or 'verification failed')})"
                )

    if result.get("persona_violation"):
        p_viols = list(result.get("persona_violations") or [])
        lines.append(
            f"- **Persona Gate:** FAIL ({len(p_viols)} read-only persona code violation(s))"
        )

    if result.get("constitutional_violations"):
        c_viols = list(result.get("constitutional_violations") or [])
        lines.append(
            "- **Constitutional Immutable Guard:** FAIL ("
            + ", ".join(f"`{p}`" for p in c_viols[:10])
            + ")"
        )

    if result.get("tier_locked_violations"):
        t_viols = list(result.get("tier_locked_violations") or [])
        lines.append(
            "- **Tier-Locked Guard:** FAIL ("
            + ", ".join(f"`{v.get('path')}` ({v.get('path_tier')} > {v.get('actor_tier')})" for v in t_viols[:10] if isinstance(v, Mapping))
            + ")"
        )

    if result.get("acceptance_tampered"):
        acc_cards = list(result.get("acceptance_tampered_cards") or [])
        lines.append(
            "- **Acceptance Integrity (`acceptance_sha256`):** FAIL ("
            + (", ".join(f"`{cid}`" for cid in acc_cards[:10]) if acc_cards else "tampered")
            + ")"
        )

    if result.get("base_policy_error"):
        lines.append(
            f"- **Approved Base Policy:** FAIL ({sanitize_public_text(str(result.get('base_policy_error') or 'invalid base policy'))})"
        )

    if result.get("blast_radius_ceiling_exceeded"):
        ceil_reasons = [
            sanitize_public_text(str(r))
            for r in (result.get("blast_radius_ceiling_reasons") or [])
            if str(r).strip()
        ]
        lines.append(
            "- **Blast Radius Ceiling:** FAIL ("
            + ("; ".join(ceil_reasons[:5]) if ceil_reasons else "exceeded configured ceiling")
            + ")"
        )

    if result.get("base_policy_weakening_detected"):
        w_findings = [
            sanitize_public_text(str(f))
            for f in (result.get("base_policy_weakening_findings") or [])
            if str(f).strip()
        ]
        detail_str = "; ".join(w_findings[:5]) + (f" (+{len(w_findings) - 5} more)" if len(w_findings) > 5 else "")
        lines.append(
            f"- **Warning — Base Policy Weakening Attempted:** Enforced approved-base policy ({detail_str or 'weakening detected'})."
        )

    if eff.get("usage_included") and isinstance(eff.get("usage_24h"), dict):
        u24 = eff["usage_24h"]
        lines.append(
            f"- **Aggregate 24h Usage:** `{int(u24.get('claims_24h') or 0)} claims` · "
            f"`{int(u24.get('tokens_24h') or 0)} tokens` · "
            f"`${float(u24.get('cost_usd_24h') or 0.0):.4f}`"
        )

    lines.extend([
        "",
        "<details>",
        "<summary>Proof Packet Details (Receipts, Blast Radius & Remediation)</summary>",
        "",
    ])
    if result.get("policy_source") == "approved_base_monotonic":
        base_sha = str(result.get("approved_base_commit") or "")
        short_sha = base_sha[:12] if base_sha else "unknown"
        lines.append(f"- **Policy Source:** `approved_base_monotonic` (`{short_sha}`)")
        lines.append("")

    if cards:
        lines.extend([
            "| Card | Title | Status | Verify Receipt | SHA-256 | HEAD Drift | Auditor |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ])
        for c in cards:
            cid = f"`{c['id']}`"
            title_cell = (
                " ".join(sanitize_public_text(str(c.get("title") or "")).splitlines())
                .replace("|", "\\|")
                .strip()
            )
            st = f"`{c.get('status') or 'unknown'}`"
            recs = c.get("verify_receipts") or []
            if recs:
                r0 = recs[0]
                ec = f"exit `{r0['exit_code']}`" if r0.get("exit_code") is not None else "exit `?`"
                dur = f", `{r0['duration_s']:.1f}s`" if r0.get("duration_s") is not None else ""
                rec_cell = f"`{r0.get('status')}` ({ec}{dur})"
                sha_raw = str(r0.get("recorded_sha256") or r0.get("sha256") or "")
                sha_cell = f"`{sha_raw[:16]}...`" if sha_raw else "_unhashed_"
                if not r0.get("hash_matches"):
                    sha_cell += " (mismatch)"
            else:
                rec_cell = "_none_"
                sha_cell = "_none_"

            if c.get("head_drifted"):
                drifted = c.get("drifted_files") or []
                drift_cell = f"`DRIFT ({len(drifted)})`" if drifted else "`DRIFT`"
            else:
                drift_cell = "`0 files drifted`"

            if c.get("is_private"):
                aud = "[redacted]"
            else:
                raw_aud = (c.get("cross_model") or {}).get("summary") or ""
                clean_aud = (
                    " ".join(sanitize_public_text(str(raw_aud)).splitlines())
                    .replace("|", "\\|")
                    .strip()
                )
                aud = clean_aud or "_none_"
            lines.append(f"| {cid} | {title_cell} | {st} | {rec_cell} | {sha_cell} | {drift_cell} | {aud} |")
        lines.append("")

    lines.extend([
        "#### Blast Radius Audit",
        f"- **In `owns_paths` ({len(in_scope)}):** " + (", ".join(f"`{p}`" for p in in_scope[:25]) if in_scope else "_none_"),
        f"- **Protected-path escapes ({len(prot_escapes)}):** " + (", ".join(f"`{p}`" for p in prot_escapes[:25]) if prot_escapes else "_none_"),
        f"- **Unowned files ({len(unowned)}):** " + (", ".join(f"`{p}`" for p in unowned[:25]) if unowned else "_none_"),
    ])
    if sensitive:
        lines.append("- **Sensitive paths touched:** " + ", ".join(f"`{p}`" for p in sensitive[:25]))

    remediation = list(result.get("remediation") or [])
    if remediation:
        lines.extend(["", "#### Remediation"])
        for item in remediation:
            lines.append(f"- {sanitize_public_text(item)}")

    source_id = str(result.get("source_id") or "").strip()
    source_suffix = f" · Source: `{sanitize_public_text(source_id)}`" if source_id else ""
    lines.extend([
        "",
        "</details>",
        "",
        f"<sub>Verified deterministically by [EOS](https://github.com/swarmcns/swarmcns) · Add `Verified by EOS` to any repo in 5 lines{source_suffix}</sub>",
        "",
    ])
    return _truncate_markdown("\n".join(lines), max_chars)


def render_proof_packet_check_run(result: dict[str, Any]) -> dict[str, Any]:
    """Render a GitHub Check Run JSON payload from a ``run_pr_proof_check`` result."""
    verdict = str(result.get("verdict") or "fail_no_linked_cards")
    passed = bool(result.get("passed"))
    signed_info = result.get("signed_commits") or {}
    signed_failed = bool(signed_info.get("enabled")) and not bool(signed_info.get("ok"))
    label = "FAIL" if (signed_failed or not passed) else _verdict_label(verdict)
    br = result.get("blast_radius") or {}
    prot = list(br.get("protected_escapes") or [])
    unowned = list(br.get("unowned_non_protected") or [])

    annotations: list[dict[str, Any]] = []
    for path in prot[:25]:
        annotations.append({
            "path": path,
            "start_line": 1,
            "end_line": 1,
            "annotation_level": "failure",
            "message": f"Protected path {path!r} modified outside linked card owns_paths.",
        })
    for path in unowned[:25]:
        annotations.append({
            "path": path,
            "start_line": 1,
            "end_line": 1,
            "annotation_level": "failure" if verdict == "fail_scope_creep" else "warning",
            "message": f"File {path!r} modified outside linked card owns_paths.",
        })
    tw_info = result.get("test_weakening") if isinstance(result.get("test_weakening"), Mapping) else {}
    if tw_info.get("detected"):
        tw_level = "failure" if tw_info.get("strict_fail") else "warning"
        for item in (tw_info.get("findings") or [])[:25]:
            if isinstance(item, Mapping) and item.get("path"):
                annotations.append({
                    "path": str(item["path"]),
                    "start_line": 1,
                    "end_line": 1,
                    "annotation_level": tw_level,
                    "message": sanitize_public_text(str(item.get("summary") or "Test-weakening heuristic finding")),
                })

    conclusion = "success" if passed else "failure"
    cards = result.get("cards") or []
    done_count = sum(1 for c in cards if c.get("status") == "done")
    mc_raw = result.get("merge_confidence")
    mc = mc_raw if isinstance(mc_raw, Mapping) and "summary_line" in mc_raw else compute_merge_confidence(result)
    summary = (
        f"Verdict: {verdict} | Cards: {done_count}/{len(cards)} done | "
        f"In scope: {len(br.get('in_scope') or [])}/{int(br.get('total_files') or 0)} | "
        f"Protected escapes: {len(prot)} | {mc['summary_line']}"
    )
    if signed_info.get("enabled"):
        summary += f" | Signed commits: {'PASS' if signed_info.get('ok') else 'FAIL'}"
    return {
        "name": "Verified by EOS",
        "status": "completed",
        "conclusion": conclusion,
        "output": {
            "title": f"Verified by EOS: {label}",
            "summary": summary,
            "text": str(result.get("markdown") or render_proof_packet_markdown(result)),
            "annotations": annotations[:50],
        },
    }


def compute_acceptance_sha256(
    card_markdown_text: str,
    *,
    epic_mod: Any = None,
    normalize_checkboxes: bool = True,
) -> str:
    """Compute a normalized SHA-256 digest of a card's ``## Acceptance`` section."""
    em = epic_mod if epic_mod is not None else _epic_mod()
    acc = em.section_text(card_markdown_text or "", "Acceptance") or ""
    norm = acc.replace("\r\n", "\n").replace("\r", "\n")
    if normalize_checkboxes:
        norm = _CHECKBOX_NORM_RE.sub(r"\1[ ]\2", norm)
    norm = "\n".join(line.rstrip() for line in norm.splitlines()).strip()
    return "sha256:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _resolve_acceptance_pins_path(repo_root: Path | str) -> Path:
    root = Path(repo_root).expanduser().resolve()
    try:
        prim = cns_worktree.resolve_primary_repo_root(root)
        if isinstance(prim, Path):
            root = prim
    except Exception:
        pass
    return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local") / "acceptance_pins.json"


def _load_acceptance_pins_doc(pins_path: Path) -> dict[str, Any]:
    if not pins_path.exists():
        return {"schema_version": 1, "pins": {}}
    try:
        raw = json.loads(pins_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and isinstance(raw.get("pins"), dict):
            return raw
    except Exception:
        pass
    return {"schema_version": 1, "pins": {}}


def pin_card_acceptance_sha256(
    repo_root: Path | str,
    epic_name: str,
    card_id: str,
    card_markdown_text: str,
    *,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Pin baseline ``## Acceptance`` SHA-256 for a card in ``0o600 .eos-local/acceptance_pins.json``."""
    pins_path = _resolve_acceptance_pins_path(repo_root)
    doc = _load_acceptance_pins_doc(pins_path)
    pins = dict(doc.get("pins") or {})
    pin_key = f"{epic_name}/{card_id}"
    sha = compute_acceptance_sha256(card_markdown_text)
    if pin_key in pins and not overwrite:
        existing = pins[pin_key] if isinstance(pins[pin_key], dict) else {}
        return {
            "key": pin_key,
            "acceptance_sha256": str(existing.get("acceptance_sha256") or sha),
            "created": False,
        }
    pins[pin_key] = {
        "epic": str(epic_name),
        "card_id": str(card_id),
        "acceptance_sha256": sha,
    }
    doc["schema_version"] = 1
    doc["pins"] = pins
    pins_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(pins_path, doc, mode=0o600)
    return {"key": pin_key, "acceptance_sha256": sha, "created": True}


def load_pinned_acceptance_sha256(
    repo_root: Path | str,
    epic_name: str,
    card_id: str,
) -> str | None:
    """Return claim-time pinned ``## Acceptance`` SHA-256 from ``.eos-local/acceptance_pins.json``."""
    pins_path = _resolve_acceptance_pins_path(repo_root)
    doc = _load_acceptance_pins_doc(pins_path)
    entry = (doc.get("pins") or {}).get(f"{epic_name}/{card_id}")
    if isinstance(entry, dict):
        val = str(entry.get("acceptance_sha256") or "").strip()
        return val or None
    return None


def _git_show_file_text(
    repo_root: Path,
    ref: str,
    rel_path: str,
) -> str | None:
    safe_ref = _validate_git_ref(ref, label="acceptance_base_ref")
    rel_posix = PurePosixPath(str(rel_path).replace("\\", "/")).as_posix()
    proc = _run_git(repo_root, ["show", f"{safe_ref}:{rel_posix}"], timeout=10.0)
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def _resolve_baseline_acceptance_sha256(
    repo_root: Path,
    card_rel: str,
    epic_name: str,
    card_id: str,
    *,
    base_ref: str | None,
    head_ref: str | None = None,
    has_git: bool,
    epic_mod: Any = None,
) -> tuple[str | None, str | None]:
    """Resolve baseline ``## Acceptance`` SHA-256 from git base first, then ``.eos-local`` pin."""
    if has_git and card_rel:
        candidate_refs: list[tuple[str, str]] = []
        if base_ref:
            candidate_refs.append((base_ref, f"git:{base_ref}"))
        else:
            # Without explicit base_ref, check HEAD (catches uncommitted edits) and HEAD~1 (if committed).
            eff_head = head_ref or "HEAD"
            candidate_refs.append((eff_head, f"git:{eff_head}"))
            chk_parent = _run_git(repo_root, ["rev-parse", "--verify", "--quiet", f"{eff_head}~1^{{commit}}"], timeout=5.0)
            if chk_parent.returncode == 0:
                candidate_refs.append((f"{eff_head}~1", f"git:{eff_head}~1"))

        if len(candidate_refs) == 1:
            ref_name, source_label = candidate_refs[0]
            try:
                base_txt = _git_show_file_text(repo_root, ref_name, card_rel)
            except ProofDiffError:
                base_txt = None
            if base_txt is not None:
                return compute_acceptance_sha256(base_txt, epic_mod=epic_mod), source_label
        else:
            # Prefer HEAD~1 if HEAD modified the card relative to HEAD~1; fall back to HEAD if uncommitted edit.
            head_txt = None
            parent_txt = None
            try:
                head_txt = _git_show_file_text(repo_root, candidate_refs[0][0], card_rel)
            except ProofDiffError:
                head_txt = None
            try:
                parent_txt = _git_show_file_text(repo_root, candidate_refs[1][0], card_rel)
            except ProofDiffError:
                parent_txt = None
            if parent_txt is not None and head_txt is not None:
                p_sha = compute_acceptance_sha256(parent_txt, epic_mod=epic_mod)
                h_sha = compute_acceptance_sha256(head_txt, epic_mod=epic_mod)
                if p_sha != h_sha:
                    return p_sha, candidate_refs[1][1]
                return h_sha, candidate_refs[0][1]
            if head_txt is not None:
                return compute_acceptance_sha256(head_txt, epic_mod=epic_mod), candidate_refs[0][1]
            if parent_txt is not None:
                return compute_acceptance_sha256(parent_txt, epic_mod=epic_mod), candidate_refs[1][1]

    pinned = load_pinned_acceptance_sha256(repo_root, epic_name, card_id)
    if pinned:
        return pinned, "local_pin"
    return None, None


def _all_docs_only(diff_paths: list[str]) -> bool:
    if not diff_paths:
        return True
    for p in diff_paths:
        suf = PurePosixPath(p).suffix.lower()
        if suf not in _DOCS_EXTENSIONS:
            return False
    return True


def _is_ordinary_user_doc_path(rel_path: str) -> bool:
    """Return True for ordinary user docs (``README.md``, ``QUICKSTART.md``, ``docs/**``)."""
    norm = rel_path.strip()
    while norm.startswith("./"):
        norm = norm[2:]
    norm = norm.lower()
    return norm in ("readme.md", "quickstart.md") or norm.startswith("docs/")


def _collect_persona_authorized_non_code_diff_paths(
    eff_root: Path,
    *,
    resolved_diff: Sequence[str],
    linked: Sequence[tuple[Any, Any]],
    cfg: dict[str, Any],
    epic_mod: Any,
    eff_actor_rank: int,
    case_insensitive: bool,
) -> set[str]:
    """Return L3-classified diff paths authorized by a linked card's explicit owns_paths + non-code persona."""
    if not linked or eff_actor_rank < 1 or not resolved_diff:
        return set()
    l3_candidates = [
        p
        for p in resolved_diff
        if cns_mandates.classify_artifact_path(p, repo_root=eff_root) == "L3"
        and cns_mandates.is_persona_non_code_deliverable_path(p, repo_root=eff_root)
    ]
    if not l3_candidates:
        return set()

    authorized: set[str] = set()
    for _ep, card in linked:
        if card.status == "dropped":
            continue
        card_owns = cns_board.normalize_owned_paths(card.lst("owns_paths"))
        if not card_owns:
            continue
        card_persona_val = card.opt("persona")
        card_workers: list[str] = []
        for cand_agent in (
            card.opt("completed_by"),
            card.opt("agent"),
            *epic_mod.agent_ids_in_history(card),
        ):
            clean_w = str(cand_agent or "").strip()
            if clean_w and clean_w not in card_workers:
                card_workers.append(clean_w)
        workers_to_check = list(card_workers) if card_workers else ([""] if card_persona_val else [])
        if not workers_to_check:
            continue
        for p in l3_candidates:
            if p in authorized:
                continue
            if not _matches_any_pattern(p, card_owns, case_insensitive=case_insensitive):
                continue
            all_workers_ok = True
            for w_agent in workers_to_check:
                p_chk = cns_security.check_persona_claim_permission(
                    w_agent,
                    [p],
                    cfg,
                    card_persona=card_persona_val,
                    repo_root=eff_root,
                )
                p_obj = p_chk.get("persona")
                if (
                    not p_chk.get("allowed")
                    or p_obj is None
                    or bool(p_obj.get("can_edit_code", True))
                    or not bool(p_obj.get("allowed_write_paths"))
                ):
                    all_workers_ok = False
                    break
            if all_workers_ok:
                authorized.add(p)
    return authorized


def _load_repo_config_with_fallback(repo_root: Path) -> dict[str, Any]:
    """Load repository ``cns_repo_config.yaml`` checking ``eos/``, ``framework/``, then repo root."""
    cfg = cns_config.load_repo_config(repo_root=repo_root)
    if cfg:
        return cfg
    root_cfg = repo_root / "cns_repo_config.yaml"
    if root_cfg.is_file() and not root_cfg.is_symlink():
        return cns_config.load_repo_config(path=root_cfg)
    return {}


def _extract_protected_paths(cfg_map: Mapping[str, Any] | None) -> tuple[str, ...]:
    """Return union of ``security.protected_paths`` (with defaults) and top-level ``protected_paths``."""
    cfg_dict = dict(cfg_map) if isinstance(cfg_map, Mapping) else {}
    sec_paths = cns_config.get_protected_paths(cfg_dict)
    top_raw = cfg_dict.get("protected_paths")
    top_cleaned = cns_config._normalize_str_list(top_raw) if top_raw is not None else []
    return tuple(dict.fromkeys([*sec_paths, *top_cleaned]))


def _has_explicit_empty_protected_paths(cfg_map: Mapping[str, Any] | None) -> bool:
    """Return True if candidate config explicitly sets an empty ``protected_paths`` list."""
    if not isinstance(cfg_map, Mapping):
        return False
    sec = cfg_map.get("security")
    if isinstance(sec, Mapping) and "protected_paths" in sec and sec["protected_paths"] is not None:
        if not cns_config._normalize_str_list(sec["protected_paths"]):
            return True
    if "protected_paths" in cfg_map and cfg_map["protected_paths"] is not None:
        if not cns_config._normalize_str_list(cfg_map["protected_paths"]):
            return True
    return False


def _parse_yaml_mapping_strict(raw_text: str, *, label: str) -> dict[str, Any]:
    """Parse YAML config safely and fail closed on syntax errors or non-mapping roots."""
    if not str(raw_text or "").strip():
        return {}
    try:
        loaded = cns_config.yaml_safe_load(raw_text)
    except Exception as exc:
        raise ProofDiffError(
            f"Malformed YAML in {label}: {sanitize_public_text(str(exc))}",
            code="invalid_base_policy",
        ) from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ProofDiffError(
            f"{label} must be a YAML mapping, got {type(loaded).__name__}",
            code="invalid_base_policy",
        )
    return loaded


def _resolve_approved_base_commit(
    repo_root: Path,
    base_ref: str,
    head_ref: str = "HEAD",
) -> str:
    """Resolve ``merge-base(base_ref, head_ref)``, falling back to ``base_ref`` commit SHA.

    Fails closed by raising ``ProofDiffError(..., code="invalid_base_policy")`` when
    ``base_ref`` cannot be resolved to a valid commit.
    """
    safe_base = _validate_git_ref(base_ref, label="base")
    safe_head = _validate_git_ref(head_ref or "HEAD", label="head")
    if not _is_git_repo(repo_root):
        raise ProofDiffError(
            f"Cannot resolve approved base {safe_base!r}: repository is not a valid git working tree",
            code="invalid_base_policy",
        )
    try:
        mb_proc = _run_git(repo_root, ["merge-base", safe_base, safe_head], timeout=10.0)
        if mb_proc.returncode == 0:
            mb_sha = mb_proc.stdout.decode("utf-8", errors="replace").strip()
            if mb_sha:
                return mb_sha
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProofDiffError(
            f"Failed resolving merge-base for approved base {safe_base!r}: {exc}",
            code="invalid_base_policy",
        ) from exc
    try:
        rev_proc = _run_git(repo_root, ["rev-parse", "--verify", "--quiet", f"{safe_base}^{{commit}}"], timeout=5.0)
        if rev_proc.returncode == 0:
            base_sha = rev_proc.stdout.decode("utf-8", errors="replace").strip()
            if base_sha:
                return base_sha
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProofDiffError(
            f"Failed verifying approved base commit {safe_base!r}: {exc}",
            code="invalid_base_policy",
        ) from exc
    raise ProofDiffError(
        f"Cannot resolve approved base ref {safe_base!r} to a valid git commit",
        code="invalid_base_policy",
    )


def _load_approved_base_config(
    repo_root: Path,
    base_commit: str,
) -> tuple[dict[str, Any] | None, str | None]:
    """Load ``cns_repo_config.yaml`` from ``base_commit`` via ``git show`` (size-capped, fail-closed)."""
    safe_commit = _validate_git_ref(base_commit, label="approved_base_commit")
    for rel_path in _BASE_REPO_CONFIG_CANDIDATES:
        try:
            ls_proc = _run_git(repo_root, ["ls-tree", "-z", safe_commit, "--", rel_path], timeout=5.0)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ProofDiffError(
                f"Failed inspecting approved base config {rel_path!r}: {exc}",
                code="invalid_base_policy",
            ) from exc
        if ls_proc.returncode != 0 or not ls_proc.stdout.strip():
            continue
        first_entry = ls_proc.stdout.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
        meta_part, _, _ = first_entry.partition("\t")
        meta_tokens = meta_part.split()
        if len(meta_tokens) < 3:
            continue
        mode, obj_type, obj_sha = meta_tokens[0], meta_tokens[1], meta_tokens[2]
        if mode == "120000":
            raise ProofDiffError(
                f"Refusing symlinked approved base config {rel_path!r} at {safe_commit[:12]}",
                code="invalid_base_policy",
            )
        if obj_type != "blob":
            continue
        try:
            size_proc = _run_git(repo_root, ["cat-file", "-s", obj_sha], timeout=5.0)
            if size_proc.returncode == 0:
                size_txt = size_proc.stdout.decode("utf-8", errors="replace").strip()
                if size_txt.isdigit() and int(size_txt) > _MAX_BASE_CONFIG_BYTES:
                    raise ProofDiffError(
                        f"Approved base config {rel_path!r} exceeds {_MAX_BASE_CONFIG_BYTES} byte limit",
                        code="invalid_base_policy",
                    )
            show_proc = _run_git(repo_root, ["show", f"{safe_commit}:{rel_path}"], timeout=10.0)
        except ProofDiffError:
            raise
        except (OSError, subprocess.SubprocessError) as exc:
            raise ProofDiffError(
                f"Failed reading approved base config {rel_path!r}: {exc}",
                code="invalid_base_policy",
            ) from exc
        if show_proc.returncode != 0:
            err = show_proc.stderr.decode("utf-8", errors="replace").strip()
            raise ProofDiffError(
                f"Failed reading approved base config {rel_path!r} ({err or 'git show error'})",
                code="invalid_base_policy",
            )
        if len(show_proc.stdout) > _MAX_BASE_CONFIG_BYTES:
            raise ProofDiffError(
                f"Approved base config {rel_path!r} exceeds {_MAX_BASE_CONFIG_BYTES} byte limit",
                code="invalid_base_policy",
            )
        try:
            raw_text = show_proc.stdout.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ProofDiffError(
                f"Approved base config {rel_path!r} is not valid UTF-8: {exc}",
                code="invalid_base_policy",
            ) from exc
        parsed = _parse_yaml_mapping_strict(raw_text, label=f"{rel_path}@{safe_commit[:12]}")
        return parsed, rel_path
    return None, None


def _merge_approved_base_policy(
    repo_root: Path,
    *,
    candidate_cfg: Mapping[str, Any],
    cand_proof_cfg: Mapping[str, Any],
    cand_sk_cfg: Mapping[str, Any],
    base_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Monotonically tighten PR proof, protected_paths, holdout.paths, and skeptic policy against approved base."""
    base_proof_cfg = load_pr_proof_config(base_cfg, repo_root=repo_root)
    base_sk_cfg = cns_config.load_skeptic_config(base_cfg)
    try:
        pol_base = _orchestrator_mod().effective_policy(repo_root, project_cfg=base_cfg)
        if isinstance(pol_base, dict) and isinstance(pol_base.get("skeptic"), dict):
            base_sk_cfg = pol_base["skeptic"]
    except Exception:
        pass

    base_protected = _extract_protected_paths(base_cfg)
    cand_protected = _extract_protected_paths(candidate_cfg)
    base_holdout = cns_security.get_holdout_paths(base_cfg)
    cand_holdout = cns_security.get_holdout_paths(dict(candidate_cfg))

    eff_holdout = tuple(dict.fromkeys([*base_holdout, *cand_holdout]))
    eff_protected = tuple(dict.fromkeys([*base_protected, *cand_protected, *base_holdout, *cand_holdout]))

    findings: list[str] = []

    cand_prot_set = set(cand_protected)
    dropped_prot = [p for p in base_protected if p not in cand_prot_set]
    if dropped_prot:
        findings.append(
            "Candidate config removed or omitted approved-base protected_paths: "
            + ", ".join(dropped_prot[:10])
        )
    if _has_explicit_empty_protected_paths(candidate_cfg):
        findings.append("Candidate config set empty protected_paths (enforcing approved-base protected_paths)")

    cand_holdout_set = set(cand_holdout)
    dropped_holdout = [p for p in base_holdout if p not in cand_holdout_set]
    if dropped_holdout:
        findings.append(
            "Candidate config removed or omitted approved-base holdout.paths: "
            + ", ".join(dropped_holdout[:10])
        )

    eff_proof_cfg = dict(cand_proof_cfg)
    strict_true_keys = (
        "require_verified",
        "require_acceptance_unchanged",
        "strict_scope",
        "require_scope_within_owns_paths",
        "require_cross_model",
        "require_head_match",
        "require_signed_commits",
        "strict_test_weakening",
        "case_insensitive",
    )
    reported_scope_weakening = False
    for bk in strict_true_keys:
        b_val = bool(base_proof_cfg.get(bk, False))
        c_val = bool(cand_proof_cfg.get(bk, False))
        eff_proof_cfg[bk] = bool(b_val or c_val)
        if b_val and not c_val:
            if bk in ("strict_scope", "require_scope_within_owns_paths"):
                if reported_scope_weakening:
                    continue
                reported_scope_weakening = True
            findings.append(f"Candidate config weakened pr_proof.{bk} from True to False (enforcing approved base)")

    b_unlinked = bool(base_proof_cfg.get("allow_unlinked_prs", False))
    c_unlinked = bool(cand_proof_cfg.get("allow_unlinked_prs", False))
    eff_proof_cfg["allow_unlinked_prs"] = bool(b_unlinked and c_unlinked)
    if not b_unlinked and c_unlinked:
        findings.append("Candidate config enabled pr_proof.allow_unlinked_prs (enforcing approved base=False)")

    b_globs = list(base_proof_cfg.get("allowed_unowned_globs") or [])
    c_globs = list(cand_proof_cfg.get("allowed_unowned_globs") or [])
    b_glob_set = set(b_globs)
    c_glob_set = set(c_globs)
    added_globs = [g for g in c_globs if g not in b_glob_set]
    if added_globs:
        findings.append(
            "Candidate config added pr_proof.allowed_unowned_globs outside approved base: "
            + ", ".join(added_globs[:10])
        )
    eff_proof_cfg["allowed_unowned_globs"] = [g for g in b_globs if g in c_glob_set]

    for nk in ("max_changed_files", "max_changed_lines"):
        b_num = base_proof_cfg.get(nk)
        c_num = cand_proof_cfg.get(nk)
        if b_num is not None and c_num is not None:
            eff_proof_cfg[nk] = min(int(b_num), int(c_num))
            if int(c_num) > int(b_num):
                findings.append(
                    f"Candidate config raised pr_proof.{nk} ({c_num} > approved base {b_num}; enforcing {b_num})"
                )
        elif b_num is not None and c_num is None:
            eff_proof_cfg[nk] = int(b_num)
            findings.append(f"Candidate config removed pr_proof.{nk}={b_num} (enforcing approved base)")
        else:
            eff_proof_cfg[nk] = c_num

    eff_sk_cfg = dict(cand_sk_cfg)
    for sk_bool in (
        "require_different_agent",
        "require_different_model_family",
        "require_fresh_evidence",
        "enforce_cross_model_attestation",
    ):
        b_sv = bool(base_sk_cfg.get(sk_bool, False))
        c_sv = bool(cand_sk_cfg.get(sk_bool, False))
        eff_sk_cfg[sk_bool] = bool(b_sv or c_sv)
        if b_sv and not c_sv:
            findings.append(f"Candidate config weakened skeptic.{sk_bool} from True to False (enforcing approved base)")
    b_amo = bool(base_sk_cfg.get("allow_mandated_orchestrator_override", False))
    c_amo = bool(cand_sk_cfg.get("allow_mandated_orchestrator_override", False))
    eff_sk_cfg["allow_mandated_orchestrator_override"] = bool(b_amo and c_amo)
    if not b_amo and c_amo:
        findings.append(
            "Candidate config enabled skeptic.allow_mandated_orchestrator_override (enforcing approved base=False)"
        )

    sanitized_findings = list(
        dict.fromkeys(
            sanitize_public_text(msg, repo_root=repo_root)
            for msg in findings
            if str(msg).strip()
        )
    )
    return {
        "proof_cfg": eff_proof_cfg,
        "effective_protected_paths": eff_protected,
        "holdout_paths": eff_holdout,
        "sk_cfg": eff_sk_cfg,
        "weakening_detected": bool(sanitized_findings),
        "weakening_findings": sanitized_findings,
    }


def run_pr_proof_check(
    repo_root: Path | str | None = None,
    *,
    epic_path: Path | str | None = None,
    card_ids: list[str] | None = None,
    pr_meta: dict[str, Any] | None = None,
    pr_meta_file: Path | str | None = None,
    auto_discover: bool = False,
    diff_paths: list[str] | None = None,
    diff_file: Path | str | None = None,
    diff_text: str | None = None,
    diff_patch_text: str | None = None,
    base: str | None = None,
    head: str | None = None,
    strict: bool = False,
    strict_scope: bool | None = None,
    strict_test_weakening: bool | None = None,
    require_cross_model: bool | None = None,
    require_head_match: bool | None = None,
    allow_unlinked_prs: bool | None = None,
    require_signed_commits: bool | None = None,
    actor_tier: str | None = None,
    include_usage: bool = False,
    trusted_receipt_shas: Sequence[str] | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the complete offline-deterministic EOS PR Proof Gate evaluation."""
    epic_mod = _epic_mod()
    if repo_root is not None:
        eff_root = Path(repo_root).expanduser().resolve()
    elif epic_path is not None:
        ep_tmp = epic_mod.load_epic(epic_path)
        eff_root = Path(ep_tmp.repo_root or ep_tmp.root).resolve()
    else:
        eff_root = Path.cwd().resolve()

    cfg = _load_repo_config_with_fallback(eff_root)
    proof_cfg = load_pr_proof_config(cfg, repo_root=eff_root)
    protected_paths = _extract_protected_paths(cfg)
    holdout_paths = cns_security.get_holdout_paths(cfg)
    effective_protected_paths = tuple(dict.fromkeys([*protected_paths, *holdout_paths]))
    sk_cfg = cns_config.load_skeptic_config(cfg)
    try:
        pol = _orchestrator_mod().effective_policy(eff_root, project_cfg=cfg)
        if isinstance(pol, dict) and isinstance(pol.get("skeptic"), dict):
            sk_cfg = pol["skeptic"]
    except Exception:
        pass

    policy_source = "working_tree"
    approved_base_commit: str | None = None
    base_config_path: str | None = None
    base_policy_weakening_detected = False
    base_policy_weakening_findings: list[str] = []
    base_policy_error: str | None = None

    if base is not None and str(base).strip() and _is_git_repo(eff_root):
        try:
            approved_base_commit = _resolve_approved_base_commit(eff_root, str(base), head or "HEAD")
            if approved_base_commit is not None:
                base_cfg, base_config_path = _load_approved_base_config(eff_root, approved_base_commit)
                if base_cfg is not None:
                    merged_pol = _merge_approved_base_policy(
                        eff_root,
                        candidate_cfg=cfg,
                        cand_proof_cfg=proof_cfg,
                        cand_sk_cfg=sk_cfg,
                        base_cfg=base_cfg,
                    )
                    policy_source = "approved_base_monotonic"
                    proof_cfg = merged_pol["proof_cfg"]
                    effective_protected_paths = merged_pol["effective_protected_paths"]
                    holdout_paths = merged_pol["holdout_paths"]
                    sk_cfg = merged_pol["sk_cfg"]
                    base_policy_weakening_detected = bool(merged_pol["weakening_detected"])
                    base_policy_weakening_findings = list(merged_pol["weakening_findings"])
        except ProofDiffError as exc:
            policy_source = "invalid_base_policy"
            base_policy_error = sanitize_public_text(str(exc), repo_root=eff_root)

    eff_strict_scope = proof_cfg["strict_scope"] if strict_scope is None else bool(strict_scope)
    eff_require_cm = proof_cfg["require_cross_model"] if require_cross_model is None else bool(require_cross_model)
    eff_require_head = proof_cfg["require_head_match"] if require_head_match is None else bool(require_head_match)
    eff_allow_unlinked = proof_cfg["allow_unlinked_prs"] if allow_unlinked_prs is None else bool(allow_unlinked_prs)
    eff_require_signed = (
        bool(proof_cfg.get("require_signed_commits", False))
        if require_signed_commits is None
        else bool(require_signed_commits)
    )
    eff_require_verified = bool(proof_cfg.get("require_verified", True))
    eff_require_acceptance_unchanged = bool(proof_cfg.get("require_acceptance_unchanged", True))
    eff_strict_test_weakening = (
        bool(proof_cfg.get("strict_test_weakening", False))
        if strict_test_weakening is None
        else bool(strict_test_weakening)
    )
    eff_max_changed_files = proof_cfg.get("max_changed_files")
    eff_max_changed_lines = proof_cfg.get("max_changed_lines")
    case_insensitive = bool(proof_cfg.get("case_insensitive", False))
    allowed_unowned = list(proof_cfg.get("allowed_unowned_globs") or [])

    loaded_pr_meta = pr_meta
    if loaded_pr_meta is None and pr_meta_file is not None:
        meta_p = Path(pr_meta_file).expanduser().resolve()
        loaded_pr_meta = json.loads(meta_p.read_text(encoding="utf-8"))

    # 1. Resolve PR changed file paths (fail-closed on shallow clones or unsafe paths)
    resolved_diff: list[str] = []
    diff_unavailable = False
    is_shallow_clone = False
    diff_error: str | None = None
    used_git_diff = False
    numstat_base: str | None = None
    numstat_head: str | None = None

    try:
        if diff_paths is not None:
            for p in diff_paths:
                norm = normalize_diff_path(p, repo_root=eff_root)
                if norm and norm not in resolved_diff:
                    resolved_diff.append(norm)
        elif diff_file is not None:
            df_path = Path(diff_file).expanduser().resolve()
            resolved_diff = parse_diff_paths(df_path.read_text(encoding="utf-8"), repo_root=eff_root)
        elif diff_text is not None:
            resolved_diff = parse_diff_paths(diff_text, repo_root=eff_root)
        elif base is not None:
            used_git_diff = True
            numstat_base = base
            numstat_head = head or "HEAD"
            resolved_diff = collect_git_diff_paths(eff_root, base, head or "HEAD")
        elif _is_git_repo(eff_root):
            eff_head_ref = _validate_git_ref(head or "HEAD", label="head")
            head_chk = _run_git(eff_root, ["rev-parse", "--verify", "--quiet", f"{eff_head_ref}^{{commit}}"], timeout=5.0)
            if head_chk.returncode != 0:
                if head is not None:
                    raise ProofDiffError(
                        f"Cannot resolve git head {eff_head_ref!r}",
                        code="invalid_ref",
                    )
                used_git_diff = False
            else:
                shallow_proc = _run_git(eff_root, ["rev-parse", "--is-shallow-repository"], timeout=5.0)
                if shallow_proc.returncode != 0:
                    err = shallow_proc.stderr.decode("utf-8", errors="replace").strip()
                    raise ProofDiffError(
                        f"Failed checking shallow-clone state ({err or 'git error'}); set fetch-depth: 0.",
                        code="git_error",
                    )
                if shallow_proc.stdout.decode("utf-8", errors="replace").strip().lower() == "true":
                    raise ProofDiffError(
                        "Shallow git clone detected (--is-shallow-repository=true); set `fetch-depth: 0` in actions/checkout@v4 so merge-base and blast-radius diff can be verified.",
                        code="shallow_clone",
                    )
                parent_chk = _run_git(
                    eff_root,
                    ["rev-parse", "--verify", "--quiet", f"{eff_head_ref}~1^{{commit}}"],
                    timeout=5.0,
                )
                used_git_diff = True
                numstat_head = eff_head_ref
                if parent_chk.returncode == 0:
                    numstat_base = f"{eff_head_ref}~1"
                    resolved_diff = collect_git_diff_paths(eff_root, f"{eff_head_ref}~1", eff_head_ref)
                else:
                    # Root commit: collect all files introduced in the root commit
                    dt_proc = _run_git(
                        eff_root,
                        ["-c", "core.quotepath=false", "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", "-z", eff_head_ref],
                    )
                    if dt_proc.returncode != 0:
                        err = dt_proc.stderr.decode("utf-8", errors="replace").strip()
                        raise ProofDiffError(
                            f"git diff-tree {eff_head_ref} failed ({err or 'exit non-zero'}).",
                            code="git_diff_failed",
                        )
                    seen_dt: set[str] = set()
                    for chunk in dt_proc.stdout.split(b"\x00"):
                        if not chunk:
                            continue
                        norm_dt = normalize_diff_path(chunk.decode("utf-8", errors="replace"), repo_root=eff_root)
                        if norm_dt and norm_dt not in seen_dt:
                            seen_dt.add(norm_dt)
                            resolved_diff.append(norm_dt)
    except ProofPathError as exc:
        diff_unavailable = True
        diff_error = sanitize_public_text(str(exc), repo_root=eff_root)
    except ProofDiffError as exc:
        diff_unavailable = True
        is_shallow_clone = exc.code == "shallow_clone"
        diff_error = sanitize_public_text(str(exc), repo_root=eff_root)

    # 2. Resolve linked cards
    linked, missing_explicit = _resolve_linked_cards(
        eff_root,
        epic_mod,
        epic_path=epic_path,
        explicit_card_ids=card_ids,
        pr_meta=loaded_pr_meta,
        auto_discover=auto_discover,
        diff_paths=resolved_diff,
        base_ref=base,
        head_ref=head or "HEAD",
    )

    has_linked_cards = bool(linked) and not missing_explicit
    combined_owns: list[str] = []
    linked_meta_allowed = list(allowed_unowned)
    for ep, c in linked:
        for ow in cns_board.normalize_owned_paths(c.lst("owns_paths")):
            if ow not in combined_owns:
                combined_owns.append(ow)
        card_rel = cns_board.normalize_owned_path(ep.display(c.path))
        state_rel = cns_board.normalize_owned_path(ep.display(ep.eos / "STATE.md"))
        lock_mg_rel = cns_board.normalize_owned_path(ep.display(ep.eos / ".cns.lock"))
        lock_eos_rel = cns_board.normalize_owned_path(ep.display(ep.eos / ".eos.lock"))
        for meta_rel in (card_rel, state_rel, lock_mg_rel, lock_eos_rel):
            if meta_rel and meta_rel not in linked_meta_allowed:
                linked_meta_allowed.append(meta_rel)

    # 3. Blast-radius classification
    blast_radius = classify_blast_radius(
        resolved_diff,
        combined_owns,
        protected_paths=effective_protected_paths,
        allowed_unowned_globs=linked_meta_allowed,
        case_insensitive=case_insensitive,
    )
    holdout_modified_paths: list[str] = []
    if holdout_paths:
        for p in resolved_diff:
            if cns_security.matches_holdout_path(p, holdout_paths, case_insensitive=case_insensitive):
                holdout_modified_paths.append(p)
                if p in blast_radius["in_scope"]:
                    blast_radius["in_scope"].remove(p)
                if p not in blast_radius["protected_escapes"]:
                    blast_radius["protected_escapes"].append(p)
                blast_radius["protected_outside_owns"] = True
    blast_radius["holdout_modified"] = holdout_modified_paths
    if used_git_diff and not diff_unavailable and numstat_head is not None:
        total_lines = _collect_git_diff_line_count(eff_root, numstat_base, numstat_head)
        if total_lines is not None:
            blast_radius["total_lines"] = total_lines

    # 3b. Unconditional constitutional immutable & above-tier locked diff guards (independent of owns_paths)
    try:
        eff_gov = cns_mandates.load_effective_governance(eff_root)
    except Exception:
        eff_gov = {"configured": False, "self_improvement_tier": "L1"}
    explicit_actor_tier = actor_tier is not None and bool(str(actor_tier).strip())
    raw_actor_tier = (
        str(actor_tier).strip().upper()
        if explicit_actor_tier
        else str(eff_gov.get("self_improvement_tier") or "L1").strip().upper()
    )
    if raw_actor_tier not in _ACTOR_TIER_RANK:
        raw_actor_tier = "L1"
    if raw_actor_tier != "HUMAN" and bool(eff_gov.get("configured")):
        gov_ceil = str(eff_gov.get("self_improvement_tier") or "L1").strip().upper()
        if gov_ceil in _ACTOR_TIER_RANK and _ACTOR_TIER_RANK[raw_actor_tier] > _ACTOR_TIER_RANK[gov_ceil]:
            raw_actor_tier = gov_ceil
    eff_actor_rank = _ACTOR_TIER_RANK[raw_actor_tier]
    is_unconfigured_zero_tax = not bool(eff_gov.get("configured"))
    is_unlinked_docs_opt_out_eligible = (
        eff_allow_unlinked
        and not strict
        and not has_linked_cards
        and _all_docs_only(resolved_diff)
        and str(eff_gov.get("self_improvement_tier") or "L1").strip().upper() != "L0"
    )

    persona_authorized_non_code_diff_paths = _collect_persona_authorized_non_code_diff_paths(
        eff_root,
        resolved_diff=resolved_diff,
        linked=linked,
        cfg=cfg,
        epic_mod=epic_mod,
        eff_actor_rank=eff_actor_rank,
        case_insensitive=case_insensitive,
    )

    constitutional_violations: list[str] = []
    tier_locked_violations: list[dict[str, Any]] = []
    for p in resolved_diff:
        if cns_mandates.is_constitutional_immutable_path(p, repo_root=eff_root):
            if p not in constitutional_violations:
                constitutional_violations.append(p)
        path_tier = cns_mandates.classify_artifact_path(p, repo_root=eff_root)
        path_rank = _PATH_TIER_LOCK_RANK.get(path_tier, 5)
        is_linked_meta = path_tier == "L3" and _matches_any_pattern(
            p, linked_meta_allowed, case_insensitive=case_insensitive
        )
        is_ordinary_doc_exempt = (
            (not explicit_actor_tier)
            and path_tier == "L3"
            and _is_ordinary_user_doc_path(p)
            and (is_unconfigured_zero_tax or is_unlinked_docs_opt_out_eligible)
        )
        is_persona_doc_deliverable = (
            path_tier == "L3"
            and p in persona_authorized_non_code_diff_paths
        )
        if (
            not is_linked_meta
            and not is_ordinary_doc_exempt
            and not is_persona_doc_deliverable
            and path_rank > eff_actor_rank
        ):
            tier_locked_violations.append({
                "path": p,
                "path_tier": path_tier,
                "actor_tier": raw_actor_tier,
            })

    for vp in [*constitutional_violations, *(item["path"] for item in tier_locked_violations)]:
        if vp in blast_radius["in_scope"]:
            blast_radius["in_scope"].remove(vp)
        if vp not in blast_radius["protected_escapes"]:
            blast_radius["protected_escapes"].append(vp)
        blast_radius["protected_outside_owns"] = True

    blast_radius["constitutional_violations"] = constitutional_violations
    blast_radius["tier_locked_violations"] = tier_locked_violations

    protected_outside_owns = bool(blast_radius["protected_outside_owns"])
    non_protected_creep = bool(blast_radius["non_protected_creep"])

    # 4. Evaluate each linked card: completeness, receipts, HEAD drift, cross-model
    has_git = _is_git_repo(eff_root)
    eff_head_ref = head or "HEAD"
    if has_git and not used_git_diff:
        # Verify whether eff_head_ref actually resolves to a commit (repo may have 0 commits)
        rev_p = _run_git(eff_root, ["rev-parse", "--verify", eff_head_ref], timeout=5.0)
        if rev_p.returncode != 0:
            has_git = False

    card_rows: list[dict[str, Any]] = []
    all_cards_done = bool(linked) and not missing_explicit
    receipts_valid_and_fresh = bool(linked) and not diff_unavailable
    all_cross_model_distinct = bool(linked)
    any_same_model_self_audit = False

    total_receipts = 0
    valid_receipts = 0
    invalid_receipts = 0
    drifted_receipts = 0
    mutated_receipts = 0
    forged_or_mutated_from_base = 0
    total_verify_duration_s = 0.0
    total_retry_loops = 0
    remediation: list[str] = []

    if diff_unavailable:
        remediation.append(diff_error or "Resolve PR diff cleanly (ensure `fetch-depth: 0` on checkout).")
    if missing_explicit:
        all_cards_done = False
        receipts_valid_and_fresh = False
        remediation.append(f"Linked card ID(s) not found: {', '.join(missing_explicit)}.")
    if not linked and not missing_explicit:
        remediation.append("Link an EOS card ID (e.g. `S1-01`) in the PR title, body, or branch name.")

    if holdout_modified_paths:
        remediation.append(
            "Holdout scenario path(s) are read-only for coding workers: "
            + ", ".join(f"`{p}`" for p in holdout_modified_paths[:10])
        )
    if constitutional_violations:
        remediation.append(
            "Constitutional immutable path(s) cannot be modified by autonomous agents (even via owns_paths): "
            + ", ".join(f"`{p}`" for p in constitutional_violations[:10])
        )
    if tier_locked_violations:
        remediation.append(
            f"Above-tier locked path(s) modified under `{raw_actor_tier}` authority: "
            + ", ".join(f"`{item['path']}` ({item['path_tier']})" for item in tier_locked_violations[:10])
        )
    if protected_outside_owns:
        remediation.append(
            "Protected path(s) modified outside card `owns_paths`: "
            + ", ".join(f"`{p}`" for p in blast_radius["protected_escapes"][:10])
        )
    if non_protected_creep:
        remediation.append(
            "Add unowned modified path(s) to card `owns_paths` or revert out-of-scope edits: "
            + ", ".join(f"`{p}`" for p in blast_radius["unowned_non_protected"][:10])
        )

    cm_pairs: list[dict[str, Any]] = []
    epics_seen: list[str] = []
    private_epic_names: set[str] = set()
    persona_violations: list[dict[str, Any]] = []
    acceptance_tampered_cards: list[str] = []
    # Code paths in resolved_diff not covered by any coding-capable linked card's owns_paths
    coder_owned_patterns: list[str] = []
    for _ep_c, _c_c in linked:
        _c_agents = [
            a for a in (_c_c.opt("completed_by"), _c_c.opt("agent"), *epic_mod.agent_ids_in_history(_c_c)) if a
        ]
        _c_persona = str(_c_c.opt("persona") or "").strip()
        _c_persona_obj = cns_security._lookup_exact_persona(_c_persona, cfg) if _c_persona else None
        _has_ro = any(
            (cns_security.resolve_agent_persona(a, cfg) or {}).get("can_edit_code", True) is False
            for a in _c_agents
        ) or (
            bool(_c_persona)
            and (_c_persona_obj is None or _c_persona_obj.get("can_edit_code", True) is False)
        )
        if not _has_ro:
            _c_owns = cns_board.normalize_owned_paths(_c_c.lst("owns_paths"))
            if _c_persona_obj is not None and "allowed_write_paths" in _c_persona_obj:
                _c_awp = list(_c_persona_obj.get("allowed_write_paths") or ())
                _c_owns = [p for p in _c_owns if cns_security._matches_any_allowed_write_path(p, _c_awp)]
            coder_owned_patterns.extend(_c_owns)
    diff_non_meta_paths = [
        p
        for p in resolved_diff
        if not _matches_any_pattern(p, linked_meta_allowed, case_insensitive=case_insensitive)
        and not _matches_any_pattern(p, coder_owned_patterns, case_insensitive=case_insensitive)
    ]

    def _is_card_meta_only_path(rel_p: str) -> bool:
        norm = cns_board.normalize_owned_path(rel_p)
        return (
            "/_cns/" in f"/{norm}"
            or norm.startswith("_cns/")
            or norm.startswith(".cns-local/")
            or "/_eos/" in f"/{norm}"
            or norm.startswith("_eos/")
            or norm.startswith(".eos-local/")
        )

    for ep, card in linked:
        is_ep_priv = _is_epic_private(eff_root, ep)
        is_priv = is_ep_priv or _is_card_or_epic_private(eff_root, ep, card)
        if is_ep_priv:
            private_epic_names.add(ep.name)
        ep_label = "[REDACTED PRIVATE EPIC]" if is_ep_priv else ep.name
        if ep_label not in epics_seen:
            epics_seen.append(ep_label)

        raw_title = "[REDACTED PRIVATE CARD]" if is_priv else sanitize_public_text(card.title, repo_root=eff_root)
        clean_title = " ".join(raw_title.splitlines()).strip()

        # Card dependencies & checklist completeness
        try:
            ep_cards, _ = epic_mod.load_cards(ep)
        except Exception:
            ep_cards = {}
        open_deps = [
            dep for dep in card.deps
            if dep in ep_cards and not getattr(ep_cards[dep], "error", None)
            and ep_cards[dep].status not in ("done", "moved")
        ]
        acc_text = epic_mod.section_text(card.body, "Acceptance") or ""
        rem_text = epic_mod.section_text(card.body, "Remaining") or ""
        unchecked_acc = len(_UNCHECKED_BOX_RE.findall(acc_text))
        unchecked_rem = len(_UNCHECKED_BOX_RE.findall(rem_text))

        try:
            card_raw_text = card.path.read_text(encoding="utf-8")
        except Exception:
            card_raw_text = card.body
        card_acc_sha = compute_acceptance_sha256(card_raw_text, epic_mod=epic_mod)
        card_rel_for_acc = cns_board.normalize_owned_path(ep.display(card.path))
        baseline_acc_sha, acc_baseline_src = _resolve_baseline_acceptance_sha256(
            eff_root,
            card_rel_for_acc,
            ep.name,
            card.id,
            base_ref=base or numstat_base,
            head_ref=eff_head_ref,
            has_git=has_git,
            epic_mod=epic_mod,
        )
        card_acc_tampered = bool(baseline_acc_sha and card_acc_sha != baseline_acc_sha)
        if card_acc_tampered:
            acceptance_tampered_cards.append(card.id)
            receipts_valid_and_fresh = False
            if is_priv:
                remediation.append("Restore original ## Acceptance criteria on redacted private card relative to git base.")
            else:
                remediation.append(
                    f"Restore original `## Acceptance` criteria on `{card.id}` (tampered relative to {acc_baseline_src or 'git base'})."
                )
        card_owns_norm_chk = cns_board.normalize_owned_paths(card.lst("owns_paths"))
        is_dropped = card.status == "dropped"
        dropped_code_hit = is_dropped and any(
            not _is_card_meta_only_path(p)
            and _matches_any_pattern(p, card_owns_norm_chk, case_insensitive=case_insensitive)
            for p in resolved_diff
        )
        other_done_owns = (
            [
                pat
                for _ep2, _c2 in linked
                if _c2 is not card and _c2.status == "done"
                for pat in cns_board.normalize_owned_paths(_c2.lst("owns_paths"))
            ]
            if is_dropped
            else []
        )
        dropped_unowned_code_diff = is_dropped and any(
            not _is_card_meta_only_path(p)
            and not cns_security.is_doc_or_spec_path(p, repo_root=eff_root)
            and not _matches_any_pattern(p, other_done_owns, case_insensitive=case_insensitive)
            for p in resolved_diff
        )
        dropped_non_code_exempt = bool(
            is_dropped and not dropped_code_hit and not dropped_unowned_code_diff and not card_acc_tampered
        )
        card_complete = (
            True
            if dropped_non_code_exempt
            else (
                card.status == "done"
                and not open_deps
                and unchecked_acc == 0
                and unchecked_rem == 0
            )
        )
        if not card_complete:
            all_cards_done = False
            if is_priv:
                remediation.append("Complete redacted private card before merging.")
            else:
                remediation.append(
                    f"Complete `{card.id}` (`status={card.status}`, open_deps={len(open_deps)}, unchecked={unchecked_acc + unchecked_rem}) before merging."
                )

        ev_refs = list(card.lst("evidence"))
        ev_hashes = dict(card.evidence_hashes)
        check_head_match = bool(
            eff_require_head and has_git and (used_git_diff or head is not None or (eff_root / ".git").exists())
        )
        integrity = check_receipt_integrity(
            eff_root,
            ep,
            card,
            base_ref=base,
            head_ref=eff_head_ref,
            diff_paths=resolved_diff,
            strict=bool(strict),
            require_hashes=True,
            require_committed_receipts=False,
            require_head_match=check_head_match,
            strict_head=False,
            check_mirror=False,
            case_insensitive=case_insensitive,
            trusted_receipt_shas=trusted_receipt_shas,
            is_private=is_priv,
            is_epic_private=is_ep_priv,
            epic_mod=epic_mod,
        )
        card_receipts = list(integrity["receipts"])
        card_receipt_refs = list(integrity["receipt_refs"])
        missing_evidence_refs = list(integrity["missing_evidence"])
        card_head_drifted = bool(integrity["head_drifted"])
        card_drifted_files = list(integrity["drifted_files"])
        mutated_in_pr = bool(integrity["mutated_in_pr"])
        mutated_from_base = bool(integrity["receipt_or_hash_mutated_from_base"])
        forged_receipt_details = list(integrity["forged_or_mutated_receipts"])

        missing_receipt_count = sum(
            1 for mref in missing_evidence_refs if _is_verify_receipt_ref(str(mref))
        )
        total_receipts += len(card_receipts) + missing_receipt_count
        invalid_receipts += missing_receipt_count
        total_verify_duration_s += float(integrity.get("total_verify_duration_s") or 0.0)
        for rec in card_receipts:
            if rec.get("valid"):
                valid_receipts += 1
            else:
                invalid_receipts += 1
            if rec.get("head_drifted"):
                drifted_receipts += 1

        if dropped_non_code_exempt and not missing_evidence_refs and not card_receipts and not mutated_from_base:
            card_receipts_ok = True
        else:
            card_receipts_ok = bool(integrity["ok"])
        if not card_receipts_ok:
            receipts_valid_and_fresh = False
            for rem_msg in integrity.get("remediation") or []:
                remediation.append(rem_msg)

        if mutated_in_pr and not dropped_non_code_exempt:
            mutated_receipts += 1
        if mutated_from_base and not dropped_non_code_exempt:
            forged_or_mutated_from_base += 1

        cm_info = _extract_audit_attribution(
            card,
            epic_mod,
            require_cross_model=eff_require_cm,
            sk_cfg=sk_cfg,
        )
        if not dropped_non_code_exempt:
            if not cm_info["cross_model_distinct"]:
                all_cross_model_distinct = False
            if cm_info["same_model_self_audit"]:
                any_same_model_self_audit = True
        if is_priv:
            safe_cm_info: dict[str, Any] = {
                "writer_agent": "[redacted]" if cm_info.get("writer_agent") else None,
                "writer_model_family": None,
                "auditor_agent": "[redacted]" if cm_info.get("auditor_agent") else None,
                "auditor_model_family": None,
                "cross_model_distinct": cm_info["cross_model_distinct"],
                "same_model_self_audit": cm_info["same_model_self_audit"],
                "skeptic_override": (
                    {"by": "[redacted]", "actor_kind": "[redacted]", "reason": "[redacted]", "at": None}
                    if cm_info.get("skeptic_override")
                    else None
                ),
                "summary": "[redacted]",
            }
        else:
            safe_cm_info = cm_info
        cm_pairs.append({"card_id": card.id, **safe_cm_info})

        total_retry_loops += _count_history_retries(card, epic_mod)

        card_workers: list[str] = []
        for cand_agent in (
            card.opt("completed_by"),
            card.opt("agent"),
            *epic_mod.agent_ids_in_history(card),
        ):
            clean_w = str(cand_agent or "").strip()
            if clean_w and clean_w not in card_workers:
                card_workers.append(clean_w)
        card_persona_msgs: list[str] = []
        card_owns_norm = cns_board.normalize_owned_paths(card.lst("owns_paths"))
        paths_for_persona = list(dict.fromkeys([*card_owns_norm, *diff_non_meta_paths]))
        card_persona_val = card.opt("persona")
        workers_to_check = list(card_workers) if card_workers else ([""] if card_persona_val else [])
        for w_agent in workers_to_check:
            p_chk = cns_security.check_persona_claim_permission(
                w_agent,
                paths_for_persona,
                cfg,
                card_persona=card_persona_val,
                repo_root=eff_root,
            )
            if not p_chk["allowed"]:
                card_persona_msgs.append(p_chk["reason"])
                persona_violations.append({
                    "card_id": card.id,
                    "agent": "[redacted]" if is_priv else w_agent,
                    "persona": (p_chk.get("persona") or {}).get("name"),
                    "code_paths": [] if is_priv else list(p_chk.get("code_paths") or []),
                    "reason": "[redacted]" if is_priv else p_chk["reason"],
                })
        if card_persona_msgs:
            remediation.append(
                f"Persona violation on `{card.id}`: read-only persona (`can_edit_code: false`) cannot complete/edit code paths."
            )

        card_rows.append({
            "epic": ep_label,
            "id": card.id,
            "title": clean_title,
            "stage": card.stage,
            "status": card.status,
            "is_private": is_priv,
            "owns_paths": [] if is_priv else cns_board.normalize_owned_paths(card.lst("owns_paths")),
            "open_deps": [] if is_priv else open_deps,
            "unchecked_acceptance": unchecked_acc,
            "unchecked_remaining": unchecked_rem,
            "complete": card_complete,
            "evidence": [] if is_priv else ev_refs,
            "evidence_hashes": {} if is_priv else ev_hashes,
            "missing_evidence": [] if is_priv else missing_evidence_refs,
            "verify_receipts": card_receipts,
            "receipts_valid": card_receipts_ok,
            "head_drifted": card_head_drifted,
            "drifted_files": [] if is_priv else card_drifted_files,
            "receipt_mutated_in_pr": mutated_in_pr,
            "receipt_mutated_from_base": mutated_from_base,
            "forged_or_mutated_receipts": [] if is_priv else forged_receipt_details,
            "persona_violation": bool(card_persona_msgs),
            "persona_violations": [] if is_priv else card_persona_msgs,
            "acceptance_sha256": card_acc_sha,
            "baseline_acceptance_sha256": baseline_acc_sha,
            "acceptance_baseline_source": acc_baseline_src,
            "acceptance_tampered": card_acc_tampered,
            "dropped_non_code_exempt": dropped_non_code_exempt,
            "skeptic_override": safe_cm_info.get("skeptic_override"),
            "cross_model": safe_cm_info,
        })

    if eff_require_cm and not all_cross_model_distinct:
        remediation.append(
            "Provide independent cross-model auditor sign-off (`skeptic_by` / `auditor_model_family` distinct from writer)."
        )

    verdict = evaluate_pr_proof_gate(
        has_linked_cards=has_linked_cards,
        all_cards_done=all_cards_done,
        receipts_valid_and_fresh=receipts_valid_and_fresh,
        protected_outside_owns=protected_outside_owns,
        non_protected_creep=non_protected_creep,
        strict_scope=eff_strict_scope,
        require_cross_model=eff_require_cm,
        cross_model_distinct=all_cross_model_distinct,
    )

    signed_commits = check_pr_signed_commits(
        eff_root,
        base,
        head or "HEAD",
        require_signed_commits=eff_require_signed,
    )
    signed_commits_failed = eff_require_signed and not bool(signed_commits.get("ok"))
    if signed_commits_failed:
        failed_items = signed_commits.get("failed") or []
        bad_revs = ", ".join(f"`{str(item.get('rev') or '?')}`" for item in failed_items[:10])
        if bad_revs:
            remediation.append(
                f"Sign all PR commits with a trusted GPG/SSH key (`require_signed_commits` enabled; failed: {bad_revs})."
            )
        else:
            remediation.append(
                f"Sign all PR commits with a trusted GPG/SSH key ({signed_commits.get('summary') or 'signed commit check failed'})."
            )

    blast_radius_ceiling_reasons: list[str] = []
    if eff_max_changed_files is not None:
        br_total_files = int(blast_radius.get("total_files") or 0)
        if br_total_files > int(eff_max_changed_files):
            msg_cf = f"Changed files count ({br_total_files}) exceeds pr_proof.max_changed_files ({int(eff_max_changed_files)})."
            blast_radius_ceiling_reasons.append(msg_cf)
            remediation.append(msg_cf)
    if eff_max_changed_lines is not None:
        br_total_lines = blast_radius.get("total_lines")
        if br_total_lines is not None and int(br_total_lines) > int(eff_max_changed_lines):
            msg_cl = f"Changed lines count ({int(br_total_lines)}) exceeds pr_proof.max_changed_lines ({int(eff_max_changed_lines)})."
            blast_radius_ceiling_reasons.append(msg_cl)
            remediation.append(msg_cl)
    blast_radius_ceiling_exceeded = bool(blast_radius_ceiling_reasons)

    if base_policy_error:
        remediation.append(base_policy_error)

    tw_base_ref = base or numstat_base
    test_weakening = analyze_test_weakening_diff(
        eff_root,
        base_ref=tw_base_ref,
        head_ref=eff_head_ref if has_git else None,
        diff_patch_text=diff_patch_text,
        diff_paths=resolved_diff,
        strict=eff_strict_test_weakening,
    )
    if test_weakening.get("detected"):
        tw_files_str = ", ".join(f"`{p}`" for p in (test_weakening.get("files") or [])[:5])
        remediation.append(
            f"Test-weakening heuristic flagged {tw_files_str}: restore deleted tests/assertions, remove added skips, or justify changes."
        )
    test_weakening_failed = bool(test_weakening.get("strict_fail"))

    persona_violation_detected = bool(persona_violations)
    constitutional_violation_detected = bool(constitutional_violations)
    tier_locked_violation_detected = bool(tier_locked_violations)
    acceptance_tampered_detected = bool(acceptance_tampered_cards)
    base_policy_error_detected = bool(base_policy_error)
    passed = (
        (verdict in PASSING_VERDICTS)
        and not diff_unavailable
        and not base_policy_error_detected
        and not blast_radius_ceiling_exceeded
        and not signed_commits_failed
        and not persona_violation_detected
        and not constitutional_violation_detected
        and not tier_locked_violation_detected
        and not acceptance_tampered_detected
        and not test_weakening_failed
    )
    if base_policy_error_detected:
        overall_status = "fail_invalid_base_policy"
    elif constitutional_violation_detected:
        overall_status = "fail_constitutional_immutable"
    elif acceptance_tampered_detected:
        overall_status = "fail_acceptance_tampered"
    elif tier_locked_violation_detected:
        overall_status = "fail_tier_locked"
    elif signed_commits_failed:
        overall_status = "fail_unsigned_commits"
    elif persona_violation_detected:
        overall_status = "fail_persona_violation"
    elif blast_radius_ceiling_exceeded:
        overall_status = "fail_blast_radius_ceiling"
    elif test_weakening_failed:
        overall_status = "fail_test_weakening"
    else:
        overall_status = verdict
    unlinked_docs_opt_out = (
        verdict == "fail_no_linked_cards"
        and eff_allow_unlinked
        and not strict
        and not diff_unavailable
        and not base_policy_error_detected
        and not blast_radius_ceiling_exceeded
        and not signed_commits_failed
        and not persona_violation_detected
        and not constitutional_violation_detected
        and not tier_locked_violation_detected
        and not acceptance_tampered_detected
        and not test_weakening_failed
        and not protected_outside_owns
        and _all_docs_only(resolved_diff)
    )
    if (
        diff_unavailable
        or base_policy_error_detected
        or blast_radius_ceiling_exceeded
        or signed_commits_failed
        or persona_violation_detected
        or constitutional_violation_detected
        or tier_locked_violation_detected
        or acceptance_tampered_detected
        or test_weakening_failed
    ):
        exit_code = 1
    elif strict:
        exit_code = 0 if passed else 1
    else:
        exit_code = 0 if (passed or unlinked_docs_opt_out or not strict) else 1

    eff_dict: dict[str, Any] = {
        "total_verify_duration_s": round(total_verify_duration_s, 3),
        "retry_loops": total_retry_loops,
        "usage_included": bool(include_usage),
    }
    if include_usage:
        try:
            u24 = cns_device.summarize_rolling_24h_usage(eff_root)
            eff_dict["usage_24h"] = {
                "claims_24h": int(u24.get("claims_24h") or 0),
                "tokens_24h": int(u24.get("tokens_24h") or 0),
                "cost_usd_24h": round(float(u24.get("cost_usd_24h") or 0.0), 6),
                "events_24h": int(u24.get("events_24h") or 0),
            }
        except Exception:
            eff_dict["usage_24h"] = None

    cm_notice = ""
    if any_same_model_self_audit and not eff_require_cm:
        cm_notice = "Same-Model Self-Audit: writer and auditor share the same model family or no independent auditor was recorded."

    sanitized_remediation: list[str] = []
    for rem_item in dict.fromkeys(remediation):
        clean_rem = sanitize_public_text(rem_item, repo_root=eff_root)
        for priv_ep in private_epic_names:
            if priv_ep:
                clean_rem = clean_rem.replace(priv_ep, "[REDACTED PRIVATE EPIC]")
        sanitized_remediation.append(clean_rem)

    sanitized_weakening_findings: list[str] = []
    for wf_item in base_policy_weakening_findings:
        clean_wf = sanitize_public_text(wf_item, repo_root=eff_root)
        for priv_ep in private_epic_names:
            if priv_ep:
                clean_wf = clean_wf.replace(priv_ep, "[REDACTED PRIVATE EPIC]")
        sanitized_weakening_findings.append(clean_wf)

    out: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "marker": PR_COMMENT_MARKER,
        "verdict": verdict,
        "overall_status": overall_status,
        "passed": passed,
        "exit_code": exit_code,
        "strict": bool(strict),
        "strict_scope": eff_strict_scope,
        "require_scope_within_owns_paths": eff_strict_scope,
        "require_cross_model": eff_require_cm,
        "require_head_match": eff_require_head,
        "allow_unlinked_prs": eff_allow_unlinked,
        "require_signed_commits": eff_require_signed,
        "require_verified": eff_require_verified,
        "require_acceptance_unchanged": eff_require_acceptance_unchanged,
        "strict_test_weakening": eff_strict_test_weakening,
        "max_changed_files": eff_max_changed_files,
        "max_changed_lines": eff_max_changed_lines,
        "blast_radius_ceiling_exceeded": blast_radius_ceiling_exceeded,
        "blast_radius_ceiling_reasons": blast_radius_ceiling_reasons,
        "policy_source": policy_source,
        "approved_base_commit": approved_base_commit,
        "base_config_path": base_config_path,
        "base_policy_weakening_detected": base_policy_weakening_detected,
        "base_policy_weakening_findings": sanitized_weakening_findings,
        "base_policy_error": base_policy_error,
        "effective_policy": {
            "policy_source": policy_source,
            "approved_base_commit": approved_base_commit,
            "base_config_path": base_config_path,
            "require_verified": eff_require_verified,
            "require_acceptance_unchanged": eff_require_acceptance_unchanged,
            "strict_scope": eff_strict_scope,
            "require_scope_within_owns_paths": eff_strict_scope,
            "require_cross_model": eff_require_cm,
            "require_head_match": eff_require_head,
            "allow_unlinked_prs": eff_allow_unlinked,
            "require_signed_commits": eff_require_signed,
            "strict_test_weakening": eff_strict_test_weakening,
            "max_changed_files": eff_max_changed_files,
            "max_changed_lines": eff_max_changed_lines,
        },
        "signed_commits": signed_commits,
        "persona_violation": persona_violation_detected,
        "persona_violations": persona_violations,
        "actor_tier": raw_actor_tier,
        "constitutional_violations": constitutional_violations,
        "tier_locked_violations": tier_locked_violations,
        "acceptance_tampered": acceptance_tampered_detected,
        "acceptance_tampered_cards": acceptance_tampered_cards,
        "epic": epics_seen[0] if len(epics_seen) == 1 else (", ".join(epics_seen) if epics_seen else None),
        "epics": epics_seen,
        "diff_unavailable": diff_unavailable,
        "is_shallow_clone": is_shallow_clone,
        "diff_error": diff_error,
        "cards": card_rows,
        "blast_radius": blast_radius,
        "receipts": {
            "total": total_receipts,
            "valid": valid_receipts,
            "invalid": invalid_receipts,
            "drifted": drifted_receipts,
            "mutated_in_pr": mutated_receipts,
            "forged_or_mutated_from_base": forged_or_mutated_from_base,
        },
        "test_weakening": test_weakening,
        "cross_model": {
            "required": eff_require_cm,
            "distinct": all_cross_model_distinct,
            "same_model_self_audit": any_same_model_self_audit,
            "notice": cm_notice,
            "pairs": cm_pairs,
        },
        "efficiency": eff_dict,
        "remediation": sanitized_remediation,
    }
    out["source_id"] = cns_config.format_source_id(
        eff_root,
        "pr-proof",
        git_sha=head if isinstance(head, str) else None,
    )
    out["merge_confidence"] = compute_merge_confidence(out)
    out["markdown"] = render_proof_packet_markdown(out)
    out["check_run"] = render_proof_packet_check_run(out)
    return out


def compute_proof_readiness_snapshot(repo_root: Path | str) -> dict[str, Any]:
    """Return strictly JSON-primitive PR Proof readiness summary for Dashboard and MCP."""
    epic_mod = _epic_mod()
    root = Path(repo_root).expanduser().resolve()
    cfg = cns_config.load_repo_config(repo_root=root)
    proof_cfg = load_pr_proof_config(cfg, repo_root=root)
    sk_cfg_snap = cns_config.load_skeptic_config(cfg)
    try:
        pol_snap = _orchestrator_mod().effective_policy(root, project_cfg=cfg)
        if isinstance(pol_snap, dict) and isinstance(pol_snap.get("skeptic"), dict):
            sk_cfg_snap = pol_snap["skeptic"]
    except Exception:
        pass
    epics = _discover_epics(root, epic_mod)
    privacy_policy = cns_privacy.load_privacy_policy(root)
    configured_streams = cns_privacy._load_all_configured_streams(root)

    card_items: list[dict[str, Any]] = []
    done_cards = 0
    ready_cards = 0
    blocked_cards = 0
    missing_receipts = 0
    stale_or_invalid = 0
    self_audit_cards = 0
    cross_model_cards = 0

    for ep in epics:
        try:
            cards, _ = epic_mod.load_cards(ep)
        except Exception:
            continue
        is_ep_priv = _is_epic_private(
            root,
            ep,
            policy=privacy_policy,
            configured_streams=configured_streams,
        )
        for cid in sorted(cards.keys()):
            c = cards[cid]
            if getattr(c, "error", None):
                continue
            is_priv = is_ep_priv or _is_card_or_epic_private(
                root,
                ep,
                c,
                policy=privacy_policy,
                configured_streams=configured_streams,
                epic_is_private=is_ep_priv,
            )
            title = "[REDACTED PRIVATE CARD]" if is_priv else " ".join(
                sanitize_public_text(c.title, repo_root=root).splitlines()
            ).strip()

            ev_refs = list(c.lst("evidence"))
            ev_hashes = dict(c.evidence_hashes)
            recs: list[dict[str, Any]] = []
            missing_ev_snap: list[str] = []
            for raw_ev in ev_refs:
                parsed_ref = epic_mod.parse_evidence_ref(raw_ev)
                norm_ref = parsed_ref or raw_ev
                resolved_ev = epic_mod.resolve_evidence_path(ep, norm_ref, repo_root=ep.repo_root or root)
                if resolved_ev is None:
                    looks_like_receipt = "verify-" in str(norm_ref) and str(norm_ref).endswith(".log")
                    if parsed_ref is not None or looks_like_receipt:
                        missing_ev_snap.append(str(norm_ref))
                    continue
                rec = parse_verify_receipt(
                    resolved_ev,
                    norm_ref,
                    ev_hashes.get(norm_ref),
                    expected_card_id=c.id,
                    expected_epic_name=ep.name,
                    repo_root=root,
                )
                if rec is not None:
                    recs.append(rec)

            has_receipt = bool(recs)
            all_rec_valid = bool(recs) and not missing_ev_snap and all(bool(r["valid"]) for r in recs)
            hash_ok = bool(recs) and not missing_ev_snap and all(bool(r["hash_matches"]) for r in recs)
            owns = cns_board.normalize_owned_paths(c.lst("owns_paths"))
            cm_info = _extract_audit_attribution(
                c,
                epic_mod,
                require_cross_model=bool(proof_cfg["require_cross_model"]),
                sk_cfg=sk_cfg_snap,
            )

            issues: list[str] = []
            if c.status != "done":
                issues.append(f"status={c.status}")
            else:
                done_cards += 1

            if not has_receipt:
                issues.append("missing_verify_receipt")
                missing_receipts += 1
            elif missing_ev_snap:
                issues.append("missing_evidence_file")
                stale_or_invalid += 1
            elif not all_rec_valid:
                issues.append("invalid_or_unhashed_receipt")
                stale_or_invalid += 1

            if not owns:
                issues.append("empty_owns_paths")

            if cm_info["cross_model_distinct"]:
                cross_model_cards += 1
            if cm_info["same_model_self_audit"]:
                self_audit_cards += 1

            proof_ready = (c.status == "done") and all_rec_valid and hash_ok
            if proof_ready:
                ready_cards += 1
            else:
                blocked_cards += 1

            card_items.append({
                "epic": "[REDACTED PRIVATE EPIC]" if is_ep_priv else ep.name,
                "id": c.id,
                "title": title,
                "status": c.status,
                "is_private": is_priv,
                "proof_ready": proof_ready,
                "has_valid_receipt": all_rec_valid,
                "hash_matches": hash_ok,
                "has_owns_paths": bool(owns),
                "cross_model_distinct": bool(cm_info["cross_model_distinct"]),
                "same_model_self_audit": bool(cm_info["same_model_self_audit"]),
                "skeptic_override": (
                    {"by": "[redacted]", "actor_kind": "[redacted]", "reason": "[redacted]", "at": None}
                    if is_priv and cm_info.get("skeptic_override")
                    else cm_info.get("skeptic_override")
                ),
                "issues": issues,
            })

    return {
        "total_cards": len(card_items),
        "done_cards": done_cards,
        "ready_cards": ready_cards,
        "blocked_cards": blocked_cards,
        "missing_receipts": missing_receipts,
        "stale_or_invalid_receipts": stale_or_invalid,
        "cross_model_cards": cross_model_cards,
        "self_audit_cards": self_audit_cards,
        "config": {
            "strict_scope": bool(proof_cfg["strict_scope"]),
            "require_cross_model": bool(proof_cfg["require_cross_model"]),
            "require_head_match": bool(proof_cfg["require_head_match"]),
            "allow_unlinked_prs": bool(proof_cfg["allow_unlinked_prs"]),
            "require_signed_commits": bool(proof_cfg.get("require_signed_commits", False)),
        },
        "cards": card_items,
    }


STALE_RERUN_MAX_COMMANDS = 50
STALE_RERUN_MAX_TIMEOUT_SECONDS = 300
STALE_RERUN_MAX_BUDGET_SECONDS = 1800

_STALE_RERUN_FORBIDDEN_BINS: frozenset[str] = frozenset({
    "sh",
    "bash",
    "zsh",
    "dash",
    "fish",
    "ksh",
    "csh",
    "tcsh",
    "pwsh",
    "powershell",
    "cmd",
    "cmd.exe",
    "curl",
    "wget",
    "env",
    "sudo",
    "su",
    "doas",
    "docker",
    "podman",
    "colima",
    "ssh",
    "scp",
    "rsync",
    "nc",
    "ncat",
    "socat",
    "eval",
    "exec",
    "xargs",
    "rm",
    "mv",
    "cp",
    "chmod",
    "chown",
})

_STALE_RERUN_PYTHON_MODULES: frozenset[str] = frozenset({
    "pytest",
    "unittest",
    "ruff",
    "mypy",
    "flake8",
    "compileall",
})

_STALE_RERUN_ALLOWED_SUBCMDS: dict[str, frozenset[str]] = {
    "npm": frozenset({"test", "run"}),
    "pnpm": frozenset({"test", "run"}),
    "yarn": frozenset({"test"}),
    "cargo": frozenset({"test", "check", "clippy"}),
    "go": frozenset({"test", "vet"}),
    "lake": frozenset({"build", "test"}),
    "ruff": frozenset({"check"}),
}

_STALE_RERUN_DIRECT_BINS: frozenset[str] = frozenset({
    "pytest",
    "mypy",
    "flake8",
    "ruff",
})


def is_stale_rerun_argv_allowlisted(argv: Sequence[str] | None) -> tuple[bool, str]:
    """Fail-closed allowlist for `cns stale --rerun` verification commands.

    Rejects shells, inline `-c`/`-e` execution, network tools, privilege wrappers,
    and arbitrary scripts outside safe local test/check runners.
    """
    if not isinstance(argv, (list, tuple)) or not argv:
        return False, "empty_or_non_list_argv"
    cleaned = [str(a) for a in argv]
    if any(not a or "\x00" in a or "\n" in a or "\r" in a for a in cleaned):
        return False, "invalid_control_characters_in_argv"
    exe_raw = cleaned[0].strip()
    if exe_raw.startswith("-"):
        return False, "flag_shaped_executable"
    exe_base = Path(exe_raw).name.lower()
    if exe_base in _STALE_RERUN_FORBIDDEN_BINS:
        return False, f"forbidden_executable:{exe_base}"

    # Python runner: only allow `-m <safe_module>` or `scripts/check_*.py` (never `-c`, `-`, or arbitrary paths)
    if exe_base in ("python", "python3") or re.fullmatch(r"python3\.\d+", exe_base):
        if len(cleaned) < 2:
            return False, "python_missing_target"
        if any(tok in ("-c", "-e", "-") for tok in cleaned[1:3]):
            return False, "python_inline_code_forbidden"
        if cleaned[1] == "-m":
            if len(cleaned) < 3:
                return False, "python_missing_module"
            mod_name = cleaned[2].strip().lower()
            if mod_name not in _STALE_RERUN_PYTHON_MODULES:
                return False, f"python_module_not_allowlisted:{mod_name}"
            return True, f"allowlisted:python:-m:{mod_name}"
        script_tok = cleaned[1].strip().replace("\\", "/")
        if (
            not script_tok.startswith(("/", "~", "-"))
            and ".." not in Path(script_tok).parts
            and re.fullmatch(r"scripts/check_[a-zA-Z0-9_]+\.py", script_tok)
        ):
            return True, f"allowlisted:python:{script_tok}"
        return False, f"python_script_not_allowlisted:{script_tok}"

    if exe_base in _STALE_RERUN_DIRECT_BINS:
        return True, f"allowlisted:direct:{exe_base}"

    if exe_base in _STALE_RERUN_ALLOWED_SUBCMDS:
        if len(cleaned) < 2:
            return False, f"{exe_base}_missing_subcommand"
        sub = cleaned[1].strip().lower()
        if sub not in _STALE_RERUN_ALLOWED_SUBCMDS[exe_base]:
            return False, f"{exe_base}_subcommand_not_allowlisted:{sub}"
        if exe_base in ("npm", "pnpm") and sub == "run":
            if len(cleaned) < 3 or cleaned[2].strip().lower() not in ("test", "lint", "typecheck", "check", "build"):
                return False, f"{exe_base}_run_script_not_allowlisted"
        return True, f"allowlisted:{exe_base}:{sub}"

    return False, f"executable_not_allowlisted:{exe_base}"


def evaluate_stale_rerun_gate(
    rerun_opted_in: bool,
    is_cli_human_surface: bool,
    card_is_stale: bool,
    repo_and_receipt_trusted: bool,
    argv_allowlisted: bool,
    within_budget_and_timeout: bool,
    command_exited_zero: bool,
    holdout_gate_ok: bool,
) -> dict[str, Any]:
    """Pure 256-state finite decision gate for opt-in `cns stale --rerun` (Lean 4 #76).

    Precedence (fail-closed):
      1. `!rerun_opted_in` -> `noop_rerun_disabled` (`allow_repin=False`)
      2. `!is_cli_human_surface` -> `deny_non_cli_surface` (`allow_repin=False`)
      3. `!card_is_stale` -> `noop_already_fresh` (`allow_repin=False`)
      4. `!repo_and_receipt_trusted` -> `deny_untrusted_or_tampered_receipt` (`allow_repin=False`)
      5. `!argv_allowlisted` -> `deny_disallowed_command` (`allow_repin=False`)
      6. `!within_budget_and_timeout` -> `deny_budget_or_timeout_exceeded` (`allow_repin=False`)
      7. `command_exited_zero and holdout_gate_ok` -> `allow_repin_receipt` (`allow_repin=True`)
      8. else -> `deny_rerun_failed_no_repin` (`allow_repin=False`)
    """
    if not rerun_opted_in:
        return {"decision": "noop_rerun_disabled", "allow_repin": False, "exit_code": 0}
    if not is_cli_human_surface:
        return {"decision": "deny_non_cli_surface", "allow_repin": False, "exit_code": 2}
    if not card_is_stale:
        return {"decision": "noop_already_fresh", "allow_repin": False, "exit_code": 0}
    if not repo_and_receipt_trusted:
        return {"decision": "deny_untrusted_or_tampered_receipt", "allow_repin": False, "exit_code": 2}
    if not argv_allowlisted:
        return {"decision": "deny_disallowed_command", "allow_repin": False, "exit_code": 2}
    if not within_budget_and_timeout:
        return {"decision": "deny_budget_or_timeout_exceeded", "allow_repin": False, "exit_code": 2}
    if command_exited_zero and holdout_gate_ok:
        return {"decision": "allow_repin_receipt", "allow_repin": True, "exit_code": 0}
    return {"decision": "deny_rerun_failed_no_repin", "allow_repin": False, "exit_code": 2}
