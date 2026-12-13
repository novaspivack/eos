"""Regression tests for EPIC_045_AP2 BUG-002 breaker, claim-error, and cycle-history fixes."""

from __future__ import annotations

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
import cns_board  # noqa: E402
import cns_control_loops  # noqa: E402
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


def _init_repo(
    tmp_path: Path,
    *,
    cards: list[dict[str, object]] | None = None,
    protected_paths: list[str] | None = None,
) -> tuple[Path, Path]:
    repo = tmp_path / "ap2-brk-repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "CNS Test")
    _git(repo, "config", "user.email", "cns-test@example.com")

    cns_dir = repo / "cns"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")

    prot_block = ""
    if protected_paths:
        prot_items = "\n".join(f"  - {p}" for p in protected_paths)
        prot_block = f"protected_paths:\n{prot_items}\n"
    (cns_dir / "cns_repo_config.yaml").write_text(
        "repo_id: ap2-brk-repo\n"
        "brief:\n"
        "  footer_template: portable\n"
        "modules: [autopilot]\n"
        f"{prot_block}",
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "EPIC_001_BRK"
    epic_mod.init_epic(ep_dir, "EPIC_001_BRK", "Breaker Patch Epic", light=False, scope="Breaker test scope.")
    ep = epic_mod.load_epic(ep_dir)

    card_specs = cards or [
        {"id": "S1-01", "title": "Alpha card", "owns": ["src/alpha.py"]},
        {"id": "S1-02", "title": "Beta card", "owns": ["src/beta.py"]},
    ]
    (repo / "src").mkdir(parents=True, exist_ok=True)
    for spec in card_specs:
        cid = str(spec["id"])
        title = str(spec["title"])
        owns = list(spec.get("owns") or [])
        deps = list(spec.get("depends_on") or [])
        epic_mod.new_card(
            ep,
            cid,
            title,
            "S1",
            lane="core",
            owns_paths=owns,
            depends_on=deps or None,
            scope=f"Implement {cid}.",
            acceptance=f"{cid} passes.",
        )
        for p in owns:
            fp = repo / p
            fp.parent.mkdir(parents=True, exist_ok=True)
            if not fp.exists():
                fp.write_text(f"# {cid}\nVAL = 1\n", encoding="utf-8")

    if protected_paths:
        for p in protected_paths:
            fp = repo / p
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text("PROTECTED = True\n", encoding="utf-8")

    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial breaker repo")
    return repo, ep_dir


def _write_local_runner(repo: Path, name: str, script_code: str, *, timeout_seconds: float = 15.0) -> None:
    local_dir = repo / ".cns-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = local_dir / "autopilot_runners.json"
    existing: dict[str, object] = {}
    if cfg_path.is_file():
        existing = json.loads(cfg_path.read_text(encoding="utf-8"))
    runners_map = dict(existing.get("runners") or {})  # type: ignore[arg-type]
    runners_map[name] = {
        "command": [sys.executable, "-c", script_code],
        "prompt_mode": "stdin",
        "timeout_seconds": timeout_seconds,
        "description": f"Test runner {name}",
    }
    cfg_path.write_text(json.dumps({"runners": runners_map}, indent=2) + "\n", encoding="utf-8")
    os.chmod(cfg_path, 0o600)


def _write_0600_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


# ---------------------------------------------------------------------------
# 1. Narrow try/except around claim_card() / create_journal_entry() & claim_errors
# ---------------------------------------------------------------------------


def test_post_claim_journal_failure_compensates_card_worktree_and_records_claim_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(
        tmp_path,
        cards=[{"id": "S1-01", "title": "Single card", "owns": ["src/alpha.py"]}],
    )

    def _boom(*_args, **_kwargs):
        raise OSError("disk full writing journal")

    monkeypatch.setattr(cns_autopilot_kernel, "create_journal_entry", _boom)

    res = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        dry_run=False,
        runner_name="dry-run",
        profile_name="engineer",
    )
    assert res["ok"] is False
    assert res["dispatched"] == []
    assert len(res["claim_errors"]) == 1
    err = res["claim_errors"][0]
    assert err["card_uid"] == "EPIC_001_BRK/S1-01"
    assert err["stage"] == "post_claim_journal"
    assert err["error_type"] == "OSError"
    assert "disk full" in err["error"]
    assert err["compensated"] is True
    assert err["rewound"] is True

    # Card must be released cleanly back to todo with worktree unbound and clean.
    ep = epic_mod.load_epic(ep_dir)
    cards, _ = epic_mod.load_cards(ep)
    card = cards["S1-01"]
    assert card.status == "todo"
    assert not epic_mod.is_card_claimed(card)
    assert card.opt("worktree") is None
    assert card.opt("branch") is None

    linked_wts = [w for w in cns_worktree.discover_worktrees(repo) if w.get("is_linked")]
    assert all(int(w.get("dirty_files") or 0) == 0 for w in linked_wts)

    # Budget reservation must be reconciled cleanly (no leaked active slot).
    res_doc = json.loads((repo / ".cns-local" / "budget_reservations.json").read_text(encoding="utf-8"))
    assert all(r.get("status") == "reconciled" for r in (res_doc.get("reservations") or {}).values())


def test_claim_card_real_error_vs_benign_race_and_partial_wave(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(tmp_path)

    recorded_outcomes: list[str] = []
    orig_reconcile = cns_autopilot_kernel.reconcile_budget_reservation

    def _spy_reconcile(*args, **kwargs):
        recorded_outcomes.append(str(kwargs.get("attempt_outcome") or ""))
        return orig_reconcile(*args, **kwargs)

    monkeypatch.setattr(cns_autopilot_kernel, "reconcile_budget_reservation", _spy_reconcile)

    # 1) Benign CardClaimedError -> reconciled as released_claim_race, NOT recorded in claim_errors.
    orig_claim = epic_mod.claim_card

    def _race_claim(*_args, **_kwargs):
        raise epic_mod.CardClaimedError("S1-01", "other-agent")

    monkeypatch.setattr(epic_mod, "claim_card", _race_claim)
    race_res = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        card_id="S1-01",
        dry_run=False,
        runner_name="dry-run",
        profile_name="engineer",
    )
    assert race_res["ok"] is False
    assert race_res["claim_errors"] == []
    assert "released_claim_race" in recorded_outcomes

    # 2) Non-race PermissionError on S1-01 -> recorded in claim_errors with attempt_outcome="claim_error",
    #    while healthy sibling S1-02 still claims and runs cleanly!
    recorded_outcomes.clear()

    def _selective_fail_claim(ep_obj, cid, **kwargs):
        if cid == "S1-01":
            raise PermissionError("card file read-only")
        return orig_claim(ep_obj, cid, **kwargs)

    monkeypatch.setattr(epic_mod, "claim_card", _selective_fail_claim)
    _write_local_runner(
        repo,
        "ok-runner",
        "import pathlib; pathlib.Path('src/beta.py').write_text('BETA = 2\\n')",
    )
    part_res = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        dry_run=False,
        max_workers=2,
        runner_name="ok-runner",
        profile_name="engineer",
        strict_v2=False,
    )
    assert len(part_res["claim_errors"]) == 1
    assert part_res["claim_errors"][0]["card_uid"] == "EPIC_001_BRK/S1-01"
    assert part_res["claim_errors"][0]["stage"] == "claim_card"
    assert part_res["claim_errors"][0]["error_type"] == "PermissionError"
    assert "claim_error" in recorded_outcomes
    assert "released_claim_race" not in recorded_outcomes
    assert [d["card_id"] for d in part_res["dispatched"]] == ["S1-02"]
    assert part_res["ok"] is True


# ---------------------------------------------------------------------------
# 2. Multi-wave Tier 2 isolation vs Tier 3 repo/wave-wide halt
# ---------------------------------------------------------------------------


def test_dispatch_multi_wave_isolates_tier2_card_failure_and_continues_healthy_waves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(
        tmp_path,
        cards=[
            {"id": "S1-01", "title": "Failing held card", "owns": ["src/alpha.py"]},
            {"id": "S1-02", "title": "Healthy card", "owns": ["src/beta.py"]},
            {"id": "S1-03", "title": "Follow-on card", "owns": ["src/gamma.py"], "depends_on": ["S1-02"]},
        ],
    )
    _write_local_runner(
        repo,
        "wave-runner",
        (
            "import pathlib, sys; "
            "p = sys.stdin.read(); "
            "sec = p.split('Active Card', 1)[-1].split('## ', 1)[0]; "
            "pathlib.Path('src/alpha.py').write_text('A = 2\\n') if 'S1-01' in sec else "
            "(pathlib.Path('src/beta.py').write_text('B = 2\\n') if 'S1-02' in sec else "
            "pathlib.Path('src/gamma.py').write_text('G = 2\\n'))"
        ),
    )

    # S1-01 fails cross-model verifier -> HELD (Tier 2 card-scoped failure).
    # S1-02 succeeds in Wave 1 -> unblocks S1-03 for Wave 2!
    def _verifier(ctx: dict) -> dict:
        if ctx.get("card_id") == "S1-01":
            return {"passed": False, "reason": "verifier_rejected_alpha"}
        return {"passed": True, "reason": "ok"}

    mw = autopilot.dispatch_multi_wave(
        repo,
        epic_path=ep_dir,
        max_waves=3,
        max_workers=2,
        runner_name="wave-runner",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('verify pass')"],
        cross_model_verifier=_verifier,
        self_heal_enabled=False,
    )

    assert mw["tier3_halt_reason"] is None
    assert mw["waves_executed"] >= 2
    assert mw["total_dispatched"] == 3
    w1_cards = {r["card_id"]: r for r in mw["waves"][0]["result"]["dispatched"]}
    assert w1_cards["S1-01"]["ok"] is False
    assert w1_cards["S1-01"]["phase"] == "HELD"
    assert w1_cards["S1-02"]["ok"] is True
    assert w1_cards["S1-02"]["phase"] == "DONE"
    assert mw["waves"][1]["result"]["ok"] is True
    assert [r["card_id"] for r in mw["waves"][1]["result"]["dispatched"]] == ["S1-03"]


def test_dispatch_multi_wave_halts_immediately_on_tier3_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(
        tmp_path,
        cards=[
            {"id": "S1-01", "title": "Protected breach", "owns": ["src/alpha.py"]},
            {"id": "S1-02", "title": "Wave 2 healthy", "owns": ["src/beta.py"], "depends_on": ["S1-01"]},
            {"id": "S1-03", "title": "Independent ready", "owns": ["src/gamma.py"]},
        ],
        protected_paths=["secrets/prod.env"],
    )
    _write_local_runner(
        repo,
        "breach-runner",
        "import pathlib; pathlib.Path('secrets/prod.env').write_text('LEAK=1\\n')",
    )

    mw = autopilot.dispatch_multi_wave(
        repo,
        epic_path=ep_dir,
        max_waves=3,
        max_workers=1,
        runner_name="breach-runner",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('ok')"],
        cross_model_verifier=lambda _c: {"passed": True, "reason": "ok"},
        self_heal_enabled=False,
    )
    assert mw["waves_executed"] == 1
    assert mw["total_dispatched"] == 1
    assert str(mw["tier3_halt_reason"] or "").startswith("protected_or_holdout_path_modified:")

    # Also verify live kill-switch triggers Tier 3 halt between waves.
    repo2, ep2_dir = _init_repo(
        tmp_path / "ks_multi",
        cards=[
            {"id": "S1-01", "title": "Card 1", "owns": ["src/alpha.py"]},
            {"id": "S1-02", "title": "Card 2", "owns": ["src/beta.py"]},
        ],
    )
    _write_local_runner(
        repo2,
        "ks-runner",
        "import pathlib; pathlib.Path('src/alpha.py').write_text('A = 2\\n')",
    )

    def _trip_ks_on_verify(ctx: dict) -> dict:
        cns_board.trigger_kill_switch(repo2, actor="test", reason="tier3_test", terminate_processes=False)
        return {"passed": True, "reason": "ok"}

    mw_ks = autopilot.dispatch_multi_wave(
        repo2,
        epic_path=ep2_dir,
        max_waves=3,
        max_workers=1,
        runner_name="ks-runner",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('ok')"],
        cross_model_verifier=_trip_ks_on_verify,
    )
    assert mw_ks["waves_executed"] == 1
    assert mw_ks["tier3_halt_reason"] == "kill_switch_active"


# ---------------------------------------------------------------------------
# 3. JOURNAL_PHASES cycle history + per-candidate deadlock filtering
# ---------------------------------------------------------------------------


def test_collect_dispatch_cycle_history_recognizes_rewound_todo_and_held_with_zero_retries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, _ep_dir = _init_repo(tmp_path)
    local_dir = repo / ".cns-local"
    _write_0600_json(
        local_dir / "autopilot_journal.json",
        {
            "schema_version": 1,
            "entries": {
                "run-rew-1": {
                    "epic_id": "EPIC_001_BRK",
                    "card_id": "S1-01",
                    "card_uid": "EPIC_001_BRK/S1-01",
                    "phase": "REWOUND_TODO",
                    "retries_used": 0,
                    "created_at": "2026-12-13T01:00:00Z",
                    "updated_at": "2026-12-13T01:00:30Z",
                },
                "run-rew-2": {
                    "epic_id": "EPIC_001_BRK",
                    "card_id": "S1-01",
                    "card_uid": "EPIC_001_BRK/S1-01",
                    "phase": "REWOUND_TODO",
                    "retries_used": 0,
                    "created_at": "2026-12-13T01:05:00Z",
                    "updated_at": "2026-12-13T01:05:30Z",
                },
                "run-held-1": {
                    "epic_id": "EPIC_001_BRK",
                    "card_id": "S1-02",
                    "card_uid": "EPIC_001_BRK/S1-02",
                    "phase": "HELD",
                    "retries_used": 0,
                    "created_at": "2026-12-13T02:00:00Z",
                    "updated_at": "2026-12-13T02:00:30Z",
                },
                "run-held-2": {
                    "epic_id": "EPIC_001_BRK",
                    "card_id": "S1-02",
                    "card_uid": "EPIC_001_BRK/S1-02",
                    "phase": "HELD",
                    "retries_used": 0,
                    "created_at": "2026-12-13T02:05:00Z",
                    "updated_at": "2026-12-13T02:05:30Z",
                },
            },
        },
    )

    hist_rew = cns_control_loops.collect_dispatch_cycle_history(repo, card_uid="EPIC_001_BRK/S1-01")
    assert [e["phase"] for e in hist_rew] == ["autopilot", "fail", "rewind", "autopilot", "fail", "rewind"]
    dl_rew = cns_control_loops.detect_cyclic_dispatch_deadlock(
        hist_rew,
        card_id="S1-01",
        epic_id="EPIC_001_BRK",
        max_cycles=2,
    )
    assert dl_rew["cyclic_loop_detected"] is True
    assert dl_rew["cycle_count"] == 2

    hist_held = cns_control_loops.collect_dispatch_cycle_history(repo, card_uid="EPIC_001_BRK/S1-02")
    assert [e["phase"] for e in hist_held] == ["autopilot", "fail", "autopilot", "fail"]
    dl_held = cns_control_loops.detect_cyclic_dispatch_deadlock(
        hist_held,
        card_id="S1-02",
        epic_id="EPIC_001_BRK",
        max_cycles=2,
    )
    assert dl_held["cyclic_loop_detected"] is True
    assert dl_held["cycle_count"] == 2


def test_deadlocked_candidates_0_does_not_starve_healthy_siblings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_cns"))
    repo, ep_dir = _init_repo(tmp_path)
    _write_0600_json(
        repo / ".cns-local" / "autopilot_journal.json",
        {
            "schema_version": 1,
            "entries": {
                "run-1": {
                    "epic_id": "EPIC_001_BRK",
                    "card_id": "S1-01",
                    "card_uid": "EPIC_001_BRK/S1-01",
                    "phase": "REWOUND_TODO",
                    "retries_used": 0,
                    "created_at": "2026-12-13T01:00:00Z",
                    "updated_at": "2026-12-13T01:00:10Z",
                },
                "run-2": {
                    "epic_id": "EPIC_001_BRK",
                    "card_id": "S1-01",
                    "card_uid": "EPIC_001_BRK/S1-01",
                    "phase": "REWOUND_TODO",
                    "retries_used": 0,
                    "created_at": "2026-12-13T01:05:00Z",
                    "updated_at": "2026-12-13T01:05:10Z",
                },
            },
        },
    )

    ep = epic_mod.load_epic(ep_dir)
    selected = autopilot._select_ready_candidates([ep], max_count=1, repo_root=repo)
    assert [(e.name, c.id) for e, c, _ in selected] == [("EPIC_001_BRK", "S1-02")]

    # Normal epic dispatch skips deadlocked S1-01 and dispatches healthy S1-02.
    res_healthy = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        dry_run=True,
        max_workers=1,
        runner_name="dry-run",
        profile_name="engineer",
    )
    assert res_healthy["ok"] is True
    assert res_healthy["gate_allowed"] is True
    assert res_healthy["cyclic_loop_detected"] is False
    assert [d["card_id"] for d in res_healthy["dispatched"]] == ["S1-02"]

    # Explicitly targeting deadlocked S1-01 still trips halt_cyclic_deadlock.
    res_targeted = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        card_id="S1-01",
        dry_run=True,
        runner_name="dry-run",
        profile_name="engineer",
    )
    assert res_targeted["ok"] is False
    assert res_targeted["gate_allowed"] is False
    assert res_targeted["cyclic_loop_detected"] is True
    assert res_targeted["gate_reason"] == "deny_control_loop:halt_cyclic_deadlock"

    # Real (non-dry-run) dispatch also claims and completes healthy S1-02 without QueuePrecedenceError.
    _write_local_runner(
        repo,
        "beta-runner",
        "import pathlib; pathlib.Path('src/beta.py').write_text('BETA = 9\\n')",
    )
    res_real = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        dry_run=False,
        max_workers=1,
        runner_name="beta-runner",
        profile_name="engineer",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('ok')"],
        cross_model_verifier=lambda _c: {"passed": True, "reason": "ok"},
    )
    assert res_real["ok"] is True
    assert [d["card_id"] for d in res_real["dispatched"]] == ["S1-02"]
    assert res_real["dispatched"][0]["phase"] == "DONE"

    # If all ready cards are deadlocked (S1-02 is now done), epic-level dispatch surfaces halt_cyclic_deadlock.
    res_all_deadlocked = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        dry_run=True,
        runner_name="dry-run",
        profile_name="engineer",
    )
    assert res_all_deadlocked["ok"] is False
    assert res_all_deadlocked["gate_allowed"] is False
    assert res_all_deadlocked["cyclic_loop_detected"] is True
    assert res_all_deadlocked["gate_reason"] == "deny_control_loop:halt_cyclic_deadlock"
