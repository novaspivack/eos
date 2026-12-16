"""Comprehensive tests for SwarmCNS v2.4.0 Two-Tier Preflight Coherence Gate (EPIC_039_PFL/S1-02)."""

from __future__ import annotations

import ast
import itertools
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (str(ROOT), str(FRAMEWORK)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_mcp  # noqa: E402
import cns_preflight  # noqa: E402
import epic as epic_mod  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str | None = None,
    status: str = "todo",
    stage: str | None = None,
    owns_paths: list[str] | None = None,
    reads_paths: list[str] | None = None,
    depends_on: list[str] | None = None,
    shared_additive_paths: list[str] | None = None,
    awaiting: str = "",
    quarantine: bool = False,
    fast_filed: bool = False,
    review_status: str = "reviewed",
    visibility: str | None = None,
    private: bool = False,
    specs: list[str] | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, Any] | None = None,
    acceptance: str | None = None,
) -> Path:
    work_dir = ep_dir / "_cns" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    cstage = stage or (card_id.split("-", 1)[0] if "-" in card_id else "S1")
    meta: dict[str, Any] = {
        "id": card_id,
        "title": title or f"Card {card_id}",
        "status": status,
        "stage": cstage,
        "review_status": review_status,
    }
    if owns_paths is not None:
        meta["owns_paths"] = owns_paths
    if reads_paths is not None:
        meta["reads_paths"] = reads_paths
    if depends_on is not None:
        meta["depends_on"] = depends_on
    if shared_additive_paths is not None:
        meta["shared_additive_paths"] = shared_additive_paths
    if awaiting:
        meta["awaiting"] = awaiting
    if quarantine:
        meta["quarantine"] = True
    if fast_filed:
        meta["fast_filed"] = True
    if visibility is not None:
        meta["visibility"] = visibility
    if private:
        meta["private"] = True
    if specs is not None:
        meta["specs"] = specs
    if evidence is not None:
        meta["evidence"] = evidence
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes

    acc_body = (
        acceptance
        if acceptance is not None
        else f"- {card_id} unit and integration checks pass cleanly."
    )
    content = (
        "---\n"
        + yaml.safe_dump(meta, sort_keys=False)
        + "---\n\n"
        + f"# {card_id}: {meta['title']}\n\n"
        + "## Scope\nImplement scoped deliverable.\n\n"
        + f"## Acceptance\n{acc_body}\n"
    )
    path = work_dir / f"{card_id}.md"
    path.write_text(content, encoding="utf-8")
    return path


def _write_epic(
    repo: Path,
    rel_dir: str,
    epic_id: str,
    *,
    status: str = "active",
    private: bool = False,
    visibility: str | None = None,
    depends_on: list[str] | None = None,
    shared_additive_paths: list[str] | None = None,
) -> Path:
    ep_dir = repo / rel_dir
    meta_dir = ep_dir / "_cns"
    (meta_dir / "work").mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": epic_id,
        "title": f"Epic {epic_id}",
        "status": status,
    }
    if private:
        meta["private"] = True
    if visibility is not None:
        meta["visibility"] = visibility
    if depends_on is not None:
        meta["depends_on"] = depends_on
    if shared_additive_paths is not None:
        meta["shared_additive_paths"] = shared_additive_paths
    (meta_dir / "EPIC.md").write_text(
        "---\n" + yaml.safe_dump(meta, sort_keys=False) + "---\n\n# " + epic_id + "\n",
        encoding="utf-8",
    )
    return ep_dir


def _init_repo(tmp_path: Path, name: str = "preflight_repo", *, cfg_extra: dict[str, Any] | None = None) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    (repo / ".git").mkdir(exist_ok=True)
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\ninternal/private/\n", encoding="utf-8")
    (repo / "cns").mkdir(exist_ok=True)
    cfg: dict[str, Any] = {
        "schema_version": 1,
        "privacy": {"repo_posture": "private_may_publish"},
    }
    if cfg_extra:
        cfg.update(cfg_extra)
    (repo / "cns" / "cns_repo_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return repo


# ---------------------------------------------------------------------------
# 1. Static AST Hygiene (Zero Network, Zero Subprocess, Zero Silent Except)
# ---------------------------------------------------------------------------


def test_cns_preflight_static_ast_hygiene() -> None:
    src_path = FRAMEWORK / "cns_preflight.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
    banned = {
        "subprocess",
        "urllib",
        "http",
        "socket",
        "ssl",
        "requests",
        "httpx",
        "aiohttp",
        "ftplib",
        "smtplib",
        "modules",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                assert top not in banned, f"Forbidden import in cns_preflight.py: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".", 1)[0]
            assert top not in banned, f"Forbidden from-import in cns_preflight.py: {node.module}"
        elif isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                if node.type is None or (isinstance(node.type, ast.Name) and node.type.id == "Exception"):
                    pytest.fail(f"Silent broad except...pass at line {node.lineno}")


# ---------------------------------------------------------------------------
# 2. Exhaustive 256-State Lean-4 #74 Gate Matrix
# ---------------------------------------------------------------------------


def test_evaluate_preflight_gate_exhaustive_256_states() -> None:
    seen_decisions: set[str] = set()
    combos = list(itertools.product([False, True], repeat=8))
    assert len(combos) == 256

    for (
        privacy_partition_ok,
        preflight_enabled,
        skip_requested,
        force_requested,
        has_valid_receipt,
        has_hard_blocker,
        has_warning,
        block_on_warnings,
    ) in combos:
        res = cns_preflight.evaluate_preflight_gate(
            privacy_partition_ok,
            preflight_enabled,
            skip_requested,
            force_requested,
            has_valid_receipt,
            has_hard_blocker,
            has_warning,
            block_on_warnings,
        )
        seen_decisions.add(res["decision"])

        if not privacy_partition_ok:
            assert res == {"decision": "deny_privacy_partition_error", "allow": False, "exit_code": 2}
        elif not preflight_enabled:
            assert res == {"decision": "allow_preflight_off", "allow": True, "exit_code": 0}
        elif skip_requested:
            assert res == {"decision": "allow_skipped", "allow": True, "exit_code": 0}
        elif has_valid_receipt and not force_requested:
            assert res == {"decision": "allow_receipt_cached", "allow": True, "exit_code": 0}
        elif has_hard_blocker:
            assert res == {"decision": "deny_hard_blocker", "allow": False, "exit_code": 2}
        elif has_warning and block_on_warnings:
            assert res == {"decision": "deny_warning_strict", "allow": False, "exit_code": 2}
        elif has_warning:
            assert res == {"decision": "allow_with_warnings", "allow": True, "exit_code": 0}
        else:
            assert res == {"decision": "allow_clean", "allow": True, "exit_code": 0}

    assert seen_decisions == set(cns_preflight.PREFLIGHT_DECISIONS)


# ---------------------------------------------------------------------------
# 3. Hard Blockers, Shared Additive Paths & Soft Warnings
# ---------------------------------------------------------------------------


def test_preflight_hard_blockers_and_shared_additive_paths(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        "blockers_repo",
        cfg_extra={"shared_additive_paths": ["framework/routes.py", ".git/config", "**"]},
    )
    ep = _write_epic(repo, "specs/EPIC_001_BLK", "EPIC_001_BLK")
    _write_card(ep, "S1-00", status="done", owns_paths=["src/base.py"])
    _write_card(ep, "S1-01", status="todo", owns_paths=["src/a.py"], depends_on=["S1-00"])
    _write_card(ep, "S1-02", status="todo", owns_paths=["src/a.py"], depends_on=["S1-99"])  # collision + missing dep
    _write_card(ep, "S1-03", status="blocked", owns_paths=["src/c.py"])
    _write_card(ep, "S1-04", status="todo", owns_paths=["src/d.py"], awaiting="owner")
    _write_card(ep, "S1-05", status="todo", owns_paths=["src/e.py"], quarantine=True)
    _write_card(ep, "S1-06", status="todo", owns_paths=["src/f.py"], depends_on=["S1-07"])
    _write_card(ep, "S1-07", status="todo", owns_paths=["src/g.py"], depends_on=["S1-06"])  # cycle
    _write_card(ep, "S1-08", status="in_progress", owns_paths=["src/active.py"])
    _write_card(ep, "S1-09", status="todo", owns_paths=["src/active.py"])  # collides with active in_progress

    res = cns_preflight.run_preflight_check(
        repo,
        cards=["S1-01", "S1-02", "S1-03", "S1-04", "S1-05", "S1-06", "S1-07", "S1-09"],
    )
    assert res["allow"] is False
    assert res["exit_code"] == 2
    assert res["decision"] == "deny_hard_blocker"
    codes = set(res["hard_blocker_codes"])
    assert {
        "MISSING_PREREQUISITE",
        "CYCLIC_DEPENDENCY",
        "OWNS_PATHS_COLLISION",
        "BLOCKED_OR_AWAITING",
    }.issubset(codes)

    # Kill-switch and board pause
    (repo / ".cns-local").mkdir(parents=True, exist_ok=True)
    (repo / ".cns-local" / "kill_switch.json").write_text(json.dumps({"active": True, "reason": "halt"}), encoding="utf-8")
    (repo / ".cns-board").mkdir(parents=True, exist_ok=True)
    (repo / ".cns-board" / "control.json").write_text(json.dumps({"paused": True, "reason": "paused"}), encoding="utf-8")

    res_ctrl = cns_preflight.run_preflight_check(repo, cards=["S1-01"])
    assert res_ctrl["allow"] is False
    assert {"KILL_SWITCH_ACTIVE", "BOARD_PAUSED"}.issubset(set(res_ctrl["hard_blocker_codes"]))

    # Clear kill-switch & pause; test shared_additive_paths vs protected path rejection
    (repo / ".cns-local" / "kill_switch.json").write_text(json.dumps({"active": False}), encoding="utf-8")
    (repo / ".cns-board" / "control.json").write_text(json.dumps({"paused": False}), encoding="utf-8")

    _write_card(ep, "S1-10", status="todo", owns_paths=["framework/routes.py"])
    _write_card(ep, "S1-11", status="todo", owns_paths=["framework/routes.py"])
    res_shared = cns_preflight.run_preflight_check(repo, cards=["S1-10", "S1-11"])
    assert res_shared["allow"] is True
    assert res_shared["decision"] == "allow_with_warnings"
    assert "SHARED_ADDITIVE_OVERLAP" in res_shared["warning_codes"]
    assert "OWNS_PATHS_COLLISION" not in res_shared["hard_blocker_codes"]

    # Broad wildcard "**" and ".git/config" in config MUST NOT waive .git/config collision
    _write_card(ep, "S1-12", status="todo", owns_paths=[".git/config"])
    _write_card(ep, "S1-13", status="todo", owns_paths=[".git/config"])
    res_prot = cns_preflight.run_preflight_check(repo, cards=["S1-12", "S1-13"])
    assert res_prot["allow"] is False
    assert "OWNS_PATHS_COLLISION" in res_prot["hard_blocker_codes"]


def test_preflight_soft_warnings_cohesive_single_epic_and_strict_mode(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "warnings_repo")
    ep1 = _write_epic(repo, "specs/EPIC_001_ONE", "EPIC_001_ONE")
    _write_card(ep1, "S1-01", status="todo", owns_paths=["src/one.py"])
    _write_card(ep1, "S1-02", status="todo", owns_paths=["src/two.py"], depends_on=["S1-01"])

    # Cohesive single-epic batch -> allow_clean, recommend_deep=False, zero warnings
    clean = cns_preflight.run_preflight_check(repo, epics=["EPIC_001_ONE"])
    assert clean["allow"] is True
    assert clean["exit_code"] == 0
    assert clean["decision"] == "allow_clean"
    assert clean["recommend_deep"] is False
    assert clean["warnings"] == []
    assert clean["hard_blockers"] == []

    # Add stage S2 card without selecting S1 -> OUT_OF_SEQUENCE_EPIC + fast_filed + draft
    _write_card(
        ep1,
        "S2-01",
        status="todo",
        owns_paths=["src/s2.py"],
        fast_filed=True,
        review_status="draft",
        acceptance=epic_mod.PLACEHOLDER_ACCEPTANCE,
    )
    ep2 = _write_epic(repo, "specs/EPIC_002_TWO", "EPIC_002_TWO", depends_on=["EPIC_001_ONE"])
    _write_card(ep2, "S1-01", status="todo", owns_paths=["src/e2.py"])

    res_warn = cns_preflight.run_preflight_check(
        repo, cards=["EPIC_001_ONE/S2-01", "EPIC_002_TWO/S1-01"]
    )
    assert res_warn["allow"] is True
    assert res_warn["exit_code"] == 0
    assert res_warn["decision"] == "allow_with_warnings"
    assert res_warn["recommend_deep"] is True
    assert {
        "CROSS_EPIC_MIX",
        "OUT_OF_SEQUENCE_EPIC",
        "FAST_FILED_OR_THIN_AC",
        "UNVETTED_DRAFT",
    }.issubset(set(res_warn["warning_codes"]))

    # Strict block_on=warn_only turns soft warnings into exit 2
    res_strict = cns_preflight.run_preflight_check(
        repo,
        cards=["EPIC_001_ONE/S2-01", "EPIC_002_TWO/S1-01"],
        block_on="warn_only",
    )
    assert res_strict["allow"] is False
    assert res_strict["exit_code"] == 2
    assert res_strict["decision"] == "deny_warning_strict"


# ---------------------------------------------------------------------------
# 4. Deterministic Receipt Cache, Skip, Force, Mode Off & Tier 2 Deep
# ---------------------------------------------------------------------------


def test_preflight_receipt_cache_force_skip_and_tier2_deep(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "receipt_repo")
    ep = _write_epic(repo, "specs/EPIC_001_REC", "EPIC_001_REC")
    _write_card(ep, "S1-00", status="done", owns_paths=["src/done_ok.py"], evidence=["pytest -q"])
    _write_card(ep, "S1-01", status="done", owns_paths=["src/done_unverified.py"])
    _write_card(ep, "S1-02", status="todo", owns_paths=["src/writer.py"], depends_on=["S1-00"])
    _write_card(
        ep,
        "S1-03",
        status="todo",
        owns_paths=["src/reader.py"],
        reads_paths=["src/writer.py"],
        depends_on=["S1-01"],
    )

    # Light pass generates deterministic receipt
    r1 = cns_preflight.run_preflight_check(repo, cards=["S1-02", "S1-03"])
    r2 = cns_preflight.run_preflight_check(repo, cards=["S1-02", "S1-03"])
    assert r1["receipt"] == r2["receipt"]
    assert r1["receipt"].startswith("preflight_ok:")
    assert len(r1["receipt"]) == len("preflight_ok:") + 16

    # Valid receipt -> allow_receipt_cached
    cached = cns_preflight.run_preflight_check(repo, cards=["S1-02", "S1-03"], receipt_token=r1["receipt"])
    assert cached["allow"] is True
    assert cached["receipt_matched"] is True
    assert cached["decision"] == "allow_receipt_cached"

    # force_preflight=True ignores cached receipt
    forced = cns_preflight.run_preflight_check(
        repo, cards=["S1-02", "S1-03"], receipt_token=r1["receipt"], force_preflight=True
    )
    assert forced["decision"] == "allow_clean"
    assert forced["receipt_matched"] is True

    # Invalid/mutated state invalidates receipt
    (repo / ".cns-local").mkdir(exist_ok=True)
    (repo / ".cns-local" / "kill_switch.json").write_text(json.dumps({"active": True}), encoding="utf-8")
    invalidated = cns_preflight.run_preflight_check(repo, cards=["S1-02", "S1-03"], receipt_token=r1["receipt"])
    assert invalidated["allow"] is False
    assert invalidated["receipt_matched"] is False
    assert invalidated["decision"] == "deny_hard_blocker"
    (repo / ".cns-local" / "kill_switch.json").write_text(json.dumps({"active": False}), encoding="utf-8")

    # Skip and mode=off
    skipped = cns_preflight.run_preflight_check(repo, skip_preflight=True)
    assert skipped["allow"] is True and skipped["decision"] == "allow_skipped"
    off = cns_preflight.run_preflight_check(repo, mode="off")
    assert off["allow"] is True and off["decision"] == "allow_preflight_off"

    # Tier 2 Deep: reads_paths overlap, upstream evidence check, suggested serialization order
    deep_res = cns_preflight.run_preflight_check(repo, cards=["S1-02", "S1-03"], deep=True)
    assert deep_res["tier"] == "deep"
    assert deep_res["receipt"] != r1["receipt"]  # tier included in canonical hash
    assert any(ov["kind"] == "read_write_overlap" and ov["writer_uid"] == "EPIC_001_REC/S1-02" for ov in deep_res["reads_paths_overlaps"])
    assert "READS_OWNS_OVERLAP" in deep_res["warning_codes"]
    assert "UPSTREAM_UNVERIFIED_PREREQ" in deep_res["warning_codes"]
    assert deep_res["suggested_serialization_order"] == ["EPIC_001_REC/S1-02", "EPIC_001_REC/S1-03"]

    txt = cns_preflight.format_preflight_text(deep_res)
    assert "Preflight [deep]:" in txt
    assert "Suggested order:" in txt


# ---------------------------------------------------------------------------
# 5. PRIV-06 Pre-Partition & MCP Exposure
# ---------------------------------------------------------------------------


def test_preflight_priv06_partition_and_mcp_cns_preflight_check(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        "priv_repo",
        cfg_extra={
            "streams": [
                {"id": "core", "path": "specs/EPIC_001_PUB", "private": False},
                {"id": "secret_ops", "path": "internal/private/EPIC_002_PRV", "private": True},
            ]
        },
    )
    ep_pub = _write_epic(repo, "specs/EPIC_001_PUB", "EPIC_001_PUB")
    _write_card(ep_pub, "S1-01", status="todo", owns_paths=["src/shared.py"])

    ep_priv = _write_epic(repo, "internal/private/EPIC_002_PRV", "EPIC_002_PRV", private=True)
    _write_card(ep_priv, "S1-01", status="todo", owns_paths=["src/shared.py"], visibility="local_private")
    # Also add a private-visibility card inside the public epic
    _write_card(ep_pub, "S1-02", status="todo", owns_paths=["src/shared.py"], visibility="local_private")

    # With exclude_private=True: private epics/cards stripped BEFORE collision detection & receipt hashing
    pub_res1 = cns_preflight.run_preflight_check(repo, exclude_private=True)
    assert pub_res1["allow"] is True
    assert pub_res1["decision"] == "allow_clean"
    assert pub_res1["epics_scanned"] == 1
    assert pub_res1["cards_evaluated"] == 1
    assert pub_res1["target_cards"] == ["EPIC_001_PUB/S1-01"]
    assert "EPIC_002_PRV" not in json.dumps(pub_res1)

    # Mutating private card MUST NOT change public receipt hash!
    _write_card(ep_priv, "S1-01", status="blocked", owns_paths=["src/shared.py"], visibility="local_private")
    pub_res2 = cns_preflight.run_preflight_check(repo, exclude_private=True)
    assert pub_res2["receipt"] == pub_res1["receipt"]

    # With exclude_private=False: full repo sees collision
    full_res = cns_preflight.run_preflight_check(repo, exclude_private=False)
    assert full_res["allow"] is False
    assert "OWNS_PATHS_COLLISION" in full_res["hard_blocker_codes"]

    # Symlinked .cns-local fails closed with deny_privacy_partition_error
    bad_repo = _init_repo(tmp_path, "symlink_priv_repo")
    outside = tmp_path / "outside_dir"
    outside.mkdir()
    os.symlink(str(outside), str(bad_repo / ".cns-local"))
    bad_res = cns_preflight.run_preflight_check(bad_repo, exclude_private=True)
    assert bad_res["allow"] is False
    assert bad_res["decision"] == "deny_privacy_partition_error"
    assert "PRIVACY_PARTITION_ERROR" in bad_res["hard_blocker_codes"]

    # MCP cns_preflight_check registration, ToolAnnotations, and profile counts
    assert len(cns_mcp.CORE_PROFILE_TOOLS) == 20
    assert "cns_preflight_check" not in cns_mcp.CORE_PROFILE_TOOLS
    assert len(cns_mcp.TOOL_REGISTRY) == 86
    spec = cns_mcp.TOOL_REGISTRY["cns_preflight_check"]
    assert spec.tier == "read"
    assert spec.effect_class == "read"
    assert spec.idempotent_hint is True
    assert spec.open_world_hint is False

    srv_ro = cns_mcp.EosMcpServer(repo, profile="readonly")
    init_res = srv_ro.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18"},
        }
    )
    assert init_res is not None
    list_ro = srv_ro.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert len(list_ro) == 43
    pf_meta = next(t for t in list_ro if t["name"] == "cns_preflight_check")
    assert pf_meta["annotations"]["readOnlyHint"] is True
    assert pf_meta["annotations"]["destructiveHint"] is False
    assert pf_meta["annotations"]["idempotentHint"] is True
    assert pf_meta["annotations"]["openWorldHint"] is False
    assert pf_meta["annotations"]["effect_class"] == "read"

    call_ro = srv_ro.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "cns_preflight_check", "arguments": {}},
        }
    )
    assert call_ro is not None and not call_ro["result"].get("isError")
    sc = call_ro["result"]["structuredContent"]
    assert sc["exclude_private"] is True
    assert sc["allow"] is True
    assert "EPIC_002_PRV" not in json.dumps(sc)


# ---------------------------------------------------------------------------
# 6. 100-Epic Performance Benchmark (< 200ms Tier 1 Light)
# ---------------------------------------------------------------------------


def test_preflight_tier1_light_under_200ms_on_100_epic_repo(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "perf_100_epics")
    for idx in range(1, 101):
        eid = f"EPIC_{idx:03d}_PRF"
        ep = _write_epic(repo, f"specs/{eid}", eid, status="active" if idx > 80 else "complete")
        _write_card(ep, "S1-01", status="done" if idx <= 80 else "todo", owns_paths=[f"src/m{idx}_1.py"])
        _write_card(ep, "S1-02", status="done" if idx <= 80 else "todo", owns_paths=[f"src/m{idx}_2.py"])
        _write_card(ep, "S1-03", status="done" if idx <= 80 else "todo", owns_paths=[f"src/m{idx}_3.py"])

    # Warm filesystem cache once, then measure Tier 1 Light across 100 epics (300 cards)
    _ = cns_preflight.run_preflight_check(repo, epics=["EPIC_100_PRF"])
    t0 = time.perf_counter()
    res = cns_preflight.run_preflight_check(repo, epics=["EPIC_100_PRF"])
    wall_ms = (time.perf_counter() - t0) * 1000.0

    assert res["allow"] is True
    assert res["epics_scanned"] == 100
    assert res["cards_evaluated"] == 3
    budget_ms = 600.0 if os.environ.get("CI") else 200.0
    assert wall_ms < budget_ms, f"Tier 1 Light took {wall_ms:.2f}ms on 100-epic repo (budget < {budget_ms}ms)"


def test_preflight_warn_only_denies_receipt_emission_and_cross_policy_replay(tmp_path: Path) -> None:
    """Regression: warn_only denied run must return receipt=None and reject hard_only receipt replay."""
    repo = _init_repo(tmp_path, "warn_replay_repo")
    ep = _write_epic(repo, "specs/EPIC_001_WRN", "EPIC_001_WRN")
    _write_card(ep, "S1-01", status="todo", owns_paths=["src/a.py"], review_status="draft")

    denied = cns_preflight.run_preflight_check(repo, epics=["EPIC_001_WRN"], block_on="warn_only")
    assert denied["allow"] is False
    assert denied["decision"] == "deny_warning_strict"
    assert denied["exit_code"] == 2
    assert denied["receipt"] is None

    permissive = cns_preflight.run_preflight_check(repo, epics=["EPIC_001_WRN"], block_on="hard_only")
    assert permissive["allow"] is True
    assert permissive["receipt"] is not None

    replayed = cns_preflight.run_preflight_check(
        repo,
        epics=["EPIC_001_WRN"],
        block_on="warn_only",
        receipt_token=permissive["receipt"],
    )
    assert replayed["allow"] is False
    assert replayed["receipt_matched"] is False
    assert replayed["decision"] == "deny_warning_strict"
    assert replayed["receipt"] is None

