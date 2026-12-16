"""Pure-stdlib Metaswarm Master Orchestrator, Monotonic Policy Engine & Recursive Escalation Tree.

Implements ``EPIC_014_ORC`` using ONLY Python 3.10+ stdlib, PyYAML (via ``cns_config``),
and sibling EOS modules:

1. **Tool-agnostic defaults & kill-switch:**
   - ``multi_user`` mode: ``orchestrator.enabled`` defaults to ``True`` with conservative defaults.
   - ``solo`` mode: ``orchestrator.enabled`` defaults to ``False`` (zero overhead, 1-line opt-in).
   - Explicit ``orchestrator.enabled: false`` acts as an immediate 1-switch kill-switch.

2. **Monotonic Policy Inheritance (``Master -> Parent -> Project``):**
   - Optional user-level Master Policy (``~/.eos/master_policy.yaml``, env override
     ``CNS_MASTER_POLICY_PATH``) merged with optional Parent Policy and repo-level
     Project Policy (``orchestrator:`` in ``cns_repo_config.yaml``).
   - Strict monotonic meet on the authority lattice
     ``escalate_and_wait < decide_and_notify < auto_decide``.
   - Non-delegable Root Human Escapes (``accept-application``, ``decline-application``,
     ``team kick``, ``team leave``, ``trust revoke``, ``trust approve``,
     ``allow-unsandboxed``, ``override-quota``, ``sandbox_shell``, ``sandbox_run``,
     destructive deletes, external spend/deploys) are ALWAYS pinned to
     ``escalate_and_wait`` and bypass all intermediate agents straight to Root Human.

3. **Recursive Hierarchical Tree of Swarms & Metaswarms:**
   - Supports ``leader_type: human | agent`` and ``escalation_target: human | parent_orchestrator``.
   - Parent agent sub-leaders may resolve escalations ONLY within their own effective
     monotonic ceiling (``min_authority(master, parent_project)``); otherwise items bubble up.
   - Enforces ``max_escalation_depth`` (default ``3``) and cycle detection via visited
     ``escalation_chain`` IDs, guaranteeing termination at the Root Human Owner Inbox.

4. **Watchdog Tick, Deterministic Worktree Adjudication & Skeptic QA:**
   - ``orchestrator_status``, ``effective_policy``, ``orchestrator_tick``
   - ``adjudicate_conflict`` (``dependency order -> priority -> diff blast radius -> claim age``,
     escalating semantic ties)
   - ``skeptic_audit`` (fresh evidence, acceptance criteria, closed remaining, recorded test runs)
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shlex
import shutil
import stat
import subprocess
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_sentinel
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_sentinel

try:
    import cns_trust
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_trust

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

try:
    import epic as epic_mod
except ImportError:  # pragma: no cover - package-relative fallback
    from . import epic as epic_mod

try:
    import streams as streams_mod
except ImportError:  # pragma: no cover - package-relative fallback
    from . import streams as streams_mod


AUTHORITY_LEVELS: tuple[str, ...] = (
    "escalate_and_wait",
    "decide_and_notify",
    "auto_decide",
)
AUTHORITY_RANK: dict[str, int] = {
    "escalate_and_wait": 0,
    "decide_and_notify": 1,
    "auto_decide": 2,
}
VALID_ORCHESTRATOR_LEADER_TYPES: tuple[str, ...] = ("human", "agent")
VALID_ORCHESTRATOR_GATE_DECISIONS: tuple[str, ...] = (
    "auto_decide",
    "decide_and_notify",
    "escalate_parent",
    "escalate_root_human",
    "deny_human_only",
    "disabled",
)

# Canonical non-delegable Root Human Escapes (normalized with underscores).
_CANONICAL_HUMAN_ONLY_ESCAPES: frozenset[str] = frozenset(
    {
        "accept_application",
        "decline_application",
        "team_kick",
        "team_leave",
        "trust_revoke",
        "trust_approve",
        "allow_unsandboxed",
        "override_quota",
        "sandbox_shell",
        "sandbox_run",
        "destructive_delete",
        "destructive_deletes",
        "external_spend",
        "external_deploy",
        "external_spend_deploy",
        "external_spend_deploys",
    }
)

DEFAULT_AUTHORITY_MATRIX: dict[str, str] = {
    # Tier 1: auto_decide
    "priority_tiebreak": "auto_decide",
    "stale_claim_reclaim": "auto_decide",
    "worktree_merge_order": "auto_decide",
    "skeptic_spot_check": "auto_decide",
    "resequence_unblocked": "auto_decide",
    "emit_sentinel": "auto_decide",
    # Tier 2: decide_and_notify
    "circuit_breaker_pause": "decide_and_notify",
    "regression_bug_card": "decide_and_notify",
    "draft_decision_amendment": "decide_and_notify",
    "unclaimed_card_watchdog": "decide_and_notify",
    # Tier 3: escalate_and_wait
    "semantic_merge_tie": "escalate_and_wait",
    "scope_change": "escalate_and_wait",
    "locked_lean_stmt": "escalate_and_wait",
    "membership_security": "escalate_and_wait",
    "spend_quota_breach": "escalate_and_wait",
}

DEFAULT_CIRCUIT_BREAKER: dict[str, Any] = {
    "max_consecutive_ci_failures": 3,
    "protected_path_edit_tripwire": True,
    "max_tamper_alerts": 2,
    "stall_timeout_minutes": 60,
    "auto_pause_on_trip": True,
}

VALID_SKEPTIC_SCOPES: tuple[str, ...] = ("delivery_epics", "all", "code_cards")
_SKEPTIC_SCOPE_RANK: dict[str, int] = {
    "code_cards": 0,
    "delivery_epics": 1,
    "all": 2,
}
VALID_SKEPTIC_OVERRIDE_ACTOR_KINDS: tuple[str, ...] = (
    "human",
    "mandated_orchestrator",
    "worker_or_mcp",
)
_SKEPTIC_ESCALATION_TAGS: frozenset[str] = frozenset({
    "milestone",
    "security",
    "skeptic-required",
    "holdout-gated",
})

DEFAULT_SKEPTIC_CONFIG: dict[str, Any] = {
    "enabled": False,
    "auto_on_done": False,
    "scope": "delivery_epics",
    "lock_even_for_human": False,
    "allow_mandated_orchestrator_override": False,
    "require_different_agent": False,
    "require_different_model_family": False,
    "allow_unknown_model_family": False,
    "enforce_cross_model_attestation": True,
    "require_evidence_files": False,
    "preferred_model": "",
    "allowed_writer_models": [],
    "allowed_auditor_models": [],
    "recommended_auditor_model": None,
    "recommended_pairings": dict(cns_config.DEFAULT_RECOMMENDED_PAIRINGS),
    "reopen_on_defect": True,
    "open_bug_on_defect": True,
    "require_acceptance_section": True,
    "require_test_run_record": True,
    "require_fresh_evidence": True,
    "require_consumer_e2e": False,
}

_TEST_SIGNAL_RE = re.compile(
    r"\b(?:pytest|unittest|test(?:s|ed|ing)?|pass(?:ed|ing)?|verified|verify|"
    r"check_cns_invariants|lake\s+build|exit\s+0|cleanly|audit\s+pass)\b",
    re.IGNORECASE,
)
_UNCHECKED_BOX_RE = re.compile(r"^\s*[-*]\s*\[\s\]\s+", re.MULTILINE)
_NON_EMPTY_PLACEHOLDER_RE = re.compile(
    r"^(?:none|n/a|na|tbd|todo|complete|completed|done|_none\._|-|_)\.?$",
    re.IGNORECASE,
)
_SEVERITY_RANK: dict[str, int] = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
_GIT_REF_RE = re.compile(r"\A[A-Za-z0-9._/-]{1,128}\Z")


def _validate_git_ref(branch: Any) -> str | None:
    """Strictly validate a Git branch/ref name to prevent option or shell injection."""
    if not isinstance(branch, str) or not branch:
        return None
    if not _GIT_REF_RE.fullmatch(branch):
        return None
    if (
        branch.startswith("-")
        or branch.startswith("/")
        or branch.endswith("/")
        or branch.endswith(".")
        or branch.endswith(".lock")
        or ".." in branch
        or "//" in branch
        or "@{" in branch
    ):
        return None
    return branch


def _validate_worktree_path(repo_root: Path, worktree: Any) -> Path | None:
    """Validate ``worktree`` via ``cns_worktree.validate_worktree_path()``."""
    if not worktree or not str(worktree).strip():
        return None
    try:
        resolved = cns_worktree.validate_worktree_path(repo_root, str(worktree))
    except cns_worktree.WorktreeError:
        return None
    if not resolved.is_dir():
        return None
    return resolved


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_action_name(action: str) -> str:
    clean = re.sub(r"[\s\-/]+", "_", str(action or "").strip().lower())
    clean = re.sub(r"_+", "_", clean).strip("_")
    if clean.startswith("eos_") and clean[4:] in _CANONICAL_HUMAN_ONLY_ESCAPES:
        return clean[4:]
    return clean


def is_root_human_escape(action: str) -> bool:
    """Return True iff ``action`` is a non-delegable Root Human Escape or Layer 0 Constitutional Wall."""
    norm = _normalize_action_name(action)
    if norm in _CANONICAL_HUMAN_ONLY_ESCAPES:
        return True
    if cns_mandates.is_constitutional_human_only_wall(action):
        return True
    for esc in ("destructive_delete", "external_spend", "external_deploy"):
        if norm.startswith(esc):
            return True
    return False


def _normalize_authority(raw: Any, *, default: str = "escalate_and_wait") -> str:
    val = str(raw or "").strip().lower()
    if val in AUTHORITY_RANK:
        return val
    return default


def min_authority(a: str, b: str) -> str:
    """Monotonic meet on ``escalate_and_wait < decide_and_notify < auto_decide`` (fail-closed)."""
    na = _normalize_authority(a, default="escalate_and_wait")
    nb = _normalize_authority(b, default="escalate_and_wait")
    return na if AUTHORITY_RANK[na] <= AUTHORITY_RANK[nb] else nb


def evaluate_orchestrator_authority_gate(
    master_ceiling: str,
    parent_ceiling: str,
    project_policy: str,
    action_tier: str,
    is_human_only_escape: bool,
    leader_type: str,
    depth_exceeded: bool,
    enabled: bool,
) -> str:
    """Pure finite decision function for the Metaswarm Master Orchestrator authority gate.

    Exported directly by ``scripts/export_cns_tables_to_lean.py`` into
    ``formal/lean/CnsFormal/OrchestratorAuthorityMatrix.lean``.

    Precedence (matching ``route_escalation`` & ``orchestrator_tick``):
      1. ``is_human_only_escape == True`` -> ``"deny_human_only"`` unconditionally
         at every depth, policy, ceiling, and enabled flag (Root Human Escapes are
         non-delegable).
      2. ``enabled == False`` -> ``"disabled"`` (kill-switch / zero-overhead solo default).
      3. ``depth_exceeded == True`` -> ``"escalate_root_human"`` (bounded-depth / cycle
         termination guarantees escalation stops at the Root Human Owner Inbox).
      4. Monotonic ceiling inheritance ``Master -> Parent -> Project -> ActionTier`` via
         ``min_authority``:
         - ``auto_decide`` -> ``"auto_decide"``
         - ``decide_and_notify`` -> ``"decide_and_notify"``
         - ``escalate_and_wait`` -> ``"escalate_parent"`` if ``leader_type == "agent"``
           (agent sub-leader escalates up), else ``"escalate_root_human"``.
    """
    if master_ceiling not in AUTHORITY_LEVELS:
        raise ValueError(f"Invalid master_ceiling: {master_ceiling!r}")
    if parent_ceiling not in AUTHORITY_LEVELS:
        raise ValueError(f"Invalid parent_ceiling: {parent_ceiling!r}")
    if project_policy not in AUTHORITY_LEVELS:
        raise ValueError(f"Invalid project_policy: {project_policy!r}")
    if action_tier not in AUTHORITY_LEVELS:
        raise ValueError(f"Invalid action_tier: {action_tier!r}")
    if leader_type not in VALID_ORCHESTRATOR_LEADER_TYPES:
        raise ValueError(f"Invalid leader_type: {leader_type!r}")

    if is_human_only_escape:
        return "deny_human_only"
    if not enabled:
        return "disabled"
    if depth_exceeded:
        return "escalate_root_human"

    eff_auth = min_authority(
        min_authority(master_ceiling, parent_ceiling),
        min_authority(project_policy, action_tier),
    )
    if eff_auth == "auto_decide":
        return "auto_decide"
    if eff_auth == "decide_and_notify":
        return "decide_and_notify"
    return "escalate_parent" if leader_type == "agent" else "escalate_root_human"


VALID_SKEPTIC_DONE_DECISIONS: tuple[str, ...] = (
    "bypass_disabled",
    "allow_audited_skip",
    "deny_skip_locked_reopen",
    "pass_clean",
    "warn_only",
    "reopen_on_defect",
)

SKEPTIC_DONE_GATE_DECISIONS_V194: tuple[str, ...] = (
    *VALID_SKEPTIC_DONE_DECISIONS,
    "allow_human_override",
    "allow_mandated_orchestrator_override",
    "deny_override_unauthorized",
    "deny_override_missing_reason",
    "deny_override_locked_for_human",
)


def evaluate_skeptic_done_gate(
    auto_on_done: bool,
    upstream_locked: bool,
    skip_requested: bool,
    has_defects: bool,
    reopen_on_defect: bool,
    *,
    actor_kind: str = "human",
    has_override_reason: bool = False,
    lock_even_for_human: bool = False,
    mandated_orch_ok: bool = False,
    override_explicit: bool = False,
) -> str:
    """Finite, formally verified Skeptic QA / 3-tier override / anti-fake-done decision matrix.

    Backward-compatible with the 32-state Lean 4 table when called with only the
    5 positional booleans; when called with ``actor_kind`` / ``has_override_reason``
    / ``lock_even_for_human`` / ``mandated_orch_ok`` / ``override_explicit``, enforces
    the 3-tier pre-mutation override authorization gate (`D-20261210-03`).
    """
    if not auto_on_done:
        return "bypass_disabled"
    if skip_requested:
        norm_actor = str(actor_kind or "").strip().lower()
        if norm_actor not in VALID_SKEPTIC_OVERRIDE_ACTOR_KINDS:
            norm_actor = "worker_or_mcp"
        if norm_actor == "worker_or_mcp":
            return "deny_override_unauthorized"
        if norm_actor == "mandated_orchestrator":
            if bool(lock_even_for_human):
                return "deny_override_locked_for_human"
            if not bool(has_override_reason):
                return "deny_override_missing_reason"
            return "allow_mandated_orchestrator_override" if bool(mandated_orch_ok) else "deny_override_unauthorized"
        # Explicit human actor
        if bool(lock_even_for_human):
            return "deny_override_locked_for_human"
        if bool(has_override_reason):
            return "allow_human_override"
        if bool(override_explicit):
            return "deny_override_missing_reason"
        return "deny_skip_locked_reopen" if upstream_locked else "allow_audited_skip"
    if not has_defects:
        return "pass_clean"
    return "reopen_on_defect" if reopen_on_defect else "warn_only"


MODEL_FAMILIES: tuple[str, ...] = (
    "anthropic_claude",
    "google_gemini",
    "openai",
    "xai_grok",
    "open_weights",
    "unknown",
)

CROSS_MODEL_AUDIT_GATE_VERDICTS: tuple[str, ...] = (
    "bypass_disabled",
    "deny_skip_locked",
    "allow_audited_skip",
    "deny_missing_metadata",
    "deny_attestation_conflict",
    "deny_same_model_family",
    "pass_cross_model",
)
CROSS_MODEL_AUDIT_DECISIONS: tuple[str, ...] = CROSS_MODEL_AUDIT_GATE_VERDICTS


def resolve_model_family(raw_model_or_tool: Any, *, provider: str = "") -> str:
    """Resolve a raw model name, OpenRouter slug, or tool name to a canonical family."""
    try:
        import cns_llm_router
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_llm_router
    return cns_llm_router.resolve_model_family(raw_model_or_tool, provider=provider)


def normalize_model_family(raw_model_or_tool: Any) -> str:
    """Normalize a raw model name, provider/model slug, or single-model CLI tool to a canonical family."""
    return resolve_model_family(raw_model_or_tool)


def _tool_expected_model_family(raw_tool: Any) -> str | None:
    """Return expected canonical family ONLY for single-vendor CLI tools (None for multi-model tools)."""
    clean = str(raw_tool or "").strip().lower()
    if not clean:
        return None
    tokens = [tok for tok in re.split(r"[/:\s._-]+", clean) if tok]
    if not tokens:
        return None
    if "antigravity" in tokens:
        if any(t in ("neon", "hydrogen", "carbon") for t in tokens):
            return "google_gemini"
        return None
    if tokens[0] in ("opencode", "cursor", "windsurf", "cline", "roo", "devin", "openhands", "amp", "goose"):
        return None
    if any(t.startswith("claude") or t.startswith("anthropic") for t in tokens):
        return "anthropic_claude"
    if any(t.startswith("codex") or t.startswith("openai") for t in tokens):
        return "openai"
    if any(t.startswith("gemini") or t.startswith("google") for t in tokens):
        return "google_gemini"
    if any(t.startswith("grok") or t.startswith("xai") for t in tokens):
        return "xai_grok"
    return None


def _model_matches_allowlist(raw_model: str, norm_family: str, allowlist: list[str]) -> bool:
    """Check whether ``raw_model`` / ``norm_family`` satisfies an allowlist of models or canonical families."""
    raw_low = str(raw_model or "").strip().lower()
    if not raw_low and (not norm_family or norm_family == "unknown"):
        return False
    broad_aliases = {
        "anthropic_claude",
        "google_gemini",
        "openai",
        "xai_grok",
        "open_weights",
        "claude",
        "anthropic",
        "gemini",
        "google",
        "gpt",
        "codex",
        "grok",
        "xai",
        "ollama",
    }
    for entry in allowlist:
        pat = str(entry or "").strip().lower()
        if not pat:
            continue
        if pat == raw_low or (norm_family and norm_family != "unknown" and pat == norm_family):
            return True
        if raw_low and raw_low.startswith(pat):
            return True
        if pat in broad_aliases and norm_family != "unknown" and normalize_model_family(pat) == norm_family:
            return True
    return False


def _recommend_auditor_hint(writer_family: str, sk_cfg: dict[str, Any]) -> str:
    rec = str(sk_cfg.get("recommended_auditor_model") or "").strip()
    if rec:
        return f" (recommended auditor: {rec})"
    pairings = sk_cfg.get("recommended_pairings")
    if isinstance(pairings, dict) and writer_family in pairings:
        target = pairings[writer_family]
        if isinstance(target, list) and target:
            return f" (recommended pairing for {writer_family}: {', '.join(str(x) for x in target)})"
        if target:
            return f" (recommended pairing for {writer_family}: {target})"
    elif isinstance(pairings, list):
        for item in pairings:
            if isinstance(item, (list, tuple)) and len(item) == 2 and str(item[0]).strip().lower() == writer_family:
                return f" (recommended pairing for {writer_family}: {item[1]})"
            if isinstance(item, dict) and str(item.get("writer") or "").strip().lower() == writer_family:
                aud = str(item.get("auditor") or "").strip()
                if aud:
                    return f" (recommended pairing for {writer_family}: {aud})"
    pref = str(sk_cfg.get("preferred_model") or "").strip()
    if pref:
        return f" (preferred model: {pref})"
    return ""


def evaluate_cross_model_audit_gate(
    require_cross_model: bool,
    upstream_locked: bool,
    skip_requested: bool,
    has_writer_family: bool,
    has_auditor_family: bool,
    same_family: bool,
    attestation_conflict: bool,
) -> str:
    """Pure 128-state finite decision gate for Cross-Model ``Writer != Auditor`` verification.

    Precedence (fail-closed):
      1. ``not require_cross_model`` -> ``"bypass_disabled"``
      2. ``skip_requested`` -> ``"deny_skip_locked"`` if ``upstream_locked`` else ``"allow_audited_skip"``
      3. ``not has_writer_family or not has_auditor_family`` -> ``"deny_missing_metadata"``
      4. ``attestation_conflict`` -> ``"deny_attestation_conflict"``
      5. ``same_family`` -> ``"deny_same_model_family"``
      6. Otherwise -> ``"pass_cross_model"``
    """
    if not bool(require_cross_model):
        return "bypass_disabled"
    if bool(skip_requested):
        return "deny_skip_locked" if bool(upstream_locked) else "allow_audited_skip"
    if not bool(has_writer_family) or not bool(has_auditor_family):
        return "deny_missing_metadata"
    if bool(attestation_conflict):
        return "deny_attestation_conflict"
    if bool(same_family):
        return "deny_same_model_family"
    return "pass_cross_model"


def _pos_int(raw: Any, default: int) -> int:
    if raw is None or isinstance(raw, bool):
        return default
    try:
        parsed = int(raw)
    except (TypeError, ValueError):
        return default
    return max(1, parsed)


def _discover_epics(repo_root: Path) -> list[epic_mod.Epic]:
    root = Path(repo_root).expanduser().resolve()
    epics: list[epic_mod.Epic] = []
    seen: set[Path] = set()
    if (root / "_cns" / "work").is_dir() or (root / "_eos" / "work").is_dir():
        try:
            root_ep = epic_mod.load_epic(root)
            seen.add(root_ep.root.resolve())
            epics.append(root_ep)
        except Exception:
            pass
    for ep in epic_mod._iter_repo_epics_for_board(root):
        resolved = ep.root.resolve()
        if resolved not in seen:
            seen.add(resolved)
            epics.append(ep)
    return epics


def _resolve_target_epics(repo_root: Path, epic_arg: str | Path | None = None) -> list[epic_mod.Epic]:
    root = Path(repo_root).expanduser().resolve()
    if not epic_arg:
        return _discover_epics(root)
    raw = str(epic_arg).strip()
    cand = Path(raw).expanduser()
    resolved = cand.resolve() if cand.is_absolute() else (root / cand).resolve()
    if (
        (resolved / "_cns").is_dir()
        or (resolved / "_eos").is_dir()
        or (resolved.name in ("_cns", "_eos") and resolved.is_dir())
    ):
        return [epic_mod.load_epic(resolved)]
    norm = raw.rstrip("/")
    for ep in _discover_epics(root):
        if ep.name == norm or ep.root.name == norm or ep.display(ep.root).rstrip("/") == norm:
            return [ep]
    raise epic_mod.CnsError(f"Epic {raw!r} not found under {root}")


def _resolve_parent_repo_path(repo_root: Path, raw_parent: str | None) -> Path | None:
    if not raw_parent or not str(raw_parent).strip():
        return None
    cand = Path(str(raw_parent).strip()).expanduser()
    resolved = cand.resolve() if cand.is_absolute() else (Path(repo_root).expanduser().resolve() / cand).resolve()
    return resolved


def _load_layer_raw(raw: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    if isinstance(raw.get("orchestrator"), dict) and "authority_matrix" not in raw and "enabled" not in raw:
        return dict(raw["orchestrator"])
    return dict(raw)


def effective_policy(
    repo_root: Path | str,
    *,
    master_policy: dict[str, Any] | None = None,
    parent_policy: dict[str, Any] | None = None,
    project_cfg: dict[str, Any] | None = None,
    master_policy_path: Path | str | None = None,
    _visited: set[Path] | None = None,
) -> dict[str, Any]:
    """Compute effective monotonic orchestrator policy for ``repo_root``.

    Applies strict monotonic ceiling inheritance:
      ``Master Policy (~/.eos/master_policy.yaml) -> Parent Policy (recursive) -> Project Policy``
    and pins all non-delegable Root Human Escapes to ``escalate_and_wait``.
    """
    policy, _meta = _effective_policy_impl(
        repo_root,
        master_policy=master_policy,
        parent_policy=parent_policy,
        project_cfg=project_cfg,
        master_policy_path=master_policy_path,
        _visited=_visited,
    )
    return policy


def _effective_policy_impl(
    repo_root: Path | str,
    *,
    master_policy: dict[str, Any] | None = None,
    parent_policy: dict[str, Any] | None = None,
    project_cfg: dict[str, Any] | None = None,
    master_policy_path: Path | str | None = None,
    _visited: set[Path] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    root = Path(repo_root).expanduser().resolve()
    visited = set(_visited or set())
    visited_next = visited | {root}

    eff_cfg = project_cfg if project_cfg is not None else epic_mod._effective_repo_config(root)
    proj_orch = cns_config.load_orchestrator_config(eff_cfg)
    team_cfg = cns_config.load_team_config(eff_cfg)
    mode = proj_orch["mode"]

    if master_policy is not None:
        master_raw = _load_layer_raw(master_policy)
        master_src = "<inline>"
    else:
        mp_path = Path(master_policy_path).expanduser().resolve() if master_policy_path else cns_config.master_policy_path()
        master_raw = cns_config.load_master_policy(mp_path)
        master_src = str(mp_path) if mp_path.is_file() else ""

    parent_repo_resolved = _resolve_parent_repo_path(root, proj_orch.get("parent_repo"))
    parent_meta: dict[str, Any] | None = None
    if parent_policy is not None:
        parent_raw = _load_layer_raw(parent_policy)
    elif (
        root not in visited
        and proj_orch.get("escalation_target") == "parent_orchestrator"
        and parent_repo_resolved is not None
        and parent_repo_resolved != root
        and parent_repo_resolved not in visited_next
        and parent_repo_resolved.is_dir()
    ):
        parent_eff, parent_meta = _effective_policy_impl(
            parent_repo_resolved,
            master_policy=master_policy,
            master_policy_path=master_policy_path,
            _visited=visited_next,
        )
        parent_raw = parent_eff
    else:
        parent_raw = {}

    clamps: list[dict[str, Any]] = []

    # 1. Enabled boolean meet (kill-switch & solo/multi_user defaults)
    master_enabled = True
    if "enabled" in master_raw and master_raw["enabled"] is not None:
        master_enabled = bool(cns_config._coerce_opt_bool(master_raw["enabled"]))
    parent_enabled = True
    if "enabled" in parent_raw and parent_raw["enabled"] is not None:
        parent_enabled = bool(cns_config._coerce_opt_bool(parent_raw["enabled"]))
    proj_enabled = bool(proj_orch["enabled"])

    effective_enabled = bool(master_enabled and parent_enabled and proj_enabled)
    if proj_orch.get("explicit_enabled") is True and not effective_enabled:
        clamps.append(
            {
                "field": "enabled",
                "requested": True,
                "effective": False,
                "reason": "Disabled by Master or Parent orchestrator ceiling",
            }
        )

    # 2. Max escalation depth monotonic meet (smaller = stricter)
    m_depth = _pos_int(master_raw.get("max_escalation_depth"), 3) if "max_escalation_depth" in master_raw else 3
    p_depth = _pos_int(parent_raw.get("max_escalation_depth"), m_depth) if "max_escalation_depth" in parent_raw else m_depth
    parent_depth_cap = min(m_depth, p_depth)
    proj_depth = _pos_int(proj_orch.get("max_escalation_depth"), parent_depth_cap)
    effective_depth = min(parent_depth_cap, proj_depth)
    if proj_depth > parent_depth_cap:
        clamps.append(
            {
                "field": "max_escalation_depth",
                "requested": proj_depth,
                "effective": effective_depth,
                "reason": f"Clamped to Master/Parent max_escalation_depth={parent_depth_cap}",
            }
        )

    # 3. Authority matrix monotonic meet
    matrix: dict[str, str] = dict(DEFAULT_AUTHORITY_MATRIX)
    eff_default_ceiling: str | None = None

    def _apply_ceiling(layer_name: str, layer_raw: dict[str, Any], *, is_master: bool) -> None:
        nonlocal matrix, eff_default_ceiling
        raw_ceil = str(layer_raw.get("default_ceiling") or "").strip().lower()
        if raw_ceil and raw_ceil in AUTHORITY_RANK:
            eff_default_ceiling = (
                raw_ceil if eff_default_ceiling is None else min_authority(eff_default_ceiling, raw_ceil)
            )
            for k in list(matrix):
                matrix[k] = min_authority(matrix[k], raw_ceil)
        raw_mat = layer_raw.get("authority_matrix")
        if isinstance(raw_mat, dict):
            for raw_k, raw_v in raw_mat.items():
                norm_k = _normalize_action_name(str(raw_k))
                if not norm_k:
                    continue
                req_val = _normalize_authority(raw_v, default="escalate_and_wait")
                if is_root_human_escape(norm_k):
                    if req_val != "escalate_and_wait":
                        clamps.append(
                            {
                                "field": f"authority_matrix.{norm_k}",
                                "layer": layer_name,
                                "requested": req_val,
                                "effective": "escalate_and_wait",
                                "reason": "Non-delegable Root Human Escape cannot be widened",
                            }
                        )
                    matrix[norm_k] = "escalate_and_wait"
                    continue
                if is_master:
                    # Master policy defines the user's ceiling; apply default_ceiling if set
                    eff_m = min_authority(req_val, raw_ceil) if raw_ceil in AUTHORITY_RANK else req_val
                    matrix[norm_k] = eff_m
                else:
                    ceiling_val = matrix.get(norm_k, DEFAULT_AUTHORITY_MATRIX.get(norm_k, "escalate_and_wait"))
                    if raw_ceil in AUTHORITY_RANK:
                        ceiling_val = min_authority(ceiling_val, raw_ceil)
                    eff_child = min_authority(ceiling_val, req_val)
                    if AUTHORITY_RANK[req_val] > AUTHORITY_RANK[ceiling_val]:
                        clamps.append(
                            {
                                "field": f"authority_matrix.{norm_k}",
                                "layer": layer_name,
                                "requested": req_val,
                                "effective": eff_child,
                                "reason": f"{layer_name} cannot widen {norm_k!r} beyond ceiling ({ceiling_val})",
                            }
                        )
                    matrix[norm_k] = eff_child

    _apply_ceiling("master", master_raw, is_master=True)
    if parent_raw or (parent_meta and parent_meta.get("default_ceiling")):
        parent_layer = dict(parent_raw)
        if parent_meta and parent_meta.get("default_ceiling") and not parent_layer.get("default_ceiling"):
            parent_layer["default_ceiling"] = parent_meta["default_ceiling"]
        _apply_ceiling("parent", parent_layer, is_master=False)
    _apply_ceiling("project", proj_orch, is_master=False)

    # Final unconditional pass: guarantee every Root Human Escape is escalate_and_wait
    for k in list(matrix):
        if is_root_human_escape(k):
            matrix[k] = "escalate_and_wait"

    # 4. Circuit-breaker & skeptic thresholds (monotonic stricter bounds)
    cb = dict(DEFAULT_CIRCUIT_BREAKER)
    locked_true: set[str] = set()

    def _merge_cb_layer(layer_name: str, raw_cb: Any, *, locked_from_meta: bool | None = None) -> None:
        if not isinstance(raw_cb, dict):
            raw_cb = {}
        if "max_consecutive_ci_failures" in raw_cb:
            cb["max_consecutive_ci_failures"] = min(
                cb["max_consecutive_ci_failures"],
                _pos_int(raw_cb["max_consecutive_ci_failures"], cb["max_consecutive_ci_failures"]),
            )
        if "max_tamper_alerts" in raw_cb:
            cb["max_tamper_alerts"] = min(
                cb["max_tamper_alerts"],
                _pos_int(raw_cb["max_tamper_alerts"], cb["max_tamper_alerts"]),
            )
        if "stall_timeout_minutes" in raw_cb:
            cb["stall_timeout_minutes"] = min(
                cb["stall_timeout_minutes"],
                _pos_int(raw_cb["stall_timeout_minutes"], cb["stall_timeout_minutes"]),
            )
        if raw_cb.get("protected_path_edit_tripwire") is True:
            cb["protected_path_edit_tripwire"] = True

        ap_key = "circuit_breaker.auto_pause_on_trip"
        if locked_from_meta is not None:
            if locked_from_meta:
                cb["auto_pause_on_trip"] = True
                locked_true.add(ap_key)
            elif raw_cb.get("auto_pause_on_trip") is False and ap_key not in locked_true:
                cb["auto_pause_on_trip"] = False
            return

        if "auto_pause_on_trip" in raw_cb and raw_cb["auto_pause_on_trip"] is not None:
            ap_val = bool(cns_config._coerce_opt_bool(raw_cb["auto_pause_on_trip"]))
            if ap_val:
                cb["auto_pause_on_trip"] = True
                locked_true.add(ap_key)
            elif ap_key in locked_true:
                clamps.append(
                    {
                        "field": ap_key,
                        "layer": layer_name,
                        "requested": False,
                        "effective": True,
                        "reason": f"{layer_name} cannot disable auto_pause_on_trip enabled by Master or Parent",
                    }
                )
                cb["auto_pause_on_trip"] = True
            else:
                cb["auto_pause_on_trip"] = False

    _merge_cb_layer("master", master_raw.get("circuit_breaker"))
    if parent_meta is not None:
        _merge_cb_layer(
            "parent",
            parent_raw.get("circuit_breaker"),
            locked_from_meta="circuit_breaker.auto_pause_on_trip" in parent_meta.get("locked_true", ()),
        )
    elif parent_raw:
        _merge_cb_layer("parent", parent_raw.get("circuit_breaker"))
    _merge_cb_layer("project", proj_orch.get("circuit_breaker"))

    skeptic = dict(DEFAULT_SKEPTIC_CONFIG)
    skeptic["allowed_writer_models"] = []
    skeptic["allowed_auditor_models"] = []
    skeptic["recommended_pairings"] = dict(cns_config.DEFAULT_RECOMMENDED_PAIRINGS)
    _SKEPTIC_KEYS = (
        "enabled",
        "auto_on_done",
        "lock_even_for_human",
        "require_different_agent",
        "require_different_model_family",
        "enforce_cross_model_attestation",
        "require_evidence_files",
        "reopen_on_defect",
        "open_bug_on_defect",
        "require_acceptance_section",
        "require_test_run_record",
        "require_fresh_evidence",
        "require_consumer_e2e",
    )
    _SKEPTIC_TOGGLE_KEYS = (
        "enabled",
        "auto_on_done",
        "lock_even_for_human",
        "require_different_agent",
        "require_different_model_family",
        "enforce_cross_model_attestation",
        "require_evidence_files",
        "reopen_on_defect",
        "open_bug_on_defect",
        "require_consumer_e2e",
    )
    allow_unknown_locked_false = False
    scope_locked_min = 0
    allow_mandated_locked_false = False

    def _merge_skeptic_layer(
        layer_name: str,
        raw_sk: Any,
        *,
        is_master: bool = False,
        meta_locked: set[str] | None = None,
        meta_allow_unknown_locked_false: bool = False,
        meta_scope_locked_min: int | None = None,
        meta_allow_mandated_locked_false: bool = False,
    ) -> None:
        nonlocal allow_unknown_locked_false, scope_locked_min, allow_mandated_locked_false
        if not isinstance(raw_sk, dict):
            raw_sk = {}
        if "scope" in raw_sk and raw_sk["scope"] is not None:
            req_scope = str(raw_sk["scope"]).strip().lower()
            if req_scope in _SKEPTIC_SCOPE_RANK:
                req_rank = _SKEPTIC_SCOPE_RANK[req_scope]
                if is_master:
                    skeptic["scope"] = req_scope
                    scope_locked_min = max(scope_locked_min, req_rank)
                elif req_rank < scope_locked_min:
                    clamps.append(
                        {
                            "field": "skeptic.scope",
                            "layer": layer_name,
                            "requested": req_scope,
                            "effective": skeptic["scope"],
                            "reason": f"{layer_name} cannot relax skeptic.scope below {skeptic['scope']!r} set by Master or Parent",
                        }
                    )
                else:
                    skeptic["scope"] = req_scope
                    scope_locked_min = max(scope_locked_min, req_rank)
        if is_master and (
            bool(cns_config._coerce_opt_bool(raw_sk.get("auto_on_done")))
            or bool(cns_config._coerce_opt_bool(raw_sk.get("require_different_model_family")))
        ):
            scope_locked_min = max(scope_locked_min, _SKEPTIC_SCOPE_RANK.get(str(skeptic["scope"]), 1))
        if meta_scope_locked_min is not None and meta_scope_locked_min > scope_locked_min:
            scope_locked_min = meta_scope_locked_min
            cur_rank = _SKEPTIC_SCOPE_RANK.get(str(skeptic["scope"]), 1)
            if cur_rank < scope_locked_min:
                for sc_name, sc_rk in _SKEPTIC_SCOPE_RANK.items():
                    if sc_rk == scope_locked_min:
                        skeptic["scope"] = sc_name
                        break
        if meta_allow_mandated_locked_false:
            allow_mandated_locked_false = True
            skeptic["allow_mandated_orchestrator_override"] = False
        if "allow_mandated_orchestrator_override" in raw_sk and raw_sk["allow_mandated_orchestrator_override"] is not None:
            amo_val = bool(cns_config._coerce_opt_bool(raw_sk["allow_mandated_orchestrator_override"]))
            if is_master:
                skeptic["allow_mandated_orchestrator_override"] = amo_val
                if not amo_val:
                    allow_mandated_locked_false = True
            elif amo_val:
                if allow_mandated_locked_false:
                    clamps.append(
                        {
                            "field": "skeptic.allow_mandated_orchestrator_override",
                            "layer": layer_name,
                            "requested": True,
                            "effective": False,
                            "reason": f"{layer_name} cannot enable allow_mandated_orchestrator_override locked false by Master or Parent",
                        }
                    )
                    skeptic["allow_mandated_orchestrator_override"] = False
                else:
                    skeptic["allow_mandated_orchestrator_override"] = True
            else:
                skeptic["allow_mandated_orchestrator_override"] = False
                allow_mandated_locked_false = True
        if "preferred_model" in raw_sk and raw_sk["preferred_model"] is not None:
            pm = str(raw_sk["preferred_model"]).strip()
            if pm:
                skeptic["preferred_model"] = pm
        if "recommended_auditor_model" in raw_sk and raw_sk["recommended_auditor_model"] is not None:
            rec_aud = str(raw_sk["recommended_auditor_model"]).strip()
            if rec_aud:
                skeptic["recommended_auditor_model"] = rec_aud
        if "recommended_pairings" in raw_sk and raw_sk["recommended_pairings"] is not None:
            rp = raw_sk["recommended_pairings"]
            if isinstance(rp, dict):
                skeptic["recommended_pairings"] = dict(rp)
            elif isinstance(rp, list):
                skeptic["recommended_pairings"] = list(rp)
        for lkey in ("allowed_writer_models", "allowed_auditor_models"):
            if lkey in raw_sk and isinstance(raw_sk[lkey], (list, tuple)):
                clean_list = [str(x).strip() for x in raw_sk[lkey] if x is not None and str(x).strip()]
                if is_master or not skeptic[lkey]:
                    skeptic[lkey] = clean_list
                elif clean_list:
                    # Monotonic: project cannot widen an upstream allowlist
                    allowed_low = {x.lower() for x in skeptic[lkey]}
                    filtered = [x for x in clean_list if x.lower() in allowed_low]
                    if len(filtered) != len(clean_list):
                        clamps.append(
                            {
                                "field": f"skeptic.{lkey}",
                                "layer": layer_name,
                                "requested": clean_list,
                                "effective": filtered or skeptic[lkey],
                                "reason": f"{layer_name} cannot widen {lkey} set by Master or Parent",
                            }
                        )
                    if filtered:
                        skeptic[lkey] = filtered
        if meta_locked is not None:
            if meta_allow_unknown_locked_false:
                if skeptic["allow_unknown_model_family"]:
                    clamps.append(
                        {
                            "field": "skeptic.allow_unknown_model_family",
                            "layer": layer_name,
                            "requested": True,
                            "effective": False,
                            "reason": f"{layer_name} cannot enable allow_unknown_model_family locked false by Master or Parent",
                        }
                    )
                skeptic["allow_unknown_model_family"] = False
                allow_unknown_locked_false = True
            elif "allow_unknown_model_family" in raw_sk and raw_sk["allow_unknown_model_family"] is not None:
                au_val = bool(cns_config._coerce_opt_bool(raw_sk["allow_unknown_model_family"]))
                if au_val and allow_unknown_locked_false:
                    clamps.append(
                        {
                            "field": "skeptic.allow_unknown_model_family",
                            "layer": layer_name,
                            "requested": True,
                            "effective": False,
                            "reason": f"{layer_name} cannot enable allow_unknown_model_family locked false by Master or Parent",
                        }
                    )
                elif not allow_unknown_locked_false:
                    skeptic["allow_unknown_model_family"] = au_val
        elif "allow_unknown_model_family" in raw_sk and raw_sk["allow_unknown_model_family"] is not None:
            au_val = bool(cns_config._coerce_opt_bool(raw_sk["allow_unknown_model_family"]))
            if au_val and allow_unknown_locked_false:
                clamps.append(
                    {
                        "field": "skeptic.allow_unknown_model_family",
                        "layer": layer_name,
                        "requested": True,
                        "effective": False,
                        "reason": f"{layer_name} cannot enable allow_unknown_model_family locked false by Master or Parent",
                    }
                )
            else:
                skeptic["allow_unknown_model_family"] = au_val
                if not au_val:
                    allow_unknown_locked_false = True
        for k in _SKEPTIC_KEYS:
            sk_key = f"skeptic.{k}"
            if meta_locked is not None:
                if sk_key in meta_locked:
                    skeptic[k] = True
                    locked_true.add(sk_key)
                elif k in raw_sk and raw_sk[k] is False and sk_key not in locked_true:
                    skeptic[k] = False
                continue
            if k not in raw_sk or raw_sk[k] is None:
                continue
            val = bool(cns_config._coerce_opt_bool(raw_sk[k]))
            if is_master:
                skeptic[k] = val
                if val:
                    locked_true.add(sk_key)
            elif val:
                skeptic[k] = True
                locked_true.add(sk_key)
            elif k in _SKEPTIC_TOGGLE_KEYS:
                if sk_key in locked_true:
                    clamps.append(
                        {
                            "field": sk_key,
                            "layer": layer_name,
                            "requested": False,
                            "effective": True,
                            "reason": f"{layer_name} cannot disable {sk_key} enabled by Master or Parent",
                        }
                    )
                    skeptic[k] = True
                else:
                    skeptic[k] = False
            elif sk_key not in locked_true and skeptic[k]:
                clamps.append(
                    {
                        "field": sk_key,
                        "layer": layer_name,
                        "requested": False,
                        "effective": True,
                        "reason": f"{layer_name} cannot relax {sk_key}",
                    }
                )

    _merge_skeptic_layer("master", master_raw.get("skeptic"), is_master=True)
    if parent_meta is not None:
        _merge_skeptic_layer(
            "parent",
            parent_raw.get("skeptic"),
            meta_locked=set(parent_meta.get("locked_true", ())),
            meta_allow_unknown_locked_false=bool(parent_meta.get("allow_unknown_locked_false", False)),
            meta_scope_locked_min=parent_meta.get("scope_locked_min"),
            meta_allow_mandated_locked_false=bool(parent_meta.get("allow_mandated_locked_false", False)),
        )
    elif parent_raw:
        _merge_skeptic_layer("parent", parent_raw.get("skeptic"))
    upstream_locked_true = sorted(locked_true)
    _merge_skeptic_layer("project", proj_orch.get("skeptic"))
    if skeptic.get("lock_even_for_human"):
        if skeptic.get("allow_mandated_orchestrator_override"):
            clamps.append(
                {
                    "field": "skeptic.allow_mandated_orchestrator_override",
                    "layer": "effective",
                    "requested": True,
                    "effective": False,
                    "reason": "lock_even_for_human=true disables allow_mandated_orchestrator_override",
                }
            )
        skeptic["allow_mandated_orchestrator_override"] = False

    master_handle = str(master_raw.get("root_human_handle") or "").strip()
    parent_handle = str(
        (
            parent_meta.get("explicit_root_human_handle")
            if parent_meta is not None
            else parent_raw.get("root_human_handle")
        )
        or ""
    ).strip()
    proj_handle = str(proj_orch.get("root_human_handle") or "").strip()
    team_handle = str(team_cfg.get("leader") or "").strip()
    root_human = master_handle or parent_handle or proj_handle or team_handle or "owner"
    if proj_handle and (master_handle or parent_handle) and proj_handle != root_human:
        clamps.append(
            {
                "field": "root_human_handle",
                "layer": "project",
                "requested": proj_handle,
                "effective": root_human,
                "reason": "Cannot override Master or Parent root_human_handle",
            }
        )
    explicit_root_human = master_handle or parent_handle or proj_handle

    gov = cns_mandates.load_effective_governance(
        root,
        master_policy_path=master_policy_path,
        master_policy=master_policy,
    )
    if gov.get("fail_closed"):
        for k in list(matrix):
            matrix[k] = "escalate_and_wait"

    pol = {
        "ok": True,
        "repo_root": str(root),
        "mode": mode,
        "enabled": effective_enabled,
        "master_policy_source": master_src,
        "has_master_policy": bool(master_raw),
        "has_parent_policy": bool(parent_raw),
        "leader_type": proj_orch["leader_type"],
        "leader_id": proj_orch.get("leader_id") or "",
        "escalation_target": proj_orch["escalation_target"],
        "parent_repo": str(parent_repo_resolved) if parent_repo_resolved is not None else None,
        "parent_channel": proj_orch.get("parent_channel"),
        "parent_agent_id": proj_orch.get("parent_agent_id"),
        "max_escalation_depth": effective_depth,
        "root_human_handle": root_human,
        "authority_matrix": matrix,
        "circuit_breaker": cb,
        "skeptic": skeptic,
        "locked_true": sorted(locked_true),
        "upstream_locked_true": upstream_locked_true,
        "clamped_overrides": clamps,
        "mandate_epoch": int(gov.get("mandate_epoch") or 1),
        "governance_configured": bool(gov.get("configured", False)),
        "governance_mode": str(gov.get("enforcement_mode") or "off"),
        "fail_closed": bool(gov.get("fail_closed", False)),
        "all_human": bool(gov.get("all_human", False)),
        "governance_errors": list(gov.get("errors") or []),
        "autopilot_frozen": bool(gov.get("autopilot_frozen", False)),
        "cooloff_active": bool(gov.get("cooloff_active", False)),
        "canary_active": bool(gov.get("canary_active", False)),
        "dials": dict(gov.get("dials") or {}),
        "constitution_sha256": str((gov.get("constitution") or {}).get("default_sha256") or ""),
        "policy_bundle_sha256": str(gov.get("policy_bundle_sha256") or ""),
    }
    meta = {
        "locked_true": locked_true,
        "allow_unknown_locked_false": allow_unknown_locked_false,
        "scope_locked_min": scope_locked_min,
        "allow_mandated_locked_false": allow_mandated_locked_false,
        "explicit_root_human_handle": explicit_root_human,
        "default_ceiling": eff_default_ceiling,
    }
    return pol, meta


def action_authority(policy: dict[str, Any], action: str) -> str:
    """Return effective authority tier for ``action`` under ``policy``."""
    norm = _normalize_action_name(action)
    if is_root_human_escape(norm):
        return "escalate_and_wait"
    matrix = policy.get("authority_matrix") or {}
    return _normalize_authority(matrix.get(norm), default="escalate_and_wait")


def route_escalation(
    repo_root: Path | str,
    action: str,
    *,
    reason: str = "",
    card_id: str | None = None,
    epic: str | None = None,
    details: dict[str, Any] | None = None,
    escalation_chain: list[str] | None = None,
    depth: int = 0,
    max_depth_ceiling: int | None = None,
    master_policy: dict[str, Any] | None = None,
    master_policy_path: Path | str | None = None,
    deliver: bool = False,
) -> dict[str, Any]:
    """Route an escalated action through the recursive Metaswarm escalation tree.

    Guarantees:
      1. Non-delegable Root Human Escapes unconditionally bypass intermediate agents
         straight to ``root_human``.
      2. Agent sub-leaders (``leader_type: agent``) may resolve an item ONLY if it lies
         within their own effective monotonic ceiling (``auto_decide`` or ``decide_and_notify``).
      3. Cycle detection (``escalation_chain``) and ``max_escalation_depth`` (default ``3``)
         guarantee clean termination at the Root Human Owner Inbox.
    """
    root = Path(repo_root).expanduser().resolve()
    node_id = str(root)
    norm_action = _normalize_action_name(action)
    chain = list(escalation_chain or [])

    pol = effective_policy(
        root,
        master_policy=master_policy,
        master_policy_path=master_policy_path,
    )
    eff_max_depth = (
        min(int(max_depth_ceiling), int(pol["max_escalation_depth"]))
        if max_depth_ceiling is not None
        else int(pol["max_escalation_depth"])
    )

    def _finish_root_human(
        *,
        term_reason: str,
        out_chain: list[str],
        out_depth: int,
        cycle_detected: bool = False,
        depth_limit_reached: bool = False,
        bypassed_intermediate: bool = False,
        non_delegable: bool = False,
    ) -> dict[str, Any]:
        delivered_entry = None
        if deliver:
            ep_list: list[epic_mod.Epic] = []
            try:
                ep_list = _resolve_target_epics(root, epic)
            except epic_mod.CnsError:
                ep_list = _discover_epics(root) if (epic and out_depth > 0) else []
            if not ep_list and out_depth > 0:
                ep_list = _discover_epics(root)
            if ep_list:
                try:
                    msg = f"[Master Orchestrator -> Root Human ({norm_action})] {reason or term_reason}"
                    delivered_entry = epic_mod.append_owner_inbox(
                        ep_list[0],
                        message=msg,
                        kind="directive",
                        card_id=card_id,
                        author="master-orchestrator",
                    )
                except Exception:
                    delivered_entry = None
        return {
            "action": norm_action,
            "reason": reason,
            "epic": epic,
            "card_id": card_id,
            "details": dict(details or {}),
            "final_target": "root_human",
            "root_human_handle": pol["root_human_handle"],
            "resolved": False,
            "resolved_by": None,
            "resolved_by_type": "human",
            "authority_used": "escalate_and_wait",
            "termination_reason": term_reason,
            "cycle_detected": cycle_detected,
            "depth_limit_reached": depth_limit_reached,
            "bypassed_intermediate_agents": bypassed_intermediate,
            "non_delegable_escape": non_delegable,
            "depth": out_depth,
            "max_escalation_depth": eff_max_depth,
            "escalation_chain": out_chain,
            "inbox_entry": delivered_entry,
        }

    # 1. Unconditional Root Human Escape bypass
    if is_root_human_escape(norm_action):
        _gate_esc = evaluate_orchestrator_authority_gate(
            "auto_decide",
            "auto_decide",
            "auto_decide",
            "escalate_and_wait",
            True,
            pol["leader_type"] if pol["leader_type"] in VALID_ORCHESTRATOR_LEADER_TYPES else "human",
            depth >= eff_max_depth,
            bool(pol["enabled"]),
        )
        if _gate_esc == "deny_human_only":
            return _finish_root_human(
                term_reason="root_human_escape_bypass",
                out_chain=[*chain, node_id, "root_human"],
                out_depth=depth,
                bypassed_intermediate=True,
                non_delegable=True,
            )

    # 2. Cycle detection
    if node_id in chain:
        return _finish_root_human(
            term_reason="cycle_detected",
            out_chain=[*chain, node_id, "root_human"],
            out_depth=depth,
            cycle_detected=True,
        )

    new_chain = [*chain, node_id]

    # 3. Depth cap termination
    if depth >= eff_max_depth:
        _gate_depth = evaluate_orchestrator_authority_gate(
            "auto_decide",
            "auto_decide",
            "auto_decide",
            action_authority(pol, norm_action),
            False,
            pol["leader_type"] if pol["leader_type"] in VALID_ORCHESTRATOR_LEADER_TYPES else "human",
            True,
            True,
        )
        if _gate_depth == "escalate_root_human":
            return _finish_root_human(
                term_reason="max_escalation_depth_exceeded",
                out_chain=[*new_chain, "root_human"],
                out_depth=depth,
                depth_limit_reached=True,
            )

    # 4. If we arrived at a parent node (depth > 0), inspect whether parent handles it
    if depth > 0:
        if pol["leader_type"] == "human":
            return _finish_root_human(
                term_reason="parent_is_human_leader",
                out_chain=[*new_chain, "root_human"],
                out_depth=depth,
            )
        parent_auth = action_authority(pol, norm_action)
        parent_gate = evaluate_orchestrator_authority_gate(
            parent_auth,
            parent_auth,
            parent_auth,
            parent_auth,
            False,
            "agent",
            False,
            bool(pol["enabled"]),
        )
        if parent_gate in ("auto_decide", "decide_and_notify"):
            agent_id = pol.get("leader_id") or pol.get("parent_agent_id") or f"orchestrator@{root.name}"
            return {
                "action": norm_action,
                "reason": reason,
                "epic": epic,
                "card_id": card_id,
                "details": dict(details or {}),
                "final_target": "parent_orchestrator",
                "root_human_handle": pol["root_human_handle"],
                "resolved": True,
                "resolved_by": agent_id,
                "resolved_by_type": "agent",
                "authority_used": parent_auth,
                "termination_reason": "resolved_by_parent_agent",
                "parent_repo": str(root),
                "parent_channel": pol.get("parent_channel"),
                "parent_agent_id": agent_id,
                "cycle_detected": False,
                "depth_limit_reached": False,
                "bypassed_intermediate_agents": False,
                "non_delegable_escape": False,
                "depth": depth,
                "max_escalation_depth": eff_max_depth,
                "escalation_chain": new_chain,
                "inbox_entry": None,
            }

    # 5. Bubble upward if parent_orchestrator is configured and reachable
    if pol["escalation_target"] == "parent_orchestrator" and pol.get("parent_repo"):
        parent_path = Path(pol["parent_repo"]).resolve()
        if str(parent_path) in new_chain:
            return _finish_root_human(
                term_reason="cycle_detected",
                out_chain=[*new_chain, str(parent_path), "root_human"],
                out_depth=depth + 1,
                cycle_detected=True,
            )
        if not parent_path.is_dir():
            return _finish_root_human(
                term_reason="unreachable_parent_fallback_to_human",
                out_chain=[*new_chain, "root_human"],
                out_depth=depth,
            )
        return route_escalation(
            parent_path,
            norm_action,
            reason=reason,
            card_id=card_id,
            epic=epic,
            details=details,
            escalation_chain=new_chain,
            depth=depth + 1,
            max_depth_ceiling=eff_max_depth,
            master_policy=master_policy,
            master_policy_path=master_policy_path,
            deliver=deliver,
        )

    # Default termination at Root Human Owner Inbox
    return _finish_root_human(
        term_reason="human_escalation_target",
        out_chain=[*new_chain, "root_human"],
        out_depth=depth,
    )


def orchestrator_status(
    repo_root: Path | str,
    *,
    master_policy_path: Path | str | None = None,
) -> dict[str, Any]:
    """Return non-mutating Master Orchestrator status and policy summary."""
    root = Path(repo_root).expanduser().resolve()
    pol = effective_policy(root, master_policy_path=master_policy_path)
    if not pol["enabled"]:
        return {
            "ok": True,
            "repo_root": str(root),
            "enabled": False,
            "mode": pol["mode"],
            "zero_overhead": True,
            "policy": pol,
        }

    board_snap = cns_board.collect_board_snapshot(root, message_limit=10)
    control = board_snap.get("control") or {}
    epics = _discover_epics(root)
    pending_inbox = 0
    for ep in epics:
        try:
            pending_inbox += sum(1 for e in epic_mod.load_effective_owner_inbox(ep) if e.get("status") == "pending")
        except Exception:
            pass

    return {
        "ok": True,
        "repo_root": str(root),
        "enabled": True,
        "mode": pol["mode"],
        "zero_overhead": False,
        "epics_count": len(epics),
        "active_sessions": int(board_snap.get("active_count") or 0),
        "paused": bool(control.get("paused", False)),
        "pause_epoch": int(control.get("pause_epoch") or 0),
        "pause_reason": str(control.get("reason") or ""),
        "pending_inbox_count": pending_inbox,
        "mandate_epoch": int(pol.get("mandate_epoch") or 1),
        "governance_configured": bool(pol.get("governance_configured", False)),
        "autopilot_frozen": bool(pol.get("autopilot_frozen", False)),
        "cooloff_active": bool(pol.get("cooloff_active", False)),
        "canary_active": bool(pol.get("canary_active", False)),
        "policy": pol,
    }


def _find_active_card_collisions(
    epics: list[epic_mod.Epic],
    *,
    shared_additive_paths: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    active_rows: list[dict[str, Any]] = []
    for ep in epics:
        cards, _ = epic_mod.load_cards(ep)
        for c in cards.values():
            if c.error or c.status != "in_progress":
                continue
            owns = cns_board.normalize_owned_paths(c.lst("owns_paths"))
            if not owns:
                continue
            active_rows.append(
                {
                    "epic": ep.name,
                    "epic_root": str(ep.root),
                    "card_id": c.id,
                    "agent": epic_mod.claimed_by(c) or "",
                    "branch": c.opt("branch") or "",
                    "worktree": c.opt("worktree") or "",
                    "owns_paths": owns,
                    "priority": epic_mod.card_priority(c),
                    "severity": epic_mod.bug_severity(c),
                    "depends_on": list(c.deps),
                    "claimed_at": c.opt("claimed_at") or c.opt("started") or c.opt("updated") or "",
                    "claim_epoch": epic_mod.card_claim_epoch(c),
                }
            )

    collisions: list[dict[str, Any]] = []
    for i in range(len(active_rows)):
        for j in range(i + 1, len(active_rows)):
            a = active_rows[i]
            b = active_rows[j]
            if a["agent"] and b["agent"] and a["agent"] == b["agent"]:
                continue
            classified = cns_board.classify_path_overlaps(
                a["owns_paths"],
                b["owns_paths"],
                shared_additive_paths=shared_additive_paths,
            )
            overlaps = classified["hard_overlaps"]
            if overlaps:
                row: dict[str, Any] = {
                    "card_a": a,
                    "card_b": b,
                    "overlapping_paths": overlaps,
                }
                if classified["shared_additive_warnings"]:
                    row["shared_additive_warnings"] = classified["shared_additive_warnings"]
                collisions.append(row)
    return collisions


def _card_has_test_run_signal(card: epic_mod.Card) -> bool:
    for section_name in ("History", "Key facts", "Verification", "Evidence"):
        sec = epic_mod.section_text(card.body, section_name) or ""
        if _TEST_SIGNAL_RE.search(sec):
            return True
    return False


_GENERIC_ORCHESTRATOR_ACTORS: frozenset[str] = frozenset({
    "skeptic-orchestrator",
    "master-orchestrator",
    "skeptic-auto",
})

_HISTORY_AUDITOR_RE = re.compile(
    r"(?:skeptic_by\s*=\s*|Skeptic QA\s*\(|audited by\s+|released\b[^\n]*\bby\s+)([A-Za-z0-9._@-]+)",
    re.IGNORECASE,
)


def evaluate_card_cross_model_attribution(
    card: epic_mod.Card,
    *,
    sk_cfg: dict[str, Any] | None = None,
    skeptic_by: str | None = None,
    auditor_model_family: str | None = None,
    auditor_tool: str | None = None,
    skip_cross_model: bool = False,
    upstream_locked: bool = False,
    require_cross_model_override: bool | None = None,
    allow_card_auditor_fallback: bool = True,
) -> dict[str, Any]:
    """Unified Writer != Auditor attribution and cross-model gate validation shared by Orchestrator and PR Proof Gate."""
    eff_sk = sk_cfg if isinstance(sk_cfg, dict) else DEFAULT_SKEPTIC_CONFIG
    require_cross_model = (
        bool(eff_sk.get("require_different_model_family", False))
        if require_cross_model_override is None
        else bool(require_cross_model_override)
    )
    allow_unknown = bool(eff_sk.get("allow_unknown_model_family", False))
    enforce_attestation = bool(eff_sk.get("enforce_cross_model_attestation", True))

    worker_agents: list[str] = []
    for cand_agent in (
        card.opt("completed_by"),
        card.opt("writer_agent"),
        card.opt("agent"),
        *epic_mod.agent_ids_in_history(card),
    ):
        clean_w = str(cand_agent or "").strip()
        if clean_w and clean_w.lower() not in {w.lower() for w in worker_agents}:
            worker_agents.append(clean_w)
    writer_agent = worker_agents[0] if worker_agents else ""

    explicit_auditor = str(skeptic_by or "").strip()
    card_auditor = ""
    if allow_card_auditor_fallback:
        for cand_aud in (card.opt("skeptic_by"), card.opt("auditor_agent"), card.opt("reviewed_by")):
            val = str(cand_aud or "").strip()
            if val:
                card_auditor = val
                break
        if not card_auditor:
            hist_txt = epic_mod.section_text(card.body, "History") or ""
            m_sk = _HISTORY_AUDITOR_RE.search(hist_txt)
            if m_sk:
                card_auditor = m_sk.group(1).strip().rstrip(".,;)")

    if explicit_auditor and explicit_auditor.lower() not in _GENERIC_ORCHESTRATOR_ACTORS:
        auditor = explicit_auditor
    elif card_auditor:
        auditor = card_auditor
    else:
        auditor = explicit_auditor

    matched_worker_agent = next((w for w in worker_agents if auditor and auditor.lower() == w.lower()), "")
    same_agent = bool(auditor and matched_worker_agent)

    raw_writer_model = str(
        card.opt("writer_model")
        or card.opt("model_family")
        or card.opt("writer_model_family")
        or ""
    ).strip()
    writer_tool = str(card.opt("writer_tool") or card.opt("session_tool") or "").strip()
    if raw_writer_model:
        writer_family = normalize_model_family(raw_writer_model)
        if writer_family == "unknown" and card.opt("writer_model_family"):
            writer_family = normalize_model_family(card.opt("writer_model_family"))
    elif writer_tool:
        inferred_w = _tool_expected_model_family(writer_tool)
        writer_family = inferred_w or "unknown"
        if inferred_w:
            raw_writer_model = writer_tool
    else:
        writer_family = "unknown"

    if writer_family == "unknown" and not raw_writer_model:
        for w_cand in worker_agents:
            inferred_wa = normalize_model_family(w_cand)
            if inferred_wa != "unknown":
                writer_family = inferred_wa
                raw_writer_model = w_cand
                break

    raw_auditor_model = str(
        auditor_model_family
        or card.opt("auditor_model")
        or card.opt("reviewer_model")
        or card.opt("auditor_model_family")
        or ""
    ).strip()
    eff_auditor_tool = str(auditor_tool or card.opt("auditor_tool") or "").strip()
    if raw_auditor_model:
        auditor_family = normalize_model_family(raw_auditor_model)
        if auditor_family == "unknown" and card.opt("auditor_model_family"):
            auditor_family = normalize_model_family(card.opt("auditor_model_family"))
    elif eff_auditor_tool:
        inferred_a = _tool_expected_model_family(eff_auditor_tool)
        auditor_family = inferred_a or "unknown"
        if inferred_a:
            raw_auditor_model = eff_auditor_tool
    else:
        auditor_family = "unknown"

    if auditor_family == "unknown" and not raw_auditor_model and auditor:
        inferred_aa = normalize_model_family(auditor)
        if inferred_aa != "unknown":
            auditor_family = inferred_aa
            raw_auditor_model = auditor

    has_writer_family = bool(
        writer_family != "unknown"
        or (allow_unknown and bool(raw_writer_model) and raw_writer_model.lower() != "unknown")
    )
    has_auditor_family = bool(
        auditor_family != "unknown"
        or (allow_unknown and bool(raw_auditor_model) and raw_auditor_model.lower() != "unknown")
    )

    attestation_conflict = False
    conflict_details: list[str] = []
    if enforce_attestation:
        exp_wt = _tool_expected_model_family(writer_tool)
        if exp_wt and writer_family != "unknown" and writer_family != exp_wt:
            attestation_conflict = True
            conflict_details.append(f"writer_tool={writer_tool!r} expects {exp_wt}, got {writer_family}")
        exp_at = _tool_expected_model_family(eff_auditor_tool)
        if exp_at and auditor_family != "unknown" and auditor_family != exp_at:
            attestation_conflict = True
            conflict_details.append(f"auditor_tool={eff_auditor_tool!r} expects {exp_at}, got {auditor_family}")

    if writer_family != "unknown" and auditor_family != "unknown":
        same_family = writer_family == auditor_family
    elif allow_unknown and raw_writer_model and raw_auditor_model:
        same_family = raw_writer_model.lower() == raw_auditor_model.lower()
    else:
        same_family = False

    cm_verdict = evaluate_cross_model_audit_gate(
        require_cross_model,
        upstream_locked,
        bool(skip_cross_model),
        has_writer_family,
        has_auditor_family,
        same_family,
        attestation_conflict,
    )

    allowed_writers = list(eff_sk.get("allowed_writer_models") or [])
    writer_allowed = (not allowed_writers) or _model_matches_allowlist(raw_writer_model, writer_family, allowed_writers)
    allowed_auditors = list(eff_sk.get("allowed_auditor_models") or [])
    auditor_allowed = (not allowed_auditors) or _model_matches_allowlist(raw_auditor_model, auditor_family, allowed_auditors)

    return {
        "worker_agents": worker_agents,
        "writer_agent": writer_agent,
        "auditor": auditor,
        "matched_worker_agent": matched_worker_agent,
        "same_agent": same_agent,
        "raw_writer_model": raw_writer_model,
        "writer_tool": writer_tool,
        "writer_family": writer_family,
        "raw_auditor_model": raw_auditor_model,
        "auditor_tool": eff_auditor_tool,
        "auditor_family": auditor_family,
        "has_writer_family": has_writer_family,
        "has_auditor_family": has_auditor_family,
        "allow_unknown": allow_unknown,
        "enforce_attestation": enforce_attestation,
        "attestation_conflict": attestation_conflict,
        "conflict_details": conflict_details,
        "same_family": same_family,
        "require_cross_model": require_cross_model,
        "cm_verdict": cm_verdict,
        "allowed_writers": allowed_writers,
        "writer_allowed": writer_allowed,
        "allowed_auditors": allowed_auditors,
        "auditor_allowed": auditor_allowed,
    }


_MILESTONE_E2E_TAGS: frozenset[str] = frozenset({"release-gate", "e2e", "milestone", "gate"})
_TRIVIAL_NOOP_EXECUTABLES: frozenset[str] = frozenset({"echo", "true", ":", "printf", "cat", "ls"})
_TRIVIAL_NOOP_FLAGS: frozenset[str] = frozenset({"--collect-only", "--help", "--version"})


def _is_consumer_boundary_path(rel_path: str) -> bool:
    norm = cns_board.normalize_owned_path(rel_path).lower()
    if not norm:
        return False
    if norm in ("epic.py", "cns_mcp.py", "cns_site.py"):
        return True
    if norm.endswith(("/epic.py", "/cns_mcp.py", "/cns_site.py")):
        return True
    if norm == "site_assets" or norm.startswith("site_assets/") or "/site_assets/" in norm:
        return True
    if norm == "scripts" or norm.startswith("scripts/") or "/scripts/" in norm:
        return True
    return False


def _load_verify_receipts_mirror(repo_root: Path) -> tuple[bool, dict[str, dict[str, Any]], str | None]:
    """Safely load ``.eos-local/verify_receipts.jsonl`` keyed by ``receipt_sha256``."""
    try:
        primary_root = cns_worktree.resolve_primary_repo_root(repo_root)
    except Exception:
        primary_root = Path(repo_root).expanduser().resolve()
    for cand_name in (".cns-local", ".eos-local"):
        cand = primary_root / cand_name
        if cand.is_symlink():
            return True, {}, f"Refusing symlinked {cand_name} directory: {cand}"
    local_dir = cns_config.resolve_repo_state_dir(primary_root, ".cns-local", ".eos-local")
    mirror_path = local_dir / "verify_receipts.jsonl"
    if mirror_path.is_symlink():
        return True, {}, f"Refusing symlinked verify_receipts mirror: {mirror_path}"
    if not mirror_path.is_file():
        return False, {}, None
    try:
        real_root = Path(os.path.realpath(str(primary_root)))
        real_mirror = Path(os.path.realpath(str(mirror_path)))
        if not real_mirror.is_relative_to(real_root):
            return True, {}, f"Verify receipts mirror escapes repo root: {mirror_path}"
    except OSError as exc:
        return True, {}, f"Failed to resolve verify receipts mirror: {exc}"

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    rows: dict[str, dict[str, Any]] = {}
    try:
        fd = os.open(str(mirror_path), flags)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                return True, {}, f"Verify receipts mirror is not a regular file: {mirror_path}"
            with os.fdopen(fd, "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        obj = json.loads(s)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(obj, dict) and isinstance(obj.get("receipt_sha256"), str):
                        rows[obj["receipt_sha256"]] = obj
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            raise
    except OSError as exc:
        return True, {}, f"Unable to read verify receipts mirror: {exc}"
    return True, rows, None


def _extract_receipt_argv(rec: dict[str, Any]) -> list[str]:
    raw_argv = rec.get("command_argv")
    if isinstance(raw_argv, list) and raw_argv:
        return [str(x) for x in raw_argv]
    raw_cmd = str(rec.get("command") or "").strip()
    if not raw_cmd:
        return []
    try:
        return shlex.split(raw_cmd)
    except ValueError:
        return raw_cmd.split()


def _is_trivial_or_noop_receipt(rec: dict[str, Any], receipt_path: Path) -> tuple[bool, str]:
    argv = _extract_receipt_argv(rec)
    if argv:
        exe = Path(argv[0]).name.lower()
        if exe in _TRIVIAL_NOOP_EXECUTABLES:
            return True, f"trivial/no-op executable {exe!r}"
        if exe in ("sh", "bash", "zsh") and len(argv) >= 3 and argv[1] == "-c":
            try:
                inner = shlex.split(argv[2])
            except ValueError:
                inner = argv[2].split()
            if inner and Path(inner[0]).name.lower() in _TRIVIAL_NOOP_EXECUTABLES:
                return True, f"trivial/no-op shell command {Path(inner[0]).name.lower()!r}"
        for tok in argv[1:]:
            if tok in _TRIVIAL_NOOP_FLAGS:
                return True, f"no-op flag {tok!r}"
    summary = str(rec.get("parsed_test_summary") or "").strip()
    if not summary and receipt_path.is_file():
        try:
            body_text = receipt_path.read_text(encoding="utf-8", errors="replace")
            if "\n--- STDOUT ---\n" in body_text:
                summary = body_text.split("\n--- STDOUT ---\n", 1)[1]
        except OSError:
            summary = ""
    if summary:
        has_zero = bool(
            re.search(r"\b(?:0\s+collected|collected\s+0\s+items?|0\s+passed|no tests ran)\b", summary, re.IGNORECASE)
        )
        has_pos = bool(re.search(r"\b[1-9]\d*\s+passed\b", summary, re.IGNORECASE))
        if has_zero and not has_pos:
            return True, "0 tests collected/passed"
    return False, ""


def _is_mocked_only_receipt(rec: dict[str, Any]) -> tuple[bool, str]:
    argv = _extract_receipt_argv(rec)
    if not argv:
        return False, ""
    for tok in argv[1:]:
        low = tok.lower()
        if tok == "-k" or low.startswith("-k=") or low == "--mock" or low.startswith("--mock=") or low in ("--mock-only", "--unit-only"):
            return True, f"filtered/mock flag {tok!r}"
    path_args: list[str] = []
    skip_next = False
    for tok in argv[1:]:
        if skip_next:
            skip_next = False
            continue
        if tok in ("-m", "-c", "-o", "--rootdir", "-p", "--tb", "-W"):
            skip_next = True
            continue
        if tok.startswith("-"):
            continue
        if "/" in tok or tok.endswith((".py", ".ts", ".tsx", ".js", ".jsx")):
            path_args.append(tok.replace("\\", "/"))
    if path_args:
        def _is_unit_or_mock_path(p: str) -> bool:
            low_p = p.lower()
            parts = [seg for seg in low_p.split("/") if seg]
            if any(seg in ("unit", "units", "mock", "mocks") for seg in parts[:-1]):
                return True
            stem = Path(low_p).stem
            return "_unit" in stem or "unit_" in stem or "_mock" in stem or "mock_" in stem

        if all(_is_unit_or_mock_path(p) for p in path_args):
            return True, f"unit/mock-only test path(s): {', '.join(path_args[:3])}"
    return False, ""


def _audit_single_done_card(
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    all_cards: dict[str, epic_mod.Card],
    stale_uids: set[str],
    pol: dict[str, Any],
    *,
    skeptic_by: str | None = None,
    auditor_model_family: str | None = None,
    auditor_tool: str | None = None,
    skip_cross_model: bool = False,
    notices_out: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    defects: list[dict[str, Any]] = []
    sk_cfg = pol.get("skeptic") or DEFAULT_SKEPTIC_CONFIG
    repo_root = ep.repo_root or ep.root
    uid = f"{ep.name}/{card.id}"
    upstream_locked_set = set(pol.get("upstream_locked_true") or ())
    cm_upstream_locked = "skeptic.require_different_model_family" in upstream_locked_set

    cm = evaluate_card_cross_model_attribution(
        card,
        sk_cfg=sk_cfg,
        skeptic_by=skeptic_by,
        auditor_model_family=auditor_model_family,
        auditor_tool=auditor_tool,
        skip_cross_model=skip_cross_model,
        upstream_locked=cm_upstream_locked,
    )
    worker_agents = cm["worker_agents"]
    auditor = cm["auditor"]
    matched_worker = cm["matched_worker_agent"]

    # 0. Optional independent-agent / cross-model separation check
    if sk_cfg.get("require_different_agent", False):
        pref_model = str(sk_cfg.get("preferred_model") or card.opt("reviewer_model") or "").strip()
        model_hint = f" (preferred model: {pref_model})" if pref_model else ""
        if not auditor:
            defects.append(
                {
                    "code": "self_audit_not_allowed",
                    "severity": "high",
                    "message": (
                        f"Card {card.id} requires an independent skeptic auditor "
                        f"(skeptic.require_different_agent is true), but no auditor identity was provided{model_hint}."
                    ),
                }
            )
        elif cm["same_agent"]:
            defects.append(
                {
                    "code": "self_audit_not_allowed",
                    "severity": "high",
                    "message": (
                        f"Skeptic auditor {auditor!r} matches card worker agent {matched_worker!r} "
                        f"(skeptic.require_different_agent is true); dispatch an independent agent or model{model_hint}."
                    ),
                }
            )

    # 0b. Cross-model Writer != Auditor gate & model allowlists
    writer_family = cm["writer_family"]
    auditor_family = cm["auditor_family"]
    raw_writer_model = cm["raw_writer_model"]
    raw_auditor_model = cm["raw_auditor_model"]
    has_writer_family = cm["has_writer_family"]
    has_auditor_family = cm["has_auditor_family"]
    conflict_details = cm["conflict_details"]
    same_family = cm["same_family"]
    cm_verdict = cm["cm_verdict"]

    hint = _recommend_auditor_hint(writer_family, sk_cfg)
    if cm_verdict == "deny_skip_locked":
        defects.append(
            {
                "code": "skip_cross_model_denied",
                "severity": "high",
                "message": (
                    f"Cannot bypass cross-model audit on {card.id} via --skip-cross-model: "
                    f"skeptic.require_different_model_family is locked by Master/Parent Policy."
                ),
            }
        )
    elif cm_verdict == "deny_missing_metadata":
        missing_parts = []
        if not has_writer_family:
            missing_parts.append("writer_model_family")
        if not has_auditor_family:
            missing_parts.append("auditor_model_family")
        defects.append(
            {
                "code": "missing_model_family_metadata",
                "severity": "high",
                "message": (
                    f"Card {card.id} requires cross-model audit (skeptic.require_different_model_family is true), "
                    f"but missing/unknown {', '.join(missing_parts)}{hint}."
                ),
            }
        )
    elif cm_verdict == "deny_attestation_conflict":
        defects.append(
            {
                "code": "cross_model_attestation_conflict",
                "severity": "high",
                "message": (
                    f"Cross-model attestation conflict on {card.id}: {'; '.join(conflict_details)}."
                ),
            }
        )
    elif cm_verdict == "deny_same_model_family":
        disp_fam = writer_family if writer_family != "unknown" else raw_writer_model
        defects.append(
            {
                "code": "same_model_family_denied",
                "severity": "high",
                "message": (
                    f"Writer and Auditor share model family {disp_fam!r} on {card.id} "
                    f"(skeptic.require_different_model_family is true){hint}."
                ),
            }
        )
    elif cm_verdict == "bypass_disabled" and notices_out is not None:
        if same_family or cm["same_agent"] or (not has_auditor_family and not auditor):
            notices_out.append(
                {
                    "uid": uid,
                    "card_id": card.id,
                    "code": "same_model_self_audit",
                    "notice": "Same-Model Self-Audit",
                    "writer_model_family": writer_family if writer_family != "unknown" else (raw_writer_model or None),
                    "auditor_model_family": auditor_family if auditor_family != "unknown" else (raw_auditor_model or None),
                }
            )

    allowed_writers = cm["allowed_writers"]
    if allowed_writers and not cm["writer_allowed"]:
        defects.append(
            {
                "code": "disallowed_writer_model",
                "severity": "high",
                "message": (
                    f"Writer model {raw_writer_model or writer_family!r} on {card.id} is not in "
                    f"skeptic.allowed_writer_models ({', '.join(allowed_writers)})."
                ),
            }
        )
    allowed_auditors = cm["allowed_auditors"]
    if allowed_auditors and not cm["auditor_allowed"]:
        defects.append(
            {
                "code": "disallowed_auditor_model",
                "severity": "high",
                "message": (
                    f"Auditor model {raw_auditor_model or auditor_family!r} on {card.id} is not in "
                    f"skeptic.allowed_auditor_models ({', '.join(allowed_auditors)})."
                ),
            }
        )

    # 1. Open dependency check
    for dep in card.deps:
        dc = all_cards.get(dep)
        if dc is not None and not dc.error and dc.status not in ("done", "moved"):
            defects.append(
                {
                    "code": "done_with_open_dependency",
                    "severity": "high",
                    "message": f"Card {card.id} is marked done while dependency {dep} is still {dc.status!r}.",
                }
            )

    # 2. Acceptance criteria satisfied
    acc_text = (epic_mod.section_text(card.body, "Acceptance") or "").strip()
    if sk_cfg.get("require_acceptance_section", True):
        if not acc_text or _NON_EMPTY_PLACEHOLDER_RE.fullmatch(acc_text):
            defects.append(
                {
                    "code": "missing_acceptance_criteria",
                    "severity": "medium",
                    "message": f"Card {card.id} has empty or placeholder ## Acceptance criteria.",
                }
            )
    if _UNCHECKED_BOX_RE.search(acc_text):
        defects.append(
            {
                "code": "unchecked_acceptance_box",
                "severity": "high",
                "message": f"Card {card.id} still has unchecked '- [ ]' items in ## Acceptance.",
            }
        )

    # 3. Remaining section closed
    rem_text = (epic_mod.section_text(card.body, "Remaining") or "").strip()
    if rem_text:
        if _UNCHECKED_BOX_RE.search(rem_text):
            defects.append(
                {
                    "code": "unclosed_remaining_items",
                    "severity": "high",
                    "message": f"Card {card.id} still has unchecked '- [ ]' items in ## Remaining.",
                }
            )
        else:
            open_bullets = [
                ln.strip()
                for ln in rem_text.splitlines()
                if ln.strip().startswith(("-", "*"))
                and not _NON_EMPTY_PLACEHOLDER_RE.fullmatch(ln.strip().lstrip("-* ").strip())
            ]
            if open_bullets:
                defects.append(
                    {
                        "code": "unclosed_remaining_items",
                        "severity": "medium",
                        "message": f"Card {card.id} still lists {len(open_bullets)} open item(s) under ## Remaining.",
                    }
                )

    # 4. Fresh non-stale evidence & verification receipt inspection
    import cns_proof as _eos_proof
    import cns_security as _eos_security

    ev_list = card.lst("evidence")
    missing_ev: list[str] = []
    present_local_ev: list[tuple[str, Path]] = []
    parsed_receipts: list[tuple[str, Path, dict[str, Any]]] = []
    mirror_loaded = False
    mirror_present = False
    mirror_rows: dict[str, dict[str, Any]] = {}
    mirror_err: str | None = None
    card_owns = cns_board.normalize_owned_paths(card.lst("owns_paths"))
    live_owned_sha: str | None = None
    live_owned_sha_computed = False

    for raw_ev in ev_list:
        cand = epic_mod.parse_evidence_ref(raw_ev)
        if not cand:
            continue
        res_p = epic_mod.resolve_evidence_path(ep, cand, repo_root=Path(repo_root))
        if res_p is None:
            missing_ev.append(cand)
        else:
            present_local_ev.append((cand, res_p))
            if res_p.is_file() and res_p.suffix == ".log":
                rec = _eos_proof.parse_verify_receipt(
                    res_p,
                    cand,
                    card.evidence_hashes.get(cand),
                    expected_card_id=card.id,
                    expected_epic_name=ep.name,
                    repo_root=Path(repo_root),
                )
                if rec is not None:
                    parsed_receipts.append((cand, res_p, rec))
                    if rec.get("card_matches") is False:
                        defects.append(
                            {
                                "code": "spoofed_verification_receipt",
                                "severity": "high",
                                "message": (
                                    f"Verification receipt {cand} targets card {rec.get('card_id')!r}, "
                                    f"expected {card.id!r}."
                                ),
                            }
                        )
                    if rec.get("epic_matches") is False:
                        defects.append(
                            {
                                "code": "spoofed_verification_receipt",
                                "severity": "high",
                                "message": (
                                    f"Verification receipt {cand} targets epic {rec.get('epic_name')!r}, "
                                    f"expected {ep.name!r}."
                                ),
                            }
                        )
                    if rec.get("status") != "PASS" or rec.get("exit_code") != 0:
                        defects.append(
                            {
                                "code": "failed_verification_receipt",
                                "severity": "high",
                                "message": (
                                    f"Verification receipt {cand} recorded status={rec.get('status')} "
                                    f"exit code {rec.get('exit_code')}; re-run verification until it exits 0."
                                ),
                            }
                        )
                    dur_val = rec.get("duration_s")
                    if rec.get("duration_invalid") or (
                        dur_val is not None and (not math.isfinite(dur_val) or dur_val < 0.0)
                    ):
                        defects.append(
                            {
                                "code": "invalid_verification_receipt",
                                "severity": "high",
                                "message": f"Verification receipt {cand} has invalid or negative Duration (s).",
                            }
                        )
                    elif rec.get("receipt_schema") == "v2" and dur_val is None:
                        defects.append(
                            {
                                "code": "invalid_verification_receipt",
                                "severity": "high",
                                "message": f"v2 verification receipt {cand} is missing Duration (s).",
                            }
                        )
                    if cand in card.evidence_hashes and not rec.get("hash_matches"):
                        defects.append(
                            {
                                "code": "stale_verification_receipt",
                                "severity": "high",
                                "message": f"Verification receipt {cand} SHA-256 does not match card evidence_hashes.",
                            }
                        )
                    rec_owned_sha = rec.get("owned_files_sha256")
                    if rec_owned_sha:
                        if not live_owned_sha_computed:
                            live_owned_sha = _eos_proof.compute_owned_files_sha256(
                                Path(repo_root),
                                card_owns,
                            )
                            live_owned_sha_computed = True
                        if live_owned_sha and rec_owned_sha != live_owned_sha:
                            defects.append(
                                {
                                    "code": "stale_verification_receipt",
                                    "severity": "high",
                                    "message": (
                                        f"Verification receipt {cand} Owned Files SHA-256 ({rec_owned_sha[:19]}) "
                                        f"does not match live owned files ({live_owned_sha[:19]})."
                                    ),
                                }
                            )
                    elif rec.get("receipt_schema") == "v2":
                        defects.append(
                            {
                                "code": "invalid_verification_receipt",
                                "severity": "high",
                                "message": f"v2 verification receipt {cand} is missing Owned Files SHA-256.",
                            }
                        )
                    if not mirror_loaded:
                        mirror_present, mirror_rows, mirror_err = _load_verify_receipts_mirror(Path(repo_root))
                        mirror_loaded = True
                    if mirror_err:
                        defects.append(
                            {
                                "code": "spoofed_verification_receipt",
                                "severity": "high",
                                "message": mirror_err,
                            }
                        )
                    elif mirror_present:
                        r_sha = rec.get("sha256")
                        mrow = mirror_rows.get(r_sha) if r_sha else None
                        if mrow is not None:
                            if (
                                mrow.get("card_id") != card.id
                                or mrow.get("epic") != ep.name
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
                                defects.append(
                                    {
                                        "code": "spoofed_verification_receipt",
                                        "severity": "high",
                                        "message": f"Verification receipt {cand} mismatches .eos-local/verify_receipts.jsonl mirror.",
                                    }
                                )
                        elif rec.get("receipt_schema") == "v2":
                            defects.append(
                                {
                                    "code": "spoofed_verification_receipt",
                                    "severity": "high",
                                    "message": (
                                        f"v2 verification receipt {cand} [{str(r_sha or '')[:19]}] "
                                        f"was not recorded in .eos-local/verify_receipts.jsonl."
                                    ),
                                }
                            )
    if parsed_receipts:
        ri_orch = _eos_proof.check_receipt_integrity(
            Path(repo_root),
            ep,
            card,
            strict=True,
            require_hashes=False,
            require_head_match=False,
            check_mirror=True,
            check_live_owned_sha=True,
            enforce_v2_fields=True,
            epic_mod=epic_mod,
        )
        if ri_orch.get("receipt_or_hash_mutated_from_base"):
            for mut_item in ri_orch.get("forged_or_mutated_receipts") or []:
                defects.append(
                    {
                        "code": "spoofed_verification_receipt",
                        "severity": "high",
                        "message": str(mut_item.get("reason") or "Verification receipt was mutated relative to base."),
                    }
                )
    if missing_ev:
        defects.append(
            {
                "code": "missing_evidence_artifact",
                "severity": "high",
                "message": f"Declared evidence file(s) missing on disk: {', '.join(missing_ev[:5])}",
            }
        )
    if sk_cfg.get("require_fresh_evidence", True) and uid in stale_uids:
        defects.append(
            {
                "code": "stale_evidence",
                "severity": "high",
                "message": f"Evidence for {uid} is flagged stale by repository SHA-256 content/path audit.",
            }
        )
    if sk_cfg.get("require_evidence_files", False):
        ev_hashes_map = card.evidence_hashes
        has_hashed_local = any(cand in ev_hashes_map for cand, _p in present_local_ev)
        if not present_local_ev or not has_hashed_local or uid in stale_uids:
            defects.append(
                {
                    "code": "missing_evidence_files",
                    "severity": "high",
                    "message": (
                        f"Card {card.id} has no fresh hashed local evidence artifact on disk "
                        f"(skeptic.require_evidence_files is true); prose summaries alone are insufficient — "
                        f"attach real evidence or run `epic.py verify {card.id} --epic {ep.display(ep.root)} -- <cmd>`."
                    ),
                }
            )

    # 4b. Consumer-E2E Anti-Spoofing & Mocked-Only Verification Gate + Holdout Scenarios
    card_tags = {str(t).strip().lower() for t in card.lst("tags")}
    has_milestone_tag = bool(card_tags & _MILESTONE_E2E_TAGS)
    card_kind = str(card.opt("kind") or "").strip().lower()
    boundary_hits = [p for p in card_owns if _is_consumer_boundary_path(p)]
    is_docs_only_owns = bool(card_owns) and all(
        _eos_security.is_doc_or_spec_path(p, repo_root=repo_root) for p in card_owns
    )
    is_pure_unit_utility = bool(card_owns) and not boundary_hits
    e2e_exempt = (not has_milestone_tag) and (
        card_kind == "chore" or is_docs_only_owns or is_pure_unit_utility
    )
    enforce_consumer_e2e = (bool(sk_cfg.get("require_consumer_e2e", False)) or has_milestone_tag) and not e2e_exempt

    passing_receipt_pairs = [
        (cand, res_p, rec)
        for cand, res_p, rec in parsed_receipts
        if rec.get("status") == "PASS"
        and rec.get("exit_code") == 0
        and rec.get("card_matches") is not False
        and rec.get("epic_matches") is not False
        and rec.get("holdout_gate") != "FAIL"
    ]

    if enforce_consumer_e2e:
        if not passing_receipt_pairs:
            defects.append(
                {
                    "code": "missing_consumer_e2e_receipt",
                    "severity": "high",
                    "message": (
                        f"Card {card.id} requires a passing `epic.py verify` receipt "
                        f"(skeptic.require_consumer_e2e or milestone/e2e tag)."
                    ),
                }
            )
        else:
            non_trivial = [
                (cand, res_p, rec)
                for cand, res_p, rec in passing_receipt_pairs
                if not _is_trivial_or_noop_receipt(rec, res_p)[0]
            ]
            if not non_trivial:
                _, reason_nt = _is_trivial_or_noop_receipt(passing_receipt_pairs[0][2], passing_receipt_pairs[0][1])
                defects.append(
                    {
                        "code": "trivial_or_noop_verification",
                        "severity": "high",
                        "message": (
                            f"Card {card.id} verification used a trivial or no-op command ({reason_nt}); "
                            f"run real consumer/integration tests via `epic.py verify`."
                        ),
                    }
                )
            elif boundary_hits:
                real_e2e = [
                    (cand, res_p, rec)
                    for cand, res_p, rec in non_trivial
                    if not _is_mocked_only_receipt(rec)[0]
                ]
                if not real_e2e:
                    _, reason_mk = _is_mocked_only_receipt(non_trivial[0][2])
                    defects.append(
                        {
                            "code": "mocked_only_verification",
                            "severity": "high",
                            "message": (
                                f"Card {card.id} touches consumer CLI/API/UI boundaries ({', '.join(boundary_hits[:3])}) "
                                f"but only verified with filtered/mocked unit runs ({reason_mk})."
                            ),
                        }
                    )

    # 4c. Holdout Verification Scenarios (D-20261209-02)
    try:
        eff_repo_cfg = epic_mod._effective_repo_config(Path(repo_root))
    except Exception:
        eff_repo_cfg = {}
    holdout_cfg = _eos_security.load_holdout_config(eff_repo_cfg)
    holdout_paths = list(holdout_cfg.get("paths") or [])
    has_holdout_tag = "holdout-gated" in card_tags
    holdout_required = bool(
        has_holdout_tag or (bool(holdout_cfg.get("require_on_milestone")) and has_milestone_tag)
    )
    if holdout_paths and (holdout_required or any(rec.get("holdout_gate") == "PASS" for _c, _p, rec in parsed_receipts)):
        mod_holdouts = _eos_security.find_modified_holdout_paths(Path(repo_root), holdout_paths)
        if mod_holdouts:
            defects.append(
                {
                    "code": "holdout_tampering_detected",
                    "severity": "high",
                    "message": (
                        f"Holdout scenario path(s) were modified ({', '.join(mod_holdouts[:5])}); "
                        f"holdout paths are read-only for coding workers."
                    ),
                }
            )
    if holdout_required:
        has_holdout_pass = any(
            rec.get("holdout_gate") == "PASS"
            and (cand not in card.evidence_hashes or bool(rec.get("hash_matches")))
            for cand, _p, rec in passing_receipt_pairs
        )
        if not has_holdout_pass:
            defects.append(
                {
                    "code": "missing_holdout_gate_pass",
                    "severity": "high",
                    "message": (
                        f"Card {card.id} requires a passing `epic.py verify --holdout` receipt "
                        f"(Holdout Gate: PASS)."
                    ),
                }
            )

    # 5. Recorded test run / verification signal (or valid non-missing evidence)
    has_fresh_declared_ev = bool(ev_list) and not missing_ev and uid not in stale_uids
    if sk_cfg.get("require_test_run_record", True):
        if not _card_has_test_run_signal(card) and not has_fresh_declared_ev:
            defects.append(
                {
                    "code": "missing_test_run_record",
                    "severity": "high",
                    "message": f"Card {card.id} has no recorded test/verification run in History/Key facts and no declared fresh evidence.",
                }
            )

    return defects


def _resolve_card_stream_context(
    repo_root: Path,
    *,
    ep: epic_mod.Epic | None = None,
    card: epic_mod.Card | None = None,
    stream_id: str | None = None,
) -> dict[str, Any]:
    """Resolve the owning stream entry and 4-layer ``cns_config.resolve_stream_settings`` for an epic/card."""
    root = Path(repo_root).expanduser().resolve()
    owning_stream: dict[str, Any] | None = None
    try:
        all_streams = cns_privacy._load_all_configured_streams(root)
    except Exception:
        all_streams = []

    if ep is not None:
        try:
            owning_stream = cns_privacy._resolve_stream_for_epic(ep.root, root, all_streams)
        except Exception:
            owning_stream = None
        if owning_stream is None:
            try:
                rel_ep = ep.root.resolve().relative_to(root).as_posix().strip("/")
            except Exception:
                rel_ep = ep.root.as_posix().strip("/")
            rel_low = rel_ep.lower()
            if (
                ep.root.name.lower() == "inbox"
                or "/.eos-local/private/inbox" in f"/{rel_low}"
                or rel_low.startswith("internal/private/inbox")
            ):
                owning_stream = {"id": "inbox", "kind": "triage_inbox", "private": True}
            elif rel_low.startswith("specs/streams/"):
                parts = rel_low.split("/")
                sid_guess = parts[2] if len(parts) >= 3 else "streams"
                sk_guess = (
                    "standing_stream"
                    if sid_guess in cns_config.NON_CODE_STANDING_STREAM_IDS
                    else "delivery_epic"
                )
                owning_stream = {"id": sid_guess, "kind": "epic_stream", "stream_kind": sk_guess}
            elif rel_low.startswith("specs/") or rel_low == "specs" or ep.root.resolve() == root:
                owning_stream = {"id": "epics", "kind": "epics_dir"}

    # Allow card.stream only when epic did NOT resolve to a delivery_epic (anti-spoofing)
    if owning_stream is None:
        raw_sid = str(stream_id or (card.opt("stream") if card is not None else "") or "").strip()
        if raw_sid:
            for item in all_streams:
                if isinstance(item, dict) and str(item.get("id") or "").strip().lower() == raw_sid.lower():
                    owning_stream = dict(item)
                    break
            if owning_stream is None:
                owning_stream = raw_sid  # type: ignore[assignment]

    try:
        resolved = cns_config.resolve_stream_settings(owning_stream or "epics", repo_root=root)
    except Exception:
        resolved = {
            "stream_id": "epics",
            "stream_kind": "delivery_epic",
            "skeptic_policy": "inherit",
            "card_id_prefix": None,
            "human_fast_trash": False,
            "auto_dispatch": True,
            "private": False,
            "source_scope": "tracked",
        }
    return {
        "stream_entry": owning_stream if isinstance(owning_stream, dict) else None,
        "stream_settings": resolved,
    }


def detect_card_code_touching(
    repo_root: Path | str,
    *,
    ep: epic_mod.Epic | None = None,
    card: epic_mod.Card | None = None,
    stream_entry: dict[str, Any] | None = None,
    check_git_diff: bool = True,
) -> dict[str, Any]:
    """Mechanical non-overridable guard detecting code-touching cards or non-`_eos/` git diffs."""
    root = Path(repo_root).expanduser().resolve()
    reasons: list[str] = []

    norm_owns = cns_board.normalize_owned_paths(card.lst("owns_paths")) if card is not None else []
    code_owns = [p for p in norm_owns if not cns_security.is_doc_or_spec_path(p, repo_root=root)]
    if code_owns:
        reasons.append(f"non_empty_code_owns_paths:{','.join(code_owns[:3])}")

    diff_outside_stream_eos: list[str] = []
    if check_git_diff and cns_worktree.resolve_git_common_dir(root) is not None:
        stream_eos_prefixes: list[str] = []
        if ep is not None:
            try:
                ep_eos_res = ep.eos.resolve()
                if ep_eos_res.is_relative_to(root):
                    stream_eos_prefixes.append(ep_eos_res.relative_to(root).as_posix().strip("/"))
            except Exception:
                pass
        if isinstance(stream_entry, dict):
            for sp in cns_config._normalized_stream_rel_paths(stream_entry):
                stream_eos_prefixes.append(f"{sp.strip('/')}/_eos")

        def _is_ignored_or_stream_eos(rel_p: str) -> bool:
            norm = cns_board.normalize_owned_path(rel_p)
            if not norm:
                return True
            if norm.endswith(("/.cns.lock", "/.eos.lock")) or norm in (".cns.lock", ".eos.lock"):
                return True
            if any(
                norm == d or norm.startswith(d + "/")
                for d in (".cns-local", ".cns-board", ".cns-site", ".cns-chat", ".eos-local", ".eos-board", ".eos-site", ".eos-chat", ".git")
            ):
                return True
            if stream_eos_prefixes and any(norm == pfx or norm.startswith(pfx + "/") for pfx in stream_eos_prefixes):
                return True
            return "/_cns/" in f"/{norm}" or "/_eos/" in f"/{norm}" or norm.startswith(("_cns/", "_eos/"))

        wt_dir: Path = root
        if card is not None and card.opt("worktree"):
            resolved_wt = _validate_worktree_path(root, card.opt("worktree"))
            if resolved_wt is not None:
                wt_dir = resolved_wt
        try:
            st_proc = subprocess.run(
                ["git", "-C", str(wt_dir), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
            )
            if st_proc.returncode == 0:
                for raw in st_proc.stdout.splitlines():
                    if len(raw) < 4:
                        continue
                    entry = raw[3:].strip()
                    if " -> " in entry:
                        entry = entry.split(" -> ", 1)[1].strip()
                    if entry.startswith('"') and entry.endswith('"'):
                        entry = entry[1:-1]
                    norm = cns_board.normalize_owned_path(entry)
                    if norm and not _is_ignored_or_stream_eos(norm) and norm not in diff_outside_stream_eos:
                        diff_outside_stream_eos.append(norm)
        except (OSError, subprocess.SubprocessError):
            pass

        if card is not None and card.opt("branch"):
            safe_br = _validate_git_ref(card.opt("branch"))
            if safe_br is not None:
                try:
                    br_proc = subprocess.run(
                        ["git", "-C", str(root), "diff", "--name-only", f"HEAD...{safe_br}", "--"],
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=5,
                    )
                    if br_proc.returncode == 0:
                        for raw in br_proc.stdout.splitlines():
                            norm = cns_board.normalize_owned_path(raw)
                            if norm and not _is_ignored_or_stream_eos(norm) and norm not in diff_outside_stream_eos:
                                diff_outside_stream_eos.append(norm)
                except (OSError, subprocess.SubprocessError):
                    pass

    if diff_outside_stream_eos:
        reasons.append(f"git_diff_outside_stream_eos:{','.join(diff_outside_stream_eos[:3])}")

    return {
        "code_touching": bool(code_owns or diff_outside_stream_eos),
        "code_owns": code_owns,
        "diff_outside_stream_eos": diff_outside_stream_eos,
        "reasons": reasons,
    }


def effective_skeptic_policy(
    repo_root: Path | str,
    *,
    epic: epic_mod.Epic | Path | str | None = None,
    card: epic_mod.Card | None = None,
    stream_id: str | None = None,
    policy: dict[str, Any] | None = None,
    master_policy_path: Path | str | None = None,
    check_git_diff: bool = True,
) -> dict[str, Any]:
    """Compute stream-scoped Skeptic QA policy with non-overridable code-touching & tag-escalation guards."""
    root = Path(repo_root).expanduser().resolve()
    pol = policy if policy is not None else effective_policy(root, master_policy_path=master_policy_path)
    sk_cfg = dict(pol.get("skeptic") or DEFAULT_SKEPTIC_CONFIG)

    ep_obj: epic_mod.Epic | None = None
    if isinstance(epic, epic_mod.Epic):
        ep_obj = epic
    elif epic is not None:
        try:
            ep_obj = _resolve_target_epics(root, epic)[0]
        except Exception:
            ep_obj = None

    s_ctx = _resolve_card_stream_context(root, ep=ep_obj, card=card, stream_id=stream_id)
    s_settings = dict(s_ctx["stream_settings"])
    s_entry = s_ctx["stream_entry"]

    scope = str(sk_cfg.get("scope") or "delivery_epics").strip().lower()
    if scope not in VALID_SKEPTIC_SCOPES:
        scope = "delivery_epics"
    stream_kind = str(s_settings.get("stream_kind") or "delivery_epic").strip().lower()
    stream_skeptic_policy = str(s_settings.get("skeptic_policy") or "inherit").strip().lower()

    is_ledger = bool(card is not None and epic_mod.is_ledger_card(card, repo_root=root))
    ct = detect_card_code_touching(
        root,
        ep=ep_obj,
        card=card,
        stream_entry=s_entry,
        check_git_diff=check_git_diff,
    )
    code_touching = bool(ct["code_touching"])

    card_tags = {str(t).strip().lower() for t in card.lst("tags")} if card is not None else set()
    escalation_tags = sorted(card_tags & _SKEPTIC_ESCALATION_TAGS)

    require_cross_model = bool(sk_cfg.get("require_different_model_family", False))
    global_auto_on_done = bool(sk_cfg.get("auto_on_done", False)) or require_cross_model
    upstream_locked_set = set(pol.get("upstream_locked_true") or ())
    locked_keys = [
        k
        for k in ("skeptic.auto_on_done", "skeptic.require_different_model_family")
        if k in upstream_locked_set
    ]
    upstream_locked = bool(locked_keys)
    lock_even_for_human = bool(sk_cfg.get("lock_even_for_human", False))
    allow_mandated_orch = bool(sk_cfg.get("allow_mandated_orchestrator_override", False)) and not lock_even_for_human

    # Note: card front-matter relaxation (e.g. kind: chore or tags: [skip-skeptic]) is strictly ignored;
    # escalation tags (milestone, security, skeptic-required, holdout-gated) may only tighten rigor.
    effective_auto_on_done = False
    skip_reason: str | None = None

    if stream_skeptic_policy == "require":
        effective_auto_on_done = True
    elif "skeptic-required" in escalation_tags:
        effective_auto_on_done = True
    elif not global_auto_on_done:
        effective_auto_on_done = False
        skip_reason = "global_disabled"
    elif code_touching or escalation_tags:
        effective_auto_on_done = True
    elif scope == "all":
        effective_auto_on_done = True
    elif scope == "code_cards":
        effective_auto_on_done = False
        skip_reason = "scope_code_cards_non_code"
    elif stream_kind == "delivery_epic":
        # Non-overridable guard: delivery_epic streams never qualify for stream-skip or ledger-skip.
        effective_auto_on_done = True
    elif stream_skeptic_policy in ("skip_non_code", "skip"):
        effective_auto_on_done = False
        skip_reason = f"stream_policy:{stream_skeptic_policy}"
    elif is_ledger:
        effective_auto_on_done = False
        skip_reason = "ledger_stage_non_code"
    else:
        effective_auto_on_done = True

    return {
        "effective_auto_on_done": effective_auto_on_done,
        "global_auto_on_done": global_auto_on_done,
        "require_cross_model": require_cross_model,
        "scope": scope,
        "stream_id": str(s_settings.get("stream_id") or ""),
        "stream_kind": stream_kind,
        "stream_skeptic_policy": stream_skeptic_policy,
        "is_ledger_card": is_ledger,
        "code_touching": code_touching,
        "code_touching_reasons": list(ct["reasons"]),
        "code_owns": list(ct["code_owns"]),
        "diff_outside_stream_eos": list(ct["diff_outside_stream_eos"]),
        "escalation_tags": escalation_tags,
        "skip_reason": skip_reason,
        "upstream_locked": upstream_locked,
        "locked_keys": locked_keys,
        "lock_even_for_human": lock_even_for_human,
        "allow_mandated_orchestrator_override": allow_mandated_orch,
        "reopen_on_defect": bool(sk_cfg.get("reopen_on_defect", True)),
        "skeptic": sk_cfg,
        "policy": pol,
    }


def check_mandated_orchestrator_skeptic_override(
    repo_root: Path | str,
    *,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    actor_id: str,
    override_reason: str | None,
    policy: dict[str, Any] | None = None,
    master_policy_path: Path | str | None = None,
    card_holder: str | None = None,
) -> dict[str, Any]:
    """Verify all 4 mechanical proofs required for a Mandated Orchestrator ``skeptic_override``."""
    root = Path(repo_root).expanduser().resolve()
    pol = policy if policy is not None else effective_policy(root, master_policy_path=master_policy_path)
    sk_cfg = dict(pol.get("skeptic") or DEFAULT_SKEPTIC_CONFIG)
    clean_actor = str(actor_id or "").strip()
    clean_reason = str(override_reason or "").strip()
    leader_type = str(pol.get("leader_type") or "human").strip().lower()
    leader_id = str(pol.get("leader_id") or "").strip()

    failures: list[str] = []
    # Proof 1: Repo/policy opt-in & not locked for human
    if bool(sk_cfg.get("lock_even_for_human", False)):
        failures.append("lock_even_for_human_true")
    if not bool(sk_cfg.get("allow_mandated_orchestrator_override", False)):
        failures.append("allow_mandated_orchestrator_override_false")

    # Proof 2: Non-empty reason
    if not clean_reason:
        failures.append("missing_override_reason")

    # Proof 3: Orchestrator != card writer / holder
    writer_and_holders: list[str] = []
    for cand in (
        card_holder,
        card.opt("agent"),
        card.opt("completed_by"),
        card.opt("writer_agent"),
        *epic_mod.agent_ids_in_history(card),
    ):
        cw = str(cand or "").strip()
        if cw and cw.lower() not in {x.lower() for x in writer_and_holders}:
            writer_and_holders.append(cw)
    if not clean_actor or any(clean_actor.lower() == wh.lower() for wh in writer_and_holders):
        failures.append("orchestrator_is_card_writer_or_holder")

    # Proof 4: Human-activated mandates.yaml allow rule for action=skeptic_override matching leader_id
    if leader_type != "agent" or not leader_id or clean_actor.lower() != leader_id.lower():
        failures.append("actor_not_configured_orchestrator_leader")
    else:
        mandates_file = cns_config.resolve_runtime_file(root, "mandates.yaml")
        if not mandates_file.is_file() or mandates_file.is_symlink():
            failures.append("missing_human_activated_mandates_yaml")
        elif not cns_mandates.is_governance_configured(root):
            failures.append("governance_not_configured")
        else:
            try:
                gov = cns_mandates.load_effective_governance(root, master_policy_path=master_policy_path)
                if gov.get("fail_closed") or gov.get("errors"):
                    failures.append("governance_fail_closed")
                elif gov.get("all_human"):
                    failures.append("governance_all_human_active")
                elif gov.get("shadow_mode"):
                    failures.append("governance_shadow_mode")
                else:
                    ctx = {
                        "action": "skeptic_override",
                        "actor": clean_actor,
                        "leader_id": leader_id,
                        "epic": ep.name,
                        "card_id": card.id,
                        "stage": card.stage,
                        "stream": str(card.opt("stream") or ""),
                        "autonomous": True,
                        "mutating": True,
                        "human_approved": False,
                        "cosign_present": False,
                    }
                    m_res = cns_mandates.evaluate_policy(root, ctx, master_policy_path=master_policy_path)
                    matched_allow = any(
                        str(mr.get("verdict") or "").lower() == "allow"
                        for mr in (m_res.get("matched_rules") or [])
                    )
                    if (
                        m_res.get("gate_decision") != "execute_allowed"
                        or m_res.get("blocked")
                        or m_res.get("constitutional_wall")
                        or not matched_allow
                    ):
                        failures.append("no_matching_mandates_allow_rule")
            except Exception:
                failures.append("mandates_evaluation_error")

    return {
        "allowed": len(failures) == 0,
        "failures": failures,
        "leader_id": leader_id,
        "actor": clean_actor,
    }


def preview_card_skeptic_defects(
    repo_root: Path | str,
    ep: epic_mod.Epic,
    card: epic_mod.Card,
    *,
    proposed_meta: dict[str, Any],
    skeptic_by: str | None = None,
    auditor_model_family: str | None = None,
    auditor_tool: str | None = None,
    skip_cross_model: bool = False,
    rehash_evidence: bool = False,
    policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run ``_audit_single_done_card`` in memory BEFORE mutating card status to ``done``."""
    root = Path(repo_root).expanduser().resolve()
    pol = policy if policy is not None else effective_policy(root)
    sk_cfg = dict(pol.get("skeptic") or DEFAULT_SKEPTIC_CONFIG)
    cards, _ = epic_mod.load_cards(ep)

    merged_meta = dict(card.meta)
    for mk, mv in proposed_meta.items():
        if mv is None:
            merged_meta.pop(mk, None)
        else:
            merged_meta[mk] = mv
    merged_meta["status"] = "done"
    proposed_card = epic_mod.Card(
        path=card.path,
        meta=merged_meta,
        body=card.body,
        error=card.error,
    )

    try:
        stale_items = streams_mod.scan_repo_stale_evidence(
            root,
            config_path=cns_config.resolve_repo_config_file(root),
            epic_mod=epic_mod,
        )
    except Exception:
        stale_items = []
    stale_uids = {str(it.get("uid") or "") for it in stale_items if it.get("uid")}
    uid = f"{ep.name}/{card.id}"
    if rehash_evidence:
        stale_uids.discard(uid)

    clean_by = (skeptic_by or "").strip()
    if not clean_by:
        if sk_cfg.get("require_different_agent", False) or sk_cfg.get("require_different_model_family", False):
            auditor = ""
        else:
            auditor = "skeptic-auto"
    else:
        auditor = clean_by

    notices: list[dict[str, Any]] = []
    defects = _audit_single_done_card(
        ep,
        proposed_card,
        cards,
        stale_uids,
        pol,
        skeptic_by=auditor,
        auditor_model_family=auditor_model_family,
        auditor_tool=auditor_tool,
        skip_cross_model=skip_cross_model,
        notices_out=notices,
    )
    return {
        "defects": defects,
        "has_defects": bool(defects),
        "notices": notices,
        "reopen_on_defect": bool(sk_cfg.get("reopen_on_defect", True)),
        "open_bug_on_defect": bool(sk_cfg.get("open_bug_on_defect", True)),
    }


def skeptic_audit(
    repo_root: Path | str,
    *,
    epic: str | Path | None = None,
    apply: bool = False,
    reopen_on_defect: bool | None = None,
    open_bugs: bool | None = None,
    by: str = "skeptic-orchestrator",
    auditor_model_family: str | None = None,
    auditor_tool: str | None = None,
    skip_cross_model: bool = False,
    master_policy_path: Path | str | None = None,
    allow_solo: bool = False,
    card_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Run Skeptical QA audit over ``done`` cards for fresh evidence, acceptance, test runs, and agent/model separation."""
    root = Path(repo_root).expanduser().resolve()
    pol = effective_policy(root, master_policy_path=master_policy_path)
    sk_cfg = pol.get("skeptic") or DEFAULT_SKEPTIC_CONFIG
    skeptic_enabled = bool(
        pol["enabled"]
        or allow_solo
        or sk_cfg.get("enabled", False)
        or sk_cfg.get("auto_on_done", False)
        or sk_cfg.get("require_different_model_family", False)
    )
    if not skeptic_enabled:
        return {
            "ok": True,
            "enabled": False,
            "repo_root": str(root),
            "audited_count": 0,
            "flagged_count": 0,
            "findings": [],
            "reopened_cards": [],
            "bug_cards_created": [],
            "escalations": [],
            "cross_model_notices": [],
            "require_different_agent": bool(sk_cfg.get("require_different_agent", False)),
            "require_different_model_family": bool(sk_cfg.get("require_different_model_family", False)),
            "preferred_model": str(sk_cfg.get("preferred_model") or ""),
        }

    epics = _resolve_target_epics(root, epic)
    try:
        stale_items = streams_mod.scan_repo_stale_evidence(
            root,
            config_path=cns_config.resolve_repo_config_file(root),
            epic_mod=epic_mod,
        )
    except Exception:
        stale_items = []
    stale_uids = {str(it.get("uid") or "") for it in stale_items if it.get("uid")}

    do_reopen = sk_cfg.get("reopen_on_defect", True) if reopen_on_defect is None else bool(reopen_on_defect)
    do_bugs = sk_cfg.get("open_bug_on_defect", True) if open_bugs is None else bool(open_bugs)
    skeptic_auth = action_authority(pol, "skeptic_spot_check")
    bug_auth = action_authority(pol, "regression_bug_card")

    findings: list[dict[str, Any]] = []
    cross_model_notices: list[dict[str, Any]] = []
    audited_count = 0
    reopened_cards: list[dict[str, Any]] = []
    bug_cards_created: list[dict[str, Any]] = []
    escalations: list[dict[str, Any]] = []
    ledger_stages = cns_config.all_ledger_stages(repo_root=root)

    for ep in epics:
        cards, _ = epic_mod.load_cards(ep)
        for cid in sorted(cards, key=lambda x: epic_mod.card_sort_key(x)):
            if card_ids is not None and cid not in card_ids:
                continue
            card = cards[cid]
            if card.error or card.status != "done":
                continue
            eff_card_pol = effective_skeptic_policy(root, epic=ep, card=card, policy=pol)
            if (
                not eff_card_pol["code_touching"]
                and not eff_card_pol["escalation_tags"]
                and eff_card_pol["stream_skeptic_policy"] != "require"
                and eff_card_pol["scope"] != "all"
                and eff_card_pol["stream_kind"] != "delivery_epic"
                and (
                    eff_card_pol["is_ledger_card"]
                    or card.stage in ledger_stages
                    or eff_card_pol["stream_skeptic_policy"] in ("skip_non_code", "skip")
                )
            ):
                continue
            audited_count += 1
            defects = _audit_single_done_card(
                ep,
                card,
                cards,
                stale_uids,
                pol,
                skeptic_by=by,
                auditor_model_family=auditor_model_family,
                auditor_tool=auditor_tool,
                skip_cross_model=skip_cross_model,
                notices_out=cross_model_notices,
            )
            if not defects:
                if apply and sk_cfg.get("require_different_model_family", False) and skip_cross_model:
                    actor_lbl = (by or "").strip() or "local-cli"
                    epic_mod.add_card_comment_epic(
                        ep,
                        card.id,
                        author=actor_lbl,
                        message="[CROSS-MODEL AUDIT SKIPPED] Card passed with --skip-cross-model while require_different_model_family is enabled; requires cross-model review.",
                    )
                elif apply and (auditor_model_family or auditor_tool):
                    epic_mod.record_card_auditor_metadata(
                        ep,
                        card.id,
                        auditor_model_family=auditor_model_family,
                        auditor_tool=auditor_tool,
                    )
                continue
            defect_summary = "; ".join(d["message"] for d in defects)
            finding = {
                "epic": ep.name,
                "epic_path": ep.display(ep.root),
                "card_id": card.id,
                "uid": f"{ep.name}/{card.id}",
                "title": card.title,
                "author": card.opt("created_by") or "",
                "defects": defects,
                "summary": defect_summary,
                "authority": skeptic_auth,
            }
            findings.append(finding)

            if apply:
                if skeptic_auth == "escalate_and_wait":
                    esc = route_escalation(
                        root,
                        "skeptic_spot_check",
                        reason=f"Skeptic QA flagged {ep.name}/{card.id}: {defect_summary}",
                        card_id=card.id,
                        epic=ep.name,
                        details={"defects": defects},
                        master_policy_path=master_policy_path,
                        deliver=apply,
                    )
                    escalations.append(esc)
                    continue

                if do_reopen:
                    auditor_lbl = (by or "").strip() or "skeptic-auto"
                    reopen_note = f"[Skeptic QA ({auditor_lbl}) reopened to todo: {defect_summary}]"
                    epic_mod.set_status(ep, card.id, "todo", note=reopen_note, clear_agent=bool(card.opt("agent")))
                    epic_mod.add_card_comment_epic(
                        ep,
                        card.id,
                        author=auditor_lbl,
                        message=f"Skeptic QA reopened card from done -> todo. Defects: {defect_summary}",
                    )
                    reopened_cards.append(
                        {"epic": ep.name, "card_id": card.id, "new_status": "todo", "defects": defects}
                    )

                if do_bugs and bug_auth in ("auto_decide", "decide_and_notify"):
                    with epic_mod.epic_lock(ep):
                        cur_cards, _ = epic_mod.load_cards(ep)
                        bug_id = epic_mod._next_card_id_unlocked(ep, "BUG", cards=cur_cards, repo_root=root)
                        bug_path = epic_mod.new_card(
                            ep,
                            bug_id,
                            f"Skeptic QA defect on {card.id}: {defects[0]['code']}",
                            "BUG",
                            scope=f"Skeptic QA audit found corner-cut defect(s) on {card.id}:\n- "
                            + "\n- ".join(d["message"] for d in defects),
                            kind="bug",
                            severity="P1",
                            related=[card.id],
                            tags=["skeptic-qa", "regression"],
                            _locked=True,
                            auto_approve_dangerous=False,
                        )
                        bug_cards_created.append(
                            {
                                "epic": ep.name,
                                "bug_id": bug_id,
                                "related_card": card.id,
                                "path": ep.display(bug_path),
                            }
                        )

    if apply and findings and skeptic_auth == "decide_and_notify":
        try:
            cns_board.post_message(
                root,
                from_agent=(by or "").strip() or "skeptic-auto",
                to=f"@{pol['root_human_handle']}",
                kind="warning",
                priority="high",
                message=f"Skeptic QA flagged {len(findings)} done card(s); reopened {len(reopened_cards)}.",
                update_presence=False,
            )
        except Exception:
            pass

    return {
        "ok": True,
        "enabled": True,
        "repo_root": str(root),
        "audited_count": audited_count,
        "flagged_count": len(findings),
        "clean": len(findings) == 0,
        "findings": findings,
        "reopened_cards": reopened_cards,
        "bug_cards_created": bug_cards_created,
        "escalations": escalations,
        "cross_model_notices": cross_model_notices,
        "require_different_agent": bool(sk_cfg.get("require_different_agent", False)),
        "require_different_model_family": bool(sk_cfg.get("require_different_model_family", False)),
        "preferred_model": str(sk_cfg.get("preferred_model") or ""),
    }


def skeptic_audit_card(
    repo_root: Path | str,
    epic_obj: epic_mod.Epic,
    card_id: str,
    *,
    by: str | None = None,
    auditor_model_family: str | None = None,
    auditor_tool: str | None = None,
    skip_cross_model: bool = False,
    apply: bool = True,
    allow_solo: bool = True,
    open_bugs: bool = False,
) -> dict[str, Any]:
    """Run targeted Skeptic QA on a single ``done`` card (used by opt-in ``skeptic.auto_on_done``)."""
    clean_by = (by or "").strip()
    if not clean_by:
        pol = effective_policy(repo_root)
        sk_cfg = pol.get("skeptic") or DEFAULT_SKEPTIC_CONFIG
        if sk_cfg.get("require_different_agent", False) or sk_cfg.get("require_different_model_family", False):
            auditor = ""
        else:
            auditor = "skeptic-auto"
    else:
        auditor = clean_by
    return skeptic_audit(
        repo_root,
        epic=epic_obj.root,
        apply=apply,
        open_bugs=open_bugs,
        by=auditor,
        auditor_model_family=auditor_model_family,
        auditor_tool=auditor_tool,
        skip_cross_model=skip_cross_model,
        allow_solo=allow_solo,
        card_ids={card_id},
    )


def _compute_git_blast_radius(repo_root: Path, branch: str | None, worktree: str | None) -> int | None:
    try:
        if worktree and str(worktree).strip():
            wt_dir = _validate_worktree_path(repo_root, worktree)
            if wt_dir is None:
                return None
            proc = subprocess.run(
                ["git", "-C", str(wt_dir), "diff", "--numstat", "HEAD"],
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
            )
        elif branch:
            safe_branch = _validate_git_ref(branch)
            if safe_branch is None:
                return None
            proc = subprocess.run(
                ["git", "-C", str(repo_root), "diff", "--numstat", f"HEAD...{safe_branch}", "--"],
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
            )
        else:
            return None
        if proc.returncode != 0:
            return None
        total = 0
        for line in proc.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                add_s, del_s = parts[0].strip(), parts[1].strip()
                total += (int(add_s) if add_s.isdigit() else 10) + (int(del_s) if del_s.isdigit() else 10)
        return total
    except Exception:
        return None


def _parse_claim_ts(raw: Any) -> float:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    text = str(raw or "").strip()
    if not text:
        return float("inf")
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
    return float("inf")


ALLOWED_MERGE_DRIVER_BINARIES: frozenset[str] = frozenset({"mergiraf", "git-merge-file"})
DISALLOWED_MERGE_DRIVER_BINARIES: frozenset[str] = frozenset(
    {
        "sh",
        "bash",
        "zsh",
        "dash",
        "ksh",
        "fish",
        "csh",
        "tcsh",
        "cmd",
        "powershell",
        "pwsh",
        "python",
        "python2",
        "python3",
        "node",
        "nodejs",
        "deno",
        "bun",
        "ruby",
        "perl",
        "php",
        "env",
        "eval",
        "exec",
        "xargs",
        "sudo",
        "su",
        "awk",
        "sed",
    }
)


def _has_control_chars_str(val: str) -> bool:
    return any(ord(ch) < 32 or 0x7F <= ord(ch) <= 0x9F for ch in val)


def _fallback_standard_git_merge(
    base_file: Path,
    ours_file: Path,
    theirs_file: Path,
    out_file: Path,
    *,
    reason: str,
    timeout_seconds: float,
    blocked: bool = False,
    driver_error: str | None = None,
) -> dict[str, Any]:
    """Run standard ``git merge-file -p`` 3-way fallback cleanly without shell execution."""
    cmd = ["git", "merge-file", "-p", str(ours_file), str(base_file), str(theirs_file)]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            shell=False,
            timeout=timeout_seconds,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {
            "ok": False,
            "merged": False,
            "conflicts": False,
            "fallback": True,
            "blocked": blocked,
            "driver": "git-merge-file",
            "reason": reason,
            "error": str(exc),
            "driver_error": driver_error,
            "output_path": str(out_file),
        }

    if proc.returncode == 0:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(proc.stdout, encoding="utf-8")
        return {
            "ok": True,
            "merged": True,
            "conflicts": False,
            "fallback": True,
            "blocked": blocked,
            "driver": "git-merge-file",
            "reason": reason,
            "driver_error": driver_error,
            "output_path": str(out_file),
        }
    if 1 <= proc.returncode <= 127:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(proc.stdout, encoding="utf-8")
        return {
            "ok": False,
            "merged": False,
            "conflicts": True,
            "conflict_count": int(proc.returncode),
            "fallback": True,
            "blocked": blocked,
            "driver": "git-merge-file",
            "reason": reason,
            "driver_error": driver_error,
            "output_path": str(out_file),
        }
    return {
        "ok": False,
        "merged": False,
        "conflicts": False,
        "fallback": True,
        "blocked": blocked,
        "driver": "git-merge-file",
        "reason": reason,
        "error": (proc.stderr or proc.stdout or f"git merge-file exited {proc.returncode}").strip(),
        "driver_error": driver_error,
        "output_path": str(out_file),
    }


def run_merge_driver_hook(
    base_path: Path | str,
    ours_path: Path | str,
    theirs_path: Path | str,
    output_path: Path | str,
    *,
    driver_argv: Sequence[str] | None = None,
    repo_trusted: bool = False,
    timeout_seconds: float = 30.0,
) -> dict[str, Any]:
    """Execute an optional allowlisted merge-driver ``argv`` directly (``shell=False``) with safe git fallback.

    NEVER uses ``git -c merge.*.driver=`` or shells/interpreters (``sh``, ``bash``,
    ``zsh``, ``python``, ``node``, ``env``, ``eval``). Falls back cleanly to standard
    3-way ``git merge-file`` when untrusted, missing, disallowed, or on non-zero exit.
    """
    eff_timeout = max(1.0, float(timeout_seconds))
    base_file = Path(base_path).expanduser()
    ours_file = Path(ours_path).expanduser()
    theirs_file = Path(theirs_path).expanduser()
    out_file = Path(output_path).expanduser()

    for lbl, p in (("base", base_file), ("ours", ours_file), ("theirs", theirs_file)):
        if p.is_symlink() or not p.is_file():
            return {
                "ok": False,
                "merged": False,
                "conflicts": False,
                "fallback": True,
                "blocked": True,
                "driver": "none",
                "reason": f"invalid_{lbl}_path",
                "output_path": str(out_file),
            }
    if out_file.is_symlink():
        return {
            "ok": False,
            "merged": False,
            "conflicts": False,
            "fallback": True,
            "blocked": True,
            "driver": "none",
            "reason": "symlinked_output_path",
            "output_path": str(out_file),
        }

    if not bool(repo_trusted):
        return _fallback_standard_git_merge(
            base_file,
            ours_file,
            theirs_file,
            out_file,
            reason="untrusted_repo_driver_blocked",
            timeout_seconds=eff_timeout,
            blocked=bool(driver_argv),
        )

    if driver_argv is None:
        return _fallback_standard_git_merge(
            base_file,
            ours_file,
            theirs_file,
            out_file,
            reason="no_driver_configured",
            timeout_seconds=eff_timeout,
        )

    if isinstance(driver_argv, (str, bytes)) or not isinstance(driver_argv, Sequence) or len(driver_argv) == 0:
        return _fallback_standard_git_merge(
            base_file,
            ours_file,
            theirs_file,
            out_file,
            reason="invalid_driver_argv",
            timeout_seconds=eff_timeout,
            blocked=True,
        )

    raw_argv: list[str] = []
    for item in driver_argv:
        if not isinstance(item, str) or _has_control_chars_str(item):
            return _fallback_standard_git_merge(
                base_file,
                ours_file,
                theirs_file,
                out_file,
                reason="invalid_driver_arg_token",
                timeout_seconds=eff_timeout,
                blocked=True,
            )
        raw_argv.append(item)

    exe = raw_argv[0].strip()
    if not exe or any(ch in exe for ch in (";", "&", "|", "`", "$", "(", ")", "<", ">", " ", "\t")):
        return _fallback_standard_git_merge(
            base_file,
            ours_file,
            theirs_file,
            out_file,
            reason="driver_disallowed",
            timeout_seconds=eff_timeout,
            blocked=True,
        )

    exe_name = Path(exe).name.lower()
    if exe_name.endswith(".exe"):
        exe_name = exe_name[:-4]
    if (
        exe_name in DISALLOWED_MERGE_DRIVER_BINARIES
        or exe_name.startswith(("python", "node", "sh", "bash", "zsh", "ruby", "perl", "php"))
        or exe_name not in ALLOWED_MERGE_DRIVER_BINARIES
    ):
        return _fallback_standard_git_merge(
            base_file,
            ours_file,
            theirs_file,
            out_file,
            reason="driver_disallowed",
            timeout_seconds=eff_timeout,
            blocked=True,
        )

    for tok in raw_argv[1:]:
        low = tok.strip().lower()
        if low == "-c" or ("merge." in low and ".driver" in low):
            return _fallback_standard_git_merge(
                base_file,
                ours_file,
                theirs_file,
                out_file,
                reason="driver_disallowed",
                timeout_seconds=eff_timeout,
                blocked=True,
            )

    resolved_exe = (
        exe
        if os.path.sep in exe and os.path.isfile(exe) and os.access(exe, os.X_OK)
        else shutil.which(exe)
    )
    if not resolved_exe:
        return _fallback_standard_git_merge(
            base_file,
            ours_file,
            theirs_file,
            out_file,
            reason="driver_missing",
            timeout_seconds=eff_timeout,
        )

    has_placeholders = any(
        ph in tok
        for tok in raw_argv[1:]
        for ph in ("{base}", "{ours}", "{theirs}", "{output}", "%O", "%A", "%B", "%P")
    )
    cmd = [resolved_exe]
    for tok in raw_argv[1:]:
        rep = (
            tok.replace("{base}", str(base_file))
            .replace("{ours}", str(ours_file))
            .replace("{theirs}", str(theirs_file))
            .replace("{output}", str(out_file))
            .replace("%O", str(base_file))
            .replace("%A", str(ours_file))
            .replace("%B", str(theirs_file))
            .replace("%P", str(out_file))
        )
        cmd.append(rep)
    if not has_placeholders:
        cmd.extend([str(base_file), str(ours_file), str(theirs_file), str(out_file)])

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            shell=False,
            timeout=eff_timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return _fallback_standard_git_merge(
            base_file,
            ours_file,
            theirs_file,
            out_file,
            reason="driver_exec_error",
            timeout_seconds=eff_timeout,
            driver_error=str(exc),
        )

    if proc.returncode == 0:
        if not out_file.exists() and proc.stdout:
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text(proc.stdout, encoding="utf-8")
        return {
            "ok": True,
            "merged": True,
            "conflicts": False,
            "fallback": False,
            "blocked": False,
            "driver": exe_name,
            "argv": cmd,
            "returncode": 0,
            "output_path": str(out_file),
        }

    detail = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
    return _fallback_standard_git_merge(
        base_file,
        ours_file,
        theirs_file,
        out_file,
        reason="driver_nonzero_exit",
        timeout_seconds=eff_timeout,
        driver_error=detail,
    )


def adjudicate_conflict(
    repo_root: Path | str,
    *,
    candidates: list[dict[str, Any]] | None = None,
    epic: str | Path | None = None,
    card_a: str | None = None,
    card_b: str | None = None,
    apply: bool = False,
    by: str = "master-orchestrator",
    master_policy_path: Path | str | None = None,
    shared_additive_paths: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Deterministically adjudicate overlapping worktree/branch conflicts.

    Ranking cascade:
      1. Dependency order (if B depends on A, A must land first)
      2. Priority (lower integer P0..P3 / priority wins)
      3. Diff blast radius (smaller blast radius wins)
      4. Claim age (earlier claim timestamp wins)

    Semantic/architectural ties (or unbreakable exact ties) are escalated upward via
    ``route_escalation(..., "semantic_merge_tie")`` without guessing a winner.
    """
    root = Path(repo_root).expanduser().resolve()
    pol = effective_policy(root, master_policy_path=master_policy_path)
    if not pol["enabled"]:
        return {
            "ok": True,
            "enabled": False,
            "status": "disabled",
            "repo_root": str(root),
            "winner": None,
            "runner_up": None,
            "directive": None,
            "escalation": None,
        }

    resolved_candidates: list[dict[str, Any]] = []
    overlapping_paths: list[str] = []
    shared_warnings: list[dict[str, Any]] = []
    eff_shared = cns_board._resolve_repo_shared_additive_paths(root, shared_additive_paths)

    if candidates:
        resolved_candidates = [dict(c) for c in candidates]
    elif card_a and card_b:
        ep_list = _resolve_target_epics(root, epic)
        if not ep_list:
            raise epic_mod.CnsError(f"No EOS epics found under {root}")
        ep = ep_list[0]
        cards, _ = epic_mod.load_cards(ep)
        for cid in (card_a, card_b):
            c = cards.get(cid)
            if c is None:
                raise epic_mod.CnsError(f"Card {cid!r} not found in {ep.name}")
            owns = cns_board.normalize_owned_paths(c.lst("owns_paths"))
            resolved_candidates.append(
                {
                    "epic": ep.name,
                    "card_id": c.id,
                    "agent": epic_mod.claimed_by(c) or c.opt("owner") or "",
                    "branch": c.opt("branch") or "",
                    "worktree": c.opt("worktree") or "",
                    "owns_paths": owns,
                    "priority": epic_mod.card_priority(c),
                    "severity": epic_mod.bug_severity(c),
                    "depends_on": list(c.deps),
                    "claimed_at": c.opt("claimed_at") or c.opt("started") or c.opt("updated") or "",
                }
            )
    else:
        epics = _resolve_target_epics(root, epic)
        collisions = _find_active_card_collisions(epics, shared_additive_paths=eff_shared)
        if not collisions:
            if eff_shared:
                all_active_warnings: list[dict[str, Any]] = []
                for ep in epics:
                    cards, _ = epic_mod.load_cards(ep)
                    in_prog = [
                        (c, cns_board.normalize_owned_paths(c.lst("owns_paths")))
                        for c in cards.values()
                        if not c.error and c.status == "in_progress" and c.lst("owns_paths")
                    ]
                    for idx_a in range(len(in_prog)):
                        for idx_b in range(idx_a + 1, len(in_prog)):
                            ca, oa = in_prog[idx_a]
                            cb, ob = in_prog[idx_b]
                            if (epic_mod.claimed_by(ca) or "") == (epic_mod.claimed_by(cb) or "") and (epic_mod.claimed_by(ca) or ""):
                                continue
                            cls_res = cns_board.classify_path_overlaps(oa, ob, shared_additive_paths=eff_shared)
                            for w in cls_res["shared_additive_warnings"]:
                                all_active_warnings.append({**w, "card_a": ca.id, "card_b": cb.id})
                if all_active_warnings:
                    return {
                        "ok": True,
                        "enabled": True,
                        "status": "shared_additive_allowed",
                        "repo_root": str(root),
                        "overlapping_paths": [],
                        "shared_additive_warnings": all_active_warnings,
                        "warnings": all_active_warnings,
                        "winner": None,
                        "runner_up": None,
                        "directive": None,
                        "escalation": None,
                    }
            return {
                "ok": True,
                "enabled": True,
                "status": "no_conflicts",
                "repo_root": str(root),
                "winner": None,
                "runner_up": None,
                "directive": None,
                "escalation": None,
            }
        first = collisions[0]
        resolved_candidates = [first["card_a"], first["card_b"]]
        overlapping_paths = list(first["overlapping_paths"])
        shared_warnings = list(first.get("shared_additive_warnings") or [])

    if len(resolved_candidates) < 2:
        return {
            "ok": True,
            "enabled": True,
            "status": "no_conflicts",
            "repo_root": str(root),
            "winner": None,
            "runner_up": None,
            "directive": None,
            "escalation": None,
        }

    if not overlapping_paths:
        owns_a = cns_board.normalize_owned_paths(resolved_candidates[0].get("owns_paths"))
        owns_b = cns_board.normalize_owned_paths(resolved_candidates[1].get("owns_paths"))
        classified = cns_board.classify_path_overlaps(owns_a, owns_b, shared_additive_paths=eff_shared)
        overlapping_paths = list(classified["hard_overlaps"])
        shared_warnings = list(classified["shared_additive_warnings"])
        if not overlapping_paths and shared_warnings:
            return {
                "ok": True,
                "enabled": True,
                "status": "shared_additive_allowed",
                "repo_root": str(root),
                "overlapping_paths": [],
                "shared_additive_warnings": shared_warnings,
                "warnings": shared_warnings,
                "winner": None,
                "runner_up": None,
                "directive": None,
                "escalation": None,
            }

    # Detect explicit semantic conflict or mutual dependency cycle
    id_set = {str(c.get("card_id") or "") for c in resolved_candidates if c.get("card_id")}
    dep_counts_against_other: dict[str, int] = {}
    for c in resolved_candidates:
        cid = str(c.get("card_id") or "")
        deps = [str(d) for d in (c.get("depends_on") or []) if str(d) in id_set and str(d) != cid]
        dep_counts_against_other[cid] = len(deps)

    has_mutual_dep = False
    for i in range(len(resolved_candidates)):
        for j in range(i + 1, len(resolved_candidates)):
            ca_id = str(resolved_candidates[i].get("card_id") or "")
            cb_id = str(resolved_candidates[j].get("card_id") or "")
            deps_a = set(str(d) for d in (resolved_candidates[i].get("depends_on") or []))
            deps_b = set(str(d) for d in (resolved_candidates[j].get("depends_on") or []))
            if ca_id in deps_b and cb_id in deps_a:
                has_mutual_dep = True

    semantic_flagged = any(bool(c.get("semantic_conflict")) for c in resolved_candidates) or has_mutual_dep

    def _rank_tuple(c: dict[str, Any]) -> tuple[int, int, int, int, float]:
        cid = str(c.get("card_id") or "")
        dep_rank = dep_counts_against_other.get(cid, 0)
        raw_prio = c.get("priority")
        prio_rank = int(raw_prio) if raw_prio is not None and not isinstance(raw_prio, bool) else 999
        sev = str(c.get("severity") or "").strip().upper()
        sev_rank = _SEVERITY_RANK.get(sev, 9)
        blast = c.get("diff_blast_radius")
        if blast is None:
            computed = _compute_git_blast_radius(root, c.get("branch"), c.get("worktree"))
            blast_rank = computed if computed is not None else 999_999
        else:
            blast_rank = int(blast)
        claim_ts = _parse_claim_ts(c.get("claimed_at"))
        return (dep_rank, prio_rank, sev_rank, blast_rank, claim_ts)

    scored: list[tuple[tuple[int, int, int, int, float], dict[str, Any]]] = [
        (_rank_tuple(c), c) for c in resolved_candidates
    ]
    scored.sort(key=lambda item: item[0])

    top_rank, winner = scored[0]
    second_rank, runner_up = scored[1]
    exact_tie = top_rank == second_rank

    if semantic_flagged or exact_tie:
        esc_reason = (
            "Semantic/architectural merge tie flagged across conflicting worktrees"
            if semantic_flagged
            else "Deterministic tie-break (dep/priority/blast-radius/claim-age) could not separate candidates"
        )
        esc = route_escalation(
            root,
            "semantic_merge_tie",
            reason=esc_reason,
            card_id=str(winner.get("card_id") or ""),
            epic=str(winner.get("epic") or "") or None,
            details={
                "candidates": [c.get("card_id") for c in resolved_candidates],
                "overlapping_paths": overlapping_paths,
                "semantic_flagged": semantic_flagged,
                "exact_tie": exact_tie,
            },
            master_policy_path=master_policy_path,
            deliver=apply,
        )
        return {
            "ok": True,
            "enabled": True,
            "status": "escalated",
            "semantic_tie": True,
            "repo_root": str(root),
            "overlapping_paths": overlapping_paths,
            "winner": None,
            "runner_up": None,
            "directive": None,
            "escalation": esc,
        }

    merge_auth = action_authority(pol, "worktree_merge_order")
    if merge_auth == "escalate_and_wait":
        esc = route_escalation(
            root,
            "worktree_merge_order",
            reason=f"Policy requires escalation for merge order ({winner.get('card_id')} vs {runner_up.get('card_id')})",
            card_id=str(winner.get("card_id") or ""),
            epic=str(winner.get("epic") or "") or None,
            details={"winner": winner.get("card_id"), "runner_up": runner_up.get("card_id"), "overlapping_paths": overlapping_paths},
            master_policy_path=master_policy_path,
            deliver=apply,
        )
        return {
            "ok": True,
            "enabled": True,
            "status": "escalated",
            "semantic_tie": False,
            "repo_root": str(root),
            "overlapping_paths": overlapping_paths,
            "winner": winner,
            "runner_up": runner_up,
            "directive": None,
            "escalation": esc,
        }

    lead_branch = str(winner.get("branch") or winner.get("card_id") or "lead-branch")
    runner_branch = str(runner_up.get("branch") or runner_up.get("card_id") or "runner-branch")
    safe_lead_branch = _validate_git_ref(lead_branch)
    safe_runner_branch = _validate_git_ref(runner_branch)
    branches_valid = (safe_lead_branch is not None) and (safe_runner_branch is not None)

    directive_payload = {
        "lead_card": winner.get("card_id"),
        "lead_branch": lead_branch,
        "lead_agent": winner.get("agent"),
        "runner_up_card": runner_up.get("card_id"),
        "runner_up_branch": runner_branch,
        "runner_up_agent": runner_up.get("agent"),
        "overlapping_paths": overlapping_paths,
        "winner_rank": list(top_rank),
        "runner_up_rank": list(second_rank),
        "issued_by": by,
    }
    digest = hashlib.sha256(
        json.dumps(directive_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    rebase_cmd = f"git fetch origin && git rebase {safe_lead_branch}" if branches_valid else None
    directive = {
        **directive_payload,
        "directive_id": f"ADJ-{digest}",
        "digest": digest,
        "authority_used": merge_auth,
        "rebase_command": rebase_cmd,
        "invalid_branch": not branches_valid,
        "posted": False,
    }

    if apply and branches_valid:
        target_agent = str(runner_up.get("agent") or "all").strip() or "all"
        to_addr = f"@{target_agent}" if not target_agent.startswith("@") else target_agent
        try:
            cns_board.post_message(
                root,
                from_agent=by,
                to=to_addr,
                kind="directive",
                priority="high",
                epic=str(winner.get("epic") or "") or None,
                card=str(runner_up.get("card_id") or "") or None,
                paths=overlapping_paths or None,
                message=(
                    f"[{directive['directive_id']}] Merge-order adjudication: {winner.get('card_id')} "
                    f"({safe_lead_branch}) lands first. Please rebase {safe_runner_branch} onto {safe_lead_branch} "
                    f"(`{directive['rebase_command']}`)."
                ),
                update_presence=False,
            )
            directive["posted"] = True
        except Exception:
            directive["posted"] = False

        if merge_auth == "decide_and_notify":
            try:
                cns_board.post_message(
                    root,
                    from_agent=by,
                    to=f"@{pol['root_human_handle']}",
                    kind="note",
                    priority="normal",
                    message=(
                        f"[{directive['directive_id']}] Adjudicated {winner.get('card_id')} ahead of "
                        f"{runner_up.get('card_id')} on {', '.join(overlapping_paths) or 'overlapping paths'}."
                    ),
                    update_presence=False,
                )
            except Exception:
                pass

    return {
        "ok": True,
        "enabled": True,
        "status": "adjudicated",
        "semantic_tie": False,
        "repo_root": str(root),
        "overlapping_paths": overlapping_paths,
        "shared_additive_warnings": shared_warnings,
        "winner": winner,
        "runner_up": runner_up,
        "directive": directive,
        "escalation": None,
    }


_CLAIM_AUTO_ACK_NOTE_PREFIX = "auto-resolved on card re-claim"


def _latest_human_budget_ack(items: list[dict[str, Any]], card_id: str) -> tuple[dict[str, Any], datetime] | None:
    """Return the newest acknowledged ``[Budget Escalation]`` entry for ``card_id`` with its monotonic ``first_acked_at``.

    Entries auto-resolved by a card re-claim are claim records, not owner acknowledgements,
    so they never anchor the unclaimed clock. Re-acks preserve ``first_acked_at`` (keeping
    ``Acked At`` monotonic) and use the earliest recorded ack timestamp so repeated re-acks
    cannot reset the watchdog timer. Entries without a parseable ack timestamp are skipped.
    """
    best: tuple[dict[str, Any], datetime] | None = None
    for item in items:
        if str(item.get("status") or "").strip().lower() != "acked":
            continue
        if str(item.get("card") or "").strip() != card_id:
            continue
        if "[budget escalation]" not in str(item.get("message") or "").lower():
            continue
        if str(item.get("ack_note") or "").strip().lower().startswith(_CLAIM_AUTO_ACK_NOTE_PREFIX):
            continue
        first_dt = epic_mod._parse_card_timestamp(str(item.get("first_acked_at") or ""))
        acked_dt = epic_mod._parse_card_timestamp(str(item.get("acked_at") or ""))
        if first_dt is not None and acked_dt is not None:
            anchor_dt = min(first_dt, acked_dt)
        else:
            anchor_dt = first_dt or acked_dt
        if anchor_dt is None:
            continue
        if best is None or anchor_dt > best[1]:
            best = (item, anchor_dt)
    return best


def _card_claimed_since(
    card: Any,
    since_dt: datetime,
    *,
    epic_name: str,
    board_events: list[dict[str, Any]] | None,
) -> bool:
    """Return True when the card shows claim activity at/after ``since_dt``.

    Evidence: ``claimed_at`` / ``started`` stamps, or a ``card_freed`` board event (a claim
    that was released again clears the card stamps but leaves the event).
    """
    for fld in ("claimed_at", "started"):
        stamp = epic_mod._parse_card_timestamp(card.opt(fld))
        if stamp is not None and stamp >= since_dt:
            return True
    for ev in board_events or []:
        if (
            str(ev.get("epic") or "") == epic_name
            and str(ev.get("card_id") or "") == card.id
            and str(ev.get("event") or "") == "card_freed"
        ):
            ev_dt = cns_board._parse_iso(str(ev.get("ts") or ""))
            if ev_dt is not None and ev_dt >= since_dt:
                return True
    return False


def orchestrator_tick(
    repo_root: Path | str,
    *,
    epic: str | Path | None = None,
    apply: bool = False,
    signals: dict[str, Any] | None = None,
    by: str = "master-orchestrator",
    master_policy_path: Path | str | None = None,
    now: datetime | None = None,
    unclaimed_threshold_minutes: float | None = None,
) -> dict[str, Any]:
    """Evaluate active Metaswarm state and emit a deterministic Watchdog Action Plan JSON.

    When ``orchestrator.enabled`` is ``False`` (default in ``solo`` mode unless opted in,
    or via kill-switch), returns immediately with zero repo scanning or overhead.
    """
    root = Path(repo_root).expanduser().resolve()
    pol = effective_policy(root, master_policy_path=master_policy_path)
    if not pol["enabled"]:
        return {
            "ok": True,
            "enabled": False,
            "mode": pol["mode"],
            "repo_root": str(root),
            "generated_at": _utc_iso(),
            "zero_overhead": True,
            "policy_summary": {
                "enabled": False,
                "mode": pol["mode"],
                "leader_type": pol["leader_type"],
                "escalation_target": pol["escalation_target"],
                "max_escalation_depth": pol["max_escalation_depth"],
                "clamped_overrides": pol["clamped_overrides"],
            },
            "signals": {},
            "circuit_breakers": {"tripped": False, "reasons": []},
            "actions": [],
            "escalations": [],
            "applied_results": [],
        }

    # 1. Read board state & trust report OUTSIDE epic_lock (zero nested locks)
    board_snap = cns_board.collect_board_snapshot(root, message_limit=20)
    control = board_snap.get("control") or {}
    sec_report = cns_trust.verify_repo_security(root)
    sentinels = cns_sentinel.list_sentinels(root)
    blocked_sentinels = [s for s in sentinels if str(s.get("status") or "").upper() == "BLOCKED"]

    epics = _resolve_target_epics(root, epic)
    eff_shared = cns_board._resolve_repo_shared_additive_paths(root)
    collisions = _find_active_card_collisions(epics, shared_additive_paths=eff_shared)

    stale_claims: list[dict[str, Any]] = []
    pending_inbox_items: list[dict[str, Any]] = []
    ready_tie_epics: list[dict[str, Any]] = []
    budget_alerts: list[dict[str, Any]] = []
    unclaimed_watchdog_alerts: list[dict[str, Any]] = []
    try:
        dev_profile = epic_mod.cns_device.load_effective_device_profile(root, allow_detect=False)
    except Exception:
        dev_profile = {}
    try:
        repo_cfg_full = epic_mod._effective_repo_config(root)
    except Exception:
        repo_cfg_full = {}
    repo_quotas = repo_cfg_full.get("quotas") if isinstance(repo_cfg_full.get("quotas"), dict) else None
    now_dt = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    now_ep = now_dt.timestamp()
    orch_cfg_full = cns_config.load_orchestrator_config(repo_cfg_full)
    eff_watchdog_threshold = (
        float(unclaimed_threshold_minutes)
        if unclaimed_threshold_minutes is not None
        else orch_cfg_full.get("unclaimed_watchdog_minutes")
    )
    ap_v1_cfg = cns_config.load_autopilot_config(repo_cfg_full)
    ap_v2_cfg = cns_config.load_autopilot_v2_config(repo_cfg_full)
    autopilot_is_off = not bool(ap_v1_cfg.get("enabled") or ap_v2_cfg.get("enabled"))
    board_events_cache: list[dict[str, Any]] | None = None
    if eff_watchdog_threshold is not None and float(eff_watchdog_threshold) > 0 and autopilot_is_off:
        try:
            board_events_cache = cns_board.read_board_events(root, limit=500)
        except Exception:
            board_events_cache = []
    watchdog_anchor = str(orch_cfg_full.get("unclaimed_watchdog_anchor") or cns_config.DEFAULT_UNCLAIMED_WATCHDOG_ANCHOR)
    for ep in epics:
        ep_inbox_items: list[dict[str, Any]] = []
        try:
            assessments = epic_mod.sweep_stale_claims(ep, repo_root=root, dry_run=True, now=now)
            for row in assessments:
                if row.get("stalled"):
                    stale_claims.append(row)
        except Exception:
            pass
        try:
            for item in epic_mod.load_effective_owner_inbox(ep):
                ep_inbox_items.append(item)
                if item.get("status") == "pending":
                    pending_inbox_items.append({"epic": ep.name, **item})
        except Exception:
            pass
        try:
            cards, _ = epic_mod.load_cards(ep)
            valid_cards = {k: c for k, c in cards.items() if not c.error}
            for cid, card_obj in sorted(valid_cards.items()):
                if card_obj.status in ("done", "moved", "dropped"):
                    continue
                if not epic_mod._has_budget(card_obj.budget) and not repo_quotas and not any(
                    dev_profile.get(k) is not None
                    for k in ("max_tokens_per_card", "max_cost_usd_per_card", "max_wall_minutes_per_card")
                ):
                    continue
                y_tok = card_obj.meta.get("tokens") if isinstance(card_obj.meta.get("tokens"), int) and not isinstance(card_obj.meta.get("tokens"), bool) else 0
                y_cost = float(card_obj.meta.get("cost_usd")) if isinstance(card_obj.meta.get("cost_usd"), (int, float)) and not isinstance(card_obj.meta.get("cost_usd"), bool) else 0.0
                b_ev = epic_mod.cns_device.evaluate_card_budget(
                    root,
                    f"{ep.name}/{cid}",
                    card_budget=card_obj.budget if isinstance(card_obj.budget, dict) else None,
                    profile=dev_profile,
                    repo_quotas=repo_quotas,
                    card_id=cid,
                    claimed_at=card_obj.opt("claimed_at"),
                    yaml_tokens=y_tok,
                    yaml_cost_usd=y_cost,
                    now_epoch=now_ep,
                )
                if b_ev.get("status") in ("warning", "exceeded"):
                    budget_alerts.append(
                        {
                            "epic": ep.name,
                            "card_id": cid,
                            "status": b_ev["status"],
                            "effective_on_exceed": b_ev["effective_on_exceed"],
                            "should_block": b_ev["should_block"],
                            "should_escalate": b_ev["should_escalate"],
                            "warnings": list(b_ev.get("warnings") or []),
                            "exceeded_reasons": list(b_ev.get("exceeded_reasons") or []),
                            "ratios": dict(b_ev.get("ratios") or {}),
                            "usage": dict(b_ev.get("usage") or {}),
                            "limits": dict(b_ev.get("limits") or {}),
                            "_epic_obj": ep,
                            "_eval": b_ev,
                        }
                    )
            follow = epic_mod.moved_follow(ep, valid_cards)
            rc = epic_mod.ready_cards(valid_cards, None, None, follow, repo_root=root)
            if len(rc) >= 2:
                p0 = epic_mod.card_priority(rc[0])
                p1 = epic_mod.card_priority(rc[1])
                if p0 == p1:
                    ready_tie_epics.append(
                        {"epic": ep.name, "top_card": rc[0].id, "tied_with": [c.id for c in rc[1:3] if epic_mod.card_priority(c) == p0]}
                    )
            if eff_watchdog_threshold is not None and float(eff_watchdog_threshold) > 0 and autopilot_is_off:
                blocked_budget_cids = {
                    str(b.get("card_id") or "")
                    for b in budget_alerts
                    if b.get("epic") == ep.name and b.get("status") == "exceeded" and b.get("should_block")
                }
                pending_budget_esc_by_cid: dict[str, dict[str, Any]] = {}
                for item in pending_inbox_items:
                    if item.get("epic") == ep.name and "[budget escalation]" in str(item.get("message") or "").lower():
                        cid_key = str(item.get("card") or "").strip()
                        if cid_key:
                            pending_budget_esc_by_cid[cid_key] = item
                for cand in rc:
                    if cand.id in blocked_budget_cids or epic_mod.is_card_claimed(cand):
                        continue
                    reason_kind = ""
                    since_dt: datetime | None = None
                    anchor_kind = ""
                    acked_budget = (
                        _latest_human_budget_ack(ep_inbox_items, cand.id)
                        if watchdog_anchor == "ack" and cand.id not in pending_budget_esc_by_cid
                        else None
                    )
                    if cand.id in pending_budget_esc_by_cid:
                        reason_kind = "raised_budget_unclaimed"
                        anchor_kind = "escalation_created"
                        upd_dt = epic_mod._parse_card_timestamp(cand.opt("updated"))
                        esc_dt = epic_mod._parse_card_timestamp(str(pending_budget_esc_by_cid[cand.id].get("created") or ""))
                        if upd_dt is not None and esc_dt is not None:
                            since_dt = max(upd_dt, esc_dt)
                        else:
                            since_dt = upd_dt or esc_dt
                    elif acked_budget is not None:
                        # Acknowledged escalation: the clock starts at ``first_acked_at`` / ``Acked At``
                        # (or the later card update). Any claim activity since the ack ends the watch.
                        ack_item, acked_dt = acked_budget
                        if _card_claimed_since(
                            cand, acked_dt, epic_name=ep.name, board_events=board_events_cache
                        ):
                            continue
                        reason_kind = "raised_budget_unclaimed"
                        anchor_kind = "acked_at"
                        upd_dt = epic_mod._parse_card_timestamp(cand.opt("updated"))
                        since_dt = max(upd_dt, acked_dt) if upd_dt is not None else acked_dt
                    else:
                        cand_evs = [
                            ev
                            for ev in (board_events_cache or [])
                            if str(ev.get("epic") or "") == ep.name and str(ev.get("card_id") or "") == cand.id
                        ]
                        if cand.deps or cand_evs:
                            reason_kind = "newly_unblocked_unclaimed"
                            ev_dt = cns_board._parse_iso(str(cand_evs[-1].get("ts") or "")) if cand_evs else None
                            dep_dts = [
                                dt
                                for d in cand.deps
                                if d in valid_cards
                                for dt in [epic_mod._parse_card_timestamp(valid_cards[d].opt("updated") or valid_cards[d].opt("created"))]
                                if dt is not None
                            ]
                            if ev_dt is not None:
                                since_dt = ev_dt
                            elif dep_dts:
                                since_dt = max(dep_dts)
                            else:
                                since_dt = epic_mod._parse_card_timestamp(cand.opt("updated") or cand.opt("created"))
                    if not reason_kind or since_dt is None:
                        continue
                    idle_minutes = (now_dt - since_dt).total_seconds() / 60.0
                    if idle_minutes >= float(eff_watchdog_threshold):
                        extra_ack_meta: dict[str, Any] = {}
                        if anchor_kind == "acked_at" and acked_budget is not None:
                            ack_row = acked_budget[0]
                            extra_ack_meta["first_acked_at"] = str(
                                ack_row.get("first_acked_at") or ack_row.get("acked_at") or ""
                            )
                            extra_ack_meta["re_ack_count"] = int(ack_row.get("re_ack_count") or 0)
                        unclaimed_watchdog_alerts.append(
                            {
                                "epic": ep.name,
                                "card_id": cand.id,
                                "reason": reason_kind,
                                "idle_minutes": round(idle_minutes, 2),
                                "threshold_minutes": float(eff_watchdog_threshold),
                                "since": since_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                                **({"anchor": anchor_kind} if anchor_kind else {}),
                                **extra_ack_meta,
                                "autopilot_off": True,
                            }
                        )
        except Exception:
            pass

    skeptic_res = skeptic_audit(
        root,
        epic=epic,
        apply=False,
        by=by,
        master_policy_path=master_policy_path,
    )

    # 2. Circuit-breaker tripwire evaluation
    sig = dict(signals or {})
    ci_failures = int(sig.get("ci_failures") or 0)
    tamper_alerts = int(sig.get("tamper_alerts") or 0) + len(sec_report.get("critical") or [])
    protected_path_edits = list(sig.get("protected_path_edits") or [])
    max_stall_minutes = max(
        [float(sig.get("max_stall_minutes") or 0.0)]
        + [float(s.get("presence_age_minutes") or s.get("claimed_age_minutes") or 0.0) for s in stale_claims]
    )

    cb_cfg = pol["circuit_breaker"]
    cb_reasons: list[str] = []
    if ci_failures >= int(cb_cfg["max_consecutive_ci_failures"]):
        cb_reasons.append(
            f"consecutive_ci_failures={ci_failures} >= {cb_cfg['max_consecutive_ci_failures']}"
        )
    if cb_cfg.get("protected_path_edit_tripwire", True) and protected_path_edits:
        cb_reasons.append(f"protected_path_edits detected: {', '.join(str(p) for p in protected_path_edits[:5])}")
    if tamper_alerts >= int(cb_cfg["max_tamper_alerts"]):
        cb_reasons.append(f"tamper_alerts={tamper_alerts} >= {cb_cfg['max_tamper_alerts']}")
    if stale_claims and max_stall_minutes >= float(cb_cfg["stall_timeout_minutes"]):
        cb_reasons.append(f"stall_timeout={max_stall_minutes:.1f}m >= {cb_cfg['stall_timeout_minutes']}m")
    if blocked_sentinels:
        cb_reasons.append(
            f"blocked_sentinels: {', '.join(str(s.get('slug') or '') for s in blocked_sentinels[:5])}"
        )

    control_routing: dict[str, Any] | None = None
    try:
        try:
            import cns_control_loops as _eos_control_loops  # type: ignore[import-not-found]
        except ImportError:
            from . import cns_control_loops as _eos_control_loops  # type: ignore[no-redef]
        _orch_actor = "cos" if pol["leader_type"] == "agent" else "human"
        _orch_hist = _eos_control_loops.collect_dispatch_cycle_history(root)
        control_routing = _eos_control_loops.route_control_event(
            root,
            event_kind="dispatch",
            actor=_orch_actor,
            target_epic=str(epic) if epic else None,
            history_events=_orch_hist,
            has_cos=(pol["leader_type"] == "agent"),
            watcher_active=True,
        )
    except Exception:  # noqa: BLE001
        control_routing = None

    actions: list[dict[str, Any]] = []
    escalations: list[dict[str, Any]] = []
    applied_results: list[dict[str, Any]] = []

    def _add_action(
        action_name: str,
        summary: str,
        *,
        epic_name: str | None = None,
        card_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        auth = action_authority(pol, action_name)
        eff_leader = pol["leader_type"] if pol["leader_type"] in VALID_ORCHESTRATOR_LEADER_TYPES else "human"
        gate_dec = evaluate_orchestrator_authority_gate(
            auth,
            auth,
            auth,
            auth,
            is_root_human_escape(action_name),
            eff_leader,
            False,
            bool(pol["enabled"]),
        )
        mandate_eval = cns_mandates.evaluate_policy(
            root,
            {"action": action_name, "epic": epic_name or "", "card_id": card_id or "", "autonomous": True},
            master_policy_path=master_policy_path,
        )
        act_ctrl = control_routing
        if epic_name or card_id:
            try:
                try:
                    import cns_control_loops as _eos_control_loops  # type: ignore[import-not-found]
                except ImportError:
                    from . import cns_control_loops as _eos_control_loops  # type: ignore[no-redef]
                act_hist = _eos_control_loops.collect_dispatch_cycle_history(root, card_id=card_id) if card_id else ()
                act_ctrl = _eos_control_loops.route_control_event(
                    root,
                    event_kind="dispatch",
                    actor="cos" if pol["leader_type"] == "agent" else "human",
                    target_epic=epic_name,
                    card_id=card_id,
                    history_events=act_hist,
                    has_cos=(pol["leader_type"] == "agent"),
                    watcher_active=True,
                )
            except Exception:  # noqa: BLE001
                act_ctrl = control_routing
        ctrl_allowed = bool(act_ctrl.get("allowed", True)) if isinstance(act_ctrl, dict) else True
        ctrl_dec = str(act_ctrl.get("decision") or "allow_dispatch") if isinstance(act_ctrl, dict) else "allow_dispatch"
        ctrl_blocks_auto = (not ctrl_allowed) and (
            pol["leader_type"] == "agent"
            or ctrl_dec in ("halt_cyclic_deadlock", "queue_next_wave_hold", "deny_non_authoritative_actor")
        )
        if mandate_eval.get("blocked") or pol.get("fail_closed") or pol.get("autopilot_frozen"):
            if mandate_eval.get("verdict") in ("hold_for_human", "deny") or mandate_eval.get("constitutional_wall") or pol.get("fail_closed"):
                auth = "escalate_and_wait"
            auto_exec = False
        elif ctrl_blocks_auto:
            auto_exec = False
        else:
            auto_exec = gate_dec in ("auto_decide", "decide_and_notify")
        item: dict[str, Any] = {
            "id": f"ACT-{len(actions) + 1:03d}",
            "action": action_name,
            "authority": auth,
            "epic": epic_name,
            "card_id": card_id,
            "summary": summary,
            "auto_executable": auto_exec,
            "control_loop_decision": ctrl_dec,
            "control_loop_allowed": ctrl_allowed,
            "mandate_verdict": mandate_eval.get("verdict"),
            "mandate_gate_decision": mandate_eval.get("gate_decision"),
            "executed": False,
            "payload": dict(payload or {}),
            "escalation": None,
        }
        if auth == "escalate_and_wait":
            esc = route_escalation(
                root,
                action_name,
                reason=summary,
                card_id=card_id,
                epic=epic_name,
                details=payload,
                master_policy_path=master_policy_path,
                deliver=apply,
            )
            item["escalation"] = esc
            escalations.append(esc)
        actions.append(item)
        return item

    # Circuit breaker action first
    if cb_reasons:
        cb_item = _add_action(
            "circuit_breaker_pause",
            f"Circuit breaker tripped: {'; '.join(cb_reasons)}",
            payload={"reasons": cb_reasons},
        )
        if apply and cb_item["auto_executable"] and cb_cfg.get("auto_pause_on_trip", True):
            try:
                pause_res = cns_board.pause_board(
                    root,
                    message=f"[Master Orchestrator Circuit Breaker] {'; '.join(cb_reasons)}",
                    by=by,
                )
                cb_item["executed"] = True
                applied_results.append({"action": "circuit_breaker_pause", "result": pause_res})
            except Exception as exc:
                applied_results.append({"action": "circuit_breaker_pause", "error": str(exc)})

    # Worktree path collisions
    for col in collisions:
        ca, cb = col["card_a"], col["card_b"]
        act = _add_action(
            "worktree_merge_order",
            f"Overlapping owns_paths between {ca['card_id']} ({ca['agent']}) and {cb['card_id']} ({cb['agent']}): "
            f"{', '.join(col['overlapping_paths'])}",
            epic_name=ca["epic"],
            card_id=ca["card_id"],
            payload={"card_a": ca["card_id"], "card_b": cb["card_id"], "overlapping_paths": col["overlapping_paths"]},
        )
        if apply and act["auto_executable"]:
            adj = adjudicate_conflict(
                root,
                candidates=[ca, cb],
                apply=True,
                by=by,
                master_policy_path=master_policy_path,
            )
            act["executed"] = adj.get("status") == "adjudicated"
            if adj.get("escalation"):
                act["escalation"] = adj["escalation"]
                escalations.append(adj["escalation"])
            applied_results.append({"action": "worktree_merge_order", "result": adj})

    # Stale claims
    for st in stale_claims:
        act = _add_action(
            "stale_claim_reclaim",
            f"Stale claim {st['epic']}/{st['card_id']} (holder={st.get('holder')}): {st.get('reason')}",
            epic_name=st["epic"],
            card_id=st["card_id"],
            payload={"holder": st.get("holder"), "recommended_status": st.get("recommended_status")},
        )
        if apply and act["auto_executable"]:
            try:
                ep_target = _resolve_target_epics(root, st["epic"])[0]
                rec_res = epic_mod.reclaim_card(
                    ep_target,
                    st["card_id"],
                    by_handle=by,
                    reason=str(st.get("reason") or "Watchdog stale claim reclaim"),
                    repo_root=root,
                    now=now,
                )
                act["executed"] = True
                applied_results.append({"action": "stale_claim_reclaim", "result": rec_res})
            except Exception as exc:
                applied_results.append({"action": "stale_claim_reclaim", "error": str(exc)})

    # Skeptic findings
    applied_epics: set[str] = set()
    for sf in skeptic_res.get("findings") or []:
        act = _add_action(
            "skeptic_spot_check",
            f"Skeptic QA flagged {sf['uid']}: {sf['summary']}",
            epic_name=sf["epic"],
            card_id=sf["card_id"],
            payload={"defects": sf["defects"]},
        )
        if apply and act["auto_executable"]:
            ep_name = str(sf.get("epic") or "")
            if ep_name not in applied_epics:
                sk_apply = skeptic_audit(
                    root,
                    epic=ep_name,
                    apply=True,
                    by=by,
                    master_policy_path=master_policy_path,
                )
                applied_epics.add(ep_name)
                applied_results.append({"action": "skeptic_spot_check", "result": sk_apply})
            act["executed"] = True

    # Priority tie-break notifications
    for tie in ready_tie_epics:
        _add_action(
            "priority_tiebreak",
            f"Deterministic priority tie in {tie['epic']}: select {tie['top_card']} ahead of {', '.join(tie['tied_with'])}",
            epic_name=tie["epic"],
            card_id=tie["top_card"],
            payload=tie,
        )

    # Pending Owner Inbox items escalate to human/parent
    for ib in pending_inbox_items:
        _add_action(
            "scope_change" if ib.get("kind") == "directive" else "semantic_merge_tie",
            f"Pending Owner Inbox {ib.get('id')}: {ib.get('message')}",
            epic_name=ib.get("epic"),
            card_id=ib.get("card"),
            payload={"inbox_id": ib.get("id"), "kind": ib.get("kind")},
        )

    # Per-card budget breaches (Tier 3 spend_quota_breach escalation)
    budget_alerts_public: list[dict[str, Any]] = []
    for ba in budget_alerts:
        pub = {k: v for k, v in ba.items() if not k.startswith("_")}
        budget_alerts_public.append(pub)
        if ba.get("status") == "exceeded" and ba.get("should_block"):
            reasons_txt = "; ".join(ba.get("exceeded_reasons") or [])
            _add_action(
                "spend_quota_breach",
                f"Per-card budget exceeded for {ba['card_id']} ({ba['epic']}): {reasons_txt}",
                epic_name=ba["epic"],
                card_id=ba["card_id"],
                payload=pub,
            )
            if apply and ba.get("should_escalate"):
                esc_item = epic_mod.escalate_card_budget_breach(
                    root,
                    ba.get("_epic_obj"),
                    ba["card_id"],
                    ba.get("_eval") or pub,
                    actor=by,
                )
                if esc_item is not None:
                    applied_results.append(
                        {
                            "action": "spend_quota_breach",
                            "card_id": ba["card_id"],
                            "epic": ba["epic"],
                            "inbox_item": esc_item,
                        }
                    )

    # Watchdog alerts for raised-budget or newly unblocked cards sitting unclaimed while Autopilot is off
    for uw in unclaimed_watchdog_alerts:
        uw_act = _add_action(
            "unclaimed_card_watchdog",
            f"Unclaimed card {uw['epic']}/{uw['card_id']} ({uw['reason']}) idle {uw['idle_minutes']:.1f}m "
            f"(>= {uw['threshold_minutes']:g}m) while Autopilot is off",
            epic_name=uw["epic"],
            card_id=uw["card_id"],
            payload=uw,
        )
        if apply and uw_act["auto_executable"]:
            uw_act["executed"] = True
            applied_results.append({"action": "unclaimed_card_watchdog", **uw})

    # Emit outbound webhooks OUTSIDE all epic_lock / board_lock contexts (apply=True only so read-only ticks stay side-effect-free).
    if apply:
        epic_hint = epics[0].name if len(epics) == 1 else (str(epic) if epic else None)
        if cb_reasons:
            epic_mod._emit_webhook_best_effort(
                root,
                "circuit_breaker_tripped",
                epic=epic_hint,
                actor=by,
                summary=f"Circuit breaker tripped: {'; '.join(cb_reasons)}",
                metadata={"reasons": list(cb_reasons)},
            )
        if escalations:
            first_esc = escalations[0]
            esc_epic = first_esc.get("epic") if len(escalations) == 1 else epic_hint
            esc_card = first_esc.get("card_id") if len(escalations) == 1 else None
            esc_summary = (
                str(first_esc.get("reason") or first_esc.get("action") or "Escalation requires human decision")
                if len(escalations) == 1
                else f"{len(escalations)} escalation(s) require human decision: {first_esc.get('reason') or first_esc.get('action')}"
            )
            epic_mod._emit_webhook_best_effort(
                root,
                "needs_human_decision",
                epic=esc_epic,
                card=esc_card,
                actor=by,
                summary=esc_summary,
                metadata={
                    "count": len(escalations),
                    "actions": [str(e.get("action") or "") for e in escalations],
                },
            )

    methodology_recs: list[dict[str, Any]] = []
    try:
        try:
            import cns_methodologies as _eos_methodologies  # type: ignore[import-not-found]
        except ImportError:
            from . import cns_methodologies as _eos_methodologies  # type: ignore[no-redef]
        meth_query = f"orchestrator watchdog {epic or ''}".strip()
        methodology_recs = _eos_methodologies.recommend_methodologies(
            root,
            meth_query,
            limit=3,
            include_user_homes=None,
        )
    except Exception:  # noqa: BLE001
        methodology_recs = []

    return {
        "ok": True,
        "enabled": True,
        "mode": pol["mode"],
        "repo_root": str(root),
        "generated_at": _utc_iso(),
        "zero_overhead": False,
        "control_loop_routing": control_routing,
        "methodology_recommendations": methodology_recs[:3],
        "policy_summary": {
            "enabled": True,
            "mode": pol["mode"],
            "leader_type": pol["leader_type"],
            "escalation_target": pol["escalation_target"],
            "max_escalation_depth": pol["max_escalation_depth"],
            "root_human_handle": pol["root_human_handle"],
            "clamped_overrides": pol["clamped_overrides"],
            "mandate_epoch": int(pol.get("mandate_epoch") or 1),
            "governance_configured": bool(pol.get("governance_configured", False)),
            "autopilot_frozen": bool(pol.get("autopilot_frozen", False)),
            "cooloff_active": bool(pol.get("cooloff_active", False)),
            "canary_active": bool(pol.get("canary_active", False)),
        },
        "signals": {
            "epics_count": len(epics),
            "active_sessions": int(board_snap.get("active_count") or 0),
            "paused": bool(control.get("paused", False)),
            "pause_epoch": int(control.get("pause_epoch") or 0),
            "path_collisions_count": len(collisions),
            "stale_claims_count": len(stale_claims),
            "unverified_done_count": int(skeptic_res.get("flagged_count") or 0),
            "pending_inbox_count": len(pending_inbox_items),
            "ci_failures": ci_failures,
            "tamper_alerts": tamper_alerts,
            "protected_path_edits_count": len(protected_path_edits),
            "blocked_sentinels_count": len(blocked_sentinels),
            "budget_alerts_count": len(budget_alerts_public),
            "budget_exceeded_count": sum(1 for b in budget_alerts_public if b.get("status") == "exceeded"),
            "budget_alerts": budget_alerts_public,
            "unclaimed_watchdog_alerts_count": len(unclaimed_watchdog_alerts),
            "unclaimed_watchdog_alerts": unclaimed_watchdog_alerts,
        },
        "circuit_breakers": {
            "tripped": bool(cb_reasons),
            "reasons": cb_reasons,
        },
        "actions": actions,
        "escalations": escalations,
        "applied_results": applied_results,
    }


__all__ = [
    "ALLOWED_MERGE_DRIVER_BINARIES",
    "AUTHORITY_LEVELS",
    "AUTHORITY_RANK",
    "CROSS_MODEL_AUDIT_DECISIONS",
    "CROSS_MODEL_AUDIT_GATE_VERDICTS",
    "DEFAULT_AUTHORITY_MATRIX",
    "DEFAULT_CIRCUIT_BREAKER",
    "DEFAULT_SKEPTIC_CONFIG",
    "DISALLOWED_MERGE_DRIVER_BINARIES",
    "MODEL_FAMILIES",
    "SKEPTIC_DONE_GATE_DECISIONS_V194",
    "VALID_ORCHESTRATOR_GATE_DECISIONS",
    "VALID_ORCHESTRATOR_LEADER_TYPES",
    "VALID_SKEPTIC_DONE_DECISIONS",
    "VALID_SKEPTIC_OVERRIDE_ACTOR_KINDS",
    "VALID_SKEPTIC_SCOPES",
    "action_authority",
    "adjudicate_conflict",
    "check_mandated_orchestrator_skeptic_override",
    "detect_card_code_touching",
    "effective_policy",
    "effective_skeptic_policy",
    "evaluate_cross_model_audit_gate",
    "evaluate_orchestrator_authority_gate",
    "evaluate_skeptic_done_gate",
    "is_root_human_escape",
    "min_authority",
    "normalize_model_family",
    "orchestrator_status",
    "orchestrator_tick",
    "preview_card_skeptic_defects",
    "resolve_model_family",
    "route_escalation",
    "run_merge_driver_hook",
    "skeptic_audit",
]
