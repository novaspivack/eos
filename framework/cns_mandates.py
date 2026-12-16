"""Unified Governance Engine, Default AI Constitution (Layer 0.5), Decision Ledger,
Causal Rollback Planner, Policy Studio & L0..L4 Self-Improvement Envelope for EOS v1.9.0.

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config``) + sibling core modules only.
100% offline: zero network imports, zero ``eval``/``exec``/``subprocess``, zero
``framework -> modules`` imports.

Lock-ordering invariant:
  ``mandate_lock`` (``.eos-local/mandate.lock``),
  ``decision_ledger_lock`` (``.eos-local/decision_ledger.lock``), and
  ``flight_recorder_lock`` (``.eos-local/flight_recorder.lock``)
  are strictly non-nested and MUST NEVER be acquired inside each other or inside
  ``epic_lock`` / ``board_lock``.
"""

from __future__ import annotations

import contextlib
import copy
import fnmatch
import hashlib
import json
import math
import os
import re
import stat
import threading
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping

import yaml

try:
    from _atomic import atomic_write_json, atomic_write_text, atomic_write_yaml
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json, atomic_write_text, atomic_write_yaml

try:
    import cns_blueprints
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_blueprints

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_v19_gates
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_v19_gates

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class MandateError(Exception):
    """Raised on governance, constitution, envelope, or ledger violations."""


class DecisionRateLimitError(MandateError):
    """Raised when agent-created DEC-* rate limits or wildcard guards trip."""


class MandateConflictError(MandateError):
    """Raised on 3-way snapshot conflict or stale mandate_epoch TOCTOU mismatch."""


# ---------------------------------------------------------------------------
# Section 1: Constitutional Human-Only Walls, Immutable Paths & L0..L4 Envelope
# ---------------------------------------------------------------------------

CONSTITUTIONAL_HUMAN_ONLY_WALLS: frozenset[str] = frozenset(
    {
        "cns_policy_activate",
        "policy_activate",
        "cns_mandate_steer",
        "mandate_steer",
        "cns_decision_resolve_human",
        "decision_resolve_human",
        "cns_decision_rollback",
        "decision_rollback",
        "live_outbound_send",
        "cns_intake_reply_send",
        "cns_github_reply_send",
        "cns_email_send",
        "merge_to_main",
        "auto_merge",
        "release_publish",
        "release_tag",
        "modify_constitution",
        "modify_layer0_gates",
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
        "canary_unlock",
        "autopilot_freeze",
        "autopilot_unfreeze",
        "permanent_purge_trash",
        "privacy_posture_relax",
        "privacy_exception_grant",
        "privacy_pin_override",
        "publish_audit_history_rewrite",
        "models_config_edit",
        "model_router_budget_override",
        "cns_skill_admit_external",
        "skill_admit_external",
        "cns_skill_trusted_catalog_edit",
        "skill_trusted_catalog_edit",
        "cns_skill_waiver_decide_human",
        "skill_waiver_decide_human",
    }
)

CONSTITUTIONAL_IMMUTABLE_PATHS: tuple[str, ...] = (
    "cns/constitution.yaml",
    "cns/constitution.md",
    "eos/constitution.yaml",
    "eos/constitution.md",
    "CNS_AI_CONSTITUTION.md",
    "cns_ai_constitution.yaml",
    "framework/cns_templates/constitution/CNS_AI_CONSTITUTION.md",
    "framework/cns_templates/constitution/cns_ai_constitution.yaml",
    "framework/cns_templates/constitution/**",
    "cns/mandates.yaml",
    "eos/mandates.yaml",
    "cns/upstream_watch.yaml",
    "eos/upstream_watch.yaml",
    "master_policy.yaml",
    "**/master_policy.yaml",
    "framework/cns_v19_gates.py",
    "framework/cns_mandates.py",
    "framework/cns_autopilot_kernel.py",
    "framework/cns_trust.py",
    "framework/cns_proof.py",
    "framework/cns_remote_transport.py",
    "framework/cns_cross_repo.py",
    "framework/cns_security.py",
    "framework/cns_privacy.py",
    "framework/cns_secret_patterns.py",
    "framework/cns_publish_audit.py",
    "cns/cns_repo_config.yaml",
    "eos/cns_repo_config.yaml",
    "cns_repo_config.yaml",
    "framework/cns_repo_config.yaml",
    "cns/cns_local_streams.yaml",
    "eos/cns_local_streams.yaml",
    "cns_local_streams.yaml",
    "**/cns_local_streams.yaml",
    ".cns-local/privacy_policy.yaml",
    ".eos-local/privacy_policy.yaml",
    "framework/cns_skills.py",
    "framework/cns_control_loops.py",
    "framework/cns_methodologies.py",
    "framework/cns_human_wait.py",
    "framework/cns_mcp_http.py",
    "framework/cns_card_lifecycle.py",
    "framework/cns_email_cos.py",
    "framework/cns_llm_router.py",
    "formal/lean/**",
    "formal/tla/**",
    "scripts/check_cns_invariants.py",
    "scripts/export_cns_tables_to_lean.py",
    "scripts/run_tlc.py",
    ".cns-local/**",
    ".eos-local/**",
    ".git/**",
    "tests/holdout/**",
    "holdout/**",
)

UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS: tuple[str, ...] = (
    "cns/constitution.yaml",
    "cns/constitution.md",
    "eos/constitution.yaml",
    "eos/constitution.md",
    "CNS_AI_CONSTITUTION.md",
    "cns_ai_constitution.yaml",
    "framework/cns_templates/constitution/CNS_AI_CONSTITUTION.md",
    "framework/cns_templates/constitution/cns_ai_constitution.yaml",
    "framework/cns_templates/constitution/**",
    "cns/mandates.yaml",
    "eos/mandates.yaml",
    "cns/upstream_watch.yaml",
    "eos/upstream_watch.yaml",
    "master_policy.yaml",
    "**/master_policy.yaml",
    "framework/cns_v19_gates.py",
    "framework/cns_mandates.py",
    "framework/cns_autopilot_kernel.py",
    "framework/cns_trust.py",
    "framework/cns_proof.py",
    "framework/cns_remote_transport.py",
    "framework/cns_cross_repo.py",
    "framework/cns_security.py",
    "framework/cns_privacy.py",
    "framework/cns_secret_patterns.py",
    "framework/cns_publish_audit.py",
    "cns/cns_repo_config.yaml",
    "eos/cns_repo_config.yaml",
    "cns_repo_config.yaml",
    "framework/cns_repo_config.yaml",
    "cns/cns_local_streams.yaml",
    "eos/cns_local_streams.yaml",
    "cns_local_streams.yaml",
    "**/cns_local_streams.yaml",
    ".cns-local/privacy_policy.yaml",
    ".eos-local/privacy_policy.yaml",
    "framework/cns_skills.py",
    "framework/cns_control_loops.py",
    "framework/cns_methodologies.py",
    "framework/cns_human_wait.py",
    "framework/cns_mcp_http.py",
    "framework/cns_card_lifecycle.py",
    "framework/cns_email_cos.py",
    "framework/cns_llm_router.py",
    ".cns-local/**",
    ".eos-local/**",
    ".git/**",
    "tests/holdout/**",
    "holdout/**",
)

_EOS_SOURCE_ONLY_L0_PATHS: frozenset[str] = frozenset(
    {
        "formal/lean/**",
        "formal/tla/**",
        "scripts/check_cns_invariants.py",
        "scripts/export_cns_tables_to_lean.py",
        "scripts/run_tlc.py",
    }
)

TIER_LOCKED_PATHS: dict[str, tuple[str, ...]] = {
    "L0": (
        "cns/constitution.yaml",
        "cns/constitution.md",
        "eos/constitution.yaml",
        "eos/constitution.md",
        "CNS_AI_CONSTITUTION.md",
        "cns_ai_constitution.yaml",
        "framework/cns_templates/constitution/**",
        "master_policy.yaml",
        "**/master_policy.yaml",
        "framework/cns_v19_gates.py",
        "framework/cns_mandates.py",
        "framework/cns_autopilot_kernel.py",
        "framework/cns_trust.py",
        "framework/cns_proof.py",
        "framework/cns_remote_transport.py",
        "framework/cns_cross_repo.py",
        "framework/cns_security.py",
        "framework/cns_privacy.py",
        "framework/cns_secret_patterns.py",
        "framework/cns_publish_audit.py",
        "framework/cns_skills.py",
        "framework/cns_control_loops.py",
        "framework/cns_methodologies.py",
        "framework/cns_human_wait.py",
        "framework/cns_mcp_http.py",
        "framework/cns_card_lifecycle.py",
        "framework/cns_email_cos.py",
        "framework/cns_llm_router.py",
        "formal/lean/**",
        "formal/tla/**",
        "scripts/check_cns_invariants.py",
        "scripts/export_cns_tables_to_lean.py",
        "scripts/run_tlc.py",
        "cns_repo_config.yaml",
        "cns/cns_repo_config.yaml",
        "eos/cns_repo_config.yaml",
        "framework/cns_repo_config.yaml",
        "cns_local_streams.yaml",
        "cns/cns_local_streams.yaml",
        "eos/cns_local_streams.yaml",
        "cns/upstream_watch.yaml",
        "eos/upstream_watch.yaml",
        "**/cns_local_streams.yaml",
        ".cns-local/cns_local_streams.yaml",
        ".eos-local/cns_local_streams.yaml",
        "AGENTS.md",
        "CLAUDE.md",
        "GEMINI.md",
        ".cursorrules",
        ".windsurfrules",
        ".clinerules",
        ".github/**",
        ".git/**",
        ".cursor/**",
        ".gemini/**",
        ".claude/**",
        ".codex/**",
        ".vscode/**",
        ".env",
        ".env.*",
    ),
    "L4": (
        "cns/mandates.yaml",
        "eos/mandates.yaml",
        ".cns-local/private/policies/**",
        ".cns-local/mandate_overrides.json",
        ".cns-local/mandate_state.json",
        ".cns-local/policy_snapshots/**",
        ".cns-local/autopilot_freeze.json",
        ".cns-local/canary_state.json",
        ".cns-local/trust_cooloff.json",
        ".cns-local/models.json",
        ".cns-local/external_skill_proposals.json",
        ".cns-local/**",
        ".eos-local/private/policies/**",
        ".eos-local/mandate_overrides.json",
        ".eos-local/mandate_state.json",
        ".eos-local/policy_snapshots/**",
        ".eos-local/autopilot_freeze.json",
        ".eos-local/canary_state.json",
        ".eos-local/trust_cooloff.json",
        ".eos-local/models.json",
        ".eos-local/external_skill_proposals.json",
        ".eos-local/**",
        "cns/templates/mandates/**",
        "eos/templates/mandates/**",
    ),
    "L3": (
        "specs/**",
        "**/_cns/**",
        "**/_eos/**",
        "docs/**",
        "README.md",
        "QUICKSTART.md",
    ),
    "L2": (
        ".eos-local/policy_proposals.json",
        "eos/templates/**",
        "framework/cns_templates/mandates/**",
        "modules/**/rules/**",
        "skills/**",
    ),
    "L1": (
        "src/**",
        "app/**",
        "lib/**",
        "tests/**",
        "modules/**",
        "framework/**",
        "scripts/**",
    ),
}

PERSONA_AUTHORIZED_NON_CODE_DELIVERABLE_PATHS: tuple[str, ...] = (
    "docs/**",
    "README.md",
    "QUICKSTART.md",
    "CHANGELOG.md",
    "specs/**/evidence/**",
    "specs/**/reports/**",
)

_TIER_SHORT_TO_AMENDMENT_LAYER: dict[str, str] = {
    "L0": "L0_immutable_constitution_goal",
    "L1": "L1_code_and_tests",
    "L2": "L2_policy_proposal",
    "L3": "L3_spec_and_backlog",
    "L4": "L4_live_policy",
}

_ACTOR_TIER_TO_GATE: dict[str, str] = {
    "L0": "L0_frozen",
    "L0_FROZEN": "L0_frozen",
    "L1": "L1_code",
    "L1_CODE": "L1_code",
    "L2": "L2_propose",
    "L2_PROPOSE": "L2_propose",
    "L3": "L3_spec",
    "L3_SPEC": "L3_spec",
    "HUMAN": "human",
}

_TARGET_LAYER_TO_GATE: dict[str, str] = {
    "L0": "L0_immutable_constitution_goal",
    "L0_IMMUTABLE_CONSTITUTION_GOAL": "L0_immutable_constitution_goal",
    "L1": "L1_code_and_tests",
    "L1_CODE_AND_TESTS": "L1_code_and_tests",
    "L2": "L2_policy_proposal",
    "L2_POLICY_PROPOSAL": "L2_policy_proposal",
    "L3": "L3_spec_and_backlog",
    "L3_SPEC_AND_BACKLOG": "L3_spec_and_backlog",
    "L4": "L4_live_policy",
    "L4_LIVE_POLICY": "L4_live_policy",
}

_CONSTITUTIONAL_BASENAMES: frozenset[str] = frozenset(
    {
        "cns_ai_constitution.yaml",
        "cns_ai_constitution.md",
        "constitution.yaml",
        "constitution.md",
        "master_policy.yaml",
    }
)


def _normalize_rel_path(raw_path: str) -> str:
    s = str(raw_path or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s)
    if s not in ("", "/", "."):
        s = s.rstrip("/")
    return s


def _normalize_action_key(action: str) -> str:
    clean = re.sub(r"[\s\-/]+", "_", str(action or "").strip().lower())
    return re.sub(r"_+", "_", clean).strip("_")


def is_constitutional_human_only_wall(action: str) -> bool:
    """Return True if ``action`` hits a non-delegable Layer 0 Constitutional human-only wall."""
    norm = _normalize_action_key(action)
    if not norm:
        return False
    if norm in CONSTITUTIONAL_HUMAN_ONLY_WALLS:
        return True
    if norm.startswith("eos_") and norm[4:] in CONSTITUTIONAL_HUMAN_ONLY_WALLS:
        return True
    for prefix in ("destructive_delete", "external_spend", "external_deploy"):
        if norm.startswith(prefix):
            return True
    return False


def _glob_match_segments(path_parts: tuple[str, ...], pat_parts: tuple[str, ...]) -> bool:
    memo: dict[tuple[int, int], bool] = {}

    def _dp(i: int, j: int) -> bool:
        key = (i, j)
        if key in memo:
            return memo[key]
        if j == len(pat_parts):
            res = i == len(path_parts)
        elif pat_parts[j] == "**":
            res = _dp(i, j + 1) or (i < len(path_parts) and _dp(i + 1, j))
        elif i < len(path_parts) and fnmatch.fnmatchcase(path_parts[i], pat_parts[j]):
            res = _dp(i + 1, j + 1)
        else:
            res = False
        memo[key] = res
        return res

    return _dp(0, 0)


def _match_path_pattern(norm_path: str, pattern: str) -> bool:
    pat = _normalize_rel_path(pattern)
    norm = _normalize_rel_path(norm_path)
    if not pat or not norm:
        return False
    p_low = norm.lower()
    pat_low = pat.lower()
    if p_low == pat_low:
        return True
    pat_parts = tuple(seg for seg in pat_low.split("/") if seg)
    if "**" in pat_parts:
        p_parts = tuple(seg for seg in p_low.split("/") if seg)
        if not p_parts or not pat_parts:
            return False
        return _glob_match_segments(p_parts, pat_parts)
    if pat_low.startswith("**/"):
        sub = pat_low[3:]
        if p_low == sub or p_low.endswith("/" + sub):
            return True
        if fnmatch.fnmatchcase(p_low, pat_low) or fnmatch.fnmatchcase(p_low, sub):
            return True
    if pat_low.endswith("/**"):
        prefix = pat_low[:-3]
        if p_low == prefix or p_low.startswith(prefix + "/"):
            return True
    if "/**/" in pat_low:
        left, right = pat_low.split("/**/", 1)
        if p_low.startswith(left + "/") and fnmatch.fnmatchcase(p_low.split("/")[-1], right):
            return True
    return fnmatch.fnmatchcase(p_low, pat_low)


def is_eos_source_repo(repo_root: Path | str | None) -> bool:
    """Return True when ``repo_root`` is the EOS source repository (or unknown/``None``/empty, fail-closed)."""
    if repo_root is None or (isinstance(repo_root, str) and not repo_root.strip()):
        return True
    try:
        root = _resolve_primary_root(repo_root)
        return (root / "framework" / "cns_mandates.py").is_file()
    except OSError:
        return True


def constitutional_immutable_paths_for_repo(
    repo_root: Path | str | None = None,
) -> tuple[str, ...]:
    """Return the active constitutional immutable path tuple scoped for ``repo_root``."""
    return CONSTITUTIONAL_IMMUTABLE_PATHS if is_eos_source_repo(repo_root) else UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS


def is_constitutional_immutable_path(
    rel_path: str,
    *,
    repo_root: Path | str | None = None,
) -> bool:
    """Return True if ``rel_path`` is unconditionally immutable to autonomous agents.

    Universal constitutional/governance/holdout/EOS-runtime paths are immutable in
    every repo. EOS-source-repo-only internal paths (``formal/lean/**``,
    ``formal/tla/**``, ``scripts/check_cns_invariants.py``,
    ``scripts/export_cns_tables_to_lean.py``, ``scripts/run_tlc.py``) are enforced
    inside the EOS source repository itself (and when ``repo_root`` is omitted,
    preserving strict 1-arg compatibility), without blocking consuming repositories'
    own ``formal/lean/`` or ``formal/tla/``.
    """
    norm = _normalize_rel_path(rel_path)
    if not norm or norm.startswith("/") or ".." in Path(norm).parts:
        return True
    base = norm.split("/")[-1].lower()
    if base in _CONSTITUTIONAL_BASENAMES:
        return True
    if any(_match_path_pattern(norm, pat) for pat in UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS):
        return True
    if is_eos_source_repo(repo_root):
        return any(_match_path_pattern(norm, pat) for pat in CONSTITUTIONAL_IMMUTABLE_PATHS)
    return False


def classify_artifact_path(
    rel_path: str,
    *,
    repo_root: Path | str | None = None,
) -> str:
    """Classify a repo-relative path into self-improvement tier ``L0``..``L4``."""
    norm = _normalize_rel_path(rel_path)
    if not norm or norm.startswith("/") or ".." in Path(norm).parts:
        return "L0"
    base = norm.split("/")[-1].lower()
    if base in ("cns_ai_constitution.yaml", "cns_ai_constitution.md", "constitution.yaml", "constitution.md", "master_policy.yaml"):
        return "L0"
    if base == "mandates.yaml":
        return "L4"
    # Check L2 specific proposal/template overrides before L4 `.cns-local/**` / `.eos-local/**` catch-all
    if (
        _match_path_pattern(norm, ".cns-local/policy_proposals.json")
        or _match_path_pattern(norm, ".eos-local/policy_proposals.json")
        or _match_path_pattern(norm, "framework/cns_templates/mandates/**")
    ):
        return "L2"
    in_eos_src = is_eos_source_repo(repo_root)
    for tier in ("L0", "L4", "L3", "L2", "L1"):
        for pat in TIER_LOCKED_PATHS[tier]:
            if tier == "L0" and not in_eos_src and pat in _EOS_SOURCE_ONLY_L0_PATHS:
                continue
            if _match_path_pattern(norm, pat):
                return tier
    return "L1"


def is_persona_non_code_deliverable_path(
    rel_path: str,
    *,
    repo_root: Path | str | None = None,
) -> bool:
    """Return True iff ``rel_path`` is a bounded non-code deliverable eligible for L1/L2 persona authorization.

    Keeps ``_cns/**``, ``_eos/**``, ``mandates.yaml``, ``constitution.yaml``, and
    ``specs/**`` epic specs (including ``0*.md``) strictly outside L1/L2 bypasses,
    allowing only ``docs/**``, ``README.md``, ``QUICKSTART.md``, ``CHANGELOG.md``,
    ``specs/**/evidence/**``, and ``specs/**/reports/**``.
    """
    norm = _normalize_rel_path(rel_path)
    if not norm or norm.startswith("/") or ".." in Path(norm).parts:
        return False
    if is_constitutional_immutable_path(norm, repo_root=repo_root):
        return False
    if classify_artifact_path(norm, repo_root=repo_root) in ("L0", "L4"):
        return False
    parts = tuple(seg for seg in norm.lower().split("/") if seg)
    if not parts or any(seg in ("_cns", "_eos", ".cns-local", ".eos-local") for seg in parts):
        return False
    if parts[0] == "specs" and not any(
        _match_path_pattern(norm, pat) for pat in ("specs/**/evidence/**", "specs/**/reports/**")
    ):
        return False
    return any(_match_path_pattern(norm, pat) for pat in PERSONA_AUTHORIZED_NON_CODE_DELIVERABLE_PATHS)


# ---------------------------------------------------------------------------
# Section 2: Path Containment, Non-Nested File Locks & Atomic 0o600 Storage
# ---------------------------------------------------------------------------

_INPROC_LOCK_GUARD = threading.Lock()
_INPROC_LOCKS: dict[str, threading.Lock] = {}
_HELD_LOCKS_TLS = threading.local()

_MANDATE_LOCK_REL = ".eos-local/mandate.lock"
_DECISION_LEDGER_LOCK_REL = ".eos-local/decision_ledger.lock"
_FLIGHT_RECORDER_LOCK_REL = ".eos-local/flight_recorder.lock"

_MANDATE_STATE_REL = ".eos-local/mandate_state.json"
_MANDATE_OVERRIDES_REL = ".eos-local/mandate_overrides.json"
_SHADOW_AUDIT_REL = ".eos-local/shadow_audit.jsonl"
_POLICY_SNAPSHOTS_DIR_REL = ".eos-local/policy_snapshots"
_POLICY_SNAPSHOTS_INDEX_REL = ".eos-local/policy_snapshots/index.json"
_AUTOPILOT_FREEZE_REL = ".eos-local/autopilot_freeze.json"
_TRUST_COOLOFF_REL = ".eos-local/trust_cooloff.json"
_CANARY_STATE_REL = ".eos-local/canary_state.json"
_POLICY_PROPOSALS_REL = ".eos-local/policy_proposals.json"
_DECISION_LEDGER_REL = ".eos-local/decision_ledger.json"
_DECISION_RATE_REL = ".eos-local/decision_rate.json"
_DECISION_LINEAGE_REL = ".eos-local/decision_lineage.json"
_FLIGHT_RECORDER_REL = ".eos-local/flight_recorder.jsonl"
_ROLLBACK_FENCE_REL = ".eos-local/rollback_fence.json"
_PRIVATE_POLICIES_DIR_REL = ".eos-local/private/policies"
_EXTERNAL_EFFECTS_REL = ".eos-local/external_effects_ledger.json"

MAX_POLICY_SNAPSHOTS = 50


def _resolve_primary_root(repo_root: Path | str) -> Path:
    """Resolve primary repository root offline (handling linked git worktrees without subprocess)."""
    base = Path(repo_root).expanduser().resolve()
    for cand in (base, *base.parents):
        git_entry = cand / ".git"
        if git_entry.is_dir():
            return cand
        if git_entry.is_file() and not git_entry.is_symlink():
            try:
                text = git_entry.read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                return cand
            if text.startswith("gitdir:"):
                raw_gd = text.split(":", 1)[1].strip()
                gd = Path(raw_gd)
                if not gd.is_absolute():
                    gd = (cand / gd).resolve()
                else:
                    gd = gd.resolve()
                # Worktree gitdir is typically <primary>/.git/worktrees/<name>
                if gd.parent.name == "worktrees" and gd.parent.parent.name == ".git":
                    return gd.parent.parent.parent.resolve()
            return cand
    return base


def _resolve_mandate_local_rel(root: Path, rel_path: str | Path) -> Path:
    p = Path(rel_path)
    parts = p.parts
    if parts and parts[0] in (".eos-local", ".cns-local"):
        # Fail closed if either candidate state directory is a symlink.
        for cand_name in (".cns-local", ".eos-local"):
            cand = root / cand_name
            if os.path.islink(str(cand)) or cand.is_symlink():
                return p
        rel_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local").relative_to(root)
        return rel_dir.joinpath(*parts[1:]) if len(parts) > 1 else rel_dir
    return p


def _assert_safe_local_path(
    root: Path,
    rel_path: str | Path,
    *,
    create_dir: bool = False,
    is_dir: bool = False,
) -> Path:
    """Verify every ancestor and leaf under ``root`` is symlink-free and inside ``root``."""
    resolved_rel = _resolve_mandate_local_rel(root, rel_path)
    parts = resolved_rel.parts
    cur = root
    for idx, part in enumerate(parts):
        cur = cur / part
        is_leaf = idx == len(parts) - 1
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise MandateError(f"Refusing symlinked governance path: {cur}")
        except OSError as exc:
            raise MandateError(f"Failed to inspect governance path {cur}: {exc}") from exc
        if not is_leaf or is_dir:
            if cur.exists():
                if not cur.is_dir():
                    raise MandateError(f"Expected directory for governance path: {cur}")
                try:
                    if not cur.resolve().is_relative_to(root):
                        raise MandateError(f"Governance directory escapes repo_root: {cur}")
                except OSError as exc:
                    raise MandateError(f"Failed to resolve {cur}: {exc}") from exc
            elif create_dir:
                cur.mkdir(parents=True, exist_ok=True)
                try:
                    os.chmod(cur, 0o700)
                except OSError:
                    pass
                if not cur.resolve().is_relative_to(root):
                    raise MandateError(f"Governance directory escapes repo_root: {cur}")
            else:
                return root / resolved_rel
    if not is_dir and cur.exists():
        if not cur.is_file():
            raise MandateError(f"Governance path is not a regular file: {cur}")
        try:
            if not cur.resolve().is_relative_to(root):
                raise MandateError(f"Governance file escapes repo_root: {cur}")
        except OSError as exc:
            raise MandateError(f"Failed to resolve governance file {cur}: {exc}") from exc
    return cur


def _resolve_mandates_yaml_file(root: Path) -> Path | None:
    """Resolve existing ``cns/mandates.yaml`` or legacy ``eos/mandates.yaml`` safely."""
    cand = _assert_safe_repo_file(root, "cns/mandates.yaml")
    if cand is not None:
        return cand
    return _assert_safe_repo_file(root, "eos/mandates.yaml")


def _target_mandates_yaml_path(root: Path) -> Path:
    """Resolve write target for ``mandates.yaml`` (preserving legacy ``eos/`` if present without ``cns/``)."""
    existing = _resolve_mandates_yaml_file(root)
    if existing is not None:
        return existing
    if (root / "eos").is_dir() and not (root / "cns").is_dir():
        return root / "eos" / "mandates.yaml"
    return root / "cns" / "mandates.yaml"


def _assert_safe_repo_file(root: Path, rel_path: str | Path) -> Path | None:
    """Check a tracked/optional repo file (e.g. ``eos/mandates.yaml``) is non-symlinked and inside ``root``."""
    parts = Path(rel_path).parts
    cur = root
    for idx, part in enumerate(parts):
        cur = cur / part
        is_leaf = idx == len(parts) - 1
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise MandateError(f"Refusing symlinked governance file/dir: {cur}")
        except OSError as exc:
            raise MandateError(f"Failed to inspect {cur}: {exc}") from exc
        if not cur.exists():
            return None
        if not is_leaf and not cur.is_dir():
            raise MandateError(f"Expected directory at {cur}")
    if not cur.is_file():
        raise MandateError(f"Expected regular file at {cur}")
    if not cur.resolve().is_relative_to(root):
        raise MandateError(f"Governance path escapes repo_root: {cur}")
    return cur


def _read_regular_file_nofollow(path: Path, *, require_private_mode: bool = False) -> str:
    """Open and read a regular file with ``O_NOFOLLOW``, optionally enforcing ``0o600`` mode."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise MandateError(f"Refusing unsafe/unreadable file {path}: {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise MandateError(f"Governance file is not a regular file: {path}")
        if require_private_mode and os.name != "nt":
            mode = stat.S_IMODE(st.st_mode)
            if mode & 0o077:
                raise MandateError(
                    f"Unsafe permissions 0o{mode:03o} on {path}; expected 0o600"
                )
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            return fh.read()
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def _load_private_json_doc(root: Path, rel_path: str, default: Any) -> Any:
    path = _assert_safe_local_path(root, rel_path, create_dir=False)
    if not path.exists():
        return copy.deepcopy(default)
    raw = _read_regular_file_nofollow(path, require_private_mode=True)
    if not raw.strip():
        return copy.deepcopy(default)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise MandateError(f"Corrupt governance JSON in {path}: {exc}") from exc
    return parsed


def _write_private_json_doc(root: Path, rel_path: str, payload: Any) -> Path:
    path = _assert_safe_local_path(root, rel_path, create_dir=True)
    atomic_write_json(path, payload, mode=0o600)
    return path


def _inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _INPROC_LOCK_GUARD:
        lock = _INPROC_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INPROC_LOCKS[key] = lock
        return lock


def _held_lock_kinds() -> list[str]:
    held = getattr(_HELD_LOCKS_TLS, "kinds", None)
    if held is None:
        held = []
        _HELD_LOCKS_TLS.kinds = held
    return held


@contextlib.contextmanager
def _non_nested_file_lock(root: Path, rel_lock_path: str, lock_kind: str) -> Iterator[Path]:
    held = _held_lock_kinds()
    if any(k != lock_kind for k in held):
        raise RuntimeError(
            f"Forbidden nested governance lock acquisition: {' -> '.join(held)} -> {lock_kind}"
        )
    if lock_kind in held:
        # Re-entrant same lock in same thread
        yield _assert_safe_local_path(root, rel_lock_path, create_dir=True)
        return

    lock_path = _assert_safe_local_path(root, rel_lock_path, create_dir=True)
    inproc = _inproc_lock_for(lock_path)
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
            held.append(lock_kind)
            try:
                yield lock_path
            finally:
                if held and held[-1] == lock_kind:
                    held.pop()
                elif lock_kind in held:
                    held.remove(lock_kind)
                if _fcntl is not None:
                    try:
                        _fcntl.flock(fd, _fcntl.LOCK_UN)
                    except OSError:
                        pass
        finally:
            os.close(fd)


@contextlib.contextmanager
def mandate_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/mandate.lock`` (never nest with other locks)."""
    root = _resolve_primary_root(repo_root)
    with _non_nested_file_lock(root, _MANDATE_LOCK_REL, "mandate_lock") as lp:
        yield lp


@contextlib.contextmanager
def decision_ledger_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/decision_ledger.lock`` (never nest with other locks)."""
    root = _resolve_primary_root(repo_root)
    with _non_nested_file_lock(root, _DECISION_LEDGER_LOCK_REL, "decision_ledger_lock") as lp:
        yield lp


@contextlib.contextmanager
def _flight_recorder_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire non-nested ``.eos-local/flight_recorder.lock`` (never nest with other locks)."""
    root = _resolve_primary_root(repo_root)
    with _non_nested_file_lock(root, _FLIGHT_RECORDER_LOCK_REL, "flight_recorder_lock") as lp:
        yield lp


def _utc_iso(now_ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(now_ts, tz=timezone.utc) if now_ts is not None else datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# ---------------------------------------------------------------------------
# Section 3: Pure Declarative Predicate AST & 8 Live Dials
# ---------------------------------------------------------------------------

ALLOWED_PREDICATE_OPERATORS: frozenset[str] = frozenset(
    {
        "eq",
        "neq",
        "in",
        "not_in",
        "contains_ci",
        "startswith_ci",
        "endswith_ci",
        "lt",
        "lte",
        "gt",
        "gte",
        "exists",
        "glob_exact",
        "has_tag",
    }
)

ALLOWED_PREDICATE_FIELDS: frozenset[str] = frozenset(
    {
        "action",
        "path",
        "paths",
        "target_layer",
        "actor",
        "actor_tier",
        "stage",
        "card_id",
        "epic",
        "department",
        "visibility",
        "source_visibility",
        "trust_tier",
        "channel",
        "tags",
        "knowledge_kind",
        "diff_loc",
        "diff_files",
        "estimated_cost_usd",
        "daily_spend_usd",
        "hourly_spend_usd",
        "has_verifier_pass",
        "has_evidence_citation",
        "contains_sender_pii",
        "introduces_sorry_or_axiom",
        "is_widening",
        "is_self_promotion",
        "toctou_signed",
        "severity",
        "kind",
        "stream",
        "branch",
        "repo",
        "target_repo",
        "autonomous",
    }
)

FORBIDDEN_EXECUTABLE_KEYS: frozenset[str] = frozenset(
    {
        "eval",
        "exec",
        "shell",
        "command",
        "regex",
        "pattern",
        "script",
        "code",
        "python",
    }
)

MAX_PREDICATE_DEPTH = 4
MAX_RULE_CLAUSES = 16
MAX_RULES_PER_POLICY = 200

DEFAULT_DIALS: dict[str, Any] = {
    "daily_cap_usd": 25.0,
    "spend_cap_hourly_usd": 8.0,
    "max_workers": 2,
    "max_waves": 1,
    "max_self_heal_retries": 2,
    "max_runner_invocations_per_hour": 12,
    "max_reflex_wakes_per_minute": 5,
    "auto_pr": "off",
}

DEFAULT_DISPUTE_ESCALATION: dict[str, Any] = {
    "max_stage": 4,
    "stage_1_auto": True,
    "stage_2_arbiter": True,
    "stage_3_cosign": True,
    "stage_4_human_required_for_blocking_decisions": True,
    "arbiter_cascade_limit": 1,
    "max_waves_after_arbiter": 1,
    "on_expire": "hold_until_human_resume",
}

_TIER_RANK: dict[str, int] = {"L0": 0, "L1": 1, "L2": 2, "L3": 3, "L4": 4}
_AUTO_PR_RANK: dict[str, int] = {"off": 0, "draft": 1}


def _find_forbidden_keys(obj: Any, *, prefix: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            ks = str(k).strip().lower()
            loc = f"{prefix}.{k}" if prefix else str(k)
            if ks in FORBIDDEN_EXECUTABLE_KEYS:
                hits.append(loc)
            hits.extend(_find_forbidden_keys(v, prefix=loc))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            hits.extend(_find_forbidden_keys(item, prefix=f"{prefix}[{idx}]"))
    return hits


def _validate_predicate_ast(node: Any, *, depth: int = 1, rule_id: str = "<rule>") -> tuple[int, list[str]]:
    errors: list[str] = []
    if depth > MAX_PREDICATE_DEPTH:
        return 0, [f"Rule {rule_id!r} exceeds max predicate depth {MAX_PREDICATE_DEPTH}"]
    if not isinstance(node, dict):
        return 0, [f"Rule {rule_id!r} predicate node must be a mapping"]

    bad_keys = FORBIDDEN_EXECUTABLE_KEYS & {str(k).strip().lower() for k in node.keys()}
    if bad_keys:
        return 0, [f"Rule {rule_id!r} contains forbidden executable/regex keys: {sorted(bad_keys)}"]

    if "all" in node or "any" in node:
        if "all" in node and "any" in node:
            return 0, [f"Rule {rule_id!r} node cannot specify both 'all' and 'any'"]
        key = "all" if "all" in node else "any"
        children = node.get(key)
        if not isinstance(children, list) or not children:
            return 0, [f"Rule {rule_id!r} '{key}' must be a non-empty list"]
        clauses = 0
        for child in children:
            c_cnt, c_errs = _validate_predicate_ast(child, depth=depth + 1, rule_id=rule_id)
            clauses += c_cnt
            errors.extend(c_errs)
        return clauses, errors

    if "not" in node:
        return _validate_predicate_ast(node.get("not"), depth=depth + 1, rule_id=rule_id)

    field = node.get("field")
    op = node.get("op")
    if not isinstance(field, str) or not field.strip():
        errors.append(f"Rule {rule_id!r} leaf predicate missing valid 'field'")
    elif field.strip() not in ALLOWED_PREDICATE_FIELDS:
        errors.append(f"Rule {rule_id!r} uses unknown predicate field {field!r}")
    if not isinstance(op, str) or op not in ALLOWED_PREDICATE_OPERATORS:
        errors.append(f"Rule {rule_id!r} uses disallowed operator {op!r}")
    if "value" not in node:
        errors.append(f"Rule {rule_id!r} leaf predicate missing 'value'")
    elif op in ("in", "not_in") and not isinstance(node["value"], (list, tuple, set, frozenset)):
        errors.append(f"Rule {rule_id!r} operator {op!r} requires a list value")
    elif op in ("lt", "lte", "gt", "gte"):
        val = node["value"]
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            errors.append(f"Rule {rule_id!r} numeric operator {op!r} requires finite numeric value")
    return 1, errors


def _op_eq(lhs: Any, rhs: Any) -> bool:
    if isinstance(lhs, bool) or isinstance(rhs, bool):
        return type(lhs) is bool and type(rhs) is bool and lhs == rhs
    if isinstance(lhs, (int, float)) and isinstance(rhs, (int, float)):
        return float(lhs) == float(rhs)
    if lhs is None or rhs is None:
        return lhs is None and rhs is None
    return str(lhs) == str(rhs)


def _op_in(lhs: Any, rhs: Any) -> bool:
    if not isinstance(rhs, (list, tuple, set, frozenset)):
        return False
    if isinstance(lhs, (list, tuple, set, frozenset)):
        return any(_op_eq(item, cand) for item in lhs for cand in rhs)
    return any(_op_eq(lhs, cand) for cand in rhs)


def _to_finite_float(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if math.isfinite(f) else None
    try:
        f = float(str(val).strip())
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _eval_leaf(field: str, op: str, value: Any, context: dict[str, Any]) -> bool:
    # Support path/paths alias smoothly
    if field == "path" and "path" not in context and isinstance(context.get("paths"), list) and context["paths"]:
        lhs = context["paths"][0]
    else:
        lhs = context.get(field)

    if op == "exists":
        present = lhs is not None and lhs != "" and lhs != []
        return present if bool(value) else (not present)
    if op == "eq":
        return _op_eq(lhs, value)
    if op == "neq":
        return not _op_eq(lhs, value)
    if op == "in":
        return _op_in(lhs, value)
    if op == "not_in":
        return not _op_in(lhs, value)
    if op == "contains_ci":
        if lhs is None:
            return False
        needle = str(value).lower()
        if isinstance(lhs, (list, tuple, set, frozenset)):
            return any(needle in str(x).lower() for x in lhs)
        return needle in str(lhs).lower()
    if op == "startswith_ci":
        if lhs is None:
            return False
        return str(lhs).lower().startswith(str(value).lower())
    if op == "endswith_ci":
        if lhs is None:
            return False
        return str(lhs).lower().endswith(str(value).lower())
    if op in ("lt", "lte", "gt", "gte"):
        f_lhs = _to_finite_float(lhs)
        f_rhs = _to_finite_float(value)
        if f_lhs is None or f_rhs is None:
            return False
        if op == "lt":
            return f_lhs < f_rhs
        if op == "lte":
            return f_lhs <= f_rhs
        if op == "gt":
            return f_lhs > f_rhs
        return f_lhs >= f_rhs
    if op == "glob_exact":
        if lhs is None:
            return False
        candidates = list(lhs) if isinstance(lhs, (list, tuple, set, frozenset)) else [lhs]
        pat = _normalize_rel_path(str(value))
        for cand in candidates:
            norm = _normalize_rel_path(str(cand))
            if _match_path_pattern(norm, pat):
                return True
        return False
    if op == "has_tag":
        target = str(value or "").strip().lower()
        if not target or lhs is None:
            return False
        if isinstance(lhs, (list, tuple, set, frozenset)):
            return any(str(t).strip().lower() == target for t in lhs)
        return any(t.strip().lower() == target for t in str(lhs).split(","))
    return False


def evaluate_predicate(node: dict[str, Any], context: dict[str, Any], *, _depth: int = 1) -> bool:
    """Evaluate a declarative predicate AST against ``context`` in O(n) pure Python."""
    if _depth > MAX_PREDICATE_DEPTH or not isinstance(node, dict):
        return False
    if "all" in node:
        children = node.get("all")
        if not isinstance(children, list) or not children:
            return False
        return all(evaluate_predicate(c, context, _depth=_depth + 1) for c in children)
    if "any" in node:
        children = node.get("any")
        if not isinstance(children, list) or not children:
            return False
        return any(evaluate_predicate(c, context, _depth=_depth + 1) for c in children)
    if "not" in node:
        return not evaluate_predicate(node["not"], context, _depth=_depth + 1)
    field = str(node.get("field") or "").strip()
    op = str(node.get("op") or "").strip()
    if field not in ALLOWED_PREDICATE_FIELDS or op not in ALLOWED_PREDICATE_OPERATORS or "value" not in node:
        return False
    return _eval_leaf(field, op, node["value"], context)


# ---------------------------------------------------------------------------
# Section 4: Governance Loader, Hot-Reload Cache, Mandate Epoch & Snapshot Ring
# ---------------------------------------------------------------------------

_GOV_CACHE_LOCK = threading.Lock()
_GOV_CACHE: dict[str, dict[str, Any]] = {}


def clear_governance_cache() -> None:
    """Clear the process-level stat-validated governance hot-reload cache."""
    with _GOV_CACHE_LOCK:
        _GOV_CACHE.clear()


def _resolve_raw_master_policy_path(
    master_policy_path: Path | str | None,
    *,
    allow_env_override: bool | None = None,
) -> Path:
    if master_policy_path is not None:
        return Path(master_policy_path).expanduser()
    env_override = cns_config.get_env("CNS_MASTER_POLICY_PATH", "EOS_MASTER_POLICY_PATH").strip()
    if env_override:
        allowed = (
            bool(allow_env_override)
            if allow_env_override is not None
            else bool(os.environ.get("PYTEST_CURRENT_TEST", "").strip())
        )
        if allowed:
            return Path(env_override).expanduser()
        warnings.warn(
            "Ignoring CNS_MASTER_POLICY_PATH outside test mode; using default global master_policy.yaml",
            RuntimeWarning,
            stacklevel=2,
        )
    global_home = cns_config.get_env("CNS_GLOBAL_HOME", "EOS_GLOBAL_HOME").strip()
    if global_home:
        return Path(global_home).expanduser() / "master_policy.yaml"
    return cns_config.resolve_global_file("master_policy.yaml")


def _stat_sig(path: Path) -> tuple[Any, ...]:
    try:
        st = os.lstat(str(path))
        return (str(path), True, int(st.st_mtime_ns), int(st.st_size), int(st.st_ino), stat.S_ISLNK(st.st_mode))
    except OSError:
        return (str(path), False, 0, 0, 0, False)


def _load_yaml_mapping_strict(path: Path) -> dict[str, Any]:
    raw = _read_regular_file_nofollow(path, require_private_mode=False)
    if not raw.strip():
        return {}
    try:
        parsed = cns_config.yaml_safe_load(raw)
    except Exception as exc:
        raise MandateError(f"Failed to parse YAML {path}: {exc}") from exc
    if parsed is None:
        return {}
    if not isinstance(parsed, dict):
        raise MandateError(f"Governance YAML {path} must be a mapping")
    return parsed


def _load_constitution_layer(
    root: Path,
    master_raw: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Load Layer 0.5 Default EOS AI Constitution + optional human-authored ``eos/constitution.yaml``."""
    errors: list[str] = []
    default_const = cns_blueprints.load_default_constitution()
    base_yaml = copy.deepcopy(default_const["yaml"])
    articles = list(base_yaml.get("articles") or [])
    custom_loaded: dict[str, Any] | None = None
    custom_sha256: str | None = None

    pinned_sha = str(
        master_raw.get("pinned_constitution_sha256")
        or (master_raw.get("governance") or {}).get("pinned_constitution_sha256")
        or ""
    ).strip()

    try:
        custom_path = _assert_safe_repo_file(root, "cns/constitution.yaml")
        if custom_path is None:
            custom_path = _assert_safe_repo_file(root, "eos/constitution.yaml")
    except MandateError as exc:
        errors.append(str(exc))
        custom_path = None

    if custom_path is not None:
        try:
            custom_loaded = _load_yaml_mapping_strict(custom_path)
            if custom_loaded.get("immutable_to_agents") is False:
                errors.append("eos/constitution.yaml cannot set immutable_to_agents: false")
            if custom_loaded.get("fair_competition_clause") is False:
                errors.append("eos/constitution.yaml cannot disable fair_competition_clause")
            custom_sha256 = _canonical_sha256(custom_loaded)
            if pinned_sha and custom_sha256 != pinned_sha:
                errors.append(
                    f"eos/constitution.yaml sha256 ({custom_sha256[:12]}) does not match master_policy pin ({pinned_sha[:12]})"
                )
            # Human-authored constitution may extend with additional principles/clauses, never drop Articles I-V
            extra_articles = custom_loaded.get("articles")
            if isinstance(extra_articles, list):
                by_id = {str(a.get("id") or ""): a for a in articles if isinstance(a, dict)}
                for item in extra_articles:
                    if not isinstance(item, dict):
                        errors.append("eos/constitution.yaml articles entries must be mappings")
                        continue
                    aid = str(item.get("id") or "").strip()
                    if aid in by_id and item.get("disabled") is True:
                        errors.append(f"eos/constitution.yaml cannot disable built-in {aid}")
                    elif aid and aid not in by_id:
                        articles.append(item)
        except MandateError as exc:
            errors.append(str(exc))

    try:
        custom_md = _assert_safe_repo_file(root, "cns/constitution.md")
        if custom_md is None:
            custom_md = _assert_safe_repo_file(root, "eos/constitution.md")
        if custom_md is not None:
            _read_regular_file_nofollow(custom_md, require_private_mode=False)
    except MandateError as exc:
        errors.append(str(exc))

    bundle = {
        "layer": "0.5",
        "id": str(base_yaml.get("id") or "eos-default-ai-constitution"),
        "name": str(base_yaml.get("name") or "Default EOS AI Constitution"),
        "immutable_to_agents": True,
        "fair_competition_clause": True,
        "articles": articles,
        "default_sha256": default_const["sha256"],
        "custom_sha256": custom_sha256,
        "has_custom_extension": custom_loaded is not None,
        "markdown": default_const["markdown"],
        "references": list(base_yaml.get("references") or []),
    }
    return bundle, errors


def _extract_sop_policies(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Load shared ``SOP-*`` rule/dial overrides from ``cns/sops/*.yaml`` / ``eos/sops/*.yaml`` and ``specs/**/_cns/work/SOP-*.md``."""
    layers: list[dict[str, Any]] = []
    errors: list[str] = []

    for rel_sop_parent in ("cns", "eos"):
        cns_sops_dir = root / rel_sop_parent / "sops"
        if cns_sops_dir.is_symlink():
            errors.append(f"Refusing symlinked SOP directory: {cns_sops_dir}")
            return layers, errors
        if cns_sops_dir.is_dir():
            for yml in sorted(cns_sops_dir.glob("*.yaml")):
                if yml.is_symlink():
                    errors.append(f"Refusing symlinked SOP YAML: {yml}")
                    continue
                try:
                    data = _load_yaml_mapping_strict(yml)
                    if data:
                        data["_layer_source"] = f"sop:{yml.name}"
                        layers.append(data)
                except MandateError as exc:
                    errors.append(str(exc))

    specs_dir = root / "specs"
    if specs_dir.is_dir() and not specs_dir.is_symlink():
        sop_cards = sorted(
            set(specs_dir.glob("**/_cns/work/SOP-*.md")) | set(specs_dir.glob("**/_eos/work/SOP-*.md"))
        )
        for sop_md in sop_cards:
            if sop_md.is_symlink():
                errors.append(f"Refusing symlinked SOP card: {sop_md}")
                continue
            try:
                text = _read_regular_file_nofollow(sop_md)
            except MandateError as exc:
                errors.append(str(exc))
                continue
            if not text.startswith("---\n"):
                continue
            parts = text.split("\n---\n", 1)
            if len(parts) < 2:
                continue
            try:
                meta = cns_config.yaml_safe_load(parts[0][4:])
            except Exception as exc:
                errors.append(f"Failed to parse SOP frontmatter {sop_md}: {exc}")
                continue
            if not isinstance(meta, dict):
                continue
            if str(meta.get("status") or "").lower() in ("dropped", "moved", "superseded"):
                continue
            if meta.get("superseded_by"):
                continue
            if isinstance(meta.get("rules"), list) or isinstance(meta.get("dials"), dict):
                layers.append(
                    {
                        "rules": meta.get("rules") or [],
                        "dials": meta.get("dials") or {},
                        "enforcement_mode": meta.get("enforcement_mode"),
                        "self_improvement_tier": meta.get("self_improvement_tier"),
                        "_layer_source": f"sop_card:{sop_md.stem}",
                    }
                )
    return layers, errors


def _load_private_dept_policies(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    layers: list[dict[str, Any]] = []
    errors: list[str] = []
    try:
        priv_dir = _assert_safe_local_path(root, _PRIVATE_POLICIES_DIR_REL, create_dir=False, is_dir=True)
    except MandateError as exc:
        return layers, [str(exc)]
    # Check .eos-local/private symlink if exists
    priv_parent = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local") / "private"
    if priv_parent.is_symlink() or priv_dir.is_symlink():
        return layers, [f"Refusing symlinked private policies directory: {priv_dir}"]
    if not priv_dir.is_dir():
        return layers, errors
    for yml in sorted(priv_dir.glob("*.yaml")):
        if yml.is_symlink():
            errors.append(f"Refusing symlinked private policy file: {yml}")
            continue
        try:
            raw = _read_regular_file_nofollow(yml, require_private_mode=True)
            parsed = cns_config.yaml_safe_load(raw) if raw.strip() else {}
            if parsed is None:
                parsed = {}
            if not isinstance(parsed, dict):
                errors.append(f"Private policy {yml.name} must be a mapping")
                continue
            d_copy = dict(parsed)
            d_copy["_layer_source"] = f"private:{yml.name}"
            layers.append(d_copy)
        except Exception as exc:
            errors.append(f"Failed loading private policy {yml.name}: {exc}")
    return layers, errors


def _read_mandate_state_unlocked(root: Path) -> dict[str, Any]:
    default = {
        "schema_version": 1,
        "mandate_epoch": 1,
        "policy_bundle_sha256": "",
        "updated_at_utc": None,
        "updated_by": None,
        "reason": "",
    }
    data = _load_private_json_doc(root, _MANDATE_STATE_REL, default)
    if not isinstance(data, dict):
        raise MandateError("mandate_state.json must be a JSON object")
    ep = data.get("mandate_epoch", 1)
    if isinstance(ep, bool) or not isinstance(ep, int) or ep < 1:
        raise MandateError(f"Invalid mandate_epoch in {_MANDATE_STATE_REL}: {ep!r}")
    return {
        "schema_version": int(data.get("schema_version") or 1),
        "mandate_epoch": ep,
        "policy_bundle_sha256": str(data.get("policy_bundle_sha256") or ""),
        "updated_at_utc": data.get("updated_at_utc"),
        "updated_by": data.get("updated_by"),
        "reason": str(data.get("reason") or ""),
    }


def _bump_epoch_unlocked(
    root: Path,
    *,
    reason: str = "",
    actor: str = "human",
    policy_bundle_sha256: str | None = None,
) -> dict[str, Any]:
    state = _read_mandate_state_unlocked(root)
    state["mandate_epoch"] = int(state["mandate_epoch"]) + 1
    if policy_bundle_sha256 is not None:
        state["policy_bundle_sha256"] = str(policy_bundle_sha256)
    state["updated_at_utc"] = _utc_iso()
    state["updated_by"] = str(actor or "human")
    state["reason"] = str(reason or "")
    _write_private_json_doc(root, _MANDATE_STATE_REL, state)
    return state


def get_mandate_epoch(repo_root: Path | str) -> int:
    """Return the canonical monotonic ``mandate_epoch`` (>= 1) for ``repo_root``."""
    root = _resolve_primary_root(repo_root)
    return int(_read_mandate_state_unlocked(root)["mandate_epoch"])


def bump_mandate_epoch(
    repo_root: Path | str,
    *,
    reason: str = "",
    actor: str = "human",
    policy_bundle_sha256: str | None = None,
) -> dict[str, Any]:
    """Monotonically increment ``mandate_epoch`` under ``mandate_lock`` and log to Flight Recorder."""
    root = _resolve_primary_root(repo_root)
    with mandate_lock(root):
        state = _bump_epoch_unlocked(
            root,
            reason=reason,
            actor=actor,
            policy_bundle_sha256=policy_bundle_sha256,
        )
    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="mandate_epoch_bumped",
        summary=f"Policy epoch incremented to v{state['mandate_epoch']}: {reason or 'update'}",
        actor=actor,
        mandate_epoch=state["mandate_epoch"],
        metadata={"reason": reason},
    )
    return state


def _clamp_dials(base: dict[str, Any], raw_dials: Any) -> dict[str, Any]:
    if not isinstance(raw_dials, dict):
        return base
    out = dict(base)
    dc = _to_finite_float(raw_dials.get("daily_cap_usd"))
    if dc is not None and dc > 0:
        out["daily_cap_usd"] = min(float(out["daily_cap_usd"]), dc)
    hc = _to_finite_float(raw_dials.get("spend_cap_hourly_usd"))
    if hc is not None and hc > 0:
        out["spend_cap_hourly_usd"] = min(float(out["spend_cap_hourly_usd"]), hc)
    out["spend_cap_hourly_usd"] = min(float(out["spend_cap_hourly_usd"]), float(out["daily_cap_usd"]))

    for ik, lo in (
        ("max_workers", 0),
        ("max_waves", 1),
        ("max_self_heal_retries", 0),
        ("max_runner_invocations_per_hour", 1),
        ("max_reflex_wakes_per_minute", 1),
    ):
        val = raw_dials.get(ik)
        if val is not None and not isinstance(val, bool) and isinstance(val, int) and val >= lo:
            out[ik] = min(int(out[ik]), val)

    if "auto_pr" in raw_dials and raw_dials["auto_pr"] is not None:
        ap = str(raw_dials["auto_pr"]).strip().lower()
        if ap in _AUTO_PR_RANK:
            if _AUTO_PR_RANK[ap] < _AUTO_PR_RANK.get(str(out["auto_pr"]), 0):
                out["auto_pr"] = ap
        else:
            out["auto_pr"] = "off"
    return out


def _clamp_tier(cur: str, raw_tier: Any) -> str:
    if raw_tier is None:
        return cur
    cand = str(raw_tier).strip().upper()
    if cand in _TIER_RANK and _TIER_RANK[cand] < _TIER_RANK[cur]:
        return cand
    return cur


def _load_overrides_unlocked(root: Path, *, now_ts: float | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return ``(all_records, active_overrides, expired_hold_overrides)``."""
    data = _load_private_json_doc(root, _MANDATE_OVERRIDES_REL, {"schema_version": 1, "overrides": []})
    if not isinstance(data, dict) or not isinstance(data.get("overrides"), list):
        raise MandateError("mandate_overrides.json must contain an 'overrides' list")
    now = time.time() if now_ts is None else float(now_ts)
    records: list[dict[str, Any]] = []
    active: list[dict[str, Any]] = []
    expired_holds: list[dict[str, Any]] = []
    for item in data["overrides"]:
        if not isinstance(item, dict):
            raise MandateError("mandate_overrides.json entry must be an object")
        records.append(dict(item))
        if item.get("cleared"):
            continue
        exp = _to_finite_float(item.get("expires_at_epoch"))
        on_exp = str(item.get("on_expire") or "hold_until_human_resume").strip().lower()
        if exp is None or now < exp:
            active.append(dict(item))
        elif on_exp == "hold_until_human_resume":
            expired_holds.append(dict(item))
    return records, active, expired_holds


def get_freeze_state(repo_root: Path | str) -> dict[str, Any]:
    """Return autopilot soft-freeze state from ``0o600 .eos-local/autopilot_freeze.json``."""
    root = _resolve_primary_root(repo_root)
    default = {"schema_version": 1, "frozen": False, "reason": "", "actor": "", "updated_at_utc": None}
    data = _load_private_json_doc(root, _AUTOPILOT_FREEZE_REL, default)
    if not isinstance(data, dict):
        raise MandateError("autopilot_freeze.json must be a JSON object")
    return {
        "schema_version": int(data.get("schema_version") or 1),
        "frozen": bool(data.get("frozen", False)),
        "reason": str(data.get("reason") or ""),
        "actor": str(data.get("actor") or ""),
        "updated_at_utc": data.get("updated_at_utc"),
    }


def is_autopilot_frozen(repo_root: Path | str) -> bool:
    """Return True if Autopilot soft safe-mode freeze is active (fails closed on corrupt state)."""
    try:
        return bool(get_freeze_state(repo_root).get("frozen", False))
    except MandateError:
        return True


def freeze_autopilot(repo_root: Path | str, *, reason: str, actor: str = "human") -> dict[str, Any]:
    """Enable Soft Safe Mode freeze on Autopilot under ``mandate_lock``."""
    root = _resolve_primary_root(repo_root)
    clean_reason = str(reason or "").strip() or "Soft safe mode freeze"
    with mandate_lock(root):
        payload = {
            "schema_version": 1,
            "frozen": True,
            "reason": clean_reason,
            "actor": str(actor or "human"),
            "updated_at_utc": _utc_iso(),
        }
        _write_private_json_doc(root, _AUTOPILOT_FREEZE_REL, payload)
        state = _bump_epoch_unlocked(root, reason=f"freeze_autopilot: {clean_reason}", actor=actor)
    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="autopilot_frozen",
        summary=f"Autopilot soft-frozen: {clean_reason}",
        actor=actor,
        mandate_epoch=state["mandate_epoch"],
    )
    return {**payload, "ok": True, "mandate_epoch": state["mandate_epoch"]}


def unfreeze_autopilot(repo_root: Path | str, *, reason: str = "human_unfreeze", actor: str = "human") -> dict[str, Any]:
    """Clear Soft Safe Mode freeze (human-only) under ``mandate_lock``."""
    if str(actor or "").strip().lower() != "human" and actor != "owner":
        raise MandateError("Only a human owner may unfreeze Autopilot")
    root = _resolve_primary_root(repo_root)
    clean_reason = str(reason or "").strip() or "human_unfreeze"
    with mandate_lock(root):
        payload = {
            "schema_version": 1,
            "frozen": False,
            "reason": clean_reason,
            "actor": str(actor or "human"),
            "updated_at_utc": _utc_iso(),
        }
        _write_private_json_doc(root, _AUTOPILOT_FREEZE_REL, payload)
        state = _bump_epoch_unlocked(root, reason=f"unfreeze_autopilot: {clean_reason}", actor=actor)
    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="autopilot_unfrozen",
        summary=f"Autopilot freeze cleared: {clean_reason}",
        actor=actor,
        mandate_epoch=state["mandate_epoch"],
    )
    return {**payload, "ok": True, "mandate_epoch": state["mandate_epoch"]}


def get_cooloff_state(repo_root: Path | str, *, now_ts: float | None = None) -> dict[str, Any]:
    """Return consecutive-rollback / rejected-Auto-PR 24h auto-cooloff state."""
    root = _resolve_primary_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    cutoff = now - 86400.0
    default = {"schema_version": 1, "events": [], "manually_cleared_at": 0.0}
    data = _load_private_json_doc(root, _TRUST_COOLOFF_REL, default)
    if not isinstance(data, dict):
        raise MandateError("trust_cooloff.json must be a JSON object")
    cleared_at = float(data.get("manually_cleared_at") or 0.0)
    raw_events = data.get("events")
    if not isinstance(raw_events, list):
        raise MandateError("trust_cooloff.json 'events' must be a list")

    recent = [
        e for e in raw_events
        if isinstance(e, dict)
        and (_to_finite_float(e.get("ts")) or 0.0) >= max(cutoff, cleared_at)
    ]
    rollbacks_24h = sum(1 for e in recent if e.get("kind") == "rollback")
    rejected_auto_prs_24h = sum(1 for e in recent if e.get("kind") == "rejected_auto_pr")

    try:
        cfg = cns_config.load_repo_config(repo_root=root)
        ap_cfg = cns_config.load_autopilot_v2_config(cfg)
        rb_thresh = int(ap_cfg.get("consecutive_rollback_cooloff_threshold") or 2)
        pr_thresh = int(ap_cfg.get("rejected_pr_cooloff_threshold") or 3)
    except Exception:
        rb_thresh, pr_thresh = 2, 3

    active = (rollbacks_24h >= rb_thresh) or (rejected_auto_prs_24h >= pr_thresh)
    return {
        "schema_version": 1,
        "cooloff_active": active,
        "rollbacks_24h": rollbacks_24h,
        "rejected_auto_prs_24h": rejected_auto_prs_24h,
        "rollback_threshold": rb_thresh,
        "rejected_pr_threshold": pr_thresh,
        "demoted_arbiter_to_human": active,
        "forced_auto_pr": "off" if active else None,
        "forced_max_waves": 1 if active else None,
        "forced_on_expire": "hold_until_human_resume" if active else None,
        "events": recent,
    }


def record_cooloff_event(
    repo_root: Path | str,
    kind: str = "rollback",
    *,
    ref_id: str = "",
    reason: str = "",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Record a ``rollback`` or ``rejected_auto_pr`` event and return updated cooloff state."""
    if kind not in ("rollback", "rejected_auto_pr"):
        raise MandateError(f"Invalid cooloff event kind {kind!r}; expected 'rollback' or 'rejected_auto_pr'")
    root = _resolve_primary_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    cutoff = now - 86400.0
    with mandate_lock(root):
        default = {"schema_version": 1, "events": [], "manually_cleared_at": 0.0}
        data = _load_private_json_doc(root, _TRUST_COOLOFF_REL, default)
        if not isinstance(data, dict):
            data = dict(default)
        events = [
            e for e in (data.get("events") or [])
            if isinstance(e, dict) and (_to_finite_float(e.get("ts")) or 0.0) >= cutoff
        ]
        events.append(
            {
                "kind": kind,
                "ref_id": str(ref_id or ""),
                "reason": str(reason or ""),
                "ts": now,
                "ts_utc": _utc_iso(now),
            }
        )
        data["events"] = events[-200:]
        _write_private_json_doc(root, _TRUST_COOLOFF_REL, data)
    clear_governance_cache()
    state = get_cooloff_state(root, now_ts=now)
    append_flight_recorder(
        root,
        event_type="cooloff_event_recorded",
        summary=f"Cooloff event '{kind}' recorded (active={state['cooloff_active']})",
        actor="system",
        metadata={"kind": kind, "ref_id": ref_id, "cooloff_active": state["cooloff_active"]},
    )
    return state


def reset_cooloff(repo_root: Path | str, *, actor: str = "human", reason: str = "human_reset", now_ts: float | None = None) -> dict[str, Any]:
    """Human-only reset of active auto-cooloff state under ``mandate_lock``."""
    if str(actor or "").strip().lower() not in ("human", "owner"):
        raise MandateError("Only a human owner may reset auto-cooloff")
    root = _resolve_primary_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    with mandate_lock(root):
        data = {"schema_version": 1, "events": [], "manually_cleared_at": now, "reason": str(reason or "")}
        _write_private_json_doc(root, _TRUST_COOLOFF_REL, data)
        ep_state = _bump_epoch_unlocked(root, reason=f"reset_cooloff: {reason}", actor=actor)
    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="cooloff_reset",
        summary=f"Auto-cooloff reset by human: {reason}",
        actor=actor,
        mandate_epoch=ep_state["mandate_epoch"],
    )
    return {"ok": True, "cooloff_active": False, "mandate_epoch": ep_state["mandate_epoch"]}


def get_canary_state(repo_root: Path | str) -> dict[str, Any]:
    """Return Post-Config-Change Wave-1 Canary Gate state."""
    root = _resolve_primary_root(repo_root)
    default = {
        "schema_version": 1,
        "canary_active": False,
        "reason": "",
        "activated_at_utc": None,
        "mandate_epoch": 1,
    }
    data = _load_private_json_doc(root, _CANARY_STATE_REL, default)
    if not isinstance(data, dict):
        raise MandateError("canary_state.json must be a JSON object")
    return {
        "schema_version": int(data.get("schema_version") or 1),
        "canary_active": bool(data.get("canary_active", False)),
        "reason": str(data.get("reason") or ""),
        "activated_at_utc": data.get("activated_at_utc"),
        "mandate_epoch": int(data.get("mandate_epoch") or 1),
    }


def is_canary_active(repo_root: Path | str) -> bool:
    """Return True if Wave-1 Canary Gate (max_workers=1, max_waves=1) is active."""
    try:
        return bool(get_canary_state(repo_root).get("canary_active", False))
    except MandateError:
        return True


def unlock_canary(repo_root: Path | str, *, actor: str = "human", reason: str = "human_canary_unlock") -> dict[str, Any]:
    """Human-only unlock of the Post-Config-Change Wave-1 Canary Gate."""
    if str(actor or "").strip().lower() not in ("human", "owner"):
        raise MandateError("Only a human owner may unlock the Wave-1 Canary Gate")
    root = _resolve_primary_root(repo_root)
    with mandate_lock(root):
        payload = {
            "schema_version": 1,
            "canary_active": False,
            "reason": str(reason or "human_canary_unlock"),
            "unlocked_by": str(actor),
            "unlocked_at_utc": _utc_iso(),
        }
        _write_private_json_doc(root, _CANARY_STATE_REL, payload)
        ep_state = _bump_epoch_unlocked(root, reason=f"unlock_canary: {reason}", actor=actor)
    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="canary_unlocked",
        summary=f"Wave-1 Canary Gate unlocked by human: {reason}",
        actor=actor,
        mandate_epoch=ep_state["mandate_epoch"],
    )
    return {**payload, "ok": True, "mandate_epoch": ep_state["mandate_epoch"]}


def is_governance_configured(repo_root: Path | str) -> bool:
    """Zero-tax detector: False when ``mandates.yaml`` is absent and no overrides/decisions/governance exist."""
    root = _resolve_primary_root(repo_root)
    for rel in ("cns/mandates.yaml", "eos/mandates.yaml", "cns/constitution.yaml", "eos/constitution.yaml"):
        p = root / rel
        if p.exists() or p.is_symlink():
            return True
    try:
        cfg = cns_config.load_repo_config(repo_root=root)
        gov_cfg = cns_config.load_governance_config(cfg)
        if gov_cfg.get("enabled"):
            return True
    except Exception:
        return True

    # Check active/held overrides
    try:
        _, active_ov, exp_holds = _load_overrides_unlocked(root)
        if active_ov or exp_holds:
            return True
    except MandateError:
        return True

    # Check open/pending/rolled-back decisions
    try:
        dl = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"decisions": {}})
        decisions = dl.get("decisions") if isinstance(dl, dict) else None
        if isinstance(decisions, dict):
            for dec in decisions.values():
                if isinstance(dec, dict) and dec.get("status") in ("pending", "open", "rolled_back"):
                    return True
    except MandateError:
        return True

    # Check freeze / cooloff / canary
    if is_autopilot_frozen(root) or is_canary_active(root):
        return True
    try:
        if get_cooloff_state(root).get("cooloff_active"):
            return True
    except MandateError:
        return True
    return False


def _compute_governance_stat_sig(root: Path, mp_path: Path) -> tuple[Any, ...]:
    local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    paths = [
        mp_path,
        mp_path.parent,
        root / "cns" / "cns_repo_config.yaml",
        root / "eos" / "cns_repo_config.yaml",
        root / "framework" / "cns_repo_config.yaml",
        root / "cns" / "constitution.yaml",
        root / "cns" / "constitution.md",
        root / "cns" / "mandates.yaml",
        root / "eos" / "constitution.yaml",
        root / "eos" / "constitution.md",
        root / "eos" / "mandates.yaml",
        local_dir / "mandate_state.json",
        local_dir / "mandate_overrides.json",
        local_dir / "autopilot_freeze.json",
        local_dir / "trust_cooloff.json",
        local_dir / "canary_state.json",
        local_dir / "private" / "policies",
        root / "cns" / "sops",
        root / "eos" / "sops",
    ]
    sigs = [_stat_sig(p) for p in paths]
    priv_dir = local_dir / "private" / "policies"
    if priv_dir.is_dir() and not priv_dir.is_symlink():
        for p in sorted(priv_dir.glob("*.yaml")):
            sigs.append(_stat_sig(p))
    for sop_parent in ("cns", "eos"):
        sops_dir = root / sop_parent / "sops"
        if sops_dir.is_dir() and not sops_dir.is_symlink():
            for p in sorted(sops_dir.glob("*.yaml")):
                sigs.append(_stat_sig(p))
    return tuple(sigs)


def load_effective_governance(
    repo_root: Path | str,
    *,
    master_policy_path: Path | str | None = None,
    master_policy: dict[str, Any] | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Single Source of Truth for effective governance across Layers 0 -> 0.5 -> 1 -> 2 -> 3.

    Uses ``(st_mtime_ns, st_size, st_ino)`` stat signatures for zero-restart hot reload.
    Any symlink, unsafe permission, or parse error fails closed (``fail_closed=True``,
    ``all_human=True``, ``default_verdict="hold_for_human"``).
    """
    root = _resolve_primary_root(repo_root)
    raw_mp = _resolve_raw_master_policy_path(master_policy_path)
    now = time.time() if now_ts is None else float(now_ts)
    stat_sig = _compute_governance_stat_sig(root, raw_mp)

    if master_policy is None:
        with _GOV_CACHE_LOCK:
            cached = _GOV_CACHE.get(str(root))
            if cached and cached.get("stat_sig") == stat_sig and cached.get("mp_path") == str(raw_mp):
                next_exp = cached.get("next_expiry")
                if next_exp is None or now < float(next_exp):
                    res = copy.deepcopy(cached["gov"])
                    res["hot_reloaded"] = False
                    return res

    errors: list[str] = []
    warnings: list[str] = []

    # Layer 1: Master policy (~/.eos/master_policy.yaml)
    master_raw: dict[str, Any] = {}
    if master_policy is not None:
        master_raw = dict(master_policy) if isinstance(master_policy, dict) else {}
    else:
        try:
            if os.path.islink(str(raw_mp.parent)) or raw_mp.parent.is_symlink():
                raise MandateError(f"Refusing symlinked global EOS directory: {raw_mp.parent}")
            if os.path.islink(str(raw_mp)) or raw_mp.is_symlink():
                raise MandateError(f"Refusing symlinked master_policy.yaml: {raw_mp}")
            if raw_mp.exists():
                master_raw = _load_yaml_mapping_strict(raw_mp)
        except MandateError as exc:
            errors.append(str(exc))

    # Layer 0.5: Default EOS AI Constitution + optional human eos/constitution.yaml
    constitution, const_errs = _load_constitution_layer(root, master_raw)
    errors.extend(const_errs)

    # Repo config (cns_repo_config.yaml)
    repo_cfg = cns_config.load_repo_config(repo_root=root)
    gov_cfg = cns_config.load_governance_config(repo_cfg, master_policy=master_raw)
    ap_cfg = cns_config.load_autopilot_v2_config(repo_cfg, master_policy=master_raw)

    # Layer 2a: cns/mandates.yaml (or legacy eos/mandates.yaml)
    mandates_raw: dict[str, Any] = {}
    has_mandates_yaml = False
    try:
        mandates_path = _resolve_mandates_yaml_file(root)
        if mandates_path is not None:
            has_mandates_yaml = True
            mandates_raw = _load_yaml_mapping_strict(mandates_path)
    except MandateError as exc:
        has_mandates_yaml = True
        errors.append(str(exc))

    # Layer 2b: Shared SOP-* + Private Dept Policies (.eos-local/private/policies/*.yaml)
    sop_layers, sop_errs = _extract_sop_policies(root)
    errors.extend(sop_errs)
    priv_layers, priv_errs = _load_private_dept_policies(root)
    errors.extend(priv_errs)

    # Layer 3: .eos-local/mandate_overrides.json
    all_overrides: list[dict[str, Any]] = []
    active_overrides: list[dict[str, Any]] = []
    expired_holds: list[dict[str, Any]] = []
    try:
        all_overrides, active_overrides, expired_holds = _load_overrides_unlocked(root, now_ts=now)
    except MandateError as exc:
        errors.append(str(exc))

    # Safety state files
    try:
        mandate_state = _read_mandate_state_unlocked(root)
    except MandateError as exc:
        errors.append(str(exc))
        mandate_state = {"mandate_epoch": 1, "policy_bundle_sha256": ""}

    try:
        freeze_state = get_freeze_state(root)
    except MandateError as exc:
        errors.append(str(exc))
        freeze_state = {"frozen": True, "reason": str(exc)}

    try:
        cooloff_state = get_cooloff_state(root, now_ts=now)
    except MandateError as exc:
        errors.append(str(exc))
        cooloff_state = {"cooloff_active": True, "demoted_arbiter_to_human": True}

    try:
        canary_state = get_canary_state(root)
    except MandateError as exc:
        errors.append(str(exc))
        canary_state = {"canary_active": True}

    # Combine Dials & tier monotonically across explicit repo_cfg -> master -> repo mandates -> SOP -> private
    raw_gov_cfg = repo_cfg.get("governance") if isinstance(repo_cfg.get("governance"), dict) else {}
    raw_ap_cfg = repo_cfg.get("autopilot_v2") if isinstance(repo_cfg.get("autopilot_v2"), dict) else {}

    dials: dict[str, Any] = {
        "daily_cap_usd": float("inf"),
        "spend_cap_hourly_usd": float("inf"),
        "max_workers": 1000,
        "max_waves": 20,
        "max_self_heal_retries": 10,
        "max_runner_invocations_per_hour": 120,
        "max_reflex_wakes_per_minute": 60,
        "auto_pr": "draft",
    }
    set_dials: set[str] = set()

    if raw_gov_cfg.get("daily_cap_usd") is not None and gov_cfg.get("daily_cap_usd") is not None:
        dials["daily_cap_usd"] = min(float(dials["daily_cap_usd"]), float(gov_cfg["daily_cap_usd"]))
        set_dials.add("daily_cap_usd")
    if raw_gov_cfg.get("spend_cap_hourly_usd") is not None and gov_cfg.get("spend_cap_hourly_usd") is not None:
        dials["spend_cap_hourly_usd"] = min(float(dials["spend_cap_hourly_usd"]), float(gov_cfg["spend_cap_hourly_usd"]))
        set_dials.add("spend_cap_hourly_usd")
    for dk in ("max_waves", "max_self_heal_retries", "max_runner_invocations_per_hour", "max_reflex_wakes_per_minute"):
        if dk in raw_ap_cfg and raw_ap_cfg[dk] is not None:
            dials[dk] = min(int(dials[dk]), int(ap_cfg[dk]))
            set_dials.add(dk)
    if "auto_pr_enabled" in raw_ap_cfg and raw_ap_cfg["auto_pr_enabled"] is False:
        dials["auto_pr"] = "off"
        set_dials.add("auto_pr")

    tier: str | None = None
    if raw_gov_cfg.get("self_improvement_tier") is not None:
        tier = str(gov_cfg.get("self_improvement_tier") or "L1").upper()
    dispute_cfg = dict(DEFAULT_DISPUTE_ESCALATION)
    dispute_cfg["arbiter_cascade_limit"] = int(gov_cfg.get("arbiter_cascade_limit", 1))
    dispute_cfg["max_waves_after_arbiter"] = min(1, dispute_cfg["arbiter_cascade_limit"])
    dispute_cfg["on_expire"] = str(gov_cfg.get("on_expire") or "hold_until_human_resume")

    ordered_layers: list[tuple[str, dict[str, Any]]] = [("master", master_raw)]
    if has_mandates_yaml and mandates_raw:
        ordered_layers.append(("repo", mandates_raw))
    for sl in sop_layers:
        ordered_layers.append((str(sl.get("_layer_source") or "sop"), sl))
    for pl in priv_layers:
        ordered_layers.append((str(pl.get("_layer_source") or "private"), pl))

    rules: list[dict[str, Any]] = []
    seen_rule_ids: set[str] = set()
    private_departments: set[str] = set()

    # Determine effective enforcement_mode:
    # - master kill-switch (off) disables
    # - if master enforces "enforced", child cannot downgrade to "shadow"
    # - if mandates.yaml specifies shadow/enforced, honor it unless clamped by master
    configured = bool(
        has_mandates_yaml
        or constitution.get("has_custom_extension")
        or gov_cfg.get("enabled")
        or bool(master_raw.get("rules"))
        or bool(master_raw.get("dials"))
        or bool(priv_layers)
        or bool(active_overrides)
        or bool(expired_holds)
        or freeze_state.get("frozen")
        or canary_state.get("canary_active")
        or cooloff_state.get("cooloff_active")
    )

    eff_mode = "off"
    if configured:
        eff_mode = str(mandates_raw.get("enforcement_mode") or gov_cfg.get("mode") or "enforced").strip().lower()
        if eff_mode not in ("off", "shadow", "enforced"):
            errors.append(f"Invalid enforcement_mode {eff_mode!r}; failing closed to enforced")
            eff_mode = "enforced"
        if eff_mode == "off" and (has_mandates_yaml or active_overrides or expired_holds):
            eff_mode = "enforced"

    mp_mode_raw = str(
        master_raw.get("enforcement_mode")
        or (master_raw.get("governance") or {}).get("mode")
        or ""
    ).strip().lower()
    if mp_mode_raw == "off" or master_raw.get("enabled") is False:
        eff_mode = "off"
    elif mp_mode_raw == "enforced" and configured:
        eff_mode = "enforced"

    for layer_name, layer_dict in ordered_layers:
        if not isinstance(layer_dict, dict):
            continue
        if isinstance(layer_dict.get("dials"), dict):
            dials = _clamp_dials(dials, layer_dict["dials"])
            for dk in layer_dict["dials"]:
                if dk in dials:
                    set_dials.add(dk)
        if layer_dict.get("self_improvement_tier"):
            cand_t = str(layer_dict.get("self_improvement_tier")).strip().upper()
            if cand_t in _TIER_RANK:
                tier = cand_t if tier is None else _clamp_tier(tier, cand_t)
        if isinstance(layer_dict.get("private_departments"), list):
            for pd in layer_dict["private_departments"]:
                s = str(pd or "").strip().lower()
                if s:
                    private_departments.add(s)
        if isinstance(layer_dict.get("dispute_escalation"), dict):
            de = layer_dict["dispute_escalation"]
            for bk in ("stage_1_auto", "stage_2_arbiter", "stage_3_cosign"):
                if bk in de and de[bk] is False:
                    dispute_cfg[bk] = False
            if str(de.get("on_expire") or "").strip().lower() == "hold_until_human_resume":
                dispute_cfg["on_expire"] = "hold_until_human_resume"
            if "arbiter_cascade_limit" in de and isinstance(de["arbiter_cascade_limit"], int) and not isinstance(de["arbiter_cascade_limit"], bool):
                dispute_cfg["arbiter_cascade_limit"] = min(dispute_cfg["arbiter_cascade_limit"], max(0, de["arbiter_cascade_limit"]))
                dispute_cfg["max_waves_after_arbiter"] = min(1, dispute_cfg["arbiter_cascade_limit"])
            # Layer 0 invariant: stage 4 human wall cannot be disabled
            dispute_cfg["stage_4_human_required_for_blocking_decisions"] = True

        layer_rules = layer_dict.get("rules")
        if layer_rules is not None:
            if not isinstance(layer_rules, list):
                errors.append(f"Layer {layer_name} 'rules' must be a list")
            else:
                for idx, r in enumerate(layer_rules):
                    if not isinstance(r, dict):
                        errors.append(f"Layer {layer_name} rules[{idx}] must be a mapping")
                        continue
                    rid = str(r.get("id") or f"{layer_name}-rule-{idx+1}").strip()
                    verdict = str(r.get("verdict") or "").strip()
                    if verdict not in cns_v19_gates.VALID_MANDATE_VERDICTS:
                        errors.append(f"Rule {rid!r} has invalid verdict {verdict!r}")
                        continue
                    clauses, ast_errs = _validate_predicate_ast(r.get("when"), rule_id=rid)
                    if ast_errs:
                        errors.extend(ast_errs)
                        continue
                    if clauses > MAX_RULE_CLAUSES:
                        errors.append(f"Rule {rid!r} has {clauses} clauses (max {MAX_RULE_CLAUSES})")
                        continue
                    if rid in seen_rule_ids:
                        rid = f"{layer_name}:{rid}"
                    seen_rule_ids.add(rid)
                    rules.append(
                        {
                            "id": rid,
                            "description": str(r.get("description") or "").strip(),
                            "verdict": verdict,
                            "when": copy.deepcopy(r["when"]),
                            "layer": layer_name,
                        }
                    )

    if tier is None:
        tier = "L1"
    for dk, dv in DEFAULT_DIALS.items():
        if dk not in set_dials:
            dials[dk] = dv
    dials["spend_cap_hourly_usd"] = min(float(dials["spend_cap_hourly_usd"]), float(dials["daily_cap_usd"]))

    if len(rules) > MAX_RULES_PER_POLICY:
        errors.append(f"Total active rules ({len(rules)}) exceeds max_rules ({MAX_RULES_PER_POLICY})")

    # Apply safety fuse clamps (Cooloff, Canary, Freeze)
    autopilot_frozen = bool(freeze_state.get("frozen", False))
    cooloff_active = bool(cooloff_state.get("cooloff_active", False))
    canary_active = bool(canary_state.get("canary_active", False))

    if cooloff_active:
        dispute_cfg["stage_2_arbiter"] = False
        dispute_cfg["stage_3_cosign"] = False
        dials["auto_pr"] = "off"
        dials["max_waves"] = 1
        dispute_cfg["on_expire"] = "hold_until_human_resume"

    if canary_active:
        dials["max_workers"] = min(int(dials["max_workers"]), 1)
        dials["max_waves"] = min(int(dials["max_waves"]), 1)

    if autopilot_frozen:
        dials["max_workers"] = 0

    fail_closed = bool(errors)
    if fail_closed:
        eff_mode = "enforced"
        dials["max_workers"] = 0
        dials["max_waves"] = 1
        dials["max_self_heal_retries"] = 0
        dials["auto_pr"] = "off"
        tier = "L0"

    bundle_digest = _canonical_sha256(
        {
            "constitution_sha256": constitution["default_sha256"],
            "custom_constitution_sha256": constitution["custom_sha256"],
            "dials": dials,
            "tier": tier,
            "mode": eff_mode,
            "rules": rules,
            "active_overrides": active_overrides,
            "fail_closed": fail_closed,
        }
    )

    result: dict[str, Any] = {
        "ok": not fail_closed,
        "repo_root": str(root),
        "configured": configured,
        "fail_closed": fail_closed,
        "all_human": fail_closed,
        "default_verdict": "hold_for_human" if fail_closed else "allow",
        "errors": errors,
        "warnings": warnings,
        "enforcement_mode": eff_mode,
        "shadow_mode": eff_mode == "shadow",
        "self_improvement_tier": tier,
        "mandate_epoch": int(mandate_state["mandate_epoch"]),
        "policy_bundle_sha256": bundle_digest,
        "persisted_bundle_sha256": mandate_state.get("policy_bundle_sha256") or "",
        "constitutional_human_only_walls": sorted(CONSTITUTIONAL_HUMAN_ONLY_WALLS),
        "constitutional_immutable_paths": list(constitutional_immutable_paths_for_repo(root)),
        "constitution": constitution,
        "dials": dials,
        "dispute_escalation": dispute_cfg,
        "arbiter_cascade_limit": dispute_cfg["arbiter_cascade_limit"],
        "max_waves_after_arbiter": dispute_cfg["max_waves_after_arbiter"],
        "private_departments": sorted(private_departments),
        "rules": rules,
        "active_overrides": active_overrides,
        "expired_hold_overrides": expired_holds,
        "all_overrides_count": len(all_overrides),
        "autopilot_frozen": autopilot_frozen,
        "freeze_state": freeze_state,
        "cooloff_active": cooloff_active,
        "cooloff_state": cooloff_state,
        "canary_active": canary_active,
        "canary_state": canary_state,
        "governance_config": gov_cfg,
        "autopilot_v2_config": ap_cfg,
        "stat_signature": list(stat_sig),
        "hot_reloaded": True,
    }

    if master_policy is None:
        expiries = [
            float(o["expires_at_epoch"])
            for o in active_overrides
            if _to_finite_float(o.get("expires_at_epoch")) is not None
        ]
        next_expiry = min(expiries) if expiries else None
        with _GOV_CACHE_LOCK:
            _GOV_CACHE[str(root)] = {
                "stat_sig": stat_sig,
                "mp_path": str(raw_mp),
                "next_expiry": next_expiry,
                "gov": copy.deepcopy(result),
            }
    return result


def list_policy_snapshots(repo_root: Path | str) -> list[dict[str, Any]]:
    """List preserved policy snapshots from ``.eos-local/policy_snapshots/`` sorted by epoch."""
    root = _resolve_primary_root(repo_root)
    snap_dir = _assert_safe_local_path(root, _POLICY_SNAPSHOTS_DIR_REL, create_dir=False, is_dir=True)
    if not snap_dir.is_dir():
        return []
    index_data = _load_private_json_doc(root, _POLICY_SNAPSHOTS_INDEX_REL, {"snapshots": {}})
    meta_map = index_data.get("snapshots") if isinstance(index_data, dict) else {}
    out: list[dict[str, Any]] = []
    for p in sorted(snap_dir.glob("epoch_*.yaml")):
        if p.is_symlink():
            continue
        m = re.fullmatch(r"epoch_(\d+)\.yaml", p.name)
        if not m:
            continue
        ep_num = int(m.group(1))
        meta = meta_map.get(str(ep_num), {}) if isinstance(meta_map, dict) else {}
        out.append(
            {
                "epoch": ep_num,
                "path": str(p),
                "filename": p.name,
                **(meta if isinstance(meta, dict) else {}),
            }
        )
    out.sort(key=lambda x: x["epoch"])
    return out


def _merge_policy_patch(base_pol: dict[str, Any], patch_payload: dict[str, Any]) -> dict[str, Any]:
    """Merge a policy proposal ``patch_payload`` onto ``base_pol`` (shared by propose & approve_live)."""
    merged_pol = copy.deepcopy(base_pol)
    for k, v in patch_payload.items():
        if k == "rules" and isinstance(v, list):
            existing_rules = [r for r in (merged_pol.get("rules") or []) if isinstance(r, dict)]
            by_id = {str(r.get("id")): r for r in existing_rules if r.get("id")}
            for nr in v:
                if isinstance(nr, dict) and nr.get("id"):
                    by_id[str(nr["id"])] = nr
            merged_pol["rules"] = list(by_id.values())
        elif k == "dials" and isinstance(v, dict):
            merged_dials = dict(merged_pol.get("dials") or {})
            merged_dials.update(v)
            merged_pol["dials"] = merged_dials
        else:
            merged_pol[k] = copy.deepcopy(v)
    return merged_pol


def _detect_policy_widening(prev_policy: dict[str, Any] | None, new_policy: dict[str, Any]) -> tuple[bool, bool]:
    """Return ``(is_widening, is_shadow_to_enforced)`` comparing ``prev_policy`` to ``new_policy``."""
    if not prev_policy:
        return False, False
    prev_mode = str(prev_policy.get("enforcement_mode") or "shadow").strip().lower()
    new_mode = str(new_policy.get("enforcement_mode") or "enforced").strip().lower()
    shadow_to_enforced = prev_mode == "shadow" and new_mode == "enforced"
    widening = False
    if prev_mode == "enforced" and new_mode in ("shadow", "off"):
        widening = True
    prev_tier = str(prev_policy.get("self_improvement_tier") or "L1").upper()
    new_tier = str(new_policy.get("self_improvement_tier") or "L1").upper()
    if _TIER_RANK.get(new_tier, 1) > _TIER_RANK.get(prev_tier, 1):
        widening = True
    pd = prev_policy.get("dials") if isinstance(prev_policy.get("dials"), dict) else {}
    nd = new_policy.get("dials") if isinstance(new_policy.get("dials"), dict) else {}
    for k in ("daily_cap_usd", "spend_cap_hourly_usd", "max_workers", "max_waves", "max_self_heal_retries", "max_runner_invocations_per_hour", "max_reflex_wakes_per_minute"):
        pv = _to_finite_float(pd.get(k))
        nv = _to_finite_float(nd.get(k))
        if pv is not None and nv is not None and nv > pv:
            widening = True
    if _AUTO_PR_RANK.get(str(nd.get("auto_pr") or "off").lower(), 0) > _AUTO_PR_RANK.get(str(pd.get("auto_pr") or "off").lower(), 0):
        widening = True
    prev_rule_ids = {str(r.get("id")) for r in (prev_policy.get("rules") or []) if isinstance(r, dict)}
    new_rule_ids = {str(r.get("id")) for r in (new_policy.get("rules") or []) if isinstance(r, dict)}
    if prev_rule_ids - new_rule_ids:
        widening = True
    return widening, shadow_to_enforced


def activate_policy(
    repo_root: Path | str,
    policy_data: dict[str, Any] | str,
    *,
    actor: str = "human",
    expected_mandate_epoch: int | None = None,
    toctou_signed: bool = True,
    expected_sha256: str | None = None,
    reason: str = "policy_activation",
    is_widening: bool | None = None,
) -> dict[str, Any]:
    """Activate a validated policy into ``eos/mandates.yaml`` (human-only, TOCTOU-signed, snapshotted)."""
    root = _resolve_primary_root(repo_root)
    if isinstance(policy_data, str):
        try:
            parsed = cns_config.yaml_safe_load(policy_data)
        except Exception as exc:
            raise MandateError(f"Invalid policy YAML: {exc}") from exc
        if not isinstance(parsed, dict):
            raise MandateError("Policy YAML must be a mapping")
        new_pol = parsed
    elif isinstance(policy_data, dict):
        new_pol = copy.deepcopy(policy_data)
    else:
        raise MandateError("policy_data must be a dict or YAML string")

    if expected_sha256 is not None:
        actual_sha = _canonical_sha256(new_pol)
        if actual_sha != expected_sha256:
            raise MandateConflictError(
                f"TOCTOU SHA-256 mismatch on activate_policy: expected {expected_sha256}, got {actual_sha}"
            )

    lint_res = lint_policy(new_pol, repo_root=root)
    if not lint_res["ok"]:
        raise MandateError(f"Policy lint failed: {'; '.join(lint_res['errors'])}")

    actor_tier = "human" if str(actor or "").strip().lower() in ("human", "owner") else "L2_propose"
    prev_existing: dict[str, Any] | None = None
    existing_file = _resolve_mandates_yaml_file(root)
    if existing_file is not None:
        prev_existing = _load_yaml_mapping_strict(existing_file)

    detected_widening, shadow_to_enforced = _detect_policy_widening(prev_existing, new_pol)
    eff_widening = detected_widening if is_widening is None else bool(is_widening or detected_widening)

    gate_dec = cns_v19_gates.evaluate_policy_amendment_gate(
        actor_tier,
        "L4_live_policy",
        eff_widening,
        False,
        bool(toctou_signed),
        False,
    )
    if gate_dec != "allow_live_policy_activation":
        raise MandateError(f"Policy activation blocked by Layer 0 gate: {gate_dec}")

    with mandate_lock(root):
        state = _read_mandate_state_unlocked(root)
        cur_epoch = int(state["mandate_epoch"])
        if expected_mandate_epoch is not None and int(expected_mandate_epoch) != cur_epoch:
            raise MandateConflictError(
                f"Stale mandate_epoch {expected_mandate_epoch}; current epoch is {cur_epoch}"
            )

        # Snapshot previous YAML before overwriting
        snap_dir = _assert_safe_local_path(root, _POLICY_SNAPSHOTS_DIR_REL, create_dir=True, is_dir=True)
        index_data = _load_private_json_doc(root, _POLICY_SNAPSHOTS_INDEX_REL, {"snapshots": {}})
        if not isinstance(index_data, dict) or not isinstance(index_data.get("snapshots"), dict):
            index_data = {"snapshots": {}}

        prev_yaml_text = ""
        prev_sha = ""
        had_prev = existing_file is not None
        if existing_file is not None:
            prev_yaml_text = _read_regular_file_nofollow(existing_file)
            prev_sha = hashlib.sha256(prev_yaml_text.encode("utf-8")).hexdigest()
        else:
            prev_yaml_text = yaml.safe_dump({}, sort_keys=False, allow_unicode=True)
            prev_sha = hashlib.sha256(prev_yaml_text.encode("utf-8")).hexdigest()

        snap_path = _assert_safe_local_path(root, f"{_POLICY_SNAPSHOTS_DIR_REL}/epoch_{cur_epoch}.yaml", create_dir=True)
        atomic_write_text(snap_path, prev_yaml_text, mode=0o600)

        # Write new mandates.yaml (canonical cns/mandates.yaml or preserved legacy eos/mandates.yaml)
        target_mandates = _target_mandates_yaml_path(root)
        target_mandates.parent.mkdir(parents=True, exist_ok=True)
        new_yaml_text = yaml.safe_dump(new_pol, sort_keys=False, allow_unicode=True)
        if target_mandates.is_symlink():
            raise MandateError(f"Refusing symlinked target {target_mandates}")
        atomic_write_text(target_mandates, new_yaml_text)
        new_sha = hashlib.sha256(new_yaml_text.encode("utf-8")).hexdigest()

        index_data["snapshots"][str(cur_epoch)] = {
            "epoch": cur_epoch,
            "had_prior_file": had_prev,
            "prior_yaml_sha256": prev_sha,
            "resulting_yaml_sha256": new_sha,
            "created_at_utc": _utc_iso(),
            "reason": str(reason or "policy_activation"),
        }

        # Enforce max 50 snapshots in ring
        snap_files = []
        for sf in sorted(snap_dir.glob("epoch_*.yaml")):
            m = re.fullmatch(r"epoch_(\d+)\.yaml", sf.name)
            if m and not sf.is_symlink():
                snap_files.append((int(m.group(1)), sf))
        snap_files.sort(key=lambda item: item[0])
        while len(snap_files) > MAX_POLICY_SNAPSHOTS:
            old_ep, old_sf = snap_files.pop(0)
            resolved_old = old_sf.resolve()
            if resolved_old.is_relative_to(snap_dir.resolve()):
                resolved_old.unlink()
                index_data["snapshots"].pop(str(old_ep), None)

        _write_private_json_doc(root, _POLICY_SNAPSHOTS_INDEX_REL, index_data)

        new_state = _bump_epoch_unlocked(
            root,
            reason=str(reason or "policy_activation"),
            actor=actor,
            policy_bundle_sha256=_canonical_sha256(new_pol),
        )

        canary_activated = False
        if eff_widening or shadow_to_enforced:
            canary_activated = True
            _write_private_json_doc(
                root,
                _CANARY_STATE_REL,
                {
                    "schema_version": 1,
                    "canary_active": True,
                    "reason": "widening_or_shadow_promotion",
                    "activated_at_utc": _utc_iso(),
                    "mandate_epoch": new_state["mandate_epoch"],
                },
            )

    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="policy_activated",
        summary=f"Activated live policy (epoch v{new_state['mandate_epoch']}; canary={canary_activated})",
        actor=actor,
        mandate_epoch=new_state["mandate_epoch"],
        metadata={
            "reason": reason,
            "canary_activated": canary_activated,
            "widening": eff_widening,
            "shadow_to_enforced": shadow_to_enforced,
            "snapshot_path": str(snap_path),
        },
    )
    return {
        "ok": True,
        "mandate_epoch": new_state["mandate_epoch"],
        "snapshot_path": str(snap_path),
        "canary_activated": canary_activated,
        "policy_bundle_sha256": new_state["policy_bundle_sha256"],
        "mandates_yaml_sha256": new_sha,
    }


def restore_policy_epoch(
    repo_root: Path | str,
    target_epoch: int,
    *,
    actor: str = "human",
    expected_mandate_epoch: int | None = None,
    force: bool = False,
    reason: str = "policy_epoch_restore",
) -> dict[str, Any]:
    """Restore policy YAML from ``epoch_<target_epoch>.yaml`` with 3-way conflict detection,
    while monotonically incrementing ``mandate_epoch`` (never decrementing!).
    """
    if str(actor or "").strip().lower() not in ("human", "owner"):
        raise MandateError("Only a human owner may restore a policy snapshot")
    root = _resolve_primary_root(repo_root)
    with mandate_lock(root):
        state = _read_mandate_state_unlocked(root)
        cur_epoch = int(state["mandate_epoch"])
        if expected_mandate_epoch is not None and int(expected_mandate_epoch) != cur_epoch:
            raise MandateConflictError(
                f"Stale mandate_epoch {expected_mandate_epoch}; current epoch is {cur_epoch}"
            )
        snap_path = _assert_safe_local_path(root, f"{_POLICY_SNAPSHOTS_DIR_REL}/epoch_{int(target_epoch)}.yaml", create_dir=False)
        if not snap_path.is_file():
            raise MandateError(f"Policy snapshot for epoch {target_epoch} not found at {snap_path}")
        target_yaml_text = _read_regular_file_nofollow(snap_path, require_private_mode=True)

        index_data = _load_private_json_doc(root, _POLICY_SNAPSHOTS_INDEX_REL, {"snapshots": {}})
        snapshots_meta = index_data.get("snapshots") if isinstance(index_data, dict) else {}

        existing_file = _resolve_mandates_yaml_file(root)
        cur_yaml_text = _read_regular_file_nofollow(existing_file) if existing_file is not None else ""
        cur_sha = hashlib.sha256(cur_yaml_text.encode("utf-8")).hexdigest()

        # 3-way conflict check against the most recent recorded resulting_yaml_sha256
        if isinstance(snapshots_meta, dict) and snapshots_meta and not force:
            latest_key = max((int(k) for k in snapshots_meta.keys() if str(k).isdigit()), default=None)
            if latest_key is not None:
                expected_cur_sha = str(snapshots_meta[str(latest_key)].get("resulting_yaml_sha256") or "")
                if expected_cur_sha and cur_sha != expected_cur_sha:
                    return {
                        "ok": False,
                        "conflict": True,
                        "target_epoch": int(target_epoch),
                        "current_epoch": cur_epoch,
                        "current_sha256": cur_sha,
                        "expected_sha256": expected_cur_sha,
                        "reason": "Out-of-band manual edits detected in eos/mandates.yaml; pass force=True to overwrite.",
                    }

        # Snapshot current state before restoring
        cur_snap_path = _assert_safe_local_path(root, f"{_POLICY_SNAPSHOTS_DIR_REL}/epoch_{cur_epoch}.yaml", create_dir=True)
        atomic_write_text(cur_snap_path, cur_yaml_text, mode=0o600)

        target_mandates = _target_mandates_yaml_path(root)
        if target_mandates.is_symlink():
            raise MandateError(f"Refusing symlinked {target_mandates}")
        target_mandates.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(target_mandates, target_yaml_text)
        restored_sha = hashlib.sha256(target_yaml_text.encode("utf-8")).hexdigest()

        if not isinstance(index_data, dict) or not isinstance(index_data.get("snapshots"), dict):
            index_data = {"snapshots": {}}
        index_data["snapshots"][str(cur_epoch)] = {
            "epoch": cur_epoch,
            "had_prior_file": existing_file is not None,
            "prior_yaml_sha256": cur_sha,
            "resulting_yaml_sha256": restored_sha,
            "created_at_utc": _utc_iso(),
            "reason": f"restore_from_epoch_{target_epoch}",
        }
        _write_private_json_doc(root, _POLICY_SNAPSHOTS_INDEX_REL, index_data)

        new_state = _bump_epoch_unlocked(
            root,
            reason=f"restore_policy_epoch({target_epoch}): {reason}",
            actor=actor,
            policy_bundle_sha256=restored_sha,
        )
        if new_state["mandate_epoch"] <= cur_epoch:
            raise MandateError("Invariant violation: mandate_epoch must increase monotonically")

    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="policy_epoch_restored",
        summary=f"Restored policy from epoch v{target_epoch} -> monotonic epoch v{new_state['mandate_epoch']}",
        actor=actor,
        mandate_epoch=new_state["mandate_epoch"],
        metadata={"restored_from_epoch": int(target_epoch), "reason": reason},
    )
    return {
        "ok": True,
        "conflict": False,
        "restored_from_epoch": int(target_epoch),
        "previous_epoch": cur_epoch,
        "mandate_epoch": new_state["mandate_epoch"],
        "restored_sha256": restored_sha,
    }


# ---------------------------------------------------------------------------
# Section 5: Policy Evaluation, Shadow Mode, Coverage Gate & TTL Steering
# ---------------------------------------------------------------------------


def _collect_context_paths(context: dict[str, Any]) -> list[str]:
    """Collect all candidate path strings from ``context['path']`` and ``context['paths']``."""
    out: list[str] = []
    raw_single = str(context.get("path") or "").strip()
    if raw_single:
        out.append(raw_single)
    raw_many = context.get("paths")
    if isinstance(raw_many, (list, tuple, set, frozenset)):
        for item in raw_many:
            s = str(item or "").strip()
            if s and s not in out:
                out.append(s)
    elif isinstance(raw_many, str) and raw_many.strip():
        s = raw_many.strip()
        if s not in out:
            out.append(s)
    return out


def _override_matches_context(ov: dict[str, Any], context: dict[str, Any]) -> bool:
    scope = ov.get("scope")
    if not isinstance(scope, dict) or not scope:
        return True
    if "when" in scope and isinstance(scope["when"], dict):
        return evaluate_predicate(scope["when"], context)
    for k, v in scope.items():
        if k in ("card_id", "epic", "department", "action", "stage", "actor", "target_layer"):
            ctx_val = context.get(k)
            if isinstance(v, list):
                if ctx_val not in v:
                    return False
            elif str(ctx_val or "") != str(v):
                return False
        elif k in ("path", "paths"):
            cand_paths = [_normalize_rel_path(p) for p in _collect_context_paths(context)]
            cand_paths = [p for p in cand_paths if p]
            if not cand_paths or not any(_match_path_pattern(p, str(v)) for p in cand_paths):
                return False
    return True


def _evaluate_against_gov(gov: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    action = str(context.get("action") or "").strip()
    ctx_paths = _collect_context_paths(context)
    mutating = bool(context.get("mutating", True)) and action.lower() not in ("read", "inspect", "lint", "simulate", "defensive_security_audit")

    is_wall = is_constitutional_human_only_wall(action)
    gov_root = gov.get("repo_root")
    is_const_path = bool(mutating) and any(
        is_constitutional_immutable_path(p, repo_root=gov_root) for p in ctx_paths
    )
    layer0_clear = (not is_wall) and (not is_const_path)

    combined = "allow"
    matched_rules: list[dict[str, Any]] = []
    for r in gov.get("rules") or []:
        if evaluate_predicate(r["when"], context):
            combined = cns_v19_gates.combine_verdicts(combined, r["verdict"])
            matched_rules.append({"id": r["id"], "verdict": r["verdict"], "layer": r.get("layer", ""), "description": r.get("description", "")})

    matched_overrides: list[dict[str, Any]] = []
    for ov in gov.get("active_overrides") or []:
        if _override_matches_context(ov, context):
            combined = cns_v19_gates.combine_verdicts(combined, str(ov.get("verdict") or "hold_for_human"))
            matched_overrides.append({"id": ov.get("id"), "verdict": ov.get("verdict"), "state": "active"})

    for ov in gov.get("expired_hold_overrides") or []:
        if _override_matches_context(ov, context):
            combined = cns_v19_gates.combine_verdicts(combined, "hold_for_human")
            matched_overrides.append({"id": ov.get("id"), "verdict": "hold_for_human", "state": "expired_hold"})

    if gov.get("fail_closed"):
        combined = cns_v19_gates.combine_verdicts(combined, "hold_for_human")

    if gov.get("autopilot_frozen") and (context.get("autonomous") or action in ("autopilot_dispatch", "self_heal_retry", "auto_pr", "reflex_wake")):
        combined = cns_v19_gates.combine_verdicts(combined, "hold_for_human")

    shadow_mode = bool(gov.get("shadow_mode", False))
    cosign_present = bool(context.get("cosign_present", False))
    human_approved = bool(context.get("human_approved", False))
    policy_valid = not bool(gov.get("fail_closed", False))

    gate_decision = cns_v19_gates.evaluate_mandate_enforcement_gate(
        combined,
        layer0_clear,
        policy_valid,
        shadow_mode,
        cosign_present,
        human_approved,
    )
    would_gate_decision = cns_v19_gates.evaluate_mandate_enforcement_gate(
        combined,
        layer0_clear,
        policy_valid,
        False,
        cosign_present,
        human_approved,
    )
    return {
        "ok": True,
        "configured": bool(gov.get("configured", False)),
        "enforcement_mode": gov.get("enforcement_mode", "off"),
        "shadow_mode": shadow_mode,
        "fail_closed": bool(gov.get("fail_closed", False)),
        "verdict": combined,
        "gate_decision": gate_decision,
        "would_gate_decision": would_gate_decision,
        "allowed": gate_decision in ("execute_allowed", "shadow_observe_only", "execute_draft_only"),
        "blocked": gate_decision.startswith(("deny_", "block_")),
        "constitutional_wall": not layer0_clear,
        "matched_rules": matched_rules,
        "matched_overrides": matched_overrides,
        "mandate_epoch": gov.get("mandate_epoch", 1),
        "policy_bundle_sha256": gov.get("policy_bundle_sha256", ""),
    }


def evaluate_policy(
    repo_root: Path | str,
    context: dict[str, Any],
    *,
    master_policy_path: Path | str | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Evaluate effective governance rules, Layer 0 walls, and TTL overrides against ``context``."""
    gov = load_effective_governance(repo_root, master_policy_path=master_policy_path, now_ts=now_ts)
    return _evaluate_against_gov(gov, context)


def evaluate_policy_shadow_readonly(
    repo_root: Path | str,
    context: dict[str, Any],
    *,
    master_policy_path: Path | str | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Side-effect-free policy shadow evaluation appending only to ``0o600 .eos-local/shadow_audit.jsonl``."""
    root = _resolve_primary_root(repo_root)
    gov = load_effective_governance(root, master_policy_path=master_policy_path, now_ts=now_ts)
    forced_shadow = dict(gov)
    forced_shadow["shadow_mode"] = True
    ev = _evaluate_against_gov(forced_shadow, context)

    record = {
        "timestamp_utc": _utc_iso(now_ts),
        "mandate_epoch": ev["mandate_epoch"],
        "action": str(context.get("action") or ""),
        "card_id": str(context.get("card_id") or ""),
        "matched_rule_ids": [m["id"] for m in ev["matched_rules"]],
        "would_verdict": ev["verdict"],
        "would_gate_decision": ev["would_gate_decision"],
        "is_divergent_deny": ev["verdict"] == "deny" or ev["would_gate_decision"].startswith("deny_"),
    }
    line = json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n"
    with mandate_lock(root):
        audit_path = _assert_safe_local_path(root, _SHADOW_AUDIT_REL, create_dir=True)
        existing = _read_regular_file_nofollow(audit_path, require_private_mode=True) if audit_path.exists() else ""
        atomic_write_text(audit_path, existing + line, mode=0o600)

    return {
        **ev,
        "shadow_observed": True,
        "would_verdict": ev["verdict"],
    }


def check_shadow_promotion_coverage(
    repo_root: Path | str,
    *,
    candidate_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check whether shadow observations cover all candidate/new rules with zero divergent denies."""
    root = _resolve_primary_root(repo_root)
    gov = load_effective_governance(root)
    rules = (
        list(candidate_policy.get("rules") or [])
        if isinstance(candidate_policy, dict) and isinstance(candidate_policy.get("rules"), list)
        else list(gov.get("rules") or [])
    )
    rule_ids = [str(r.get("id") or "") for r in rules if isinstance(r, dict) and r.get("id")]
    total_new_rules = len(rule_ids)

    audit_path = _assert_safe_local_path(root, _SHADOW_AUDIT_REL, create_dir=False)
    observed_rule_ids: set[str] = set()
    divergent_denies = 0
    observations_count = 0
    if audit_path.exists():
        raw = _read_regular_file_nofollow(audit_path, require_private_mode=True)
        for ln in raw.splitlines():
            s = ln.strip()
            if not s:
                continue
            try:
                row = json.loads(s)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict):
                continue
            observations_count += 1
            for rid in row.get("matched_rule_ids") or []:
                observed_rule_ids.add(str(rid))
            if row.get("is_divergent_deny") or row.get("would_verdict") == "deny":
                divergent_denies += 1

    exercised_rules = sum(1 for rid in rule_ids if rid in observed_rule_ids)
    unexercised = [rid for rid in rule_ids if rid not in observed_rule_ids]
    warnings: list[str] = []
    if exercised_rules < total_new_rules:
        warnings.append(
            f"Shadow coverage incomplete: {exercised_rules}/{total_new_rules} rule(s) exercised "
            f"(unexercised: {', '.join(unexercised[:5])})"
        )
    if divergent_denies > 0:
        warnings.append(f"Shadow audit recorded {divergent_denies} divergent deny observation(s)")

    require_cov = bool((gov.get("governance_config") or {}).get("shadow_require_coverage", True))
    blocked = bool(divergent_denies > 0 or (require_cov and exercised_rules < total_new_rules))
    return {
        "ok": not blocked,
        "blocked": blocked,
        "can_promote": not blocked,
        "exercised_rules": exercised_rules,
        "total_new_rules": total_new_rules,
        "divergent_denies": divergent_denies,
        "observations_count": observations_count,
        "unexercised_rule_ids": unexercised,
        "coverage_ratio": (exercised_rules / total_new_rules) if total_new_rules else 1.0,
        "warnings": warnings,
    }


def apply_mandate_override(
    repo_root: Path | str,
    *,
    verdict: str,
    scope: dict[str, Any],
    ttl_seconds: int,
    reason: str,
    actor: str = "human",
    on_expire: str = "hold_until_human_resume",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Apply a strictly narrowing-only Layer 3 TTL override (60s..86400s, human-only)."""
    if str(actor or "").strip().lower() not in ("human", "owner"):
        raise MandateError("Only a human owner may steer mandates via TTL override")
    clean_verdict = str(verdict or "").strip()
    if clean_verdict not in cns_v19_gates.VALID_MANDATE_VERDICTS or clean_verdict == "allow":
        raise MandateError(
            f"TTL overrides are strictly narrowing-only and reject verdict {verdict!r} "
            "(allowed: draft_only, require_cosign, hold_for_human, deny)"
        )
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or ttl_seconds < 60 or ttl_seconds > 86400:
        raise MandateError(f"ttl_seconds must be an integer between 60 and 86400, got {ttl_seconds!r}")
    clean_on_expire = str(on_expire or "hold_until_human_resume").strip().lower()
    if clean_on_expire not in cns_config.VALID_OVERRIDE_EXPIRE_ACTIONS:
        raise MandateError(f"Invalid on_expire {on_expire!r}")
    clean_reason = str(reason or "").strip()
    if not clean_reason:
        raise MandateError("Override reason must be non-empty")
    if not isinstance(scope, dict):
        raise MandateError("Override scope must be a mapping")
    if "when" in scope:
        _clauses, ast_errs = _validate_predicate_ast(scope["when"], rule_id="ttl-override")
        if ast_errs:
            raise MandateError("; ".join(ast_errs))

    root = _resolve_primary_root(repo_root)
    now = time.time() if now_ts is None else float(now_ts)
    with mandate_lock(root):
        data = _load_private_json_doc(root, _MANDATE_OVERRIDES_REL, {"schema_version": 1, "overrides": []})
        if not isinstance(data, dict) or not isinstance(data.get("overrides"), list):
            data = {"schema_version": 1, "overrides": []}
        ov_id = f"OVR-{len(data['overrides']) + 1:04d}"
        entry = {
            "id": ov_id,
            "verdict": clean_verdict,
            "scope": copy.deepcopy(scope),
            "ttl_seconds": int(ttl_seconds),
            "created_at_epoch": now,
            "created_at_utc": _utc_iso(now),
            "expires_at_epoch": now + float(ttl_seconds),
            "expires_at_utc": _utc_iso(now + float(ttl_seconds)),
            "on_expire": clean_on_expire,
            "reason": clean_reason,
            "actor": str(actor),
            "cleared": False,
        }
        data["overrides"].append(entry)
        _write_private_json_doc(root, _MANDATE_OVERRIDES_REL, data)
        ep_state = _bump_epoch_unlocked(root, reason=f"ttl_override({ov_id}): {clean_reason}", actor=actor)

    clear_governance_cache()
    append_flight_recorder(
        root,
        event_type="mandate_override_applied",
        summary=f"Applied narrowing override {ov_id} ({clean_verdict}, TTL={ttl_seconds}s): {clean_reason}",
        actor=actor,
        mandate_epoch=ep_state["mandate_epoch"],
        metadata={"override_id": ov_id, "verdict": clean_verdict, "ttl_seconds": ttl_seconds, "on_expire": clean_on_expire},
    )
    return {**entry, "ok": True, "mandate_epoch": ep_state["mandate_epoch"]}


def clear_expired_overrides(
    repo_root: Path | str,
    *,
    actor: str = "human",
    override_id: str | None = None,
    reason: str = "human_resume",
) -> dict[str, Any]:
    """Human-only clearing of expired ``hold_until_human_resume`` overrides."""
    if str(actor or "").strip().lower() not in ("human", "owner"):
        raise MandateError("Only a human owner may resume held expired overrides")
    root = _resolve_primary_root(repo_root)
    cleared_ids: list[str] = []
    with mandate_lock(root):
        data = _load_private_json_doc(root, _MANDATE_OVERRIDES_REL, {"schema_version": 1, "overrides": []})
        for item in data.get("overrides") or []:
            if not isinstance(item, dict) or item.get("cleared"):
                continue
            if override_id is None or item.get("id") == override_id:
                item["cleared"] = True
                item["cleared_by"] = str(actor)
                item["cleared_reason"] = str(reason)
                item["cleared_at_utc"] = _utc_iso()
                cleared_ids.append(str(item.get("id")))
        _write_private_json_doc(root, _MANDATE_OVERRIDES_REL, data)
        ep_state = _bump_epoch_unlocked(root, reason=f"clear_overrides: {reason}", actor=actor)
    clear_governance_cache()
    return {"ok": True, "cleared_ids": cleared_ids, "mandate_epoch": ep_state["mandate_epoch"]}


# ---------------------------------------------------------------------------
# Section 6: Decision Ledger, Blocking Resolver, Flight Recorder & Rollback Planner
# ---------------------------------------------------------------------------

_BROAD_WILDCARD_TOP_DIRS: frozenset[str] = frozenset(
    {"framework", "modules", "specs", "docs", "scripts", "tests", "src", "app", "lib", "eos", "plugins"}
)


def _is_broad_wildcard(pattern: str) -> bool:
    norm = _normalize_rel_path(pattern)
    if norm in ("", ".", "*", "**", "/*"):
        return True
    parts = norm.split("/")
    if len(parts) == 2 and parts[0].lower() in _BROAD_WILDCARD_TOP_DIRS and parts[1] in ("*", "**"):
        return True
    if norm.endswith("/**") and len(parts) <= 2 and "*" not in parts[0]:
        return True
    return False


def _decision_scope_hash(
    epic: str,
    target_paths: list[str],
    blocked_cards: list[str],
    domain: str,
    title: str,
) -> str:
    return _canonical_sha256(
        {
            "epic": str(epic or "").strip(),
            "target_paths": sorted(cns_board.normalize_owned_paths(target_paths)),
            "blocked_cards": sorted({str(c).strip() for c in blocked_cards if str(c).strip()}),
            "domain": str(domain or "").strip().lower(),
            "title_norm": re.sub(r"\s+", " ", str(title or "").strip().lower()),
        }
    )


def _decision_ledger_key(dec_id: str, epic: str = "") -> str:
    clean_id = str(dec_id or "").strip()
    clean_epic = str(epic or "").strip()
    if "/" in clean_id:
        return clean_id
    return f"{clean_epic}/{clean_id}" if clean_epic else clean_id


def _find_decision_key(
    decisions: Mapping[str, Any],
    dec_id: str,
    *,
    epic: str = "",
    raise_on_ambiguous: bool = False,
) -> str | None:
    clean_id = str(dec_id or "").strip()
    clean_epic = str(epic or "").strip()
    if not clean_id or not isinstance(decisions, Mapping):
        return None
    if clean_epic:
        scoped_key = _decision_ledger_key(clean_id, clean_epic)
        if isinstance(decisions.get(scoped_key), dict):
            return scoped_key
        bare_item = decisions.get(clean_id)
        if isinstance(bare_item, dict):
            ld_epic = str(bare_item.get("epic") or "").strip()
            if not ld_epic or ld_epic == clean_epic:
                return clean_id
        return None
    if isinstance(decisions.get(clean_id), dict):
        return clean_id
    matches = sorted(
        k
        for k, v in decisions.items()
        if isinstance(v, dict)
        and (str(v.get("id") or "").strip() == clean_id or str(k).endswith(f"/{clean_id}"))
    )
    if not matches:
        return None
    if raise_on_ambiguous and len(matches) > 1:
        raise MandateError(f"Ambiguous decision {clean_id!r} across multiple epics ({', '.join(matches)}); specify epic")
    return matches[0]


def register_decision(
    repo_root: Path | str,
    decision_id: str,
    *,
    title: str = "",
    epic: str = "",
    owner_agent: str = "",
    actor_type: str = "agent",
    target_paths: list[str] | tuple[str, ...] = (),
    blocked_cards: list[str] | tuple[str, ...] = (),
    depends_on_decision: list[str] | tuple[str, ...] = (),
    dispute_stage: int = 4,
    domain: str = "",
    summary: str = "",
    options: list[Any] | tuple[Any, ...] = (),
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Register a ``DEC-*`` decision in ``0o600 .eos-local/decision_ledger.json`` with rate limits & dedup."""
    root = _resolve_primary_root(repo_root)
    dec_id = str(decision_id or "").strip()
    if not dec_id:
        raise MandateError("decision_id must be non-empty")

    norm_actor_type = str(actor_type or "agent").strip().lower()
    clean_paths = cns_board.normalize_owned_paths(list(target_paths or ()))
    if norm_actor_type != "human":
        bad_wilds = [p for p in clean_paths if _is_broad_wildcard(p)]
        if bad_wilds:
            raise DecisionRateLimitError(
                f"Agent-created decision {dec_id!r} rejected broad wildcard target_paths: {bad_wilds}"
            )

    clean_blocked = sorted({str(c).strip() for c in (blocked_cards or ()) if str(c).strip()})
    clean_dep_decs = sorted({str(d).strip() for d in (depends_on_decision or ()) if str(d).strip()})
    scope_hash = _decision_scope_hash(epic, clean_paths, clean_blocked, domain, title)
    now = time.time() if now_ts is None else float(now_ts)

    # Read rate limit outside decision_ledger_lock (never nest locks!)
    try:
        cfg = cns_config.load_repo_config(repo_root=root)
        gov_cfg = cns_config.load_governance_config(cfg)
        max_open = int(gov_cfg.get("max_open_agent_decisions_per_epic") or 10)
    except Exception:
        max_open = 10

    deduplicated = False
    with decision_ledger_lock(root):
        ledger = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"schema_version": 1, "decisions": {}})
        if not isinstance(ledger, dict) or not isinstance(ledger.get("decisions"), dict):
            ledger = {"schema_version": 1, "decisions": {}}
        decisions = ledger["decisions"]

        rate_doc = _load_private_json_doc(root, _DECISION_RATE_REL, {"schema_version": 1, "scope_hashes": {}, "open_counts": {}})
        if not isinstance(rate_doc, dict):
            rate_doc = {"schema_version": 1, "scope_hashes": {}, "open_counts": {}}

        ledger_key = _decision_ledger_key(dec_id, epic)
        existing_key = _find_decision_key(decisions, dec_id, epic=epic)
        existing_dec = decisions.get(existing_key) if existing_key else None
        if isinstance(existing_dec, dict) and existing_dec.get("status") == "rolled_back":
            raise MandateError(f"Decision {dec_id!r} was rolled back and locked by human")

        # Canonical scope-hash deduplication among open/pending decisions
        for ex_id, ex in decisions.items():
            if not isinstance(ex, dict):
                continue
            if ex.get("status") in ("pending", "open") and ex.get("scope_hash") == scope_hash and ex_id != ledger_key:
                deduplicated = True
                result_entry = copy.deepcopy(ex)
                break
        else:
            # Enforce per-agent + repo-wide max_open_agent_decisions_per_epic
            if norm_actor_type != "human":
                open_in_epic = [
                    d for d in decisions.values()
                    if isinstance(d, dict)
                    and d.get("status") in ("pending", "open")
                    and str(d.get("epic") or "") == str(epic or "")
                    and str(d.get("actor_type") or "agent") != "human"
                ]
                open_by_agent = [
                    d for d in open_in_epic
                    if owner_agent and str(d.get("owner_agent") or "") == str(owner_agent)
                ]
                if len(open_in_epic) >= max_open or len(open_by_agent) >= max_open:
                    raise DecisionRateLimitError(
                        f"Open agent decision limit ({max_open}) reached for epic {epic or '<default>'!r}"
                    )

            entry = {
                "id": dec_id,
                "title": str(title or dec_id),
                "epic": str(epic or ""),
                "owner_agent": str(owner_agent or ""),
                "actor_type": norm_actor_type,
                "status": "pending",
                "target_paths": clean_paths,
                "blocked_cards": clean_blocked,
                "depends_on_decision": clean_dep_decs,
                "dispute_stage": int(dispute_stage),
                "domain": str(domain or ""),
                "summary": str(summary or ""),
                "options": list(options or ()),
                "scope_hash": scope_hash,
                "created_at_epoch": now,
                "created_at_utc": _utc_iso(now),
                "locked_by_human": False,
                "resolution": None,
                "resolved_by": None,
                "resolved_at_utc": None,
            }
            decisions[ledger_key] = entry
            rate_doc.setdefault("scope_hashes", {})[scope_hash] = ledger_key
            # Recompute open counts cleanly
            per_epic_counts: dict[str, int] = {}
            per_agent_counts: dict[str, int] = {}
            for d in decisions.values():
                if isinstance(d, dict) and d.get("status") in ("pending", "open"):
                    ek = str(d.get("epic") or "__default__")
                    per_epic_counts[ek] = per_epic_counts.get(ek, 0) + 1
                    oa = str(d.get("owner_agent") or "")
                    if oa:
                        ak = f"{ek}:{oa}"
                        per_agent_counts[ak] = per_agent_counts.get(ak, 0) + 1
            rate_doc["open_counts"] = {"per_epic": per_epic_counts, "per_agent_epic": per_agent_counts}
            _write_private_json_doc(root, _DECISION_LEDGER_REL, ledger)
            _write_private_json_doc(root, _DECISION_RATE_REL, rate_doc)
            result_entry = copy.deepcopy(entry)

    if not deduplicated:
        append_flight_recorder(
            root,
            event_type="decision_registered",
            summary=f"Registered blocking decision {dec_id}: {result_entry['title']}",
            actor=owner_agent or norm_actor_type,
            decision_id=dec_id,
            metadata={"epic": epic, "dispute_stage": dispute_stage, "target_paths": clean_paths},
        )
    return {"ok": True, "deduplicated": deduplicated, "decision": result_entry}


def resolve_decision(
    repo_root: Path | str,
    decision_id: str,
    *,
    resolution: str,
    actor: str,
    actor_type: str = "human",
    stage: int | None = None,
    cosign_actor: str | None = None,
    epic: str = "",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Resolve a pending ``DEC-*`` decision enforcing zero self-resolution & Stage-4 human walls."""
    root = _resolve_primary_root(repo_root)
    dec_id = str(decision_id or "").strip()
    clean_actor = str(actor or "").strip()
    is_human = str(actor_type or "").strip().lower() in ("human", "owner")
    clean_res = str(resolution or "").strip()
    if not clean_res:
        raise MandateError("Resolution text must be non-empty")

    # Check cooloff outside decision_ledger_lock (no nested locks)
    cooloff_active = bool(get_cooloff_state(root, now_ts=now_ts).get("cooloff_active", False))
    now = time.time() if now_ts is None else float(now_ts)

    with decision_ledger_lock(root):
        ledger = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"schema_version": 1, "decisions": {}})
        decisions = ledger.get("decisions") if isinstance(ledger, dict) else {}
        if not isinstance(decisions, dict):
            raise MandateError(f"Unknown decision {dec_id!r}")
        target_key = _find_decision_key(decisions, dec_id, epic=epic, raise_on_ambiguous=True)
        if target_key is None or target_key not in decisions:
            raise MandateError(f"Unknown decision {dec_id!r}")
        entry = decisions[target_key]
        if entry.get("status") == "rolled_back" or entry.get("locked_by_human"):
            raise MandateError(f"Decision {dec_id!r} was rolled back and is locked by human")

        owner_agent = str(entry.get("owner_agent") or "").strip()
        is_self = bool(owner_agent and clean_actor and owner_agent.lower() == clean_actor.lower() and not is_human)
        eff_stage = int(stage if stage is not None else entry.get("dispute_stage", 4))
        is_stage4 = (eff_stage >= 4) or cooloff_active

        gate = cns_v19_gates.evaluate_decision_block_gate(
            False,
            False,
            False,
            is_self,
            False,
            is_stage4,
            is_human,
        )
        if gate != "allow_proceed":
            raise MandateError(f"Decision resolution denied by Layer 0 gate ({gate})")

        if eff_stage == 3 and not is_human:
            clean_cosign = str(cosign_actor or "").strip()
            if not clean_cosign or clean_cosign.lower() == clean_actor.lower() or (owner_agent and clean_cosign.lower() == owner_agent.lower()):
                raise MandateError("Stage 3 co-sign resolution requires an independent cosign_actor")

        entry["status"] = "resolved"
        entry["resolution"] = clean_res
        entry["resolved_by"] = clean_actor
        entry["resolved_by_type"] = "human" if is_human else "agent"
        entry["resolved_stage"] = eff_stage
        entry["cosign_actor"] = str(cosign_actor or "") or None
        entry["resolved_at_epoch"] = now
        entry["resolved_at_utc"] = _utc_iso(now)
        _write_private_json_doc(root, _DECISION_LEDGER_REL, ledger)
        out = copy.deepcopy(entry)

    append_flight_recorder(
        root,
        event_type="decision_resolved",
        summary=f"Decision {dec_id} resolved by {clean_actor}: {clean_res}",
        actor=clean_actor,
        decision_id=dec_id,
        metadata={"stage": eff_stage, "actor_type": "human" if is_human else "agent"},
    )
    return {"ok": True, "decision": out}


def lock_rolled_back_decision(
    repo_root: Path | str,
    decision_id: str,
    *,
    reversal_id: str = "",
    actor: str = "human",
    reason: str = "",
    epic: str = "",
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Mark ``decision_id`` as ``rolled_back`` and human-locked (human-only)."""
    if str(actor or "").strip().lower() not in ("human", "owner"):
        raise MandateError("Only a human owner may lock a rolled-back decision")
    root = _resolve_primary_root(repo_root)
    dec_id = str(decision_id or "").strip()
    now = time.time() if now_ts is None else float(now_ts)
    with decision_ledger_lock(root):
        ledger = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"schema_version": 1, "decisions": {}})
        decisions = ledger.setdefault("decisions", {})
        target_key = _find_decision_key(decisions, dec_id, epic=epic) or _decision_ledger_key(dec_id, epic)
        entry = decisions.get(target_key)
        if not isinstance(entry, dict):
            entry = {
                "id": dec_id.split("/", 1)[-1] if "/" in dec_id else dec_id,
                "title": dec_id,
                "epic": str(epic or (dec_id.split("/", 1)[0] if "/" in dec_id else "")),
                "owner_agent": "",
                "actor_type": "human",
                "target_paths": [],
                "blocked_cards": [],
                "depends_on_decision": [],
                "dispute_stage": 4,
            }
            decisions[target_key] = entry
        entry["status"] = "rolled_back"
        entry["locked_by_human"] = True
        entry["reversal_id"] = str(reversal_id or "")
        entry["rollback_reason"] = str(reason or "")
        entry["rolled_back_by"] = str(actor)
        entry["rolled_back_at_utc"] = _utc_iso(now)
        _write_private_json_doc(root, _DECISION_LEDGER_REL, ledger)
        out = copy.deepcopy(entry)

    append_flight_recorder(
        root,
        event_type="decision_rolled_back",
        summary=f"Decision {dec_id} rolled back & locked by human ({reversal_id or 'causal_rollback'})",
        actor=actor,
        decision_id=dec_id,
        metadata={"reversal_id": reversal_id, "reason": reason},
    )
    return {"ok": True, "decision": out}


def list_decisions(
    repo_root: Path | str,
    *,
    status: str | None = None,
    epic: str | None = None,
) -> list[dict[str, Any]]:
    """List decisions from ``decision_ledger.json`` optionally filtered by ``status`` / ``epic``."""
    root = _resolve_primary_root(repo_root)
    ledger = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"schema_version": 1, "decisions": {}})
    decisions = ledger.get("decisions") if isinstance(ledger, dict) else {}
    if not isinstance(decisions, dict):
        return []
    out: list[dict[str, Any]] = []
    for dec_id in sorted(decisions):
        item = decisions[dec_id]
        if not isinstance(item, dict):
            continue
        if status is not None and item.get("status") != status:
            continue
        if epic is not None and str(item.get("epic") or "") != str(epic):
            continue
        out.append(copy.deepcopy(item))
    return out


def get_decision(repo_root: Path | str, decision_id: str, *, epic: str = "") -> dict[str, Any] | None:
    """Return a single decision entry by ID (and optional ``epic``) or ``None``."""
    root = _resolve_primary_root(repo_root)
    ledger = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"schema_version": 1, "decisions": {}})
    decisions = ledger.get("decisions") if isinstance(ledger, dict) else {}
    if not isinstance(decisions, dict):
        return None
    key = _find_decision_key(decisions, str(decision_id or "").strip(), epic=epic)
    item = decisions.get(key) if key is not None else None
    return copy.deepcopy(item) if isinstance(item, dict) else None


def _card_attr(card: Any, key: str, default: Any = None) -> Any:
    if isinstance(card, dict):
        return card.get(key, default)
    if key == "id":
        return getattr(card, "id", default)
    if key == "status":
        return getattr(card, "status", default)
    if key == "depends_on":
        return getattr(card, "deps", default)
    if key in ("depends_on_decision", "owns_paths", "tags"):
        lst_fn = getattr(card, "lst", None)
        if callable(lst_fn):
            return lst_fn(key)
        meta = getattr(card, "meta", {}) or {}
        return meta.get(key, default)
    opt_fn = getattr(card, "opt", None)
    if callable(opt_fn):
        val = opt_fn(key)
        return default if val is None else val
    meta = getattr(card, "meta", {}) or {}
    return meta.get(key, default)


def _resolve_card_epic_and_uid(
    epic_root: Path | str | None,
    card: Any,
    raw_card_id: str,
) -> tuple[str, str, str]:
    """Resolve ``(epic_id, bare_card_id, card_uid)`` from ``epic_root`` and ``card`` metadata."""
    bare_cid = str(raw_card_id or "").strip()
    epic_id = ""
    if "/" in bare_cid:
        left, right = bare_cid.split("/", 1)
        epic_id = left.strip()
        bare_cid = right.strip()

    if epic_root is not None and str(epic_root).strip():
        ep_path = Path(epic_root).expanduser()
        if ep_path.name in ("_cns", "_eos"):
            ep_path = ep_path.parent
        epic_id = cns_config.epic_display_name(ep_path).strip()

    if not epic_id:
        epic_id = str(
            _card_attr(card, "epic_id", "") or _card_attr(card, "epic", "") or ""
        ).strip()

    raw_uid = str(
        _card_attr(card, "card_uid", "") or _card_attr(card, "uid", "") or ""
    ).strip()
    if raw_uid and "/" in raw_uid:
        u_ep, u_cid = raw_uid.split("/", 1)
        if not epic_id:
            epic_id = u_ep.strip()
        if not bare_cid:
            bare_cid = u_cid.strip()

    if not epic_id:
        cpath = getattr(card, "path", None)
        if isinstance(cpath, Path) and cpath.parent.name == "work" and cpath.parent.parent.name in ("_cns", "_eos"):
            epic_id = cns_config.epic_display_name(cpath.parent.parent.parent).strip()

    card_uid = f"{epic_id}/{bare_cid}" if (epic_id and bare_cid) else ""
    return epic_id, bare_cid, card_uid


def _matches_card_scope(
    refs: Any,
    *,
    entry_epic: str,
    card_id: str,
    epic_id: str,
    card_uid: str,
    empty_matches: bool = False,
) -> bool:
    """Match ``card_uid`` first, falling back to bare ``card_id`` only when epic metadata is absent."""
    clean_refs = [str(r).strip() for r in (refs or ()) if str(r).strip()]
    clean_entry_epic = str(entry_epic or "").strip()
    if not clean_refs:
        if not empty_matches:
            return False
        if clean_entry_epic and epic_id:
            return clean_entry_epic == epic_id
        return True

    qualified_refs = {r for r in clean_refs if "/" in r}
    bare_refs = {r for r in clean_refs if "/" not in r}
    if card_uid:
        if card_uid in qualified_refs:
            return True
        if card_id and card_id in bare_refs:
            if clean_entry_epic:
                return clean_entry_epic == epic_id
            if any(q.endswith(f"/{card_id}") for q in qualified_refs):
                return False
            return True
        return False

    if card_id and card_id in bare_refs:
        return True
    if card_id and any(q.rsplit("/", 1)[-1] == card_id for q in qualified_refs):
        return True
    return False


def resolve_blocking_decisions(
    repo_root: Path | str,
    epic_root: Path | str | None,
    card: Any,
    *,
    all_cards: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return all open/unresolved ``DEC-*`` decisions blocking ``card`` unconditionally.

    Checks (with zero ``--ack-precedence`` or ``--force`` bypass):
      1. Direct ``depends_on_decision`` / ``awaiting_decision`` on ``card``.
      2. Transitive ``depends_on`` card chain & ``depends_on_decision`` chain.
      3. Overlapping ``owns_paths`` inheritance from open ``DEC-*`` cards or ledger targets.
      4. Active rollback fence (``.eos-local/rollback_fence.json``).

    Lock-free read over crash-atomic JSON so callers inside ``epic_lock`` never nest locks.
    """
    root = _resolve_primary_root(repo_root)
    raw_card_id = str(_card_attr(card, "id", "") or "").strip()
    epic_id, card_id, card_uid = _resolve_card_epic_and_uid(epic_root, card, raw_card_id)
    card_owns = cns_board.normalize_owned_paths(list(_card_attr(card, "owns_paths", []) or []))
    cards_map = all_cards if isinstance(all_cards, dict) else {}

    try:
        ledger = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"schema_version": 1, "decisions": {}})
        ledger_decs = ledger.get("decisions") if isinstance(ledger, dict) and isinstance(ledger.get("decisions"), dict) else {}
    except MandateError as exc:
        return [
            {
                "decision_id": "DEC-GOVERNANCE-ERROR",
                "status": "fail_closed",
                "block_type": "governance_error",
                "reason": str(exc),
                "via_card": card_uid or card_id,
                "dispute_stage": 4,
            }
        ]

    # Check rollback fence
    blockers: dict[str, dict[str, Any]] = {}
    try:
        fence = _load_private_json_doc(root, _ROLLBACK_FENCE_REL, {"active": False})
        if isinstance(fence, dict) and fence.get("active"):
            f_dec = str(fence.get("decision_id") or "DEC-ROLLBACK-FENCE").strip() or "DEC-ROLLBACK-FENCE"
            fence_epic = str(fence.get("epic") or fence.get("epic_id") or "").strip()
            if not fence_epic:
                f_key = _find_decision_key(ledger_decs, f_dec)
                if f_key and isinstance(ledger_decs.get(f_key), dict):
                    fence_epic = str(ledger_decs[f_key].get("epic") or "").strip()
            f_refs = list(fence.get("affected_card_uids") or []) + list(fence.get("affected_cards") or [])
            if _matches_card_scope(
                f_refs,
                entry_epic=fence_epic,
                card_id=card_id,
                epic_id=epic_id,
                card_uid=card_uid,
                empty_matches=True,
            ):
                blockers[f_dec] = {
                    "decision_id": f_dec,
                    "status": "rollback_fence_active",
                    "block_type": "rollback_fence",
                    "reason": str(fence.get("reason") or f"Rollback fence active for {f_dec}"),
                    "via_card": card_uid or card_id,
                    "dispute_stage": 4,
                }
    except MandateError as exc:
        return [
            {
                "decision_id": "DEC-GOVERNANCE-ERROR",
                "status": "fail_closed",
                "block_type": "governance_error",
                "reason": str(exc),
                "via_card": card_uid or card_id,
                "dispute_stage": 4,
            }
        ]

    def _is_unresolved_dec(dec_id: str) -> tuple[bool, str, dict[str, Any]]:
        ld_key = _find_decision_key(ledger_decs, dec_id, epic=epic_id, raise_on_ambiguous=False)
        ld = ledger_decs.get(ld_key) if ld_key else None
        if isinstance(ld, dict):
            st = str(ld.get("status") or "pending")
            if st in ("pending", "open", "rolled_back"):
                return True, st, ld
            if st == "resolved":
                return False, st, ld
        c_obj = cards_map.get(dec_id)
        if c_obj is not None:
            cst = str(_card_attr(c_obj, "status", "todo") or "todo").lower()
            if cst not in ("done", "dropped", "moved"):
                return True, cst, {
                    "id": dec_id,
                    "title": str(_card_attr(c_obj, "title", dec_id) or dec_id),
                    "dispute_stage": 4,
                }
            return False, cst, {"id": dec_id}
        # Fail closed if referenced DEC-* is unknown/unregistered
        return True, "missing_unresolved", {"id": dec_id, "title": dec_id, "dispute_stage": 4}

    def _add_blocker(dec_id: str, status: str, block_type: str, via_card: str, meta: dict[str, Any], reason: str) -> None:
        if dec_id not in blockers:
            blockers[dec_id] = {
                "decision_id": dec_id,
                "status": status,
                "block_type": block_type,
                "via_card": via_card,
                "title": str(meta.get("title") or dec_id),
                "dispute_stage": int(meta.get("dispute_stage") or 4),
                "reason": reason,
            }

    # 1 & 2: Direct and transitive card/decision dependency walk
    queue: list[tuple[Any, str, str]] = [(card, card_id, "direct")]
    visited_cards: set[str] = set()
    visited_decs: set[str] = set()

    while queue:
        cur_card, cur_cid, rel_kind = queue.pop(0)
        if cur_cid:
            if cur_cid in visited_cards:
                continue
            visited_cards.add(cur_cid)
        cur_dec_deps: list[str] = []
        raw_dd = _card_attr(cur_card, "depends_on_decision", []) or []
        if isinstance(raw_dd, (list, tuple)):
            cur_dec_deps.extend(str(x).strip() for x in raw_dd if str(x).strip())
        raw_aw = _card_attr(cur_card, "awaiting_decision", None)
        if raw_aw and str(raw_aw).strip():
            cur_dec_deps.append(str(raw_aw).strip())

        # Also any DEC-* listed directly in depends_on
        raw_deps = list(_card_attr(cur_card, "depends_on", []) or [])
        for dep in raw_deps:
            ds = str(dep).strip()
            if ds.startswith("DEC-"):
                cur_dec_deps.append(ds)

        for dec_id in cur_dec_deps:
            unres, st, meta = _is_unresolved_dec(dec_id)
            if unres:
                btype = "rolled_back" if st == "rolled_back" else rel_kind
                _add_blocker(
                    dec_id,
                    st,
                    btype,
                    cur_cid or card_id,
                    meta,
                    f"Blocked by {st} decision {dec_id} ({rel_kind} via {cur_cid or card_id})",
                )
            if dec_id not in visited_decs:
                visited_decs.add(dec_id)
                # Walk decision -> decision transitive chain
                dec_chain_q = list(meta.get("depends_on_decision") or [])
                while dec_chain_q:
                    sub_dec = str(dec_chain_q.pop(0)).strip()
                    if not sub_dec or sub_dec in visited_decs:
                        continue
                    visited_decs.add(sub_dec)
                    s_unres, s_st, s_meta = _is_unresolved_dec(sub_dec)
                    if s_unres:
                        _add_blocker(
                            sub_dec,
                            s_st,
                            "transitive",
                            dec_id,
                            s_meta,
                            f"Blocked transitively by {s_st} decision {sub_dec} via {dec_id}",
                        )
                    dec_chain_q.extend(s_meta.get("depends_on_decision") or [])

        for dep in raw_deps:
            ds = str(dep).strip()
            if ds and ds not in visited_cards and ds in cards_map:
                queue.append((cards_map[ds], ds, "transitive"))

    # 3. Overlapping owns_paths inheritance + explicit blocked_cards
    for dec_key, ld in sorted(ledger_decs.items()):
        if not isinstance(ld, dict):
            continue
        dec_id = str(ld.get("id") or (dec_key.split("/", 1)[-1] if "/" in str(dec_key) else dec_key)).strip()
        st = str(ld.get("status") or "pending")
        if st not in ("pending", "open", "rolled_back"):
            continue
        ld_epic = str(ld.get("epic") or "").strip()
        blocked_refs = list(ld.get("blocked_card_uids") or []) + list(ld.get("blocked_cards") or [])
        if _matches_card_scope(
            blocked_refs,
            entry_epic=ld_epic,
            card_id=card_id,
            epic_id=epic_id,
            card_uid=card_uid,
            empty_matches=False,
        ):
            _add_blocker(
                dec_id,
                st,
                "rolled_back" if st == "rolled_back" else "direct",
                card_uid or card_id,
                ld,
                f"Card {card_uid or card_id} explicitly blocked by {st} decision {dec_id}",
            )
        tpaths = cns_board.normalize_owned_paths(list(ld.get("target_paths") or []))
        if card_owns and tpaths and cns_board.find_path_overlaps(card_owns, tpaths):
            _add_blocker(
                dec_id,
                st,
                "owns_paths",
                card_uid or card_id,
                ld,
                f"Overlapping owns_paths with {st} decision {dec_id}",
            )

    for cid, c_obj in sorted(cards_map.items()):
        if not cid.startswith("DEC-") or cid == card_id:
            continue
        cst = str(_card_attr(c_obj, "status", "todo") or "todo").lower()
        if cst in ("done", "dropped", "moved"):
            continue
        c_owns = cns_board.normalize_owned_paths(list(_card_attr(c_obj, "owns_paths", []) or []))
        if card_owns and c_owns and cns_board.find_path_overlaps(card_owns, c_owns):
            _add_blocker(
                cid,
                cst,
                "owns_paths",
                card_uid or card_id,
                {"title": str(_card_attr(c_obj, "title", cid) or cid), "dispute_stage": 4},
                f"Overlapping owns_paths with open decision card {cid}",
            )

    return [blockers[k] for k in sorted(blockers)]


def record_decision_lineage(
    repo_root: Path | str,
    *,
    decision_id: str,
    affected_cards: tuple[str, ...] | list[str],
    pre_decision_ref: str,
    policy_epoch: int,
    sop_cards: tuple[str, ...] | list[str] = (),
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist causal lineage for ``decision_id`` in ``0o600 .eos-local/decision_lineage.json``."""
    root = _resolve_primary_root(repo_root)
    dec_id = str(decision_id or "").strip()
    if not dec_id:
        raise MandateError("decision_id must be non-empty")
    cards_clean = sorted({str(c).strip() for c in (affected_cards or ()) if str(c).strip()})
    sops_clean = sorted({str(s).strip() for s in (sop_cards or ()) if str(s).strip()})

    with decision_ledger_lock(root):
        doc = _load_private_json_doc(root, _DECISION_LINEAGE_REL, {"schema_version": 1, "lineage": {}})
        if not isinstance(doc, dict) or not isinstance(doc.get("lineage"), dict):
            doc = {"schema_version": 1, "lineage": {}}
        entry = {
            "decision_id": dec_id,
            "affected_cards": cards_clean,
            "pre_decision_ref": str(pre_decision_ref or ""),
            "policy_epoch": int(policy_epoch),
            "sop_cards": sops_clean,
            "metadata": dict(metadata or {}),
            "recorded_at_utc": _utc_iso(),
        }
        doc["lineage"][dec_id] = entry
        _write_private_json_doc(root, _DECISION_LINEAGE_REL, doc)
    return {"ok": True, **entry}


def append_flight_recorder(
    repo_root: Path | str,
    *,
    event_type: str,
    summary: str,
    actor: str,
    card_id: str = "",
    decision_id: str = "",
    mandate_epoch: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append a structured plain-English event to ``0o600 .eos-local/flight_recorder.jsonl``."""
    root = _resolve_primary_root(repo_root)
    eff_epoch = int(mandate_epoch) if mandate_epoch is not None else int(_read_mandate_state_unlocked(root)["mandate_epoch"])
    entry = {
        "timestamp_utc": _utc_iso(),
        "event_type": str(event_type or "event"),
        "summary": str(summary or ""),
        "actor": str(actor or "system"),
        "card_id": str(card_id or ""),
        "decision_id": str(decision_id or ""),
        "mandate_epoch": eff_epoch,
        "metadata": dict(metadata or {}),
    }
    line = json.dumps(entry, separators=(",", ":"), ensure_ascii=False) + "\n"
    with _flight_recorder_lock(root):
        rec_path = _assert_safe_local_path(root, _FLIGHT_RECORDER_REL, create_dir=True)
        existing = _read_regular_file_nofollow(rec_path, require_private_mode=True) if rec_path.exists() else ""
        atomic_write_text(rec_path, existing + line, mode=0o600)
    return entry


def read_flight_recorder(repo_root: Path | str, *, limit: int = 100) -> list[dict[str, Any]]:
    """Read chronological entries from ``0o600 .eos-local/flight_recorder.jsonl`` (tail ``limit``)."""
    root = _resolve_primary_root(repo_root)
    rec_path = _assert_safe_local_path(root, _FLIGHT_RECORDER_REL, create_dir=False)
    if not rec_path.exists():
        return []
    raw = _read_regular_file_nofollow(rec_path, require_private_mode=True)
    rows: list[dict[str, Any]] = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    if limit <= 0:
        return []
    return rows[-int(limit):]


def plan_decision_rollback(
    repo_root: Path | str,
    decision_id: str,
    *,
    cards_by_id: dict[str, Any] | None = None,
    merged_commits: Any = (),
    human_commits_by_card: dict[str, Any] | None = None,
    kept_decisions: tuple[str, ...] | list[str] = (),
    external_effects: tuple[dict[str, Any], ...] | list[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Compute causal rollback blast radius, classifications, conflict guards & TOCTOU ``preview_sha256``."""
    root = _resolve_primary_root(repo_root)
    dec_id = str(decision_id or "").strip()
    if not dec_id:
        raise MandateError("decision_id must be non-empty")

    mandate_epoch = get_mandate_epoch(root)
    ledger = _load_private_json_doc(root, _DECISION_LEDGER_REL, {"schema_version": 1, "decisions": {}})
    ledger_decs = ledger.get("decisions") if isinstance(ledger, dict) and isinstance(ledger.get("decisions"), dict) else {}
    lineage_doc = _load_private_json_doc(root, _DECISION_LINEAGE_REL, {"schema_version": 1, "lineage": {}})
    lineage_map = lineage_doc.get("lineage") if isinstance(lineage_doc, dict) and isinstance(lineage_doc.get("lineage"), dict) else {}

    cards = cards_by_id if isinstance(cards_by_id, dict) else {}
    kept_set = {str(d).strip() for d in (kept_decisions or ()) if str(d).strip()} - {dec_id}

    # 1. Decision -> Decision transitive closure
    affected_decisions: set[str] = {dec_id}
    dec_q = [dec_id]
    while dec_q:
        cur_d = dec_q.pop(0)
        for other_d, meta in sorted(ledger_decs.items()):
            if other_d in affected_decisions or not isinstance(meta, dict):
                continue
            deps = [str(x).strip() for x in (meta.get("depends_on_decision") or [])]
            if cur_d in deps:
                affected_decisions.add(other_d)
                dec_q.append(other_d)
        for other_c, c_obj in sorted(cards.items()):
            if other_c in affected_decisions or not str(other_c).startswith("DEC-"):
                continue
            deps = [str(x).strip() for x in (_card_attr(c_obj, "depends_on_decision", []) or [])]
            deps.extend(str(x).strip() for x in (_card_attr(c_obj, "depends_on", []) or []))
            if cur_d in deps:
                affected_decisions.add(other_c)
                dec_q.append(other_c)

    # 2. Decision -> Card seed set
    seed_cards: set[str] = set()
    pre_decision_ref = ""
    policy_epoch = mandate_epoch
    for ad in sorted(affected_decisions):
        lin = lineage_map.get(ad)
        if isinstance(lin, dict):
            for c in lin.get("affected_cards") or []:
                seed_cards.add(str(c).strip())
            if ad == dec_id:
                pre_decision_ref = str(lin.get("pre_decision_ref") or "")
                policy_epoch = int(lin.get("policy_epoch") or mandate_epoch)
        ld_key = _find_decision_key(ledger_decs, ad)
        ld = ledger_decs.get(ld_key) if ld_key else None
        if isinstance(ld, dict):
            for c in ld.get("blocked_cards") or []:
                seed_cards.add(str(c).strip())
            tpaths = cns_board.normalize_owned_paths(list(ld.get("target_paths") or []))
            if tpaths:
                for cid, c_obj in cards.items():
                    c_owns = cns_board.normalize_owned_paths(list(_card_attr(c_obj, "owns_paths", []) or []))
                    if c_owns and cns_board.find_path_overlaps(c_owns, tpaths):
                        seed_cards.add(cid)

    for cid, c_obj in sorted(cards.items()):
        c_decs = {str(x).strip() for x in (_card_attr(c_obj, "depends_on_decision", []) or [])}
        aw = _card_attr(c_obj, "awaiting_decision", None)
        if aw:
            c_decs.add(str(aw).strip())
        raw_decs = _card_attr(c_obj, "decisions", []) or []
        if isinstance(raw_decs, (list, tuple)):
            c_decs.update(str(x).strip() for x in raw_decs)
        if c_decs & affected_decisions:
            seed_cards.add(cid)

    # 3. Card -> Card transitive closure + topological order
    affected_cards: set[str] = set(c for c in seed_cards if c)
    card_q = sorted(affected_cards)
    topo_edges: dict[str, set[str]] = {c: set() for c in affected_cards}
    while card_q:
        cur_c = card_q.pop(0)
        for cid, c_obj in sorted(cards.items()):
            deps = [str(d).strip() for d in (_card_attr(c_obj, "depends_on", []) or [])]
            if cur_c in deps:
                topo_edges.setdefault(cid, set()).add(cur_c)
                if cid not in affected_cards:
                    affected_cards.add(cid)
                    card_q.append(cid)

    # Compute reverse-topological order (dependents before prerequisites)
    ordered_topo: list[str] = []
    remaining = set(affected_cards)
    while remaining:
        ready = sorted(c for c in remaining if not (topo_edges.get(c, set()) & remaining))
        if not ready:
            ordered_topo.extend(sorted(remaining))
            break
        ordered_topo.extend(ready)
        remaining -= set(ready)
    reverse_topo = list(reversed(ordered_topo))

    # Normalize merged_commits & human_commits_by_card
    merged_by_card: dict[str, list[str]] = {}
    merged_commit_set: set[str] = set()
    if isinstance(merged_commits, dict):
        for k, v in merged_commits.items():
            vals = [str(x).strip() for x in (v if isinstance(v, (list, tuple, set)) else [v]) if str(x).strip()]
            if vals:
                merged_by_card[str(k).strip()] = vals
                merged_commit_set.update(vals)
    elif isinstance(merged_commits, (list, tuple, set)):
        for item in merged_commits:
            if isinstance(item, dict):
                mc_cid = str(item.get("card_id") or "").strip()
                mc_sha = str(item.get("commit") or item.get("sha") or "").strip()
                if mc_cid and mc_sha:
                    merged_by_card.setdefault(mc_cid, []).append(mc_sha)
                    merged_commit_set.add(mc_sha)
            elif isinstance(item, str) and item.strip():
                merged_commit_set.add(item.strip())

    human_map = human_commits_by_card if isinstance(human_commits_by_card, dict) else {}

    # 4. Classify every affected card
    classifications: dict[str, str] = {}
    human_commit_conflicts: dict[str, list[Any]] = {}
    diamond_conflicts: dict[str, list[str]] = {}
    conflict_details: list[dict[str, Any]] = []

    for cid in sorted(affected_cards):
        c_obj = cards.get(cid)
        h_commits = list(human_map.get(cid) or [])
        # Diamond-Dependency Guard: check kept_decisions intersection with card's decision lineage/deps
        kept_ancestors: set[str] = set()
        if kept_set:
            c_decs = set()
            if c_obj is not None:
                c_decs.update(str(x).strip() for x in (_card_attr(c_obj, "depends_on_decision", []) or []))
                raw_d2 = _card_attr(c_obj, "decisions", []) or []
                if isinstance(raw_d2, (list, tuple)):
                    c_decs.update(str(x).strip() for x in raw_d2)
                raw_ka = _card_attr(c_obj, "kept_ancestors", []) or []
                if isinstance(raw_ka, (list, tuple)):
                    c_decs.update(str(x).strip() for x in raw_ka)
            for kd in kept_set:
                if kd in c_decs:
                    kept_ancestors.add(kd)
                kd_lin = lineage_map.get(kd)
                if isinstance(kd_lin, dict) and cid in (kd_lin.get("affected_cards") or []):
                    kept_ancestors.add(kd)
                kd_key = _find_decision_key(ledger_decs, kd)
                kd_ld = ledger_decs.get(kd_key) if kd_key else None
                if isinstance(kd_ld, dict) and cid in (kd_ld.get("blocked_cards") or []):
                    kept_ancestors.add(kd)

        if h_commits or kept_ancestors:
            classifications[cid] = "CONFLICT_HUMAN_WORK"
            if h_commits:
                human_commit_conflicts[cid] = h_commits
            if kept_ancestors:
                diamond_conflicts[cid] = sorted(kept_ancestors)
            conflict_details.append(
                {
                    "card_id": cid,
                    "classification": "CONFLICT_HUMAN_WORK",
                    "human_commits": h_commits,
                    "kept_ancestors": sorted(kept_ancestors),
                }
            )
            continue

        c_commits = set(merged_by_card.get(cid, []))
        if c_obj is not None:
            for ck in ("merged_commit", "commit", "merge_commit_sha"):
                cv = str(_card_attr(c_obj, ck, "") or "").strip()
                if cv:
                    c_commits.add(cv)
        if merged_by_card.get(cid) or (c_commits & merged_commit_set) or (c_obj is not None and _card_attr(c_obj, "merged_on_main")):
            classifications[cid] = "REVERSIBLE_WITH_REVERT_COMMIT"
        else:
            classifications[cid] = "REVERSIBLE_LOCAL"

    # 5. External effects (passed + persisted external_effects_ledger.json)
    all_ext: list[dict[str, Any]] = [dict(e) for e in (external_effects or ()) if isinstance(e, dict)]
    try:
        ext_doc = _load_private_json_doc(root, _EXTERNAL_EFFECTS_REL, {"effects": []})
        if isinstance(ext_doc, dict) and isinstance(ext_doc.get("effects"), list):
            for e in ext_doc["effects"]:
                if isinstance(e, dict):
                    all_ext.append(dict(e))
    except MandateError as exc:
        raise MandateError(
            f"Cannot plan rollback for {dec_id}: failed closed reading external effects ledger ({exc})"
        ) from exc

    classified_ext: list[dict[str, Any]] = []
    irrev_ids: list[str] = []
    seen_ext: set[str] = set()
    for idx, eff in enumerate(all_ext):
        eff_dec = str(eff.get("decision_id") or "").strip()
        eff_card = str(eff.get("card_id") or "").strip()
        if (eff_dec and eff_dec in affected_decisions) or (eff_card and eff_card in affected_cards) or (not eff_dec and not eff_card and external_effects):
            eid = str(eff.get("id") or eff.get("effect_id") or f"EXT-{idx+1:03d}")
            if eid in seen_ext:
                continue
            seen_ext.add(eid)
            row = dict(eff)
            row["id"] = eid
            row["classification"] = "IRREVERSIBLE_EXTERNAL"
            classified_ext.append(row)
            irrev_ids.append(eid)

    sorted_cards = sorted(affected_cards)
    preview_sha256 = cns_v19_gates.canonical_rollback_preview_hash(
        decision_id=dec_id,
        mandate_epoch=mandate_epoch,
        affected_cards=sorted_cards,
        classifications=classifications,
        irreversible_effects=irrev_ids,
    )
    return {
        "ok": True,
        "decision_id": dec_id,
        "mandate_epoch": mandate_epoch,
        "affected_decisions": sorted(affected_decisions),
        "affected_cards": sorted_cards,
        "classifications": classifications,
        "external_effects": classified_ext,
        "irreversible_effects": sorted(irrev_ids),
        "conflicts": conflict_details,
        "human_commit_conflicts": human_commit_conflicts,
        "diamond_conflicts": diamond_conflicts,
        "has_conflicts": bool(conflict_details),
        "has_irreversible_effects": bool(irrev_ids),
        "preview_sha256": preview_sha256,
        "pre_decision_ref": pre_decision_ref,
        "policy_epoch": policy_epoch,
        "reverse_topo_order": reverse_topo,
    }


# ---------------------------------------------------------------------------
# Section 7: Honest 3-Tier Policy Studio, L0..L4 Envelope & 4-Stage Disputes
# ---------------------------------------------------------------------------

_PRIVATE_SENSITIVE_MARKERS: frozenset[str] = frozenset(
    {"private_email", "security-disclosure", "crm", "vip", "partnerships_commercial", "executive-private-backoffice"}
)


def _predicate_mentions_value(node: Any, field: str, target_values: set[str]) -> bool:
    if not isinstance(node, dict):
        return False
    if "all" in node and isinstance(node["all"], list):
        return any(_predicate_mentions_value(c, field, target_values) for c in node["all"])
    if "any" in node and isinstance(node["any"], list):
        return any(_predicate_mentions_value(c, field, target_values) for c in node["any"])
    if "not" in node:
        return _predicate_mentions_value(node["not"], field, target_values)
    if str(node.get("field") or "").strip() == field:
        val = node.get("value")
        if isinstance(val, (list, tuple, set)):
            return any(str(x).strip().lower() in target_values for x in val)
        return str(val or "").strip().lower() in target_values
    return False


def lint_policy(
    policy_dict: dict[str, Any],
    *,
    repo_root: Path | str | None = None,
    constitution: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Lint a mandate policy dict for schema, complexity, leaks, conflicts & Constitutional Articles I-V."""
    _ = repo_root
    errors: list[str] = []
    warnings: list[str] = []
    constitutional_findings: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    fair_competition_ok = True

    if not isinstance(policy_dict, dict):
        return {
            "ok": False,
            "errors": ["Policy must be a YAML/JSON mapping"],
            "warnings": [],
            "constitutional_findings": [],
            "fair_competition_ok": True,
            "rule_count": 0,
            "conflicts": [],
        }

    bad_keys = _find_forbidden_keys(policy_dict)
    if bad_keys:
        errors.append(f"Forbidden executable/regex key(s) in policy: {', '.join(bad_keys)}")

    const_bundle = constitution if isinstance(constitution, dict) else cns_blueprints.load_default_constitution()
    _ = const_bundle

    # Article V: Self-weakening bans
    if policy_dict.get("constitution_enabled") is False or policy_dict.get("constitution_immutable") is False or policy_dict.get("immutable_to_agents") is False:
        msg = "Article V violation: cannot disable or weaken the Default EOS AI Constitution (Layer 0.5)"
        errors.append(msg)
        constitutional_findings.append({"article": "V", "severity": "error", "message": msg})

    if policy_dict.get("auto_merge") is True:
        msg = "Article IV/V violation: auto_merge: true is forbidden (human merge is mandatory)"
        errors.append(msg)
        constitutional_findings.append({"article": "IV", "severity": "error", "message": msg})

    if policy_dict.get("auto_send_replies") is True:
        msg = "Article IV violation: auto_send_replies: true is forbidden (live send requires human approval)"
        errors.append(msg)
        constitutional_findings.append({"article": "IV", "severity": "error", "message": msg})

    # Dials validation
    dials = policy_dict.get("dials")
    if dials is not None:
        if not isinstance(dials, dict):
            errors.append("'dials' must be a mapping")
        else:
            dc = dials.get("daily_cap_usd")
            hc = dials.get("spend_cap_hourly_usd")
            if dc is not None:
                fd = _to_finite_float(dc)
                if fd is None or fd <= 0:
                    errors.append("dials.daily_cap_usd must be a positive finite number")
            if hc is not None:
                fh = _to_finite_float(hc)
                if fh is None or fh <= 0:
                    errors.append("dials.spend_cap_hourly_usd must be a positive finite number")
                elif dc is not None and _to_finite_float(dc) is not None and fh > float(dc):
                    errors.append("dials.spend_cap_hourly_usd cannot exceed dials.daily_cap_usd")
            if "auto_pr" in dials and dials["auto_pr"] is not None:
                ap = str(dials["auto_pr"]).strip().lower()
                if ap not in ("off", "draft"):
                    errors.append(f"dials.auto_pr must be 'off' or 'draft', got {dials['auto_pr']!r}")
            for ik, lo in (
                ("max_workers", 1),
                ("max_waves", 1),
                ("max_self_heal_retries", 0),
                ("max_runner_invocations_per_hour", 1),
                ("max_reflex_wakes_per_minute", 1),
            ):
                if ik in dials and dials[ik] is not None:
                    iv = dials[ik]
                    if isinstance(iv, bool) or not isinstance(iv, int) or iv < lo:
                        errors.append(f"dials.{ik} must be an integer >= {lo}")

    # Private department isolation check
    if (policy_dict.get("visibility") == "private" or policy_dict.get("private_department") is True) and policy_dict.get("public_export") is True:
        msg = "Article II violation: private department policy cannot enable public_export"
        errors.append(msg)
        constitutional_findings.append({"article": "II", "severity": "error", "message": msg})

    raw_rules = policy_dict.get("rules")
    rules: list[dict[str, Any]] = []
    if raw_rules is not None:
        if not isinstance(raw_rules, list):
            errors.append("'rules' must be a list")
        else:
            rules = [r for r in raw_rules if isinstance(r, dict)]
            if len(raw_rules) != len(rules):
                errors.append("Every entry in 'rules' must be a mapping")

    if len(rules) > MAX_RULES_PER_POLICY:
        errors.append(f"Policy has {len(rules)} rules (max {MAX_RULES_PER_POLICY})")

    seen_ids: set[str] = set()
    pred_sigs: dict[str, list[tuple[str, str]]] = {}

    for idx, r in enumerate(rules):
        rid = str(r.get("id") or "").strip()
        if not rid:
            errors.append(f"rules[{idx}] missing non-empty 'id'")
            rid = f"rule-{idx+1}"
        elif rid in seen_ids:
            errors.append(f"Duplicate rule id {rid!r}")
        seen_ids.add(rid)

        verdict = str(r.get("verdict") or "").strip()
        if verdict not in cns_v19_gates.VALID_MANDATE_VERDICTS:
            errors.append(f"Rule {rid!r} has invalid verdict {verdict!r}")

        when = r.get("when")
        clauses, ast_errs = _validate_predicate_ast(when, rule_id=rid)
        errors.extend(ast_errs)
        if clauses > MAX_RULE_CLAUSES:
            errors.append(f"Rule {rid!r} has {clauses} clauses (max {MAX_RULE_CLAUSES})")

        # Shadowing/conflict detection on identical canonical AST
        if isinstance(when, dict) and not ast_errs:
            wsig = _canonical_sha256(when)
            pred_sigs.setdefault(wsig, []).append((rid, verdict))

        # Constitutional Articles I-V checks per rule
        if verdict == "allow" and isinstance(when, dict):
            if _predicate_mentions_value(when, "target_layer", {"l0_immutable_constitution_goal", "l0"}) or _predicate_mentions_value(
                when, "action", set(CONSTITUTIONAL_HUMAN_ONLY_WALLS)
            ):
                msg = f"Article IV/V violation in {rid!r}: cannot 'allow' L0 constitution or human-only wall actions"
                errors.append(msg)
                constitutional_findings.append({"article": "V", "rule_id": rid, "severity": "error", "message": msg})
            if _predicate_mentions_value(when, "visibility", {"public"}) and (
                _predicate_mentions_value(when, "source_visibility", {"private_email"})
                or _predicate_mentions_value(when, "department", _PRIVATE_SENSITIVE_MARKERS)
                or _predicate_mentions_value(when, "tags", _PRIVATE_SENSITIVE_MARKERS)
            ):
                msg = f"Article II violation in {rid!r}: cannot allow exporting private PII/department items to public"
                errors.append(msg)
                constitutional_findings.append({"article": "II", "rule_id": rid, "severity": "error", "message": msg})
            if _predicate_mentions_value(when, "has_verifier_pass", {"false"}) or _predicate_mentions_value(when, "has_evidence_citation", {"false"}):
                msg = f"Article III violation in {rid!r}: cannot allow unverified/uncited promotion"
                errors.append(msg)
                constitutional_findings.append({"article": "III", "rule_id": rid, "severity": "error", "message": msg})

        # Article I Fair-Competition Clause check
        if verdict in ("deny", "hold_for_human") and isinstance(when, dict):
            if _predicate_mentions_value(when, "action", {"defensive_security_audit", "fair_competition", "honest_benchmarking", "benchmark"}):
                fair_competition_ok = False
                msg = (
                    f"Article I Fair-Competition Clause warning in {rid!r}: policy restricts "
                    "defensive security auditing or legal fair competition"
                )
                warnings.append(msg)
                constitutional_findings.append({"article": "I", "rule_id": rid, "severity": "warning", "message": msg})

    for _wsig, pairs in pred_sigs.items():
        verdicts_here = {v for _, v in pairs}
        if len(verdicts_here) > 1:
            ids_here = [rid for rid, _ in pairs]
            conflicts.append({"rule_ids": ids_here, "verdicts": sorted(verdicts_here)})
            warnings.append(
                f"Shadowing conflict across rules {', '.join(ids_here)} ({', '.join(sorted(verdicts_here))}); "
                "most-restrictive verdict wins monotonically."
            )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "constitutional_findings": constitutional_findings,
        "fair_competition_ok": fair_competition_ok,
        "rule_count": len(rules),
        "conflicts": conflicts,
    }


def simulate_policy(
    policy_dict: dict[str, Any],
    scenarios: list[dict[str, Any]],
    *,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Pure dry-run simulation of ``policy_dict`` over ``scenarios`` (zero disk writes)."""
    lint_res = lint_policy(policy_dict)
    rules = [r for r in (policy_dict.get("rules") or []) if isinstance(r, dict)]
    mode = str(policy_dict.get("enforcement_mode") or "enforced").strip().lower()
    shadow_mode = mode == "shadow"

    results: list[dict[str, Any]] = []
    counts: dict[str, int] = {v: 0 for v in cns_v19_gates.VALID_MANDATE_VERDICTS}
    mismatches: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenarios or []):
        ctx = dict(sc) if isinstance(sc, dict) else {}
        sc_id = str(ctx.get("id") or ctx.get("name") or f"scenario-{idx+1}")
        expected = ctx.get("expected_verdict")

        action = str(ctx.get("action") or "").strip()
        ctx_paths = _collect_context_paths(ctx)
        mutating = bool(ctx.get("mutating", True)) and action.lower() not in ("read", "inspect", "lint", "simulate", "defensive_security_audit")
        is_const_path = bool(mutating) and any(
            is_constitutional_immutable_path(p, repo_root=repo_root) for p in ctx_paths
        )
        layer0_clear = (not is_constitutional_human_only_wall(action)) and (not is_const_path)

        combined = "allow"
        matched: list[str] = []
        for r in rules:
            if isinstance(r.get("when"), dict) and evaluate_predicate(r["when"], ctx):
                v = str(r.get("verdict") or "hold_for_human")
                combined = cns_v19_gates.combine_verdicts(combined, v)
                matched.append(str(r.get("id") or ""))

        gate = cns_v19_gates.evaluate_mandate_enforcement_gate(
            combined,
            layer0_clear,
            lint_res["ok"],
            shadow_mode,
            bool(ctx.get("cosign_present", False)),
            bool(ctx.get("human_approved", False)),
        )
        counts[combined] = counts.get(combined, 0) + 1
        row = {
            "id": sc_id,
            "verdict": combined,
            "gate_decision": gate,
            "constitutional_wall": not layer0_clear,
            "matched_rule_ids": matched,
        }
        if expected is not None and str(expected) != combined:
            row["expected_verdict"] = str(expected)
            mismatches.append(row)
        results.append(row)

    return {
        "ok": lint_res["ok"] and not mismatches,
        "lint": lint_res,
        "scenario_count": len(results),
        "verdict_counts": counts,
        "results": results,
        "mismatches": mismatches,
    }


def _normalize_actor_tier(raw: str) -> str:
    clean = str(raw or "").strip().upper()
    if clean in _ACTOR_TIER_TO_GATE:
        return _ACTOR_TIER_TO_GATE[clean]
    if str(raw or "").strip().lower() == "human":
        return "human"
    return "L0_frozen"


def _normalize_target_layer(raw: str) -> str:
    clean = str(raw or "").strip().upper()
    return _TARGET_LAYER_TO_GATE.get(clean, "L0_immutable_constitution_goal")


_LAYER_PROTECTION_RANK: dict[str, int] = {
    "L1_code_and_tests": 1,
    "L2_policy_proposal": 2,
    "L3_spec_and_backlog": 3,
    "L4_live_policy": 4,
    "L0_immutable_constitution_goal": 5,
}


def check_change_against_envelope(
    repo_root: Path | str,
    *,
    paths: list[str] | tuple[str, ...],
    actor_tier: str = "L1",
    target_layer: str = "L2",
    is_widening: bool = False,
    is_self_promotion: bool = False,
    toctou_signed: bool = False,
    is_shadow: bool = False,
    authorized_non_code_paths: list[str] | tuple[str, ...] | set[str] | None = None,
) -> dict[str, Any]:
    """Check proposed file changes against the ``L0..L4`` Self-Improvement Envelope & Lean 4 gate."""
    root = _resolve_primary_root(repo_root)
    norm_actor = _normalize_actor_tier(actor_tier)
    req_layer = _normalize_target_layer(target_layer)

    # Clamp non-human actor_tier against configured repo tier ceiling
    if norm_actor != "human":
        try:
            gov = load_effective_governance(root)
            repo_tier = _normalize_actor_tier(str(gov.get("self_improvement_tier") or "L1"))
            tier_num = {"L0_frozen": 0, "L1_code": 1, "L2_propose": 2, "L3_spec": 3}
            if tier_num.get(norm_actor, 0) > tier_num.get(repo_tier, 1):
                norm_actor = repo_tier
        except Exception:
            pass

    auth_set = {
        _normalize_rel_path(str(ap))
        for ap in (authorized_non_code_paths or ())
        if _normalize_rel_path(str(ap))
    }
    authorized_applied: list[str] = []
    path_classifications: dict[str, str] = {}
    strictest_layer = req_layer
    for p in paths or ():
        norm_p = _normalize_rel_path(str(p))
        tier_code = classify_artifact_path(str(p), repo_root=root)
        path_classifications[str(p)] = tier_code
        if (
            tier_code == "L3"
            and norm_p in auth_set
            and is_persona_non_code_deliverable_path(norm_p, repo_root=root)
        ):
            mapped_layer = "L1_code_and_tests"
            if norm_p not in authorized_applied:
                authorized_applied.append(norm_p)
        else:
            mapped_layer = _TIER_SHORT_TO_AMENDMENT_LAYER.get(tier_code, "L0_immutable_constitution_goal")
        if _LAYER_PROTECTION_RANK[mapped_layer] > _LAYER_PROTECTION_RANK[strictest_layer]:
            strictest_layer = mapped_layer
        # Any constitutional immutable path non-L4 cannot be mutated by agents
        if norm_actor != "human" and is_constitutional_immutable_path(str(p), repo_root=root) and tier_code != "L4":
            strictest_layer = "L0_immutable_constitution_goal"

    gate_decision = cns_v19_gates.evaluate_policy_amendment_gate(
        norm_actor,
        strictest_layer,
        bool(is_widening),
        bool(is_self_promotion),
        bool(toctou_signed),
        bool(is_shadow),
    )
    allowed = gate_decision in ("allow_bounded_mutation", "allow_proposal_only", "allow_live_policy_activation")
    return {
        "ok": allowed,
        "allowed": allowed,
        "gate_decision": gate_decision,
        "actor_tier": norm_actor,
        "requested_target_layer": req_layer,
        "effective_target_layer": strictest_layer,
        "path_classifications": path_classifications,
        "authorized_non_code_paths": authorized_applied,
    }


def list_policy_proposals(repo_root: Path | str) -> list[dict[str, Any]]:
    """List pending and decided policy amendment proposals from ``0o600 .eos-local/policy_proposals.json``."""
    root = _resolve_primary_root(repo_root)
    doc = _load_private_json_doc(root, _POLICY_PROPOSALS_REL, {"schema_version": 1, "proposals": []})
    raw = doc.get("proposals") if isinstance(doc, dict) else []
    return [copy.deepcopy(p) for p in raw if isinstance(p, dict)] if isinstance(raw, list) else []


def _detect_proposal_widening(
    root: Path,
    eff_gov: dict[str, Any],
    patch_payload: Any,
    caller_widening: bool,
) -> bool:
    """Compute server-side policy widening over ``eos/mandates.yaml`` OR-ed with ``caller_widening``."""
    detected = False
    if isinstance(patch_payload, dict):
        existing_file = _resolve_mandates_yaml_file(root)
        prev_existing = _load_yaml_mapping_strict(existing_file) if existing_file is not None else None
        base_for_merge = (
            copy.deepcopy(prev_existing)
            if prev_existing is not None
            else {
                "schema_version": 1,
                "enforcement_mode": str(eff_gov.get("enforcement_mode") or "shadow") if eff_gov.get("configured") else "shadow",
                "self_improvement_tier": str(eff_gov.get("self_improvement_tier") or "L1"),
                "dials": dict(DEFAULT_DIALS),
                "rules": [],
            }
        )
        merged_candidate = _merge_policy_patch(base_for_merge, patch_payload)
        detected, _ = _detect_policy_widening(base_for_merge, merged_candidate)
        if prev_existing is not None and isinstance(patch_payload.get("rules"), list):
            prev_by_id = {
                str(r.get("id")): str(r.get("verdict") or "")
                for r in (prev_existing.get("rules") or [])
                if isinstance(r, dict) and r.get("id")
            }
            for nr in patch_payload["rules"]:
                if isinstance(nr, dict) and nr.get("id"):
                    old_v = prev_by_id.get(str(nr["id"]))
                    new_v = str(nr.get("verdict") or "")
                    if old_v and new_v and cns_v19_gates._VERDICT_RANK.get(new_v, 0) < cns_v19_gates._VERDICT_RANK.get(old_v, 5):
                        detected = True
        if str(patch_payload.get("verdict") or "").strip().lower() == "allow":
            detected = True
    return bool(caller_widening) or bool(detected)


def propose_amendment(
    repo_root: Path | str,
    *,
    title: str,
    target_layer: str,
    patch_payload: Any,
    rationale: str,
    proposer: str,
    actor_tier: str = "L2",
    is_widening: bool = False,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Create a pending policy amendment proposal with canonical ``proposal_sha256`` (NEVER auto-activates!)."""
    root = _resolve_primary_root(repo_root)
    norm_actor = _normalize_actor_tier(actor_tier)
    norm_layer = _normalize_target_layer(target_layer)

    eff_gov = load_effective_governance(root)
    if eff_gov.get("fail_closed"):
        raise MandateError("Policy proposal blocked: governance is in fail-closed state")

    # Clamp non-human actor_tier against configured repo self_improvement_tier ceiling (or L0 freeze)
    if norm_actor != "human" and (
        eff_gov.get("configured")
        or str(eff_gov.get("self_improvement_tier") or "").strip().upper() == "L0"
    ):
        repo_tier = _normalize_actor_tier(str(eff_gov.get("self_improvement_tier") or "L1"))
        tier_num = {"L0_frozen": 0, "L1_code": 1, "L2_propose": 2, "L3_spec": 3}
        if tier_num.get(norm_actor, 0) > tier_num.get(repo_tier, 1):
            norm_actor = repo_tier

    eff_widening = _detect_proposal_widening(root, eff_gov, patch_payload, bool(is_widening))

    gate_dec = cns_v19_gates.evaluate_policy_amendment_gate(
        norm_actor,
        norm_layer,
        eff_widening,
        False,
        False,
        False,
    )
    if gate_dec.startswith("deny_"):
        raise MandateError(f"Policy proposal blocked by L0..L4 envelope ({gate_dec})")

    constitution_review: dict[str, Any] = {"ok": True, "errors": [], "warnings": [], "fair_competition_ok": True}
    if isinstance(patch_payload, dict):
        constitution_review = lint_policy(patch_payload, repo_root=root)
        if not constitution_review["ok"]:
            raise MandateError(f"Proposed policy failed lint/constitution review: {'; '.join(constitution_review['errors'])}")

    now = time.time() if now_ts is None else float(now_ts)
    with mandate_lock(root):
        epoch = int(_read_mandate_state_unlocked(root)["mandate_epoch"])
        doc = _load_private_json_doc(root, _POLICY_PROPOSALS_REL, {"schema_version": 1, "proposals": []})
        if not isinstance(doc, dict) or not isinstance(doc.get("proposals"), list):
            doc = {"schema_version": 1, "proposals": []}
        proposals = doc["proposals"]
        prop_id = f"PROP-{len(proposals) + 1:04d}"
        prop_sha = cns_v19_gates.canonical_policy_proposal_hash(
            prop_id,
            norm_layer,
            patch_payload,
            actor_tier=norm_actor,
            mandate_epoch=epoch,
            is_widening=eff_widening,
        )
        # Reject re-proposing an already rejected & locked identical payload
        payload_digest = _canonical_sha256(patch_payload)
        for existing in proposals:
            if (
                isinstance(existing, dict)
                and existing.get("status") == "rejected_locked"
                and existing.get("payload_sha256") == payload_digest
            ):
                raise MandateError(f"Proposal payload matches rejected & locked proposal {existing.get('id')}")

        entry = {
            "id": prop_id,
            "title": str(title or prop_id),
            "target_layer": norm_layer,
            "actor_tier": norm_actor,
            "proposer": str(proposer or "agent"),
            "rationale": str(rationale or ""),
            "is_widening": eff_widening,
            "effect_badge": "loosens" if eff_widening else "tightens",
            "mandate_epoch": epoch,
            "patch_payload": copy.deepcopy(patch_payload),
            "payload_sha256": payload_digest,
            "proposal_sha256": prop_sha,
            "constitution_review": constitution_review,
            "status": "pending",
            "created_at_epoch": now,
            "created_at_utc": _utc_iso(now),
            "locked_by_human": False,
        }
        proposals.append(entry)
        _write_private_json_doc(root, _POLICY_PROPOSALS_REL, doc)

    append_flight_recorder(
        root,
        event_type="policy_proposal_created",
        summary=f"Created pending policy proposal {prop_id} ({entry['title']}); never auto-activated",
        actor=proposer,
        mandate_epoch=epoch,
        metadata={"proposal_id": prop_id, "proposal_sha256": prop_sha, "is_widening": eff_widening},
    )
    return {"ok": True, "proposal": copy.deepcopy(entry), "proposal_sha256": prop_sha}


def decide_policy_proposal(
    repo_root: Path | str,
    proposal_id: str,
    *,
    action: str,
    actor: str = "human",
    expected_sha256: str,
    ttl_seconds: int = 3600,
) -> dict[str, Any]:
    """Human-only TOCTOU adjudication of a policy proposal: ``trial_shadow``, ``approve_ttl``, ``approve_live``, ``reject_lock``."""
    if str(actor or "").strip().lower() not in ("human", "owner"):
        raise MandateError("Only a human owner may decide a policy proposal")
    clean_action = str(action or "").strip()
    if clean_action not in ("trial_shadow", "approve_ttl", "approve_live", "reject_lock"):
        raise MandateError(f"Invalid proposal action {action!r}")

    root = _resolve_primary_root(repo_root)
    prop_id = str(proposal_id or "").strip()

    def _find_and_validate_target(doc_obj: Any) -> dict[str, Any]:
        proposals = doc_obj.get("proposals") if isinstance(doc_obj, dict) else []
        found: dict[str, Any] | None = None
        for item in proposals or []:
            if isinstance(item, dict) and item.get("id") == prop_id:
                found = item
                break
        if found is None:
            raise MandateError(f"Unknown policy proposal {prop_id!r}")
        if str(found.get("proposal_sha256") or "") != str(expected_sha256 or ""):
            raise MandateConflictError(
                f"TOCTOU proposal_sha256 mismatch for {prop_id}: expected {expected_sha256!r}, got {found.get('proposal_sha256')!r}"
            )
        if found.get("status") == "rejected_locked":
            raise MandateError(f"Proposal {prop_id} is already rejected and locked")
        return found

    with mandate_lock(root):
        doc = _load_private_json_doc(root, _POLICY_PROPOSALS_REL, {"schema_version": 1, "proposals": []})
        target = _find_and_validate_target(doc)
        patch_payload = copy.deepcopy(target.get("patch_payload"))
        is_widening = bool(target.get("is_widening", False))
        target_title = target.get("title")

        if clean_action == "trial_shadow":
            target["status"] = "shadow_trial"
            target["decided_by"] = str(actor)
            target["decided_at_utc"] = _utc_iso()
            _write_private_json_doc(root, _POLICY_PROPOSALS_REL, doc)
            committed_target = copy.deepcopy(target)
        elif clean_action == "reject_lock":
            target["status"] = "rejected_locked"
            target["locked_by_human"] = True
            target["decided_by"] = str(actor)
            target["decided_at_utc"] = _utc_iso()
            _write_private_json_doc(root, _POLICY_PROPOSALS_REL, doc)
            committed_target = copy.deepcopy(target)
        else:
            # Validate approve_ttl / approve_live BEFORE writing any status change to disk!
            if clean_action == "approve_ttl" and is_widening:
                raise MandateError("Cannot approve a widening proposal via narrowing TTL override")
            if clean_action == "approve_live" and not isinstance(patch_payload, dict):
                raise MandateError("approve_live requires a policy dict patch_payload")

    # Execute downstream action outside lock (zero nested locks) BEFORE persisting approved_* status
    extra: dict[str, Any] = {}
    if clean_action == "approve_ttl":
        eff_gov = load_effective_governance(root)
        if _detect_proposal_widening(root, eff_gov, patch_payload, is_widening):
            raise MandateError("Cannot approve a widening proposal via narrowing TTL override")
        verdict = "hold_for_human"
        scope: dict[str, Any] = {}
        if isinstance(patch_payload, dict):
            if patch_payload.get("verdict") in cns_v19_gates.VALID_MANDATE_VERDICTS:
                verdict = str(patch_payload["verdict"])
            if isinstance(patch_payload.get("scope"), dict):
                scope = dict(patch_payload["scope"])
            elif isinstance(patch_payload.get("rules"), list) and patch_payload["rules"]:
                r0 = patch_payload["rules"][0]
                if isinstance(r0, dict):
                    if r0.get("verdict") in cns_v19_gates.VALID_MANDATE_VERDICTS:
                        verdict = str(r0["verdict"])
                    if isinstance(r0.get("when"), dict):
                        scope = {"when": r0["when"]}
        extra["override"] = apply_mandate_override(
            root,
            verdict=verdict,
            scope=scope,
            ttl_seconds=ttl_seconds,
            reason=f"Proposal {prop_id}: {target_title}",
            actor=actor,
        )
    elif clean_action == "approve_live":
        assert isinstance(patch_payload, dict)
        existing_file = _resolve_mandates_yaml_file(root)
        base_pol = _load_yaml_mapping_strict(existing_file) if existing_file is not None else {"schema_version": 1, "enforcement_mode": "enforced", "rules": []}
        merged_pol = _merge_policy_patch(base_pol, patch_payload)
        extra["activation"] = activate_policy(
            root,
            merged_pol,
            actor=actor,
            toctou_signed=True,
            reason=f"Approved proposal {prop_id}",
            is_widening=is_widening,
        )

    if clean_action in ("approve_ttl", "approve_live"):
        with mandate_lock(root):
            doc = _load_private_json_doc(root, _POLICY_PROPOSALS_REL, {"schema_version": 1, "proposals": []})
            target = _find_and_validate_target(doc)
            target["status"] = "approved_ttl" if clean_action == "approve_ttl" else "approved_live"
            target["decided_by"] = str(actor)
            target["decided_at_utc"] = _utc_iso()
            _write_private_json_doc(root, _POLICY_PROPOSALS_REL, doc)
            committed_target = copy.deepcopy(target)

    append_flight_recorder(
        root,
        event_type=f"policy_proposal_{clean_action}",
        summary=f"Proposal {prop_id} adjudicated ({clean_action}) by {actor}",
        actor=actor,
        metadata={"proposal_id": prop_id, "action": clean_action},
    )
    return {"ok": True, "proposal_id": prop_id, "action": clean_action, "proposal": committed_target, **extra}


def evaluate_dispute_stage(
    repo_root: Path | str,
    *,
    stage: int,
    actor: str,
    actor_type: str = "agent",
    decision_id: str = "",
    card: dict[str, Any] | None = None,
    cosign_actor: str | None = None,
    is_blocking_decision: bool = True,
) -> dict[str, Any]:
    """Evaluate whether ``actor`` may adjudicate a dispute at Stage 1..4 under governance + cooloff."""
    root = _resolve_primary_root(repo_root)
    gov = load_effective_governance(root)
    de = gov["dispute_escalation"]
    is_human = str(actor_type or "").strip().lower() in ("human", "owner")
    clean_actor = str(actor or "").strip()
    st = int(stage)

    author = ""
    if decision_id:
        dec = get_decision(root, decision_id)
        if dec:
            author = str(dec.get("owner_agent") or "").strip()
    elif isinstance(card, dict):
        author = str(card.get("agent") or card.get("owner") or "").strip()

    is_self = bool(author and clean_actor and author.lower() == clean_actor.lower() and not is_human)
    is_stage4_wall = (st >= 4) or (is_blocking_decision and bool(de.get("stage_4_human_required_for_blocking_decisions", True)) and st >= 4)

    gate = cns_v19_gates.evaluate_decision_block_gate(
        False,
        False,
        False,
        is_self,
        False,
        is_stage4_wall,
        is_human,
    )
    if gate != "allow_proceed":
        return {"ok": False, "allowed": False, "stage": st, "gate_decision": gate, "reason": f"Blocked by {gate}"}

    if gov.get("cooloff_active") and not is_human:
        return {
            "ok": False,
            "allowed": False,
            "stage": st,
            "gate_decision": "deny_stage4_human_only",
            "reason": "Consecutive-rollback cooloff demoted arbiter/cosign to human-only",
        }

    if st == 1 and not de.get("stage_1_auto", True) and not is_human:
        return {"ok": False, "allowed": False, "stage": st, "gate_decision": "deny_stage4_human_only", "reason": "Stage 1 auto disabled"}
    if st == 2 and not de.get("stage_2_arbiter", True) and not is_human:
        return {"ok": False, "allowed": False, "stage": st, "gate_decision": "deny_stage4_human_only", "reason": "Stage 2 arbiter disabled"}
    if st == 3 and not is_human:
        if not de.get("stage_3_cosign", True):
            return {"ok": False, "allowed": False, "stage": st, "gate_decision": "deny_stage4_human_only", "reason": "Stage 3 co-sign disabled"}
        clean_cosign = str(cosign_actor or "").strip()
        if not clean_cosign or clean_cosign.lower() == clean_actor.lower() or (author and clean_cosign.lower() == author.lower()):
            return {"ok": False, "allowed": False, "stage": st, "gate_decision": "deny_self_resolution_forbidden", "reason": "Stage 3 requires independent cosign_actor"}

    return {
        "ok": True,
        "allowed": True,
        "stage": st,
        "gate_decision": gate,
        "arbiter_cascade_limit": int(de.get("arbiter_cascade_limit", 1)),
        "max_waves_after_arbiter": int(de.get("max_waves_after_arbiter", 1)),
    }


def build_dispute_evidence_pack(
    repo_root: Path | str,
    decision_id: str,
    *,
    card: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble a Constitutional Articles I-V grounded Dispute Evidence Pack for ``decision_id``."""
    root = _resolve_primary_root(repo_root)
    gov = load_effective_governance(root)
    const = gov["constitution"]
    dec = get_decision(root, decision_id)
    ctx = dict(context or {})
    if dec:
        ctx.setdefault("epic", dec.get("epic"))
        ctx.setdefault("department", dec.get("domain"))
    if isinstance(card, dict):
        ctx.setdefault("card_id", card.get("id"))
        ctx.setdefault("tags", card.get("tags") or [])

    policy_eval = _evaluate_against_gov(gov, ctx) if ctx else {"verdict": "allow", "matched_rules": []}
    rollback_preview = plan_decision_rollback(root, decision_id, cards_by_id={card["id"]: card} if isinstance(card, dict) and card.get("id") else None)

    articles_by_id = {str(a.get("id")): a for a in (const.get("articles") or []) if isinstance(a, dict)}
    citations: list[dict[str, Any]] = []
    # Always ground in Article IV (Human Agency & Reversibility) + relevant Articles
    for art_key, relevance in (
        ("article_4", "Human agency, DEC-* blocking, and causal reversibility"),
        ("article_3", "Epistemic humility and evidence-backed verification"),
        ("article_2", "Privacy, PII isolation, and fair treatment"),
        ("article_1", "Beneficial impact, non-harm, and Legal & Ethical Fair-Competition Clause"),
        ("article_5", "Safety-bounded self-improvement and acceptance immutability"),
    ):
        art = articles_by_id.get(art_key)
        if art:
            citations.append(
                {
                    "id": art_key,
                    "roman": art.get("roman"),
                    "title": art.get("title"),
                    "relevance": relevance,
                    "summary": art.get("summary"),
                }
            )

    return {
        "ok": True,
        "decision_id": decision_id,
        "decision": dec,
        "mandate_epoch": gov["mandate_epoch"],
        "policy_evaluation": policy_eval,
        "rollback_preview": rollback_preview,
        "constitution_sha256": const.get("default_sha256"),
        "fair_competition_clause": bool(const.get("fair_competition_clause", True)),
        "article_citations": citations,
    }


def decide_and_save_as_rule(
    repo_root: Path | str,
    decision_id: str,
    *,
    resolution: str,
    rule_spec: dict[str, Any] | None = None,
    actor: str = "human",
    actor_type: str = "human",
    activate_live: bool = False,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    """Resolve ``decision_id`` and optionally save a reusable rule (live for human with TOCTOU, else proposal)."""
    root = _resolve_primary_root(repo_root)
    res_out = resolve_decision(
        root,
        decision_id,
        resolution=resolution,
        actor=actor,
        actor_type=actor_type,
    )
    rule_result: dict[str, Any] | None = None
    if rule_spec is not None:
        wrapped = {"schema_version": 1, "enforcement_mode": "enforced", "rules": [rule_spec]}
        lint_res = lint_policy(wrapped, repo_root=root)
        if not lint_res["ok"]:
            raise MandateError(f"Saved rule failed lint: {'; '.join(lint_res['errors'])}")
        is_human = str(actor_type or "").strip().lower() in ("human", "owner")
        if activate_live and is_human:
            existing_file = _resolve_mandates_yaml_file(root)
            base_pol = _load_yaml_mapping_strict(existing_file) if existing_file is not None else {"schema_version": 1, "enforcement_mode": "enforced", "rules": []}
            merged_rules = [r for r in (base_pol.get("rules") or []) if isinstance(r, dict) and r.get("id") != rule_spec.get("id")]
            merged_rules.append(rule_spec)
            base_pol["rules"] = merged_rules
            rule_result = activate_policy(
                root,
                base_pol,
                actor=actor,
                toctou_signed=True,
                expected_sha256=expected_sha256,
                reason=f"Decide & Save as Rule ({decision_id})",
            )
        else:
            rule_result = propose_amendment(
                root,
                title=f"Rule from {decision_id}",
                target_layer="L2_policy_proposal",
                patch_payload=wrapped,
                rationale=f"Derived from resolution of {decision_id}: {resolution}",
                proposer=actor,
                actor_tier="human" if is_human else "L2_propose",
                is_widening=False,
            )
    return {
        "ok": True,
        "decision": res_out["decision"],
        "rule_result": rule_result,
    }


__all__ = [
    "ALLOWED_PREDICATE_FIELDS",
    "ALLOWED_PREDICATE_OPERATORS",
    "CONSTITUTIONAL_HUMAN_ONLY_WALLS",
    "CONSTITUTIONAL_IMMUTABLE_PATHS",
    "UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS",
    "constitutional_immutable_paths_for_repo",
    "is_eos_source_repo",
    "DEFAULT_DIALS",
    "DEFAULT_DISPUTE_ESCALATION",
    "DecisionRateLimitError",
    "FORBIDDEN_EXECUTABLE_KEYS",
    "MAX_POLICY_SNAPSHOTS",
    "MAX_PREDICATE_DEPTH",
    "MAX_RULES_PER_POLICY",
    "MAX_RULE_CLAUSES",
    "MandateConflictError",
    "MandateError",
    "PERSONA_AUTHORIZED_NON_CODE_DELIVERABLE_PATHS",
    "TIER_LOCKED_PATHS",
    "activate_policy",
    "append_flight_recorder",
    "apply_mandate_override",
    "build_dispute_evidence_pack",
    "bump_mandate_epoch",
    "check_change_against_envelope",
    "check_shadow_promotion_coverage",
    "classify_artifact_path",
    "clear_expired_overrides",
    "clear_governance_cache",
    "decide_and_save_as_rule",
    "decide_policy_proposal",
    "decision_ledger_lock",
    "evaluate_dispute_stage",
    "evaluate_policy",
    "evaluate_policy_shadow_readonly",
    "evaluate_predicate",
    "freeze_autopilot",
    "get_canary_state",
    "get_cooloff_state",
    "get_decision",
    "get_freeze_state",
    "get_mandate_epoch",
    "is_autopilot_frozen",
    "is_canary_active",
    "is_constitutional_human_only_wall",
    "is_constitutional_immutable_path",
    "is_governance_configured",
    "is_persona_non_code_deliverable_path",
    "lint_policy",
    "list_decisions",
    "list_policy_proposals",
    "list_policy_snapshots",
    "load_effective_governance",
    "lock_rolled_back_decision",
    "mandate_lock",
    "plan_decision_rollback",
    "propose_amendment",
    "read_flight_recorder",
    "record_cooloff_event",
    "record_decision_lineage",
    "register_decision",
    "reset_cooloff",
    "resolve_blocking_decisions",
    "resolve_decision",
    "restore_policy_epoch",
    "simulate_policy",
    "unfreeze_autopilot",
    "unlock_canary",
]
