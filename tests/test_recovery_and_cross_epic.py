"""Tests for EPIC_003_SYN Wave 2 Recovery, Liveness Auto-Reclaim, Cross-Epic Paths, Renumber & Checkpoint Fast Path (S2-03)."""

from __future__ import annotations

import json
import os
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

import epic as epic_mod  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(
    tmp_path: Path,
    name: str = "rec_repo",
    *,
    reclaim_yaml: str = "",
) -> tuple[Path, epic_mod.Epic, epic_mod.Epic]:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "owner@example.com")
    _git(repo, "config", "user.name", "Owner")
    (repo / ".gitignore").write_text(".eos-board/\n.eos-local/\n", encoding="utf-8")
    (repo / "eos").mkdir()
    (repo / "src").mkdir()
    (repo / "src" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
    cfg_text = "worktree:\n  enabled: false\n" + reclaim_yaml
    (repo / "eos" / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    ep1_dir = repo / "specs" / "EPIC_001_REC"
    ep2_dir = repo / "specs" / "EPIC_002_OTH"
    epic_mod.init_epic(ep1_dir, "EPIC_001_REC", "Recovery Epic", scope="Test recovery.")
    epic_mod.init_epic(ep2_dir, "EPIC_002_OTH", "Other Epic", scope="Test cross-epic paths.")
    ep1 = epic_mod.load_epic(ep1_dir)
    ep2 = epic_mod.load_epic(ep2_dir)
    _git(repo, "add", ".gitignore", "eos", "specs", "src")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep1, ep2


@pytest.fixture(autouse=True)
def _clean_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()


def test_fail_closed_release_and_claim_epoch_fencing(tmp_path: Path) -> None:
    _repo, ep1, _ep2 = _init_repo(tmp_path)
    epic_mod.new_card(ep1, "S1-01", "Fenced task", "S1")

    epic_mod.claim_card(ep1, "S1-01", agent="worker-a", owner_pid=os.getpid())
    c1 = epic_mod.parse_card(ep1.work / "S1-01.md")
    epoch1 = epic_mod.card_claim_epoch(c1)
    assert epoch1 == 1
    assert c1.opt("claimed_at")
    assert c1.meta.get("owner_pid") == os.getpid()

    # Refuses release when --agent omitted OR mismatched!
    with pytest.raises(epic_mod.CardClaimedError, match="worker-a"):
        epic_mod.release_card(ep1, "S1-01", status="done", agent=None)
    with pytest.raises(epic_mod.CardClaimedError, match="worker-a"):
        epic_mod.release_card(ep1, "S1-01", status="done", agent="worker-b")

    # Wrong expected_claim_epoch fails closed with StaleClaimEpochError
    with pytest.raises(epic_mod.StaleClaimEpochError):
        epic_mod.release_card(ep1, "S1-01", status="done", agent="worker-a", expected_claim_epoch=epoch1 + 5)

    # force=True release logs audit in History and clears agent/claimed_at/owner_pid while preserving claim_epoch
    epic_mod.release_card(ep1, "S1-01", status="todo", agent="owner", force=True, note="Manual release")
    c2 = epic_mod.parse_card(ep1.work / "S1-01.md")
    assert c2.opt("agent") is None
    assert c2.opt("claimed_at") is None
    assert "owner_pid" not in c2.meta
    assert epic_mod.card_claim_epoch(c2) == 1
    assert "[forced release of worker-a by owner]" in c2.body

    # Re-claiming increments claim_epoch -> 2, and stale zombie worker-a fails with StaleClaimEpochError!
    epic_mod.claim_card(ep1, "S1-01", agent="worker-b")
    assert epic_mod.card_claim_epoch(epic_mod.parse_card(ep1.work / "S1-01.md")) == 2
    with pytest.raises(epic_mod.StaleClaimEpochError):
        epic_mod.release_card(ep1, "S1-01", status="done", agent="worker-a", expected_claim_epoch=1)


def test_four_signal_reclaim_dirty_vs_clean_transcript_and_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    repo, ep1, _ep2 = _init_repo(tmp_path)
    epic_mod.new_card(ep1, "S1-01", "Blocking clean crash", "S1", priority=2000)
    epic_mod.new_card(ep1, "S1-02", "Downstream card", "S1", depends_on=["S1-01"])
    epic_mod.new_card(ep1, "S1-03", "Existing top card", "S1", priority=1000)

    # 1. Healthy card (live owner_pid) refuses non-force reclaim, accepts --force
    epic_mod.claim_card(ep1, "S1-01", agent="live-worker", owner_pid=os.getpid(), ack_precedence="run S1-01")
    with pytest.raises(epic_mod.CnsError, match="healthy"):
        epic_mod.reclaim_card(ep1, "S1-01", by_handle="owner", reason="test")
    epic_mod.reclaim_card(ep1, "S1-01", by_handle="owner", reason="forced check", force=True, to_status="todo")
    assert epic_mod.parse_card(ep1.work / "S1-01.md").status == "todo"
    assert epic_mod.card_priority(epic_mod.parse_card(ep1.work / "S1-01.md")) < 1000  # boosted because it blocks S1-02!

    # 2. Dead owner_pid + recent transcript? Note dead PID ALWAYS means process exited -> stalled_clean
    #    Let's also test no owner_pid + stale presence + RECENT transcript mtime -> HEALTHY!
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", "conv-active-123")
    tx_log = tmp_path / "home" / ".gemini" / "antigravity" / "brain" / "conv-active-123" / ".system_generated" / "logs" / "transcript.jsonl"
    tx_log.parent.mkdir(parents=True, exist_ok=True)
    tx_log.write_text('{"msg": "still working"}\n', encoding="utf-8")

    epic_mod.claim_card(ep1, "S1-01", agent="tx-worker", session_tool="antigravity", session_id="conv-active-123")
    # Age claimed_at & presence by 45 minutes in the past, keeping transcript mtime NOW -> still healthy!
    old_iso = (datetime.now(timezone.utc) - timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M:%SZ")
    epic_mod._mutate_unclaimed_card_front_matter(
        ep1, "S1-01", {"claimed_at": old_iso}, "backdate claim", allow_if_claimed=True
    )
    info_tx = epic_mod.assess_card_liveness(ep1, epic_mod.parse_card(ep1.work / "S1-01.md"), repo_root=repo)
    assert info_tx["status"] == "healthy"
    assert info_tx["transcript_age_seconds"] is not None and info_tx["transcript_age_seconds"] < 60.0

    # 3. Dead PID + dirty working tree -> stalled_dirty -> reclaims to blocked + @owner escalation!
    epic_mod.release_card(ep1, "S1-01", status="todo", agent="tx-worker")
    epic_mod.claim_card(ep1, "S1-01", agent="crash-worker", owner_pid=999999)
    (repo / "src" / "core.py").write_text("VALUE = 999\n", encoding="utf-8")
    rc = epic_mod.main(["reclaim", "--check-stalls", "--epic", str(ep1.root), "--json"])
    assert rc == 0
    check_out = json.loads(capsys.readouterr().out)
    assert check_out["assessments"][0]["status"] == "stalled_dirty"

    res = epic_mod.reclaim_card(ep1, "S1-01", by_handle="owner", reason="crashed mid-edit")
    assert res["new_status"] == "blocked"
    esc = cns_board.read_messages(repo, kind="escalation")
    assert any("stalled dirty card S1-01" in m.get("message", "") for m in esc)


def test_auto_reclaim_policy_long_lock_and_remote_offline_sweep(tmp_path: Path) -> None:
    reclaim_yaml = (
        "reclaim:\n"
        "  auto_reclaim_enabled: true\n"
        "  blocking_timeout_minutes: 15\n"
        "  max_blocking_claim_minutes: 90\n"
        "  boost_blocking_priority: true\n"
    )
    repo, ep1, _ep2 = _init_repo(tmp_path, reclaim_yaml=reclaim_yaml)
    epic_mod.new_card(ep1, "S1-01", "Long-locked blocker", "S1", priority=2000)
    epic_mod.new_card(ep1, "S1-02", "Blocked downstream", "S1", depends_on=["S1-01"])
    epic_mod.new_card(ep1, "S1-03", "Higher other card", "S1", priority=1000)

    # Alive local PID, BUT claimed 120 minutes ago (> max_blocking_claim_minutes: 90) while blocking S1-02!
    epic_mod.claim_card(ep1, "S1-01", agent="slow-worker", owner_pid=os.getpid(), ack_precedence="seed blocker")
    long_iso = (datetime.now(timezone.utc) - timedelta(minutes=120)).strftime("%Y-%m-%dT%H:%M:%SZ")
    epic_mod._mutate_unclaimed_card_front_matter(
        ep1, "S1-01", {"claimed_at": long_iso}, "simulate 120m claim", allow_if_claimed=True
    )

    # Calling `epic.py ready` triggers auto_reclaim_enabled sweep -> reclaims S1-01 to todo + priority boosted < 1000!
    assert epic_mod.main(["ready", "--epic", str(ep1.root)]) == 0
    c1 = epic_mod.parse_card(ep1.work / "S1-01.md")
    assert c1.status == "todo"
    assert c1.opt("agent") is None
    assert epic_mod.card_claim_epoch(c1) == 2
    assert epic_mod.card_priority(c1) < 1000

    # Remote offline host exceeding blocking_timeout_minutes (15m) triggers remote_offline auto-reclaim
    epic_mod.claim_card(ep1, "S1-01", agent="remote-worker")
    pres_path = cns_config.resolve_repo_state_dir(repo, ".cns-board") / "presence.json"
    pres_data = json.loads(pres_path.read_text(encoding="utf-8"))
    old_seen = (datetime.now(timezone.utc) - timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for srec in pres_data["sessions"].values():
        if srec.get("agent") == "remote-worker":
            srec["host"] = "remote-laptop-99"
            srec["last_seen"] = old_seen
    pres_path.write_text(json.dumps(pres_data, indent=2), encoding="utf-8")

    # Another agent trying to claim triggers pre-claim sweep and succeeds claiming S1-01!
    epic_mod.claim_card(ep1, "S1-01", agent="rescue-worker")
    c1_after = epic_mod.parse_card(ep1.work / "S1-01.md")
    assert c1_after.opt("agent") == "rescue-worker"
    assert epic_mod.card_claim_epoch(c1_after) == 5


def test_cross_epic_owns_paths_renumber_rebase_and_fast_checkpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep1, ep2 = _init_repo(tmp_path)
    epic_mod.new_card(ep1, "S1-01", "Alpha file owner", "S1", owns_paths=["src/a*.py"])
    epic_mod.new_card(ep2, "S1-01", "Beta overlapping glob", "S1", owns_paths=["src/*_test.py"])
    epic_mod.new_card(ep2, "S1-02", "Beta case overlap", "S1", owns_paths=["SRC/Core.py"])
    epic_mod.new_card(ep1, "S1-02", "Dependent sibling", "S1", depends_on=["S1-01"], related=["S1-01"])

    # Cross-epic owns_paths overlap check catches BOTH glob-glob and case differences!
    epic_mod.claim_card(ep1, "S1-01", agent="agent-alpha")
    with pytest.raises(epic_mod.CardClaimedError, match="cross-epic active card EPIC_001_REC/S1-01"):
        epic_mod.claim_card(ep2, "S1-01", agent="agent-beta")
    epic_mod.release_card(ep1, "S1-01", status="todo", agent="agent-alpha")

    # Renumber S1-01 -> S1-09 inside EPIC_001_REC: rewrites card, depends_on, related, and OWNER_INBOX.md
    ib = epic_mod.append_owner_inbox(ep1, message="Note on old ID", kind="note", card_id="S1-01")
    ren_res = epic_mod.renumber_card(ep1, "S1-01", "S1-09", note="dedup offline ID")
    assert not (ep1.work / "S1-01.md").exists()
    assert (ep1.work / "S1-09.md").is_file()
    c_new = epic_mod.parse_card(ep1.work / "S1-09.md")
    assert c_new.id == "S1-09"
    c_sib = epic_mod.parse_card(ep1.work / "S1-02.md")
    assert c_sib.lst("depends_on") == ["S1-09"]
    assert c_sib.lst("related") == ["S1-09"]
    inbox_after = epic_mod.load_owner_inbox(ep1)
    assert inbox_after[0]["id"] == ib["id"] and inbox_after[0]["card"] == "S1-09"
    assert ren_res["updated_inbox_entries"] == 1

    # Rebase/merge resilience in validate_decisions()
    rebase_dir = repo / ".git" / "rebase-merge"
    rebase_dir.mkdir(parents=True)
    decs, _ = epic_mod.load_decisions(ep1)
    dec_warns: list[str] = []
    assert epic_mod.validate_decisions(ep1, decs, "HEAD", warnings=dec_warns) == []
    assert any("rebase-merge" in w for w in dec_warns)
    rebase_dir.rmdir()

    # Checkpoint fast path: releases epic_lock BEFORE scan_repo_stale_evidence + eliminates duplicate load_cards
    import streams

    load_calls = 0
    orig_load = epic_mod.load_cards

    def _counting_load(*a: Any, **kw: Any) -> Any:
        nonlocal load_calls
        load_calls += 1
        return orig_load(*a, **kw)

    lock_held_during_stale: list[bool] = []
    orig_scan = streams.scan_repo_stale_evidence

    def _checking_scan(*a: Any, **kw: Any) -> Any:
        lock_held_during_stale.append(bool(getattr(epic_mod._EPIC_LOCK_TLS, "paths", None)))
        return orig_scan(*a, **kw)

    monkeypatch.setattr(epic_mod, "load_cards", _counting_load)
    monkeypatch.setattr(streams, "scan_repo_stale_evidence", _checking_scan)
    rc, cp_lines = epic_mod.run_checkpoint(ep1)
    assert rc == 0, "\n".join(cp_lines)
    assert lock_held_during_stale == [False]
    # Note: checkpoint itself runs load_cards once inside _run_checkpoint_unlocked (plus scan_repo_stale_evidence across 2 epics)
    assert load_calls <= 3, f"expected <=3 load_cards (no 5x duplicate reloads), got {load_calls}"
