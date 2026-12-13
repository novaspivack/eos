"""Regression tests for EPIC_045_AP2 BUG-001 cross-epic worktree and card_uid isolation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
for _p in (str(REPO_ROOT), str(FRAMEWORK_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_autopilot_kernel  # noqa: E402
import cns_control_loops  # noqa: E402
import cns_mandates  # noqa: E402
import cns_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
from modules.autopilot import autopilot  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_multi_epic_repo(tmp_path: Path) -> tuple[Path, Path, Path]:
    repo = tmp_path / "ap2-iso-repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "CNS Test")
    _git(repo, "config", "user.email", "cns-test@example.com")

    cns_dir = repo / "cns"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")
    (cns_dir / "cns_repo_config.yaml").write_text(
        "repo_id: ap2-iso-repo\n"
        "brief:\n"
        "  footer_template: portable\n"
        "modules: [autopilot]\n",
        encoding="utf-8",
    )

    ep_a_dir = repo / "specs" / "EPIC_001_AAA"
    ep_b_dir = repo / "specs" / "EPIC_002_BBB"
    epic_mod.init_epic(ep_a_dir, "EPIC_001_AAA", "Epic Alpha", light=False, scope="Alpha scope.")
    epic_mod.init_epic(ep_b_dir, "EPIC_002_BBB", "Epic Beta", light=False, scope="Beta scope.")

    ep_a = epic_mod.load_epic(ep_a_dir)
    ep_b = epic_mod.load_epic(ep_b_dir)
    epic_mod.new_card(
        ep_a,
        "S1-01",
        "Alpha card",
        "S1",
        lane="core",
        owns_paths=["src/alpha.py"],
        scope="Implement alpha.",
        acceptance="Alpha passes.",
    )
    epic_mod.new_card(
        ep_b,
        "S1-01",
        "Beta card",
        "S1",
        lane="core",
        owns_paths=["src/beta.py"],
        scope="Implement beta.",
        acceptance="Beta passes.",
    )

    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "alpha.py").write_text("ALPHA = 1\n", encoding="utf-8")
    (repo / "src" / "beta.py").write_text("BETA = 1\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n", encoding="utf-8")

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial multi-epic repo")
    return repo, ep_a_dir, ep_b_dir


def _write_0600_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


# ---------------------------------------------------------------------------
# 1. Cross-epic worktree directory naming & legacy discovery compatibility
# ---------------------------------------------------------------------------


def test_spawn_worktree_isolates_epics_and_preserves_legacy_discovery(tmp_path: Path) -> None:
    repo, ep_a_dir, ep_b_dir = _init_multi_epic_repo(tmp_path)

    sp_a = cns_worktree.spawn_worktree(repo, "EPIC_001_AAA", "S1-01", epoch=1, base_ref="main")
    sp_b = cns_worktree.spawn_worktree(repo, "EPIC_002_BBB", "S1-01", epoch=1, base_ref="main")

    wt_a = Path(sp_a["worktree"])
    wt_b = Path(sp_b["worktree"])
    assert wt_a != wt_b
    assert wt_a.name == "ap2-iso-repo-wt-EPIC_001_AAA-S1-01-e1"
    assert wt_b.name == "ap2-iso-repo-wt-EPIC_002_BBB-S1-01-e1"
    assert wt_a.is_dir() and wt_b.is_dir()
    assert sp_a["forked_from"]["card_uid"] == "EPIC_001_AAA/S1-01"
    assert sp_b["forked_from"]["card_uid"] == "EPIC_002_BBB/S1-01"

    # Legacy worktree (<repo>-wt-<card>-e<epoch>) remains discoverable & classified as eos.
    legacy_wt = tmp_path / "ap2-iso-repo-wt-S1-99-e1"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_001_AAA/S1-99", str(legacy_wt), "main")

    discovered = {Path(w["path"]): w for w in cns_worktree.discover_worktrees(repo)}
    assert Path(os.path.realpath(wt_a)) in discovered
    assert Path(os.path.realpath(wt_b)) in discovered
    assert Path(os.path.realpath(legacy_wt)) in discovered
    assert discovered[Path(os.path.realpath(legacy_wt))]["provider"] == "eos"
    assert discovered[Path(os.path.realpath(legacy_wt))]["is_linked"] is True

    # Very long epic_id stays within safe filename bounds.
    long_epic = "EPIC_" + ("X" * 220)
    sp_long = cns_worktree.spawn_worktree(repo, long_epic, "S1-01", epoch=1, base_ref="main")
    assert len(Path(sp_long["worktree"]).name) <= 200
    assert Path(sp_long["worktree"]).is_dir()

    # Concurrent claim_card(worktree="auto") across two epics sharing S1-01 succeeds cleanly.
    repo2, ep2_a_dir, ep2_b_dir = _init_multi_epic_repo(tmp_path / "concurrent")
    ep_a = epic_mod.load_epic(ep2_a_dir)
    ep_b = epic_mod.load_epic(ep2_b_dir)

    def _claim(ep_obj: epic_mod.Epic, card_id: str, agent: str) -> str:
        c_path = epic_mod.claim_card(ep_obj, card_id, agent=agent, worktree="auto")
        return str(epic_mod.parse_card(c_path).opt("worktree") or "")

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_a = pool.submit(_claim, ep_a, "S1-01", "worker-alpha")
        fut_b = pool.submit(_claim, ep_b, "S1-01", "worker-beta")
        claimed_wt_a = Path(fut_a.result())
        claimed_wt_b = Path(fut_b.result())

    assert claimed_wt_a != claimed_wt_b
    assert claimed_wt_a.is_dir() and claimed_wt_b.is_dir()
    assert "EPIC_001_AAA" in claimed_wt_a.name
    assert "EPIC_002_BBB" in claimed_wt_b.name


# ---------------------------------------------------------------------------
# 2. Decision ledger & rollback fence scoping in resolve_blocking_decisions()
# ---------------------------------------------------------------------------


def test_resolve_blocking_decisions_scoped_by_epic_and_card_uid(tmp_path: Path) -> None:
    repo, ep_a_dir, ep_b_dir = _init_multi_epic_repo(tmp_path)
    ep_a = epic_mod.load_epic(ep_a_dir)
    ep_b = epic_mod.load_epic(ep_b_dir)
    cards_a, _ = epic_mod.load_cards(ep_a)
    cards_b, _ = epic_mod.load_cards(ep_b)

    # Register DEC-01 in EPIC_001_AAA blocking bare "S1-01" and DEC-02 blocking qualified "EPIC_001_AAA/S1-01".
    cns_mandates.register_decision(
        repo,
        "DEC-01",
        title="Alpha blocker 1",
        epic="EPIC_001_AAA",
        owner_agent="worker-alpha",
        actor_type="agent",
        target_paths=["src/alpha_dec.py"],
        blocked_cards=["S1-01"],
    )
    cns_mandates.register_decision(
        repo,
        "DEC-02",
        title="Alpha blocker 2",
        epic="EPIC_001_AAA",
        owner_agent="worker-alpha",
        actor_type="agent",
        target_paths=["src/alpha_dec2.py"],
        blocked_cards=["EPIC_001_AAA/S1-01"],
    )

    blockers_a = cns_mandates.resolve_blocking_decisions(repo, ep_a_dir, cards_a["S1-01"], all_cards=cards_a)
    assert {b["decision_id"] for b in blockers_a} == {"DEC-01", "DEC-02"}

    # Even with epic_root=None, Card.path resolves EPIC_002_BBB and must NOT inherit EPIC_001_AAA blockers.
    assert cns_mandates.resolve_blocking_decisions(repo, ep_b_dir, cards_b["S1-01"], all_cards=cards_b) == []
    assert cns_mandates.resolve_blocking_decisions(repo, None, cards_b["S1-01"], all_cards=cards_b) == []

    # Rollback fence scoped to EPIC_001_AAA/S1-01 must NOT block EPIC_002_BBB/S1-01.
    fence_path = repo / ".cns-local" / "rollback_fence.json"
    _write_0600_json(
        fence_path,
        {
            "active": True,
            "decision_id": "DEC-01",
            "epic": "EPIC_001_AAA",
            "affected_cards": ["S1-01"],
            "reason": "Rollback alpha S1-01",
        },
    )
    b_fence_a = cns_mandates.resolve_blocking_decisions(repo, ep_a_dir, cards_a["S1-01"], all_cards=cards_a)
    assert any(b["block_type"] == "rollback_fence" for b in b_fence_a)
    assert cns_mandates.resolve_blocking_decisions(repo, ep_b_dir, cards_b["S1-01"], all_cards=cards_b) == []

    # Legacy fallback: fence without epic/decision metadata still blocks bare card_id.
    _write_0600_json(
        fence_path,
        {
            "active": True,
            "affected_cards": ["S1-01"],
            "reason": "Legacy repo-wide fence",
        },
    )
    b_legacy = cns_mandates.resolve_blocking_decisions(repo, ep_b_dir, cards_b["S1-01"], all_cards=cards_b)
    assert len(b_legacy) == 1 and b_legacy[0]["block_type"] == "rollback_fence"


# ---------------------------------------------------------------------------
# 3. is_rollback_fence_active() & dispatch_autopilot() cross-epic isolation
# ---------------------------------------------------------------------------


def test_is_rollback_fence_active_and_autopilot_dispatch_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_a_dir, ep_b_dir = _init_multi_epic_repo(tmp_path)

    cns_mandates.register_decision(
        repo,
        "DEC-10",
        title="Alpha rollback decision",
        epic="EPIC_001_AAA",
        owner_agent="worker-alpha",
        actor_type="agent",
        target_paths=["src/alpha.py"],
        blocked_cards=["S1-01"],
    )

    fence_path = repo / ".cns-local" / "rollback_fence.json"
    # Even when affected_cards stores bare "S1-01", decision_id's epic scopes the fence to EPIC_001_AAA.
    _write_0600_json(
        fence_path,
        {
            "active": True,
            "decision_id": "DEC-10",
            "affected_cards": ["S1-01"],
            "reason": "Alpha rollback",
        },
    )

    assert autopilot.is_rollback_fence_active(repo, card_id="S1-01", epic_id="EPIC_001_AAA") is True
    assert autopilot.is_rollback_fence_active(repo, card_uid="EPIC_001_AAA/S1-01") is True
    assert autopilot.is_rollback_fence_active(repo, card_id="EPIC_001_AAA/S1-01") is True

    assert autopilot.is_rollback_fence_active(repo, card_id="S1-01", epic_id="EPIC_002_BBB") is False
    assert autopilot.is_rollback_fence_active(repo, card_uid="EPIC_002_BBB/S1-01") is False
    assert autopilot.is_rollback_fence_active(repo, card_id="EPIC_002_BBB/S1-01") is False
    assert autopilot.is_rollback_fence_active(repo, epic_id="EPIC_002_BBB") is False

    # Qualified affected_cards without decision_ledger epic also isolates cleanly.
    _write_0600_json(
        fence_path,
        {
            "active": True,
            "decision_id": "DEC-UNLISTED",
            "affected_cards": ["EPIC_001_AAA/S1-01"],
        },
    )
    assert autopilot.is_rollback_fence_active(repo, card_uid="EPIC_001_AAA/S1-01") is True
    assert autopilot.is_rollback_fence_active(repo, card_uid="EPIC_002_BBB/S1-01") is False
    assert autopilot.is_rollback_fence_active(repo, epic_id="EPIC_002_BBB") is False

    # Autopilot dry-run dispatch on EPIC_002_BBB succeeds while EPIC_001_AAA/S1-01 is fenced & decision-blocked.
    res_b = autopilot.dispatch_epic(
        repo,
        epic_path=ep_b_dir,
        dry_run=True,
        runner_name="dry-run",
    )
    assert res_b["ok"] is True
    assert res_b["gate_allowed"] is True
    assert res_b["rollback_fence_active"] is False
    assert [d["card_uid"] for d in res_b["dispatched"]] == ["EPIC_002_BBB/S1-01"]

    res_a = autopilot.dispatch_epic(
        repo,
        epic_path=ep_a_dir,
        card_id="S1-01",
        dry_run=True,
        runner_name="dry-run",
    )
    assert res_a["gate_allowed"] is False


# ---------------------------------------------------------------------------
# 4. ResultsLedger.tombstone_cards() cross-epic isolation & legacy fallback
# ---------------------------------------------------------------------------


def test_results_ledger_tombstone_cards_scoped_by_card_uid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, _ep_a_dir, _ep_b_dir = _init_multi_epic_repo(tmp_path)

    ledger = cns_autopilot_kernel.ResultsLedger(repo)
    e_alpha = ledger.record_outcome(
        "win",
        card_uid="EPIC_001_AAA/S1-01",
        card_id="S1-01",
        epic_id="EPIC_001_AAA",
        summary="alpha win",
    )
    e_beta = ledger.record_outcome(
        "win",
        card_uid="EPIC_002_BBB/S1-01",
        card_id="S1-01",
        epic_id="EPIC_002_BBB",
        summary="beta win",
    )
    e_legacy = ledger.record_outcome(
        "win",
        card_uid="",
        card_id="S1-01",
        epic_id="",
        summary="legacy win without epic",
    )

    # Even when epic.py passes both bare "S1-01" and qualified "EPIC_001_AAA/S1-01",
    # EPIC_002_BBB/S1-01 must NOT be tombstoned.
    tomb = ledger.tombstone_cards(
        ["S1-01", "EPIC_001_AAA/S1-01"],
        "DEC-RB-1",
        reason="alpha rollback",
    )
    assert set(tomb["tombstoned_seqs"]) == {e_alpha["seq"], e_legacy["seq"]}

    by_seq = {e["seq"]: e for e in ledger.list_entries(limit=10)}
    assert by_seq[e_alpha["seq"]]["status"] == "tombstoned_by_rollback"
    assert by_seq[e_legacy["seq"]]["status"] == "tombstoned_by_rollback"
    assert by_seq[e_beta["seq"]].get("status") != "tombstoned_by_rollback"

    # Explicit epic_id with bare card_ids also isolates strictly from EPIC_001_AAA.
    tomb_b = ledger.tombstone_cards(
        ["S1-01"],
        "DEC-RB-2",
        reason="beta rollback",
        epic_id="EPIC_002_BBB",
    )
    assert e_beta["seq"] in tomb_b["tombstoned_seqs"]
    by_seq_after = {e["seq"]: e for e in ledger.list_entries(limit=10)}
    assert by_seq_after[e_beta["seq"]]["tombstoned_by_decision"] == "DEC-RB-2"
    assert by_seq_after[e_alpha["seq"]]["tombstoned_by_decision"] == "DEC-RB-1"


# ---------------------------------------------------------------------------
# 5. collect_dispatch_cycle_history() & deadlock detector isolation
# ---------------------------------------------------------------------------


def test_collect_dispatch_cycle_history_isolated_by_epic_and_card_uid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, _ep_a_dir, ep_b_dir = _init_multi_epic_repo(tmp_path)
    local_dir = repo / ".cns-local"
    local_dir.mkdir(parents=True, exist_ok=True)

    _write_0600_json(
        local_dir / "reflex_state.json",
        {
            "dedup_history": [
                {
                    "card_id": "S1-01",
                    "epic_id": "EPIC_001_AAA",
                    "card_hop_key": "card:EPIC_001_AAA/S1-01",
                    "phase": "reflex",
                    "timestamp": "2026-12-13T01:00:00Z",
                },
                {
                    "card_id": "S1-01",
                    "epic_id": "EPIC_001_AAA",
                    "card_hop_key": "card:EPIC_001_AAA/S1-01",
                    "phase": "reflex",
                    "timestamp": "2026-12-13T01:02:00Z",
                },
            ]
        },
    )
    _write_0600_json(
        local_dir / "autopilot_journal.json",
        {
            "entries": {
                "run-a-1": {
                    "epic_id": "EPIC_001_AAA",
                    "card_id": "S1-01",
                    "card_uid": "EPIC_001_AAA/S1-01",
                    "phase": "FAILED",
                    "retries_used": 1,
                    "created_at": "2026-12-13T01:00:10Z",
                    "updated_at": "2026-12-13T01:00:20Z",
                },
                "run-a-2": {
                    "epic_id": "EPIC_001_AAA",
                    "card_id": "S1-01",
                    "card_uid": "EPIC_001_AAA/S1-01",
                    "phase": "ABORTED",
                    "retries_used": 1,
                    "created_at": "2026-12-13T01:02:10Z",
                    "updated_at": "2026-12-13T01:02:20Z",
                },
            }
        },
    )
    att_a = local_dir / "attempts" / "EPIC_001_AAA" / "S1-01"
    att_a.mkdir(parents=True, exist_ok=True)
    (att_a / "epoch_1.json").write_text(
        json.dumps({"card_id": "S1-01", "epic_id": "EPIC_001_AAA", "archived_at": "2026-12-13T01:01:00Z"}),
        encoding="utf-8",
    )
    (att_a / "epoch_2.json").write_text(
        json.dumps({"card_id": "S1-01", "epic_id": "EPIC_001_AAA", "archived_at": "2026-12-13T01:03:00Z"}),
        encoding="utf-8",
    )

    hist_a = cns_control_loops.collect_dispatch_cycle_history(repo, card_uid="EPIC_001_AAA/S1-01")
    assert len(hist_a) >= 6
    assert all(ev.get("epic_id") == "EPIC_001_AAA" for ev in hist_a)
    dl_a = cns_control_loops.detect_cyclic_dispatch_deadlock(
        hist_a,
        card_id="S1-01",
        epic_id="EPIC_001_AAA",
        max_cycles=2,
    )
    assert dl_a["cyclic_loop_detected"] is True

    # EPIC_002_BBB/S1-01 must have zero cycle history and zero deadlock leakage.
    hist_b = cns_control_loops.collect_dispatch_cycle_history(repo, card_uid="EPIC_002_BBB/S1-01")
    assert hist_b == []
    all_hist = cns_control_loops.collect_dispatch_cycle_history(repo)
    dl_b = cns_control_loops.detect_cyclic_dispatch_deadlock(
        all_hist,
        card_id="S1-01",
        epic_id="EPIC_002_BBB",
        max_cycles=2,
    )
    assert dl_b["cyclic_loop_detected"] is False

    # Autopilot dispatch on EPIC_002_BBB/S1-01 must NOT trip cyclic deadlock from EPIC_001_AAA/S1-01.
    res_b = autopilot.dispatch_epic(
        repo,
        epic_path=ep_b_dir,
        card_id="S1-01",
        dry_run=True,
        runner_name="dry-run",
    )
    assert res_b["ok"] is True
    assert res_b["cyclic_loop_detected"] is False

    # Legacy records lacking epic metadata still surface as safe fallback.
    _write_0600_json(
        local_dir / "reflex_state.json",
        {
            "dedup_history": [
                {"card_id": "S1-01", "phase": "reflex", "timestamp": "2026-12-13T02:00:00Z"},
            ]
        },
    )
    hist_b_legacy = cns_control_loops.collect_dispatch_cycle_history(repo, card_uid="EPIC_002_BBB/S1-01")
    assert len(hist_b_legacy) == 1
    assert hist_b_legacy[0]["card_id"] == "S1-01"
