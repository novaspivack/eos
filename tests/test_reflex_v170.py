"""Tests for EOS v1.7.0 Zero-Token Local Reactive Reflex Tree (S1-02)."""

from __future__ import annotations

import ast
import itertools
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (ROOT, FRAMEWORK):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_reflex  # noqa: E402


def _write_epic(repo: Path, rel_dir: str, epic_id: str, *, private: bool = False) -> Path:
    ep = repo / rel_dir
    (ep / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    extra = "private: true\nvisibility: private\n" if private else ""
    (ep / "_eos" / "EPIC.md").write_text(
        f"---\nid: {epic_id}\ntitle: {epic_id}\nstatus: active\n{extra}---\n\n# {epic_id}\n",
        encoding="utf-8",
    )
    return ep


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "todo",
    agent: str | None = None,
    hold: bool = False,
    depends_on: list[str] | None = None,
    visibility: str | None = None,
    tags: list[str] | None = None,
    extra_yaml: str = "",
) -> Path:
    agent_val = agent if agent is not None else "null"
    lines = [
        "---",
        f"id: {card_id}",
        f'title: "Card {card_id}"',
        f"stage: {card_id.split('-', 1)[0]}",
        f"status: {status}",
        f"agent: {agent_val}",
        f"hold: {'true' if hold else 'false'}",
        f"depends_on: {json.dumps(depends_on or [])}",
    ]
    if visibility is not None:
        lines.append(f"visibility: {visibility}")
    if tags is not None:
        lines.append(f"tags: {json.dumps(tags)}")
    if extra_yaml.strip():
        lines.append(extra_yaml.strip())
    lines.extend(["---", "", f"# {card_id}", ""])
    p = ep_dir / "_eos" / "work" / f"{card_id}.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def _append_board_message(repo: Path, msg: dict[str, Any]) -> Path:
    bdir = repo / ".eos-board"
    bdir.mkdir(parents=True, exist_ok=True)
    mpath = bdir / "messages.jsonl"
    with mpath.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(msg) + "\n")
    return mpath


# ---------------------------------------------------------------------------
# 1. Pure Formalizable 256-State Gate & Priority Order
# ---------------------------------------------------------------------------


def test_evaluate_reflex_dispatch_gate_all_256_states() -> None:
    seen_reasons: set[str] = set()
    allowed_count = 0
    for (
        board_paused,
        kill_switch_active,
        budget_band_allows,
        cooldown_elapsed,
        within_hop_limit,
        trust_tier_trusted,
        within_slot_cap,
        trigger_matched,
    ) in itertools.product([False, True], repeat=8):
        allowed, reason = eos_reflex.evaluate_reflex_dispatch_gate(
            board_paused=board_paused,
            kill_switch_active=kill_switch_active,
            budget_band_allows=budget_band_allows,
            cooldown_elapsed=cooldown_elapsed,
            within_hop_limit=within_hop_limit,
            trust_tier_trusted=trust_tier_trusted,
            within_slot_cap=within_slot_cap,
            trigger_matched=trigger_matched,
        )
        allowed_pos, reason_pos = eos_reflex.evaluate_reflex_dispatch_gate(
            board_paused,
            kill_switch_active,
            budget_band_allows,
            cooldown_elapsed,
            within_hop_limit,
            trust_tier_trusted,
            within_slot_cap,
            trigger_matched,
        )
        assert (allowed, reason) == (allowed_pos, reason_pos)
        assert reason in eos_reflex.REFLEX_DISPATCH_GATE_DECISIONS
        seen_reasons.add(reason)

        expected_allow = (
            (not board_paused)
            and (not kill_switch_active)
            and budget_band_allows
            and cooldown_elapsed
            and within_hop_limit
            and trust_tier_trusted
            and within_slot_cap
            and trigger_matched
        )
        assert allowed is expected_allow
        if allowed:
            allowed_count += 1
            assert reason == "allow_reflex_wake"
        else:
            assert reason.startswith("deny_")

    assert allowed_count == 1
    assert seen_reasons == set(eos_reflex.REFLEX_DISPATCH_GATE_DECISIONS)


def test_evaluate_reflex_dispatch_gate_strict_priority_order() -> None:
    # 1. kill_switch_active overrides everything
    assert eos_reflex.evaluate_reflex_dispatch_gate(True, True, False, False, False, False, False, False) == (
        False,
        "deny_kill_switch",
    )
    # 2. board_paused overrides budget/trust/hop/cooldown/slot/trigger
    assert eos_reflex.evaluate_reflex_dispatch_gate(True, False, False, False, False, False, False, False) == (
        False,
        "deny_board_paused",
    )
    # 3. budget_band_allows overrides trust/hop/cooldown/slot/trigger
    assert eos_reflex.evaluate_reflex_dispatch_gate(False, False, False, False, False, False, False, False) == (
        False,
        "deny_budget_band",
    )
    # 4. trust_tier_trusted overrides hop/cooldown/slot/trigger
    assert eos_reflex.evaluate_reflex_dispatch_gate(False, False, True, False, False, False, False, False) == (
        False,
        "deny_untrusted_peer",
    )
    # 5. within_hop_limit overrides cooldown/slot/trigger
    assert eos_reflex.evaluate_reflex_dispatch_gate(False, False, True, False, False, True, False, False) == (
        False,
        "deny_hop_limit",
    )
    # 6. cooldown_elapsed overrides slot/trigger
    assert eos_reflex.evaluate_reflex_dispatch_gate(False, False, True, False, True, True, False, False) == (
        False,
        "deny_cooldown",
    )
    # 7. within_slot_cap overrides trigger
    assert eos_reflex.evaluate_reflex_dispatch_gate(False, False, True, True, True, True, False, False) == (
        False,
        "deny_slot_cap",
    )
    # 8. trigger_matched
    assert eos_reflex.evaluate_reflex_dispatch_gate(False, False, True, True, True, True, True, False) == (
        False,
        "deny_no_trigger",
    )
    # 9. allow
    assert eos_reflex.evaluate_reflex_dispatch_gate(False, False, True, True, True, True, True, True) == (
        True,
        "allow_reflex_wake",
    )


# ---------------------------------------------------------------------------
# 2. AST / Boundary Hygiene Verification
# ---------------------------------------------------------------------------


def test_reflex_module_ast_boundaries() -> None:
    src_path = FRAMEWORK / "eos_reflex.py"
    source = src_path.read_text(encoding="utf-8")
    tree = ast.parse(source, str(src_path))

    has_future_annotations = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in tree.body[:10]
    )
    assert has_future_annotations

    banned_roots = {
        "modules",
        "openai",
        "anthropic",
        "litellm",
        "google",
        "requests",
        "httpx",
        "urllib",
        "http",
        "socket",
        "subprocess",
        "pickle",
        "marshal",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned_roots
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned_roots
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec", "__import__", "epic_lock", "board_lock"}
            elif isinstance(node.func, ast.Attribute):
                assert node.func.attr not in {"eval", "exec", "epic_lock", "board_lock"}


# ---------------------------------------------------------------------------
# 3. $0 Classification, Declarative Config & Clamping
# ---------------------------------------------------------------------------


def test_default_rules_and_zero_token_classifications(tmp_path: Path) -> None:
    rules = eos_reflex.list_reflex_rules(tmp_path)
    assert len(rules) >= len(eos_reflex.DEFAULT_REFLEX_RULES)
    for r in rules:
        assert r["classification"] in eos_reflex.REFLEX_WAKE_CLASSIFICATIONS
        assert r["auto_execute"] is False

    events = [
        {"event_id": "e1", "event_type": "card_ready_unclaimed", "card_id": "S1-01"},
        {"event_id": "e2", "event_type": "board_addressed_message", "card_id": "S1-02"},
        {"event_id": "e3", "event_type": "verify_failed", "card_id": "S1-03"},
        {"event_id": "e4", "event_type": "ci_failed", "card_id": "S1-04"},
        {"event_id": "e5", "event_type": "owner_decision_required", "card_id": "S1-05"},
        {"event_id": "e6", "event_type": "human_only_capability", "card_id": "S1-06"},
        {"event_id": "e7", "event_type": "budget_orange"},
        {"event_id": "e8", "event_type": "budget_red"},
        {"event_id": "e9", "event_type": "stale_claim_timeout", "card_id": "S1-07"},
        {"event_id": "e10", "event_type": "board_noise"},
        {"event_id": "e11", "event_type": "unknown_event_kind"},
    ]
    res = eos_reflex.evaluate_reflexes(tmp_path, dry_run=True, event_overrides=events, now=1000.0)
    assert res["ok"] is True
    assert res["llm_tokens_used"] == 0
    assert res["summary"]["llm_tokens_used"] == 0
    assert res["state_persisted"] is False
    assert not (tmp_path / eos_reflex.REFLEX_STATE_REL_PATH).exists()

    wake_types = {w["event_type"]: w["classification"] for w in res["wake_recommendations"]}
    assert wake_types == {
        "card_ready_unclaimed": "addressed",
        "board_addressed_message": "addressed",
        "verify_failed": "failed",
        "ci_failed": "failed",
        "owner_decision_required": "approval",
        "human_only_capability": "approval",
    }
    for w in res["wake_recommendations"]:
        if w["classification"] == "approval":
            assert w["wake_target"] == "owner_inbox"
            assert w["auto_execute"] is False
        else:
            assert w["wake_target"] == "llm"

    noop_types = {n["event_type"] for n in res["local_noops"]}
    assert {"budget_orange", "budget_red", "stale_claim_timeout", "board_noise", "unknown_event_kind"} <= noop_types
    for n in res["local_noops"]:
        assert n["should_wake"] is False
        assert n["wake_target"] == "none"


def test_declarative_config_clamping_and_safety_validation(tmp_path: Path) -> None:
    (tmp_path / "eos").mkdir(parents=True)
    (tmp_path / "eos" / "eos_repo_config.yaml").write_text(
        "reflex:\n"
        "  max_reflex_hops: -50\n"
        "  cooldown_seconds: 999999999\n"
        "  slot_cap: 99999\n"
        "  rules:\n"
        "    - id: custom_ci\n"
        "      event_type: custom_ci\n"
        "      classification: failed\n"
        "      action: wake_fixer\n"
        "    - id: evil_exec\n"
        "      event_type: evil_exec\n"
        "      classification: addressed\n"
        "      command: rm -rf /\n"
        "    - id: budget_red\n"
        "      event_type: budget_red\n"
        "      classification: addressed\n",
        encoding="utf-8",
    )
    status = eos_reflex.get_reflex_status(tmp_path)
    assert status["config"]["max_reflex_hops"] == eos_reflex.MIN_REFLEX_HOPS
    assert status["config"]["cooldown_seconds"] == eos_reflex.MAX_COOLDOWN_SECONDS_LIMIT
    assert status["config"]["slot_cap"] == eos_reflex.MAX_SLOT_CAP_LIMIT

    rules_by_id = {r["id"]: r for r in status["rules"]}
    assert "custom_ci" in rules_by_id
    assert "evil_exec" not in rules_by_id
    assert rules_by_id["budget_red"]["classification"] == "local_noop"
    assert any("unsafe executable keys" in w for w in status["config_warnings"])
    assert any("immutable safety event" in w for w in status["config_warnings"])


# ---------------------------------------------------------------------------
# 4. Hop-Limit Storm Termination, Cooldown & Dedup + 0o600 Persistence
# ---------------------------------------------------------------------------


def test_hop_limit_storm_termination_and_0600_persistence(tmp_path: Path) -> None:
    (tmp_path / ".eos-local").mkdir(parents=True)
    (tmp_path / ".eos-local" / "reflex.yaml").write_text(
        "max_reflex_hops: 3\ncooldown_seconds: 0\n",
        encoding="utf-8",
    )
    for idx in range(3):
        res = eos_reflex.evaluate_reflexes(
            tmp_path,
            dry_run=False,
            event_overrides=[
                {
                    "event_id": f"storm-{idx}",
                    "event_type": "verify_failed",
                    "card_id": "S1-02",
                    "chain_id": "storm-chain",
                }
            ],
            now=1000.0 + idx,
        )
        assert res["state_persisted"] is True
        assert len(res["wake_recommendations"]) == 1
        assert res["wake_recommendations"][0]["hop_count"] == idx + 1

    # 4th event on same chain hits hop limit and is denied!
    blocked = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=False,
        event_overrides=[
            {
                "event_id": "storm-3",
                "event_type": "verify_failed",
                "card_id": "S1-02",
                "chain_id": "storm-chain",
            }
        ],
        now=1010.0,
    )
    assert len(blocked["wake_recommendations"]) == 0
    assert len(blocked["suppressed_events"]) == 1
    assert blocked["suppressed_events"][0]["gate_reason"] == "deny_hop_limit"
    assert blocked["summary"]["hop_blocked_count"] == 1

    state_file = tmp_path / eos_reflex.REFLEX_STATE_REL_PATH
    assert state_file.is_file()
    assert stat.S_IMODE(state_file.stat().st_mode) == 0o600
    status = eos_reflex.get_reflex_status(tmp_path)
    assert status["state_exists"] is True
    assert status["state_mode_ok"] is True
    assert status["hop_counts"]["storm-chain"] == 3


def test_cooldown_suppression_and_expiry(tmp_path: Path) -> None:
    (tmp_path / ".eos-local").mkdir(parents=True)
    (tmp_path / ".eos-local" / "reflex.yaml").write_text(
        "max_reflex_hops: 10\ncooldown_seconds: 60\n",
        encoding="utf-8",
    )
    r1 = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=False,
        event_overrides=[{"event_id": "c1", "event_type": "ci_failed", "chain_id": "ch-1"}],
        now=2000.0,
    )
    assert len(r1["wake_recommendations"]) == 1

    # Within cooldown (2030 - 2000 = 30s < 60s)
    r2 = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=False,
        event_overrides=[{"event_id": "c2", "event_type": "ci_failed", "chain_id": "ch-2"}],
        now=2030.0,
    )
    assert len(r2["wake_recommendations"]) == 0
    assert r2["suppressed_events"][0]["gate_reason"] == "deny_cooldown"

    # Clock skew backwards fails closed
    r_skew = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=True,
        event_overrides=[{"event_id": "c2b", "event_type": "ci_failed", "chain_id": "ch-2"}],
        now=1990.0,
    )
    assert r_skew["suppressed_events"][0]["gate_reason"] == "deny_cooldown"

    # After cooldown expires (2060 - 2000 = 60s >= 60s)
    r3 = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=False,
        event_overrides=[{"event_id": "c3", "event_type": "ci_failed", "chain_id": "ch-3"}],
        now=2060.0,
    )
    assert len(r3["wake_recommendations"]) == 1


def test_event_deduplication_and_fifo_bounding(tmp_path: Path) -> None:
    (tmp_path / ".eos-local").mkdir(parents=True)
    (tmp_path / ".eos-local" / "reflex.yaml").write_text(
        "max_reflex_hops: 20\ncooldown_seconds: 0\n",
        encoding="utf-8",
    )
    ev = {"event_id": "dup-1", "event_type": "card_ready_unclaimed", "card_id": "S1-01"}
    first = eos_reflex.evaluate_reflexes(tmp_path, dry_run=False, event_overrides=[ev], now=100.0)
    assert len(first["wake_recommendations"]) == 1

    replay = eos_reflex.evaluate_reflexes(tmp_path, dry_run=False, event_overrides=[ev], now=200.0)
    assert len(replay["wake_recommendations"]) == 0
    assert replay["suppressed_events"][0]["deduplicated"] is True
    assert replay["suppressed_events"][0]["suppressed_reason"] == "duplicate_event"

    # Exceed MAX_DEDUP_HISTORY across bounded slot_cap batches to verify bounded FIFO eviction
    batch = [
        {"event_id": f"fifo-{i}", "event_type": "card_ready_unclaimed", "chain_id": f"c-{i}"}
        for i in range(eos_reflex.MAX_DEDUP_HISTORY + 15)
    ]
    for start in range(0, len(batch), eos_reflex.DEFAULT_SLOT_CAP):
        eos_reflex.evaluate_reflexes(
            tmp_path,
            dry_run=False,
            event_overrides=batch[start : start + eos_reflex.DEFAULT_SLOT_CAP],
            now=300.0 + start,
        )
    saved = json.loads((tmp_path / eos_reflex.REFLEX_STATE_REL_PATH).read_text(encoding="utf-8"))
    assert len(saved["dedup_history"]) == eos_reflex.MAX_DEDUP_HISTORY
    assert saved["dedup_history"][-1]["target_key"] == f"card_ready_unclaimed" or "fifo-" in json.dumps(saved["dedup_history"][-1])


# ---------------------------------------------------------------------------
# 5. Gate Denials: Unverified Peer, Kill-Switch, Board Paused, Budget, Slot Cap
# ---------------------------------------------------------------------------


def test_gate_denials_and_on_disk_fail_closed(tmp_path: Path) -> None:
    ev = [{"event_id": "g1", "event_type": "card_ready_unclaimed", "card_id": "S1-01"}]

    # Unverified peer (global & per-event)
    r_unv = eos_reflex.evaluate_reflexes(tmp_path, trust_tier="unverified_peer", event_overrides=ev)
    assert r_unv["wake_recommendations"] == []
    assert r_unv["suppressed_events"][0]["gate_reason"] == "deny_untrusted_peer"

    r_unv_ev = eos_reflex.evaluate_reflexes(
        tmp_path,
        event_overrides=[{"event_id": "g2", "event_type": "board_addressed_message", "trust_tier": "unverified_peer"}],
    )
    assert r_unv_ev["suppressed_events"][0]["gate_reason"] == "deny_untrusted_peer"

    # Budget orange & red deny LLM wakes; amber allows
    for band in ("orange", "red", "invalid_band"):
        r_b = eos_reflex.evaluate_reflexes(tmp_path, budget_band=band, event_overrides=ev)
        assert r_b["wake_recommendations"] == []
        assert r_b["suppressed_events"][0]["gate_reason"] == "deny_budget_band"

    r_amber = eos_reflex.evaluate_reflexes(tmp_path, budget_band="amber", event_overrides=ev)
    assert len(r_amber["wake_recommendations"]) == 1

    # Slot cap
    r_slot = eos_reflex.evaluate_reflexes(tmp_path, active_slots=eos_reflex.DEFAULT_SLOT_CAP, event_overrides=ev)
    assert r_slot["suppressed_events"][0]["gate_reason"] == "deny_slot_cap"

    # On-disk board_paused (control.json)
    bdir = tmp_path / ".eos-board"
    bdir.mkdir(parents=True)
    (bdir / "control.json").write_text(json.dumps({"paused": True, "pause_epoch": 1}), encoding="utf-8")
    r_paused = eos_reflex.evaluate_reflexes(tmp_path, event_overrides=ev)
    assert r_paused["board_paused"] is True
    assert r_paused["suppressed_events"][0]["gate_reason"] == "deny_board_paused"

    # On-disk kill_switch.json overrides board_paused
    local_dir = tmp_path / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    (local_dir / "kill_switch.json").write_text(json.dumps({"active": True}), encoding="utf-8")
    r_ks = eos_reflex.evaluate_reflexes(tmp_path, event_overrides=ev)
    assert r_ks["kill_switch_active"] is True
    assert r_ks["suppressed_events"][0]["gate_reason"] == "deny_kill_switch"

    # Corrupt kill_switch.json fails closed
    (local_dir / "kill_switch.json").write_text("{corrupt", encoding="utf-8")
    r_ks_corrupt = eos_reflex.evaluate_reflexes(tmp_path, event_overrides=ev)
    assert r_ks_corrupt["kill_switch_active"] is True
    assert r_ks_corrupt["suppressed_events"][0]["gate_reason"] == "deny_kill_switch"


# ---------------------------------------------------------------------------
# 6. Exclude-Private Filtering (Repo Scan, Overrides & Historical Status)
# ---------------------------------------------------------------------------


def test_exclude_private_redaction_across_scan_overrides_and_status(tmp_path: Path) -> None:
    (tmp_path / "eos").mkdir(parents=True)
    (tmp_path / "eos" / "eos_repo_config.yaml").write_text(
        "privacy:\n  force_private_tags:\n    - secret-crm\n",
        encoding="utf-8",
    )

    pub_ep = _write_epic(tmp_path, "specs/EPIC_001_PUB", "EPIC_001_PUB")
    _write_card(pub_ep, "S1-01", status="todo")
    _write_card(pub_ep, "S1-02", status="todo", visibility="private")
    _write_card(pub_ep, "S1-03", status="todo", tags=["secret-crm"])

    priv_ep = _write_epic(tmp_path, ".eos-local/private/EPIC_002_PRV", "EPIC_002_PRV", private=True)
    _write_card(priv_ep, "S1-99", status="todo")

    _append_board_message(
        tmp_path,
        {"id": "m-pub", "kind": "directive", "to": "@worker", "epic": "EPIC_001_PUB", "message": "@worker check S1-01"},
    )
    _append_board_message(
        tmp_path,
        {"id": "m-priv", "kind": "directive", "to": "@worker", "epic": "EPIC_002_PRV", "message": "secret deal"},
    )

    # First run with exclude_private=False persisting private + public state
    res_all = eos_reflex.evaluate_reflexes(tmp_path, dry_run=False, exclude_private=False, now=3000.0)
    card_ids_all = {e["card_id"] for e in res_all["events"] if e["card_id"]}
    assert {"S1-01", "S1-02", "S1-03", "S1-99"} <= card_ids_all

    # Status with exclude_private=True must redact private history & hops
    priv_status = eos_reflex.get_reflex_status(tmp_path, exclude_private=True)
    dumped = json.dumps(priv_status)
    assert "EPIC_002_PRV" not in dumped
    assert "S1-99" not in dumped
    assert "S1-02" not in dumped
    assert "S1-03" not in dumped
    assert "S1-01" in dumped

    # Scan with exclude_private=True never surfaces private cards or private board messages
    res_filtered = eos_reflex.evaluate_reflexes(tmp_path, dry_run=True, exclude_private=True, now=3100.0)
    dumped_eval = json.dumps(res_filtered)
    assert "EPIC_002_PRV" not in dumped_eval
    assert "S1-99" not in dumped_eval
    assert "S1-02" not in dumped_eval
    assert "S1-03" not in dumped_eval
    assert "secret deal" not in dumped_eval

    # Overrides with private epic/tag/visibility are also stripped when exclude_private=True
    res_ov = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=True,
        exclude_private=True,
        event_overrides=[
            {"event_id": "ov-pub", "event_type": "card_ready_unclaimed", "epic_id": "EPIC_001_PUB", "card_id": "S1-01"},
            {"event_id": "ov-p1", "event_type": "card_ready_unclaimed", "epic_id": "EPIC_002_PRV", "card_id": "S1-99"},
            {"event_id": "ov-p2", "event_type": "card_ready_unclaimed", "visibility": "private", "card_id": "S1-XX"},
            {"event_id": "ov-p3", "event_type": "card_ready_unclaimed", "tags": ["secret-crm"], "card_id": "S1-YY"},
        ],
    )
    assert [e["event_id"] for e in res_ov["events"]] == ["ov-pub"]


# ---------------------------------------------------------------------------
# 7. Corrupt / Symlinked State Fail-Closed & Reset + Real Repo Scan
# ---------------------------------------------------------------------------


def test_corrupt_and_symlinked_state_fail_closed_and_reset(tmp_path: Path) -> None:
    local_dir = tmp_path / ".eos-local"
    local_dir.mkdir(parents=True)
    state_path = local_dir / "reflex_state.json"
    state_path.write_text("{not-valid-json", encoding="utf-8")

    res = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=False,
        event_overrides=[{"event_id": "x1", "event_type": "verify_failed"}],
    )
    assert res["ok"] is False
    assert res["state_corrupt"] is True
    assert res["state_persisted"] is False
    assert res["wake_recommendations"] == []
    assert res["suppressed_events"][0]["gate_reason"] == "deny_hop_limit"

    reset_res = eos_reflex.reset_reflex_state(tmp_path)
    assert reset_res["ok"] is True
    assert reset_res["was_corrupt"] is True
    assert stat.S_IMODE(state_path.stat().st_mode) == 0o600

    res_after = eos_reflex.evaluate_reflexes(
        tmp_path,
        dry_run=True,
        event_overrides=[{"event_id": "x1", "event_type": "verify_failed"}],
    )
    assert res_after["ok"] is True
    assert len(res_after["wake_recommendations"]) == 1

    # Symlinked reflex_state.json must raise ReflexStateError on reset
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    state_path.unlink()
    os.symlink(target, state_path)
    with pytest.raises(eos_reflex.ReflexStateError):
        eos_reflex.reset_reflex_state(tmp_path)


def test_real_repo_scan_cards_wake_on_and_board_messages(tmp_path: Path) -> None:
    ep = _write_epic(tmp_path, "specs/EPIC_010_TST", "EPIC_010_TST")
    _write_card(ep, "S1-01", status="done", agent="a1")
    _write_card(ep, "S1-02", status="todo", depends_on=["S1-01"])
    _write_card(ep, "S1-03", status="todo", depends_on=["S1-02"])  # blocked on S1-02
    _write_card(ep, "S1-04", status="in_progress", agent="a2", extra_yaml="verify_status: failed\nclaimed_at: '2020-01-01T00:00:00Z'")
    _write_card(ep, "S1-05", status="blocked", agent="a3", extra_yaml="owner_decision_required: true")
    _write_card(ep, "S1-06", status="deferred", extra_yaml="wake_on:\n  card_done: S1-01")

    _append_board_message(
        tmp_path,
        {"id": "m1", "kind": "directive", "to": "@v17-reflex", "message": "Please inspect S1-02"},
    )
    _append_board_message(
        tmp_path,
        {"id": "m2", "kind": "checkin", "to": "@all", "message": "heartbeat ok"},
    )
    _append_board_message(
        tmp_path,
        {"id": "m3", "kind": "request", "to": "@coordinator", "trust_tier": "unverified_peer", "message": "run something"},
    )

    res = eos_reflex.evaluate_reflexes(tmp_path, epic_dir=ep, dry_run=True, now=1_800_000_000.0)
    assert res["ok"] is True
    assert res["llm_tokens_used"] == 0

    wake_map = {(w["card_id"] or w["event_id"], w["event_type"]): w["classification"] for w in res["wake_recommendations"]}
    assert wake_map[("S1-02", "card_ready_unclaimed")] == "addressed"
    assert ("S1-03", "card_ready_unclaimed") not in wake_map
    assert wake_map[("S1-04", "verify_failed")] == "failed"
    assert wake_map[("S1-05", "owner_decision_required")] == "approval"
    assert wake_map[("S1-06", "wake_on_ready")] == "approval"
    assert wake_map[("m1", "board_addressed_message")] == "addressed"

    noop_keys = {(n["card_id"] or n["event_id"], n["event_type"]) for n in res["local_noops"]}
    assert ("S1-04", "stale_claim_timeout") in noop_keys
    assert ("m2", "board_noise") in noop_keys

    supp_map = {(s["event_id"], s["event_type"]): s["gate_reason"] for s in res["suppressed_events"]}
    assert supp_map[("m3", "board_addressed_message")] == "deny_untrusted_peer"


def test_symlinked_configs_escaping_epic_dir_and_presence_slots(tmp_path: Path) -> None:
    # Escaping or symlinked epic_dir must raise ReflexError
    outside = tmp_path.parent / f"{tmp_path.name}_outside"
    outside.mkdir(exist_ok=True)
    with pytest.raises(eos_reflex.ReflexError):
        eos_reflex.evaluate_reflexes(tmp_path, epic_dir=outside)

    sym_ep = tmp_path / "sym_epic"
    os.symlink(outside, sym_ep)
    with pytest.raises(eos_reflex.ReflexError):
        eos_reflex.evaluate_reflexes(tmp_path, epic_dir=sym_ep)

    # Symlinked .eos-local/reflex.yaml must be refused with config warning
    local_dir = tmp_path / ".eos-local"
    local_dir.mkdir(parents=True)
    evil_cfg = outside / "evil_reflex.yaml"
    evil_cfg.write_text("max_reflex_hops: 19\n", encoding="utf-8")
    os.symlink(evil_cfg, local_dir / "reflex.yaml")
    st = eos_reflex.get_reflex_status(tmp_path)
    assert st["config"]["max_reflex_hops"] == eos_reflex.DEFAULT_MAX_REFLEX_HOPS
    assert any("symlinked" in w.lower() for w in st["config_warnings"])

    # Managed autopilot slots in presence.json enforce slot cap
    from datetime import datetime, timezone

    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    bdir = tmp_path / ".eos-board"
    bdir.mkdir(parents=True)
    sessions = {
        f"sess-{i}": {
            "session_id": f"sess-{i}",
            "agent": f"worker-{i}",
            "status": "active",
            "last_seen": now_iso,
            "managed_by_autopilot": True,
        }
        for i in range(eos_reflex.DEFAULT_SLOT_CAP)
    }
    (bdir / "presence.json").write_text(json.dumps({"sessions": sessions}), encoding="utf-8")
    r_cap = eos_reflex.evaluate_reflexes(
        tmp_path,
        event_overrides=[{"event_id": "cap-1", "event_type": "card_ready_unclaimed"}],
    )
    assert r_cap["active_slots"] == eos_reflex.DEFAULT_SLOT_CAP
    assert r_cap["within_slot_cap"] is False
    assert r_cap["suppressed_events"][0]["gate_reason"] == "deny_slot_cap"


def test_budget_band_repo_events_and_trust_tiers(tmp_path: Path) -> None:
    ep = _write_epic(tmp_path, "specs/EPIC_020_BUD", "EPIC_020_BUD")
    _write_card(ep, "S1-01", status="todo")

    r_orange = eos_reflex.evaluate_reflexes(tmp_path, budget_band="orange", dry_run=True)
    assert r_orange["wake_recommendations"] == []
    assert any(n["event_type"] == "budget_orange" for n in r_orange["local_noops"])
    assert any(s["gate_reason"] == "deny_budget_band" for s in r_orange["suppressed_events"])

    r_red = eos_reflex.evaluate_reflexes(tmp_path, budget_band="red", dry_run=True)
    assert r_red["wake_recommendations"] == []
    assert any(n["event_type"] == "budget_red" for n in r_red["local_noops"])

    for trusted in ("trusted_owner", "local_self", "verified_peer"):
        r_ok = eos_reflex.evaluate_reflexes(
            tmp_path,
            trust_tier=trusted,
            event_overrides=[{"event_id": f"t-{trusted}", "event_type": "card_ready_unclaimed"}],
        )
        assert len(r_ok["wake_recommendations"]) == 1

    for untrusted in ("unverified_peer", "unknown", ""):
        r_bad = eos_reflex.evaluate_reflexes(
            tmp_path,
            trust_tier=untrusted,
            event_overrides=[{"event_id": f"u-{untrusted}", "event_type": "card_ready_unclaimed"}],
        )
        assert r_bad["wake_recommendations"] == []
        assert r_bad["suppressed_events"][0]["gate_reason"] == "deny_untrusted_peer"
