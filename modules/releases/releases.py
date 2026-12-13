#!/usr/bin/env python3
"""EOS optional releases module: Release Cards, Auto-Changelog, Gates & Postmortems.

Adds ``REL-*`` and ``INC-*`` stages, mandatory pre-release validation gates
(unresolved dependencies, open P0/P1 bugs, open SEV0/SEV1 incidents, missing
``rollback_plan``), blameless postmortem requirements, and ``epic.py rel ...``
CLI commands (deliberately under ``rel`` so core ``epic.py release <CARD_ID>``
remains 100% intact).
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "epic.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import cns_config  # noqa: E402
import cns_proof  # noqa: E402
import epic as epic_mod  # noqa: E402

try:
    import cns_orchestrator  # noqa: E402
except ImportError:  # pragma: no cover - optional in stripped installs
    cns_orchestrator = None  # type: ignore[assignment]

MODULE_NAME = "releases"
EXTRA_STAGES: tuple[str, ...] = ("REL", "INC")

CARD_SCHEMA: dict[str, str] = {
    "release_tag": "str",
    "previous_tag": "str",
    "release_gates": "list[str]",
    "rollback_plan": "str",
    "incident_severity": "enum:SEV0,SEV1,SEV2,SEV3",
    "root_cause_card": "str",
    "action_items": "list[str]",
}

RELEASE_FORMAL_QA_GATE_DECISIONS: tuple[str, ...] = (
    "deny_open_blockers_or_bugs",
    "deny_missing_rollback_plan",
    "deny_dirty_working_tree",
    "deny_invalid_or_missing_receipt",
    "deny_post_verification_head_drift",
    "deny_missing_cross_model_signoff",
    "allow_release",
)

RELEASE_PLAYBOOK_PROFILES: tuple[str, ...] = ("minimal", "standard", "high_assurance")
RELEASE_FORMAL_QA_TIERS: tuple[str, ...] = ("none", "standard", "high_assurance")
_RELEASE_PLAYBOOK_PROFILE_RANK: dict[str, int] = {
    "minimal": 0,
    "standard": 1,
    "high_assurance": 2,
}
_RELEASE_FORMAL_QA_TIER_RANK: dict[str, int] = {
    "none": 0,
    "standard": 1,
    "high_assurance": 2,
}

_BLOCKING_BUG_SEV = frozenset({"P0", "P1"})
_BLOCKING_INC_SEV = frozenset({"SEV0", "SEV1"})
_CLOSED_STATUSES = frozenset({"done", "dropped", "moved"})


def evaluate_release_formal_qa_gate(
    deps_bugs_clear: bool,
    rollback_present: bool,
    tree_clean: bool,
    receipt_sha_valid: bool,
    head_matches: bool,
    cross_model_ok: bool,
) -> str:
    """Pure 64-state finite gate for HEAD-pinned release verification (Lean 4 decidable).

    Returns ``"allow_release"`` iff ALL 6 booleans are ``True``; otherwise returns
    the exact fail-closed denial string in strict precedence order.
    """
    if not bool(deps_bugs_clear):
        return "deny_open_blockers_or_bugs"
    if not bool(rollback_present):
        return "deny_missing_rollback_plan"
    if not bool(tree_clean):
        return "deny_dirty_working_tree"
    if not bool(receipt_sha_valid):
        return "deny_invalid_or_missing_receipt"
    if not bool(head_matches):
        return "deny_post_verification_head_drift"
    if not bool(cross_model_ok):
        return "deny_missing_cross_model_signoff"
    return "allow_release"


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


def _normalize_playbook_profile(raw: str | None) -> str:
    norm = str(raw or "").strip().lower().replace("-", "_")
    if norm not in RELEASE_PLAYBOOK_PROFILES:
        raise epic_mod.CnsError(
            f"Unsupported release_playbook profile {raw!r}; expected one of {', '.join(RELEASE_PLAYBOOK_PROFILES)}"
        )
    return norm


def build_release_playbook_block(profile: str = "standard") -> dict[str, Any]:
    """Build the customizable ``release_playbook:`` YAML block for a rigor profile."""
    norm = _normalize_playbook_profile(profile)
    if norm == "minimal":
        return {
            "profile": "minimal",
            "require_clean_tree": True,
            "require_head_pinned_receipts": True,
            "formal_qa": {
                "enabled": False,
                "tier": "none",
                "require_cross_model_verifier": False,
                "commands": [],
            },
            "visual_qa": {"enabled": False},
            "i18n_sync": {"enabled": False},
            "publish_channels": [],
        }
    if norm == "standard":
        return {
            "profile": "standard",
            "require_clean_tree": True,
            "require_head_pinned_receipts": True,
            "formal_qa": {
                "enabled": True,
                "tier": "standard",
                "require_cross_model_verifier": False,
                "commands": [],
            },
            "visual_qa": {"enabled": False},
            "i18n_sync": {"enabled": False},
            "publish_channels": [],
        }
    return {
        "profile": "high_assurance",
        "require_clean_tree": True,
        "require_head_pinned_receipts": True,
        "formal_qa": {
            "enabled": True,
            "tier": "high_assurance",
            "require_cross_model_verifier": True,
            "commands": [],
        },
        "visual_qa": {"enabled": True},
        "i18n_sync": {"enabled": False},
        "publish_channels": [],
    }


def _validate_no_symlink_config_path(root: Path, rel_path: Path) -> Path:
    if rel_path.is_absolute() or ".." in rel_path.parts:
        raise epic_mod.CnsError(f"Refusing invalid config path {rel_path}")
    cur = root
    for part in rel_path.parts:
        if part in ("", "."):
            continue
        cur = cur / part
        if cur.is_symlink():
            raise epic_mod.CnsError(f"Refusing symlinked config path component: {cur}")
    resolved = cur.resolve()
    if resolved != root and not resolved.is_relative_to(root):
        raise epic_mod.CnsError(f"Refusing config path escaping repository root: {cur}")
    if cur.exists() and not cur.is_file():
        raise epic_mod.CnsError(f"Refusing non-regular config target: {cur}")
    return cur


def _str_list(val: Any, *, field_name: str) -> list[str]:
    if val is None:
        return []
    if not isinstance(val, (list, tuple)):
        raise epic_mod.CnsError(f"release_playbook.{field_name} must be a list of strings")
    out: list[str] = []
    for item in val:
        clean = str(item or "").strip()
        if clean:
            out.append(clean)
    return out


def load_release_playbook_config(
    repo_root: Path | str | None = None,
    *,
    cfg: Mapping[str, Any] | None = None,
    master_policy: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load and validate ``release_playbook:`` config with monotonic master-policy locks."""
    root = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    if cfg is not None:
        cfg_map: dict[str, Any] = dict(cfg)
    elif root is not None:
        cfg_map = cns_config.load_repo_config(repo_root=root)
    else:
        cfg_map = {}

    raw_pb = cfg_map.get("release_playbook")
    configured = "release_playbook" in cfg_map and raw_pb is not None
    if configured and not isinstance(raw_pb, Mapping):
        raise epic_mod.CnsError("release_playbook config in cns_repo_config.yaml must be a YAML mapping")
    raw_map: dict[str, Any] = dict(raw_pb) if isinstance(raw_pb, Mapping) else {}

    profile = _normalize_playbook_profile(str(raw_map.get("profile") or "standard")) if "profile" in raw_map and raw_map["profile"] is not None else "standard"
    out = build_release_playbook_block(profile)

    if "require_clean_tree" in raw_map and raw_map["require_clean_tree"] is not None:
        out["require_clean_tree"] = _coerce_bool(raw_map["require_clean_tree"], True)
    if "require_head_pinned_receipts" in raw_map and raw_map["require_head_pinned_receipts"] is not None:
        out["require_head_pinned_receipts"] = _coerce_bool(raw_map["require_head_pinned_receipts"], True)

    if "formal_qa" in raw_map and raw_map["formal_qa"] is not None:
        raw_fqa = raw_map["formal_qa"]
        if not isinstance(raw_fqa, Mapping):
            raise epic_mod.CnsError("release_playbook.formal_qa must be a YAML mapping")
        if "enabled" in raw_fqa and raw_fqa["enabled"] is not None:
            out["formal_qa"]["enabled"] = _coerce_bool(raw_fqa["enabled"], out["formal_qa"]["enabled"])
        if "tier" in raw_fqa and raw_fqa["tier"] is not None:
            tier_norm = str(raw_fqa["tier"]).strip().lower().replace("-", "_")
            if tier_norm not in RELEASE_FORMAL_QA_TIERS:
                raise epic_mod.CnsError(
                    f"Unsupported release_playbook.formal_qa.tier {raw_fqa['tier']!r}; expected one of {', '.join(RELEASE_FORMAL_QA_TIERS)}"
                )
            out["formal_qa"]["tier"] = tier_norm
        if "require_cross_model_verifier" in raw_fqa and raw_fqa["require_cross_model_verifier"] is not None:
            out["formal_qa"]["require_cross_model_verifier"] = _coerce_bool(
                raw_fqa["require_cross_model_verifier"], out["formal_qa"]["require_cross_model_verifier"]
            )
        if "commands" in raw_fqa:
            out["formal_qa"]["commands"] = _str_list(raw_fqa.get("commands"), field_name="formal_qa.commands")

    if "visual_qa" in raw_map and raw_map["visual_qa"] is not None:
        raw_vqa = raw_map["visual_qa"]
        if not isinstance(raw_vqa, Mapping):
            raise epic_mod.CnsError("release_playbook.visual_qa must be a YAML mapping")
        if "enabled" in raw_vqa and raw_vqa["enabled"] is not None:
            out["visual_qa"]["enabled"] = _coerce_bool(raw_vqa["enabled"], out["visual_qa"]["enabled"])

    if "i18n_sync" in raw_map and raw_map["i18n_sync"] is not None:
        raw_i18n = raw_map["i18n_sync"]
        if not isinstance(raw_i18n, Mapping):
            raise epic_mod.CnsError("release_playbook.i18n_sync must be a YAML mapping")
        if "enabled" in raw_i18n and raw_i18n["enabled"] is not None:
            out["i18n_sync"]["enabled"] = _coerce_bool(raw_i18n["enabled"], out["i18n_sync"]["enabled"])

    if "publish_channels" in raw_map:
        out["publish_channels"] = _str_list(raw_map.get("publish_channels"), field_name="publish_channels")

    sk_cfg = cns_config.load_skeptic_config(cfg_map)
    proof_cfg = cns_proof.load_pr_proof_config(cfg_map, repo_root=root)

    mp_raw: dict[str, Any] = cns_config._resolve_master_policy_for_clamp(
        dict(master_policy) if master_policy is not None else None
    )

    mp_sk = mp_raw.get("skeptic") if isinstance(mp_raw.get("skeptic"), Mapping) else {}
    mp_rp = mp_raw.get("release_playbook") if isinstance(mp_raw.get("release_playbook"), Mapping) else {}
    mp_rp_fqa = mp_rp.get("formal_qa") if isinstance(mp_rp.get("formal_qa"), Mapping) else {}

    eff_pol_cm_locked = False
    if root is not None and cns_orchestrator is not None:
        try:
            pol = cns_orchestrator.effective_policy(
                root,
                master_policy=dict(mp_raw),
                project_cfg=cfg_map,
            )
            if isinstance(pol, Mapping):
                eff_pol_cm_locked = "skeptic.require_different_model_family" in set(
                    pol.get("upstream_locked_true") or ()
                )
        except Exception:
            pass

    master_locked_fields: list[str] = []
    mp_prof_raw = mp_rp.get("profile")
    if mp_prof_raw is not None and str(mp_prof_raw).strip():
        mp_prof = _normalize_playbook_profile(str(mp_prof_raw))
        if _RELEASE_PLAYBOOK_PROFILE_RANK[mp_prof] > _RELEASE_PLAYBOOK_PROFILE_RANK[out["profile"]]:
            out["profile"] = mp_prof
            master_locked_fields.append("release_playbook.profile")
        if mp_prof == "high_assurance":
            out["require_clean_tree"] = True
            out["require_head_pinned_receipts"] = True
            out["formal_qa"]["enabled"] = True
            out["formal_qa"]["tier"] = "high_assurance"
            out["formal_qa"]["require_cross_model_verifier"] = True
            out["visual_qa"]["enabled"] = True
            master_locked_fields.extend(
                [
                    "release_playbook.require_clean_tree",
                    "release_playbook.require_head_pinned_receipts",
                    "release_playbook.formal_qa.enabled",
                    "release_playbook.formal_qa.tier",
                    "release_playbook.formal_qa.require_cross_model_verifier",
                    "release_playbook.visual_qa.enabled",
                ]
            )
        elif mp_prof == "standard":
            out["require_clean_tree"] = True
            out["require_head_pinned_receipts"] = True
            out["formal_qa"]["enabled"] = True
            if _RELEASE_FORMAL_QA_TIER_RANK.get(out["formal_qa"]["tier"], -1) < _RELEASE_FORMAL_QA_TIER_RANK["standard"]:
                out["formal_qa"]["tier"] = "standard"
            master_locked_fields.extend(
                [
                    "release_playbook.require_clean_tree",
                    "release_playbook.require_head_pinned_receipts",
                    "release_playbook.formal_qa.enabled",
                ]
            )
        else:
            out["require_clean_tree"] = True
            out["require_head_pinned_receipts"] = True

    if _coerce_bool(mp_rp.get("require_clean_tree"), False):
        out["require_clean_tree"] = True
        master_locked_fields.append("release_playbook.require_clean_tree")
    if _coerce_bool(mp_rp.get("require_head_pinned_receipts"), False):
        out["require_head_pinned_receipts"] = True
        master_locked_fields.append("release_playbook.require_head_pinned_receipts")
    if _coerce_bool(mp_rp_fqa.get("enabled"), False):
        out["formal_qa"]["enabled"] = True
        master_locked_fields.append("release_playbook.formal_qa.enabled")
    if mp_rp_fqa.get("tier") is not None and str(mp_rp_fqa.get("tier")).strip():
        mp_tier = str(mp_rp_fqa["tier"]).strip().lower().replace("-", "_")
        if mp_tier not in RELEASE_FORMAL_QA_TIERS:
            raise epic_mod.CnsError(
                f"Unsupported master_policy release_playbook.formal_qa.tier {mp_rp_fqa['tier']!r}; expected one of {', '.join(RELEASE_FORMAL_QA_TIERS)}"
            )
        if _RELEASE_FORMAL_QA_TIER_RANK[mp_tier] > _RELEASE_FORMAL_QA_TIER_RANK.get(out["formal_qa"]["tier"], -1):
            out["formal_qa"]["tier"] = mp_tier
            master_locked_fields.append("release_playbook.formal_qa.tier")
    if "commands" in mp_rp_fqa and mp_rp_fqa["commands"] is not None:
        for mp_cmd in _str_list(mp_rp_fqa.get("commands"), field_name="formal_qa.commands"):
            if mp_cmd not in out["formal_qa"]["commands"]:
                out["formal_qa"]["commands"].append(mp_cmd)
    for sub_k in ("visual_qa", "i18n_sync"):
        mp_sub = mp_rp.get(sub_k)
        if isinstance(mp_sub, Mapping) and _coerce_bool(mp_sub.get("enabled"), False):
            out[sub_k]["enabled"] = True
            master_locked_fields.append(f"release_playbook.{sub_k}.enabled")

    cm_from_master = bool(
        eff_pol_cm_locked
        or _coerce_bool(mp_sk.get("require_different_model_family"), False)
        or _coerce_bool(mp_raw.get("require_different_model_family"), False)
        or _coerce_bool(mp_rp_fqa.get("require_cross_model_verifier"), False)
    )
    if cm_from_master:
        out["formal_qa"]["require_cross_model_verifier"] = True
        master_locked_fields.append("release_playbook.formal_qa.require_cross_model_verifier")
    elif sk_cfg.get("require_different_model_family") or proof_cfg.get("require_cross_model"):
        out["formal_qa"]["require_cross_model_verifier"] = True

    out["configured"] = configured
    out["master_locked_fields"] = list(dict.fromkeys(master_locked_fields))
    return out


def init_release_playbook(
    repo_root: Path | str | None = None,
    *,
    profile: str = "standard",
    write: bool = False,
) -> dict[str, Any]:
    """Generate a ``release_playbook:`` block and optionally merge it atomically into ``eos/cns_repo_config.yaml``."""
    norm_profile = _normalize_playbook_profile(profile)
    root = (
        Path(repo_root).expanduser().resolve()
        if repo_root is not None
        else epic_mod._resolve_cli_repo_root(None)
    )
    block = build_release_playbook_block(norm_profile)
    snippet = yaml.safe_dump({"release_playbook": block}, sort_keys=False, allow_unicode=True)

    if (root / "cns").exists() or (root / "cns").is_symlink():
        rel_cfg = Path("cns") / "cns_repo_config.yaml"
    elif (root / "eos").exists() or (root / "eos").is_symlink():
        rel_cfg = Path("eos") / (
            "eos_repo_config.yaml"
            if (not (root / "eos" / "cns_repo_config.yaml").exists() and (root / "eos" / "eos_repo_config.yaml").exists())
            else "cns_repo_config.yaml"
        )
    else:
        rel_cfg = Path("cns") / "cns_repo_config.yaml"
    cfg_path = root / rel_cfg
    if write:
        cfg_path = _validate_no_symlink_config_path(root, rel_cfg)
        existing: dict[str, Any] = {}
        if cfg_path.exists():
            raw_text = cfg_path.read_text(encoding="utf-8")
            if raw_text.strip():
                loaded = yaml.safe_load(raw_text)
                if loaded is not None:
                    if not isinstance(loaded, dict):
                        raise epic_mod.CnsError(f"Expected YAML mapping in {cfg_path}")
                    existing = dict(loaded)
        merged = dict(existing)
        merged["release_playbook"] = block
        rendered = yaml.safe_dump(merged, sort_keys=False, allow_unicode=True)
        epic_mod.atomic_write_text(cfg_path, rendered, encoding="utf-8")
        cns_config.clear_module_hook_cache()

    return {
        "profile": norm_profile,
        "release_playbook": block,
        "yaml": snippet,
        "written": bool(write),
        "config_path": str(cfg_path),
    }


def _is_rel_card(card: Any) -> bool:
    return str(getattr(card, "stage", "") or "").upper() == "REL" or str(getattr(card, "id", "") or "").upper().startswith("REL-")


def _is_inc_card(card: Any) -> bool:
    return str(getattr(card, "stage", "") or "").upper() == "INC" or str(getattr(card, "id", "") or "").upper().startswith("INC-")


def _is_blocking_bug(card: Any) -> bool:
    if getattr(card, "error", None) or not getattr(card, "is_open", False):
        return False
    is_bug = (
        str(card.stage or "").upper() == "BUG"
        or str(card.id or "").upper().startswith("BUG-")
        or str(card.meta.get("kind") or "").lower() == "bug"
    )
    sev = str(card.meta.get("severity") or "").strip().upper()
    return is_bug and sev in _BLOCKING_BUG_SEV


def _is_blocking_incident(card: Any) -> bool:
    if getattr(card, "error", None) or not getattr(card, "is_open", False):
        return False
    if not _is_inc_card(card):
        return False
    inc_sev = str(card.meta.get("incident_severity") or "").strip().upper()
    core_sev = str(card.meta.get("severity") or "").strip().upper()
    return inc_sev in _BLOCKING_INC_SEV or core_sev in _BLOCKING_BUG_SEV


def _repo_epics(epic: Any) -> list[Any]:
    root = getattr(epic, "repo_root", None) or getattr(epic, "root", None)
    if root is None:
        return [epic]
    try:
        epics = epic_mod._iter_repo_epics_for_board(Path(root).resolve())
    except Exception:
        return [epic]
    seen = {Path(e.root).resolve() for e in epics}
    if Path(epic.root).resolve() not in seen:
        epics.insert(0, epic)
    return epics


def evaluate_release_gates(
    epic: Any,
    cards: dict[str, Any],
    rel_card: Any,
    *,
    exclude_private: bool = False,
    privacy_policy: Any = None,
) -> dict[str, Any]:
    """Compute gate-check status and blockers for a ``REL-*`` card."""
    blockers: list[str] = []
    warnings: list[str] = []

    priv_mod: Any = None
    priv_policy: Any = privacy_policy
    repo_root: Path | None = None
    if exclude_private:
        import cns_privacy as _eos_privacy  # noqa: PLC0415

        priv_mod = _eos_privacy
        raw_root = getattr(epic, "repo_root", None) or getattr(epic, "root", None)
        repo_root = Path(raw_root).expanduser().resolve() if raw_root is not None else Path.cwd().resolve()
        if priv_policy is None:
            priv_policy = priv_mod.load_privacy_policy(repo_root)

    def _card_is_private(card_obj: Any) -> bool:
        if not exclude_private or priv_mod is None or repo_root is None:
            return False
        return bool(
            priv_mod.card_matches_private_policy(
                card_meta=getattr(card_obj, "meta", None) or {},
                policy=priv_policy,
                repo_root=repo_root,
            )
        )

    visible_cards: dict[str, Any] = (
        {cid: c for cid, c in cards.items() if not _card_is_private(c)}
        if exclude_private
        else cards
    )

    epic_root_resolved = Path(epic.root).resolve()
    other_epics_cards: list[tuple[Any, dict[str, Any]]] = []
    epics_by_name: dict[str, tuple[Any, dict[str, Any]]] = {
        epic.name: (epic, visible_cards),
        epic_root_resolved.name: (epic, visible_cards),
    }
    raw_epics_by_name: dict[str, tuple[Any, dict[str, Any]]] = {
        epic.name: (epic, cards),
        epic_root_resolved.name: (epic, cards),
    }
    private_epic_names: set[str] = set()
    candidate_epics: list[Any] = list(_repo_epics(epic))
    if exclude_private and repo_root is not None:
        seen_cand = {Path(e.root).resolve() for e in candidate_epics}
        for snap_ep in _discover_snapshot_epics(repo_root):
            snap_res = Path(snap_ep.root).resolve()
            if snap_res not in seen_cand:
                seen_cand.add(snap_res)
                candidate_epics.append(snap_ep)
    for other_ep in candidate_epics:
        if Path(other_ep.root).resolve() == epic_root_resolved:
            continue
        raw_other_cards, _ = epic_mod.load_cards(other_ep)
        raw_epics_by_name.setdefault(other_ep.name, (other_ep, raw_other_cards))
        raw_epics_by_name.setdefault(Path(other_ep.root).name, (other_ep, raw_other_cards))
        if exclude_private and priv_mod is not None and repo_root is not None:
            if priv_mod.is_epic_in_private_stream(repo_root, other_ep.root, policy=priv_policy):
                private_epic_names.add(other_ep.name)
                private_epic_names.add(Path(other_ep.root).name)
                continue
        other_cards = (
            {cid: c for cid, c in raw_other_cards.items() if not _card_is_private(c)}
            if exclude_private
            else raw_other_cards
        )
        other_epics_cards.append((other_ep, other_cards))
        epics_by_name.setdefault(other_ep.name, (other_ep, other_cards))
        epics_by_name.setdefault(Path(other_ep.root).name, (other_ep, other_cards))

    follow = epic_mod.moved_follow(epic, visible_cards)
    for dep_id in rel_card.deps:
        if "/" in dep_id:
            target_ep_name, target_card_id = dep_id.split("/", 1)
            if exclude_private and target_ep_name in private_epic_names:
                raw_priv_entry = raw_epics_by_name.get(target_ep_name)
                if raw_priv_entry is not None and target_card_id in raw_priv_entry[1]:
                    if raw_priv_entry[1][target_card_id].status in ("done", "dropped"):
                        continue
                blockers.append("unresolved depends_on (private)")
                continue
            target_entry = epics_by_name.get(target_ep_name)
            if target_entry is None or target_card_id not in target_entry[1]:
                if exclude_private:
                    raw_entry = raw_epics_by_name.get(target_ep_name)
                    if raw_entry is not None and target_card_id in raw_entry[1]:
                        if raw_entry[1][target_card_id].status not in ("done", "dropped"):
                            blockers.append("unresolved depends_on (private)")
                        continue
                blockers.append(f"unresolved depends_on {dep_id!r} (missing card)")
                continue
            dep_ep, dep_cards = target_entry
            dep = dep_cards[target_card_id]
            if dep.status == "moved":
                eff = epic_mod.resolve_moved_to(dep_ep, dep.opt("moved_to"), dep.id).status
                if eff is None or eff in epic_mod.OPEN_STATUSES:
                    if exclude_private:
                        blockers.append(f"depends_on {dep_id} moved (unresolved)")
                    else:
                        blockers.append(f"depends_on {dep_id} moved to {dep.opt('moved_to')} (unresolved)")
            elif dep.status not in ("done", "dropped"):
                blockers.append(f"unresolved depends_on {dep_id} (status={dep.status})")
            continue

        if dep_id not in visible_cards:
            if exclude_private and dep_id in cards:
                priv_dep = cards[dep_id]
                if priv_dep.status not in ("done", "dropped"):
                    blockers.append("unresolved depends_on (private)")
            else:
                blockers.append(f"unresolved depends_on {dep_id!r} (missing card)")
            continue
        dep = visible_cards[dep_id]
        if dep.status == "moved":
            eff = follow.get(dep_id)
            if eff is None or eff in epic_mod.OPEN_STATUSES:
                if exclude_private:
                    blockers.append(f"depends_on {dep_id} moved (unresolved)")
                else:
                    blockers.append(f"depends_on {dep_id} moved to {dep.opt('moved_to')} (unresolved)")
        elif dep.status not in ("done", "dropped"):
            blockers.append(f"unresolved depends_on {dep_id} (status={dep.status})")

    if not str(rel_card.meta.get("rollback_plan") or "").strip():
        blockers.append("missing rollback_plan")

    if not str(rel_card.meta.get("release_tag") or "").strip():
        warnings.append("release_tag is not set")
    if not rel_card.lst("release_gates"):
        warnings.append("release_gates list is empty")

    # Check open P0/P1 bugs and open SEV0/SEV1 incidents in this epic and across repo epics.
    open_bugs: list[str] = []
    open_incs: list[str] = []
    seen_cards: set[tuple[str, str]] = set()

    for c in visible_cards.values():
        seen_cards.add((epic.name, c.id))
        if _is_blocking_bug(c):
            open_bugs.append(f"{c.id} ({c.meta.get('severity')}, {c.status})")
        if _is_blocking_incident(c):
            sev = c.meta.get("incident_severity") or c.meta.get("severity")
            open_incs.append(f"{c.id} ({sev}, {c.status})")

    for other_ep, other_cards in other_epics_cards:
        for c in other_cards.values():
            if (other_ep.name, c.id) in seen_cards:
                continue
            if _is_blocking_bug(c):
                open_bugs.append(f"{other_ep.name}/{c.id} ({c.meta.get('severity')}, {c.status})")
            if _is_blocking_incident(c):
                sev = c.meta.get("incident_severity") or c.meta.get("severity")
                open_incs.append(f"{other_ep.name}/{c.id} ({sev}, {c.status})")

    for bug_desc in sorted(open_bugs):
        blockers.append(f"open blocking bug: {bug_desc}")
    for inc_desc in sorted(open_incs):
        blockers.append(f"open blocking incident: {inc_desc}")

    return {
        "epic": epic.name,
        "id": rel_card.id,
        "title": rel_card.title,
        "status": rel_card.status,
        "release_tag": rel_card.opt("release_tag"),
        "previous_tag": rel_card.opt("previous_tag"),
        "release_gates": rel_card.lst("release_gates"),
        "rollback_plan": rel_card.opt("rollback_plan"),
        "ready": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
    }


def validate(epic: Any, cards: dict[str, Any], rep: Any) -> None:
    """Enforce release gate invariants for ``REL-*`` and postmortem linkage for ``INC-*``."""
    repo_root = getattr(epic, "repo_root", None) or getattr(epic, "root", None)
    if repo_root is not None:
        cfg_map = cns_config.load_repo_config(repo_root=Path(repo_root).expanduser().resolve())
        if "release_playbook" in cfg_map and cfg_map["release_playbook"] is not None:
            try:
                load_release_playbook_config(repo_root, cfg=cfg_map)
            except epic_mod.CnsError as exc:
                rep.errors.append(f"releases: {exc}")

    for c in cards.values():
        if getattr(c, "error", None):
            continue
        if _is_rel_card(c):
            gate_res = evaluate_release_gates(epic, cards, c)
            if c.status == "done":
                for b in gate_res["blockers"]:
                    rep.errors.append(f"releases: {c.id}: cannot mark release done ({b})")
            elif c.is_open:
                for b in gate_res["blockers"]:
                    rep.warnings.append(f"releases: {c.id}: release gate blocker ({b})")
        elif _is_inc_card(c):
            if c.status == "done":
                rcc = str(c.meta.get("root_cause_card") or "").strip()
                actions = c.lst("action_items")
                if not rcc and not actions:
                    rep.errors.append(
                        f"releases: {c.id}: closed incident (done) must link root_cause_card or non-empty action_items"
                    )
                if rcc and "/" not in rcc and rcc not in cards:
                    rep.errors.append(
                        f"releases: {c.id}: root_cause_card {rcc!r} does not exist in {epic.name}"
                    )


def _resolve_epic_arg(root: Path, epic_path: str | Path) -> Any:
    raw = Path(epic_path).expanduser()
    cand = raw if raw.is_absolute() else (root / raw)
    if cand.exists():
        return epic_mod.load_epic(cand)
    return epic_mod.load_epic(raw)


def _resolve_release_targets(
    root: Path,
    *,
    epic_path: str | Path | None = None,
    card_id: str | None = None,
) -> list[tuple[Any, dict[str, Any], Any]]:
    clean_card_id = str(card_id or "").strip() or None
    if epic_path is not None:
        ep = _resolve_epic_arg(root, epic_path)
        cards, load_errs = epic_mod.load_cards(ep)
        if load_errs:
            raise epic_mod.CnsError("; ".join(load_errs))
        if clean_card_id is not None:
            if clean_card_id not in cards:
                raise epic_mod.CnsError(f"Release card {clean_card_id!r} not found in {ep.name}")
            return [(ep, cards, cards[clean_card_id])]
        rel_cards = [cards[cid] for cid in sorted(cards) if not getattr(cards[cid], "error", None) and _is_rel_card(cards[cid])]
        if not rel_cards:
            raise epic_mod.CnsError(f"No REL-* release card found in {ep.name}")
        return [(ep, cards, c) for c in rel_cards]

    epics = epic_mod._iter_repo_epics_for_board(root)
    if clean_card_id is not None:
        if "/" in clean_card_id:
            target_ep_name, target_cid = clean_card_id.split("/", 1)
            for ep in epics:
                if ep.name == target_ep_name or Path(ep.root).name == target_ep_name:
                    cards, load_errs = epic_mod.load_cards(ep)
                    if load_errs:
                        raise epic_mod.CnsError("; ".join(load_errs))
                    if target_cid not in cards:
                        raise epic_mod.CnsError(f"Release card {clean_card_id!r} not found in {ep.name}")
                    return [(ep, cards, cards[target_cid])]
            raise epic_mod.CnsError(f"Epic for release card {clean_card_id!r} not found in {root}")
        matches: list[tuple[Any, dict[str, Any], Any]] = []
        for ep in epics:
            cards, load_errs = epic_mod.load_cards(ep)
            if load_errs:
                raise epic_mod.CnsError("; ".join(load_errs))
            if clean_card_id in cards:
                matches.append((ep, cards, cards[clean_card_id]))
        if not matches:
            raise epic_mod.CnsError(f"Release card {clean_card_id!r} not found in repository {root}")
        if len(matches) > 1:
            epic_names = ", ".join(m[0].name for m in matches)
            raise epic_mod.CnsError(
                f"Release card {clean_card_id!r} matches multiple epics ({epic_names}); pass --epic"
            )
        return matches

    all_targets: list[tuple[Any, dict[str, Any], Any]] = []
    for ep in epics:
        cards, load_errs = epic_mod.load_cards(ep)
        if load_errs:
            raise epic_mod.CnsError("; ".join(load_errs))
        for cid in sorted(cards):
            c = cards[cid]
            if not getattr(c, "error", None) and _is_rel_card(c):
                all_targets.append((ep, cards, c))
    if not all_targets:
        raise epic_mod.CnsError(f"No REL-* release card found in repository {root}")
    return all_targets


def _is_dirty_tree_reason(reason: str) -> bool:
    low = reason.lower()
    return "working tree is dirty" in low or "git status check failed" in low


def _is_receipt_or_drift_reason(reason: str) -> bool:
    low = reason.lower()
    return any(
        tok in low
        for tok in (
            "verification receipt",
            "missing evidence",
            "sha-256",
            "receipt ",
            "git head",
            "changed after verify",
            "changed after receipt",
            "missing owned files",
            "not an ancestor",
            "unable to resolve current git head",
            "unable to resolve git head",
        )
    )


def run_release_gate_check(
    repo_root: Path | str,
    *,
    epic_path: str | Path | None = None,
    card_id: str | None = None,
    require_cross_model: bool | None = None,
    _respect_legacy_unconfigured: bool = False,
) -> dict[str, Any]:
    """Run full HEAD-pinned Formal QA & release readiness gate check on ``REL-*`` card(s).

    Consumes ``cns_proof.check_receipt_head_freshness(...)`` directly and evaluates the
    pure 64-state ``evaluate_release_formal_qa_gate(...)`` decision matrix while honoring
    ``~/.eos/master_policy.yaml`` monotonic locks.
    """
    root = Path(repo_root).expanduser().resolve()
    pb = load_release_playbook_config(root)
    eff_require_cm = bool(pb["formal_qa"]["require_cross_model_verifier"] or (require_cross_model is True))

    legacy_mode = bool(
        _respect_legacy_unconfigured
        and not pb["configured"]
        and not pb["master_locked_fields"]
        and require_cross_model is None
        and not pb["formal_qa"]["require_cross_model_verifier"]
    )

    targets = _resolve_release_targets(root, epic_path=epic_path, card_id=card_id)
    card_results: list[dict[str, Any]] = []

    for ep, cards, rel_card in targets:
        base = evaluate_release_gates(ep, cards, rel_card)
        blockers = list(base["blockers"])
        warnings = list(base["warnings"])
        rollback_present = bool(str(rel_card.meta.get("rollback_plan") or "").strip())
        deps_bugs_clear = not any(b != "missing rollback_plan" for b in blockers)

        if legacy_mode:
            decision = (
                "allow_release"
                if base["ready"]
                else ("deny_open_blockers_or_bugs" if not deps_bugs_clear else "deny_missing_rollback_plan")
            )
            card_results.append(
                {
                    **base,
                    "ok": bool(base["ready"]),
                    "gate_decision": decision,
                    "gates": {
                        "deps_bugs_clear": deps_bugs_clear,
                        "rollback_present": rollback_present,
                        "tree_clean": None,
                        "receipt_sha_valid": None,
                        "head_matches": None,
                        "cross_model_ok": None,
                    },
                    "freshness": None,
                    "playbook": pb,
                    "playbook_configured": bool(pb["configured"]),
                    "mode": "legacy",
                }
            )
            continue

        freshness = cns_proof.check_receipt_head_freshness(
            root,
            rel_card.path,
            require_cross_model=eff_require_cm,
            strict_head=True,
        )
        tree_clean = bool(freshness.get("tree_clean")) if pb["require_clean_tree"] else True
        receipt_sha_valid = bool(freshness.get("receipt_sha_valid")) if pb["require_head_pinned_receipts"] else True
        head_matches = bool(freshness.get("head_matches")) if pb["require_head_pinned_receipts"] else True
        cross_model_ok = bool(freshness.get("cross_model_ok"))

        decision = evaluate_release_formal_qa_gate(
            deps_bugs_clear,
            rollback_present,
            tree_clean,
            receipt_sha_valid,
            head_matches,
            cross_model_ok,
        )

        seen_blockers = set(blockers)
        seen_warnings = set(warnings)
        for reason in freshness.get("reasons") or []:
            if not pb["require_clean_tree"] and _is_dirty_tree_reason(reason):
                if reason not in seen_warnings:
                    warnings.append(reason)
                    seen_warnings.add(reason)
                continue
            if not pb["require_head_pinned_receipts"] and _is_receipt_or_drift_reason(reason):
                if reason not in seen_warnings:
                    warnings.append(reason)
                    seen_warnings.add(reason)
                continue
            if reason not in seen_blockers:
                blockers.append(reason)
                seen_blockers.add(reason)

        if decision != "allow_release" and decision not in seen_blockers and not blockers:
            blockers.append(decision)

        ready = decision == "allow_release" and len(blockers) == 0
        card_results.append(
            {
                **base,
                "ready": ready,
                "ok": ready,
                "gate_decision": decision,
                "gates": {
                    "deps_bugs_clear": deps_bugs_clear,
                    "rollback_present": rollback_present,
                    "tree_clean": tree_clean,
                    "receipt_sha_valid": receipt_sha_valid,
                    "head_matches": head_matches,
                    "cross_model_ok": cross_model_ok,
                },
                "freshness": freshness,
                "playbook": pb,
                "playbook_configured": bool(pb["configured"]),
                "mode": "playbook",
                "blockers": blockers,
                "warnings": warnings,
            }
        )

    if len(card_results) == 1:
        single = dict(card_results[0])
        single["results"] = card_results
        return single

    all_ready = all(r["ready"] for r in card_results)
    first_denial = next((r["gate_decision"] for r in card_results if r["gate_decision"] != "allow_release"), "allow_release")
    agg_blockers: list[str] = []
    agg_warnings: list[str] = []
    for r in card_results:
        for b in r["blockers"]:
            agg_blockers.append(f"{r['epic']}/{r['id']}: {b}")
        for w in r["warnings"]:
            agg_warnings.append(f"{r['epic']}/{r['id']}: {w}")

    return {
        "epic": ",".join(dict.fromkeys(r["epic"] for r in card_results)),
        "id": ",".join(r["id"] for r in card_results),
        "title": f"{len(card_results)} release cards",
        "status": "mixed",
        "release_tag": None,
        "previous_tag": None,
        "release_gates": [],
        "rollback_plan": None,
        "ready": all_ready,
        "ok": all_ready,
        "gate_decision": first_denial,
        "playbook": pb,
        "playbook_configured": bool(pb["configured"]),
        "mode": card_results[0]["mode"],
        "blockers": agg_blockers,
        "warnings": agg_warnings,
        "results": card_results,
    }


def _validate_git_ref(ref: str) -> str:
    clean = str(ref or "").strip()
    if not clean or clean.startswith("-") or any(ch.isspace() for ch in clean) or "\x00" in clean:
        raise epic_mod.CnsError(f"Invalid git ref/tag {ref!r}")
    return clean


def _git_changed_files_since(repo_root: Path, since_ref: str) -> set[str]:
    clean_ref = _validate_git_ref(since_ref)
    verify = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", "--quiet", f"{clean_ref}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if verify.returncode != 0:
        raise epic_mod.CnsError(f"Git ref/tag {clean_ref!r} not found in {repo_root}")
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "--name-only", f"{clean_ref}..HEAD", "--"],
        capture_output=True,
        text=True,
        check=False,
    )
    changed: set[str] = set()
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            clean = line.strip()
            if clean:
                changed.add(clean)
    # Include dirty/untracked local files so unreleased working-tree cards also show up cleanly.
    st = subprocess.run(
        ["git", "-C", str(repo_root), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=False,
    )
    if st.returncode == 0:
        for line in st.stdout.splitlines():
            if len(line) > 3:
                path_part = line[3:].strip().split(" -> ")[-1].strip()
                if path_part:
                    changed.add(path_part)
    return changed


def _git_tag_date(repo_root: Path, ref: str) -> str | None:
    clean_ref = _validate_git_ref(ref)
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "log", "-1", "--format=%cs", clean_ref, "--"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return None


def draft_changelog(
    repo_root: Path,
    *,
    tag: str,
    since: str | None = None,
    epic_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate a structured Markdown changelog draft from ``done`` cards and decisions since ``since``."""
    root = repo_root.resolve()
    changed_files: set[str] | None = None
    since_date: str | None = None
    if since:
        changed_files = _git_changed_files_since(root, since)
        since_date = _git_tag_date(root, since)

    epics = [epic_mod.load_epic(epic_path)] if epic_path is not None else epic_mod._iter_repo_epics_for_board(root)
    sections: dict[str, list[dict[str, str]]] = {
        "features": [],
        "fixes": [],
        "incidents": [],
        "experiments": [],
        "releases": [],
    }
    decisions_out: list[dict[str, str]] = []

    for ep in epics:
        cards, _ = epic_mod.load_cards(ep)
        for c in cards.values():
            if c.error or c.status != "done":
                continue
            try:
                rel_posix = Path(c.path).resolve().relative_to(root).as_posix()
            except ValueError:
                rel_posix = c.path.name
            if changed_files is not None and rel_posix not in changed_files:
                continue
            item = {"epic": ep.name, "id": c.id, "title": c.title, "stage": c.stage}
            st = str(c.stage or "").upper()
            if st == "BUG" or str(c.meta.get("kind") or "").lower() == "bug":
                sections["fixes"].append(item)
            elif st == "INC":
                sections["incidents"].append(item)
            elif st == "EXP":
                sections["experiments"].append(item)
            elif st == "REL":
                sections["releases"].append(item)
            else:
                sections["features"].append(item)

        decs, _ = epic_mod.load_decisions(ep)
        dec_path = ep.eos / "DECISIONS.md"
        try:
            dec_rel = dec_path.resolve().relative_to(root).as_posix()
        except ValueError:
            dec_rel = "DECISIONS.md"
        for d in decs:
            if since_date is not None:
                d_date = str(d.date or "")[:10]
                if d_date and d_date < since_date and (changed_files is None or dec_rel not in changed_files):
                    continue
            decisions_out.append({"epic": ep.name, "id": d.id, "title": d.title, "date": d.date})

    lines = [f"# Changelog — {tag}", ""]
    if since:
        lines.append(f"Changes since `{since}`:")
        lines.append("")

    labels = (
        ("features", "Features & Engineering"),
        ("fixes", "Bug Fixes"),
        ("incidents", "Incidents & Hardening"),
        ("experiments", "Experiments"),
        ("releases", "Release Tracking"),
    )
    for key, heading in labels:
        items = sections[key]
        if not items:
            continue
        lines.append(f"## {heading}")
        lines.append("")
        for it in items:
            lines.append(f"- **{it['epic']}/{it['id']}** — {it['title']}")
        lines.append("")

    if decisions_out:
        lines.append("## Decisions")
        lines.append("")
        for d in decisions_out:
            lines.append(f"- **{d['epic']}/{d['id']}** — {d['title']}")
        lines.append("")

    if not any(sections.values()) and not decisions_out:
        lines.append("_No completed cards or decisions matched this release window._")
        lines.append("")

    markdown = "\n".join(lines).rstrip() + "\n"
    return {
        "tag": tag,
        "since": since,
        "sections": sections,
        "decisions": decisions_out,
        "markdown": markdown,
    }


def generate_postmortem(epic_path: str | Path, inc_id: str) -> dict[str, Any]:
    """Generate a blameless postmortem report from an ``INC-*`` card."""
    ep = epic_mod.load_epic(epic_path)
    cards, load_errs = epic_mod.load_cards(ep)
    if load_errs:
        raise epic_mod.CnsError("; ".join(load_errs))
    if inc_id not in cards:
        raise epic_mod.CnsError(f"Incident card {inc_id!r} not found in {ep.name}")
    card = cards[inc_id]
    sev = card.opt("incident_severity") or card.opt("severity") or "UNSPECIFIED"
    rcc = card.opt("root_cause_card") or "(unlinked)"
    actions = card.lst("action_items")
    scope = (epic_mod.section_text(card.body, "Scope") or "").strip()
    history = (epic_mod.section_text(card.body, "History") or "").strip()
    key_facts = (epic_mod.section_text(card.body, "Key facts") or "").strip()

    lines = [
        f"# Postmortem — {card.id}: {card.title}",
        "",
        f"- **Epic:** `{ep.name}`",
        f"- **Severity:** `{sev}`",
        f"- **Status:** `{card.status}`",
        f"- **Root Cause Card:** `{rcc}`",
        f"- **Decisions:** {', '.join(card.lst('decisions')) or 'none'}",
        "",
        "## Summary & Impact",
        "",
        scope or "_No summary recorded._",
        "",
        "## Timeline",
        "",
        history or "_No timeline entries recorded._",
        "",
        "## Root Cause & Key Facts",
        "",
        key_facts or "_No key facts recorded._",
        "",
        "## Preventive Action Items",
        "",
    ]
    if actions:
        for item in actions:
            lines.append(f"- [ ] {item}")
    else:
        lines.append("- _None recorded yet._")
    lines.append("")

    return {
        "epic": ep.name,
        "id": card.id,
        "title": card.title,
        "severity": sev,
        "status": card.status,
        "root_cause_card": card.opt("root_cause_card"),
        "action_items": actions,
        "markdown": "\n".join(lines),
    }


def _discover_snapshot_epics(root: Path) -> list[Any]:
    """Discover board epics plus any configured stream epics (including private streams)."""
    epics = list(epic_mod._iter_repo_epics_for_board(root))
    seen: set[Path] = {ep.root.resolve() for ep in epics}
    try:
        import streams as streams_mod  # noqa: E402
    except ImportError:
        return epics
    _cfg, configured = streams_mod._resolve_configured_streams(root)
    for st in configured:
        kind = str(st.get("kind") or "").strip().lower()
        rel_path = str(st.get("path") or "").strip()
        if kind not in {"cns_epics", "epics_dir"} or not rel_path:
            continue
        base_dir = (root / rel_path).resolve()
        if not base_dir.is_dir():
            continue
        for ep_dir in streams_mod._discover_epic_dirs(base_dir):
            resolved = ep_dir.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                epics.append(epic_mod.load_epic(resolved))
            except epic_mod.CnsError:
                pass
    return epics


def site_snapshot(repo_root: Any, exclude_private: bool = False) -> dict[str, Any]:
    """Return strictly JSON-primitive Dashboard projection for ``snapshot['modules']['releases']``."""
    root = Path(repo_root).expanduser().resolve()
    epics = _discover_snapshot_epics(root)
    releases: list[dict[str, Any]] = []
    incidents: list[dict[str, Any]] = []
    blocking_bugs: list[dict[str, Any]] = []

    priv_policy = None
    if exclude_private:
        import cns_privacy  # noqa: PLC0415

        priv_policy = cns_privacy.load_privacy_policy(root)

    for ep in epics:
        if exclude_private and cns_privacy.is_epic_in_private_stream(root, ep.root, policy=priv_policy):
            continue
        cards, _ = epic_mod.load_cards(ep)
        for c in cards.values():
            if c.error:
                continue
            if exclude_private and cns_privacy.card_matches_private_policy(
                card_meta=c.meta,
                policy=priv_policy,
                repo_root=root,
            ):
                continue
            if _is_rel_card(c):
                releases.append(
                    evaluate_release_gates(
                        ep,
                        cards,
                        c,
                        exclude_private=exclude_private,
                        privacy_policy=priv_policy,
                    )
                )
            elif _is_inc_card(c):
                incidents.append(
                    {
                        "epic": ep.name,
                        "id": c.id,
                        "title": c.title,
                        "status": c.status,
                        "incident_severity": c.opt("incident_severity") or c.opt("severity"),
                        "root_cause_card": c.opt("root_cause_card"),
                        "action_items": c.lst("action_items"),
                    }
                )
            elif _is_blocking_bug(c):
                blocking_bugs.append(
                    {
                        "epic": ep.name,
                        "id": c.id,
                        "title": c.title,
                        "status": c.status,
                        "severity": c.opt("severity"),
                    }
                )

    return {
        "summary": {
            "releases": len(releases),
            "ready_releases": sum(1 for r in releases if r["ready"]),
            "incidents": len(incidents),
            "open_sev0_sev1": sum(
                1 for i in incidents if i["status"] in epic_mod.OPEN_STATUSES and str(i.get("incident_severity") or "").upper() in _BLOCKING_INC_SEV
            ),
            "open_p0_p1_bugs": len(blocking_bugs),
        },
        "releases": releases,
        "incidents": incidents,
        "open_p0_p1_bugs": blocking_bugs,
    }


def _handle_rel_draft(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = epic_mod._resolve_cli_repo_root(getattr(args, "repo", None))
    res = draft_changelog(repo_root, tag=args.tag, since=args.since, epic_path=args.epic)
    if args.out is not None:
        out_path = args.out if args.out.is_absolute() else (repo_root / args.out)
        epic_mod.atomic_write_text(out_path, res["markdown"], encoding="utf-8")
        res["written_path"] = str(out_path)
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(res["markdown"], end="")
    return 0


def _handle_rel_init_playbook(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = epic_mod._resolve_cli_repo_root(getattr(args, "repo", None))
    res = init_release_playbook(repo_root, profile=args.profile, write=bool(args.write))
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        if res["written"]:
            print(f"Wrote release_playbook (profile={res['profile']}) to {res['config_path']}")
        print(res["yaml"], end="")
    return 0


def _handle_rel_gate_check(args: argparse.Namespace, _epic_mod: Any) -> int:
    pos_id = getattr(args, "rel_id", None)
    flag_id = getattr(args, "card_id", None)
    if pos_id and flag_id and pos_id != flag_id:
        raise epic_mod.CnsError(f"Conflicting card IDs provided: {pos_id!r} vs --card {flag_id!r}")
    target_card_id = flag_id or pos_id

    repo_arg = getattr(args, "repo", None)
    epic_arg = getattr(args, "epic", None)
    if repo_arg is not None:
        repo_root = epic_mod._resolve_cli_repo_root(repo_arg)
    elif epic_arg is not None:
        ep_cand = epic_mod.load_epic(epic_arg)
        repo_root = (ep_cand.repo_root or epic_mod._resolve_cli_repo_root(None)).resolve()
    else:
        repo_root = epic_mod._resolve_cli_repo_root(None)

    req_cm = getattr(args, "require_cross_model", None)
    strict_pb = bool(getattr(args, "strict_playbook", False))
    res = run_release_gate_check(
        repo_root,
        epic_path=epic_arg,
        card_id=target_card_id,
        require_cross_model=req_cm,
        _respect_legacy_unconfigured=not strict_pb,
    )
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        state = "READY" if res["ready"] else "BLOCKED"
        print(
            f"gate-check {res['epic']}/{res['id']} ({res['release_tag'] or 'untagged'}): "
            f"{state} [{res['gate_decision']}]"
        )
        for b in res["blockers"]:
            print(f"  BLOCKER: {b}")
        for w in res["warnings"]:
            print(f"  WARN:    {w}")
    return 0 if res["ready"] else 1


def _handle_rel_postmortem(args: argparse.Namespace, _epic_mod: Any) -> int:
    res = generate_postmortem(args.epic, args.inc_id)
    if args.out is not None:
        ep = epic_mod.load_epic(args.epic)
        repo_root = (ep.repo_root or ep.root).resolve()
        out_path = args.out if args.out.is_absolute() else (repo_root / args.out)
        epic_mod.atomic_write_text(out_path, res["markdown"], encoding="utf-8")
        res["written_path"] = str(out_path)
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(res["markdown"], end="")
    return 0


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py rel draft | init-playbook | gate-check | postmortem`` (preserving core ``epic.py release``)."""
    rel_p = subparsers.add_parser("rel", help="release engineering: draft changelogs, release playbooks, gate checks, and postmortems")
    rel_sub = rel_p.add_subparsers(dest="rel_cmd", required=True)

    dr = rel_sub.add_parser("draft", help="generate a CHANGELOG.md draft from done cards and decisions")
    dr.add_argument("--tag", required=True, help="target release tag (e.g. v1.0.0)")
    dr.add_argument("--since", default=None, help="previous git tag/ref to diff against")
    dr.add_argument("--epic", type=Path, default=None, help="optional single epic folder filter")
    dr.add_argument("--repo", type=Path, default=None, help="repository root")
    dr.add_argument("--out", type=Path, default=None, help="optional output Markdown file path")
    dr.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    dr.set_defaults(_module_handler=_handle_rel_draft)

    ip = rel_sub.add_parser("init-playbook", help="generate or write a customizable release_playbook configuration")
    ip.add_argument(
        "--profile",
        default="standard",
        choices=("minimal", "standard", "high-assurance", "high_assurance"),
        help="release playbook profile (default: standard)",
    )
    ip.add_argument("--write", action="store_true", help="atomically merge release_playbook into eos/cns_repo_config.yaml")
    ip.add_argument("--repo", type=Path, default=None, help="repository root")
    ip.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    ip.set_defaults(_module_handler=_handle_rel_init_playbook)

    gc = rel_sub.add_parser("gate-check", help="run mandatory pre-release and HEAD-pinned formal QA checks on REL-* card(s)")
    gc.add_argument("rel_id", nargs="?", default=None, help="optional REL-* card ID")
    gc.add_argument("--card", dest="card_id", default=None, help="REL-* card ID")
    gc.add_argument("--epic", type=Path, default=None, help="optional single epic folder")
    gc.add_argument("--repo", type=Path, default=None, help="repository root")
    gc.add_argument(
        "--require-cross-model",
        dest="require_cross_model",
        action="store_true",
        default=None,
        help="require independent Writer != Auditor cross-model verification",
    )
    gc.add_argument(
        "--strict-playbook",
        dest="strict_playbook",
        action="store_true",
        help="enforce HEAD-pinned formal QA gates even if release_playbook is not yet configured in cns_repo_config.yaml",
    )
    gc.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    gc.set_defaults(_module_handler=_handle_rel_gate_check)

    pm = rel_sub.add_parser("postmortem", parents=[common_parent], help="generate a blameless postmortem report from an INC-* card")
    pm.add_argument("inc_id", help="INC-* card ID")
    pm.add_argument("--out", type=Path, default=None, help="optional output Markdown file path")
    pm.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    pm.set_defaults(_module_handler=_handle_rel_postmortem)
