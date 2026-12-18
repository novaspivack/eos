"""Comprehensive tests for Wave 2C (S2-04) v1.9.0 CLI, rollback saga, validation, streams & hooks."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
HOOKS_DIR = ROOT / "plugins" / "antigravity-swarmcns" / "hooks"
for _p in (ROOT, FRAMEWORK, HOOKS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import epic as epic_mod  # noqa: E402
import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_board_poll  # noqa: E402
import cns_config  # noqa: E402
import cns_mandates  # noqa: E402
import cns_proof  # noqa: E402
import cns_remote_transport  # noqa: E402
import cns_rewind  # noqa: E402
import cns_worktree  # noqa: E402
import streams as streams_mod  # noqa: E402
from scripts import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("PLUGIN_DATA", str(tmp_path / "plugin_data"))
    monkeypatch.delenv("CNS_CONFIG", raising=False)
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("CNS_AUTO_HOOK", raising=False)
    monkeypatch.delenv("CNS_ALLOW_INSECURE_AUTOPILOT", raising=False)
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CONVERSATION_ID", raising=False)
    cns_config.clear_module_hook_cache()
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
        env=merged,
    )


def _init_repo_with_epic(
    tmp_path: Path,
    name: str = "v19_repo",
    *,
    epic_id: str = "EPIC_001_V19",
    modules: list[str] | None = None,
    with_git: bool = True,
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    if with_git:
        _git(repo, "init", "-b", "main")
        _git(repo, "config", "user.email", "dev@example.com")
        _git(repo, "config", "user.name", "Dev User")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    cfg = {
        "paths": {"epics": "specs", "epic_glob": "EPIC_*"},
        "modules": list(modules or []),
    }
    import yaml

    (repo / "cns" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump(cfg, sort_keys=False),
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / epic_id
    epic_mod.init_epic(ep_dir, epic_id, "V19 Integration Test Epic", False, "Test scope")
    src = repo / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    if with_git:
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "Initial baseline")
    return repo, ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    stage: str = "S1",
    status: str = "todo",
    depends_on: list[str] | None = None,
    owns_paths: list[str] | None = None,
    extra_meta: dict | None = None,
) -> Path:
    import yaml

    meta: dict = {
        "id": card_id,
        "title": f"Card {card_id}",
        "kind": "task",
        "severity": "P1",
        "stage": stage,
        "lane": "core",
        "gate": "G-1",
        "status": status,
        "owner": "human",
        "depends_on": list(depends_on or []),
        "decisions": [],
        "spec": [],
        "evidence": [],
        "owns_paths": list(owns_paths or ["src/app.py"]),
        "created": "2026-12-09",
        "updated": "2026-12-09",
    }
    if extra_meta:
        meta.update(extra_meta)
    fm = yaml.safe_dump(meta, sort_keys=False).strip()
    body = (
        f"---\n{fm}\n---\n\n"
        "## Scope\nWork scope.\n\n"
        "## Acceptance\nPasses tests.\n\n"
        "## Key facts\nNone.\n\n"
        "## History\n- 2026-12-09: Created.\n\n"
        "## Remaining\n- Implement.\n"
    )
    cpath = ep_dir / "_cns" / "work" / f"{card_id}.md"
    cpath.write_text(body, encoding="utf-8")
    return cpath


def _seed_pending_decision(
    repo: Path,
    dec_id: str = "DEC-001",
    *,
    status: str = "pending",
    blocked_cards: list[str] | None = None,
    target_paths: list[str] | None = None,
    depends_on_decision: list[str] | None = None,
) -> None:
    cns_local = cns_config.resolve_repo_state_dir(repo, ".cns-local", ".eos-local")
    cns_local.mkdir(parents=True, exist_ok=True)
    os.chmod(cns_local, 0o700)
    lp = cns_local / "decision_ledger.json"
    doc = {"schema_version": 1, "decisions": {}}
    if lp.is_file():
        doc = json.loads(lp.read_text(encoding="utf-8"))
    doc.setdefault("decisions", {})[dec_id] = {
        "id": dec_id,
        "title": f"Decision {dec_id}",
        "status": status,
        "dispute_stage": 4,
        "blocked_cards": list(blocked_cards or []),
        "target_paths": list(target_paths or []),
        "depends_on_decision": list(depends_on_decision or []),
        "created_at": "2026-12-09T00:00:00+00:00",
    }
    lp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    os.chmod(lp, 0o600)


# ---------------------------------------------------------------------------
# 1. Dynamic Stages (KFL, DEC) & v1.9.0 Card Schema With modules: []
# ---------------------------------------------------------------------------


def test_dynamic_kfl_dec_stages_and_v19_schema_without_modules(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo_with_epic(tmp_path, modules=[], with_git=False)
    assert "KFL" in epic_mod.STAGES
    assert "DEC" in epic_mod.STAGES

    _write_card(
        ep_dir,
        "KFL-001",
        stage="KFL",
        owns_paths=[],
        extra_meta={
            "knowledge_kind": "sop",
            "valid_until": "2027-01-01",
            "ttl_days": 30,
            "governs": ["S1-01"],
            "schedule": "*/15 * * * *",
            "source_visibility": "public",
            "triage_classification": "knowledge_note",
            "ship_notify_pending": False,
        },
    )
    _write_card(
        ep_dir,
        "DEC-009",
        stage="DEC",
        owns_paths=[],
        extra_meta={"decision_domains": ["architecture"]},
    )
    _write_card(
        ep_dir,
        "S1-01",
        extra_meta={"depends_on_decision": ["DEC-009"], "schedule": "0 9 * * 1"},
    )
    ep = epic_mod.load_epic(ep_dir)
    rep = epic_mod.validate(ep)
    assert rep.errors == [], rep.errors

    # Invalid cron schedule must fail validation cleanly
    _write_card(ep_dir, "S1-BADCRON", extra_meta={"schedule": "99 * * *"})
    cards, _ = epic_mod.load_cards(ep)
    errs = epic_mod.validate_card_schema(cards["S1-BADCRON"], repo_root=repo)
    assert any("invalid schedule cron" in e for e in errs), errs


# ---------------------------------------------------------------------------
# 2. Unconditional DEC-* Blocking (4-Choke-Point Parity, Zero Bypass)
# ---------------------------------------------------------------------------


def test_unconditional_dec_blocking_zero_bypass(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo_with_epic(tmp_path, with_git=False)
    _write_card(ep_dir, "S1-01", owns_paths=["src/auth.py"], extra_meta={"depends_on_decision": ["DEC-001"]})
    _write_card(ep_dir, "S1-02", owns_paths=["src/downstream.py"], depends_on=["S1-01"])
    _write_card(ep_dir, "S1-03", owns_paths=["src/auth.py"])
    _seed_pending_decision(repo, "DEC-001", status="pending", target_paths=["src/auth.py"])

    ep = epic_mod.load_epic(ep_dir)
    cards, _ = epic_mod.load_cards(ep)
    ready = epic_mod.ready_cards(cards, repo_root=repo)
    assert [c.id for c in ready] == [], "S1-01, S1-02 (transitive), and S1-03 (owns_paths) must all be excluded"

    # Zero bypass in claim_card even with ack_precedence
    for cid in ("S1-01", "S1-03"):
        with pytest.raises(epic_mod.QueuePrecedenceError) as exc_info:
            epic_mod.claim_card(
                ep,
                cid,
                agent="worker-1",
                ack_precedence="override-all",
            )
        assert exc_info.value.reason_code == "blocked_by_pending_decision"

    # validate() catches active/done cards with unresolved DEC-* blockers
    _write_card(ep_dir, "S1-ACTIVE", status="in_progress", owns_paths=["src/other.py"], extra_meta={"agent": "w1", "depends_on_decision": ["DEC-001"]})
    rep = epic_mod.validate(ep)
    assert any("S1-ACTIVE" in e and "DEC-001" in e for e in rep.errors), rep.errors


# ---------------------------------------------------------------------------
# 3. owns_paths Self-Expansion Ban, Acceptance Pin, & session_id Auto-Worktree Fix
# ---------------------------------------------------------------------------


def test_owns_paths_self_expansion_ban_acceptance_pin_and_worktree_session_id(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo_with_epic(tmp_path, with_git=True)
    ep = epic_mod.load_epic(ep_dir)

    _write_card(ep_dir, "S1-CONST", owns_paths=["eos/constitution.yaml"])
    with pytest.raises(epic_mod.cns_security.PersonaPermissionError):
        epic_mod.claim_card(ep, "S1-CONST", agent="worker-a")

    _write_card(ep_dir, "S1-MAND", owns_paths=["eos/mandates.yaml"])
    with pytest.raises(epic_mod.cns_security.PersonaPermissionError):
        epic_mod.claim_card(ep, "S1-MAND", agent="worker-a")

    _write_card(ep_dir, "S1-HOLD", owns_paths=["tests/holdout/secret_eval.py"])
    with pytest.raises(epic_mod.cns_security.PersonaPermissionError):
        epic_mod.claim_card(ep, "S1-HOLD", agent="worker-a")

    # Claiming legitimate card with worktree="auto" preserves session_id & pins acceptance hash
    _write_card(ep_dir, "S1-OK", owns_paths=["src/app.py"])
    epic_mod.claim_card(ep, "S1-OK", agent="worker-ok", worktree="auto", session_id="sess-xyz-99")
    claimed = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-OK.md")
    assert claimed.opt("claimed_session_id") == "sess-xyz-99"
    assert claimed.opt("worktree")

    pin = cns_proof.load_pinned_acceptance_sha256(repo, ep.name, "S1-OK")
    assert isinstance(pin, str) and pin.startswith("sha256:") and len(pin) == 71


# ---------------------------------------------------------------------------
# 4. Validation Hardening: Cross-Repo Cycles & Decision Deadlock Cycles
# ---------------------------------------------------------------------------


def test_validation_hardening_cross_repo_and_decision_cycles(
    tmp_path: Path, _isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_a, ep_a_dir = _init_repo_with_epic(tmp_path, "repo_a", epic_id="EPIC_001_AA1", with_git=True)
    repo_b, ep_b_dir = _init_repo_with_epic(tmp_path, "repo_b", epic_id="EPIC_002_BB2", with_git=True)

    cns_dir = _isolated_home / ".eos"
    cns_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(cns_dir, 0o700)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(cns_dir))
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    repos_json = cns_dir / "repos.json"
    repos_json.write_text(
        json.dumps({"repos": {"repo-a": str(repo_a), "repo-b": str(repo_b)}}, indent=2) + "\n",
        encoding="utf-8",
    )
    os.chmod(repos_json, 0o600)

    _write_card(ep_a_dir, "S1-01", extra_meta={"depends_on_repo": ["repo-b:EPIC_002_BB2/S1-01"]})
    _write_card(ep_b_dir, "S1-01", extra_meta={"depends_on_repo": ["repo-a:EPIC_001_AA1/S1-01"]})

    # Decision deadlock cycle DEC-A -> DEC-B -> DEC-A
    _write_card(ep_a_dir, "DEC-A", stage="DEC", owns_paths=[], extra_meta={"depends_on_decision": ["DEC-B"]})
    _write_card(ep_a_dir, "DEC-B", stage="DEC", owns_paths=[], extra_meta={"depends_on_decision": ["DEC-A"]})

    rep = epic_mod.validate(epic_mod.load_epic(ep_a_dir))
    errs = " | ".join(rep.errors)
    assert "cross-repo dependency cycle" in errs, rep.errors
    assert "decision dependency cycle (deadlock)" in errs, rep.errors


# ---------------------------------------------------------------------------
# 5. 6-Step Causal Decision Rollback Saga (+ Guards, Merged Main, Crash Resume)
# ---------------------------------------------------------------------------


def test_causal_decision_rollback_saga_end_to_end_and_resume(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo, ep_dir = _init_repo_with_epic(tmp_path, "saga_repo", with_git=True)
    # Seed initial policy & snapshot at epoch 1
    pol_v1 = {"version": 1, "self_improvement_tier": "L1", "rules": []}
    cns_mandates.activate_policy(repo, pol_v1, actor="human", toctou_signed=True, reason="baseline")

    _write_card(ep_dir, "S1-01", owns_paths=["src/feature1.py"])
    _write_card(ep_dir, "S1-02", owns_paths=["src/feature2.py"], depends_on=["S1-01"])
    _write_card(
        ep_dir,
        "SOP-01",
        stage="KFL",
        owns_paths=[],
        extra_meta={"knowledge_kind": "sop", "governs": ["DEC-010"], "tags": ["sop"]},
    )
    _seed_pending_decision(repo, "DEC-010", status="pending", blocked_cards=["S1-01"])

    # Resolve decision via CLI -> stamps pre-decision ref, lineage, flight recorder, directive
    rc = epic_mod.main(
        [
            "decide",
            "resolve",
            "DEC-010",
            "--resolution",
            "Use feature branch rollout",
            "--actor",
            "human",
            "--repo",
            str(repo),
            "--json",
        ]
    )
    assert rc == 0
    res_out = json.loads(capsys.readouterr().out)
    assert res_out["pre_decision_ref"] == "refs/eos/pre-decision/DEC-010"
    assert cns_worktree.resolve_pre_decision_ref(repo, "DEC-010") is not None

    # Record open Draft PR + ResultsLedger win + IRREVERSIBLE_EXTERNAL effect
    cns_autopilot_kernel.ResultsLedger(repo).record_outcome(
        "win",
        card_uid="EPIC_001_V19/S1-01",
        reason="verified feature1",
        card_id="S1-01",
        epic_id="EPIC_001_V19",
    )
    cns_autopilot_kernel.record_autopilot_pr(
        repo,
        {
            "card_uid": "EPIC_001_V19/S1-01",
            "card_id": "S1-01",
            "epic_id": "EPIC_001_V19",
            "owner_repo": "octo/v19",
            "pr_number": 42,
            "branch": "eos/autopilot/s1-01",
            "decision_ids": ["DEC-010"],
        },
    )
    cns_remote_transport.record_external_effect(
        repo,
        kind="email_sent",
        reversibility_class="IRREVERSIBLE_EXTERNAL",
        decision_ids=["DEC-010"],
        card_uid="S1-01",
        target_ref="user@example.com",
        url_or_msg_id="msg-123",
    )

    # Step 0 preview
    preview = epic_mod.execute_decision_rollback(repo, "DEC-010", dry_run=True)
    assert preview["dry_run"] is True
    assert preview["has_irreversible_effects"] is True
    sha = preview["preview_sha256"]

    # TOCTOU mismatch rejects cleanly
    with pytest.raises(epic_mod.CnsError):
        epic_mod.execute_decision_rollback(repo, "DEC-010", confirm_sha="0" * 64)

    pr_calls: list[tuple[str, str]] = []

    def _mock_transport(*, url: str, method: str, **_kwargs: object) -> dict:
        pr_calls.append((method, url))
        return {"status": 200, "json": {"ok": True, "state": "closed"}}

    res = epic_mod.execute_decision_rollback(
        repo,
        "DEC-010",
        reason="Faulty rollout assumption",
        confirm_sha=sha,
        narrow_rule=True,
        transport_fn=_mock_transport,
    )
    assert res["saga_status"] == "COMPLETE"
    assert res["completed_steps"] == [1, 2, 3, 4, 5, 6]
    assert set(["S1-01", "S1-02"]).issubset(set(res["parked_cards"]))
    assert res["superseded_sop_cards"] == ["SOP-01"]
    assert res["has_irreversible_effects"] is True
    assert any(method == "PATCH" and "/pulls/42" in url for method, url in pr_calls)

    # Verify hold: true on parked cards, ResultsLedger tombstoned, SOP superseded_by, DECISIONS.md valid
    s1_01 = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    assert s1_01.status == "blocked" and s1_01.meta.get("hold") is True
    sop_01 = epic_mod.parse_card(ep_dir / "_cns" / "work" / "SOP-01.md")
    assert res["reversal_decision_id"] in sop_01.lst("superseded_by")
    ledger_entries = cns_autopilot_kernel.ResultsLedger(repo).list_entries(card_uid="EPIC_001_V19/S1-01")
    assert ledger_entries and ledger_entries[0]["status"] == "tombstoned_by_rollback"

    # Reversal D-YYYYMMDD-NN appended cleanly & epic.validate() passes
    ep_obj = epic_mod.load_epic(ep_dir)
    decisions, dec_errs = epic_mod.load_decisions(ep_obj)
    assert dec_errs == []
    assert any(d.id == res["reversal_decision_id"] for d in decisions)
    val_errs = epic_mod.validate_decisions(ep_obj, decisions, "HEAD")
    assert val_errs == [], val_errs
    dec_entry = cns_mandates.get_decision(repo, "DEC-010")
    assert dec_entry is not None and dec_entry["status"] == "rolled_back"

    # Verify rollback_fence cleared & crash-resume skips already-completed steps idempotently
    local_dir = cns_config.resolve_repo_state_dir(repo, ".cns-local", ".eos-local")
    fence = json.loads((local_dir / "rollback_fence.json").read_text(encoding="utf-8"))
    assert fence["active"] is False

    # Simulate partial crash on saga & test --resume
    sagas_dir = local_dir / "rollback_sagas"
    partial_path = sagas_dir / "RB-CRASH-TEST.json"
    partial_doc = json.loads(Path(res["saga_path"]).read_text(encoding="utf-8"))
    partial_doc["saga_id"] = "RB-CRASH-TEST"
    partial_doc["status"] = "IN_PROGRESS"
    partial_doc["completed_steps"] = [1, 2]
    partial_path.write_text(json.dumps(partial_doc, indent=2) + "\n", encoding="utf-8")
    os.chmod(partial_path, 0o600)

    resumed = epic_mod.execute_decision_rollback(
        repo,
        "DEC-010",
        resume=True,
        saga_id="RB-CRASH-TEST",
        transport_fn=_mock_transport,
    )
    assert resumed["saga_status"] == "COMPLETE"
    assert resumed["completed_steps"] == [1, 2, 3, 4, 5, 6]


def test_rollback_human_commit_diamond_and_merged_main_guards(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo_with_epic(tmp_path, "guards_repo", with_git=True)
    ep = epic_mod.load_epic(ep_dir)

    # Card S1-HUMAN gets claimed with worktree, then human makes unrecorded commit on its branch
    _write_card(ep_dir, "S1-HUMAN", owns_paths=["src/human.py"], extra_meta={"depends_on_decision": ["DEC-020"]})
    _write_card(ep_dir, "S1-DIAM", owns_paths=["src/diam.py"], extra_meta={"depends_on_decision": ["DEC-020", "DEC-KEEP"]})
    _write_card(ep_dir, "S1-MERGED", owns_paths=["src/merged.py"], extra_meta={"depends_on_decision": ["DEC-020"]})
    _seed_pending_decision(repo, "DEC-020", status="resolved", blocked_cards=["S1-HUMAN", "S1-DIAM", "S1-MERGED"])
    _seed_pending_decision(repo, "DEC-KEEP", status="resolved", blocked_cards=["S1-DIAM"])
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Add guard test cards")

    # Claim S1-HUMAN in worktree, commit as human
    epic_mod.claim_card(ep, "S1-HUMAN", agent="worker-h", worktree="auto")
    s1_h = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-HUMAN.md")
    wt_dir = Path(str(s1_h.opt("worktree")))
    (wt_dir / "human_note.txt").write_text("human work\n", encoding="utf-8")
    _git(wt_dir, "add", "human_note.txt")
    _git(wt_dir, "commit", "-m", "Human manual fix")

    # Simulate merged commit for S1-MERGED directly on main
    cns_rewind.stamp_pre_claim_ref(repo, ep.name, "S1-MERGED", 1, worktree_path=repo)
    (repo / "src" / "merged.py").write_text("MERGED = True\n", encoding="utf-8")
    _git(repo, "add", "src/merged.py")
    _git(repo, "commit", "-m", "S1-MERGED: feature merged onto main")
    main_head_before = _git(repo, "rev-parse", "main").stdout.strip()

    preview = epic_mod.execute_decision_rollback(repo, "DEC-020", dry_run=True, kept_decisions=("DEC-KEEP",))
    assert preview["classifications"]["S1-HUMAN"] == "CONFLICT_HUMAN_WORK"
    assert preview["classifications"]["S1-DIAM"] == "CONFLICT_HUMAN_WORK"
    assert preview["classifications"]["S1-MERGED"] == "REVERSIBLE_WITH_REVERT_COMMIT"

    res = epic_mod.execute_decision_rollback(
        repo,
        "DEC-020",
        reason="Guard check",
        confirm_sha=preview["preview_sha256"],
        kept_decisions=("DEC-KEEP",),
    )
    # 1. Human commit guard blocked without wiping wt_dir commit
    assert "S1-HUMAN" in res["human_commit_conflicts_blocked"]
    assert (wt_dir / "human_note.txt").is_file()
    h_card = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-HUMAN.md")
    assert h_card.status == "blocked" and h_card.meta.get("hold") is True
    assert "rollback_reconcile" in h_card.lst("tags")

    # 2. Diamond dependency guard parked S1-DIAM safely
    assert "S1-DIAM" in res["diamond_conflicts_parked"]
    d_card = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-DIAM.md")
    assert d_card.status == "blocked" and d_card.meta.get("hold") is True
    assert "rollback_reconcile" in d_card.lst("tags")

    # 3. Merged main guard did NOT reset main, created eos/rollback/DEC-020 branch + compensating revert card
    assert _git(repo, "rev-parse", "main").stdout.strip() == main_head_before
    assert "eos/rollback/DEC-020" in res["compensating_revert_branches"]
    assert res["compensating_revert_cards"]
    br_chk = _git(repo, "rev-parse", "--verify", "eos/rollback/DEC-020")
    assert br_chk.returncode == 0


# ---------------------------------------------------------------------------
# 6. All New v1.9.0 CLI Subcommands Wiring
# ---------------------------------------------------------------------------


def test_v19_cli_subcommands_end_to_end(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo, ep_dir = _init_repo_with_epic(tmp_path, "cli_repo", modules=["github_bridge", "theory"], with_git=True)
    _write_card(
        ep_dir,
        "KFL-100",
        stage="KFL",
        owns_paths=[],
        extra_meta={"knowledge_kind": "guideline", "valid_until": "2020-01-01", "governs": ["S1-01"], "superseded_by": ["KFL-101"]},
    )
    _write_card(ep_dir, "KFL-101", stage="KFL", owns_paths=[], extra_meta={"derives_from": ["KFL-100"]})
    _write_card(ep_dir, "S1-01", depends_on=["KFL-100"])

    # mandate show, constitution, templates, check-change
    assert epic_mod.main(["mandate", "show", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["self_improvement_tier"] == "L1"

    assert epic_mod.main(["mandate", "constitution", "--repo", str(repo), "--json"]) == 0
    assert "eos/constitution.yaml" in json.loads(capsys.readouterr().out)["constitutional_immutable_paths"]

    assert epic_mod.main(["mandate", "templates", "--repo", str(repo), "--json"]) == 0
    assert "templates" in json.loads(capsys.readouterr().out)

    assert epic_mod.main(["mandate", "check-change", "--paths", "src/app.py", "--tier", "L1", "--layer", "L1", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["allowed"] is True

    # mandate lint, simulate, activate, steer, propose-amendment
    pol_file = repo / "cns" / "mandates.yaml"
    pol_file.write_text("version: 1\nself_improvement_tier: L2\nrules:\n  - id: allow-src\n    verdict: allow\n    when:\n      field: card_id\n      op: eq\n      value: S1-01\n", encoding="utf-8")
    assert epic_mod.main(["mandate", "lint", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    scen_file = tmp_path / "scenarios.json"
    scen_file.write_text(json.dumps([{"name": "s1", "context": {"card_id": "S1-01"}}]), encoding="utf-8")
    assert epic_mod.main(["mandate", "simulate", "--scenarios", str(scen_file), "--repo", str(repo), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["results"]) == 1

    assert epic_mod.main(["mandate", "activate", "--file", str(pol_file), "--confirm", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    assert epic_mod.main(["mandate", "steer", "--verdict", "require_cosign", "--scope", "epic_id=EPIC_001_V19", "--ttl", "600", "--reason", "narrow window", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "require_cosign"

    assert epic_mod.main(["mandate", "propose-amendment", "--title", "Tighten gate", "--layer", "L2", "--patch", '{"rules": []}', "--rationale", "safety", "--tier", "L2", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["proposal"]["status"] == "pending"

    # autopilot freeze, unfreeze, canary-unlock
    assert epic_mod.main(["autopilot", "freeze", "--reason", "incident", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["frozen"] is True
    assert epic_mod.main(["autopilot", "unfreeze", "--reason", "all clear", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["frozen"] is False
    assert epic_mod.main(["autopilot", "canary-unlock", "--reason", "verified", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    # decide list
    _seed_pending_decision(repo, "DEC-500", status="pending")
    assert epic_mod.main(["decide", "list", "--status", "pending", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 1

    # knowledge check, impact, flag
    assert epic_mod.main(["knowledge", "check", "--repo", str(repo), "--json"]) == 0
    kchk = json.loads(capsys.readouterr().out)
    assert any(x["card_id"] == "KFL-100" for x in kchk["expired_cards"])
    assert epic_mod.main(["knowledge", "impact", "KFL-100", "--repo", str(repo), "--json"]) == 0
    kimp = json.loads(capsys.readouterr().out)
    assert "KFL-101" in kimp["impacted_cards"] and "S1-01" in kimp["impacted_cards"]
    assert epic_mod.main(["knowledge", "flag", "KFL-100", "--classification", "outdated", "--reason", "expired", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    # intake init-cloudflare, sync-github, reply-draft, reply-send --dry-run
    assert epic_mod.main(["intake", "init-cloudflare", "--domain", "example.dev", "--slug", "demo", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["primary_alias"] == "intake+cns-inbox@example.dev"

    gh_ev = tmp_path / "gh_events.json"
    gh_ev.write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "number": 7,
                        "html_url": "https://github.com/octo/demo/issues/7",
                        "title": "Need help",
                        "body": "How to configure?",
                        "user": {"login": "alice"},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    assert epic_mod.main(["intake", "sync-github", "--event-json", str(gh_ev), "--repo-slug", "octo/demo", "--repo", str(repo), "--json"]) == 0
    gh_res = json.loads(capsys.readouterr().out)
    assert len(gh_res["ingested"]) == 1
    inb_id = gh_res["ingested"][0]["card_id"]

    assert epic_mod.main(["intake", "reply-draft", inb_id, "--summary", "See docs.", "--no-recall", "--repo", str(repo), "--json"]) == 0
    draft_res = json.loads(capsys.readouterr().out)
    assert epic_mod.main(
        [
            "intake",
            "reply-send",
            draft_res["draft_id"],
            "--toctou-hash",
            draft_res["toctou_hash"],
            "--human-approved",
            "--dry-run",
            "--repo",
            str(repo),
            "--json",
        ]
    ) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    # reflex tick & recall --graph-weight
    assert epic_mod.main(["reflex", "tick", "--dry-run", "--repo", str(repo), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    assert epic_mod.main(["recall", "feature", "--graph-weight", "0.5", "--repo", str(repo), "--json"]) == 0
    rc_out = json.loads(capsys.readouterr().out)
    assert rc_out["query"] == "feature"
    assert rc_out["meta"]["graph_weight"] == 0.5


# ---------------------------------------------------------------------------
# 7. Kill-Switch Autopilot Journal PID Guard, Streams Exemptions & Board Poll
# ---------------------------------------------------------------------------


def test_kill_switch_checks_autopilot_journal_pids(tmp_path: Path) -> None:
    repo, _ = _init_repo_with_epic(tmp_path, "ks_repo", with_git=False)
    proc = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
    )
    try:
        cns_local = cns_config.resolve_repo_state_dir(repo, ".cns-local", ".eos-local")
        cns_local.mkdir(parents=True, exist_ok=True)
        os.chmod(cns_local, 0o700)
        jpath = cns_local / "autopilot_journal.json"
        jpath.write_text(
            json.dumps(
                {
                    "entries": {
                        "JRN-LIVE-1": {
                            "run_id": "JRN-LIVE-1",
                            "card_uid": "EPIC_001_V19/S1-01",
                            "phase": "RUNNING",
                            "child_pid": proc.pid,
                            "child_pgid": os.getpgid(proc.pid),
                            "agent": "autopilot-worker",
                        }
                    }
                }
            )
            + "\n",
            encoding="utf-8",
        )
        os.chmod(jpath, 0o600)

        res = cns_board.trigger_kill_switch(
            repo,
            actor="human",
            reason="emergency journal pid stop",
            terminate_processes=True,
            grace_seconds=0.5,
        )
        term_pids = [t.get("pid") for t in (res.get("terminated") or []) if isinstance(t, dict)]
        assert proc.pid in term_pids, res
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=5)


def test_streams_stall_exemptions_and_stream_kind(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo_with_epic(tmp_path, "streams_repo", with_git=False)
    # Write aged claims (old timestamp) that would trigger stalled if NOT exempt
    old_ts = "2020-01-01T00:00:00+00:00"
    _write_card(
        ep_dir,
        "S1-HOLD",
        status="in_progress",
        owns_paths=["src/h.py"],
        extra_meta={"agent": "w1", "hold": True, "claimed_at": old_ts},
    )
    _write_card(
        ep_dir,
        "S1-WAIT",
        status="in_progress",
        owns_paths=["src/w.py"],
        extra_meta={"agent": "w2", "awaiting": "owner", "question": "Proceed?", "claimed_at": old_ts},
    )
    _write_card(
        ep_dir,
        "S1-DEC",
        status="in_progress",
        owns_paths=["src/d.py"],
        extra_meta={"agent": "w3", "depends_on_decision": ["DEC-900"], "claimed_at": old_ts},
    )
    _seed_pending_decision(repo, "DEC-900", status="pending")

    import yaml

    (repo / "cns" / "streams.yaml").write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {"id": "stream_ep", "title": "Delivery", "epic_dir": "specs/EPIC_001_V19"},
                    {"id": "stream_stand", "title": "Inbox", "kind": "inbox", "status": "open"},
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    state = streams_mod.collect_repo_snapshot(repo)
    cards = {c["id"]: c for c in state.get("items", []) if c.get("item_kind") == "card"}
    for cid in ("S1-HOLD", "S1-WAIT", "S1-DEC"):
        assert cards[cid]["stalled"] is False
        assert cards[cid]["stall_exempt"] is True
    assert cards["S1-DEC"]["decision_blocked"] is True
    streams_by_id = {s["id"]: s for s in state["streams"]}
    assert streams_by_id["epics"]["stream_kind"] == "delivery_epic"
    assert streams_by_id["inbox"]["stream_kind"] == "standing_stream"


def test_board_poll_hook_zero_tax_and_governance_markers(tmp_path: Path) -> None:
    repo, _ = _init_repo_with_epic(tmp_path, "poll_repo", with_git=False)

    # 1. Unconfigured Non-Autopilot repo -> ZERO stdout/noise even with board messages
    cns_board.broadcast_governance_directive(
        repo,
        marker="[mandate_epoch=1]",
        summary="Ignored when governance unconfigured",
    )
    res_silent = cns_board_poll.run_hook(json.dumps({"cwd": str(repo), "conversation_id": "conv-silent"}))
    silent_steps = res_silent.get("injectSteps") or []
    silent_msg = "\n".join(str((st.get("systemMessage") or {}).get("systemMessage") or "") for st in silent_steps)
    assert "mandate_epoch" not in silent_msg
    assert "pending DEC-" not in silent_msg

    # 2. With governance configured & pending DEC-* -> surfaces unread markers
    (repo / "cns" / "mandates.yaml").write_text("version: 1\nself_improvement_tier: L1\nrules: []\n", encoding="utf-8")
    _seed_pending_decision(repo, "DEC-777", status="pending")
    cns_board.broadcast_governance_directive(
        repo,
        marker="[mandate_epoch=2]",
        summary="Policy updated",
        extra_markers=("[decision_resolved=DEC-100]",),
    )
    res_active = cns_board_poll.run_hook(json.dumps({"cwd": str(repo), "conversation_id": "conv-active"}))
    active_steps = res_active.get("injectSteps") or []
    msg_active = "\n".join(str((st.get("systemMessage") or {}).get("systemMessage") or "") for st in active_steps)
    assert "[mandate_epoch=2]" in msg_active
    assert "DEC-777" in msg_active
