"""Opt-in Digest-Bound Spec/Plan-First Gate and Pluggable Pre-Ship QA/Safety/Compliance Gate for EOS.

Pure Python 3.10+ stdlib (+ PyYAML via ``cns_config``) + sibling EOS modules
(``_atomic``, ``cns_config``, ``cns_security``, ``cns_worktree``).
100% offline: ZERO ``urllib``, ``http``, ``socket``, ``ssl``, ``eval``, ``exec``,
or ``shell=True``; zero untrusted script execution from playbooks; and strictly
non-nested locking on ``.eos-local/plan_qa_receipts.lock``.

Key invariants:
- Both ``plan_gate`` and ``qa_gate`` are **100% OFF by default** globally.
- Monotonic selective opt-in: even when disabled at repo level, an individual spec
  (``qa_required``, ``qa_planes``, ``qa_harnesses``, ``qa_methodologies``,
  ``compliance_policies``, ``test_plans``, ``simulation_plans``, ``plan_gate_required``,
  ``spec_checks``, ``coding_standards``) or card tag (``qa-required``,
  ``visual-qa-required``, ``perf-qa-required``, ``safety-qa-required``,
  ``compliance-qa-required``, ``plan-gate-required``) can turn checks ON and add
  requirements. Specs and cards can **ONLY escalate** rigor, never relax repo,
  playbook, or Master Policy requirements.
- Mechanical drift invalidation: edits to linked spec/plan files, playbook files,
  ``git HEAD``, or touched-surface files immediately invalidate affected receipts
  (failing closed with ``EXIT_AWAITING_APPROVAL = 4``) until re-verified or
  honestly overridden by an authorized human with a mandatory reason.
- Exports the exact 256-state finite gate ``evaluate_plan_and_qa_gate(...)`` for
  Lean 4 ``decide`` verification (``PlanAndQaGateMatrix.lean``).
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import fnmatch
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import threading
from typing import Any, Iterator, Mapping, Sequence

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config  # type: ignore[no-redef]

try:
    import cns_secret_patterns
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_secret_patterns  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_secret_patterns = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Canonical Exit Codes & Constants
# ---------------------------------------------------------------------------

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_POLICY_BLOCK = 2
EXIT_AWAITING_HUMAN = 3
EXIT_AWAITING_APPROVAL = 4
EXIT_GOVERNANCE_BLOCKED = 5

SCHEMA_VERSION = 1
RECEIPTS_REL = ".eos-local/plan_qa_receipts.json"
RECEIPTS_LOCK_REL = ".eos-local/plan_qa_receipts.lock"

VALID_CRUCIBLE_MODES: tuple[str, ...] = ("off", "tagged", "all")
_CRUCIBLE_MODE_RANK: dict[str, int] = {"off": 0, "tagged": 1, "all": 2}
DEFAULT_CRUCIBLE_TAGS: tuple[str, ...] = (
    "architecture",
    "security",
    "pricing",
    "milestone",
    "crucible-required",
)

AUTO_QA_PLAYBOOK_PATHS: tuple[str, ...] = (
    "docs/QA_PLAYBOOK.md",
    "cns/QA_PLAYBOOK.md",
    "eos/QA_PLAYBOOK.md",
    "docs/COMPLIANCE_PLAYBOOK.md",
)

AUTO_PLAN_PLAYBOOK_PATHS: tuple[str, ...] = (
    "docs/CODING_STANDARDS.md",
    "docs/QA_PLAYBOOK.md",
    "cns/QA_PLAYBOOK.md",
    "eos/QA_PLAYBOOK.md",
    "docs/COMPLIANCE_PLAYBOOK.md",
)

BUILTIN_QA_METHODOLOGIES: dict[str, dict[str, str]] = {
    "visual_qa": {
        "name": "Visual & Responsive Browser QA",
        "description": "Live browser @2x EN/RTL/Mobile inspection with 0 console, 4xx/5xx, or overflow errors.",
    },
    "e2e_holdout": {
        "name": "Zero-Mock E2E & Holdout Verification",
        "description": "End-to-end integration and holdout verification without fake mocks.",
    },
    "perf_speedup": {
        "name": "Hot-Path Performance & Speedup Verification",
        "description": "Hot-path profiling and speedup verification checking optimization headroom and zero regression.",
    },
    "lean_proof_audit": {
        "name": "Formal Lean 4 Proof Audit",
        "description": "Formal Lean 4 validity check: 0 sorry, 0 extra axioms, anti-vacuity and load-bearing proof checks.",
    },
    "security_verifier": {
        "name": "Cross-Seam & Cold Security Verifier",
        "description": "Cross-seam bug hunt plus cold read-only verifier audit with 0 P0/P1/P2 findings.",
    },
    "safety_eval": {
        "name": "Domain Safety Evaluation",
        "description": "Domain-defined safety testing and failure-boundary verification per org QA playbook.",
    },
    "compliance_eval": {
        "name": "Regulatory & Enterprise Compliance Evaluation",
        "description": "Regulatory compliance checks (GDPR, HIPAA, SEC, SOC2, or org-defined policies).",
    },
    "reuse_and_integration": {
        "name": "Reuse & Integration Touchpoint Audit",
        "description": "Verify new code reuses existing repo utilities/services and updates all integration touchpoints.",
    },
    "docs_sync": {
        "name": "Living Documentation Sync Check",
        "description": "Verify user-facing docs/handbooks/README/CHANGELOG were updated alongside code changes, a follow-on technical_writer card is linked, or an explicit no_user_facing_doc_impact rationale is recorded.",
    },
}

BUILTIN_SPEC_CHECKS: dict[str, dict[str, str]] = {
    "coding_standards": {
        "name": "Repository Coding Standards",
        "description": "Verify spec aligns with repo coding standards, modular boundaries, and architectural rules.",
    },
    "reuse_and_integration": {
        "name": "Spec Reuse & Integration Check",
        "description": "Verify spec checked existing repo modules/APIs to reuse and integrate instead of duplicating.",
    },
    "safety_eval": {
        "name": "Spec Safety Evaluation",
        "description": "Pre-code safety hazard, fail-closed invariant, and abuse-case review.",
    },
    "compliance_eval": {
        "name": "Spec Compliance Evaluation",
        "description": "Pre-code regulatory/enterprise compliance review (GDPR, HIPAA, SEC, SOC2, enterprise).",
    },
    "perf_speedup": {
        "name": "Spec Performance & Complexity Review",
        "description": "Pre-code hot-path latency, algorithmic complexity, and speedup opportunity check.",
    },
    "lean_proof_audit": {
        "name": "Spec Formal Invariant & Lean Readiness",
        "description": "Pre-code formal invariant specification and anti-vacuity theorem readiness review.",
    },
    "security_verifier": {
        "name": "Spec Threat-Model & Security Review",
        "description": "Pre-code threat model, trust boundary, and cross-seam security review.",
    },
}

CARD_TAG_ESCALATIONS: dict[str, dict[str, Any]] = {
    "qa-required": {"qa_active": True},
    "visual-qa-required": {"qa_active": True, "planes": ["visual"], "methodologies": ["visual_qa"]},
    "perf-qa-required": {"qa_active": True, "methodologies": ["perf_speedup"]},
    "safety-qa-required": {"qa_active": True, "methodologies": ["safety_eval"]},
    "compliance-qa-required": {"qa_active": True, "methodologies": ["compliance_eval"]},
    "human-review-required": {"qa_active": True, "planes": ["human_review"]},
    "plan-gate-required": {"plan_active": True},
    "gherkin-ac-required": {"plan_active": True, "require_gherkin_ac": True},
    "docs-required": {"qa_active": True, "methodologies": ["docs_sync"]},
}

PLAN_AND_QA_GATE_DECISIONS: tuple[str, ...] = (
    "allow_gate_inactive",
    "allow_verified",
    "allow_human_override",
    "deny_missing_spec_or_plan",
    "deny_unapproved_or_stale_plan_digest",
    "deny_crucible_required",
    "deny_stale_playbook_digest",
    "deny_stale_or_failing_qa",
    "deny_locked_even_for_human",
)

_HUMAN_ACTOR_KINDS: frozenset[str] = frozenset({"human", "owner", "project_owner", "maintainer"})
_PLAN_APPROVER_NON_HUMAN_KINDS: frozenset[str] = frozenset(
    {"cross_model_verifier", "mandated_agent", "auditor", "skeptic", "verifier"}
)
_SURFACE_SKIP_DIRS: frozenset[str] = frozenset({".git", "__pycache__", ".venv", "node_modules"})
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_GIT_TIMEOUT_SECONDS = 10.0

_INPROC_LOCKS_GUARD = threading.Lock()
_INPROC_LOCKS: dict[str, threading.Lock] = {}


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class PlanGateError(RuntimeError):
    """Base error for EOS digest-bound Plan/Spec and QA gate operations."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "plan_gate_error",
        exit_code: int = EXIT_ERROR,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = int(exit_code)
        self.details: dict[str, Any] = dict(details or {})


class PlanGateValidationError(PlanGateError, ValueError):
    """Raised when inputs, paths, digests, or gate configurations are invalid."""


class PlanGatePermissionError(PlanGateError, PermissionError):
    """Raised when a non-human or governance-locked override is attempted."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "governance_blocked",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code=code, exit_code=EXIT_GOVERNANCE_BLOCKED, details=details)


# ---------------------------------------------------------------------------
# 1. Pure 256-State Finite Deterministic Gate (Lean 4 `decide` Ready #63)
# ---------------------------------------------------------------------------


def evaluate_plan_and_qa_gate(
    gate_active: bool,
    has_spec_and_plan: bool,
    plan_digest_approved: bool,
    crucible_satisfied: bool,
    qa_receipts_fresh_and_pass: bool,
    playbook_digest_matches: bool,
    is_human_override_with_reason: bool,
    not_locked_even_for_human: bool,
) -> str:
    """Evaluate the 256-state (2^8) deterministic Plan + QA gate for Lean 4 ``decide`` (#63).

    Safety invariants across all 256 boolean combinations:
      1. ``gate_active == False`` -> ``allow_gate_inactive``.
      2. When ``gate_active == True`` and all 5 requirements hold
         (``has_spec_and_plan``, ``plan_digest_approved``, ``crucible_satisfied``,
         ``qa_receipts_fresh_and_pass``, ``playbook_digest_matches``) -> ``allow_verified``.
      3. When ``gate_active == True`` and ANY requirement fails:
         - Only ``is_human_override_with_reason and not_locked_even_for_human``
           permits ``allow_human_override``.
         - If ``is_human_override_with_reason`` is True but ``not_locked_even_for_human``
           is False -> ``deny_locked_even_for_human``.
         - Non-human / unreasoned callers ALWAYS receive a ``deny_*`` verdict.
    """
    if not bool(gate_active):
        return "allow_gate_inactive"

    spec_ok = bool(has_spec_and_plan)
    digest_ok = bool(plan_digest_approved)
    crucible_ok = bool(crucible_satisfied)
    qa_ok = bool(qa_receipts_fresh_and_pass)
    playbook_ok = bool(playbook_digest_matches)

    if spec_ok and digest_ok and crucible_ok and qa_ok and playbook_ok:
        return "allow_verified"

    if bool(is_human_override_with_reason):
        if bool(not_locked_even_for_human):
            return "allow_human_override"
        return "deny_locked_even_for_human"

    if not spec_ok:
        return "deny_missing_spec_or_plan"
    if not digest_ok:
        return "deny_unapproved_or_stale_plan_digest"
    if not crucible_ok:
        return "deny_crucible_required"
    if not playbook_ok:
        return "deny_stale_playbook_digest"
    return "deny_stale_or_failing_qa"


# ---------------------------------------------------------------------------
# 2. Path Safety, Locks & Helpers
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


def _resolve_repo_root(repo_root: Path | str) -> Path:
    try:
        cand = Path(repo_root).expanduser()
        if cand.is_symlink():
            raise PlanGateValidationError(
                f"Refusing symlinked repo_root: {repo_root}",
                code="symlink_repo_root",
            )
        resolved = cand.resolve()
    except PlanGateValidationError:
        raise
    except OSError as exc:
        raise PlanGateValidationError(f"Invalid repo_root {repo_root!r}: {exc}", code="invalid_repo_root") from exc
    if not resolved.is_dir():
        raise PlanGateValidationError(f"repo_root is not a directory: {resolved}", code="invalid_repo_root")
    return resolved


def _ensure_no_symlink_components(base: Path, target: Path) -> None:
    rel = target.relative_to(base)
    cur = base
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise PlanGateValidationError(
                f"Refusing symlinked path component: {cur}",
                code="symlink_path_refused",
            )


def _normalize_repo_rel(raw: Any, label: str = "path") -> str:
    if not isinstance(raw, str):
        raise PlanGateValidationError(f"{label} must be a non-empty string", code=f"invalid_{label}")
    clean = raw.strip().replace("\\", "/")
    if not clean or "\x00" in clean:
        raise PlanGateValidationError(f"{label} must be non-empty without NUL bytes", code=f"invalid_{label}")
    if clean.startswith("/") or clean.startswith("~"):
        raise PlanGateValidationError(f"{label} {raw!r} must be repo-relative", code=f"invalid_{label}")
    if re.match(r"^[A-Za-z]:", clean):
        raise PlanGateValidationError(f"{label} {raw!r} must be repo-relative", code=f"invalid_{label}")
    while clean.startswith("./"):
        clean = clean[2:]
    parts = [p for p in clean.split("/") if p and p != "."]
    if not parts or any(p == ".." for p in parts):
        raise PlanGateValidationError(f"{label} {raw!r} contains disallowed traversal", code=f"invalid_{label}")
    return "/".join(parts)


def _resolve_confined_repo_file(repo_root: Path, rel_path: str, *, require_file: bool = True) -> Path | None:
    norm = _normalize_repo_rel(rel_path)
    cand = repo_root
    for part in norm.split("/"):
        cand = cand / part
        if cand.is_symlink():
            raise PlanGateValidationError(
                f"Refusing symlinked path component in {norm!r}",
                code="symlink_path_refused",
            )
    try:
        resolved = cand.resolve()
    except OSError as exc:
        raise PlanGateValidationError(f"Cannot resolve {norm!r}: {exc}", code="invalid_path") from exc
    if not resolved.is_relative_to(repo_root):
        raise PlanGateValidationError(
            f"Path {rel_path!r} escapes repository root",
            code="path_escape_refused",
        )
    if not resolved.exists():
        if require_file:
            return None
        return resolved
    if not resolved.is_file():
        return None
    return resolved


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _normalize_str_list(raw: Any, *, lower: bool = False) -> list[str]:
    if raw is None:
        return []
    items: list[Any]
    if isinstance(raw, str):
        items = [s.strip() for s in raw.split(",")] if "," in raw else [raw.strip()]
    elif isinstance(raw, (list, tuple, set)):
        items = list(raw)
    else:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, str):
            continue
        tok = item.strip()
        if lower:
            tok = tok.lower()
        if tok and tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def _coerce_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("true", "yes", "1", "on"):
            return True
        if low in ("false", "no", "0", "off"):
            return False
    return default


def _load_master_policy_safe(master_policy: Mapping[str, Any] | None = None) -> dict[str, Any]:
    if isinstance(master_policy, Mapping):
        return dict(master_policy)
    if hasattr(cns_config, "load_master_policy"):
        try:
            loaded = cns_config.load_master_policy()
            return dict(loaded) if isinstance(loaded, Mapping) else {}
        except Exception:
            return {}
    return {}


def _load_repo_cfg_safe(repo_root: Path, cfg: Mapping[str, Any] | None = None) -> dict[str, Any]:
    if isinstance(cfg, Mapping):
        return dict(cfg)
    if hasattr(cns_config, "load_repo_config"):
        try:
            loaded = cns_config.load_repo_config(repo_root=repo_root)
            return dict(loaded) if isinstance(loaded, Mapping) else {}
        except Exception:
            return {}
    return {}


def _resolve_plan_local_dir(repo_root: Path) -> Path:
    for cand_name in (".cns-local", ".eos-local"):
        cand = repo_root / cand_name
        if cand.is_symlink():
            raise PlanGateValidationError(f"Refusing symlinked {cand_name} directory", code="symlink_eos_local")
    return cns_config.resolve_repo_state_dir(repo_root, ".cns-local", ".eos-local")


def _receipts_path(repo_root: Path) -> Path:
    return _resolve_plan_local_dir(repo_root) / "plan_qa_receipts.json"


def _receipts_lock_path(repo_root: Path) -> Path:
    return _resolve_plan_local_dir(repo_root) / "plan_qa_receipts.lock"


@contextlib.contextmanager
def _receipts_lock(repo_root: Path) -> Iterator[None]:
    """Acquire dedicated non-nested lock on ``.cns-local/plan_qa_receipts.lock`` (or ``.eos-local/...``)."""
    cns_local = _resolve_plan_local_dir(repo_root)
    cns_local.mkdir(parents=True, exist_ok=True)
    lock_path = _receipts_lock_path(repo_root)
    _ensure_no_symlink_components(repo_root, lock_path)
    inproc = _inproc_lock_for(lock_path)
    with inproc:
        if _fcntl is None:
            yield
            return
        with lock_path.open("a+b") as fh:
            _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
            try:
                yield
            finally:
                _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)


def _read_receipts_unlocked(repo_root: Path) -> dict[str, Any]:
    path = _receipts_path(repo_root)
    if path.is_symlink():
        raise PlanGateValidationError(f"Refusing symlinked receipts file: {path}", code="symlink_receipts")
    if not path.is_file():
        return {"schema_version": SCHEMA_VERSION, "plan_approvals": {}, "qa_receipts": {}}
    _ensure_no_symlink_components(repo_root, path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PlanGateValidationError(f"Corrupt {RECEIPTS_REL}: {exc}", code="corrupt_receipts") from exc
    if not isinstance(raw, dict):
        raise PlanGateValidationError(f"{RECEIPTS_REL} must be a JSON object", code="corrupt_receipts")
    pa = raw.get("plan_approvals")
    qa = raw.get("qa_receipts")
    return {
        "schema_version": int(raw.get("schema_version") or SCHEMA_VERSION),
        "plan_approvals": dict(pa) if isinstance(pa, dict) else {},
        "qa_receipts": dict(qa) if isinstance(qa, dict) else {},
    }


def _write_receipts_unlocked(repo_root: Path, payload: Mapping[str, Any]) -> Path:
    path = _receipts_path(repo_root)
    cns_local = _resolve_plan_local_dir(repo_root)
    cns_local.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise PlanGateValidationError(f"Refusing symlinked receipts file: {path}", code="symlink_receipts")
    _ensure_no_symlink_components(repo_root, path)
    text = json.dumps(dict(payload), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    atomic_write_text(path, text, encoding="utf-8", mode=0o600)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def _card_uid_key(epic_id: str | None, card_id: str | None, spec_paths: Sequence[str] = ()) -> str:
    clean_card = str(card_id or "").strip()
    clean_epic = str(epic_id or "").strip()
    if clean_card:
        if "/" in clean_card:
            return clean_card
        return f"{clean_epic}/{clean_card}" if clean_epic else clean_card
    if spec_paths:
        norm_specs = sorted({_normalize_repo_rel(s, "spec") for s in spec_paths})
        return "spec:" + ",".join(norm_specs)
    raise PlanGateValidationError("Either card_id or spec_paths is required", code="missing_target")


# ---------------------------------------------------------------------------
# 3. Config Loaders (OFF by Default, Monotonic Master-Policy Clamping)
# ---------------------------------------------------------------------------


def load_plan_gate_config(
    repo_root: Path | str | None = None,
    *,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load ``plan_gate:`` config (100% OFF by default) with monotonic master-policy tightening."""
    resolved = _resolve_repo_root(repo_root) if repo_root is not None else None
    raw_cfg = _load_repo_cfg_safe(resolved, cfg) if resolved is not None else dict(cfg or {})
    mp = _load_master_policy_safe(master_policy)

    raw_pg = raw_cfg.get("plan_gate") if isinstance(raw_cfg.get("plan_gate"), Mapping) else {}
    mp_pg = mp.get("plan_gate") if isinstance(mp.get("plan_gate"), Mapping) else {}

    enabled = _coerce_bool(raw_pg.get("enabled"), False) or _coerce_bool(mp_pg.get("enabled"), False)
    require_spec = _coerce_bool(raw_pg.get("require_spec"), True) or _coerce_bool(mp_pg.get("require_spec"), False)
    require_plan_and_test_plan = _coerce_bool(raw_pg.get("require_plan_and_test_plan"), False) or _coerce_bool(
        mp_pg.get("require_plan_and_test_plan"), False
    )

    rc_repo = str(raw_pg.get("require_crucible") or "tagged").strip().lower()
    if rc_repo not in VALID_CRUCIBLE_MODES:
        rc_repo = "tagged"
    rc_mp = str(mp_pg.get("require_crucible") or "off").strip().lower()
    if rc_mp not in VALID_CRUCIBLE_MODES:
        rc_mp = "off"
    require_crucible = rc_repo if _CRUCIBLE_MODE_RANK[rc_repo] >= _CRUCIBLE_MODE_RANK[rc_mp] else rc_mp

    crucible_tags = _normalize_str_list(raw_pg.get("crucible_tags"), lower=True) or list(DEFAULT_CRUCIBLE_TAGS)
    for t in _normalize_str_list(mp_pg.get("crucible_tags"), lower=True):
        if t not in crucible_tags:
            crucible_tags.append(t)

    spec_checks = _normalize_str_list(raw_pg.get("spec_checks"))
    for sc in _normalize_str_list(mp_pg.get("spec_checks")):
        if sc not in spec_checks:
            spec_checks.append(sc)

    compliance_policies = _normalize_str_list(raw_pg.get("compliance_policies"), lower=True)
    for cp in _normalize_str_list(mp_pg.get("compliance_policies"), lower=True):
        if cp not in compliance_policies:
            compliance_policies.append(cp)

    playbook_paths: list[str] = []
    for source in (raw_pg, mp_pg):
        pb1 = source.get("playbook_path")
        if isinstance(pb1, str) and pb1.strip():
            norm_pb1 = _normalize_repo_rel(pb1, "playbook_path")
            if norm_pb1 not in playbook_paths:
                playbook_paths.append(norm_pb1)
        for pb in _normalize_str_list(source.get("playbook_paths")):
            norm_pb = _normalize_repo_rel(pb, "playbook_paths")
            if norm_pb not in playbook_paths:
                playbook_paths.append(norm_pb)

    lock_even_for_human = _coerce_bool(raw_pg.get("lock_even_for_human"), False) or _coerce_bool(
        mp_pg.get("lock_even_for_human"), False
    )
    require_gherkin_ac = _coerce_bool(raw_pg.get("require_gherkin_ac"), False) or _coerce_bool(
        mp_pg.get("require_gherkin_ac"), False
    )

    return {
        "enabled": enabled,
        "require_spec": require_spec,
        "require_plan_and_test_plan": require_plan_and_test_plan,
        "require_crucible": require_crucible,
        "crucible_tags": crucible_tags,
        "spec_checks": spec_checks,
        "compliance_policies": compliance_policies,
        "playbook_paths": playbook_paths,
        "lock_even_for_human": lock_even_for_human,
        "require_gherkin_ac": require_gherkin_ac,
    }


def load_qa_gate_config(
    repo_root: Path | str | None = None,
    *,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load ``qa_gate:`` config (100% OFF by default) with monotonic master-policy tightening."""
    resolved = _resolve_repo_root(repo_root) if repo_root is not None else None
    raw_cfg = _load_repo_cfg_safe(resolved, cfg) if resolved is not None else dict(cfg or {})
    mp = _load_master_policy_safe(master_policy)

    raw_qa = raw_cfg.get("qa_gate") if isinstance(raw_cfg.get("qa_gate"), Mapping) else {}
    mp_qa = mp.get("qa_gate") if isinstance(mp.get("qa_gate"), Mapping) else {}

    enabled = _coerce_bool(raw_qa.get("enabled"), False) or _coerce_bool(mp_qa.get("enabled"), False)

    def _union_list(*values: Any, lower: bool = False) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for val in values:
            for item in _normalize_str_list(val, lower=lower):
                if item not in seen:
                    seen.add(item)
                    out.append(item)
        return out

    planes = _union_list(raw_qa.get("planes"), raw_qa.get("required_planes"), mp_qa.get("planes"), mp_qa.get("required_planes"), lower=True)
    harnesses = _union_list(raw_qa.get("harnesses"), mp_qa.get("harnesses"))
    methodologies = _union_list(raw_qa.get("methodologies"), mp_qa.get("methodologies"))
    compliance_policies = _union_list(raw_qa.get("compliance_policies"), mp_qa.get("compliance_policies"), lower=True)
    test_plans = _union_list(raw_qa.get("test_plans"), mp_qa.get("test_plans"))
    simulation_plans = _union_list(raw_qa.get("simulation_plans"), mp_qa.get("simulation_plans"))

    playbook_paths: list[str] = []
    for source in (raw_qa, mp_qa):
        pb1 = source.get("playbook_path")
        if isinstance(pb1, str) and pb1.strip():
            norm_pb1 = _normalize_repo_rel(pb1, "playbook_path")
            if norm_pb1 not in playbook_paths:
                playbook_paths.append(norm_pb1)
        for pb in _normalize_str_list(source.get("playbook_paths")):
            norm_pb = _normalize_repo_rel(pb, "playbook_paths")
            if norm_pb not in playbook_paths:
                playbook_paths.append(norm_pb)

    surface_rules: list[dict[str, Any]] = []
    for source in (raw_qa, mp_qa):
        raw_rules = source.get("surface_rules")
        if isinstance(raw_rules, list):
            for rule in raw_rules:
                if isinstance(rule, Mapping):
                    surface_rules.append(dict(rule))

    lock_even_for_human = _coerce_bool(raw_qa.get("lock_even_for_human"), False) or _coerce_bool(
        mp_qa.get("lock_even_for_human"), False
    )
    require_human_review = _coerce_bool(raw_qa.get("require_human_review_before_release"), False) or _coerce_bool(
        mp_qa.get("require_human_review_before_release"), False
    )
    strict_human_only = _coerce_bool(raw_qa.get("strict_human_only"), False) or _coerce_bool(
        mp_qa.get("strict_human_only"), False
    )
    allow_mandated_hr = _coerce_bool(raw_qa.get("allow_mandated_agent_human_review"), False)
    if "allow_mandated_agent_human_review" in mp_qa and mp_qa.get("allow_mandated_agent_human_review") is False:
        allow_mandated_hr = False
    if strict_human_only or lock_even_for_human:
        allow_mandated_hr = False

    return {
        "enabled": enabled,
        "planes": planes,
        "harnesses": harnesses,
        "methodologies": methodologies,
        "compliance_policies": compliance_policies,
        "test_plans": test_plans,
        "simulation_plans": simulation_plans,
        "playbook_paths": playbook_paths,
        "surface_rules": surface_rules,
        "lock_even_for_human": lock_even_for_human,
        "require_human_review_before_release": require_human_review,
        "allow_mandated_agent_human_review": allow_mandated_hr,
        "strict_human_only": strict_human_only,
    }


# ---------------------------------------------------------------------------
# 4. Markdown Front-Matter, Playbook & Git Surface Digest Helpers
# ---------------------------------------------------------------------------


_FENCE_OPEN_RE = re.compile(r"^(`{3,}|~{3,})")
_GHERKIN_GIVEN_RE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*|__)?given(?:\*\*|__)?\b", re.IGNORECASE | re.MULTILINE)
_GHERKIN_WHEN_RE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*|__)?when(?:\*\*|__)?\b", re.IGNORECASE | re.MULTILINE)
_GHERKIN_THEN_RE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*|__)?then(?:\*\*|__)?\b", re.IGNORECASE | re.MULTILINE)


def _strip_fenced_code_blocks(text: str) -> str:
    """Remove triple-backtick or triple-tilde fenced code blocks without regex backtracking."""
    out_lines: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in str(text or "").splitlines():
        stripped = line.lstrip(" \t")
        if not in_fence:
            m = _FENCE_OPEN_RE.match(stripped)
            if m:
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                continue
            out_lines.append(line)
        else:
            if stripped.startswith(fence_char * fence_len) and stripped[fence_len:].strip(fence_char + " \t") == "":
                in_fence = False
                fence_char = ""
                fence_len = 0
    return "\n".join(out_lines)


def has_valid_gherkin_ac(text: str) -> dict[str, Any]:
    """Deterministically validate Gherkin ``Given``/``When``/``Then`` acceptance clauses ($0 offline).

    Strips fenced code blocks before checking case-insensitive line-anchored
    ``Given``, ``When``, and ``Then`` clauses so illustrative examples inside code
    fences never satisfy acceptance criteria.
    """
    cleaned = _strip_fenced_code_blocks(text)
    has_given = bool(_GHERKIN_GIVEN_RE.search(cleaned))
    has_when = bool(_GHERKIN_WHEN_RE.search(cleaned))
    has_then = bool(_GHERKIN_THEN_RE.search(cleaned))
    missing: list[str] = []
    if not has_given:
        missing.append("Given")
    if not has_when:
        missing.append("When")
    if not has_then:
        missing.append("Then")
    return {
        "ok": has_given and has_when and has_then,
        "has_given": has_given,
        "has_when": has_when,
        "has_then": has_then,
        "missing": missing,
    }


def _extract_markdown_body_safe(path: Path) -> str:
    if not path.is_file() or path.is_symlink():
        return ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() in ("---", "..."):
                return "\n".join(lines[idx + 1 :])
    return text


def _extract_card_acceptance_text(card_path: Path | None, card_meta: Mapping[str, Any]) -> str:
    body = _extract_markdown_body_safe(card_path) if card_path is not None else ""
    if body:
        lines = body.splitlines()
        in_ac = False
        ac_lines: list[str] = []
        for line in lines:
            if re.match(r"^##\s+Acceptance(?:\s+Criteria)?\s*$", line.strip(), re.IGNORECASE):
                in_ac = True
                continue
            if in_ac and re.match(r"^##\s+\S", line.strip()):
                break
            if in_ac:
                ac_lines.append(line)
        if ac_lines or in_ac:
            return "\n".join(ac_lines).strip()
        return body.strip()
    return str(card_meta.get("acceptance") or "").strip()


def _parse_markdown_front_matter(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink():
        return {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            body = "\n".join(lines[1:idx])
            try:
                loaded = cns_config.yaml_safe_load(body)
                return dict(loaded) if isinstance(loaded, Mapping) else {}
            except Exception:
                return {}
    return {}


def compute_files_digest(repo_root: Path, rel_paths: Sequence[str]) -> str:
    """Compute a deterministic SHA-256 over ``rel_paths`` inside ``repo_root``."""
    entries: list[dict[str, str]] = []
    for raw_rel in sorted({_normalize_repo_rel(p) for p in rel_paths if str(p).strip()}):
        fp = _resolve_confined_repo_file(repo_root, raw_rel, require_file=True)
        if fp is None:
            entries.append({"path": raw_rel, "sha256": "MISSING"})
        else:
            entries.append({"path": raw_rel, "sha256": _sha256_file(fp)})
    canonical = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(canonical)


def detect_playbook_bundle(
    repo_root: Path,
    *,
    configured_paths: Sequence[str] = (),
    auto_candidates: Sequence[str] = AUTO_QA_PLAYBOOK_PATHS,
) -> dict[str, Any]:
    """Detect repo-owned QA/Coding/Compliance playbooks, parse front-matter, and hash them."""
    explicit_set = {_normalize_repo_rel(p, "playbook_path") for p in configured_paths if str(p).strip()}
    candidate_rels: list[str] = sorted(explicit_set)
    for auto_rel in auto_candidates:
        if auto_rel not in explicit_set:
            candidate_rels.append(auto_rel)

    detected_paths: list[str] = []
    missing_explicit: list[str] = []
    merged_fm: dict[str, Any] = {
        "qa_required": False,
        "require_human_review_before_release": False,
        "required_planes": [],
        "harnesses": [],
        "methodologies": [],
        "compliance_policies": [],
        "spec_checks": [],
        "test_plans": [],
        "simulation_plans": [],
        "surface_rules": [],
    }

    def _extend_unique(key: str, raw_val: Any, *, lower: bool = False) -> None:
        bucket = merged_fm[key]
        for tok in _normalize_str_list(raw_val, lower=lower):
            if tok not in bucket:
                bucket.append(tok)

    for rel in candidate_rels:
        fp = _resolve_confined_repo_file(repo_root, rel, require_file=True)
        if fp is None:
            if rel in explicit_set:
                missing_explicit.append(rel)
            continue
        detected_paths.append(rel)
        fm = _parse_markdown_front_matter(fp)
        if fm:
            if _coerce_bool(fm.get("qa_required"), False):
                merged_fm["qa_required"] = True
            if _coerce_bool(fm.get("require_human_review_before_release"), False):
                merged_fm["require_human_review_before_release"] = True
            _extend_unique("required_planes", fm.get("required_planes") or fm.get("qa_planes"), lower=True)
            _extend_unique("harnesses", fm.get("harnesses") or fm.get("qa_harnesses"))
            _extend_unique("methodologies", fm.get("methodologies") or fm.get("qa_methodologies"))
            _extend_unique("compliance_policies", fm.get("compliance_policies"), lower=True)
            _extend_unique("spec_checks", fm.get("spec_checks"))
            if fm.get("coding_standards") is True and "coding_standards" not in merged_fm["spec_checks"]:
                merged_fm["spec_checks"].append("coding_standards")
            _extend_unique("test_plans", fm.get("test_plans"))
            _extend_unique("simulation_plans", fm.get("simulation_plans"))
            if isinstance(fm.get("surface_rules"), list):
                for sr in fm["surface_rules"]:
                    if isinstance(sr, Mapping):
                        merged_fm["surface_rules"].append(dict(sr))

    playbook_sha256 = compute_files_digest(repo_root, detected_paths) if detected_paths else ""
    return {
        "paths": sorted(detected_paths),
        "missing_configured": missing_explicit,
        "sha256": playbook_sha256,
        "front_matter": merged_fm,
    }


def _run_git_readonly(repo_root: Path, args: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
        return int(proc.returncode), proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def _resolve_confined_repo_entry(repo_root: Path, rel_path: str) -> Path | None:
    norm = _normalize_repo_rel(rel_path)
    cand = repo_root
    for part in norm.split("/"):
        cand = cand / part
        if cand.is_symlink():
            raise PlanGateValidationError(
                f"Refusing symlinked path component in {norm!r}",
                code="symlink_path_refused",
            )
    try:
        resolved = cand.resolve()
    except OSError as exc:
        raise PlanGateValidationError(f"Cannot resolve {norm!r}: {exc}", code="invalid_path") from exc
    if not resolved.is_relative_to(repo_root):
        raise PlanGateValidationError(
            f"Path {rel_path!r} escapes repository root",
            code="path_escape_refused",
        )
    if not resolved.exists():
        return None
    return resolved


def _walk_confined_dir_files(repo_root: Path, dir_path: Path) -> list[tuple[str, Path]]:
    collected: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(dir_path, followlinks=False):
        cur = Path(dirpath)
        dirnames[:] = [
            d
            for d in sorted(dirnames)
            if d not in _SURFACE_SKIP_DIRS and not (cur / d).is_symlink()
        ]
        for fn in sorted(filenames):
            fp = cur / fn
            if fp.is_symlink() or not fp.is_file():
                continue
            try:
                res_fp = fp.resolve()
            except OSError:
                continue
            if not res_fp.is_relative_to(repo_root):
                continue
            collected.append((res_fp.relative_to(repo_root).as_posix(), res_fp))
    collected.sort(key=lambda item: item[0])
    return collected


def _glob_matches_rel(rel: str, pattern: str) -> bool:
    if fnmatch.fnmatchcase(rel, pattern):
        return True
    if "**/" in pattern:
        return fnmatch.fnmatchcase(rel, pattern.replace("**/", ""))
    return False


def compute_git_head_and_surface_hash(
    repo_root: Path,
    surface_paths: Sequence[str] = (),
) -> dict[str, str]:
    """Return ``git_head`` and a deterministic ``surface_tree_sha256`` over touched/owned paths."""
    base_root = repo_root.resolve()
    rc, head_oid = _run_git_readonly(base_root, ["rev-parse", "HEAD"])
    git_head = head_oid if rc == 0 and re.fullmatch(r"[0-9a-fA-F]{40,64}", head_oid) else "NO_GIT_HEAD"

    literal_paths: list[str] = []
    glob_patterns: list[str] = []
    for raw_p in surface_paths:
        s = str(raw_p or "").strip().replace("\\", "/")
        if not s:
            continue
        try:
            norm = _normalize_repo_rel(s, "surface_path")
        except PlanGateValidationError:
            continue
        if any(ch in norm for ch in "*?["):
            if norm not in glob_patterns:
                glob_patterns.append(norm)
        else:
            literal_paths.append(norm)

    file_hashes: dict[str, str] = {}
    for rel in sorted(set(literal_paths)):
        entry = _resolve_confined_repo_entry(base_root, rel)
        if entry is None:
            file_hashes[rel] = "MISSING"
        elif entry.is_dir():
            for sub_rel, sub_fp in _walk_confined_dir_files(base_root, entry):
                file_hashes[sub_rel] = _sha256_file(sub_fp)
        elif entry.is_file():
            file_hashes[rel] = _sha256_file(entry)
        else:
            file_hashes[rel] = "MISSING"

    if glob_patterns:
        for sub_rel, sub_fp in _walk_confined_dir_files(base_root, base_root):
            if any(_glob_matches_rel(sub_rel, pat) for pat in glob_patterns):
                file_hashes[sub_rel] = _sha256_file(sub_fp)

    surface_entries: list[dict[str, str]] = [
        {"path": rel, "sha256": file_hashes[rel]}
        for rel in sorted(file_hashes)
    ]
    if not surface_entries:
        # Hash working-tree git status + diff so uncommitted code edits invalidate surface hash
        rc_st, st_out = _run_git_readonly(base_root, ["status", "--porcelain"])
        rc_df, df_out = _run_git_readonly(base_root, ["diff", "HEAD"])
        surface_entries.append(
            {
                "git_head": git_head,
                "status_sha256": _sha256_bytes(st_out.encode("utf-8")) if rc_st == 0 else "NOGIT",
                "diff_sha256": _sha256_bytes(df_out.encode("utf-8")) if rc_df == 0 else "NOGIT",
            }
        )

    surface_payload = {"git_head": git_head, "entries": surface_entries}
    surface_hash = _sha256_bytes(json.dumps(surface_payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return {"git_head": git_head, "surface_tree_sha256": surface_hash}


# ---------------------------------------------------------------------------
# 5. Epic / Card / Spec Discovery Helpers
# ---------------------------------------------------------------------------


def _find_epic_root(repo_root: Path, epic_ref: Path | str | None) -> Path | None:
    if epic_ref is None or not str(epic_ref).strip():
        return None
    raw = Path(epic_ref).expanduser()
    cand = raw if raw.is_absolute() else (repo_root / raw)
    if not cand.exists():
        for base in (repo_root / "specs", repo_root):
            c2 = base / str(epic_ref).strip()
            if c2.exists():
                cand = c2
                break
    if not cand.exists():
        return None
    resolved = cand.resolve()
    if resolved.name in ("_cns", "_eos"):
        resolved = resolved.parent
    if not resolved.is_relative_to(repo_root):
        raise PlanGateValidationError(f"Epic path escapes repo_root: {epic_ref}", code="epic_escape")
    return resolved


def _load_card_meta_safe(
    repo_root: Path,
    *,
    epic_ref: Path | str | None = None,
    card_id: str | None = None,
) -> tuple[str | None, dict[str, Any], Path | None]:
    epic_dir = _find_epic_root(repo_root, epic_ref)
    if epic_dir is None and card_id:
        # Discover single epic matching card_id if unambiguous
        matches: list[Path] = []
        for meta_glob in ("_cns/work", "_eos/work"):
            for work_dir in sorted(repo_root.rglob(meta_glob)):
                if work_dir.is_symlink():
                    continue
                cand = work_dir / f"{card_id}.md"
                if cand.is_file() and not cand.is_symlink() and work_dir.parent.parent not in matches:
                    matches.append(work_dir.parent.parent)
        if len(matches) == 1:
            epic_dir = matches[0]

    epic_id = epic_dir.name if epic_dir is not None else (str(epic_ref).strip() if epic_ref else None)
    if epic_dir is None or not card_id:
        return epic_id, {}, epic_dir

    card_path = cns_config.resolve_epic_meta_dir(epic_dir) / "work" / f"{card_id}.md"
    if card_path.is_symlink():
        raise PlanGateValidationError(f"Refusing symlinked card file: {card_path}", code="symlink_card")
    if not card_path.is_file():
        return epic_id, {}, epic_dir
    return epic_id, _parse_markdown_front_matter(card_path), epic_dir


def _collect_linked_specs_and_plans(
    repo_root: Path,
    *,
    card_meta: Mapping[str, Any],
    epic_dir: Path | None,
    spec_paths: Sequence[str] = (),
    plan_paths: Sequence[str] = (),
    require_plan_and_test_plan: bool = False,
) -> dict[str, Any]:
    specs: list[str] = []
    seen_specs: set[str] = set()
    for raw_s in [*_normalize_str_list(card_meta.get("spec")), *list(spec_paths or ())]:
        norm = _normalize_repo_rel(raw_s, "spec")
        if norm not in seen_specs:
            seen_specs.add(norm)
            specs.append(norm)

    resolved_specs: list[str] = []
    missing_specs: list[str] = []
    spec_front_matters: list[dict[str, Any]] = []
    for sp in specs:
        fp = _resolve_confined_repo_file(repo_root, sp, require_file=True)
        if fp is None:
            missing_specs.append(sp)
        else:
            resolved_specs.append(sp)
            fm = _parse_markdown_front_matter(fp)
            if fm:
                spec_front_matters.append(fm)

    # Locate optional PLAN.md and TEST_PLAN.md
    plan_candidates: list[str] = []
    for p in _normalize_str_list(plan_paths):
        plan_candidates.append(_normalize_repo_rel(p, "plan_path"))

    found_plan_files: list[str] = []
    has_plan_md = False
    has_test_plan_md = False
    search_dirs: list[Path] = []
    if epic_dir is not None:
        search_dirs.extend([epic_dir, cns_config.resolve_epic_meta_dir(epic_dir)])
    search_dirs.append(repo_root)

    for p_rel in plan_candidates:
        fp = _resolve_confined_repo_file(repo_root, p_rel, require_file=True)
        if fp is not None:
            found_plan_files.append(p_rel)
            if fp.name.upper() == "PLAN.MD":
                has_plan_md = True
            elif fp.name.upper() == "TEST_PLAN.MD":
                has_test_plan_md = True

    if not has_plan_md:
        for base in search_dirs:
            cand = base / "PLAN.md"
            if cand.is_file() and not cand.is_symlink() and cand.resolve().is_relative_to(repo_root):
                rel = cand.resolve().relative_to(repo_root).as_posix()
                if rel not in found_plan_files:
                    found_plan_files.append(rel)
                has_plan_md = True
                break

    if not has_test_plan_md:
        for base in search_dirs:
            cand = base / "TEST_PLAN.md"
            if cand.is_file() and not cand.is_symlink() and cand.resolve().is_relative_to(repo_root):
                rel = cand.resolve().relative_to(repo_root).as_posix()
                if rel not in found_plan_files:
                    found_plan_files.append(rel)
                has_test_plan_md = True
                break

    missing_plan_files: list[str] = []
    if require_plan_and_test_plan:
        if not has_plan_md:
            missing_plan_files.append("PLAN.md")
        if not has_test_plan_md:
            missing_plan_files.append("TEST_PLAN.md")

    all_bound_files = sorted(set([*resolved_specs, *found_plan_files]))
    spec_sha256 = compute_files_digest(repo_root, resolved_specs) if resolved_specs else ""
    combined_digest = compute_files_digest(repo_root, all_bound_files) if all_bound_files else ""

    return {
        "spec_paths": specs,
        "resolved_specs": resolved_specs,
        "missing_specs": missing_specs,
        "spec_front_matters": spec_front_matters,
        "plan_files": sorted(set(found_plan_files)),
        "missing_plan_files": missing_plan_files,
        "all_bound_files": all_bound_files,
        "spec_sha256": spec_sha256,
        "digest": combined_digest,
    }


def _match_surface_rules(
    rules: Sequence[Mapping[str, Any]],
    touched_paths: Sequence[str],
) -> dict[str, list[str]]:
    added: dict[str, list[str]] = {
        "planes": [],
        "harnesses": [],
        "methodologies": [],
        "compliance_policies": [],
        "test_plans": [],
        "simulation_plans": [],
        "spec_checks": [],
    }
    if not rules or not touched_paths:
        return added
    norm_paths = [str(p).strip().replace("\\", "/") for p in touched_paths if str(p).strip()]
    for rule in rules:
        globs = _normalize_str_list(rule.get("globs") or rule.get("paths") or rule.get("patterns"))
        if not globs:
            continue
        matched = any(fnmatch.fnmatch(p, g) for p in norm_paths for g in globs)
        if not matched:
            continue
        for dst_key, src_keys, lower in (
            ("planes", ("planes", "required_planes", "qa_planes"), True),
            ("harnesses", ("harnesses", "qa_harnesses"), False),
            ("methodologies", ("methodologies", "qa_methodologies"), False),
            ("compliance_policies", ("compliance_policies",), True),
            ("test_plans", ("test_plans",), False),
            ("simulation_plans", ("simulation_plans",), False),
            ("spec_checks", ("spec_checks",), False),
        ):
            for sk in src_keys:
                for tok in _normalize_str_list(rule.get(sk), lower=lower):
                    if tok not in added[dst_key]:
                        added[dst_key].append(tok)
    return added


# ---------------------------------------------------------------------------
# 6. Plan-First & Spec Evaluation Gate (Part A + Symmetric Front-End)
# ---------------------------------------------------------------------------


def _normalize_spec_check_id(raw: str) -> str:
    clean = str(raw or "").strip()
    if not clean or not _SAFE_TOKEN_RE.fullmatch(clean):
        raise PlanGateValidationError(f"Invalid check identifier {raw!r}", code="invalid_check_id")
    return clean


def _resolve_plan_requirements(
    repo_root: Path,
    *,
    plan_cfg: Mapping[str, Any],
    card_meta: Mapping[str, Any],
    linked: Mapping[str, Any],
    playbook: Mapping[str, Any],
) -> dict[str, Any]:
    tags = set(_normalize_str_list(card_meta.get("tags"), lower=True))
    touched = _normalize_str_list(card_meta.get("owns_paths")) + list(linked["spec_paths"])
    pb_fm = playbook["front_matter"]

    active = bool(plan_cfg["enabled"])
    require_spec = bool(plan_cfg["require_spec"])
    require_plan_and_test_plan = bool(plan_cfg["require_plan_and_test_plan"])
    require_crucible = str(plan_cfg["require_crucible"])
    crucible_tags = set(plan_cfg["crucible_tags"])
    required_spec_checks: list[str] = list(plan_cfg["spec_checks"])
    required_compliance: list[str] = list(plan_cfg["compliance_policies"])
    require_gherkin_ac = bool(plan_cfg.get("require_gherkin_ac", False))
    relaxation_blocked: list[str] = []

    if require_gherkin_ac:
        active = True

    if "plan-gate-required" in tags:
        active = True
    if "gherkin-ac-required" in tags:
        active = True
        require_gherkin_ac = True

    card_ac_format = str(card_meta.get("ac_format") or "").strip().lower()
    if card_ac_format == "gherkin":
        active = True
        require_gherkin_ac = True
    elif card_ac_format and require_gherkin_ac:
        relaxation_blocked.append(
            f"card.ac_format={card_ac_format!r} ignored (cannot relax require_gherkin_ac)"
        )

    for fm in linked["spec_front_matters"]:
        if fm.get("plan_gate_required") is False and active:
            relaxation_blocked.append("spec.plan_gate_required=false ignored (monotonic escalation only)")
        elif fm.get("plan_gate_required") is True:
            active = True

        if fm.get("require_gherkin_ac") is True:
            active = True
            require_gherkin_ac = True
        elif fm.get("require_gherkin_ac") is False and require_gherkin_ac:
            relaxation_blocked.append("spec.require_gherkin_ac=false ignored (monotonic escalation only)")

        if fm.get("require_plan_and_test_plan") is True:
            require_plan_and_test_plan = True
        elif fm.get("require_plan_and_test_plan") is False and require_plan_and_test_plan:
            relaxation_blocked.append("spec.require_plan_and_test_plan=false ignored")

        spec_rc = str(fm.get("require_crucible") or "").strip().lower()
        if spec_rc in VALID_CRUCIBLE_MODES:
            if _CRUCIBLE_MODE_RANK[spec_rc] > _CRUCIBLE_MODE_RANK[require_crucible]:
                require_crucible = spec_rc
            elif _CRUCIBLE_MODE_RANK[spec_rc] < _CRUCIBLE_MODE_RANK[require_crucible]:
                relaxation_blocked.append(f"spec.require_crucible={spec_rc} ignored (cannot relax {require_crucible})")

        spec_checks_fm = _normalize_str_list(fm.get("spec_checks"))
        if fm.get("coding_standards") is True and "coding_standards" not in spec_checks_fm:
            spec_checks_fm.append("coding_standards")
        elif isinstance(fm.get("coding_standards"), list):
            for c in _normalize_str_list(fm.get("coding_standards")):
                if c not in spec_checks_fm:
                    spec_checks_fm.append(c)

        if spec_checks_fm:
            active = True
            for sc in spec_checks_fm:
                if sc not in required_spec_checks:
                    required_spec_checks.append(sc)

        for cp in _normalize_str_list(fm.get("compliance_policies"), lower=True):
            if cp not in required_compliance:
                required_compliance.append(cp)

    # Playbook front-matter & surface rules can add spec_checks
    for sc in pb_fm.get("spec_checks") or ():
        if sc not in required_spec_checks:
            required_spec_checks.append(sc)
    pb_surface = _match_surface_rules(pb_fm.get("surface_rules") or (), touched)
    for sc in pb_surface["spec_checks"]:
        if sc not in required_spec_checks:
            required_spec_checks.append(sc)

    # Check if crucible is required for this item
    spec_tags: set[str] = set()
    for fm in linked["spec_front_matters"]:
        spec_tags.update(_normalize_str_list(fm.get("tags"), lower=True))
        if fm.get("crucible_required") is True:
            spec_tags.add("crucible-required")
    all_tags = tags | spec_tags
    crucible_needed = False
    if active:
        if require_crucible == "all":
            crucible_needed = True
        elif require_crucible == "tagged" and bool(all_tags & crucible_tags):
            crucible_needed = True

    # Build canonical spec-stage required checks (only enforced when plan_gate active)
    effective_spec_checks: list[str] = list(required_spec_checks)
    if active:
        for cp in required_compliance:
            cid = f"compliance:{cp}"
            if cid not in effective_spec_checks:
                effective_spec_checks.append(cid)

    return {
        "gate_active": active,
        "require_spec": require_spec,
        "require_plan_and_test_plan": require_plan_and_test_plan,
        "require_crucible": require_crucible,
        "crucible_needed": crucible_needed,
        "required_spec_checks": effective_spec_checks,
        "compliance_policies": required_compliance,
        "require_gherkin_ac": require_gherkin_ac,
        "relaxation_blocked": relaxation_blocked,
    }


def record_plan_check_receipt(
    repo_root: Path | str,
    *,
    epic_id: str | None = None,
    card_id: str | None = None,
    spec_paths: Sequence[str] = (),
    plan_paths: Sequence[str] = (),
    check_id: str,
    passed: bool,
    actor: str,
    actor_kind: str = "human",
    harness_id: str = "",
    notes: str = "",
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a spec-stage evaluation check receipt bound to ``spec_sha256`` + ``playbook_sha256``."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_check = _normalize_spec_check_id(check_id)
    clean_actor = str(actor or "").strip()
    if not clean_actor:
        raise PlanGateValidationError("actor must be non-empty", code="invalid_actor")

    plan_cfg = load_plan_gate_config(resolved_root, cfg=cfg, master_policy=master_policy)
    eff_epic, card_meta, epic_dir = _load_card_meta_safe(resolved_root, epic_ref=epic_id, card_id=card_id)
    linked = _collect_linked_specs_and_plans(
        resolved_root,
        card_meta=card_meta,
        epic_dir=epic_dir,
        spec_paths=spec_paths,
        plan_paths=plan_paths,
        require_plan_and_test_plan=plan_cfg["require_plan_and_test_plan"],
    )
    if not linked["resolved_specs"]:
        raise PlanGateValidationError("Cannot record spec check receipt without an existing spec file", code="missing_spec")

    playbook = detect_playbook_bundle(
        resolved_root,
        configured_paths=plan_cfg["playbook_paths"],
        auto_candidates=AUTO_PLAN_PLAYBOOK_PATHS,
    )
    uid = _card_uid_key(eff_epic, card_id, linked["spec_paths"])

    entry = {
        "check_id": clean_check,
        "passed": bool(passed),
        "actor": clean_actor,
        "actor_kind": str(actor_kind or "human").strip().lower(),
        "harness_id": str(harness_id or "").strip(),
        "notes": str(notes or "").strip()[:512],
        "spec_sha256": linked["spec_sha256"],
        "digest": linked["digest"],
        "playbook_sha256": playbook["sha256"],
        "recorded_at": _utc_iso(),
    }

    with _receipts_lock(resolved_root):
        data = _read_receipts_unlocked(resolved_root)
        pa = data["plan_approvals"].setdefault(
            uid,
            {
                "card_id": card_id,
                "epic_id": eff_epic,
                "spec_paths": linked["resolved_specs"],
                "spec_checks_passed": {},
            },
        )
        checks_map = pa.setdefault("spec_checks_passed", {})
        checks_map[clean_check] = entry
        _write_receipts_unlocked(resolved_root, data)

    return {
        "ok": True,
        "uid": uid,
        "check_id": clean_check,
        "passed": bool(passed),
        "spec_sha256": linked["spec_sha256"],
        "playbook_sha256": playbook["sha256"],
        "receipt": entry,
    }


def approve_plan_gate(
    repo_root: Path | str,
    *,
    epic_id: str | None = None,
    card_id: str | None = None,
    spec_paths: Sequence[str] = (),
    plan_paths: Sequence[str] = (),
    actor: str,
    actor_kind: str = "human",
    approver_model_family: str = "",
    writer_model_family: str = "",
    crucible_verdict: str | None = None,
    override: bool = False,
    override_reason: str = "",
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a digest-bound spec/plan approval (or human override) in ``.eos-local/plan_qa_receipts.json``."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_actor = str(actor or "").strip()
    if not clean_actor:
        raise PlanGateValidationError("actor must be non-empty", code="invalid_actor")
    clean_kind = str(actor_kind or "").strip().lower()
    is_human = clean_kind in _HUMAN_ACTOR_KINDS

    plan_cfg = load_plan_gate_config(resolved_root, cfg=cfg, master_policy=master_policy)

    if override:
        if not is_human:
            raise PlanGatePermissionError(
                f"Only a human owner may override plan_gate (got actor_kind={actor_kind!r})",
                code="non_human_override_denied",
            )
        if not str(override_reason or "").strip():
            raise PlanGateValidationError(
                "Human override requires a non-empty --override-reason",
                code="missing_override_reason",
            )
        if plan_cfg["lock_even_for_human"]:
            raise PlanGatePermissionError(
                "plan_gate.lock_even_for_human is true; override is locked by governance policy",
                code="locked_even_for_human",
            )

    if not is_human:
        if clean_kind not in _PLAN_APPROVER_NON_HUMAN_KINDS:
            raise PlanGatePermissionError(
                f"Plain agent or unsupported actor_kind={actor_kind!r} cannot approve plan_gate; "
                "must be human or an authorized cross-model verifier/mandated_agent/auditor/skeptic",
                code="agent_plan_approval_denied",
            )
        wf = str(writer_model_family or "").strip().lower()
        af = str(approver_model_family or "").strip().lower()
        if not wf or not af:
            raise PlanGatePermissionError(
                "Cross-model plan approval requires non-empty approver_model_family and writer_model_family",
                code="missing_model_family",
            )
        if wf == af:
            raise PlanGatePermissionError(
                f"Cross-model plan approval requires a different model family from writer ({wf!r})",
                code="same_model_family_denied",
            )

    eff_epic, card_meta, epic_dir = _load_card_meta_safe(resolved_root, epic_ref=epic_id, card_id=card_id)
    linked = _collect_linked_specs_and_plans(
        resolved_root,
        card_meta=card_meta,
        epic_dir=epic_dir,
        spec_paths=spec_paths,
        plan_paths=plan_paths,
        require_plan_and_test_plan=plan_cfg["require_plan_and_test_plan"],
    )
    if not override:
        if plan_cfg["require_spec"] and not linked["resolved_specs"]:
            raise PlanGateValidationError(
                "Cannot approve plan_gate: no linked spec file exists on disk",
                code="missing_spec",
            )
        if linked["missing_specs"]:
            raise PlanGateValidationError(
                f"Linked spec file(s) missing: {', '.join(linked['missing_specs'])}",
                code="missing_spec",
            )
        if linked["missing_plan_files"]:
            raise PlanGateValidationError(
                f"Required plan file(s) missing: {', '.join(linked['missing_plan_files'])}",
                code="missing_plan_file",
            )

    playbook = detect_playbook_bundle(
        resolved_root,
        configured_paths=plan_cfg["playbook_paths"],
        auto_candidates=AUTO_PLAN_PLAYBOOK_PATHS,
    )
    if playbook["missing_configured"]:
        raise PlanGateValidationError(
            f"Configured playbook(s) missing: {', '.join(playbook['missing_configured'])}",
            code="missing_playbook",
        )

    clean_crucible: str | None = None
    if crucible_verdict is not None and str(crucible_verdict).strip():
        cv = str(crucible_verdict).strip().lower()
        if cv not in ("pass", "fail"):
            raise PlanGateValidationError(f"crucible_verdict must be 'pass' or 'fail' (got {crucible_verdict!r})")
        clean_crucible = cv

    uid = _card_uid_key(eff_epic, card_id, linked["spec_paths"] or spec_paths)
    now_iso = _utc_iso()

    with _receipts_lock(resolved_root):
        data = _read_receipts_unlocked(resolved_root)
        prev = data["plan_approvals"].get(uid) if isinstance(data["plan_approvals"].get(uid), dict) else {}
        prev_checks = prev.get("spec_checks_passed") if isinstance(prev.get("spec_checks_passed"), dict) else {}

        record: dict[str, Any] = {
            "card_id": card_id,
            "epic_id": eff_epic,
            "spec_paths": linked["resolved_specs"],
            "plan_files": linked["plan_files"],
            "bound_files": linked["all_bound_files"],
            "spec_sha256": linked["spec_sha256"],
            "approved_digest": linked["digest"],
            "playbook_paths": playbook["paths"],
            "playbook_sha256": playbook["sha256"],
            "actor": clean_actor,
            "actor_kind": clean_kind,
            "approver_model_family": str(approver_model_family or "").strip() or None,
            "writer_model_family": str(writer_model_family or "").strip() or None,
            "crucible_verdict": clean_crucible if clean_crucible is not None else prev.get("crucible_verdict"),
            "spec_checks_passed": dict(prev_checks),
            "override": bool(override),
            "override_reason": str(override_reason or "").strip() if override else "",
            "approved_at": now_iso,
        }
        data["plan_approvals"][uid] = record
        _write_receipts_unlocked(resolved_root, data)

    return {
        "ok": True,
        "uid": uid,
        "approved_digest": linked["digest"],
        "spec_sha256": linked["spec_sha256"],
        "playbook_sha256": playbook["sha256"],
        "crucible_verdict": record["crucible_verdict"],
        "override": bool(override),
        "receipt": record,
    }


def check_plan_gate(
    repo_root: Path | str,
    *,
    epic_id: str | None = None,
    card_id: str | None = None,
    spec_paths: Sequence[str] = (),
    plan_paths: Sequence[str] = (),
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Check digest-bound Spec/Plan-First gate status and return canonical exit code ``0``/``4``/``5``."""
    resolved_root = _resolve_repo_root(repo_root)
    plan_cfg = load_plan_gate_config(resolved_root, cfg=cfg, master_policy=master_policy)
    eff_epic, card_meta, epic_dir = _load_card_meta_safe(resolved_root, epic_ref=epic_id, card_id=card_id)
    linked = _collect_linked_specs_and_plans(
        resolved_root,
        card_meta=card_meta,
        epic_dir=epic_dir,
        spec_paths=spec_paths,
        plan_paths=plan_paths,
        require_plan_and_test_plan=plan_cfg["require_plan_and_test_plan"],
    )
    playbook = detect_playbook_bundle(
        resolved_root,
        configured_paths=plan_cfg["playbook_paths"],
        auto_candidates=AUTO_PLAN_PLAYBOOK_PATHS,
    )
    reqs = _resolve_plan_requirements(
        resolved_root,
        plan_cfg=plan_cfg,
        card_meta=card_meta,
        linked=linked,
        playbook=playbook,
    )
    uid = _card_uid_key(eff_epic, card_id, linked["spec_paths"] or spec_paths)

    with _receipts_lock(resolved_root):
        data = _read_receipts_unlocked(resolved_root)
    receipt = data["plan_approvals"].get(uid) if isinstance(data["plan_approvals"].get(uid), dict) else None

    if not reqs["gate_active"]:
        decision = evaluate_plan_and_qa_gate(
            gate_active=False,
            has_spec_and_plan=True,
            plan_digest_approved=True,
            crucible_satisfied=True,
            qa_receipts_fresh_and_pass=True,
            playbook_digest_matches=True,
            is_human_override_with_reason=False,
            not_locked_even_for_human=not plan_cfg["lock_even_for_human"],
        )
        return {
            "ok": True,
            "gate": "plan_gate",
            "gate_active": False,
            "uid": uid,
            "decision": decision,
            "exit_code": EXIT_OK,
            "digest": linked["digest"],
            "spec_sha256": linked["spec_sha256"],
            "playbook_sha256": playbook["sha256"],
            "playbook_paths": playbook["paths"],
            "required_spec_checks": [],
            "missing_or_stale_checks": [],
            "require_gherkin_ac": False,
            "gherkin_ac_ok": True,
            "missing_gherkin_clauses": [],
            "relaxation_blocked": reqs["relaxation_blocked"],
        }

    # Evaluate requirements when gate_active is True
    has_spec_ok = (not reqs["require_spec"] or (bool(linked["resolved_specs"]) and not linked["missing_specs"])) and (
        not reqs["require_plan_and_test_plan"] or not linked["missing_plan_files"]
    )
    playbook_ok = (not playbook["missing_configured"]) and (
        receipt is not None and str(receipt.get("playbook_sha256") or "") == playbook["sha256"]
    )
    digest_matches = (
        receipt is not None
        and bool(linked["digest"])
        and str(receipt.get("approved_digest") or "") == linked["digest"]
        and str(receipt.get("spec_sha256") or "") == linked["spec_sha256"]
    )

    # Check required spec_checks / compliance_policies bound to spec_sha256 + playbook_sha256
    missing_or_stale_checks: list[dict[str, Any]] = []
    checks_map = (
        receipt.get("spec_checks_passed")
        if receipt and isinstance(receipt.get("spec_checks_passed"), Mapping)
        else {}
    )
    for req_check in reqs["required_spec_checks"]:
        bare = req_check.split(":", 1)[1] if ":" in req_check else req_check
        rec = checks_map.get(req_check) or checks_map.get(bare)
        if not isinstance(rec, Mapping):
            missing_or_stale_checks.append({"check_id": req_check, "status": "MISSING"})
        elif not bool(rec.get("passed")):
            missing_or_stale_checks.append({"check_id": req_check, "status": "FAILED"})
        elif str(rec.get("spec_sha256") or "") != linked["spec_sha256"]:
            missing_or_stale_checks.append({"check_id": req_check, "status": "STALE_SPEC"})
        elif str(rec.get("playbook_sha256") or "") != playbook["sha256"]:
            missing_or_stale_checks.append({"check_id": req_check, "status": "STALE_PLAYBOOK"})

    gherkin_ac_ok = True
    missing_gherkin_clauses: list[str] = []
    if reqs.get("require_gherkin_ac"):
        card_path = (
            (cns_config.resolve_epic_meta_dir(epic_dir) / "work" / f"{card_id}.md")
            if (epic_dir is not None and card_id)
            else None
        )
        card_ac_text = _extract_card_acceptance_text(card_path, card_meta)
        card_gherkin = has_valid_gherkin_ac(card_ac_text) if card_ac_text else None
        spec_gherkin_results = [
            has_valid_gherkin_ac(_extract_markdown_body_safe(resolved_root / sp))
            for sp in linked["resolved_specs"]
        ]
        if (card_gherkin and card_gherkin["ok"]) or any(sr["ok"] for sr in spec_gherkin_results):
            gherkin_ac_ok = True
            missing_gherkin_clauses = []
        else:
            gherkin_ac_ok = False
            if card_gherkin is not None:
                missing_gherkin_clauses = list(card_gherkin["missing"])
            elif spec_gherkin_results:
                best = min(spec_gherkin_results, key=lambda r: len(r["missing"]))
                missing_gherkin_clauses = list(best["missing"])
            else:
                missing_gherkin_clauses = ["Given", "When", "Then"]
            missing_or_stale_checks.append(
                {
                    "check_id": "gherkin_ac",
                    "status": "FAILED",
                    "auto_evaluated": True,
                    "missing": missing_gherkin_clauses,
                }
            )

    plan_digest_approved = digest_matches and (len(missing_or_stale_checks) == 0)

    crucible_satisfied = (not reqs["crucible_needed"]) or (
        receipt is not None and str(receipt.get("crucible_verdict") or "").lower() == "pass"
    )

    is_human_ov = bool(
        receipt is not None
        and receipt.get("override") is True
        and str(receipt.get("actor_kind") or "").lower() in _HUMAN_ACTOR_KINDS
        and bool(str(receipt.get("override_reason") or "").strip())
        and str(receipt.get("approved_digest") or "") == linked["digest"]
        and str(receipt.get("playbook_sha256") or "") == playbook["sha256"]
    )
    not_locked = not bool(plan_cfg["lock_even_for_human"])

    decision = evaluate_plan_and_qa_gate(
        gate_active=True,
        has_spec_and_plan=has_spec_ok,
        plan_digest_approved=plan_digest_approved,
        crucible_satisfied=crucible_satisfied,
        qa_receipts_fresh_and_pass=True,
        playbook_digest_matches=playbook_ok,
        is_human_override_with_reason=is_human_ov,
        not_locked_even_for_human=not_locked,
    )

    ok = decision in ("allow_gate_inactive", "allow_verified", "allow_human_override")
    if ok:
        exit_code = EXIT_OK
    elif decision == "deny_locked_even_for_human":
        exit_code = EXIT_GOVERNANCE_BLOCKED
    else:
        exit_code = EXIT_AWAITING_APPROVAL

    return {
        "ok": ok,
        "gate": "plan_gate",
        "gate_active": True,
        "uid": uid,
        "decision": decision,
        "exit_code": exit_code,
        "has_spec_and_plan": has_spec_ok,
        "plan_digest_approved": plan_digest_approved,
        "digest_matches": digest_matches,
        "crucible_needed": reqs["crucible_needed"],
        "crucible_satisfied": crucible_satisfied,
        "playbook_digest_matches": playbook_ok,
        "digest": linked["digest"],
        "spec_sha256": linked["spec_sha256"],
        "playbook_sha256": playbook["sha256"],
        "playbook_paths": playbook["paths"],
        "missing_specs": linked["missing_specs"],
        "missing_plan_files": linked["missing_plan_files"],
        "missing_playbooks": playbook["missing_configured"],
        "required_spec_checks": reqs["required_spec_checks"],
        "missing_or_stale_checks": missing_or_stale_checks,
        "require_gherkin_ac": bool(reqs.get("require_gherkin_ac")),
        "gherkin_ac_ok": gherkin_ac_ok,
        "missing_gherkin_clauses": missing_gherkin_clauses,
        "relaxation_blocked": reqs["relaxation_blocked"],
        "receipt": receipt,
    }


# ---------------------------------------------------------------------------
# 7. Pluggable Pre-Ship QA / Safety / Compliance Gate (Part B)
# ---------------------------------------------------------------------------


def _canonical_qa_check_id(category: str, name: str) -> str:
    clean_name = str(name or "").strip()
    if not clean_name or not _SAFE_TOKEN_RE.fullmatch(clean_name):
        raise PlanGateValidationError(f"Invalid QA check token {name!r}", code="invalid_check_id")
    if ":" in clean_name:
        return clean_name
    return f"{category}:{clean_name}"


def _resolve_qa_requirements(
    repo_root: Path,
    *,
    qa_cfg: Mapping[str, Any],
    card_meta: Mapping[str, Any],
    linked: Mapping[str, Any],
    playbook: Mapping[str, Any],
) -> dict[str, Any]:
    tags = set(_normalize_str_list(card_meta.get("tags"), lower=True))
    touched = _normalize_str_list(card_meta.get("owns_paths")) + list(linked["spec_paths"])
    pb_fm = playbook["front_matter"]

    active = bool(qa_cfg["enabled"])
    planes: list[str] = list(qa_cfg["planes"])
    harnesses: list[str] = list(qa_cfg["harnesses"])
    methodologies: list[str] = list(qa_cfg["methodologies"])
    compliance_policies: list[str] = list(qa_cfg["compliance_policies"])
    test_plans: list[str] = list(qa_cfg["test_plans"])
    simulation_plans: list[str] = list(qa_cfg["simulation_plans"])
    relaxation_blocked: list[str] = []

    def _add_unique(dst: list[str], vals: Sequence[str]) -> None:
        for v in vals:
            if v not in dst:
                dst.append(v)

    if qa_cfg.get("require_human_review_before_release"):
        active = True
        _add_unique(planes, ["human_review"])

    # Playbook front-matter (global + surface rules)
    if pb_fm.get("qa_required") is True or pb_fm.get("require_human_review_before_release") is True:
        active = True
    if pb_fm.get("require_human_review_before_release") is True:
        _add_unique(planes, ["human_review"])
    _add_unique(planes, pb_fm.get("required_planes") or ())
    _add_unique(harnesses, pb_fm.get("harnesses") or ())
    _add_unique(methodologies, pb_fm.get("methodologies") or ())
    _add_unique(compliance_policies, pb_fm.get("compliance_policies") or ())
    _add_unique(test_plans, pb_fm.get("test_plans") or ())
    _add_unique(simulation_plans, pb_fm.get("simulation_plans") or ())

    for sr in (
        _match_surface_rules(qa_cfg["surface_rules"], touched),
        _match_surface_rules(pb_fm.get("surface_rules") or (), touched),
    ):
        _add_unique(planes, sr["planes"])
        _add_unique(harnesses, sr["harnesses"])
        _add_unique(methodologies, sr["methodologies"])
        _add_unique(compliance_policies, sr["compliance_policies"])
        _add_unique(test_plans, sr["test_plans"])
        _add_unique(simulation_plans, sr["simulation_plans"])

    # Card tag selective opt-in (monotonic escalation only)
    for tag in sorted(tags):
        esc = CARD_TAG_ESCALATIONS.get(tag)
        if esc:
            if esc.get("qa_active"):
                active = True
            _add_unique(planes, esc.get("planes") or ())
            _add_unique(methodologies, esc.get("methodologies") or ())

    # Spec front-matter selective opt-in (monotonic escalation only)
    for fm in linked["spec_front_matters"]:
        if (
            fm.get("qa_required") is False
            or fm.get("skip_qa") is True
            or fm.get("relax_qa") is True
            or (fm.get("human_review_required") is False and "human_review" in planes)
        ):
            relaxation_blocked.append("spec QA relaxation attribute ignored (monotonic escalation only)")
        if fm.get("qa_required") is True:
            active = True
        if fm.get("human_review_required") is True:
            active = True
            _add_unique(planes, ["human_review"])
        for key, dst, lower in (
            ("qa_planes", planes, True),
            ("qa_harnesses", harnesses, False),
            ("qa_methodologies", methodologies, False),
            ("compliance_policies", compliance_policies, True),
            ("test_plans", test_plans, False),
            ("simulation_plans", simulation_plans, False),
        ):
            vals = _normalize_str_list(fm.get(key), lower=lower)
            if vals:
                active = True
                _add_unique(dst, vals)

    # Also if surface rules or playbook directly added planes/harnesses/etc. when global qa_gate.enabled is True:
    # Note: if global qa_gate.enabled is False, spec/card opt-in (or surface rules matching touched files) activates QA.
    if (
        _match_surface_rules(qa_cfg["surface_rules"], touched)["planes"]
        or _match_surface_rules(qa_cfg["surface_rules"], touched)["methodologies"]
        or _match_surface_rules(qa_cfg["surface_rules"], touched)["harnesses"]
        or _match_surface_rules(qa_cfg["surface_rules"], touched)["compliance_policies"]
        or _match_surface_rules(qa_cfg["surface_rules"], touched)["test_plans"]
        or _match_surface_rules(qa_cfg["surface_rules"], touched)["simulation_plans"]
    ):
        active = True

    required_checks: list[dict[str, str]] = []
    seen_checks: set[str] = set()
    if active:
        for cat, items in (
            ("plane", planes),
            ("harness", harnesses),
            ("methodology", methodologies),
            ("compliance", compliance_policies),
            ("test_plan", test_plans),
            ("simulation_plan", simulation_plans),
        ):
            for item in items:
                cid = _canonical_qa_check_id(cat, item)
                if cid not in seen_checks:
                    seen_checks.add(cid)
                    required_checks.append({"check_id": cid, "category": cat, "name": item})

    return {
        "gate_active": active,
        "planes": planes,
        "harnesses": harnesses,
        "methodologies": methodologies,
        "compliance_policies": compliance_policies,
        "test_plans": test_plans,
        "simulation_plans": simulation_plans,
        "required_checks": required_checks,
        "relaxation_blocked": relaxation_blocked,
    }


def record_qa_receipt(
    repo_root: Path | str,
    *,
    epic_id: str | None = None,
    card_id: str | None = None,
    spec_paths: Sequence[str] = (),
    check_id: str,
    passed: bool,
    actor: str,
    actor_kind: str = "human",
    harness_id: str = "",
    notes: str = "",
    override: bool = False,
    override_reason: str = "",
    surface_paths: Sequence[str] | None = None,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a zero-trust QA receipt bound to ``(git_head, surface_tree_sha256, playbook_sha256, harness_id)``."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_check = str(check_id or "").strip()
    if not clean_check or not _SAFE_TOKEN_RE.fullmatch(clean_check):
        raise PlanGateValidationError(f"Invalid check_id {check_id!r}", code="invalid_check_id")
    clean_actor = str(actor or "").strip()
    if not clean_actor:
        raise PlanGateValidationError("actor must be non-empty", code="invalid_actor")
    clean_kind = str(actor_kind or "").strip().lower()
    is_human = clean_kind in _HUMAN_ACTOR_KINDS

    qa_cfg = load_qa_gate_config(resolved_root, cfg=cfg, master_policy=master_policy)
    eff_epic, card_meta, epic_dir = _load_card_meta_safe(resolved_root, epic_ref=epic_id, card_id=card_id)

    mandate_id: str | None = None
    if clean_check in ("human_review", "plane:human_review") and not is_human:
        if clean_kind != "mandated_agent":
            raise PlanGatePermissionError(
                f"The human_review plane requires a human actor or explicitly mandated agent (got actor_kind={actor_kind!r})",
                code="human_review_requires_human",
            )
        if qa_cfg.get("strict_human_only") or qa_cfg.get("lock_even_for_human"):
            raise PlanGatePermissionError(
                "human_review is locked to strict_human_only; mandated_agent delegation denied",
                code="strict_human_only",
            )
        if not qa_cfg.get("allow_mandated_agent_human_review"):
            raise PlanGatePermissionError(
                "qa_gate.allow_mandated_agent_human_review is false; mandated_agent sign-off denied",
                code="mandated_human_review_disabled",
            )
        writers = {
            str(card_meta.get(k) or "").strip().lower()
            for k in ("agent", "completed_by", "writer_agent")
            if str(card_meta.get(k) or "").strip()
        }
        if clean_actor.lower() in writers:
            raise PlanGatePermissionError(
                f"Mandated reviewer {clean_actor!r} cannot self-review a card it authored or held",
                code="self_review_denied",
            )
        try:
            import cns_mandates as _eos_mandates  # noqa: PLC0415
        except ImportError:  # pragma: no cover
            from . import cns_mandates as _eos_mandates  # type: ignore[no-redef]
        mandates_file = cns_config.resolve_runtime_file(resolved_root, "mandates.yaml")
        if not mandates_file.is_file() or mandates_file.is_symlink() or not _eos_mandates.is_governance_configured(resolved_root):
            raise PlanGatePermissionError(
                "Active human-approved cns/mandates.yaml is required for mandated_agent human_review_signoff",
                code="missing_mandates_yaml",
            )
        gov = _eos_mandates.load_effective_governance(resolved_root)
        if gov.get("fail_closed") or gov.get("errors") or gov.get("all_human") or gov.get("shadow_mode"):
            raise PlanGatePermissionError(
                "Mandate governance is not active/enforced for human_review_signoff",
                code="governance_not_enforced",
            )
        ctx = {
            "action": "human_review_signoff",
            "actor": clean_actor,
            "epic": eff_epic or "",
            "card_id": card_id or "",
            "stage": str(card_meta.get("stage") or ""),
            "stream": str(card_meta.get("stream") or ""),
            "autonomous": True,
            "mutating": True,
            "human_approved": False,
            "cosign_present": False,
        }
        m_res = _eos_mandates.evaluate_policy(resolved_root, ctx)
        allow_rules = [
            mr for mr in (m_res.get("matched_rules") or []) if str(mr.get("verdict") or "").lower() == "allow"
        ]
        if (
            m_res.get("gate_decision") != "execute_allowed"
            or m_res.get("blocked")
            or m_res.get("constitutional_wall")
            or not allow_rules
        ):
            raise PlanGatePermissionError(
                f"No active mandates.yaml allow rule grants human_review_signoff to {clean_actor!r}",
                code="no_matching_mandate_rule",
            )
        first_rule = allow_rules[0]
        mandate_id = str(first_rule.get("id") or first_rule.get("rule_id") or first_rule.get("name") or "mandates.yaml")

    if override:
        if not is_human:
            raise PlanGatePermissionError(
                f"Only a human owner may override qa_gate (got actor_kind={actor_kind!r})",
                code="non_human_override_denied",
            )
        if not str(override_reason or "").strip():
            raise PlanGateValidationError(
                "Human QA override requires a non-empty --override-reason",
                code="missing_override_reason",
            )
        if qa_cfg["lock_even_for_human"]:
            raise PlanGatePermissionError(
                "qa_gate.lock_even_for_human is true; override is locked by governance policy",
                code="locked_even_for_human",
            )
    linked = _collect_linked_specs_and_plans(
        resolved_root,
        card_meta=card_meta,
        epic_dir=epic_dir,
        spec_paths=spec_paths,
    )
    playbook = detect_playbook_bundle(
        resolved_root,
        configured_paths=qa_cfg["playbook_paths"],
        auto_candidates=AUTO_QA_PLAYBOOK_PATHS,
    )
    if playbook["missing_configured"]:
        raise PlanGateValidationError(
            f"Configured QA playbook(s) missing: {', '.join(playbook['missing_configured'])}",
            code="missing_playbook",
        )

    eff_surface_paths = (
        list(surface_paths)
        if surface_paths is not None
        else _normalize_str_list(card_meta.get("owns_paths"))
    )
    surface_state = compute_git_head_and_surface_hash(resolved_root, eff_surface_paths)
    uid = _card_uid_key(eff_epic, card_id, linked["spec_paths"] or spec_paths)
    now_iso = _utc_iso()

    receipt_entry: dict[str, Any] = {
        "card_id": card_id,
        "epic_id": eff_epic,
        "check_id": clean_check,
        "passed": bool(passed),
        "git_head": surface_state["git_head"],
        "surface_tree_sha256": surface_state["surface_tree_sha256"],
        "playbook_sha256": playbook["sha256"],
        "harness_id": str(harness_id or "").strip(),
        "actor": clean_actor,
        "actor_kind": clean_kind,
        "notes": str(notes or "").strip()[:512],
        "recorded_at": now_iso,
    }
    if mandate_id is not None:
        receipt_entry["reviewer"] = clean_actor
        receipt_entry["mandate_id"] = mandate_id
    if override:
        # Honest provenance: never forge passed=True on an override
        receipt_entry["override"] = {
            "actor": clean_actor,
            "actor_kind": clean_kind,
            "reason": str(override_reason or "").strip(),
            "git_head": surface_state["git_head"],
            "surface_tree_sha256": surface_state["surface_tree_sha256"],
            "playbook_sha256": playbook["sha256"],
            "recorded_at": now_iso,
        }

    with _receipts_lock(resolved_root):
        data = _read_receipts_unlocked(resolved_root)
        card_bucket = data["qa_receipts"].setdefault(uid, {"checks": {}})
        checks = card_bucket.setdefault("checks", {})
        checks[clean_check] = receipt_entry
        if override:
            card_bucket["override"] = dict(receipt_entry["override"])
        _write_receipts_unlocked(resolved_root, data)

    return {
        "ok": True,
        "uid": uid,
        "check_id": clean_check,
        "passed": bool(passed),
        "git_head": surface_state["git_head"],
        "surface_tree_sha256": surface_state["surface_tree_sha256"],
        "playbook_sha256": playbook["sha256"],
        "override": bool(override),
        "receipt": receipt_entry,
    }


def check_qa_gate(
    repo_root: Path | str,
    *,
    epic_id: str | None = None,
    card_id: str | None = None,
    spec_paths: Sequence[str] = (),
    surface_paths: Sequence[str] | None = None,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate pre-ship ``qa_gate`` requirements and mechanical drift invalidation."""
    resolved_root = _resolve_repo_root(repo_root)
    qa_cfg = load_qa_gate_config(resolved_root, cfg=cfg, master_policy=master_policy)
    eff_epic, card_meta, epic_dir = _load_card_meta_safe(resolved_root, epic_ref=epic_id, card_id=card_id)
    linked = _collect_linked_specs_and_plans(
        resolved_root,
        card_meta=card_meta,
        epic_dir=epic_dir,
        spec_paths=spec_paths,
    )
    playbook = detect_playbook_bundle(
        resolved_root,
        configured_paths=qa_cfg["playbook_paths"],
        auto_candidates=AUTO_QA_PLAYBOOK_PATHS,
    )
    reqs = _resolve_qa_requirements(
        resolved_root,
        qa_cfg=qa_cfg,
        card_meta=card_meta,
        linked=linked,
        playbook=playbook,
    )
    eff_surface_paths = (
        list(surface_paths)
        if surface_paths is not None
        else _normalize_str_list(card_meta.get("owns_paths"))
    )
    surface_state = compute_git_head_and_surface_hash(resolved_root, eff_surface_paths)
    uid = _card_uid_key(eff_epic, card_id, linked["spec_paths"] or spec_paths)

    if not reqs["gate_active"]:
        decision = evaluate_plan_and_qa_gate(
            gate_active=False,
            has_spec_and_plan=True,
            plan_digest_approved=True,
            crucible_satisfied=True,
            qa_receipts_fresh_and_pass=True,
            playbook_digest_matches=True,
            is_human_override_with_reason=False,
            not_locked_even_for_human=not qa_cfg["lock_even_for_human"],
        )
        return {
            "ok": True,
            "gate": "qa_gate",
            "gate_active": False,
            "uid": uid,
            "decision": decision,
            "exit_code": EXIT_OK,
            "git_head": surface_state["git_head"],
            "surface_tree_sha256": surface_state["surface_tree_sha256"],
            "playbook_sha256": playbook["sha256"],
            "playbook_paths": playbook["paths"],
            "required_checks": [],
            "results": [],
            "failing_or_stale": [],
            "relaxation_blocked": reqs["relaxation_blocked"],
        }

    with _receipts_lock(resolved_root):
        data = _read_receipts_unlocked(resolved_root)
    card_bucket = data["qa_receipts"].get(uid) if isinstance(data["qa_receipts"].get(uid), dict) else {}
    stored_checks = card_bucket.get("checks") if isinstance(card_bucket.get("checks"), dict) else {}

    results: list[dict[str, Any]] = []
    failing_or_stale: list[dict[str, Any]] = []
    playbook_digest_ok = not playbook["missing_configured"]

    for req in reqs["required_checks"]:
        cid = req["check_id"]
        bare = req["name"]
        rec = stored_checks.get(cid)
        if not isinstance(rec, Mapping):
            rec = stored_checks.get(bare)
        if not isinstance(rec, Mapping):
            item = {**req, "status": "MISSING", "passed": False}
            results.append(item)
            failing_or_stale.append(item)
            continue

        stale_reasons: list[str] = []
        if str(rec.get("git_head") or "") != surface_state["git_head"]:
            stale_reasons.append("STALE_HEAD")
        if str(rec.get("surface_tree_sha256") or "") != surface_state["surface_tree_sha256"]:
            stale_reasons.append("STALE_SURFACE")
        if str(rec.get("playbook_sha256") or "") != playbook["sha256"]:
            stale_reasons.append("STALE_PLAYBOOK")
            playbook_digest_ok = False

        if stale_reasons:
            status = stale_reasons[0]
            item = {**req, "status": status, "stale_reasons": stale_reasons, "passed": False, "receipt": dict(rec)}
            results.append(item)
            failing_or_stale.append(item)
        elif not bool(rec.get("passed")):
            item = {**req, "status": "FAILED", "passed": False, "receipt": dict(rec)}
            results.append(item)
            failing_or_stale.append(item)
        else:
            results.append({**req, "status": "PASS", "passed": True, "receipt": dict(rec)})

    qa_fresh_and_pass = len(failing_or_stale) == 0 and not playbook["missing_configured"]

    # Check if an active, fresh human override exists for this card/HEAD/surface/playbook
    ov = card_bucket.get("override") if isinstance(card_bucket.get("override"), Mapping) else None
    is_human_ov = bool(
        ov is not None
        and str(ov.get("actor_kind") or "").lower() in _HUMAN_ACTOR_KINDS
        and bool(str(ov.get("reason") or "").strip())
        and str(ov.get("git_head") or "") == surface_state["git_head"]
        and str(ov.get("surface_tree_sha256") or "") == surface_state["surface_tree_sha256"]
        and str(ov.get("playbook_sha256") or "") == playbook["sha256"]
    )
    not_locked = not bool(qa_cfg["lock_even_for_human"])

    decision = evaluate_plan_and_qa_gate(
        gate_active=True,
        has_spec_and_plan=True,
        plan_digest_approved=True,
        crucible_satisfied=True,
        qa_receipts_fresh_and_pass=qa_fresh_and_pass,
        playbook_digest_matches=playbook_digest_ok,
        is_human_override_with_reason=is_human_ov,
        not_locked_even_for_human=not_locked,
    )

    ok = decision in ("allow_gate_inactive", "allow_verified", "allow_human_override")
    human_review_pending = any(
        item.get("check_id") == "plane:human_review" or item.get("name") == "human_review"
        for item in failing_or_stale
    )
    if ok:
        exit_code = EXIT_OK
    elif decision == "deny_locked_even_for_human":
        exit_code = EXIT_GOVERNANCE_BLOCKED
    elif human_review_pending:
        exit_code = EXIT_AWAITING_HUMAN
    else:
        exit_code = EXIT_AWAITING_APPROVAL

    return {
        "ok": ok,
        "gate": "qa_gate",
        "gate_active": True,
        "uid": uid,
        "decision": decision,
        "exit_code": exit_code,
        "qa_receipts_fresh_and_pass": qa_fresh_and_pass,
        "playbook_digest_matches": playbook_digest_ok,
        "git_head": surface_state["git_head"],
        "surface_tree_sha256": surface_state["surface_tree_sha256"],
        "playbook_sha256": playbook["sha256"],
        "playbook_paths": playbook["paths"],
        "missing_playbooks": playbook["missing_configured"],
        "required_checks": reqs["required_checks"],
        "results": results,
        "failing_or_stale": failing_or_stale,
        "relaxation_blocked": reqs["relaxation_blocked"],
    }


# ---------------------------------------------------------------------------
# 8. Ephemeral Devcontainer QA & Opt-In Deploy-Preview / Rollback Hooks
# ---------------------------------------------------------------------------

_PREVIEW_HOST_PORT_RE = re.compile(r"^(\[[^\]]+\]|[^:]+)(?::(\d+))?$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_BLOCKED_PREVIEW_HOSTS: frozenset[str] = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
        "localhost.localdomain",
        "0.0.0.0",
    }
)


def _redact_text_secrets(text: str) -> str:
    raw = str(text or "")
    if cns_secret_patterns is not None and hasattr(cns_secret_patterns, "redact_secrets"):
        return cns_secret_patterns.redact_secrets(raw)
    return raw


def _validate_and_redact_preview_url(preview_url: str) -> str:
    """Validate preview_url against scheme and SSRF rules without network imports, then redact secrets."""
    if not isinstance(preview_url, str) or not preview_url.strip():
        raise PlanGateValidationError("preview_url must be a non-empty URL string", code="invalid_preview_url")
    raw = preview_url.strip()
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in raw):
        raise PlanGateValidationError("preview_url must not contain whitespace or control characters", code="invalid_preview_url")
    if "://" not in raw:
        raise PlanGateValidationError("preview_url must include scheme (https:// or local http://)", code="invalid_preview_url")

    scheme_raw, rest = raw.split("://", 1)
    scheme = scheme_raw.lower()
    if scheme not in ("https", "http"):
        raise PlanGateValidationError(
            f"Disallowed preview_url scheme {scheme!r}; only https:// or loopback http:// is allowed",
            code="ssrf_blocked",
        )
    if not rest:
        raise PlanGateValidationError("preview_url is missing host", code="invalid_preview_url")

    # Separate authority from path/query/fragment
    split_idx = len(rest)
    for sep in ("/", "?", "#"):
        pos = rest.find(sep)
        if pos != -1 and pos < split_idx:
            split_idx = pos
    authority = rest[:split_idx]
    tail = rest[split_idx:]

    if "@" in authority:
        raise PlanGateValidationError("preview_url must not embed credentials", code="ssrf_blocked")
    m_host = _PREVIEW_HOST_PORT_RE.fullmatch(authority)
    if not m_host:
        raise PlanGateValidationError("Invalid preview_url authority", code="invalid_preview_url")
    host = m_host.group(1).strip()
    port_s = m_host.group(2)
    if port_s is not None:
        port_n = int(port_s)
        if port_n < 1 or port_n > 65535:
            raise PlanGateValidationError("Invalid preview_url port", code="invalid_preview_url")

    bare_host = host[1:-1] if (host.startswith("[") and host.endswith("]")) else host
    low_host = bare_host.lower().rstrip(".")
    if not low_host:
        raise PlanGateValidationError("preview_url is missing host", code="invalid_preview_url")

    if scheme == "http":
        if low_host not in ("127.0.0.1", "localhost"):
            raise PlanGateValidationError(
                f"Plain http:// preview_url is permitted only for 127.0.0.1 or localhost (got {bare_host!r})",
                code="ssrf_blocked",
            )
    else:
        if low_host in _BLOCKED_PREVIEW_HOSTS:
            raise PlanGateValidationError(f"Blocked preview_url host {bare_host!r}", code="ssrf_blocked")
        try:
            ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address | None = ipaddress.ip_address(bare_host)
        except ValueError:
            ip_obj = None
        if ip_obj is not None and (
            ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
            or (ip_obj.is_private and not ip_obj.is_loopback)
        ):
            raise PlanGateValidationError(
                f"Blocked non-public IP address in preview_url: {bare_host!r}",
                code="ssrf_blocked",
            )

    # Redact query string and fragment before storing
    clean_tail = tail.split("#", 1)[0]
    if "?" in clean_tail:
        clean_tail = clean_tail.split("?", 1)[0] + "?<redacted>"
    sanitized = f"{scheme}://{authority}{clean_tail}"
    return _redact_text_secrets(sanitized)


def _record_harness_qa_receipt(
    resolved_root: Path,
    *,
    epic_id: str | None,
    card_id: str | None,
    check_id: str,
    passed: bool,
    actor: str,
    actor_kind: str,
    harness_id: str,
    notes: str,
    extra_fields: Mapping[str, Any] | None = None,
    surface_paths: Sequence[str] | None = None,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    qa_cfg = load_qa_gate_config(resolved_root, cfg=cfg, master_policy=master_policy)
    eff_epic, card_meta, epic_dir = _load_card_meta_safe(resolved_root, epic_ref=epic_id, card_id=card_id)
    linked = _collect_linked_specs_and_plans(
        resolved_root,
        card_meta=card_meta,
        epic_dir=epic_dir,
        spec_paths=(),
    )
    playbook = detect_playbook_bundle(
        resolved_root,
        configured_paths=qa_cfg["playbook_paths"],
        auto_candidates=AUTO_QA_PLAYBOOK_PATHS,
    )
    if playbook["missing_configured"]:
        raise PlanGateValidationError(
            f"Configured QA playbook(s) missing: {', '.join(playbook['missing_configured'])}",
            code="missing_playbook",
        )

    eff_surface_paths = (
        list(surface_paths)
        if surface_paths is not None
        else _normalize_str_list(card_meta.get("owns_paths"))
    )
    surface_state = compute_git_head_and_surface_hash(resolved_root, eff_surface_paths)
    if card_id or linked["spec_paths"]:
        uid = _card_uid_key(eff_epic, card_id, linked["spec_paths"])
    else:
        uid = f"{eff_epic}/_repo" if eff_epic else "_repo"
    now_iso = _utc_iso()

    receipt_entry: dict[str, Any] = {
        "card_id": card_id,
        "epic_id": eff_epic,
        "check_id": check_id,
        "passed": bool(passed),
        "git_head": surface_state["git_head"],
        "surface_tree_sha256": surface_state["surface_tree_sha256"],
        "playbook_sha256": playbook["sha256"],
        "harness_id": str(harness_id or "").strip(),
        "actor": str(actor or "").strip(),
        "actor_kind": str(actor_kind or "harness").strip().lower(),
        "notes": _redact_text_secrets(str(notes or "").strip())[:512],
        "recorded_at": now_iso,
    }
    if extra_fields:
        for k, v in extra_fields.items():
            if k not in receipt_entry:
                receipt_entry[k] = _redact_text_secrets(v) if isinstance(v, str) else v

    with _receipts_lock(resolved_root):
        data = _read_receipts_unlocked(resolved_root)
        card_bucket = data["qa_receipts"].setdefault(uid, {"checks": {}})
        checks = card_bucket.setdefault("checks", {})
        checks[check_id] = receipt_entry
        _write_receipts_unlocked(resolved_root, data)

    return {
        "ok": True,
        "uid": uid,
        "check_id": check_id,
        "passed": bool(passed),
        "git_head": surface_state["git_head"],
        "surface_tree_sha256": surface_state["surface_tree_sha256"],
        "playbook_sha256": playbook["sha256"],
        "receipt": receipt_entry,
    }


def run_devcontainer_qa_gate(
    repo_root: Path | str,
    *,
    image: str,
    command_argv: Sequence[str] | str,
    ports: Sequence[str] | None = None,
    timeout_seconds: int = 120,
    devcontainer_path: Path | str | None = None,
    repo_trusted: bool = False,
    card_id: str | None = None,
    epic_id: str | None = None,
    actor: str = "devcontainer-qa",
    actor_kind: str = "harness",
    surface_paths: Sequence[str] | None = None,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run ephemeral Devcontainer QA via ``cns_sandbox`` and record ``harness:devcontainer_qa`` on pass."""
    resolved_root = _resolve_repo_root(repo_root)
    try:
        import cns_sandbox  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover
        from . import cns_sandbox  # type: ignore[no-redef]

    qa_res = cns_sandbox.run_devcontainer_qa(
        resolved_root,
        image,
        command_argv,
        timeout_seconds=timeout_seconds,
        ports=ports,
        devcontainer_path=devcontainer_path,
        repo_trusted=repo_trusted,
    )
    gate = qa_res.get("gate")
    if not isinstance(gate, Mapping):
        gate = cns_sandbox.evaluate_devcontainer_qa_gate(
            no_privileged_or_caps=True,
            no_socket_or_host_mounts=True,
            non_root_uid_enforced=True,
            loopback_ports_only=True,
            env_and_secrets_scrubbed=True,
            resource_caps_and_cleanup_valid=True,
            lifecycle_cmds_safe_or_trusted=True,
            runtime_available=bool(qa_res.get("ok")),
        )
    decision = str(qa_res.get("decision") or gate.get("decision") or "deny_runtime_unavailable")

    if not qa_res.get("ok") or not gate.get("allow"):
        exit_code = (
            EXIT_POLICY_BLOCK
            if decision.startswith("deny_") and decision != "deny_runtime_unavailable"
            else EXIT_ERROR
        )
        return {
            "ok": False,
            "exit_code": exit_code,
            "check_id": "harness:devcontainer_qa",
            "decision": decision,
            "reason": str(qa_res.get("reason") or gate.get("reason") or ""),
            "remediation": str(qa_res.get("remediation") or ""),
            "violations": list(qa_res.get("violations") or []),
            "receipt_recorded": False,
            "docker": qa_res.get("docker"),
            "returncode": qa_res.get("returncode", 1),
            "timed_out": bool(qa_res.get("timed_out", False)),
            "stdout": qa_res.get("stdout", ""),
            "stderr": qa_res.get("stderr", ""),
        }

    docker_meta = qa_res.get("docker") if isinstance(qa_res.get("docker"), Mapping) else {}
    provider = str(docker_meta.get("runtime_provider") or "docker")
    rec = _record_harness_qa_receipt(
        resolved_root,
        epic_id=epic_id,
        card_id=card_id,
        check_id="harness:devcontainer_qa",
        passed=True,
        actor=actor,
        actor_kind=actor_kind,
        harness_id="devcontainer_qa",
        notes=f"provider={provider}; container={qa_res.get('container_name', '')}; rc=0",
        extra_fields={
            "runtime_provider": provider,
            "image": image,
            "container_name": qa_res.get("container_name", ""),
        },
        surface_paths=surface_paths,
        cfg=cfg,
        master_policy=master_policy,
    )
    return {
        "ok": True,
        "exit_code": EXIT_OK,
        "check_id": "harness:devcontainer_qa",
        "decision": decision,
        "reason": str(qa_res.get("reason") or gate.get("reason") or ""),
        "remediation": "",
        "violations": [],
        "receipt_recorded": True,
        "uid": rec["uid"],
        "git_head": rec["git_head"],
        "surface_tree_sha256": rec["surface_tree_sha256"],
        "receipt": rec["receipt"],
        "docker": qa_res.get("docker"),
        "returncode": 0,
        "timed_out": False,
        "stdout": qa_res.get("stdout", ""),
        "stderr": qa_res.get("stderr", ""),
    }


def record_deploy_preview_receipt(
    repo_root: Path | str,
    *,
    preview_url: str,
    provider: str = "generic",
    check_passed: bool = True,
    evidence_note: str = "",
    card_id: str | None = None,
    epic_id: str | None = None,
    actor: str = "deploy-preview-hook",
    actor_kind: str = "harness",
    surface_paths: Sequence[str] | None = None,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and record an opt-in ``plane:deploy_preview`` receipt bound to HEAD + surface digest."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_provider = str(provider or "").strip()
    if not clean_provider or not _SAFE_TOKEN_RE.fullmatch(clean_provider):
        raise PlanGateValidationError(f"Invalid provider token {provider!r}", code="invalid_provider")
    safe_url = _validate_and_redact_preview_url(preview_url)
    redacted_note = _redact_text_secrets(str(evidence_note or "").strip())[:512]

    rec = _record_harness_qa_receipt(
        resolved_root,
        epic_id=epic_id,
        card_id=card_id,
        check_id="plane:deploy_preview",
        passed=bool(check_passed),
        actor=actor,
        actor_kind=actor_kind,
        harness_id=f"preview:{clean_provider}",
        notes=redacted_note or f"preview={safe_url}",
        extra_fields={
            "provider": clean_provider,
            "preview_url": safe_url,
            "evidence_note": redacted_note,
        },
        surface_paths=surface_paths,
        cfg=cfg,
        master_policy=master_policy,
    )
    return {**rec, "provider": clean_provider, "preview_url": safe_url}


def record_rollback_receipt(
    repo_root: Path | str,
    *,
    rollback_cmd_sha256: str,
    provider: str = "generic",
    verified: bool = True,
    evidence_note: str = "",
    card_id: str | None = None,
    epic_id: str | None = None,
    actor: str = "rollback-hook",
    actor_kind: str = "harness",
    surface_paths: Sequence[str] | None = None,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Record an opt-in ``plane:rollback_verified`` receipt bound to command SHA-256 + HEAD + surface."""
    resolved_root = _resolve_repo_root(repo_root)
    clean_provider = str(provider or "").strip()
    if not clean_provider or not _SAFE_TOKEN_RE.fullmatch(clean_provider):
        raise PlanGateValidationError(f"Invalid provider token {provider!r}", code="invalid_provider")
    raw_sha = str(rollback_cmd_sha256 or "").strip()
    if not _SHA256_HEX_RE.fullmatch(raw_sha):
        raise PlanGateValidationError(
            "rollback_cmd_sha256 must be a 64-character hex SHA-256 digest",
            code="invalid_rollback_sha256",
        )
    clean_sha = raw_sha.lower()
    redacted_note = _redact_text_secrets(str(evidence_note or "").strip())[:512]

    rec = _record_harness_qa_receipt(
        resolved_root,
        epic_id=epic_id,
        card_id=card_id,
        check_id="plane:rollback_verified",
        passed=bool(verified),
        actor=actor,
        actor_kind=actor_kind,
        harness_id=f"rollback:{clean_provider}",
        notes=redacted_note or f"rollback_cmd_sha256={clean_sha}",
        extra_fields={
            "provider": clean_provider,
            "rollback_cmd_sha256": clean_sha,
            "evidence_note": redacted_note,
        },
        surface_paths=surface_paths,
        cfg=cfg,
        master_policy=master_policy,
    )
    return {**rec, "provider": clean_provider, "rollback_cmd_sha256": clean_sha}


__all__ = [
    "AUTO_PLAN_PLAYBOOK_PATHS",
    "AUTO_QA_PLAYBOOK_PATHS",
    "BUILTIN_QA_METHODOLOGIES",
    "BUILTIN_SPEC_CHECKS",
    "CARD_TAG_ESCALATIONS",
    "DEFAULT_CRUCIBLE_TAGS",
    "EXIT_AWAITING_APPROVAL",
    "EXIT_AWAITING_HUMAN",
    "EXIT_ERROR",
    "EXIT_GOVERNANCE_BLOCKED",
    "EXIT_OK",
    "EXIT_POLICY_BLOCK",
    "PLAN_AND_QA_GATE_DECISIONS",
    "RECEIPTS_REL",
    "VALID_CRUCIBLE_MODES",
    "PlanGateError",
    "PlanGatePermissionError",
    "PlanGateValidationError",
    "approve_plan_gate",
    "check_plan_gate",
    "check_qa_gate",
    "compute_files_digest",
    "compute_git_head_and_surface_hash",
    "detect_playbook_bundle",
    "evaluate_plan_and_qa_gate",
    "has_valid_gherkin_ac",
    "load_plan_gate_config",
    "load_qa_gate_config",
    "record_deploy_preview_receipt",
    "record_plan_check_receipt",
    "record_qa_receipt",
    "record_rollback_receipt",
    "run_devcontainer_qa_gate",
]
