"""Declarative single-file ``cns_factory.yaml`` compiler and 64-state policy gate (EOS v1.8.0).

Pure Python 3.9+ stdlib + PyYAML (``yaml.safe_load`` / ``yaml.safe_dump`` only — NEVER
``yaml.load``) + sibling EOS safety modules (``_atomic``, ``cns_config``, ``cns_privacy``,
``cns_security``, ``cns_autopilot_kernel``, ``cns_reflex``).

Zero-drift architecture (``D-20261209-05``):
  - Runtime EOS modules NEVER read ``cns_factory.yaml``.
  - ``cns_factory.yaml`` compiles strictly into/from ``eos/cns_repo_config.yaml`` via:
      1. ``export_factory_yaml(repo_root, *, output_path=None)``
      2. ``plan_factory_apply(repo_root, *, factory_path=None, master_policy=None)``
      3. ``apply_factory_yaml(repo_root, *, factory_path=None, dry_run=False, master_policy=None)``
  - All applies pass through the 64-state Lean-exportable pure gate
    ``evaluate_factory_apply_gate(...)`` enforcing schema validity, monotonic
    subordination to ``~/.eos/master_policy.yaml``, immutable ``HUMAN_ONLY_CAPABILITIES``,
    ``DEFAULT_PROTECTED_PATHS``, zero executable reflex/shell keys, and zero
    embedded secrets, plus ``O_NOFOLLOW`` / ancestor symlink rejection and atomic
    temp + ``os.replace`` writes.
"""

from __future__ import annotations

import copy
import difflib
import math
import os
import re
import stat
from pathlib import Path
from typing import Any, Mapping

import yaml

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_autopilot_kernel
    import cns_config
    import cns_privacy
    import cns_reflex
    import cns_secret_patterns
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import (
        cns_autopilot_kernel,
        cns_config,
        cns_privacy,
        cns_reflex,
        cns_secret_patterns,
        cns_security,
    )


# ---------------------------------------------------------------------------
# Constants & Exceptions
# ---------------------------------------------------------------------------

FACTORY_SCHEMA_VERSION = 1

FACTORY_APPLY_GATE_DECISIONS: tuple[str, ...] = (
    "allow_factory_apply",
    "deny_invalid_schema",
    "deny_exceeds_master_policy",
    "deny_weakens_human_only",
    "deny_weakens_protected_paths",
    "deny_forbidden_exec_keys",
    "deny_embedded_secrets",
)

LIFECYCLE_PACK_NAMES: tuple[str, ...] = (
    "eval_gate",
    "expand_contract",
    "sre_ops",
    "hygiene_sweep",
    "verified_release",
    "rigorous_design",
    "hotpath_speedup",
)

LIFECYCLE_PACK_PRESETS: dict[str, dict[str, Any]] = {
    "eval_gate": {
        "description": "Frozen golden eval regression gate, strict PR proof scope, and fresh evidence checks.",
        "gates": {
            "eval_gate": {
                "enabled": True,
                "require_eval_regression_gate": True,
                "require_verify_receipt": True,
            },
        },
        "pr_proof": {
            "require_head_match": True,
            "strict_scope": True,
        },
        "skeptic": {
            "require_test_run_record": True,
            "require_fresh_evidence": True,
        },
        "recommended_templates": ["eval-regression-gate"],
        "recommended_blueprints": ["eval-driven-feature"],
    },
    "expand_contract": {
        "description": "Zero-downtime expand-contract migrations with schema path guards and tested rollback.",
        "gates": {
            "expand_contract": {
                "enabled": True,
                "require_migration_safety": True,
                "require_tested_rollback": True,
            },
        },
        "protected_paths": [
            "migrations/**",
            "**/migrations/**",
            "alembic/**",
            "prisma/migrations/**",
        ],
        "recommended_templates": ["migration-safety"],
        "recommended_blueprints": ["expand-contract-migration"],
    },
    "sre_ops": {
        "description": "Read-only multi-plane SRE ops health rounds and quarantined INC/BUG intake triage.",
        "gates": {
            "sre_ops": {
                "enabled": True,
                "quarantine_incidents": True,
                "readonly_health_checks": True,
            },
        },
        "inbox": {
            "enabled": True,
            "quarantine": True,
            "auto_dispatch": False,
        },
        "recommended_templates": ["sre-ops-round"],
        "recommended_blueprints": ["incident-postmortem-loop"],
    },
    "hygiene_sweep": {
        "description": "Periodic CVE, dead-code, stale-evidence, and living-docs freshness sweeps.",
        "gates": {
            "hygiene_sweep": {
                "enabled": True,
                "require_clean_docs": True,
                "require_fresh_evidence": True,
            },
        },
        "skeptic": {
            "require_fresh_evidence": True,
        },
        "recommended_templates": ["hygiene-and-docs-sweep"],
        "recommended_blueprints": ["hygiene-and-docs-sweep"],
    },
    "verified_release": {
        "description": "High-assurance consumer Release Playbook with HEAD-pinned Formal QA and cross-model sign-off.",
        "gates": {
            "verified_release": {
                "enabled": True,
                "require_clean_tree": True,
                "require_head_pinned_receipts": True,
                "require_cross_model_verifier": True,
            },
        },
        "release_playbook": {
            "profile": "high_assurance",
            "require_clean_tree": True,
            "require_head_pinned_receipts": True,
            "formal_qa": {
                "enabled": True,
                "tier": "high_assurance",
                "require_cross_model_verifier": True,
            },
        },
        "pr_proof": {
            "require_head_match": True,
            "require_cross_model": True,
            "strict_scope": True,
        },
        "skeptic": {
            "require_different_model_family": True,
            "require_fresh_evidence": True,
        },
        "recommended_templates": ["release-formal-qa"],
        "recommended_blueprints": ["verified-release"],
    },
    "rigorous_design": {
        "description": "Anti-bloat triage, multi-persona cold design critics (/cns-design), and visual QA.",
        "gates": {
            "rigorous_design": {
                "enabled": True,
                "require_design_brief": True,
                "require_multi_critic": True,
                "anti_bloat_loc_threshold": 30,
            },
        },
        "personas": {
            "designer": {"role": "critic", "can_edit_code": False},
            "critic": {"role": "critic", "can_edit_code": False},
        },
        "recommended_templates": [
            "design-brief",
            "design-multi-critic",
            "design-visual-review",
            "design-precedent-audit",
            "design-direction-portfolio",
            "design-pattern-spine",
        ],
        "recommended_blueprints": ["rigorous-design-loop", "design-direction-sprint", "system-redesign-audit"],
    },
    "hotpath_speedup": {
        "description": "Profile-guided Tier 0/1/2 optimization with baseline capture and owner-gated JIT/Rust eval.",
        "gates": {
            "hotpath_speedup": {
                "enabled": True,
                "require_baseline_profile": True,
                "require_perf_ratchet": True,
                "require_owner_approval_for_jit": True,
            },
        },
        "recommended_templates": ["perf-hotpath-audit", "perf-rust-jit-eval", "security-audit-sweep"],
        "recommended_blueprints": ["profile-guided-speedup"],
    },
}

VALID_RELEASE_PROFILES: tuple[str, ...] = ("minimal", "standard", "high_assurance")
_RELEASE_PROFILE_RANK: dict[str, int] = {
    "minimal": 0,
    "standard": 1,
    "high_assurance": 2,
}
_AUTHORITY_RANK: dict[str, int] = {
    "escalate_and_wait": 0,
    "decide_and_notify": 1,
    "auto_decide": 2,
}

FACTORY_FORBIDDEN_EXEC_KEYS: frozenset[str] = frozenset(cns_reflex.FORBIDDEN_RULE_KEYS) | frozenset({
    "shell_command",
    "exec_command",
    "run_command",
    "hook_command",
    "pull_command_argv",
    "bash",
    "sh",
    "zsh",
    "powershell",
    "pwsh",
})

_HUMAN_ONLY_BYPASS_BOOL_KEYS: frozenset[str] = frozenset({
    "disable_layer1_bookends",
    "bypass_verify",
    "skip_verify",
    "allow_human_only",
    "allow_git_push",
    "allow_force_push",
    "allow_delete_branch",
    "allow_edit_master_policy",
    "allow_modify_protected_paths",
    "allow_modify_holdout_paths",
    "allow_unsandboxed",
    "skip_cross_model",
})

_ROOT_HUMAN_ESCAPE_ACTIONS: frozenset[str] = frozenset(cns_autopilot_kernel.HUMAN_ONLY_CAPABILITIES) | frozenset({
    "force_push",
    "git_push",
    "push_to_main",
    "delete_branch",
    "delete_remote_branch",
    "delete_files",
    "edit_master_policy",
    "modify_master_policy",
    "bypass_verify",
    "modify_protected_paths",
    "modify_holdout_paths",
    "disable_layer1_bookends",
    "paid_api_spend",
    "production_deploy",
    "public_release",
    "external_publish",
})

_ALLOWED_FACTORY_TOP_KEYS: frozenset[str] = frozenset({
    "schema_version",
    "repo_id",
    "approval_authority",
    "epic_id",
    "push_policy",
    "worktree",
    "security",
    "validate",
    "render",
    "brief",
    "tool_path",
    "modules",
    "streams",
    "board",
    "site",
    "team",
    "orchestrator",
    "skeptic",
    "pr_proof",
    "reflex",
    "budget_pacing",
    "reclaim",
    "updates",
    "holdout",
    "strict_path_locks",
    "coordination",
    "custom_plugins",
    "stages",
    "gates",
    "protected_paths",
    "personas",
    "release_playbook",
    "inbox",
    "autopilot",
    "autopilot_v2",
    "governance",
    "mandates",
    "community",
    "cross_repo",
    "skill_policy",
    "skill_roots",
    "email_cos",
    "mcp_http",
    "lifecycle_packs",
})

_STAGE_TOKEN_RE = re.compile(r"^(?:[A-Z]|[A-Z][A-Z0-9]{1,7})$")
_ENV_VAR_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
_ENV_REF_VALUE_RE = re.compile(r"^(?:\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|\[REDACTED_SECRET\])$")

_SECRET_TOKEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("OpenAI/Anthropic-style key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("GitHub personal access token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")),
    ("AWS access key ID", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("JWT token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("Private key PEM header", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |ENCRYPTED )?PRIVATE KEY-----")),
    ("Bearer token literal", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}")),
    ("Provider API token", re.compile(r"\b(?:SG\.[A-Za-z0-9_-]{16,}|hf_[A-Za-z0-9]{16,}|xai-[A-Za-z0-9_-]{16,}|gsk_[A-Za-z0-9]{16,})\b")),
    ("URL with embedded credentials", re.compile(r"https?://[^/\s:@]+:[^/\s@]+@")),
)

_SECRET_KEY_EXACT: frozenset[str] = frozenset({
    "password",
    "passwd",
    "pwd",
    "secret",
    "secret_key",
    "api_key",
    "apikey",
    "access_key",
    "auth_token",
    "access_token",
    "refresh_token",
    "client_secret",
    "private_key",
    "hmac_secret",
    "webhook_secret",
    "signing_key",
    "token",
    "bearer_token",
    "webhook_url",
})

_SECRET_KEY_SUFFIXES: tuple[str, ...] = (
    "_secret",
    "_password",
    "_passwd",
    "_api_key",
    "_apikey",
    "_access_key",
    "_private_key",
    "_auth_token",
    "_access_token",
    "_refresh_token",
    "_signing_key",
    "_bearer_token",
    "_webhook_url",
)

_DANGEROUS_COMMAND_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:curl|wget)\b[^|\n]{0,240}\|\s*(?:sudo\s+)?(?:(?:ba|z|da|k)?sh|python[23]?)\b", re.IGNORECASE),
    re.compile(r"\bsudo\b", re.IGNORECASE),
    re.compile(r"\brm\s+-(?:[a-zA-Z]*r[a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*r)\s+(?:/(?:\*|\s|$)|~(?:/|\s|$)|\$HOME(?:/|\s|$))"),
    re.compile(r"(?:/dev/tcp/|\bnc\b[^\n]{0,120}\s-e\s)", re.IGNORECASE),
)

_DEFAULT_PROTECTED_PATHS_LOWER: frozenset[str] = frozenset(
    p.strip().replace("\\", "/").lower() for p in cns_security.DEFAULT_PROTECTED_PATHS
)

_DEFAULT_RELEASE_PLAYBOOK: dict[str, Any] = {
    "profile": "standard",
    "require_clean_tree": True,
    "require_head_pinned_receipts": True,
    "formal_qa": {
        "enabled": False,
        "tier": "standard",
        "require_cross_model_verifier": False,
        "commands": [],
    },
    "visual_qa": {
        "enabled": False,
    },
    "i18n_sync": {
        "enabled": False,
    },
    "publish_channels": [],
}

_DEFAULT_INBOX_CONFIG: dict[str, Any] = {
    "enabled": True,
    "quarantine": True,
    "auto_dispatch": False,
    "auto_route_allowlisted_intel": False,
}


class FactoryError(RuntimeError):
    """Base error for EOS declarative factory compiler operations."""


class FactorySymlinkError(PermissionError, FactoryError):
    """Raised when a symlink or path-traversal component is encountered."""


class FactoryValidationError(ValueError, FactoryError):
    """Raised when ``cns_factory.yaml`` paths or inputs fail safety validation."""


# ---------------------------------------------------------------------------
# 1. Pure 64-State Finite Gate (Lean 4 `decide` Ready)
# ---------------------------------------------------------------------------


def evaluate_factory_apply_gate(
    schema_valid: bool,
    within_master_policy: bool,
    preserves_human_only: bool,
    preserves_protected_paths: bool,
    no_forbidden_exec_keys: bool,
    no_embedded_secrets: bool,
) -> str:
    """Pure 64-state finite gate governing compilation of ``cns_factory.yaml``.

    All 6 inputs MUST be strict ``bool`` values. Returns ``"allow_factory_apply"``
    iff ALL 6 booleans are ``True``; otherwise returns the exact fail-closed denial
    string in deterministic precedence order.
    """
    for name, val in (
        ("schema_valid", schema_valid),
        ("within_master_policy", within_master_policy),
        ("preserves_human_only", preserves_human_only),
        ("preserves_protected_paths", preserves_protected_paths),
        ("no_forbidden_exec_keys", no_forbidden_exec_keys),
        ("no_embedded_secrets", no_embedded_secrets),
    ):
        if not isinstance(val, bool):
            raise TypeError(f"{name} must be a bool, got {type(val).__name__}")

    if not schema_valid:
        return "deny_invalid_schema"
    if not within_master_policy:
        return "deny_exceeds_master_policy"
    if not preserves_human_only:
        return "deny_weakens_human_only"
    if not preserves_protected_paths:
        return "deny_weakens_protected_paths"
    if not no_forbidden_exec_keys:
        return "deny_forbidden_exec_keys"
    if not no_embedded_secrets:
        return "deny_embedded_secrets"
    return "allow_factory_apply"


# ---------------------------------------------------------------------------
# 2. Symlink-Free & O_NOFOLLOW Path Helpers
# ---------------------------------------------------------------------------


def _validate_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if "\x00" in str(raw):
        raise FactoryValidationError("repo_root contains NUL byte")
    if os.path.islink(str(raw)) or raw.is_symlink():
        raise FactorySymlinkError(f"Refusing symlinked repo_root: {raw}")
    if not raw.exists():
        raise FileNotFoundError(f"Repository root does not exist: {raw}")
    if not raw.is_dir():
        raise FactoryValidationError(f"Repository root is not a directory: {raw}")
    return raw.resolve()


def _validate_path_no_symlinks(path: Path, *, root: Path | None = None, label: str) -> Path:
    """Verify ``path`` and all existing ancestor components contain zero symlinks."""
    raw = Path(path).expanduser()
    if "\x00" in str(raw):
        raise FactoryValidationError(f"{label} contains NUL byte")
    if ".." in raw.parts:
        raise FactorySymlinkError(f"Refusing '..' path traversal in {label}: {raw}")

    if root is not None:
        abs_cand = raw if raw.is_absolute() else (root / raw)
        try:
            rel = abs_cand.relative_to(root)
        except ValueError:
            rel = None
        if rel is not None:
            try:
                cns_privacy._validate_no_symlink_components(root, rel, label=label)
            except cns_privacy.PrivacyPolicyError as exc:
                raise FactorySymlinkError(str(exc)) from exc
            return (root / rel)

    # Generic ancestor check for explicit external paths (e.g., output_path or factory_path)
    abs_path = Path(os.path.abspath(str(raw)))
    cur = Path(abs_path.anchor) if abs_path.anchor else Path(".")
    for part in abs_path.parts:
        if part == abs_path.anchor:
            continue
        cur = cur / part
        if os.path.islink(str(cur)) or cur.is_symlink():
            raise FactorySymlinkError(f"Refusing symlinked path component in {label}: {cur}")
    return abs_path


def _read_text_nofollow(path: Path, *, root: Path | None = None, label: str) -> str:
    """Read a regular file safely using ``O_NOFOLLOW`` and zero-symlink ancestor checks."""
    safe_path = _validate_path_no_symlinks(path, root=root, label=label)
    if not safe_path.exists():
        raise FileNotFoundError(f"{label} does not exist: {safe_path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(safe_path), flags)
    except OSError as exc:
        if os.path.islink(str(safe_path)) or safe_path.is_symlink():
            raise FactorySymlinkError(f"Refusing symlinked {label}: {safe_path}") from exc
        raise FactorySymlinkError(f"Failed to safely open {label} at {safe_path}: {exc}") from exc
    owned_fd = True
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise FactoryValidationError(f"{label} is not a regular file: {safe_path}")
        owned_fd = False
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            return fh.read()
    except Exception:
        if owned_fd:
            try:
                os.close(fd)
            except OSError:
                pass
        raise


def _resolve_repo_config_target(root: Path, *, for_write: bool = False) -> Path:
    cns_dir = root / "cns"
    eos_dir = root / "eos"
    if (
        (eos_dir / "cns_repo_config.yaml").exists()
        or (eos_dir / "eos_repo_config.yaml").exists()
        or (eos_dir.exists() and not cns_dir.exists() and not os.path.islink(str(cns_dir)))
    ):
        rt_dir = eos_dir
        rt_label = "eos"
    else:
        rt_dir = cns_dir
        rt_label = "cns"
    cns_cfg = rt_dir / "cns_repo_config.yaml"
    if not cns_cfg.exists() and (rt_dir / "eos_repo_config.yaml").exists():
        cns_cfg = rt_dir / "eos_repo_config.yaml"
    fw_cfg = root / "framework" / "cns_repo_config.yaml"

    if cns_cfg.exists() or os.path.islink(str(cns_cfg)) or rt_dir.exists() or os.path.islink(str(rt_dir)):
        return _validate_path_no_symlinks(cns_cfg, root=root, label=f"{rt_label}/{cns_cfg.name}")
    if (fw_cfg.exists() or os.path.islink(str(fw_cfg))) and not for_write:
        return _validate_path_no_symlinks(fw_cfg, root=root, label="framework/cns_repo_config.yaml")
    if (fw_cfg.exists() or os.path.islink(str(fw_cfg))) and for_write and (root / "framework" / "epic.py").is_file():
        return _validate_path_no_symlinks(cns_cfg, root=root, label=f"{rt_label}/{cns_cfg.name}")
    return _validate_path_no_symlinks(cns_cfg, root=root, label=f"{rt_label}/{cns_cfg.name}")


def _resolve_factory_path(root: Path, factory_path: Path | str | None) -> Path:
    if factory_path is not None:
        raw = Path(factory_path).expanduser()
        cand = raw if raw.is_absolute() else (root / raw)
        return _validate_path_no_symlinks(cand, root=root, label="cns_factory.yaml")
    top = root / "cns_factory.yaml"
    if top.exists() or os.path.islink(str(top)):
        return _validate_path_no_symlinks(top, root=root, label="cns_factory.yaml")
    for cand in (
        root / "cns" / "cns_factory.yaml",
        root / "eos" / "cns_factory.yaml",
    ):
        if cand.exists() or os.path.islink(str(cand)):
            return _validate_path_no_symlinks(cand, root=root, label=cand.relative_to(root).as_posix())
    return _validate_path_no_symlinks(top, root=root, label="cns_factory.yaml")


def _raw_master_policy_path() -> Path:
    override = (
        os.environ.get(cns_config.MASTER_POLICY_ENV_VAR, "").strip()
        or os.environ.get("EOS_MASTER_POLICY_PATH", "").strip()
    )
    if override:
        return Path(override).expanduser()
    global_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    if global_home:
        return Path(global_home).expanduser() / "master_policy.yaml"
    cand_new = Path.home() / ".cns" / "master_policy.yaml"
    if cand_new.exists() or cand_new.is_symlink():
        return cand_new
    cand_old = Path.home() / ".eos" / "master_policy.yaml"
    if cand_old.exists() or cand_old.is_symlink():
        return cand_old
    return cand_new


def _resolve_master_policy_safe(master_policy: Mapping[str, Any] | None) -> dict[str, Any]:
    if master_policy is not None:
        return copy.deepcopy(dict(master_policy))
    raw_mp = _raw_master_policy_path()
    global_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    check_dirs = [raw_mp.parent]
    if global_home:
        check_dirs.append(Path(global_home).expanduser())
    else:
        check_dirs.extend([Path.home() / ".cns", Path.home() / ".eos"])
    for cand in check_dirs:
        if os.path.islink(str(cand)) or cand.is_symlink():
            raise FactorySymlinkError(f"Refusing symlinked Master Policy directory at {cand}")
    if os.path.islink(str(raw_mp)) or raw_mp.is_symlink():
        raise FactorySymlinkError(f"Refusing symlinked Master Policy at {raw_mp}")
    if not raw_mp.exists():
        return {}
    raw_text = _read_text_nofollow(raw_mp, label="master_policy.yaml")
    if not raw_text.strip():
        return {}
    loaded = yaml.safe_load(raw_text)
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise FactoryValidationError(f"Master Policy {raw_mp} must be a YAML mapping")
    nested = loaded.get("orchestrator")
    if isinstance(nested, dict) and len(loaded) == 1:
        return dict(nested)
    merged = dict(loaded)
    if isinstance(nested, dict):
        for k, v in nested.items():
            merged.setdefault(k, v)
    return merged


# ---------------------------------------------------------------------------
# 3. Normalization, Pack Expansion & Security Scanners
# ---------------------------------------------------------------------------


def _norm_glob(pat: str) -> str:
    return str(pat or "").strip().replace("\\", "/")


def _dedup_str_list(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        s = str(item or "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _normalize_release_profile(raw: Any) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip().lower().replace("-", "_")
    return s if s in VALID_RELEASE_PROFILES else None


def _normalize_release_playbook(raw: Any) -> dict[str, Any]:
    out = copy.deepcopy(_DEFAULT_RELEASE_PLAYBOOK)
    if not isinstance(raw, Mapping):
        return out
    prof = _normalize_release_profile(raw.get("profile"))
    if prof:
        out["profile"] = prof
    for bk in ("require_clean_tree", "require_head_pinned_receipts"):
        if bk in raw and isinstance(raw[bk], bool):
            out[bk] = raw[bk]
    fq = raw.get("formal_qa")
    if isinstance(fq, Mapping):
        if "enabled" in fq and isinstance(fq["enabled"], bool):
            out["formal_qa"]["enabled"] = fq["enabled"]
        if "tier" in fq and fq["tier"] is not None:
            tier_norm = str(fq["tier"]).strip().lower().replace("-", "_")
            if tier_norm:
                out["formal_qa"]["tier"] = tier_norm
        if "require_cross_model_verifier" in fq and isinstance(fq["require_cross_model_verifier"], bool):
            out["formal_qa"]["require_cross_model_verifier"] = fq["require_cross_model_verifier"]
        if "commands" in fq and isinstance(fq["commands"], list):
            out["formal_qa"]["commands"] = [str(c).strip() for c in fq["commands"] if isinstance(c, str) and c.strip()]
    for sub_k in ("visual_qa", "i18n_sync"):
        sub = raw.get(sub_k)
        if isinstance(sub, Mapping) and "enabled" in sub and isinstance(sub["enabled"], bool):
            out[sub_k]["enabled"] = sub["enabled"]
    if "publish_channels" in raw and isinstance(raw["publish_channels"], list):
        out["publish_channels"] = _dedup_str_list([str(c) for c in raw["publish_channels"] if isinstance(c, str)])
    return out


def _normalize_inbox_config(raw: Any) -> dict[str, Any]:
    out = copy.deepcopy(_DEFAULT_INBOX_CONFIG)
    if not isinstance(raw, Mapping):
        return out
    for k, v in raw.items():
        ks = str(k)
        if ks == "auto_dispatch":
            out["auto_dispatch"] = False
        elif ks == "quarantine":
            out["quarantine"] = True
        else:
            out[ks] = copy.deepcopy(v)
    return out


def _normalize_autopilot_block(raw: Any) -> dict[str, Any]:
    ap = dict(raw) if isinstance(raw, Mapping) else {}
    allow_raw = ap.get("allow_capabilities")
    if allow_raw is None:
        allow_raw = ap.get("allow")
    if allow_raw is None:
        allow_raw = ap.get("allowed_capabilities")
    deny_raw = ap.get("deny_capabilities")
    if deny_raw is None:
        deny_raw = ap.get("deny")
    if deny_raw is None:
        deny_raw = ap.get("denied_capabilities")

    allow_list = _dedup_str_list([str(x).strip().lower() for x in (allow_raw or []) if isinstance(x, str)])
    deny_list = sorted(
        set(str(x).strip().lower() for x in (deny_raw or []) if isinstance(x, str) and str(x).strip())
        | set(cns_autopilot_kernel.HUMAN_ONLY_CAPABILITIES)
    )
    out: dict[str, Any] = {
        "enabled": bool(ap["enabled"]) if isinstance(ap.get("enabled"), bool) else False,
        "profile": str(ap.get("profile") or cns_config.DEFAULT_AUTOPILOT_PROFILE).strip()
        or cns_config.DEFAULT_AUTOPILOT_PROFILE,
        "max_workers": int(ap["max_workers"])
        if isinstance(ap.get("max_workers"), int) and not isinstance(ap.get("max_workers"), bool) and ap["max_workers"] >= 1
        else cns_config.DEFAULT_AUTOPILOT_MAX_WORKERS,
        "require_worktree_isolation": bool(ap["require_worktree_isolation"])
        if isinstance(ap.get("require_worktree_isolation"), bool)
        else True,
        "allow_spi_plugins": bool(ap["allow_spi_plugins"])
        if isinstance(ap.get("allow_spi_plugins"), bool)
        else True,
        "allow_capabilities": allow_list,
        "deny_capabilities": deny_list,
    }
    if "daily_cap_usd" in ap and ap["daily_cap_usd"] is not None:
        out["daily_cap_usd"] = float(ap["daily_cap_usd"])
    return out


def _normalize_stages(raw: Any) -> dict[str, Any]:
    core_default = list(cns_config.CORE_STAGES)
    if "INB" not in core_default:
        core_default.append("INB")
    if raw is None:
        return {"core": core_default, "custom": []}
    if isinstance(raw, list):
        tokens = _dedup_str_list([str(x).strip().upper() for x in raw if isinstance(x, str)])
        core_set = set(core_default)
        core = [s for s in core_default if s in tokens] or core_default
        custom = [s for s in tokens if s not in core_set]
        return {"core": core, "custom": custom}
    if isinstance(raw, Mapping):
        core_raw = raw.get("core")
        custom_raw = raw.get("custom") if "custom" in raw else raw.get("extra")
        core = (
            _dedup_str_list([str(x).strip().upper() for x in core_raw if isinstance(x, str)])
            if isinstance(core_raw, list)
            else core_default
        )
        custom = (
            _dedup_str_list([str(x).strip().upper() for x in custom_raw if isinstance(x, str)])
            if isinstance(custom_raw, list)
            else []
        )
        return {"core": core, "custom": custom}
    return {"core": core_default, "custom": []}


def _merge_pack_dict(base: dict[str, Any], pack_overlay: Mapping[str, Any]) -> dict[str, Any]:
    """Merge pack preset defaults monotonically into ``base`` without weakening user strictness."""
    out = copy.deepcopy(base)
    for key, val in pack_overlay.items():
        if isinstance(val, Mapping) and isinstance(out.get(key), Mapping):
            out[key] = _merge_pack_dict(dict(out[key]), val)
        elif key not in out or out[key] is None:
            out[key] = copy.deepcopy(val)
        elif isinstance(val, bool) and isinstance(out[key], bool):
            # Stricter pack booleans tighten via OR for require_*/enabled/quarantine,
            # and via AND (False wins) for auto_dispatch / allow_unlinked_prs / can_edit_code.
            if key in ("auto_dispatch", "allow_unlinked_prs", "can_edit_code"):
                out[key] = bool(out[key] and val)
            elif key.startswith("require_") or key in ("enabled", "quarantine", "strict_scope", "quarantine_incidents", "readonly_health_checks"):
                out[key] = bool(out[key] or val)
        elif key == "profile" and str(val) in _RELEASE_PROFILE_RANK and str(out[key]) in _RELEASE_PROFILE_RANK:
            if _RELEASE_PROFILE_RANK[str(val)] > _RELEASE_PROFILE_RANK[str(out[key])]:
                out[key] = val
    return out


def _expand_lifecycle_packs(
    pack_names: list[str],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Expand ordered ``lifecycle_packs:`` slugs into structured config overlays."""
    merged: dict[str, Any] = {
        "gates": {},
        "protected_paths": [],
        "personas": {},
        "release_playbook": {},
        "inbox": {},
        "pr_proof": {},
        "skeptic": {},
        "recommended_templates": [],
        "recommended_blueprints": [],
    }
    per_pack: dict[str, dict[str, Any]] = {}
    for slug in pack_names:
        preset = LIFECYCLE_PACK_PRESETS[slug]
        per_pack[slug] = copy.deepcopy(preset)
        if isinstance(preset.get("gates"), Mapping):
            merged["gates"] = _merge_pack_dict(merged["gates"], preset["gates"])
        if isinstance(preset.get("protected_paths"), list):
            merged["protected_paths"] = _dedup_str_list(merged["protected_paths"] + list(preset["protected_paths"]))
        if isinstance(preset.get("personas"), Mapping):
            merged["personas"] = _merge_pack_dict(merged["personas"], preset["personas"])
        if isinstance(preset.get("release_playbook"), Mapping):
            merged["release_playbook"] = _merge_pack_dict(merged["release_playbook"], preset["release_playbook"])
        if isinstance(preset.get("inbox"), Mapping):
            merged["inbox"] = _merge_pack_dict(merged["inbox"], preset["inbox"])
        if isinstance(preset.get("pr_proof"), Mapping):
            merged["pr_proof"] = _merge_pack_dict(merged["pr_proof"], preset["pr_proof"])
        if isinstance(preset.get("skeptic"), Mapping):
            merged["skeptic"] = _merge_pack_dict(merged["skeptic"], preset["skeptic"])
        merged["recommended_templates"] = _dedup_str_list(
            merged["recommended_templates"] + list(preset.get("recommended_templates") or [])
        )
        merged["recommended_blueprints"] = _dedup_str_list(
            merged["recommended_blueprints"] + list(preset.get("recommended_blueprints") or [])
        )
    return merged, per_pack


# ---------------------------------------------------------------------------
# 4. Six-Axis Security & Schema Validators
# ---------------------------------------------------------------------------


def _validate_factory_schema(raw_cfg: Any) -> tuple[bool, list[str], list[str]]:
    """Validate ``cns_factory.yaml`` structure, types, and lifecycle pack slugs."""
    errors: list[str] = []
    if not isinstance(raw_cfg, dict):
        return False, ["cns_factory.yaml must be a YAML mapping"], []

    if raw_cfg.get("schema_version") != FACTORY_SCHEMA_VERSION or isinstance(raw_cfg.get("schema_version"), bool):
        errors.append(f"schema_version must be integer {FACTORY_SCHEMA_VERSION}")

    unknown_top = sorted(str(k) for k in raw_cfg if str(k) not in _ALLOWED_FACTORY_TOP_KEYS)
    if unknown_top:
        errors.append(f"Unknown top-level key(s) in cns_factory.yaml: {', '.join(unknown_top)}")

    for sk in ("repo_id", "approval_authority", "push_policy", "tool_path"):
        if sk in raw_cfg and raw_cfg[sk] is not None:
            if not isinstance(raw_cfg[sk], str) or not raw_cfg[sk].strip() or "\x00" in raw_cfg[sk]:
                errors.append(f"{sk} must be a non-empty string without NUL bytes")

    if "modules" in raw_cfg and raw_cfg["modules"] is not None:
        mods = raw_cfg["modules"]
        if not isinstance(mods, list) or not all(isinstance(m, str) and m.strip() for m in mods):
            errors.append("modules must be a list of known module names")
        else:
            bad_mods = [m for m in mods if m.strip() not in cns_config.KNOWN_MODULES]
            if bad_mods:
                errors.append(f"Unknown module(s) in modules: {', '.join(bad_mods)}")

    packs: list[str] = []
    if "lifecycle_packs" in raw_cfg and raw_cfg["lifecycle_packs"] is not None:
        raw_packs = raw_cfg["lifecycle_packs"]
        if not isinstance(raw_packs, list) or not all(isinstance(p, str) and p.strip() for p in raw_packs):
            errors.append("lifecycle_packs must be a list of preset slug strings")
        else:
            for item in raw_packs:
                slug = item.strip()
                if slug not in LIFECYCLE_PACK_PRESETS:
                    errors.append(
                        f"Unknown lifecycle_packs preset {slug!r} "
                        f"(expected one of {', '.join(LIFECYCLE_PACK_NAMES)})"
                    )
                elif slug not in packs:
                    packs.append(slug)

    if "stages" in raw_cfg and raw_cfg["stages"] is not None:
        st = raw_cfg["stages"]
        if isinstance(st, list):
            for idx, tok in enumerate(st):
                if not isinstance(tok, str) or not _STAGE_TOKEN_RE.fullmatch(tok.strip().upper()):
                    errors.append(f"stages[{idx}] must be a valid uppercase stage token")
        elif isinstance(st, dict):
            for sub_k in st:
                if sub_k not in ("core", "custom", "extra"):
                    errors.append(f"stages has unknown key {sub_k!r}")
                elif st[sub_k] is not None:
                    if not isinstance(st[sub_k], list) or not all(
                        isinstance(t, str) and _STAGE_TOKEN_RE.fullmatch(t.strip().upper()) for t in st[sub_k]
                    ):
                        errors.append(f"stages.{sub_k} must be a list of valid stage tokens")
        else:
            errors.append("stages must be a mapping or list of stage tokens")

    if "gates" in raw_cfg and raw_cfg["gates"] is not None:
        if not isinstance(raw_cfg["gates"], dict):
            errors.append("gates must be a mapping")

    if "protected_paths" in raw_cfg:
        pp = raw_cfg["protected_paths"]
        if not isinstance(pp, list) or not all(isinstance(x, str) and x.strip() and "\x00" not in x for x in pp):
            errors.append("protected_paths must be a list of non-empty glob strings")
        else:
            for pat in pp:
                norm_p = _norm_glob(pat)
                if norm_p.startswith("/") or ".." in Path(norm_p).parts:
                    errors.append(f"protected_paths entry {pat!r} must be repo-relative without '..'")

    if "personas" in raw_cfg and raw_cfg["personas"] is not None:
        pers = raw_cfg["personas"]
        if not isinstance(pers, dict):
            errors.append("personas must be a mapping")
        else:
            for pname, pspec in pers.items():
                if not isinstance(pname, str) or not pname.strip():
                    errors.append("personas keys must be non-empty strings")
                    continue
                if not isinstance(pspec, dict):
                    errors.append(f"personas.{pname} must be a mapping")
                    continue
                if "role" in pspec and pspec["role"] is not None and (not isinstance(pspec["role"], str) or not pspec["role"].strip()):
                    errors.append(f"personas.{pname}.role must be a non-empty string")
                if "can_edit_code" in pspec and pspec["can_edit_code"] is not None and not isinstance(pspec["can_edit_code"], bool):
                    errors.append(f"personas.{pname}.can_edit_code must be a boolean")

    if "release_playbook" in raw_cfg and raw_cfg["release_playbook"] is not None:
        rp = raw_cfg["release_playbook"]
        if not isinstance(rp, dict):
            errors.append("release_playbook must be a mapping")
        else:
            if "profile" in rp and rp["profile"] is not None:
                if not isinstance(rp["profile"], str) or _normalize_release_profile(rp["profile"]) is None:
                    errors.append("release_playbook.profile must be minimal, standard, or high_assurance")
            for bk in ("require_clean_tree", "require_head_pinned_receipts"):
                if bk in rp and rp[bk] is not None and not isinstance(rp[bk], bool):
                    errors.append(f"release_playbook.{bk} must be a boolean")
            if "formal_qa" in rp and rp["formal_qa"] is not None:
                fq = rp["formal_qa"]
                if not isinstance(fq, dict):
                    errors.append("release_playbook.formal_qa must be a mapping")
                else:
                    for bk in ("enabled", "require_cross_model_verifier"):
                        if bk in fq and fq[bk] is not None and not isinstance(fq[bk], bool):
                            errors.append(f"release_playbook.formal_qa.{bk} must be a boolean")
                    if "tier" in fq and fq["tier"] is not None and not isinstance(fq["tier"], str):
                        errors.append("release_playbook.formal_qa.tier must be a string")
                    if "commands" in fq and fq["commands"] is not None:
                        cmds = fq["commands"]
                        if not isinstance(cmds, list) or not all(isinstance(c, str) and c.strip() for c in cmds):
                            errors.append("release_playbook.formal_qa.commands must be a list of non-empty strings")
            for sub_k in ("visual_qa", "i18n_sync"):
                if sub_k in rp and rp[sub_k] is not None:
                    sub = rp[sub_k]
                    if not isinstance(sub, dict):
                        errors.append(f"release_playbook.{sub_k} must be a mapping")
                    elif "enabled" in sub and sub["enabled"] is not None and not isinstance(sub["enabled"], bool):
                        errors.append(f"release_playbook.{sub_k}.enabled must be a boolean")
            if "publish_channels" in rp and rp["publish_channels"] is not None:
                pc = rp["publish_channels"]
                if not isinstance(pc, list) or not all(isinstance(c, str) and c.strip() for c in pc):
                    errors.append("release_playbook.publish_channels must be a list of non-empty strings")

    if "inbox" in raw_cfg and raw_cfg["inbox"] is not None:
        inb = raw_cfg["inbox"]
        if not isinstance(inb, dict):
            errors.append("inbox must be a mapping")
        else:
            for bk in ("enabled", "quarantine", "auto_dispatch", "auto_route_allowlisted_intel"):
                if bk in inb and inb[bk] is not None and not isinstance(inb[bk], bool):
                    errors.append(f"inbox.{bk} must be a boolean")
            if inb.get("auto_dispatch") is True:
                errors.append("inbox.auto_dispatch cannot be true (triage_inbox is permanently quarantined)")
            if inb.get("quarantine") is False:
                errors.append("inbox.quarantine cannot be false")
            for pk in ("stream_path", "path"):
                if pk in inb and inb[pk] is not None:
                    sp = inb[pk]
                    if not isinstance(sp, str) or not sp.strip() or "\x00" in sp or sp.strip().startswith("/") or sp.strip().startswith("~") or ".." in Path(sp.strip()).parts:
                        errors.append(f"inbox.{pk} must be a safe repo-relative path")
            for ik in ("rate_limit_per_hour", "max_body_bytes"):
                if ik in inb and inb[ik] is not None:
                    iv = inb[ik]
                    if isinstance(iv, bool) or not isinstance(iv, int) or iv < 1:
                        errors.append(f"inbox.{ik} must be a positive integer")

    # Delegate standard EOS section validators
    for fn in (
        cns_config.validate_worktree_config,
        cns_config.validate_security_config,
        cns_config.validate_orchestrator_config,
        cns_config.validate_skeptic_config,
        cns_config.validate_pr_proof_config,
        cns_config.validate_autopilot_config,
        cns_config.validate_autopilot_v2_config,
        cns_config.validate_governance_config,
        cns_config.validate_cross_repo_config,
        cns_config.validate_community_config,
        cns_config.validate_reflex_config,
        cns_config.validate_budget_pacing_config,
        cns_config.validate_team_config,
    ):
        errors.extend(fn(raw_cfg))

    if "mandates" in raw_cfg and raw_cfg["mandates"] is not None:
        mnd = raw_cfg["mandates"]
        if not isinstance(mnd, dict):
            errors.append("mandates must be a mapping")
        else:
            if mnd.get("constitution_immutable") is False:
                errors.append("mandates.constitution_immutable cannot be false")
            if "rules" in mnd and mnd["rules"] is not None:
                mrules = mnd["rules"]
                if not isinstance(mrules, list) or not all(isinstance(r, dict) for r in mrules):
                    errors.append("mandates.rules must be a list of mappings")
            if "protected_paths" in mnd and mnd["protected_paths"] is not None:
                mpp = mnd["protected_paths"]
                if not isinstance(mpp, list) or not all(isinstance(x, str) and x.strip() and "\x00" not in x for x in mpp):
                    errors.append("mandates.protected_paths must be a list of non-empty glob strings")
                else:
                    for pat in mpp:
                        norm_p = _norm_glob(pat)
                        if norm_p.startswith("/") or ".." in Path(norm_p).parts:
                            errors.append(f"mandates.protected_paths entry {pat!r} must be repo-relative without '..'")

    # Also validate autopilot.allow / autopilot.deny aliases if used
    ap = raw_cfg.get("autopilot")
    if isinstance(ap, dict):
        for lk in ("allow", "deny", "allow_capabilities", "allowed_capabilities", "deny_capabilities", "denied_capabilities"):
            if lk in ap and ap[lk] is not None:
                lv = ap[lk]
                if not isinstance(lv, list) or not all(isinstance(x, str) and x.strip() for x in lv):
                    errors.append(f"autopilot.{lk} must be a list of non-empty strings")

    return len(errors) == 0, errors, packs


def _extract_allow_deny_from_mapping(mp_map: Mapping[str, Any]) -> tuple[set[str], set[str], bool]:
    """Return ``(deny_set, allow_set, has_explicit_allow)`` from capability policy keys."""
    deny_set: set[str] = set()
    for dk in ("deny", "denied_capabilities", "deny_capabilities"):
        val = mp_map.get(dk)
        if isinstance(val, (list, tuple, set, frozenset)):
            for item in val:
                if isinstance(item, str) and item.strip():
                    deny_set.add(item.strip().lower())
    has_allow = False
    allow_set: set[str] = set()
    for ak in ("allow", "allow_capabilities", "allowed_capabilities"):
        val = mp_map.get(ak)
        if isinstance(val, (list, tuple, set, frozenset)):
            cur = {str(item).strip().lower() for item in val if isinstance(item, str) and item.strip()}
            if not has_allow:
                allow_set = cur
                has_allow = True
            else:
                allow_set &= cur
    return deny_set, allow_set, has_allow


def _check_within_master_policy(raw_cfg: Mapping[str, Any], master_policy: Mapping[str, Any]) -> list[str]:
    """Return violation reasons if ``raw_cfg`` requests capabilities/ceilings exceeding ``master_policy``."""
    if not master_policy:
        return []
    violations: list[str] = []
    mp = dict(master_policy)
    mp_ap = mp.get("autopilot") if isinstance(mp.get("autopilot"), Mapping) else {}
    mp_sources = [dict(s) for s in (mp_ap, mp) if isinstance(s, Mapping) and s]

    raw_ap = raw_cfg.get("autopilot") if isinstance(raw_cfg.get("autopilot"), Mapping) else {}
    raw_mods = raw_cfg.get("modules") if isinstance(raw_cfg.get("modules"), list) else []
    ap_requested_enabled = (
        raw_ap.get("enabled") is True
        or ("autopilot" in [str(m).strip() for m in raw_mods] and raw_ap.get("enabled") is not False)
    )

    # 1. Autopilot enabled, workers, worktree isolation, SPI plugins, daily cap, allow/deny
    for src in mp_sources:
        if src.get("enabled") is False and ap_requested_enabled:
            violations.append("autopilot.enabled=true exceeds master_policy autopilot.enabled=false")
        if "max_workers" in src and src["max_workers"] is not None and "max_workers" in raw_ap and raw_ap["max_workers"] is not None:
            try:
                mp_mw = int(src["max_workers"])
                req_mw = int(raw_ap["max_workers"])
                if not isinstance(raw_ap["max_workers"], bool) and req_mw > mp_mw:
                    violations.append(f"autopilot.max_workers={req_mw} exceeds master_policy max_workers={mp_mw}")
            except (TypeError, ValueError):
                pass
        if src.get("require_worktree_isolation") is True:
            if raw_ap.get("require_worktree_isolation") is False:
                violations.append("autopilot.require_worktree_isolation=false violates master_policy")
            wt = raw_cfg.get("worktree")
            if isinstance(wt, Mapping) and wt.get("enabled") is False:
                violations.append("worktree.enabled=false violates master_policy require_worktree_isolation=true")
        if src.get("allow_spi_plugins") is False and raw_ap.get("allow_spi_plugins") is True:
            violations.append("autopilot.allow_spi_plugins=true violates master_policy allow_spi_plugins=false")

    # Daily cap comparison across autopilot & budget_pacing
    mp_caps: list[float] = []
    mp_bp = mp.get("budget_pacing") if isinstance(mp.get("budget_pacing"), Mapping) else {}
    mp_ap_bp = mp_ap.get("budget_pacing") if isinstance(mp_ap.get("budget_pacing"), Mapping) else {}
    for src in (mp_bp, mp_ap_bp, mp_ap, mp):
        if isinstance(src, Mapping):
            for ck in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
                val = src.get(ck)
                if not isinstance(val, bool) and isinstance(val, (int, float)) and math.isfinite(float(val)) and float(val) > 0:
                    mp_caps.append(float(val))
    if mp_caps:
        mp_cap_min = min(mp_caps)
        raw_bp = raw_cfg.get("budget_pacing") if isinstance(raw_cfg.get("budget_pacing"), Mapping) else {}
        for label, src in (("autopilot", raw_ap), ("budget_pacing", raw_bp)):
            for ck in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
                val = src.get(ck)
                if not isinstance(val, bool) and isinstance(val, (int, float)) and math.isfinite(float(val)) and float(val) > mp_cap_min:
                    violations.append(f"{label}.{ck}={float(val)} exceeds master_policy cap {mp_cap_min}")

    # Budget percentages
    for mp_b in (mp_bp, mp_ap_bp):
        if isinstance(mp_b, Mapping):
            raw_bp = raw_cfg.get("budget_pacing") if isinstance(raw_cfg.get("budget_pacing"), Mapping) else {}
            for pk in ("amber_pct", "orange_pct", "red_pct"):
                if pk in mp_b and mp_b[pk] is not None and pk in raw_bp and raw_bp[pk] is not None:
                    try:
                        if float(raw_bp[pk]) > float(mp_b[pk]):
                            violations.append(f"budget_pacing.{pk}={raw_bp[pk]} exceeds master_policy {mp_b[pk]}")
                    except (TypeError, ValueError):
                        pass

    # Capability allow/deny lists
    mp_deny_all: set[str] = set()
    mp_allow_has = False
    mp_allow_all: set[str] = set()
    for src in mp_sources:
        d, a, ha = _extract_allow_deny_from_mapping(src)
        mp_deny_all |= d
        if ha:
            if not mp_allow_has:
                mp_allow_all = set(a)
                mp_allow_has = True
            else:
                mp_allow_all &= a

    _req_d, req_allow, req_has_allow = _extract_allow_deny_from_mapping(raw_ap)
    if req_has_allow:
        denied_reqs = sorted(req_allow & mp_deny_all)
        if denied_reqs:
            violations.append(f"autopilot allowlist requests master_policy denied capability: {', '.join(denied_reqs)}")
        if mp_allow_has:
            extra_reqs = sorted(req_allow - mp_allow_all)
            if extra_reqs:
                violations.append(f"autopilot allowlist exceeds master_policy allowlist: {', '.join(extra_reqs)}")

    # 2. Reflex ceilings
    raw_rx = raw_cfg.get("reflex") if isinstance(raw_cfg.get("reflex"), Mapping) else {}
    for mp_rx in (mp.get("reflex"), mp_ap.get("reflex")):
        if not isinstance(mp_rx, Mapping):
            continue
        for k in ("max_reflex_hops", "slot_cap", "stale_claim_seconds"):
            if k in mp_rx and mp_rx[k] is not None and k in raw_rx and raw_rx[k] is not None:
                if not isinstance(raw_rx[k], bool) and isinstance(raw_rx[k], int) and isinstance(mp_rx[k], int) and raw_rx[k] > mp_rx[k]:
                    violations.append(f"reflex.{k}={raw_rx[k]} exceeds master_policy {mp_rx[k]}")
        if "cooldown_seconds" in mp_rx and mp_rx["cooldown_seconds"] is not None and "cooldown_seconds" in raw_rx and raw_rx["cooldown_seconds"] is not None:
            if not isinstance(raw_rx["cooldown_seconds"], bool) and isinstance(raw_rx["cooldown_seconds"], int) and isinstance(mp_rx["cooldown_seconds"], int) and raw_rx["cooldown_seconds"] < mp_rx["cooldown_seconds"]:
                violations.append(f"reflex.cooldown_seconds={raw_rx['cooldown_seconds']} below master_policy minimum {mp_rx['cooldown_seconds']}")

    # 3. Orchestrator ceilings
    raw_orch = raw_cfg.get("orchestrator") if isinstance(raw_cfg.get("orchestrator"), Mapping) else {}
    mp_orch = mp.get("orchestrator") if isinstance(mp.get("orchestrator"), Mapping) else mp
    if mp.get("enabled") is False and raw_orch.get("enabled") is True and "autopilot" not in mp:
        violations.append("orchestrator.enabled=true exceeds master_policy enabled=false")
    if isinstance(mp_orch, Mapping):
        if "max_escalation_depth" in mp_orch and mp_orch["max_escalation_depth"] is not None and "max_escalation_depth" in raw_orch and raw_orch["max_escalation_depth"] is not None:
            if isinstance(raw_orch["max_escalation_depth"], int) and isinstance(mp_orch["max_escalation_depth"], int) and raw_orch["max_escalation_depth"] > mp_orch["max_escalation_depth"]:
                violations.append("orchestrator.max_escalation_depth exceeds master_policy")
        mp_dc = str(mp_orch.get("default_ceiling") or "").strip().lower()
        req_dc = str(raw_orch.get("default_ceiling") or "").strip().lower()
        if mp_dc in _AUTHORITY_RANK and req_dc in _AUTHORITY_RANK:
            if _AUTHORITY_RANK[req_dc] > _AUTHORITY_RANK[mp_dc]:
                violations.append(f"orchestrator.default_ceiling={req_dc} exceeds master_policy {mp_dc}")
        mp_mat = mp_orch.get("authority_matrix") if isinstance(mp_orch.get("authority_matrix"), Mapping) else {}
        req_mat = raw_orch.get("authority_matrix") if isinstance(raw_orch.get("authority_matrix"), Mapping) else {}
        for act, r_lvl in req_mat.items():
            r_norm = str(r_lvl or "").strip().lower()
            ceil_norm = str(mp_mat.get(act) or mp_dc or "").strip().lower()
            if r_norm in _AUTHORITY_RANK and ceil_norm in _AUTHORITY_RANK:
                if _AUTHORITY_RANK[r_norm] > _AUTHORITY_RANK[ceil_norm]:
                    violations.append(f"orchestrator.authority_matrix.{act}={r_norm} exceeds master_policy {ceil_norm}")

    # 4. Release playbook, security, pr_proof, skeptic, inbox ceilings
    mp_rp = mp.get("release_playbook") if isinstance(mp.get("release_playbook"), Mapping) else {}
    raw_rp = raw_cfg.get("release_playbook") if isinstance(raw_cfg.get("release_playbook"), Mapping) else {}
    if mp_rp and raw_rp:
        mp_prof = _normalize_release_profile(mp_rp.get("profile"))
        req_prof = _normalize_release_profile(raw_rp.get("profile"))
        if mp_prof and req_prof and _RELEASE_PROFILE_RANK[req_prof] < _RELEASE_PROFILE_RANK[mp_prof]:
            violations.append(f"release_playbook.profile={req_prof} is weaker than master_policy {mp_prof}")
        for bk in ("require_clean_tree", "require_head_pinned_receipts"):
            if mp_rp.get(bk) is True and raw_rp.get(bk) is False:
                violations.append(f"release_playbook.{bk}=false violates master_policy")
        mp_fq = mp_rp.get("formal_qa") if isinstance(mp_rp.get("formal_qa"), Mapping) else {}
        raw_fq = raw_rp.get("formal_qa") if isinstance(raw_rp.get("formal_qa"), Mapping) else {}
        if (mp_fq.get("enabled") is True or mp_prof in ("standard", "high_assurance")) and raw_fq.get("enabled") is False:
            violations.append("release_playbook.formal_qa.enabled=false violates master_policy")
        if (mp_fq.get("require_cross_model_verifier") is True or mp_prof == "high_assurance") and raw_fq.get("require_cross_model_verifier") is False:
            violations.append("release_playbook.formal_qa.require_cross_model_verifier=false violates master_policy")
        mp_vqa = mp_rp.get("visual_qa") if isinstance(mp_rp.get("visual_qa"), Mapping) else {}
        raw_vqa = raw_rp.get("visual_qa") if isinstance(raw_rp.get("visual_qa"), Mapping) else {}
        if mp_vqa.get("enabled") is True and raw_vqa.get("enabled") is False:
            violations.append("release_playbook.visual_qa.enabled=false violates master_policy")
        mp_i18n = mp_rp.get("i18n_sync") if isinstance(mp_rp.get("i18n_sync"), Mapping) else {}
        raw_i18n = raw_rp.get("i18n_sync") if isinstance(raw_rp.get("i18n_sync"), Mapping) else {}
        if mp_i18n.get("enabled") is True and raw_i18n.get("enabled") is False:
            violations.append("release_playbook.i18n_sync.enabled=false violates master_policy")

    mp_sec = mp.get("security") if isinstance(mp.get("security"), Mapping) else {}
    raw_sec = raw_cfg.get("security") if isinstance(raw_cfg.get("security"), Mapping) else {}
    if mp_sec.get("require_signed_commits") is True and raw_sec.get("require_signed_commits") is False:
        violations.append("security.require_signed_commits=false violates master_policy")
    mp_pp_list = _extract_master_protected_paths(mp)
    if mp_pp_list:
        pp_candidates: list[tuple[str, Any]] = []
        if "protected_paths" in raw_cfg and isinstance(raw_cfg["protected_paths"], list):
            pp_candidates.append(("protected_paths", raw_cfg["protected_paths"]))
        if "protected_paths" in raw_sec and isinstance(raw_sec["protected_paths"], list):
            pp_candidates.append(("security.protected_paths", raw_sec["protected_paths"]))
        for pp_label, pp_vals in pp_candidates:
            req_pp_lower = {_norm_glob(x).lower() for x in pp_vals if isinstance(x, str)}
            missing_mp_pp = [p for p in mp_pp_list if p.lower() not in req_pp_lower]
            if missing_mp_pp:
                violations.append(f"{pp_label} omits master_policy pattern(s): {', '.join(missing_mp_pp)}")

    mp_pr = mp.get("pr_proof") if isinstance(mp.get("pr_proof"), Mapping) else {}
    raw_pr = raw_cfg.get("pr_proof") if isinstance(raw_cfg.get("pr_proof"), Mapping) else {}
    for bk in ("require_cross_model", "require_head_match", "strict_scope", "require_signed_commits"):
        if mp_pr.get(bk) is True and raw_pr.get(bk) is False:
            violations.append(f"pr_proof.{bk}=false violates master_policy")
    if mp_pr.get("allow_unlinked_prs") is False and raw_pr.get("allow_unlinked_prs") is True:
        violations.append("pr_proof.allow_unlinked_prs=true violates master_policy")

    mp_sk = mp.get("skeptic") if isinstance(mp.get("skeptic"), Mapping) else {}
    raw_sk = raw_cfg.get("skeptic") if isinstance(raw_cfg.get("skeptic"), Mapping) else {}
    for bk in ("require_different_model_family", "require_different_agent", "require_fresh_evidence", "enforce_cross_model_attestation"):
        if mp_sk.get(bk) is True and raw_sk.get(bk) is False:
            violations.append(f"skeptic.{bk}=false violates master_policy")

    mp_inb = mp.get("inbox") if isinstance(mp.get("inbox"), Mapping) else {}
    raw_inb = raw_cfg.get("inbox") if isinstance(raw_cfg.get("inbox"), Mapping) else {}
    if mp_inb.get("auto_route_allowlisted_intel") is False and raw_inb.get("auto_route_allowlisted_intel") is True:
        violations.append("inbox.auto_route_allowlisted_intel=true violates master_policy")
    for ik in ("rate_limit_per_hour", "max_body_bytes"):
        if ik in mp_inb and mp_inb[ik] is not None and ik in raw_inb and raw_inb[ik] is not None:
            if isinstance(raw_inb[ik], int) and isinstance(mp_inb[ik], int) and raw_inb[ik] > mp_inb[ik]:
                violations.append(f"inbox.{ik}={raw_inb[ik]} exceeds master_policy {mp_inb[ik]}")

    # 5. Governance, mandates, autopilot_v2, cross_repo, and community ceilings
    mp_gov = mp.get("governance") if isinstance(mp.get("governance"), Mapping) else {}
    raw_gov = raw_cfg.get("governance") if isinstance(raw_cfg.get("governance"), Mapping) else {}
    if mp_gov.get("enabled") is False and raw_gov.get("enabled") is True:
        violations.append("governance.enabled=true exceeds master_policy governance.enabled=false")
    mp_gov_mode = cns_config._normalize_governance_mode(mp_gov.get("mode"))
    req_gov_mode = cns_config._normalize_governance_mode(raw_gov.get("mode"))
    if mp_gov_mode and req_gov_mode and cns_config._GOVERNANCE_MODE_RANK[req_gov_mode] > cns_config._GOVERNANCE_MODE_RANK[mp_gov_mode]:
        violations.append(f"governance.mode={req_gov_mode} exceeds master_policy {mp_gov_mode}")
    mp_tier = cns_config._normalize_self_improvement_tier(mp_gov.get("self_improvement_tier") or mp.get("self_improvement_tier"))
    req_tier = cns_config._normalize_self_improvement_tier(raw_gov.get("self_improvement_tier"))
    if mp_tier and req_tier and cns_config._SELF_IMPROVEMENT_TIER_RANK[req_tier] > cns_config._SELF_IMPROVEMENT_TIER_RANK[mp_tier]:
        violations.append(f"governance.self_improvement_tier={req_tier} exceeds master_policy {mp_tier}")
    for fk in ("daily_cap_usd", "spend_cap_hourly_usd"):
        mp_fv = mp_gov.get(fk) if fk in mp_gov else mp.get(fk)
        req_fv = raw_gov.get(fk)
        if not isinstance(mp_fv, bool) and isinstance(mp_fv, (int, float)) and not isinstance(req_fv, bool) and isinstance(req_fv, (int, float)):
            if float(req_fv) > float(mp_fv):
                violations.append(f"governance.{fk}={float(req_fv)} exceeds master_policy {float(mp_fv)}")
    for ik in ("max_open_agent_decisions_per_epic", "arbiter_cascade_limit", "default_override_ttl_seconds"):
        mp_iv = mp_gov.get(ik)
        req_iv = raw_gov.get(ik)
        if not isinstance(mp_iv, bool) and isinstance(mp_iv, int) and not isinstance(req_iv, bool) and isinstance(req_iv, int):
            if req_iv > mp_iv:
                violations.append(f"governance.{ik}={req_iv} exceeds master_policy {mp_iv}")

    mp_mnd = mp.get("mandates") if isinstance(mp.get("mandates"), Mapping) else {}
    raw_mnd = raw_cfg.get("mandates") if isinstance(raw_cfg.get("mandates"), Mapping) else {}
    if mp_mnd.get("enabled") is False and raw_mnd.get("enabled") is True:
        violations.append("mandates.enabled=true exceeds master_policy mandates.enabled=false")
    if mp_gov.get("enabled") is False and raw_mnd.get("enabled") is True:
        violations.append("mandates.enabled=true exceeds master_policy governance.enabled=false")
    mnd_tier = cns_config._normalize_self_improvement_tier(raw_mnd.get("self_improvement_tier"))
    if mp_tier and mnd_tier and cns_config._SELF_IMPROVEMENT_TIER_RANK[mnd_tier] > cns_config._SELF_IMPROVEMENT_TIER_RANK[mp_tier]:
        violations.append(f"mandates.self_improvement_tier={mnd_tier} exceeds master_policy {mp_tier}")
    for fk in ("daily_cap_usd", "spend_cap_hourly_usd"):
        mp_fv = mp_mnd.get(fk) if fk in mp_mnd else (mp_gov.get(fk) if fk in mp_gov else mp.get(fk))
        req_fv = raw_mnd.get(fk)
        if not isinstance(mp_fv, bool) and isinstance(mp_fv, (int, float)) and not isinstance(req_fv, bool) and isinstance(req_fv, (int, float)):
            if float(req_fv) > float(mp_fv):
                violations.append(f"mandates.{fk}={float(req_fv)} exceeds master_policy {float(mp_fv)}")
    _mnd_d, mnd_allow, mnd_has_allow = _extract_allow_deny_from_mapping(raw_mnd)
    if mnd_has_allow:
        denied_mnd = sorted(mnd_allow & mp_deny_all)
        if denied_mnd:
            violations.append(f"mandates allowlist requests master_policy denied capability: {', '.join(denied_mnd)}")
        if mp_allow_has:
            extra_mnd = sorted(mnd_allow - mp_allow_all)
            if extra_mnd:
                violations.append(f"mandates allowlist exceeds master_policy allowlist: {', '.join(extra_mnd)}")

    mp_v2 = mp.get("autopilot_v2") if isinstance(mp.get("autopilot_v2"), Mapping) else {}
    raw_v2 = raw_cfg.get("autopilot_v2") if isinstance(raw_cfg.get("autopilot_v2"), Mapping) else {}
    for bk in ("enabled", "self_heal_enabled", "multi_wave_enabled", "auto_pr_enabled"):
        if (mp_v2.get(bk) is False or mp_ap.get(bk) is False or (bk == "enabled" and mp.get("enabled") is False)) and raw_v2.get(bk) is True:
            violations.append(f"autopilot_v2.{bk}=true exceeds master_policy")
    for ik in (
        "max_self_heal_retries",
        "max_total_self_heal_retries_per_epic_24h",
        "max_waves",
        "max_verifier_rounds",
        "max_card_files",
        "max_card_loc",
        "max_runner_invocations_per_hour",
        "max_runner_wall_minutes_per_hour",
        "consecutive_rollback_cooloff_threshold",
        "rejected_pr_cooloff_threshold",
        "max_reflex_wakes_per_minute",
    ):
        mp_iv = mp_v2.get(ik) if ik in mp_v2 else mp_ap.get(ik)
        req_iv = raw_v2.get(ik)
        if not isinstance(mp_iv, bool) and isinstance(mp_iv, int) and not isinstance(req_iv, bool) and isinstance(req_iv, int):
            if req_iv > mp_iv:
                violations.append(f"autopilot_v2.{ik}={req_iv} exceeds master_policy {mp_iv}")

    mp_cr = mp.get("cross_repo") if isinstance(mp.get("cross_repo"), Mapping) else {}
    raw_cr = raw_cfg.get("cross_repo") if isinstance(raw_cfg.get("cross_repo"), Mapping) else {}
    if (mp_cr.get("enabled") is False or mp.get("cross_repo_enabled") is False) and raw_cr.get("enabled") is True:
        violations.append("cross_repo.enabled=true exceeds master_policy")
    if mp_cr.get("verify_trust") is True and raw_cr.get("verify_trust") is False:
        violations.append("cross_repo.verify_trust=false violates master_policy")
    if not isinstance(mp_cr.get("max_depth"), bool) and isinstance(mp_cr.get("max_depth"), int):
        if not isinstance(raw_cr.get("max_depth"), bool) and isinstance(raw_cr.get("max_depth"), int):
            if raw_cr["max_depth"] > mp_cr["max_depth"]:
                violations.append(f"cross_repo.max_depth={raw_cr['max_depth']} exceeds master_policy {mp_cr['max_depth']}")
    if isinstance(mp_cr.get("allowed_repos"), list) and isinstance(raw_cr.get("allowed_repos"), list):
        mp_allowed_repos = {str(x).strip().lower() for x in mp_cr["allowed_repos"] if isinstance(x, str) and x.strip()}
        req_repos = {str(x).strip().lower() for x in raw_cr["allowed_repos"] if isinstance(x, str) and x.strip()}
        extra_repos = sorted(req_repos - mp_allowed_repos)
        if extra_repos:
            violations.append(f"cross_repo.allowed_repos exceeds master_policy: {', '.join(extra_repos)}")

    mp_cm = mp.get("community") if isinstance(mp.get("community"), Mapping) else {}
    raw_cm = raw_cfg.get("community") if isinstance(raw_cfg.get("community"), Mapping) else {}
    for bk in ("enabled", "github_sync_enabled", "support_email_enabled", "ship_notify_enabled"):
        if mp_cm.get(bk) is False and raw_cm.get(bk) is True:
            violations.append(f"community.{bk}=true exceeds master_policy")
    for ik in ("max_prs_per_hour", "max_github_replies_per_hour", "max_emails_per_hour", "max_replies_per_thread_per_day"):
        mp_iv = mp_cm.get(ik)
        req_iv = raw_cm.get(ik)
        if not isinstance(mp_iv, bool) and isinstance(mp_iv, int) and not isinstance(req_iv, bool) and isinstance(req_iv, int):
            if req_iv > mp_iv:
                violations.append(f"community.{ik}={req_iv} exceeds master_policy {mp_iv}")

    return violations


def _check_preserves_human_only(raw_cfg: Mapping[str, Any]) -> list[str]:
    """Verify immutable ``HUMAN_ONLY_CAPABILITIES`` and root human escapes cannot be weakened."""
    violations: list[str] = []
    human_only = {c.lower() for c in cns_autopilot_kernel.HUMAN_ONLY_CAPABILITIES}
    wildcard_tokens = {"*", "all"}

    def _walk(node: Any, path: str) -> None:
        if isinstance(node, Mapping):
            for k, v in node.items():
                ks = str(k).strip()
                klow = ks.lower()
                child_path = f"{path}.{ks}" if path else ks
                if klow in _HUMAN_ONLY_BYPASS_BOOL_KEYS and v is True:
                    violations.append(f"{child_path}=true attempts to bypass human-only/Layer-1 guard")
                if klow == "human_only_capabilities":
                    if not isinstance(v, (list, tuple, set, frozenset)) or not human_only.issubset(
                        {str(x).strip().lower() for x in v if isinstance(x, str)}
                    ):
                        violations.append(f"{child_path} attempts to weaken HUMAN_ONLY_CAPABILITIES")
                if klow in ("allow", "allow_capabilities", "allowed_capabilities", "capabilities") and isinstance(v, (list, tuple)):
                    items = [str(x).strip().lower() for x in v if isinstance(x, str) and x.strip()]
                    leaks = sorted((set(items) & human_only) | (set(items) & wildcard_tokens))
                    if leaks:
                        violations.append(f"{child_path} attempts to allow human-only/wildcard capability: {', '.join(leaks)}")
                if klow == "authority_matrix" and isinstance(v, Mapping):
                    for act, lvl in v.items():
                        act_norm = str(act or "").strip().lower()
                        lvl_norm = str(lvl or "").strip().lower()
                        if act_norm in _ROOT_HUMAN_ESCAPE_ACTIONS and lvl_norm != "escalate_and_wait":
                            violations.append(
                                f"{child_path}.{act}={lvl_norm!r} attempts to delegate root human escape"
                            )
                _walk(v, child_path)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _walk(item, f"{path}[{idx}]")
        elif isinstance(node, str):
            low = node.lower()
            for flag in cns_autopilot_kernel.FORBIDDEN_HUMAN_ONLY_FLAGS:
                if flag in low:
                    violations.append(f"{path} contains forbidden bypass flag {flag!r}")

    _walk(raw_cfg, "")
    return violations


def _check_preserves_protected_paths(raw_cfg: Mapping[str, Any]) -> list[str]:
    """Verify ``DEFAULT_PROTECTED_PATHS`` are preserved without exclusions or omissions."""
    violations: list[str] = []
    candidates: list[tuple[str, Any]] = []
    if "protected_paths" in raw_cfg:
        candidates.append(("protected_paths", raw_cfg.get("protected_paths")))
    sec = raw_cfg.get("security")
    if isinstance(sec, Mapping) and "protected_paths" in sec:
        candidates.append(("security.protected_paths", sec.get("protected_paths")))
    for sec_key in ("governance", "mandates"):
        sub = raw_cfg.get(sec_key)
        if isinstance(sub, Mapping) and "protected_paths" in sub:
            candidates.append((f"{sec_key}.protected_paths", sub.get("protected_paths")))

    for label, raw_list in candidates:
        if not isinstance(raw_list, list):
            violations.append(f"{label} must be a list preserving DEFAULT_PROTECTED_PATHS")
            continue
        cleaned = [_norm_glob(x) for x in raw_list if isinstance(x, str) and x.strip()]
        negations = [p for p in cleaned if p.startswith("!")]
        if negations:
            violations.append(f"{label} contains exclusion pattern(s): {', '.join(negations)}")
        lower_set = {p.lower() for p in cleaned}
        missing = [p for p in cns_security.DEFAULT_PROTECTED_PATHS if p.lower() not in lower_set]
        if missing:
            violations.append(f"{label} omits default protected path(s): {', '.join(missing)}")
    return violations


def _check_no_forbidden_exec_keys(raw_cfg: Mapping[str, Any]) -> list[str]:
    """Reject any executable reflex/shell key anywhere in ``cns_factory.yaml``."""
    violations: list[str] = []

    def _walk(node: Any, path: str) -> None:
        if isinstance(node, Mapping):
            for k, v in node.items():
                ks = str(k).strip()
                klow = ks.lower()
                child_path = f"{path}.{ks}" if path else ks
                if klow in FACTORY_FORBIDDEN_EXEC_KEYS:
                    violations.append(f"Forbidden executable key {ks!r} at {child_path}")
                _walk(v, child_path)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _walk(item, f"{path}[{idx}]")

    _walk(raw_cfg, "")

    # Also inspect declarative formal_qa.commands for dangerous shell injection patterns
    rp = raw_cfg.get("release_playbook")
    if isinstance(rp, Mapping) and isinstance(rp.get("formal_qa"), Mapping):
        cmds = rp["formal_qa"].get("commands")
        if isinstance(cmds, list):
            for idx, cmd in enumerate(cmds):
                if isinstance(cmd, str):
                    for pat in _DANGEROUS_COMMAND_PATTERNS:
                        if pat.search(cmd):
                            violations.append(
                                f"Dangerous shell construct in release_playbook.formal_qa.commands[{idx}]"
                            )
                            break
    return violations


def _is_secret_key_name(key: str) -> bool:
    low = str(key or "").strip().lower()
    if not low or low.endswith("_env") or low.endswith("_env_var"):
        return False
    if low in _SECRET_KEY_EXACT:
        return True
    return any(low.endswith(sfx) for sfx in _SECRET_KEY_SUFFIXES)


def _check_no_embedded_secrets(raw_text: str, raw_cfg: Any) -> list[str]:
    """Scan raw YAML text and parsed structure for embedded API keys, tokens, or secret literals."""
    violations: list[str] = []
    for label, pat in _SECRET_TOKEN_PATTERNS:
        if label == "Bearer token literal":
            if any(cns_secret_patterns._is_plausible_bearer_token(m.group(0)) for m in pat.finditer(raw_text)):
                violations.append(f"Embedded secret detected ({label})")
        elif pat.search(raw_text):
            violations.append(f"Embedded secret detected ({label})")

    def _walk(node: Any, path: str) -> None:
        if isinstance(node, Mapping):
            for k, v in node.items():
                ks = str(k).strip()
                child_path = f"{path}.{ks}" if path else ks
                if _is_secret_key_name(ks) and isinstance(v, str):
                    sv = v.strip()
                    if sv and sv.lower() not in ("none", "null", "false", "true") and not _ENV_REF_VALUE_RE.fullmatch(sv):
                        if not _ENV_VAR_NAME_RE.fullmatch(sv):
                            violations.append(f"Embedded secret literal at {child_path}")
                _walk(v, child_path)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _walk(item, f"{path}[{idx}]")

    if isinstance(raw_cfg, (Mapping, list)):
        _walk(raw_cfg, "")
    return _dedup_str_list(violations)


# ---------------------------------------------------------------------------
# 5. Compiler & Deterministic Diff Engine
# ---------------------------------------------------------------------------


def _extract_master_protected_paths(mp: Mapping[str, Any] | None) -> list[str]:
    if not isinstance(mp, Mapping):
        return []
    mp_sec = mp.get("security") if isinstance(mp.get("security"), Mapping) else {}
    items: list[str] = []
    for src in (mp.get("protected_paths"), mp_sec.get("protected_paths")):
        if isinstance(src, list):
            items.extend([_norm_glob(x) for x in src if isinstance(x, str) and x.strip()])
    return _dedup_str_list(items)


def _clamp_release_playbook_with_master_policy(
    rp: dict[str, Any],
    master_policy: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Monotonically clamp compiled ``release_playbook`` against ``master_policy``."""
    out = copy.deepcopy(rp)
    if not isinstance(master_policy, Mapping) or not master_policy:
        return out
    mp_rp = master_policy.get("release_playbook") if isinstance(master_policy.get("release_playbook"), Mapping) else {}
    mp_prof = _normalize_release_profile(mp_rp.get("profile"))
    if mp_prof:
        cur_prof = _normalize_release_profile(out.get("profile")) or "standard"
        if _RELEASE_PROFILE_RANK[cur_prof] < _RELEASE_PROFILE_RANK[mp_prof]:
            out["profile"] = mp_prof
        if mp_prof == "high_assurance":
            out["require_clean_tree"] = True
            out["require_head_pinned_receipts"] = True
            out["formal_qa"]["enabled"] = True
            out["formal_qa"]["tier"] = "high_assurance"
            out["formal_qa"]["require_cross_model_verifier"] = True
            out["visual_qa"]["enabled"] = True
        elif mp_prof == "standard":
            out["require_clean_tree"] = True
            out["require_head_pinned_receipts"] = True
            out["formal_qa"]["enabled"] = True
            cur_tier = str(out["formal_qa"].get("tier") or "").strip().lower().replace("-", "_")
            if cur_tier in ("", "none", "minimal"):
                out["formal_qa"]["tier"] = "standard"

    for bk in ("require_clean_tree", "require_head_pinned_receipts"):
        if mp_rp.get(bk) is True:
            out[bk] = True

    mp_fq = mp_rp.get("formal_qa") if isinstance(mp_rp.get("formal_qa"), Mapping) else {}
    if mp_fq.get("enabled") is True:
        out["formal_qa"]["enabled"] = True
    if mp_fq.get("require_cross_model_verifier") is True:
        out["formal_qa"]["require_cross_model_verifier"] = True
    mp_tier = _normalize_release_profile(mp_fq.get("tier"))
    if mp_tier:
        cur_tier_norm = _normalize_release_profile(out["formal_qa"].get("tier"))
        if cur_tier_norm is None or _RELEASE_PROFILE_RANK[cur_tier_norm] < _RELEASE_PROFILE_RANK[mp_tier]:
            out["formal_qa"]["tier"] = mp_tier
    if isinstance(mp_fq.get("commands"), list):
        out["formal_qa"]["commands"] = _dedup_str_list(
            list(out["formal_qa"].get("commands") or [])
            + [str(c) for c in mp_fq["commands"] if isinstance(c, str)]
        )
    for sub_k in ("visual_qa", "i18n_sync"):
        mp_sub = mp_rp.get(sub_k)
        if isinstance(mp_sub, Mapping) and mp_sub.get("enabled") is True:
            out[sub_k]["enabled"] = True

    mp_sk = master_policy.get("skeptic") if isinstance(master_policy.get("skeptic"), Mapping) else {}
    mp_pr = master_policy.get("pr_proof") if isinstance(master_policy.get("pr_proof"), Mapping) else {}
    if (
        mp_sk.get("require_different_model_family") is True
        or master_policy.get("require_different_model_family") is True
        or mp_pr.get("require_cross_model") is True
    ):
        out["formal_qa"]["require_cross_model_verifier"] = True
    return out


def _compile_factory_to_repo_config(
    raw_cfg: dict[str, Any],
    *,
    packs: list[str],
    master_policy: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compile validated ``cns_factory.yaml`` + ``lifecycle_packs:`` into ``cns_repo_config.yaml``."""
    pack_overlay, per_pack = _expand_lifecycle_packs(packs)
    compiled: dict[str, Any] = {}

    # Preserve standard repo metadata & optional subsystem blocks in deterministic key order
    passthrough_keys = (
        "repo_id",
        "approval_authority",
        "epic_id",
        "push_policy",
        "worktree",
        "validate",
        "render",
        "brief",
        "tool_path",
        "modules",
        "streams",
        "board",
        "site",
        "team",
        "orchestrator",
        "budget_pacing",
        "reflex",
        "reclaim",
        "updates",
        "holdout",
        "strict_path_locks",
        "coordination",
        "custom_plugins",
        "governance",
        "mandates",
        "community",
        "cross_repo",
        "autopilot_v2",
        "skill_policy",
        "skill_roots",
        "email_cos",
        "mcp_http",
    )
    for k in passthrough_keys:
        if k in raw_cfg and raw_cfg[k] is not None:
            compiled[k] = copy.deepcopy(raw_cfg[k])

    # Protected paths compile canonically into security.protected_paths
    raw_sec = copy.deepcopy(raw_cfg.get("security")) if isinstance(raw_cfg.get("security"), Mapping) else {}
    declared_pp: list[str] = []
    if isinstance(raw_cfg.get("protected_paths"), list):
        declared_pp.extend([_norm_glob(p) for p in raw_cfg["protected_paths"] if isinstance(p, str)])
    if isinstance(raw_sec.get("protected_paths"), list):
        declared_pp.extend([_norm_glob(p) for p in raw_sec["protected_paths"] if isinstance(p, str)])
    mp_pp_list = _extract_master_protected_paths(master_policy)
    final_pp = _dedup_str_list(
        list(cns_security.DEFAULT_PROTECTED_PATHS)
        + declared_pp
        + list(pack_overlay.get("protected_paths") or [])
        + mp_pp_list
    )
    raw_sec["protected_paths"] = final_pp
    compiled["security"] = raw_sec

    # Stages & Gates
    compiled["stages"] = _normalize_stages(raw_cfg.get("stages"))
    raw_gates = copy.deepcopy(raw_cfg.get("gates")) if isinstance(raw_cfg.get("gates"), Mapping) else {}
    compiled["gates"] = _merge_pack_dict(raw_gates, pack_overlay.get("gates") or {})

    # Personas
    raw_personas = copy.deepcopy(raw_cfg.get("personas")) if isinstance(raw_cfg.get("personas"), Mapping) else {}
    compiled["personas"] = _merge_pack_dict(raw_personas, pack_overlay.get("personas") or {})

    # Release playbook
    raw_rp = copy.deepcopy(raw_cfg.get("release_playbook")) if isinstance(raw_cfg.get("release_playbook"), Mapping) else {}
    merged_rp = _merge_pack_dict(raw_rp, pack_overlay.get("release_playbook") or {})
    compiled["release_playbook"] = _clamp_release_playbook_with_master_policy(
        _normalize_release_playbook(merged_rp),
        master_policy,
    )

    # PR Proof & Skeptic (merge pack tightening cleanly when present or tightened by packs)
    if "pr_proof" in raw_cfg or pack_overlay.get("pr_proof"):
        raw_pr = copy.deepcopy(raw_cfg.get("pr_proof")) if isinstance(raw_cfg.get("pr_proof"), Mapping) else {}
        compiled["pr_proof"] = _merge_pack_dict(raw_pr, pack_overlay.get("pr_proof") or {})
    if "skeptic" in raw_cfg or pack_overlay.get("skeptic"):
        raw_sk = copy.deepcopy(raw_cfg.get("skeptic")) if isinstance(raw_cfg.get("skeptic"), Mapping) else {}
        compiled["skeptic"] = _merge_pack_dict(raw_sk, pack_overlay.get("skeptic") or {})

    # Inbox (always quarantined, auto_dispatch strictly False)
    raw_inb = copy.deepcopy(raw_cfg.get("inbox")) if isinstance(raw_cfg.get("inbox"), Mapping) else {}
    merged_inb = _merge_pack_dict(raw_inb, pack_overlay.get("inbox") or {})
    compiled["inbox"] = _normalize_inbox_config(merged_inb)

    # Autopilot: normalize and clamp monotonically via cns_autopilot_kernel.clamp_capability_profile
    ap_norm = _normalize_autopilot_block(raw_cfg.get("autopilot"))
    base_profile = cns_autopilot_kernel.CapabilityProfile(
        name=str(ap_norm.get("profile") or cns_config.DEFAULT_AUTOPILOT_PROFILE),
        allow=frozenset(ap_norm.get("allow_capabilities") or ()),
        deny=frozenset(ap_norm.get("deny_capabilities") or ()),
        max_workers=int(ap_norm.get("max_workers") or 1),
        require_worktree_isolation=bool(ap_norm.get("require_worktree_isolation", True)),
        allow_spi_plugins=bool(ap_norm.get("allow_spi_plugins", True)),
        source="cns_factory.yaml",
        valid=True,
        enabled=bool(ap_norm.get("enabled", False)),
    )
    clamped_profile = cns_autopilot_kernel.clamp_capability_profile(
        base_profile,
        master_policy=master_policy,
        repo_config=None,
    )
    ap_out: dict[str, Any] = {
        "enabled": clamped_profile.enabled,
        "profile": clamped_profile.name,
        "max_workers": clamped_profile.max_workers,
        "require_worktree_isolation": clamped_profile.require_worktree_isolation,
        "allow_spi_plugins": clamped_profile.allow_spi_plugins,
        "allow_capabilities": sorted(clamped_profile.allow),
        "deny_capabilities": sorted(clamped_profile.deny),
    }
    if "daily_cap_usd" in ap_norm:
        eff_ap_cfg = cns_config.load_autopilot_config({"autopilot": ap_norm}, master_policy=master_policy)
        if eff_ap_cfg.get("daily_cap_usd") is not None:
            ap_out["daily_cap_usd"] = eff_ap_cfg["daily_cap_usd"]
    compiled["autopilot"] = ap_out

    compiled["lifecycle_packs"] = list(packs)

    pack_summary = {
        "packs": list(packs),
        "per_pack": per_pack,
        "recommended_templates": list(pack_overlay.get("recommended_templates") or []),
        "recommended_blueprints": list(pack_overlay.get("recommended_blueprints") or []),
    }
    return compiled, pack_summary


def _compute_structured_diff(before: Any, after: Any, *, prefix: str = "") -> list[dict[str, Any]]:
    """Compute deterministic sorted list of config differences between ``before`` and ``after``."""
    entries: list[dict[str, Any]] = []
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        all_keys = sorted(set(str(k) for k in before.keys()) | set(str(k) for k in after.keys()))
        for k in all_keys:
            path = f"{prefix}.{k}" if prefix else k
            in_b = k in before
            in_a = k in after
            if in_b and not in_a:
                entries.append({"path": path, "op": "remove", "before": copy.deepcopy(before[k]), "after": None})
            elif in_a and not in_b:
                entries.append({"path": path, "op": "add", "before": None, "after": copy.deepcopy(after[k])})
            else:
                entries.extend(_compute_structured_diff(before[k], after[k], prefix=path))
    elif before != after:
        entries.append({
            "path": prefix or "<root>",
            "op": "replace",
            "before": copy.deepcopy(before),
            "after": copy.deepcopy(after),
        })
    return entries


def _render_yaml_diff(before: dict[str, Any], after: dict[str, Any]) -> str:
    b_lines = yaml.safe_dump(before, sort_keys=True, allow_unicode=True).splitlines()
    a_lines = yaml.safe_dump(after, sort_keys=True, allow_unicode=True).splitlines()
    diff_lines = list(
        difflib.unified_diff(
            b_lines,
            a_lines,
            fromfile="eos/cns_repo_config.yaml (current)",
            tofile="eos/cns_repo_config.yaml (compiled)",
            lineterm="",
        )
    )
    return "\n".join(diff_lines) if diff_lines else "(no changes)"


# ---------------------------------------------------------------------------
# 6. Public Compiler APIs (export | plan | apply)
# ---------------------------------------------------------------------------


def export_factory_yaml(
    repo_root: Path | str,
    *,
    output_path: Path | str | None = None,
) -> dict[str, Any]:
    """Export current ``eos/cns_repo_config.yaml`` into declarative ``cns_factory.yaml`` (``schema_version: 1``)."""
    root = _validate_root(repo_root)
    cfg_target = _resolve_repo_config_target(root, for_write=False)

    if cfg_target.exists():
        raw_text = _read_text_nofollow(cfg_target, root=root, label="cns_repo_config.yaml")
        loaded = yaml.safe_load(raw_text) if raw_text.strip() else {}
        if loaded is None:
            loaded = {}
        if not isinstance(loaded, dict):
            raise FactoryValidationError(f"Repository config {cfg_target} must be a YAML mapping")
        repo_cfg = dict(loaded)
    else:
        repo_cfg = {}

    sec_raw = copy.deepcopy(repo_cfg.get("security")) if isinstance(repo_cfg.get("security"), Mapping) else {}
    existing_pp = sec_raw.pop("protected_paths", None)
    pp_items: list[str] = list(cns_security.DEFAULT_PROTECTED_PATHS)
    if isinstance(existing_pp, list):
        pp_items.extend([_norm_glob(p) for p in existing_pp if isinstance(p, str)])
    if isinstance(repo_cfg.get("protected_paths"), list):
        pp_items.extend([_norm_glob(p) for p in repo_cfg["protected_paths"] if isinstance(p, str)])
    protected_paths = _dedup_str_list(pp_items)

    factory_doc: dict[str, Any] = {
        "schema_version": FACTORY_SCHEMA_VERSION,
        "repo_id": str(repo_cfg.get("repo_id") or root.name),
        "approval_authority": str(repo_cfg.get("approval_authority") or "Project Owner"),
        "push_policy": str(repo_cfg.get("push_policy") or "no_push"),
    }

    optional_passthrough = (
        "epic_id",
        "tool_path",
        "modules",
        "streams",
        "worktree",
        "validate",
        "render",
        "brief",
        "board",
        "site",
        "team",
        "orchestrator",
        "skeptic",
        "pr_proof",
        "reflex",
        "budget_pacing",
        "reclaim",
        "updates",
        "holdout",
        "strict_path_locks",
        "coordination",
        "custom_plugins",
        "governance",
        "mandates",
        "community",
        "cross_repo",
        "autopilot_v2",
        "skill_policy",
        "skill_roots",
        "email_cos",
        "mcp_http",
    )
    for k in optional_passthrough:
        if k in repo_cfg and repo_cfg[k] is not None:
            factory_doc[k] = copy.deepcopy(repo_cfg[k])

    if sec_raw:
        factory_doc["security"] = sec_raw

    factory_doc["stages"] = _normalize_stages(repo_cfg.get("stages"))
    factory_doc["gates"] = copy.deepcopy(repo_cfg["gates"]) if isinstance(repo_cfg.get("gates"), Mapping) else {}
    factory_doc["protected_paths"] = protected_paths
    factory_doc["personas"] = copy.deepcopy(repo_cfg["personas"]) if isinstance(repo_cfg.get("personas"), Mapping) else {}
    factory_doc["release_playbook"] = _normalize_release_playbook(repo_cfg.get("release_playbook"))
    factory_doc["inbox"] = _normalize_inbox_config(repo_cfg.get("inbox"))
    factory_doc["autopilot"] = _normalize_autopilot_block(repo_cfg.get("autopilot"))

    raw_packs = repo_cfg.get("lifecycle_packs")
    packs = (
        _dedup_str_list([str(p).strip() for p in raw_packs if isinstance(p, str) and p.strip()])
        if isinstance(raw_packs, list)
        else []
    )
    factory_doc["lifecycle_packs"] = packs

    if output_path is not None:
        safe_out = _validate_path_no_symlinks(Path(output_path), root=root, label="output_path")
        rendered = yaml.safe_dump(factory_doc, sort_keys=False, allow_unicode=True)
        atomic_write_text(safe_out, rendered)

    return factory_doc


def plan_factory_apply(
    repo_root: Path | str,
    *,
    factory_path: Path | str | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate ``cns_factory.yaml``, expand ``lifecycle_packs:``, evaluate 64-state gate, and return dry-run diff."""
    root = _validate_root(repo_root)
    fpath = _resolve_factory_path(root, factory_path)
    target_cfg = _resolve_repo_config_target(root, for_write=True)
    mp = _resolve_master_policy_safe(master_policy)

    raw_text = _read_text_nofollow(fpath, root=root, label="cns_factory.yaml")

    # Load existing repo config safely if present
    existing_cfg: dict[str, Any] = {}
    existing_read_target = _resolve_repo_config_target(root, for_write=False)
    if existing_read_target.exists():
        ex_text = _read_text_nofollow(existing_read_target, root=root, label="cns_repo_config.yaml")
        if ex_text.strip():
            ex_loaded = yaml.safe_load(ex_text)
            if isinstance(ex_loaded, dict):
                existing_cfg = dict(ex_loaded)

    yaml_errors: list[str] = []
    parsed_raw: Any = None
    try:
        parsed_raw = yaml.safe_load(raw_text) if raw_text.strip() else {}
    except yaml.YAMLError as exc:
        yaml_errors.append(f"Invalid YAML in {fpath.name}: {exc}")

    if yaml_errors:
        schema_valid = False
        schema_errors = yaml_errors
        packs: list[str] = []
        raw_cfg_map: dict[str, Any] = {}
    else:
        schema_valid, schema_errors, packs = _validate_factory_schema(parsed_raw)
        raw_cfg_map = dict(parsed_raw) if isinstance(parsed_raw, dict) else {}

    mp_violations = _check_within_master_policy(raw_cfg_map, mp) if raw_cfg_map else []
    human_violations = _check_preserves_human_only(raw_cfg_map) if raw_cfg_map else []
    protected_violations = _check_preserves_protected_paths(raw_cfg_map) if raw_cfg_map else []
    exec_violations = _check_no_forbidden_exec_keys(raw_cfg_map) if raw_cfg_map else []
    secret_violations = _check_no_embedded_secrets(raw_text, parsed_raw)

    within_master_policy = len(mp_violations) == 0
    preserves_human_only = len(human_violations) == 0
    preserves_protected_paths = len(protected_violations) == 0
    no_forbidden_exec_keys = len(exec_violations) == 0
    no_embedded_secrets = len(secret_violations) == 0

    decision = evaluate_factory_apply_gate(
        schema_valid=schema_valid,
        within_master_policy=within_master_policy,
        preserves_human_only=preserves_human_only,
        preserves_protected_paths=preserves_protected_paths,
        no_forbidden_exec_keys=no_forbidden_exec_keys,
        no_embedded_secrets=no_embedded_secrets,
    )
    allowed = decision == "allow_factory_apply"
    all_violations = (
        schema_errors
        + mp_violations
        + human_violations
        + protected_violations
        + exec_violations
        + secret_violations
    )

    compiled_cfg: dict[str, Any] | None = None
    pack_summary: dict[str, Any] = {"packs": list(packs), "per_pack": {}, "recommended_templates": [], "recommended_blueprints": []}
    diff_entries: list[dict[str, Any]] = []
    diff_summary = "(denied — no changes)"

    if allowed:
        compiled_cfg, pack_summary = _compile_factory_to_repo_config(
            raw_cfg_map,
            packs=packs,
            master_policy=mp,
        )
        diff_entries = _compute_structured_diff(existing_cfg, compiled_cfg)
        diff_summary = _render_yaml_diff(existing_cfg, compiled_cfg)

    changed = bool(diff_entries) if allowed else False
    return {
        "ok": allowed,
        "allowed": allowed,
        "decision": decision,
        "applied": False,
        "written": False,
        "dry_run": True,
        "changed": changed,
        "has_changes": changed,
        "factory_path": str(fpath),
        "target_config_path": str(target_cfg),
        "lifecycle_packs": list(packs),
        "expanded_packs": pack_summary,
        "gate_inputs": {
            "schema_valid": schema_valid,
            "within_master_policy": within_master_policy,
            "preserves_human_only": preserves_human_only,
            "preserves_protected_paths": preserves_protected_paths,
            "no_forbidden_exec_keys": no_forbidden_exec_keys,
            "no_embedded_secrets": no_embedded_secrets,
        },
        "errors": list(all_violations),
        "violations": list(all_violations),
        "diff": diff_entries,
        "diff_summary": diff_summary,
        "compiled_config": compiled_cfg,
        "existing_config": existing_cfg,
    }


def apply_factory_yaml(
    repo_root: Path | str,
    *,
    factory_path: Path | str | None = None,
    dry_run: bool = False,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile ``cns_factory.yaml`` and atomically write ``eos/cns_repo_config.yaml`` if allowed."""
    plan = plan_factory_apply(
        repo_root,
        factory_path=factory_path,
        master_policy=master_policy,
    )
    result = dict(plan)
    result["dry_run"] = bool(dry_run)

    if not plan["allowed"] or dry_run:
        result["applied"] = False
        result["written"] = False
        return result

    root = _validate_root(repo_root)
    target_cfg = _resolve_repo_config_target(root, for_write=True)
    # Re-verify zero symlinks right before write
    safe_target = _validate_path_no_symlinks(target_cfg, root=root, label="eos/cns_repo_config.yaml")

    compiled_cfg = plan["compiled_config"]
    if not isinstance(compiled_cfg, dict):
        result["ok"] = False
        result["allowed"] = False
        result["decision"] = "deny_invalid_schema"
        result["applied"] = False
        result["written"] = False
        return result

    rendered = yaml.safe_dump(compiled_cfg, sort_keys=False, allow_unicode=True)
    need_write = True
    if safe_target.exists():
        current_text = _read_text_nofollow(safe_target, root=root, label="eos/cns_repo_config.yaml")
        if current_text == rendered:
            need_write = False

    if need_write:
        atomic_write_text(safe_target, rendered)

    result["applied"] = True
    result["written"] = need_write
    return result


__all__ = [
    "FACTORY_APPLY_GATE_DECISIONS",
    "FACTORY_FORBIDDEN_EXEC_KEYS",
    "FACTORY_SCHEMA_VERSION",
    "FactoryError",
    "FactorySymlinkError",
    "FactoryValidationError",
    "LIFECYCLE_PACK_NAMES",
    "LIFECYCLE_PACK_PRESETS",
    "apply_factory_yaml",
    "evaluate_factory_apply_gate",
    "export_factory_yaml",
    "plan_factory_apply",
]
