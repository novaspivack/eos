"""Tests for EPIC_003_SYN Wave 2 Queue Sync (S1-01 & S1-02): comparator parity, validate warnings,
new/bug insert-at-top + reserved ID skipping, queue_rev in streams snapshot, fail-closed
QueuePrecedenceError gate (local capacity/consent eligibility + --ack-precedence + exit code 2),
and multiprocessing reorder-vs-claim stress concurrency.
"""

from __future__ import annotations

import json
import multiprocessing
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic as epic_mod  # noqa: E402
import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_control  # noqa: E402
import eos_device  # noqa: E402
import streams  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(tmp_path: Path, name: str = "qrepo", *, multi_user: bool = False) -> tuple[Path, epic_mod.Epic]:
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
    (repo / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
    cfg_text = "worktree:\n  enabled: false\n"
    if multi_user:
        _git(repo, "config", "user.email", "alice@example.com")
        _git(repo, "config", "user.name", "Alice")
        cfg_text += (
            "team:\n"
            "  mode: multi_user\n"
            "  leader: alice\n"
            "  members:\n"
            "    - uid: alice\n"
            "      handle: alice\n"
            "      role: leader\n"
            "      git_emails: [alice@example.com]\n"
            "    - uid: bob\n"
            "      handle: bob\n"
            "      role: member\n"
            "      git_emails: [bob@example.com]\n"
        )
    (repo / "eos" / "eos_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_QSN"
    epic_mod.init_epic(ep_dir, "EPIC_001_QSN", "Queue Sync Epic", scope="Test queue sync.")
    ep = epic_mod.load_epic(ep_dir)
    _git(repo, "add", ".gitignore", "eos", "specs", "src")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep


@pytest.fixture(autouse=True)
def _clean_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()


def _mp_worker_reorder(repo_str: str, ep_str: str, errs_q: Any) -> None:
    repo = Path(repo_str)
    ep = epic_mod.load_epic(Path(ep_str))
    for step in range(8):
        try:
            cards, _ = epic_mod.load_cards(ep)
            ids = [
                c.id
                for c in epic_mod.ready_cards(cards)
                if not epic_mod.is_card_claimed(c)
            ]
            if len(ids) >= 2:
                ids_rev = list(reversed(ids))
                eos_control.reorder_cards(
                    repo,
                    ep.name,
                    ids_rev,
                    dragged_card_id=ids_rev[0],
                    epic_mod=epic_mod,
                )
        except (eos_control.ControlError, epic_mod.EosError):
            pass
        except Exception as exc:  # noqa: BLE001
            errs_q.put(f"reorder exception: {type(exc).__name__}: {exc}")


def _mp_worker_claim_release(repo_str: str, ep_str: str, agent_name: str, errs_q: Any) -> None:
    ep = epic_mod.load_epic(Path(ep_str))
    for i in range(8):
        try:
            cards, _ = epic_mod.load_cards(ep)
            ready = epic_mod.ready_cards(cards)
            if not ready:
                continue
            top = ready[0]
            try:
                epic_mod.claim_card(ep, top.id, agent=f"{agent_name}-{i}", ack_precedence="mp stress")
                epic_mod.release_card(ep, top.id, status="todo", agent=f"{agent_name}-{i}", note="stress release")
            except (epic_mod.CardClaimedError, epic_mod.QueuePrecedenceError, epic_mod.StaleClaimEpochError, epic_mod.EosError):
                pass
        except Exception as exc:  # noqa: BLE001
            errs_q.put(f"claim/release exception: {type(exc).__name__}: {exc}")


def test_unified_comparator_parity_and_p0_bug(tmp_path: Path) -> None:
    repo, ep = _init_repo(tmp_path)
    epic_mod.new_card(ep, "S1-01", "Unranked first", "S1")
    epic_mod.new_card(ep, "S1-02", "Explicit low priority", "S1", priority=2000)
    epic_mod.new_card(ep, "S1-03", "Explicit top priority", "S1", priority=1000)
    # Explicit insert_position="bottom" creates an unranked P0 bug to verify P0 tiebreaker vs unranked cards;
    # default P0 insert_position="top" is tested separately below.
    epic_mod.new_card(ep, "BUG-01", "Critical P0 bug", "BUG", kind="bug", severity="P0", insert_position="bottom")

    cards, _ = epic_mod.load_cards(ep)
    ready = epic_mod.ready_cards(cards)
    ready_ids = [c.id for c in ready]
    assert ready_ids == ["S1-03", "S1-02", "BUG-01", "S1-01"]

    ctrl_sorted = sorted(
        cards.values(),
        key=lambda c: eos_control.card_queue_sort_key(
            {"id": c.id, "stage": c.stage, "kind": c.opt("kind"), "severity": c.opt("severity"), "priority": epic_mod.card_priority(c)},
        ),
    )
    assert [c.id for c in ctrl_sorted] == ready_ids

    snap = streams.collect_repo_snapshot(repo, epic_mod=epic_mod)
    assert len(snap["epics"]) == 1
    ep_snap = snap["epics"][0]
    assert ep_snap["queue_rev"] == epic_mod.compute_queue_rev(ep, cards, repo_root=repo)
    assert ep_snap["queue_rev"].startswith("q") and ":" in ep_snap["queue_rev"]


def test_validate_warns_priority_tie_and_unsequenced_owns_paths(tmp_path: Path) -> None:
    _repo, ep = _init_repo(tmp_path)
    epic_mod.new_card(ep, "S1-01", "First overlap", "S1", priority=1000, owns_paths=["src/a*.py"])
    epic_mod.new_card(ep, "S1-02", "Second overlap", "S1", priority=1000, owns_paths=["src/*_test.py"])

    rep = epic_mod.validate(ep)
    warns = "\n".join(rep.warnings)
    assert "priority tie at 1000" in warns
    assert "unsequenced owns_paths overlap" in warns

    # Sequencing S1-02 after S1-01 clears the unsequenced owns_paths warning
    epic_mod._mutate_unclaimed_card_front_matter(ep, "S1-02", {"depends_on": ["S1-01"], "priority": 2000}, "sequence S1-02")
    rep2 = epic_mod.validate(ep)
    warns2 = "\n".join(rep2.warnings)
    assert "priority tie at" not in warns2
    assert "unsequenced owns_paths overlap" not in warns2


def test_new_and_bug_insert_top_reserved_skip_and_handle_suffix(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, ep = _init_repo(tmp_path, multi_user=True)
    monkeypatch.setenv("EOS_USER", "alice")
    epic_mod.new_card(ep, "S1-01", "Existing card", "S1", priority=1000, created_by="alice")

    # Reserve BUG-01 on the board; epic.py bug must skip it inside epic_lock
    eos_board.reserve_card(repo, epic_dir=ep.root, stage="BUG", agent="peer-agent")
    rc = epic_mod.main([
        "bug",
        "--epic", str(ep.root),
        "--title", "P0 crash",
        "--severity", "P0",
    ])
    assert rc == 0
    cards, _ = epic_mod.load_cards(ep)
    assert "BUG-01" not in cards
    assert "BUG-02" in cards
    assert epic_mod.card_priority(cards["BUG-02"]) < 1000  # P0 defaults to insert_position="top"

    # Insert at top via epic.py new + handle suffix
    rc_new = epic_mod.main([
        "new", "S1-02",
        "--epic", str(ep.root),
        "--title", "Top card",
        "--stage", "S1",
        "--insert-position", "top",
        "--handle-suffix", "alice",
    ])
    assert rc_new == 0
    cards2, _ = epic_mod.load_cards(ep)
    assert "S1-02-alice" in cards2
    assert epic_mod.card_priority(cards2["S1-02-alice"]) < epic_mod.card_priority(cards2["BUG-02"])


def test_claim_precedence_gate_local_eligibility_and_ack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    repo, ep = _init_repo(tmp_path, multi_user=True)
    monkeypatch.setenv("EOS_USER", "alice")

    # Create local profile with 8 GB RAM
    eos_device.save_device_profile({"cpu_cores": 4, "ram_gb": 8, "gpu_vram_gb": 0}, eos_device.local_profile_path(repo))

    epic_mod.new_card(ep, "S1-01", "Heavy RAM card", "S1", priority=100, created_by="alice")
    epic_mod._mutate_unclaimed_card_front_matter(ep, "S1-01", {"resources": {"min_ram_gb": 64}}, "add ram requirement")
    epic_mod.new_card(ep, "S1-02", "Peer remote card", "S1", priority=200, created_by="bob")
    epic_mod.new_card(ep, "S1-03", "Top local eligible card", "S1", priority=1000, lane="core", created_by="alice")
    epic_mod.new_card(ep, "S1-04", "Lower local card", "S1", priority=2000, lane="core", created_by="alice")
    epic_mod.new_card(ep, "S1-05", "Other lane card", "S1", priority=3000, lane="ui", created_by="alice")

    # S1-01 (needs 24GB VRAM) and S1-02 (remote peer Bob without local approval) are skipped for eligibility,
    # so claiming S1-04 fails closed (exit code 2) because S1-03 is locally eligible and higher ranked!
    rc_fail = epic_mod.main(["claim", "S1-04", "--epic", str(ep.root), "--agent", "w1"])
    assert rc_fail == 2
    err_txt = capsys.readouterr().err
    assert "S1-03" in err_txt

    # Filtering by --lane ui allows claiming S1-05 cleanly!
    assert epic_mod.main(["claim", "S1-05", "--epic", str(ep.root), "--agent", "w-ui", "--lane", "ui"]) == 0

    # Stale --queue-rev fails with exit code 2
    rc_qrev = epic_mod.main(["claim", "S1-03", "--epic", str(ep.root), "--agent", "w1", "--queue-rev", "q0:deadbeef"])
    assert rc_qrev == 2

    # Claiming #1 eligible (S1-03) with current queue_rev succeeds, then #2 eligible (S1-04) succeeds in parallel wave!
    qrev = epic_mod.compute_queue_rev(ep, repo_root=repo)
    assert epic_mod.main(["claim", "S1-03", "--epic", str(ep.root), "--agent", "w1", "--queue-rev", qrev]) == 0
    assert epic_mod.main(["claim", "S1-04", "--epic", str(ep.root), "--agent", "w2"]) == 0

    # Release S1-03 & S1-04 back to todo, add local approved inbox directive -> blocks until acked or --ack-precedence
    epic_mod.release_card(ep, "S1-03", status="todo", agent="w1", note="requeue")
    epic_mod.release_card(ep, "S1-04", status="todo", agent="w2", note="requeue")
    ib = epic_mod.append_owner_inbox(ep, message="Pause before claiming S1-03", kind="directive", card_id="S1-03")
    with pytest.raises(epic_mod.QueuePrecedenceError):
        epic_mod.claim_card(ep, "S1-03", agent="w1")

    # --ack-precedence overrides with History audit + board post outside lock
    epic_mod.claim_card(ep, "S1-03", agent="w1", ack_precedence="Urgent hotfix approved by owner")
    c03_text = (ep.work / "S1-03.md").read_text(encoding="utf-8")
    assert "[ack_precedence: Urgent hotfix approved by owner]" in c03_text
    msgs = eos_board.read_messages(repo, limit=10)
    assert any("Precedence override on S1-03" in m.get("message", "") for m in msgs)
    assert ib["id"]


def test_multiprocessing_reorder_vs_claim_stress(tmp_path: Path) -> None:
    repo, ep = _init_repo(tmp_path)
    for i in range(1, 5):
        epic_mod.new_card(ep, f"S1-0{i}", f"Stress card {i}", "S1", priority=i * 1000)

    ctx = multiprocessing.get_context("spawn")
    errs_q: Any = ctx.Queue()
    procs = [
        ctx.Process(target=_mp_worker_reorder, args=(str(repo), str(ep.root), errs_q)),
        ctx.Process(target=_mp_worker_claim_release, args=(str(repo), str(ep.root), "wA", errs_q)),
        ctx.Process(target=_mp_worker_claim_release, args=(str(repo), str(ep.root), "wB", errs_q)),
    ]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=30)
        assert p.exitcode == 0, f"worker process exited with {p.exitcode}"

    errs: list[str] = []
    while not errs_q.empty():
        errs.append(errs_q.get_nowait())
    assert errs == []

    # Verify zero card corruption and valid deterministic queue_rev after concurrent race
    cards, parse_errs = epic_mod.load_cards(ep)
    assert parse_errs == []
    assert len(cards) == 4
    qrev = epic_mod.compute_queue_rev(ep, cards, repo_root=repo)
    assert qrev.startswith("q") and len(qrev.split(":")[1]) == 8
