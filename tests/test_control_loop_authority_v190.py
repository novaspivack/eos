"""Tests for EOS v1.9.0 End-to-End Control Loops, Single-Owner Authority & Multi-Swarm Routing."""

from __future__ import annotations

import ast
import itertools
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_board  # noqa: E402
import eos_control_loops as cl  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_global_master_policy(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(tmp_path / "nonexistent_master_policy.yaml"))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(tmp_path / "isolated_eos_home"))


# ---------------------------------------------------------------------------
# 1. Exhaustive 400-State Finite Gate Proofs
# ---------------------------------------------------------------------------


def test_control_loop_authority_gate_exhaustive_400_states() -> None:
    states = list(
        itertools.product(
            cl.TOPOLOGIES,
            cl.CONTROL_ACTORS,
            (False, True),
            (False, True),
            (False, True),
            (False, True),
        )
    )
    assert len(states) == 400

    seen_decisions: set[str] = set()
    for topo, actor, quarantined, post_verify, cyclic, watcher in states:
        dec = cl.evaluate_control_loop_authority_gate(
            topo, actor, quarantined, post_verify, cyclic, watcher
        )
        assert dec in cl.AUTHORITY_DECISIONS
        # Determinism check
        assert dec == cl.evaluate_control_loop_authority_gate(
            topo, actor, quarantined, post_verify, cyclic, watcher
        )
        seen_decisions.add(dec)

        # Invariant A: cyclic deadlock unconditionally halts
        if cyclic:
            assert dec == "halt_cyclic_deadlock"
            continue

        # Invariant B: quarantined items NEVER allow non-human dispatch
        if quarantined and actor != "human":
            assert dec == "hold_quarantine_for_triage"
            continue

        # Invariant C: reflex is $0 signal-only and NEVER directly dispatches
        if actor == "reflex":
            assert dec not in ("allow_dispatch", "allow_human_override")

        # Invariant D: post-verification freeze blocks all non-human dispatch
        if post_verify and actor != "human":
            assert dec not in ("allow_dispatch", "allow_human_override")

        # Invariant E: no active watcher blocks non-human dispatch
        if not watcher and actor != "human":
            assert dec != "allow_dispatch"

        # Invariant F: human override vs direct dispatch
        if actor == "human":
            if quarantined or post_verify:
                assert dec == "allow_human_override"
            else:
                assert dec == "allow_dispatch"

    # Every declared decision constructor is reachable
    assert seen_decisions == set(cl.AUTHORITY_DECISIONS)


def test_single_owner_uniqueness_zero_double_dispatch_wars() -> None:
    """For every topology and boolean combo, at most ONE non-human actor may dispatch."""
    non_human = [a for a in cl.CONTROL_ACTORS if a != "human"]
    for topo in cl.TOPOLOGIES:
        expected_owner = cl.TOPOLOGY_PRIMARY_DISPATCHER[topo]
        for quarantined, post_verify, cyclic, watcher in itertools.product(
            (False, True), (False, True), (False, True), (False, True)
        ):
            allowed_non_human = [
                actor
                for actor in non_human
                if cl.evaluate_control_loop_authority_gate(
                    topo, actor, quarantined, post_verify, cyclic, watcher
                )
                == "allow_dispatch"
            ]
            assert len(allowed_non_human) <= 1
            if allowed_non_human:
                assert expected_owner is not None
                assert allowed_non_human == [expected_owner]


def test_gate_unknown_inputs_fail_closed() -> None:
    assert (
        cl.evaluate_control_loop_authority_gate("unknown_topo", "cos", False, False, False, True)
        == "deny_non_authoritative_actor"
    )
    assert (
        cl.evaluate_control_loop_authority_gate("cos", "rogue_bot", False, False, False, True)
        == "deny_non_authoritative_actor"
    )


def test_gate_precedence_for_authoritative_actors() -> None:
    # Authoritative non-human actor with watcher_active=False -> hold_for_human_triage
    assert (
        cl.evaluate_control_loop_authority_gate("cos", "cos", False, False, False, False)
        == "hold_for_human_triage"
    )
    # Authoritative non-human actor with watcher_active=True & post_verify=True -> queue_next_wave_hold
    assert (
        cl.evaluate_control_loop_authority_gate("multi_swarm", "swarm_coordinator", False, True, False, True)
        == "queue_next_wave_hold"
    )
    # Authoritative non-human actor with all clear -> allow_dispatch
    assert (
        cl.evaluate_control_loop_authority_gate("autopilot_reflex", "autopilot", False, False, False, True)
        == "allow_dispatch"
    )
    assert (
        cl.evaluate_control_loop_authority_gate("hybrid_cos_swarm", "cos", False, False, False, True)
        == "allow_dispatch"
    )


# ---------------------------------------------------------------------------
# 2. Offline & Module Boundary Static Check
# ---------------------------------------------------------------------------


def test_module_is_pure_offline_and_zero_module_imports() -> None:
    src = (FRAMEWORK / "eos_control_loops.py").read_text(encoding="utf-8")
    assert "from __future__ import annotations" in src
    tree = ast.parse(src)
    banned = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "subprocess", "modules"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in banned
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in banned


# ---------------------------------------------------------------------------
# 3. Topology Detection
# ---------------------------------------------------------------------------


def test_detect_active_topology_explicit_modes(tmp_path: Path) -> None:
    solo = cl.detect_active_topology(tmp_path, active_swarms=[])
    assert solo["topology"] == "solo"
    assert solo["primary_owner"] == "human"

    cos = cl.detect_active_topology(tmp_path, active_swarms=[], has_cos=True)
    assert cos["topology"] == "cos"
    assert cos["primary_owner"] == "cos"

    ap = cl.detect_active_topology(tmp_path, active_swarms=[], autopilot_enabled=True, reflex_enabled=True)
    assert ap["topology"] == "autopilot_reflex"
    assert ap["primary_owner"] == "autopilot"

    ms = cl.detect_active_topology(tmp_path, active_swarms=["EPIC_030_V19", "EPIC_031_HRD"])
    assert ms["topology"] == "multi_swarm"
    assert ms["swarm_count"] == 2
    assert ms["primary_owner"] == "swarm_coordinator"

    hybrid = cl.detect_active_topology(
        tmp_path,
        active_swarms=["EPIC_030_V19", "EPIC_031_HRD"],
        has_cos=True,
        autopilot_enabled=True,
    )
    assert hybrid["topology"] == "hybrid_cos_swarm"
    assert hybrid["primary_owner"] == "cos"


def test_detect_active_topology_probes_presence_and_local_markers(tmp_path: Path) -> None:
    eos_board.record_presence(tmp_path, agent="coord-1", role="coordinator", epic="EPIC_030_V19", status="active")
    eos_board.record_presence(tmp_path, agent="coord-2", role="coordinator", epic="EPIC_031_HRD", status="active")

    res = cl.detect_active_topology(tmp_path)
    assert res["topology"] == "multi_swarm"
    assert set(res["active_epic_ids"]) == {"EPIC_030_V19", "EPIC_031_HRD"}

    # Adding a CoS / program-lead session upgrades to hybrid_cos_swarm
    eos_board.record_presence(tmp_path, agent="cos-main", role="program-lead", status="active")
    res_hybrid = cl.detect_active_topology(tmp_path)
    assert res_hybrid["topology"] == "hybrid_cos_swarm"
    assert res_hybrid["has_cos"] is True


def test_detect_active_topology_probes_local_autopilot_reflex_files(tmp_path: Path) -> None:
    local_dir = tmp_path / ".eos-local"
    local_dir.mkdir(parents=True)
    (local_dir / "autopilot_state.json").write_text(json.dumps({"enabled": True}), encoding="utf-8")
    (local_dir / "reflex.yaml").write_text("cooldown_seconds: 60\n", encoding="utf-8")

    res = cl.detect_active_topology(tmp_path)
    assert res["topology"] == "autopilot_reflex"
    assert res["autopilot_enabled"] is True
    assert res["reflex_enabled"] is True


# ---------------------------------------------------------------------------
# 4. Single-Owner Event Authority Resolution
# ---------------------------------------------------------------------------


def test_resolve_single_owner_authority_matrix() -> None:
    for topo in cl.TOPOLOGIES:
        r_ready = cl.resolve_single_owner_authority(topo, "card_ready_unclaimed")
        assert r_ready["primary_owner"] in cl.CONTROL_ACTORS
        assert r_ready["escalation_path"][-1] == "human"
        assert r_ready["primary_owner"] not in r_ready["forbidden_competing_actors"]
        assert "human" not in r_ready["forbidden_competing_actors"]

        # Human-only / quarantined events NEVER auto-dispatch in ANY topology
        for human_ev in ("inbox_new_drop", "email_intake_drop", "decision_pending", "human_only_capability"):
            r_hum = cl.resolve_single_owner_authority(topo, human_ev)
            assert r_hum["primary_owner"] == "human"
            assert r_hum["can_auto_dispatch"] is False
            assert r_hum["escalation_path"] == ["human"]

    assert cl.resolve_single_owner_authority("autopilot_reflex", "verify_failed")["primary_owner"] == "autopilot"
    assert cl.resolve_single_owner_authority("autopilot_reflex", "verify_failed")["secondary_signal_actor"] == "reflex"
    assert cl.resolve_single_owner_authority("hybrid_cos_swarm", "promoted_intake_card")["primary_owner"] == "cos"
    assert cl.resolve_single_owner_authority("multi_swarm", "route_to_swarm")["primary_owner"] == "swarm_coordinator"

    unk = cl.resolve_single_owner_authority("bogus", "card_ready_unclaimed")
    assert unk["primary_owner"] == "human"
    assert unk["can_auto_dispatch"] is False


# ---------------------------------------------------------------------------
# 5. Cyclic Deadlock Detection
# ---------------------------------------------------------------------------


def test_detect_cyclic_dispatch_deadlock_trips_on_two_loops() -> None:
    history = [
        {"card_id": "S3-02b", "kind": "reflex_wake", "ts": 1000},
        {"card_id": "S3-02b", "kind": "autopilot_dispatch", "ts": 1010},
        {"card_id": "S3-02b", "kind": "verify_failed", "ts": 1020},
        {"card_id": "S3-02b", "kind": "rewind", "ts": 1030},
        {"card_id": "S3-02b", "kind": "reflex_wake", "ts": 1040},
        {"card_id": "S3-02b", "kind": "autopilot_dispatch", "ts": 1050},
        {"card_id": "S3-02b", "kind": "ci_failed", "ts": 1060},
        {"card_id": "S3-02b", "kind": "rewind", "ts": 1070},
    ]
    res = cl.detect_cyclic_dispatch_deadlock(history, card_id="S3-02b")
    assert res["cyclic_loop_detected"] is True
    assert res["cycle_count"] == 2

    # Unrelated card stays clean
    clean = cl.detect_cyclic_dispatch_deadlock(history, card_id="S3-02c")
    assert clean["cyclic_loop_detected"] is False
    assert clean["cycle_count"] == 0


def test_detect_cyclic_dispatch_deadlock_single_cycle_and_window_expiry() -> None:
    single = [
        {"card_id": "C-1", "kind": "reflex", "timestamp": "2026-12-10T01:00:00Z"},
        {"card_id": "C-1", "kind": "autopilot", "timestamp": "2026-12-10T01:01:00Z"},
        {"card_id": "C-1", "kind": "fail", "timestamp": "2026-12-10T01:02:00Z"},
        {"card_id": "C-1", "kind": "rewind", "timestamp": "2026-12-10T01:03:00Z"},
    ]
    assert cl.detect_cyclic_dispatch_deadlock(single, card_id="C-1", max_cycles=2)["cyclic_loop_detected"] is False
    assert cl.detect_cyclic_dispatch_deadlock(single, card_id="C-1", max_cycles=1)["cyclic_loop_detected"] is True

    # Old loop outside 3600s window + 1 recent loop -> does not trip max_cycles=2
    spread = [
        {"card_id": "C-1", "kind": "reflex", "ts": 100},
        {"card_id": "C-1", "kind": "autopilot", "ts": 110},
        {"card_id": "C-1", "kind": "fail", "ts": 120},
        {"card_id": "C-1", "kind": "rewind", "ts": 130},
        {"card_id": "C-1", "kind": "reflex", "ts": 10000},
        {"card_id": "C-1", "kind": "autopilot", "ts": 10010},
        {"card_id": "C-1", "kind": "fail", "ts": 10020},
        {"card_id": "C-1", "kind": "rewind", "ts": 10030},
    ]
    res = cl.detect_cyclic_dispatch_deadlock(spread, card_id="C-1", max_cycles=2, window_seconds=3600)
    assert res["cyclic_loop_detected"] is False
    assert res["cycle_count"] == 1


def test_detect_cyclic_dispatch_deadlock_fail_reentry_without_rewind() -> None:
    history = [
        {"card_id": "C-2", "kind": "reflex"},
        {"card_id": "C-2", "kind": "autopilot"},
        {"card_id": "C-2", "kind": "verify_failed"},
        {"card_id": "C-2", "kind": "reflex"},
        {"card_id": "C-2", "kind": "autopilot"},
        {"card_id": "C-2", "kind": "verify_failed"},
    ]
    res = cl.detect_cyclic_dispatch_deadlock(history, card_id="C-2", max_cycles=2)
    assert res["cyclic_loop_detected"] is True
    assert res["cycle_count"] == 2


# ---------------------------------------------------------------------------
# 6. Multi-Swarm Routing & End-to-End Scenarios
# ---------------------------------------------------------------------------


def test_route_control_event_multi_swarm_and_hybrid_to_epic(tmp_path: Path) -> None:
    # Multi-swarm routing to active pre-verify epic
    res_ms = cl.route_control_event(
        tmp_path,
        event_kind="card_ready_unclaimed",
        actor="swarm_coordinator",
        target_epic="specs/EPIC_030_V19",
        card_id="S3-02b",
        active_swarms=["EPIC_030_V19", "EPIC_031_HRD"],
    )
    assert res_ms["topology"] == "multi_swarm"
    assert res_ms["decision"] == "allow_dispatch"
    assert res_ms["allowed"] is True
    assert res_ms["owner"] == "swarm_coordinator"
    assert res_ms["route_target"] == "--to-epic EPIC_030_V19"

    # Hybrid CoS+Swarm infers sole active swarm and blocks competing actors
    res_hybrid_cos = cl.route_control_event(
        tmp_path,
        event_kind="promoted_intake_card",
        actor="cos",
        active_swarms=["EPIC_030_V19"],
        has_cos=True,
    )
    assert res_hybrid_cos["topology"] == "hybrid_cos_swarm"
    assert res_hybrid_cos["decision"] == "allow_dispatch"
    assert res_hybrid_cos["route_target"] == "--to-epic EPIC_030_V19"

    # Competing autopilot in hybrid_cos_swarm cannot double-dispatch
    res_hybrid_ap = cl.route_control_event(
        tmp_path,
        event_kind="promoted_intake_card",
        actor="autopilot",
        target_epic="EPIC_030_V19",
        active_swarms=["EPIC_030_V19"],
        has_cos=True,
        autopilot_enabled=True,
    )
    assert res_hybrid_ap["decision"] == "deny_non_authoritative_actor"
    assert res_hybrid_ap["allowed"] is False
    assert res_hybrid_ap["owner"] == "cos"
    assert res_hybrid_ap["route_target"] == "delegate_to:cos"


def test_route_control_event_quarantine_and_no_watcher_and_post_verify(tmp_path: Path) -> None:
    # 1. Quarantined INB-* drop blocked for non-human actors
    q_res = cl.route_control_event(
        tmp_path,
        event_kind="inbox_new_drop",
        actor="cos",
        card_id="INB-20261210-001",
        target_epic="EPIC_030_V19",
        active_swarms=["EPIC_030_V19"],
        has_cos=True,
    )
    assert q_res["decision"] == "hold_quarantine_for_triage"
    assert q_res["allowed"] is False
    assert q_res["route_target"] == "owner_inbox_hold"
    assert q_res["owner"] == "human"

    # 2. Watcher inactive -> hold_for_human_triage (never drops notice)
    nw_res = cl.route_control_event(
        tmp_path,
        event_kind="card_ready_unclaimed",
        actor="cos",
        has_cos=True,
        watcher_active=False,
    )
    assert nw_res["decision"] == "hold_for_human_triage"
    assert nw_res["allowed"] is False
    assert nw_res["route_target"] == "owner_inbox_hold"

    # 3. Post-verify swarm freeze -> queue_next_wave_hold for non-human
    pv_res = cl.route_control_event(
        tmp_path,
        event_kind="promoted_intake_card",
        actor="cos",
        target_epic="EPIC_030_V19",
        active_swarms=[{"epic": "EPIC_030_V19", "post_verify": True}, {"epic": "EPIC_031_HRD", "post_verify": False}],
        has_cos=True,
    )
    assert pv_res["decision"] == "queue_next_wave_hold"
    assert pv_res["allowed"] is False
    assert pv_res["route_target"] == "queue_next_wave:EPIC_030_V19"

    # 4. Human may override post-verify explicitly, and is blocked if explicit_human_override=False
    hum_blocked = cl.route_control_event(
        tmp_path,
        event_kind="promoted_intake_card",
        actor="human",
        target_epic="EPIC_030_V19",
        target_swarm_post_verify=True,
        active_swarms=["EPIC_030_V19"],
        has_cos=True,
        explicit_human_override=False,
    )
    assert hum_blocked["decision"] == "queue_next_wave_hold"
    assert hum_blocked["allowed"] is False

    hum_override = cl.route_control_event(
        tmp_path,
        event_kind="promoted_intake_card",
        actor="human",
        target_epic="EPIC_030_V19",
        target_swarm_post_verify=True,
        active_swarms=["EPIC_030_V19"],
        has_cos=True,
        explicit_human_override=True,
    )
    assert hum_override["decision"] == "allow_human_override"
    assert hum_override["allowed"] is True
    assert hum_override["route_target"] == "--to-epic EPIC_030_V19"
    assert hum_override["requires_explicit_override"] is True


def test_route_control_event_cyclic_deadlock_and_human_only_event_and_offline_epic(tmp_path: Path) -> None:
    history = [
        {"card_id": "S3-02b", "kind": "reflex", "ts": 100},
        {"card_id": "S3-02b", "kind": "autopilot", "ts": 110},
        {"card_id": "S3-02b", "kind": "verify_failed", "ts": 120},
        {"card_id": "S3-02b", "kind": "rewind", "ts": 130},
        {"card_id": "S3-02b", "kind": "reflex", "ts": 140},
        {"card_id": "S3-02b", "kind": "autopilot", "ts": 150},
        {"card_id": "S3-02b", "kind": "ci_failed", "ts": 160},
        {"card_id": "S3-02b", "kind": "rewind", "ts": 170},
    ]
    cyc_res = cl.route_control_event(
        tmp_path,
        event_kind="reflex_wake",
        actor="autopilot",
        card_id="S3-02b",
        history_events=history,
        autopilot_enabled=True,
        reflex_enabled=True,
    )
    assert cyc_res["decision"] == "halt_cyclic_deadlock"
    assert cyc_res["allowed"] is False
    assert cyc_res["route_target"] == "owner_inbox_hold"
    assert cyc_res["cyclic_loop_detected"] is True

    # Human-only event cannot be auto-dispatched by cos
    dec_res = cl.route_control_event(
        tmp_path,
        event_kind="decision_pending",
        actor="cos",
        has_cos=True,
    )
    assert dec_res["decision"] == "hold_for_human_triage"
    assert dec_res["owner"] == "human"
    assert dec_res["route_target"] == "owner_inbox_hold"

    # Target epic not running when other swarms are active -> offline_epic_queue
    off_res = cl.route_control_event(
        tmp_path,
        event_kind="route_to_swarm",
        actor="cos",
        target_epic="EPIC_999_OFFLINE",
        active_swarms=["EPIC_030_V19"],
        has_cos=True,
    )
    assert off_res["decision"] == "allow_dispatch"
    assert off_res["target_swarm_active"] is False
    assert off_res["route_target"] == "offline_epic_queue:EPIC_999_OFFLINE"


def test_route_control_event_detects_disk_epic_post_verify_freeze(tmp_path: Path) -> None:
    ep_dir = tmp_path / "specs" / "EPIC_010_FRZ" / "_eos"
    (ep_dir / "work").mkdir(parents=True)
    (ep_dir / "EPIC.md").write_text(
        "---\nid: EPIC_010_FRZ\ntitle: Frozen\nstatus: active\npost_verify_freeze: true\n---\n",
        encoding="utf-8",
    )
    res = cl.route_control_event(
        tmp_path,
        event_kind="promoted_intake_card",
        actor="cos",
        target_epic="EPIC_010_FRZ",
        active_swarms=["EPIC_010_FRZ"],
        has_cos=True,
    )
    assert res["target_swarm_post_verify"] is True
    assert res["decision"] == "queue_next_wave_hold"
    assert res["route_target"] == "queue_next_wave:EPIC_010_FRZ"


def test_route_control_event_detects_disk_quarantined_inbox_card(tmp_path: Path) -> None:
    inb_dir = tmp_path / "specs" / "EPIC_000_INBOX" / "_eos"
    (inb_dir / "work").mkdir(parents=True)
    (inb_dir / "EPIC.md").write_text(
        "---\nid: EPIC_000_INBOX\ntitle: Inbox\nkind: triage_inbox\nauto_dispatch: false\nstatus: active\n---\n",
        encoding="utf-8",
    )
    (inb_dir / "work" / "INB-20261210-009.md").write_text(
        "---\nid: INB-20261210-009\ntitle: Untrusted drop\nstatus: todo\nquarantine: true\n---\n",
        encoding="utf-8",
    )
    res = cl.route_control_event(
        tmp_path,
        event_kind="card_ready_unclaimed",
        actor="autopilot",
        card_id="INB-20261210-009",
        autopilot_enabled=True,
    )
    assert res["item_quarantined"] is True
    assert res["decision"] == "hold_quarantine_for_triage"
    assert res["route_target"] == "owner_inbox_hold"


def test_symlinked_eos_local_and_solo_actor_rejection(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}_outside"
    outside.mkdir(exist_ok=True)
    (outside / "reflex.yaml").write_text("cooldown_seconds: 10\n", encoding="utf-8")
    (tmp_path / ".eos-local").symlink_to(outside)

    topo = cl.detect_active_topology(tmp_path)
    assert topo["topology"] == "solo"
    assert topo["reflex_enabled"] is False
    assert any("symlinked" in w.lower() for w in topo["warnings"])

    solo_deny = cl.route_control_event(tmp_path, event_kind="card_ready_unclaimed", actor="cos")
    assert solo_deny["topology"] == "solo"
    assert solo_deny["decision"] == "deny_non_authoritative_actor"
    assert solo_deny["owner"] == "human"
    assert solo_deny["route_target"] == "owner_inbox_hold"
