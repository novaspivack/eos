"""Tests for EPIC_003_SYN Wave 1 atomic Kanban reorder, sparse midpoints, CAS, Quick Add, and unified sorting."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_board
import eos_control
import epic
import streams


def _make_sync_repo(tmp_path: Path) -> tuple[Path, Path, epic.Epic]:
    repo = tmp_path / "sync_repo"
    repo.mkdir()
    (repo / ".git").mkdir()

    eos_dir = repo / "eos"
    eos_dir.mkdir()
    cfg_path = eos_dir / "eos_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: sync-demo\n"
        "approval_authority: Nova\n"
        "epic_id:\n"
        "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$\n"
        "  allow_lowercase_folder: false\n"
        "  logical_id_map: {}\n"
        "push_policy: no_push\n"
        "worktree:\n"
        "  enabled: false\n"
        "validate:\n"
        "  worktree_check: false\n"
        "  plugins: []\n"
        "render:\n"
        "  plugins: []\n"
        "tool_path: eos/epic.py\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Build Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs/IN-PROCESS\n",
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_SYN"
    epic.init_epic(ep_dir, "EPIC_001_SYN", "Kanban Sync Epic", light=False, scope="Test atomic reorder.")
    ep = epic.load_epic(ep_dir)
    return repo, cfg_path, ep


def test_unified_comparator_and_node_parity(tmp_path: Path) -> None:
    _repo, _cfg, ep = _make_sync_repo(tmp_path)
    epic.new_card(ep, "S1-10", "Tenth card", "S1", scope="Ten.", status="todo")
    epic.new_card(ep, "S1-02", "Second card", "S1", scope="Two.", status="todo")
    epic.new_card(ep, "BUG-01", "Critical P0 bug", "BUG", kind="bug", severity="P0", scope="P0.", status="todo")
    epic.new_card(ep, "BUG-02", "Medium P2 bug", "BUG", kind="bug", severity="P2", scope="P2.", status="todo")
    epic.new_card(ep, "S1-01", "Top ranked", "S1", scope="Ranked.", status="todo")
    epic.set_card_priority(ep, "S1-01", 500)
    epic.set_card_priority(ep, "BUG-02", 500)

    cards, _ = epic.load_cards(ep)
    py_sorted = [c.id for c in sorted(cards.values(), key=eos_control.card_queue_sort_key)]
    # S1-01 & BUG-02 both have priority 500 (S1 stage < BUG stage);
    # then unranked P0 bug (BUG-01), then S1-02 before S1-10 (natural key).
    assert py_sorted == ["S1-01", "BUG-02", "BUG-01", "S1-02", "S1-10"]

    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary unavailable")

    js_items = [
        {
            "id": c.id,
            "uid": f"{ep.name}/{c.id}",
            "epic_id": ep.name,
            "item_kind": "card",
            "stage": c.stage,
            "status": c.status,
            "priority": eos_control._card_priority(c),
            "kind": c.opt("kind") or "",
            "severity": c.opt("severity") or "",
            "is_bug": epic.is_bug_card(c),
            "tags": c.lst("tags"),
        }
        for c in cards.values()
    ]
    # Also test priority tie detection in Node
    js_script = f"""
const app = require({json.dumps(str(FRAMEWORK / "site_assets" / "app.js"))});
const items = {json.dumps(js_items)};
const sortedIds = app.sortKanbanItems(items).map((x) => x.id);
const ties = Array.from(app.findPriorityTies(items)).sort();
// Non-todo or different-epic items must not count as ties
const mixed = [
  {{ uid: "E1/A", epic_id: "E1", item_kind: "card", status: "todo", priority: 100 }},
  {{ uid: "E1/B", epic_id: "E1", item_kind: "card", status: "done", priority: 100 }},
  {{ uid: "E2/C", epic_id: "E2", item_kind: "card", status: "todo", priority: 100 }},
];
const mixedTies = Array.from(app.findPriorityTies(mixed));
console.log(JSON.stringify({{ sortedIds, ties, mixedTies }}));
"""
    proc = subprocess.run([node_bin, "-e", js_script], capture_output=True, text=True, check=True)
    res = json.loads(proc.stdout)
    assert res["sortedIds"] == py_sorted
    assert res["ties"] == ["EPIC_001_SYN/BUG-02", "EPIC_001_SYN/S1-01"]
    assert res["mixedTies"] == []


def test_single_lock_no_nested_board_lock_and_sparse_midpoint_single_file_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _cfg, ep = _make_sync_repo(tmp_path)
    for idx, prio in enumerate((1000, 2000, 3000, 4000), start=1):
        cid = f"S1-0{idx}"
        epic.new_card(ep, cid, f"Card {idx}", "S1", scope=f"Scope {idx}.", status="todo")
        epic.set_card_priority(ep, cid, prio)

    # Track lock acquisition discipline
    epic_lock_calls = 0
    in_epic_lock = False
    board_lock_calls = 0
    orig_epic_lock = epic.epic_lock
    orig_board_lock = eos_board.board_lock

    @contextlib.contextmanager
    def spy_epic_lock(epic_obj: Any):
        nonlocal epic_lock_calls, in_epic_lock
        assert not in_epic_lock, "Re-entrant epic_lock detected!"
        epic_lock_calls += 1
        in_epic_lock = True
        try:
            with orig_epic_lock(epic_obj):
                yield
        finally:
            in_epic_lock = False

    @contextlib.contextmanager
    def spy_board_lock(repo_root: Any):
        nonlocal board_lock_calls
        assert not in_epic_lock, "Nested board_lock inside epic_lock is strictly forbidden!"
        board_lock_calls += 1
        with orig_board_lock(repo_root) as bdir:
            yield bdir

    monkeypatch.setattr(epic, "epic_lock", spy_epic_lock)
    monkeypatch.setattr(eos_board, "board_lock", spy_board_lock)

    # Record untouched siblings' exact bytes & mtime_ns before drag
    untouched_before = {
        cid: (
            (ep.work / f"{cid}.md").read_bytes(),
            (ep.work / f"{cid}.md").stat().st_mtime_ns,
        )
        for cid in ("S1-01", "S1-02", "S1-03")
    }
    time.sleep(0.02)

    cards_pre, _ = epic.load_cards(ep)
    rev0 = eos_control.compute_queue_rev_unlocked(ep, cards_pre, repo, epic_mod=epic)
    assert rev0.startswith("q0:")

    # Drag S1-04 (4000) between S1-01 (1000) and S1-02 (2000) -> midpoint 1500
    res = eos_control.reorder_cards(
        repo,
        ep.name,
        ["S1-01", "S1-04", "S1-02", "S1-03"],
        dragged_card_id="S1-04",
        expected_queue_rev=rev0,
        epic_mod=epic,
    )
    assert epic_lock_calls == 1
    assert board_lock_calls >= 1
    assert res["updated_ids"] == ["S1-04"]
    assert res["updated_cards"] == [{"card_id": "S1-04", "old_priority": 4000, "priority": 1500}]
    assert res["rebalanced"] is False
    assert res["queue_rev"].startswith("q1:")
    assert res["queue_rev"] != rev0

    # Verify untouched siblings had ZERO writes/fsyncs (identical bytes and mtime_ns)
    for cid, (raw_bytes, mtime_ns) in untouched_before.items():
        p = ep.work / f"{cid}.md"
        assert p.read_bytes() == raw_bytes
        assert p.stat().st_mtime_ns == mtime_ns

    # Drag S1-03 (3000) to very top (ahead of S1-01 at 1000) -> 500
    res_top = eos_control.reorder_cards(
        repo,
        ep.name,
        ["S1-03", "S1-01", "S1-04", "S1-02"],
        dragged_card_id="S1-03",
        expected_queue_rev=res["queue_rev"],
        epic_mod=epic,
    )
    assert res_top["updated_ids"] == ["S1-03"]
    assert res_top["updated_cards"][0]["priority"] == 500

    # Drag S1-03 (500) to bottom (after S1-02 at 2000) -> 3000
    res_bot = eos_control.reorder_cards(
        repo,
        ep.name,
        ["S1-01", "S1-04", "S1-02", "S1-03"],
        dragged_card_id="S1-03",
        expected_queue_rev=res_top["queue_rev"],
        epic_mod=epic,
    )
    assert res_bot["updated_ids"] == ["S1-03"]
    assert res_bot["updated_cards"][0]["priority"] == 3000


def test_reorder_rebalance_on_tight_gap_cas_conflict_and_claimed_cards(tmp_path: Path) -> None:
    repo, _cfg, ep = _make_sync_repo(tmp_path)
    epic.new_card(ep, "S1-01", "Card 1", "S1", scope="1.", status="todo")
    epic.new_card(ep, "S1-02", "Card 2", "S1", scope="2.", status="todo")
    epic.new_card(ep, "S1-03", "Card 3", "S1", scope="3.", status="todo")
    epic.new_card(ep, "S1-04", "Claimed card", "S1", scope="4.", status="todo")
    epic.set_card_priority(ep, "S1-01", 1000)
    epic.set_card_priority(ep, "S1-02", 1001)  # gap < 2 between S1-01 and S1-02!
    epic.set_card_priority(ep, "S1-03", 2000)
    epic.set_status(ep, "S1-04", "in_progress", "Worker active", agent="worker-1")

    # 1. Stale expected_queue_rev -> 409 queue_rev_conflict
    cards_now, _ = epic.load_cards(ep)
    real_rev = eos_control.compute_queue_rev_unlocked(ep, cards_now, repo, epic_mod=epic)
    with pytest.raises(eos_control.ControlError) as exc_cas:
        eos_control.reorder_cards(
            repo,
            ep.name,
            ["S1-01", "S1-03", "S1-02"],
            dragged_card_id="S1-03",
            expected_queue_rev="q999:deadbeef",
            epic_mod=epic,
        )
    assert exc_cas.value.status == 409
    assert exc_cas.value.code == "queue_rev_conflict"
    assert exc_cas.value.extra["current_queue_rev"] == real_rev

    # 2. Dragging claimed card S1-04 -> 409 card_claimed_by_agent
    with pytest.raises(eos_control.ControlError) as exc_claimed:
        eos_control.reorder_cards(
            repo,
            ep.name,
            ["S1-04", "S1-01", "S1-02", "S1-03"],
            dragged_card_id="S1-04",
            expected_queue_rev=real_rev,
            epic_mod=epic,
        )
    assert exc_claimed.value.status == 409
    assert exc_claimed.value.code == "card_claimed_by_agent"

    # 3. Dragging S1-03 between S1-01 (1000) and S1-02 (1001) triggers clean 1000,2000,3000 rebalance
    #    while skipping S1-01 (already 1000), skipping S1-03 (already 2000), and skipping claimed S1-04!
    res = eos_control.reorder_cards(
        repo,
        ep.name,
        ["S1-01", "S1-03", "S1-02", "S1-04"],
        dragged_card_id="S1-03",
        expected_queue_rev=real_rev,
        epic_mod=epic,
    )
    assert res["rebalanced"] is True
    assert res["updated_ids"] == ["S1-02"]
    cards_after, _ = epic.load_cards(ep)
    assert eos_control._card_priority(cards_after["S1-01"]) == 1000
    assert eos_control._card_priority(cards_after["S1-03"]) == 2000
    assert eos_control._card_priority(cards_after["S1-02"]) == 3000
    assert epic.is_card_claimed(cards_after["S1-04"]) is True


def test_filtered_column_slot_preservation_and_blocked_by_open_deps(tmp_path: Path) -> None:
    repo, _cfg, ep = _make_sync_repo(tmp_path)
    epic.new_card(ep, "S1-01", "Hidden top", "S1", scope="1.", status="todo")
    epic.new_card(ep, "S1-02", "Visible prereq", "S1", scope="2.", status="todo")
    epic.new_card(ep, "S1-03", "Hidden mid", "S1", scope="3.", status="todo")
    epic.new_card(ep, "S1-04", "Visible dependent", "S1", depends_on=["S1-02"], scope="4.", status="todo")
    epic.set_card_priority(ep, "S1-01", 1000)
    epic.set_card_priority(ep, "S1-02", 2000)
    epic.set_card_priority(ep, "S1-03", 3000)
    epic.set_card_priority(ep, "S1-04", 4000)

    # Filtered column only shows ["S1-02", "S1-04"]; user drags S1-04 above S1-02
    res = eos_control.reorder_cards(
        repo,
        ep.name,
        ["S1-04", "S1-02"],
        dragged_card_id="S1-04",
        epic_mod=epic,
    )
    assert res["filtered_slot_mode"] is True
    cards_after, _ = epic.load_cards(ep)
    # Hidden cards S1-01 (1000) and S1-03 (3000) MUST NOT be clobbered!
    assert eos_control._card_priority(cards_after["S1-01"]) == 1000
    assert eos_control._card_priority(cards_after["S1-03"]) == 3000
    # Visible cards permuted ONLY their existing slots [2000, 4000]!
    assert eos_control._card_priority(cards_after["S1-04"]) == 2000
    assert eos_control._card_priority(cards_after["S1-02"]) == 4000

    # Dependency-inversion hint returned!
    assert res["blocked_by_open_deps"] == [
        {"card_id": "S1-04", "dep_id": "S1-02", "dep_title": "Visible prereq"}
    ]


def test_inbox_coalescing_15s_and_board_directive_outside_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _cfg, ep = _make_sync_repo(tmp_path)
    epic.new_card(ep, "S1-01", "Card 1", "S1", scope="1.", status="todo")
    epic.new_card(ep, "S1-02", "Card 2", "S1", scope="2.", status="todo")
    epic.set_card_priority(ep, "S1-01", 1000)
    epic.set_card_priority(ep, "S1-02", 2000)

    t0 = datetime(2026, 12, 5, 12, 0, 0, tzinfo=epic.ET)
    clock = {"now": t0}
    monkeypatch.setattr(epic, "now_et", lambda: clock["now"])

    r1 = eos_control.reorder_cards(repo, ep.name, ["S1-02", "S1-01"], dragged_card_id="S1-02", epic_mod=epic)
    assert r1["inbox_entry"]["coalesced"] is False

    # 8 seconds later -> consecutive unacked queue_reorder coalesces!
    clock["now"] = t0 + timedelta(seconds=8)
    r2 = eos_control.reorder_cards(repo, ep.name, ["S1-01", "S1-02"], dragged_card_id="S1-01", epic_mod=epic)
    assert r2["inbox_entry"]["coalesced"] is True
    assert r2["inbox_entry"]["id"] == r1["inbox_entry"]["id"]
    inbox = epic.load_owner_inbox(ep)
    assert len([e for e in inbox if e["kind"] == "queue_reorder"]) == 1

    # 20 seconds after t0 (> 15s) -> creates a second entry
    clock["now"] = t0 + timedelta(seconds=20)
    r3 = eos_control.reorder_cards(repo, ep.name, ["S1-02", "S1-01"], dragged_card_id="S1-02", epic_mod=epic)
    assert r3["inbox_entry"]["coalesced"] is False
    inbox2 = epic.load_owner_inbox(ep)
    assert len([e for e in inbox2 if e["kind"] == "queue_reorder"]) == 2

    # Board messages.jsonl received 3 high-priority queue alerts, and queue_revs.json incremented to 3
    msgs = eos_board.read_messages(repo)
    assert len(msgs) == 3
    assert all(m["epic"] == ep.name for m in msgs)
    qrev_file = eos_board.board_dir(repo) / "queue_revs.json"
    qrev_data = json.loads(qrev_file.read_text(encoding="utf-8"))
    assert qrev_data["epics"][ep.name] == 3


def test_lock_safe_auto_id_skips_reserved_ids_and_insert_at_top_and_overlap_warnings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _cfg, ep = _make_sync_repo(tmp_path)
    epic.new_card(ep, "S1-01", "Base card", "S1", owns_paths=["src/a*.py"], scope="Base.", status="todo")
    epic.set_card_priority(ep, "S1-01", 1000)

    # Create active reservations for S1-02 and BUG-01, plus an expired reservation for BUG-02
    bdir = eos_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)
    future_iso = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    past_iso = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    (bdir / "reservations.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "reservations": {
                    f"card:{ep.name}/S1-02": {
                        "key": f"card:{ep.name}/S1-02",
                        "kind": "card",
                        "resource": "S1-02",
                        "epic": ep.name,
                        "expires_at": future_iso,
                    },
                    f"card:{ep.name}/BUG-01": {
                        "key": f"card:{ep.name}/BUG-01",
                        "kind": "card",
                        "resource": "BUG-01",
                        "epic": ep.name,
                        "expires_at": future_iso,
                    },
                    f"card:{ep.name}/BUG-02": {
                        "key": f"card:{ep.name}/BUG-02",
                        "kind": "card",
                        "resource": "BUG-02",
                        "epic": ep.name,
                        "expires_at": past_iso,
                    },
                },
            }
        ),
        encoding="utf-8",
    )

    # Ensure quick_capture_card & add_follow_on NEVER acquire board_lock inside epic_lock
    in_epic_lock = False
    orig_epic_lock = epic.epic_lock
    orig_board_lock = eos_board.board_lock

    @contextlib.contextmanager
    def guard_epic_lock(epic_obj: Any):
        nonlocal in_epic_lock
        in_epic_lock = True
        try:
            with orig_epic_lock(epic_obj):
                yield
        finally:
            in_epic_lock = False

    @contextlib.contextmanager
    def guard_board_lock(repo_root: Any):
        assert not in_epic_lock, "board_lock acquired inside epic_lock!"
        with orig_board_lock(repo_root) as bd:
            yield bd

    monkeypatch.setattr(epic, "epic_lock", guard_epic_lock)
    monkeypatch.setattr(eos_board, "board_lock", guard_board_lock)

    # 1. add_follow_on skips active reserved S1-02 -> picks S1-03!
    fo = eos_control.add_follow_on(repo, ep.name, "S1-01", "Follow-on task", epic_mod=epic)
    assert fo["card_id"] == "S1-03"
    assert fo["queue_rev"].startswith("q1:")

    # 2. quick_capture_card P0 bug skips active reserved BUG-01 (does NOT skip expired BUG-02 -> picks BUG-02),
    #    defaults insert_position="top" -> places at midpoint 500 (< 1000), and emits prefix/suffix glob overlap_warnings!
    qa_p0 = eos_control.quick_capture_card(
        repo,
        ep.name,
        "Urgent auth crash",
        kind="bug",
        severity="P0",
        owns_paths=["src/*_test.py"],  # overlaps S1-01's src/a*.py!
        epic_mod=epic,
    )
    assert qa_p0["card_id"] == "BUG-02"
    assert qa_p0["insert_position"] == "top"
    assert qa_p0["priority"] == 500
    assert qa_p0["overlap_warnings"]
    assert "S1-01" in qa_p0["overlap_warnings"][0]

    # 3. Sequenced card (depends_on: ["S1-01", "BUG-02"]) does NOT emit overlap warning
    qa_seq = eos_control.quick_capture_card(
        repo,
        ep.name,
        "Sequenced test update",
        depends_on=["S1-01", "BUG-02"],
        owns_paths=["src/*_test.py"],
        insert_position="bottom",
        epic_mod=epic,
    )
    assert qa_seq["card_id"] == "S1-04"
    assert qa_seq["overlap_warnings"] == []
    assert qa_seq["priority"] is None

    # 4. Collision rebalancing on insert_position="top" when min_priority == 1
    eos_control.set_priority(repo, ep.name, "BUG-02", 1, epic_mod=epic)
    qa_top_collide = eos_control.quick_capture_card(
        repo,
        ep.name,
        "Even hotter P0",
        kind="bug",
        severity="P0",
        epic_mod=epic,
    )
    assert qa_top_collide["priority"] == 1000
    assert "BUG-02" in qa_top_collide["rebalanced_ids"]
    cards_final, _ = epic.load_cards(ep)
    assert eos_control._card_priority(cards_final[qa_top_collide["card_id"]]) == 1000
    assert eos_control._card_priority(cards_final["BUG-02"]) == 2000
    assert eos_control._card_priority(cards_final["S1-01"]) == 3000

    # Verify set_hold also emits inbox + board alert
    hold_res = eos_control.set_hold(repo, ep.name, "S1-04", True, reason="Paused pending spec", epic_mod=epic)
    assert hold_res["hold"] is True
    assert hold_res["inbox_entry"]["kind"] == "hold_change"
    assert len(eos_board.read_messages(repo)) >= 5


def test_app_js_syntax_and_ui_hooks() -> None:
    app_js_path = FRAMEWORK / "site_assets" / "app.js"
    index_html_path = FRAMEWORK / "site_assets" / "index.html"
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary unavailable")
    proc = subprocess.run([node_bin, "--check", str(app_js_path)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    app_text = app_js_path.read_text(encoding="utf-8")
    html_text = index_html_path.read_text(encoding="utf-8")
    assert "/api/card/reorder" in app_text
    assert "/api/card/quick-add" in app_text
    assert "expected_queue_rev" in app_text
    assert "queue_rev_conflict" in app_text
    assert "blocked_by_open_deps" in app_text
    assert "qaInsertPosSel" in html_text and "qaInsertPosSel" in app_text
    assert "Top of queue" in html_text
    assert "Bottom (default)" in html_text
