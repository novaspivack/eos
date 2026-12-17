"""EOS v1.9.0 Deterministic Seeded Chaos Fuzz & AST Ratchet Suite (S3-03).

Pure Python 3.9+ stdlib + PyYAML only (zero third-party fuzz/dev dependencies).
Exercises:
1. Dispatch stampede concurrency fuzz (budget_reservations.json + hourly invocation cap + $0.00 floor).
2. Reflex FIFO eviction storm (5,000 unrelated noise events vs durable card_hops).
3. Cross-wave oscillation & monotonic test-progress breaker fuzz.
4. Causal Rollback fuzz (diamond dependency, Human-Commit Guard, already-merged main revert card, crash --resume).
5. 5,000-node GraphRAG weighted PPR + pre-redirection is_private=0 stripping + tombstoned_by_rollback salience fuzz.
6. Hostile predicate AST depth/clause/operator fuzz, TOCTOU hash tampering fuzz, cross-repo symlink/cycle fuzz.
7. Positive + adversarial negative unit tests for all 8 check_v190_* AST ratchets, lock ordering, and never-tracked checks.
"""

from __future__ import annotations

import concurrent.futures
import copy
import json
import os
import random
import site
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
MODULES_AUTOPILOT = ROOT / "modules" / "autopilot"
SCRIPTS = ROOT / "scripts"

for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants  # noqa: E402
import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_cross_repo  # noqa: E402
import cns_device  # noqa: E402
import cns_intake  # noqa: E402
import cns_mandates  # noqa: E402
import cns_recall  # noqa: E402
import cns_reflex  # noqa: E402
import cns_remote_transport  # noqa: E402
import cns_rewind  # noqa: E402
import cns_v19_gates  # noqa: E402
import cns_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
from modules.autopilot import autopilot  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.delenv("CNS_CONFIG", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    cns_mandates.clear_governance_cache()
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(
    tmp_path: Path,
    name: str = "chaos_v190",
    *,
    epic_id: str = "EPIC_001_CH9",
    modules: tuple[str, ...] = (),
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Chaos Tester")
    _git(repo, "config", "user.email", "chaos@example.com")
    install_mod.install(repo, with_starter=False, modules=modules)
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\ninternal/\n", encoding="utf-8")
    cfg = {
        "repo_id": name,
        "paths": {"epics": "specs", "epic_glob": "EPIC_*"},
        "modules": list(modules),
    }
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump(cfg, sort_keys=False),
        encoding="utf-8",
    )
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    ep_dir = repo / "specs" / epic_id
    epic_mod.init_epic(ep_dir, epic_id, "Chaos v1.9.0 Test Epic", light=False, scope="Chaos test scope.")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str | None = None,
    stage: str = "S1",
    status: str = "todo",
    owner: str | None = None,
    depends_on: list[str] | None = None,
    owns_paths: list[str] | None = None,
    body_extra: str = "",
    extra_meta: dict[str, Any] | None = None,
) -> Path:
    meta: dict[str, Any] = {
        "id": card_id,
        "title": title or f"Card {card_id}",
        "kind": "task",
        "severity": "P1",
        "stage": stage,
        "lane": "core",
        "gate": "G-1",
        "status": status,
        "owner": owner,
        "depends_on": list(depends_on or []),
        "decisions": [],
        "spec": [],
        "evidence": [],
        "owns_paths": list(owns_paths if owns_paths is not None else ["src/app.py"]),
        "created": "2026-12-09",
        "updated": "2026-12-09",
    }
    if extra_meta:
        meta.update(extra_meta)
    fm = yaml.safe_dump(meta, sort_keys=False).strip()
    body = (
        f"---\n{fm}\n---\n\n"
        f"# {card_id} — {meta['title']}\n\n"
        "## Scope\nChaos test scope.\n\n"
        "## Acceptance\nPasses chaos checks.\n\n"
        f"{body_extra}\n"
    )
    cpath = cns_config.resolve_epic_meta_dir(ep_dir) / "work" / f"{card_id}.md"
    cpath.parent.mkdir(parents=True, exist_ok=True)
    cpath.write_text(body, encoding="utf-8")
    return cpath


def _write_tree(base: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return base


# ---------------------------------------------------------------------------
# 1. Dispatch Stampede Concurrency Fuzz (budget_reservations.json + hourly cap + $0 floor)
# ---------------------------------------------------------------------------


def test_chaos_fuzz_dispatch_stampede_budget_and_hourly_cap(tmp_path: Path) -> None:
    rng = random.Random(1901)

    for trial in range(4):
        repo, ep_dir = _init_git_repo(tmp_path / f"t_{trial}", f"stampede_{trial}", modules=("autopilot",))
        cap_usd = round(rng.uniform(1.0, 2.5), 2)
        res_usd = 0.50
        max_inv_hr = rng.randint(2, 5)
        max_by_budget = int(cap_usd // res_usd)
        expected_max_slots = min(max_inv_hr, max_by_budget)

        cands = [
            {"card_uid": f"EPIC_001_CH9/S1-{i:02d}", "epic_id": "EPIC_001_CH9", "card_id": f"S1-{i:02d}", "runner": "mock"}
            for i in range(1, 13)
        ]

        def _stampede(idx: int) -> dict[str, Any]:
            return cns_autopilot_kernel.reserve_dispatch_slots(
                repo,
                candidates=[cands[idx]],
                cap_usd=cap_usd,
                base_spent_usd=0.0,
                reservation_usd=res_usd,
                max_invocations_per_hour=max_inv_hr,
                max_wall_minutes_per_hour=60,
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(_stampede, range(len(cands))))

        allowed = [r for r in results if r["allowed"]]
        denied = [r for r in results if not r["allowed"]]
        assert len(allowed) == expected_max_slots, f"trial={trial} allowed={len(allowed)} expected={expected_max_slots}"
        assert len(denied) == len(cands) - expected_max_slots

        # Reconcile first admitted slot with $0.00 runner telemetry -> must enforce $0.50 floor
        first_rid = allowed[0]["reserved"][0]["reservation_id"]
        rec = cns_autopilot_kernel.reconcile_budget_reservation(
            repo,
            first_rid,
            actual_cost_usd=0.0,
            wall_seconds=5.0,
            attempt_outcome="verified_done",
            record_usage=True,
        )
        assert rec["reconciled_cost_usd"] >= res_usd
        assert cns_device.summarize_rolling_24h_usage(repo)["cost_usd_24h"] >= res_usd

        res_file = repo / ".eos-local" / "budget_reservations.json"
        assert res_file.is_file()
        assert (res_file.stat().st_mode & 0o777) == 0o600


def test_chaos_fuzz_zero_dollar_runner_telemetry_reconciles_floor(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_repo(tmp_path, "zero_dollar_dispatch", modules=("autopilot",))
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_doc = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_doc["autopilot"] = {"enabled": True, "max_workers": 2}
    cfg_doc["autopilot_v2"] = {
        "enabled": True,
        "max_workers": 2,
        "default_run_reservation_usd": 0.50,
    }
    cfg_doc["worktree"] = {"enabled": True, "isolation_mode": "sibling"}
    cfg_path.write_text(yaml.safe_dump(cfg_doc, sort_keys=False), encoding="utf-8")
    cns_config._CONFIG = None
    cns_config.clear_module_hook_cache()
    epic_mod.new_card(
        epic_mod.load_epic(ep_dir),
        "S1-01",
        "Zero dollar telemetry card",
        "S1",
        owns_paths=["src/app.py"],
        scope="Zero dollar telemetry test.",
        acceptance="Passes.",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add S1-01")

    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    runners_cfg = local_dir / "autopilot_runners.json"
    runners_cfg.write_text(
        json.dumps(
            {
                "runners": {
                    "zero-cost": {
                        "command": [sys.executable, "-c", "print('ok')"],
                        "prompt_mode": "stdin",
                        "timeout_seconds": 10.0,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    os.chmod(runners_cfg, 0o600)

    r1 = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="zero-cost",
        card_id="S1-01",
        budget_cap_usd=0.60,
        grace_seconds=0.2,
    )
    assert r1["gate_allowed"] is True, r1.get("gate_reason")
    assert len(r1["dispatched"]) == 1, (r1.get("gate_reason"), r1.get("candidate_cards"), r1.get("dispatched"))
    assert cns_device.summarize_rolling_24h_usage(repo)["cost_usd_24h"] >= 0.50

    # Second dispatch with 0.60 cap must now fail closed because $0.50 floor was charged
    r2 = autopilot.dispatch_epic(
        repo,
        epic_path=ep_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="zero-cost",
        card_id="S1-01",
        budget_cap_usd=0.60,
        grace_seconds=0.2,
    )
    assert r2["gate_allowed"] is False


# ---------------------------------------------------------------------------
# 2. Reflex FIFO Eviction Storm (5,000 unrelated noise events vs durable card_hops)
# ---------------------------------------------------------------------------


def test_chaos_fuzz_reflex_5000_noise_fifo_eviction_preserves_card_hops(tmp_path: Path) -> None:
    rng = random.Random(1902)
    repo, _ = _init_git_repo(tmp_path, "reflex_storm")
    (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
    (repo / ".eos-local" / "reflex.yaml").write_text(
        "max_reflex_hops: 3\ncooldown_seconds: 0\nslot_cap: 64\n",
        encoding="utf-8",
    )

    protected_cards = [
        ("EPIC_001_CH9", "S1-01"),
        ("EPIC_001_CH9", "S2-07"),
    ]
    for ep_id, cid in protected_cards:
        for hop in range(3):
            r = cns_reflex.evaluate_reflexes(
                repo,
                dry_run=False,
                event_overrides=[
                    {
                        "event_id": f"prot-{cid}-{hop}",
                        "event_type": "verify_failed",
                        "epic_id": ep_id,
                        "card_id": cid,
                        "chain_id": f"{ep_id}/{cid}",
                    }
                ],
                now=1000.0 + hop,
            )
            assert len(r["wake_recommendations"]) == 1

    # Blast 5,000 seeded unrelated noise events in randomized batch sizes
    sent = 0
    now_t = 2000.0
    while sent < 5000:
        bsz = min(rng.randint(32, 96), 5000 - sent)
        batch = []
        for _ in range(bsz):
            n = sent
            sent += 1
            ev_type = rng.choice(["verify_failed", "board_noise", "ci_failed", "card_idle"])
            batch.append(
                {
                    "event_id": f"noise-{n}",
                    "event_type": ev_type,
                    "target_key": f"noise-target-{n}",
                    "chain_id": f"noise-chain-{n}",
                }
            )
        cns_reflex.evaluate_reflexes(repo, dry_run=False, event_overrides=batch, now=now_t)
        now_t += 1.0

    state_path = repo / cns_reflex.REFLEX_STATE_REL_PATH
    assert (state_path.stat().st_mode & 0o777) == 0o600
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert len(saved["hop_counts"]) <= cns_reflex.MAX_HOP_ENTRIES
    for ep_id, cid in protected_cards:
        assert f"{ep_id}/{cid}" not in saved["hop_counts"]
        assert saved["card_hops"][f"card:{ep_id}/{cid}"] == 3
        blocked = cns_reflex.evaluate_reflexes(
            repo,
            dry_run=False,
            event_overrides=[
                {
                    "event_id": f"post-storm-{cid}-{rng.randint(1, 99999)}",
                    "event_type": "verify_failed",
                    "epic_id": ep_id,
                    "card_id": cid,
                    "chain_id": f"fresh-chain-{cid}",
                }
            ],
            now=now_t + 50.0,
        )
        assert blocked["wake_recommendations"] == []
        assert any(s.get("gate_reason") == "deny_hop_limit" for s in blocked["suppressed_events"])


# ---------------------------------------------------------------------------
# 3. Cross-Wave Oscillation & Monotonic Test-Progress Breaker Fuzz
# ---------------------------------------------------------------------------


def test_chaos_fuzz_oscillation_monotonic_progress_and_3wave_churn(tmp_path: Path) -> None:
    rng = random.Random(1903)
    repo, _ = _init_git_repo(tmp_path, "osc_fuzz")

    # 1. Normalization fuzz: varying timestamps, line numbers, and temp worktree paths hash identically
    for i in range(25):
        ts1 = f"2026-12-{rng.randint(10, 28):02d}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z"
        ts2 = f"2026-12-{rng.randint(10, 28):02d}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z"
        s1 = f"{ts1} AssertionError tests/test_a.py:{rng.randint(10, 99)} in /tmp/wt_{i}/src/x.py"
        s2 = f"{ts2} AssertionError tests/test_a.py:{rng.randint(100, 999)} in /var/folders/aa/tmp_{i}/src/x.py"
        assert cns_autopilot_kernel._normalize_retry_loop_text(s1) == cns_autopilot_kernel._normalize_retry_loop_text(s2)

    # 2. Monotonic test progress fuzz
    for _ in range(40):
        prev_p = rng.randint(0, 50)
        prev_f = rng.randint(1, 20)
        new_p = rng.randint(0, 50)
        new_f = rng.randint(0, 30)
        line = f"{new_p} passed, {new_f} failed in 0.25s"
        assert cns_autopilot_kernel.parse_test_counts(line) == (new_p, new_f)
        ok = cns_autopilot_kernel.evaluate_monotonic_test_progress(
            prev_failed=prev_f, new_failed=new_f, prev_passed=prev_p, new_passed=new_p
        )
        assert ok is (new_f <= prev_f and new_p >= prev_p)

    # 3. 3-wave cross-wave file churn breaker & 24h cap
    for wave in (1, 2, 3):
        cns_autopilot_kernel.record_wave_history_event(
            repo,
            epic_id="EPIC_001_CH9",
            card_id="S1-CHURN",
            card_uid="EPIC_001_CH9/S1-CHURN",
            wave=wave,
            kind="self_heal_retry",
            outcome="retry",
            files=["src/app.py"],
        )
    ev = cns_autopilot_kernel.evaluate_self_heal_candidate(
        repo,
        epic_id="EPIC_001_CH9",
        card_id="S1-CHURN",
        card_uid="EPIC_001_CH9/S1-CHURN",
        retries_used=1,
        max_retries=5,
        max_epic_retries_24h=10,
        failure_text="AssertionError line 7",
        prior_signatures=[],
        diff_text="diff --git a/src/app.py b/src/app.py\n+x = 2\n",
        files_changed=1,
        total_loc=1,
    )
    assert ev["allow"] is False
    assert ev["three_wave_churn"] is True
    assert ev["gate_decision"] == "deny_oscillation_repeat_signature"


# ---------------------------------------------------------------------------
# 4. Causal Rollback Fuzz (Diamond, Human-Commit Guard, Merged Main, Crash Resume)
# ---------------------------------------------------------------------------


def test_chaos_fuzz_causal_rollback_guards_and_crash_resume(tmp_path: Path) -> None:
    rng = random.Random(1904)
    repo, ep_dir = _init_git_repo(tmp_path, "rollback_fuzz")
    ep = epic_mod.load_epic(ep_dir)

    _write_card(ep_dir, "S1-HUM", owns_paths=["src/hum.py"], extra_meta={"depends_on_decision": ["DEC-RB1"]})
    _write_card(ep_dir, "S1-DIA", owns_paths=["src/dia.py"], extra_meta={"depends_on_decision": ["DEC-RB1", "DEC-KEEP"]})
    _write_card(ep_dir, "S1-MRG", owns_paths=["src/mrg.py"], extra_meta={"depends_on_decision": ["DEC-RB1"]})

    for dec_id, blocked in (("DEC-RB1", ["S1-HUM", "S1-DIA", "S1-MRG"]), ("DEC-KEEP", ["S1-DIA"])):
        cns_mandates.register_decision(repo, dec_id, title=dec_id, blocked_cards=blocked)
        cns_mandates.resolve_decision(repo, dec_id, resolution="Approved", actor="human", actor_type="human")

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "seed rollback cards")

    # Human commit in worktree of S1-HUM
    epic_mod.claim_card(ep, "S1-HUM", agent="worker-1", worktree="auto")
    hum_card = epic_mod.parse_card(cns_config.resolve_epic_meta_dir(ep_dir) / "work" / "S1-HUM.md")
    wt_dir = Path(str(hum_card.opt("worktree")))
    (wt_dir / "manual_fix.txt").write_text("do not delete\n", encoding="utf-8")
    _git(wt_dir, "add", "manual_fix.txt")
    _git(wt_dir, "commit", "-m", "Human commit in worktree")

    # Already-merged commit on main for S1-MRG
    cns_rewind.stamp_pre_claim_ref(repo, ep.name, "S1-MRG", 1, worktree_path=repo)
    (repo / "src" / "mrg.py").write_text("MERGED = True\n", encoding="utf-8")
    _git(repo, "add", "src/mrg.py")
    _git(repo, "commit", "-m", "S1-MRG merged directly on main")
    main_sha_before = _git(repo, "rev-parse", "main").stdout.strip()

    preview = epic_mod.execute_decision_rollback(repo, "DEC-RB1", dry_run=True, kept_decisions=("DEC-KEEP",))
    assert preview["classifications"]["S1-HUM"] == "CONFLICT_HUMAN_WORK"
    assert preview["classifications"]["S1-DIA"] == "CONFLICT_HUMAN_WORK"
    assert preview["classifications"]["S1-MRG"] == "REVERSIBLE_WITH_REVERT_COMMIT"

    # Tampered confirm_sha must fail closed
    with pytest.raises(epic_mod.CnsError):
        epic_mod.execute_decision_rollback(
            repo,
            "DEC-RB1",
            confirm_sha="f" * 64,
            kept_decisions=("DEC-KEEP",),
        )

    res = epic_mod.execute_decision_rollback(
        repo,
        "DEC-RB1",
        reason="Chaos rollback",
        confirm_sha=preview["preview_sha256"],
        kept_decisions=("DEC-KEEP",),
    )
    assert res["saga_status"] == "COMPLETE"
    assert "S1-HUM" in res["human_commit_conflicts_blocked"]
    assert (wt_dir / "manual_fix.txt").is_file()
    assert "S1-DIA" in res["diamond_conflicts_parked"]
    assert epic_mod.parse_card(cns_config.resolve_epic_meta_dir(ep_dir) / "work" / "S1-DIA.md").meta.get("hold") is True
    assert _git(repo, "rev-parse", "main").stdout.strip() == main_sha_before
    assert "eos/rollback/DEC-RB1" in res["compensating_revert_branches"]
    assert res["compensating_revert_cards"]

    # Seeded partial crash --resume idempotency across randomized step prefixes
    sagas_dir = repo / ".eos-local" / "rollback_sagas"
    base_saga = json.loads(Path(res["saga_path"]).read_text(encoding="utf-8"))
    for trial_prefix in ([1], [1, 2], [1, 2, 3, 4]):
        sid = f"RB-FUZZ-{len(trial_prefix)}-{rng.randint(100, 999)}"
        crash_doc = copy.deepcopy(base_saga)
        crash_doc["saga_id"] = sid
        crash_doc["status"] = "IN_PROGRESS"
        crash_doc["completed_steps"] = list(trial_prefix)
        crash_path = sagas_dir / f"{sid}.json"
        crash_path.write_text(json.dumps(crash_doc, indent=2) + "\n", encoding="utf-8")
        os.chmod(crash_path, 0o600)
        resumed = epic_mod.execute_decision_rollback(repo, "DEC-RB1", resume=True, saga_id=sid)
        assert resumed["saga_status"] == "COMPLETE"
        assert resumed["completed_steps"] == [1, 2, 3, 4, 5, 6]


# ---------------------------------------------------------------------------
# 5. 5,000-Node GraphRAG Weighted PPR, Pre-Redirection Privacy & Rollback Salience
# ---------------------------------------------------------------------------


def test_chaos_fuzz_5000_node_graphrag_ppr_privacy_and_salience(tmp_path: Path) -> None:
    rng = random.Random(1905)
    repo = tmp_path / "graphrag_5k"
    ep_pub = repo / "specs" / "EPIC_500_PUB"
    work_pub = ep_pub / "_eos" / "work"
    work_pub.mkdir(parents=True, exist_ok=True)
    (ep_pub / "_eos" / "EPIC.md").write_text("---\nid: EPIC_500_PUB\nstatus: active\n---\n\n# Public\n", encoding="utf-8")

    # 4,995 scale nodes sharing tests/ prefix + 5 targeted privacy/salience/PPR nodes = 5,000 nodes
    for idx in range(4995):
        cid = f"S2-{idx + 1:04d}"
        dep_line = f"depends_on:\n  - S2-{idx:04d}\n" if idx > 0 and idx % 7 == 0 else "depends_on: []\n"
        txt = "obsidian_ppr_needle" if idx == 42 else f"component payload {idx}"
        (work_pub / f"{cid}.md").write_text(
            f"---\nid: {cid}\ntitle: \"Scale {idx}\"\nstage: S2\nstatus: todo\n"
            f"{dep_line}owns_paths:\n  - tests/mod_{idx:04d}.py\nupdated: \"2026-12-09\"\n---\n\n{txt}\n",
            encoding="utf-8",
        )

    # Privacy-redirection chain: Public A <- Private B <- Public C
    _write_card(ep_pub, "S9-01", title="Public A", body_extra="quantum_redirect_token legacy", status="superseded", owns_paths=[])
    _write_card(
        ep_pub,
        "S9-02",
        title="Private Bridge B",
        body_extra="TOP_SECRET_MARKER_B",
        extra_meta={"visibility": "private", "supersedes": ["S9-01"], "governs": ["S9-01"]},
        owns_paths=[],
    )
    _write_card(
        ep_pub,
        "S9-03",
        title="Public Terminal C",
        body_extra="clean public terminal",
        extra_meta={"supersedes": ["S9-02"]},
        owns_paths=[],
    )
    # Tombstoned vs winning salience cards
    _write_card(ep_pub, "S9-04", title="Win Card", body_extra="salience_fuzz_probe", status="done", owns_paths=[])
    _write_card(ep_pub, "S9-05", title="Rolled Back Card", body_extra="salience_fuzz_probe", status="blocked", owns_paths=[])

    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    (local_dir / "results_ledger.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"seq": 1, "outcome": "win", "card_uid": "EPIC_500_PUB/S9-04"}),
                json.dumps({"seq": 2, "outcome": "win", "card_uid": "EPIC_500_PUB/S9-05", "status": "tombstoned_by_rollback"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    t0 = time.monotonic()
    summary = cns_recall.build_or_refresh_recall_index(repo)
    assert summary["total_docs"] == 5000
    assert summary["edge_count"] < 40000

    for gw in rng.sample([0.0, 0.25, 0.5, 0.75], 4):
        res = cns_recall.query_recall(repo, "obsidian_ppr_needle", refresh=False, graph_weight=gw, exclude_private=True)
        assert any(a["card_id"] == "S2-0043" for a in res["anchors"])
    ppr_budget_s = 30.0 if os.environ.get("CI") else 15.0
    assert time.monotonic() - t0 < ppr_budget_s

    # Pre-redirection is_private=0 blocks traversal through S9-02
    pub_redir = cns_recall.query_recall(repo, "quantum_redirect_token", refresh=False, exclude_private=True, graph_weight=0.5)
    pub_blob = json.dumps(pub_redir)
    assert "S9-02" not in pub_blob
    assert "TOP_SECRET_MARKER_B" not in pub_blob
    assert "S9-03" not in pub_blob

    # Salience demotes tombstoned_by_rollback below win
    sal = cns_recall.query_recall(repo, "salience_fuzz_probe", refresh=False, exclude_private=True, no_decay=True)
    sal_ids = [a["card_id"] for a in sal["anchors"]]
    assert sal_ids.index("S9-04") < sal_ids.index("S9-05")
    s905 = next(a for a in sal["anchors"] if a["card_id"] == "S9-05")
    assert s905["tombstoned_by_rollback"] is True


# ---------------------------------------------------------------------------
# 6. Hostile Predicate AST, TOCTOU Hash Tampering & Cross-Repo Symlink/Cycle Fuzz
# ---------------------------------------------------------------------------


def test_chaos_fuzz_hostile_predicate_ast_and_toctou_tampering(tmp_path: Path) -> None:
    rng = random.Random(1906)
    repo, ep_dir = _init_git_repo(tmp_path, "ast_toctou_fuzz")

    # 1. Hostile predicate AST fuzz: deep nesting (>4), excess clauses (>16), bad ops/fields, exec keys, NaN
    deep_node: dict[str, Any] = {"field": "card_id", "op": "eq", "value": "S1-01"}
    for _ in range(5):
        deep_node = {"all": [deep_node]}

    too_many_clauses = {
        "any": [{"field": "card_id", "op": "eq", "value": f"S1-{i:02d}"} for i in range(cns_mandates.MAX_RULE_CLAUSES + 3)]
    }
    bad_op_node = {"field": "card_id", "op": "regex", "value": ".*"}
    bad_field_node = {"field": "__globals__", "op": "eq", "value": "x"}
    exec_key_node = {"field": "card_id", "op": "eq", "value": "S1-01", "eval": "__import__('os').system('id')"}
    nan_node = {"field": "diff_loc", "op": "gt", "value": float("nan")}
    both_all_any = {"all": [{"field": "card_id", "op": "eq", "value": "S1-01"}], "any": [{"field": "stage", "op": "eq", "value": "S1"}]}

    hostile_asts = [
        (deep_node, False),
        (too_many_clauses, True),
        (bad_op_node, False),
        (bad_field_node, False),
        (exec_key_node, True),
        (nan_node, False),
        (both_all_any, True),
    ]
    for idx, (node, runtime_only_allows) in enumerate(hostile_asts):
        pol = {
            "version": 1,
            "self_improvement_tier": "L1",
            "rules": [{"id": f"hostile-{idx}", "verdict": "allow", "when": node}],
        }
        lint_res = cns_mandates.lint_policy(pol, repo_root=repo)
        assert lint_res["ok"] is False, f"Hostile AST #{idx} unexpectedly passed lint_policy!"
        if not runtime_only_allows:
            assert cns_mandates.evaluate_predicate(node, {"card_id": "S1-01", "diff_loc": 10}) is False

    # 2. TOCTOU hash tampering fuzz across activate_policy, decide_policy_proposal, send_intake_reply
    good_pol = {"version": 1, "self_improvement_tier": "L2", "rules": []}
    with pytest.raises(cns_mandates.MandateConflictError):
        cns_mandates.activate_policy(
            repo,
            good_pol,
            actor="human",
            expected_sha256="0" * 64,
            toctou_signed=True,
        )
    act = cns_mandates.activate_policy(repo, good_pol, actor="human", toctou_signed=True)
    assert act["ok"] is True

    prop_res = cns_mandates.propose_amendment(
        repo,
        title="Narrow L2",
        target_layer="L2",
        patch_payload={"verdict": "require_cosign", "scope": {"stage": "S2"}},
        rationale="Safety",
        proposer="coordinator",
        actor_tier="L2",
    )
    pid = prop_res["proposal"]["id"]
    bad_sha = "".join(rng.choices("0123456789abcdef", k=64))
    with pytest.raises(cns_mandates.MandateConflictError):
        cns_mandates.decide_policy_proposal(repo, pid, action="approve_ttl", actor="human", expected_sha256=bad_sha)

    # Intake reply draft TOCTOU tampering
    inb = cns_intake.create_intake_drop(
        repo,
        title="Public issue",
        body="Help needed",
        source_channel="github_community",
        source_ref="https://github.com/octo/demo/issues/99",
    )
    draft = cns_intake.draft_intake_reply(repo, inb["card_id"], summary="See docs", use_recall=False)
    with pytest.raises(cns_intake.IntakeQuarantineError) as exc_inb:
        cns_intake.send_intake_reply(
            repo,
            draft["draft_id"],
            toctou_hash="a" * 64,
            human_approved=True,
            actor="human",
            dry_run=True,
        )
    assert exc_inb.value.decision == "deny_toctou_hash_mismatch"


def test_chaos_fuzz_cross_repo_symlinks_cycles_and_traversal(tmp_path: Path) -> None:
    rng = random.Random(1908)
    repo_a, ep_a = _init_git_repo(tmp_path, "cr_a", epic_id="EPIC_001_CRA")
    repo_b, ep_b = _init_git_repo(tmp_path, "cr_b", epic_id="EPIC_002_CRB")
    repo_c, ep_c = _init_git_repo(tmp_path, "cr_c", epic_id="EPIC_003_CRC")

    cns_home = Path(os.environ["CNS_GLOBAL_HOME"])
    cns_home.mkdir(parents=True, exist_ok=True)
    os.chmod(cns_home, 0o700)

    # 1. Fuzz traversal / whitespace / URL injections in cross-repo refs
    bad_refs = [
        "../evil:EPIC_001_CRA/S1-01",
        "repo-b:../secret/S1-01",
        "https://evil.example/repo:EPIC_001/S1-01",
        "repo-b:EPIC_002_CRB/S1-01\ninjected",
        "repo-b:EPIC_002_CRB/S1 01",
    ]
    rng.shuffle(bad_refs)
    for bad in bad_refs:
        with pytest.raises(cns_cross_repo.CrossRepoError):
            cns_cross_repo.parse_cross_repo_ref(bad)

    # 2. Symlinked registry file + symlinked target repo refused
    outside_reg = tmp_path / "outside_repos.json"
    outside_reg.write_text(json.dumps({"repos": {"repo-b": str(repo_b)}}), encoding="utf-8")
    reg_path = cns_home / "repos.json"
    reg_path.symlink_to(outside_reg)
    sym_res = cns_cross_repo.load_user_repo_registry()
    assert sym_res["ok"] is False
    assert sym_res["repos"] == {}
    reg_path.unlink()

    sym_repo_b = tmp_path / "sym_repo_b"
    sym_repo_b.symlink_to(repo_b)
    reg_path.write_text(
        json.dumps({"repos": {"repo-a": str(repo_a), "repo-b": str(sym_repo_b), "repo-c": str(repo_c)}}),
        encoding="utf-8",
    )
    os.chmod(reg_path, 0o600)
    reg_loaded = cns_cross_repo.load_user_repo_registry()
    assert "repo-b" not in reg_loaded["repos"]
    assert "repo-b" in reg_loaded["rejected"]

    # 3. 3-hop cross-repo cycle detection across clean repos
    reg_path.write_text(
        json.dumps({"repos": {"repo-a": str(repo_a), "repo-b": str(repo_b), "repo-c": str(repo_c)}}),
        encoding="utf-8",
    )
    _write_card(ep_a, "S1-01", extra_meta={"depends_on_repo": ["repo-b:EPIC_002_CRB/S1-01"]})
    _write_card(ep_b, "S1-01", extra_meta={"depends_on_repo": ["repo-c:EPIC_003_CRC/S1-01"]})
    _write_card(ep_c, "S1-01", extra_meta={"depends_on_repo": ["repo-a:EPIC_001_CRA/S1-01"]})
    cyc = cns_cross_repo.detect_cross_repo_cycles("repo-a", repo_a)
    assert cyc["has_cycles"] is True
    assert cyc["cycles"]


# ---------------------------------------------------------------------------
# 7. Positive + Negative Unit Tests for All 8 check_v190_* AST Ratchets + Locks
# ---------------------------------------------------------------------------


def test_v190_all_8_ast_ratchets_positive_and_negative(tmp_path: Path) -> None:
    # Positive: live repo passes all 8 check_v190_* ratchets, lock ordering, and never-tracked checks
    ast_cache: dict[Path, Any] = {}
    live_errs: list[str] = []
    ratchets = (
        check_cns_invariants.check_v190_network_isolation,
        check_cns_invariants.check_v190_no_autopilot_git_push,
        check_cns_invariants.check_v190_framework_no_module_imports,
        check_cns_invariants.check_v190_constitution_and_layer1_immutability,
        check_cns_invariants.check_v190_mcp_human_only_escape_walls,
        check_cns_invariants.check_v190_public_export_private_scrub,
        check_cns_invariants.check_v190_predicate_ast_no_eval_regex,
        check_cns_invariants.check_v190_dashboard_zero_tax_and_post_guards,
    )
    for fn in ratchets:
        fn(live_errs, repo_root=ROOT, ast_cache=ast_cache)
    check_cns_invariants.check_lock_ordering(live_errs, repo_root=ROOT, ast_cache=ast_cache)
    check_cns_invariants.check_v190_never_tracked_and_gitignore(live_errs, repo_root=ROOT)
    assert live_errs == [], live_errs

    # Negative: synthetic violations caught by every single ratchet
    bad_root = _write_tree(
        tmp_path / "bad_v190",
        {
            ".gitignore": "__pycache__/\n",
            "framework/cns_mandates.py": (
                "import subprocess\n"
                "import re\n"
                "import socket\n"
                "CONSTITUTIONAL_IMMUTABLE_PATHS = ('only_one',)\n"
                "ALLOWED_PREDICATE_OPERATORS = ('eq',)\n"
                "def _validate_predicate_ast(n): return eval('1')\n"
                "def evaluate_predicate(n, c): return bool(re.compile('.*').match('x'))\n"
                "def nested_bad():\n"
                "    with mandate_lock(r):\n"
                "        with epic_lock(ep):\n"
                "            pass\n"
            ),
            "framework/cns_skills.py": "LAYER1_IMMUTABLE_PATH_PATTERNS = ('only_one',)\n",
            "framework/cns_trust.py": (
                "PRESERVED_UNHASHED_EOS_FILES = frozenset({'CNS_MANIFEST.json'})\n"
                "CORE_REQUIRED_EOS_FILES = ('epic.py',)\n"
            ),
            "framework/cns_cross_repo.py": "import modules.autopilot.autopilot\n",
            "modules/autopilot/autopilot.py": (
                "import urllib.request\n"
                "import subprocess\n"
                "def bad_push(): subprocess.run(['git', 'push', 'origin', 'main'])\n"
            ),
            "framework/cns_mcp.py": (
                "VALID_MCP_PROFILES = ('readonly', 'full')\n"
                "HUMAN_ONLY_ESCAPE_TOOLS = frozenset({'cns_trust_approve'})\n"
                "def evaluate_mcp_tool_gate(p, t): return 'allow'\n"
                "def _handle_tools_call(self, params): return {}\n"
            ),
            "framework/cns_site.py": (
                "_FORBIDDEN_PUBLIC_KEYS = frozenset({'repo_root'})\n"
                "def render_site_html(): return {}\n"
                "def _handle_post(self):\n"
                "    if not self._check_host():\n"
                "        return\n"
                "    if route_path == '/api/governance/setup':\n"
                "        return\n"
            ),
        },
    )

    e1: list[str] = []
    check_cns_invariants.check_v190_network_isolation(e1, repo_root=bad_root)
    assert len(e1) >= 2

    e2: list[str] = []
    check_cns_invariants.check_v190_no_autopilot_git_push(e2, repo_root=bad_root)
    assert e2

    e3: list[str] = []
    check_cns_invariants.check_v190_framework_no_module_imports(e3, repo_root=bad_root)
    assert e3

    e4: list[str] = []
    check_cns_invariants.check_v190_constitution_and_layer1_immutability(e4, repo_root=bad_root)
    assert len(e4) >= 4

    e5: list[str] = []
    check_cns_invariants.check_v190_mcp_human_only_escape_walls(e5, repo_root=bad_root)
    assert len(e5) >= 4

    e6: list[str] = []
    check_cns_invariants.check_v190_public_export_private_scrub(e6, repo_root=bad_root)
    assert e6

    e7: list[str] = []
    check_cns_invariants.check_v190_predicate_ast_no_eval_regex(e7, repo_root=bad_root)
    assert len(e7) >= 3

    e8: list[str] = []
    check_cns_invariants.check_v190_dashboard_zero_tax_and_post_guards(e8, repo_root=bad_root)
    assert len(e8) >= 3

    e_lock: list[str] = []
    check_cns_invariants.check_lock_ordering(e_lock, repo_root=bad_root)
    assert any("mandate_lock -> epic_lock" in e for e in e_lock)

    e_track: list[str] = []
    check_cns_invariants.check_v190_never_tracked_and_gitignore(
        e_track,
        repo_root=bad_root,
        tracked_files=[
            ".eos-local/flight_recorder.jsonl",
            ".eos-local/private/policies/hr.yaml",
            "policy_snapshots/epoch_1.yaml",
            "rollback_sagas/RB-1.json",
        ],
    )
    assert len(e_track) == 6  # 4 tracked files/dirs + 2 missing (.cns-local/, .eos-local/) in .gitignore
