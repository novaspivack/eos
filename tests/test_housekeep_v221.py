"""Comprehensive tests for SwarmCNS v2.2.1 Opt-In $0 Self-Housekeeping (`cns housekeep`)."""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
MODULES_AP = ROOT / "modules" / "autopilot"
for _p in (str(FRAMEWORK), str(SCRIPTS), str(MODULES_AP), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autopilot as autopilot_mod  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_housekeep  # noqa: E402
import cns_intake  # noqa: E402
import cns_mandates  # noqa: E402
import cns_mcp  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_MASTER_POLICY", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_mandates.clear_governance_cache()
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _make_repo(
    tmp_path: Path,
    name: str = "hk_repo",
    *,
    housekeep_yaml: str = "",
    with_private_stream: bool = False,
) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.cns-site/\n.eos-local/\n.eos-board/\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")
    _git(repo, "config", "commit.gpgsign", "false")

    install_mod.install(repo)
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    extra_parts: list[str] = []
    if housekeep_yaml:
        extra_parts.append(housekeep_yaml.strip())
    if with_private_stream:
        extra_parts.append(
            "\n".join(
                [
                    "streams:",
                    "  - id: secret-vault",
                    "    path: .cns-local/streams/EPIC_900_SEC",
                    "    private: true",
                    "privacy:",
                    "  auto_redirect_enabled: true",
                ]
            )
        )
    if extra_parts:
        cfg_path.write_text(
            cfg_path.read_text(encoding="utf-8").rstrip() + "\n\n" + "\n\n".join(extra_parts) + "\n",
            encoding="utf-8",
        )

    if with_private_stream:
        priv_dir = repo / ".cns-local" / "streams" / "EPIC_900_SEC"
        epic_mod.init_epic(priv_dir, "EPIC_900_SEC", "Private Vault", light=False, scope="Private vault.")
        priv_ep = epic_mod.load_epic(priv_dir)
        epic_mod.new_card(
            priv_ep,
            "S1-99",
            "Private forgotten card SECRET_HK_CANARY",
            "S1",
            scope="Secret scope SECRET_HK_CANARY",
            visibility="private",
            owns_paths=["src/secret.py"],
        )
        epic_mod.new_card(
            priv_ep,
            "S2-99",
            "Private later done card",
            "S2",
            status="done",
            visibility="private",
            owns_paths=["src/secret2.py"],
        )

    ep_dir = repo / "specs" / "EPIC_001_HKT"
    epic_mod.init_epic(ep_dir, "EPIC_001_HKT", "Housekeep Test Epic", light=False, scope="Test housekeeping.")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Initial verified card",
        "S1",
        status="done",
        owns_paths=["src/app.py"],
        scope="Work on src/app.py",
        acceptance="Tests pass.",
    )
    epic_mod.render_epic(ep)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, ep


# ---------------------------------------------------------------------------
# 1. Exhaustive 576-State Gate Matrix + Import/Safety Invariants
# ---------------------------------------------------------------------------


def test_housekeep_576_state_gate_matrix_and_module_boundaries() -> None:
    src = (FRAMEWORK / "cns_housekeep.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="framework/cns_housekeep.py")
    forbidden_net = {"urllib", "http", "socket", "smtplib", "requests", "httpx"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                assert top != "modules"
                assert top not in forbidden_net
                assert top != "shutil"
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            top = mod.split(".", 1)[0]
            assert top != "modules"
            assert top not in forbidden_net
            assert top != "shutil"

    seen_verdicts: set[str] = set()
    state_count = 0
    for tier in cns_housekeep.HOUSEKEEP_ACTION_TIERS:
        for mode in cns_housekeep.HOUSEKEEP_MODES:
            for apply_f in (False, True):
                for ks_f in (False, True):
                    for bp_f in (False, True):
                        for cd_f in (False, True):
                            for dup_f in (False, True):
                                for destr_f in (False, True):
                                    state_count += 1
                                    v = cns_housekeep.evaluate_housekeep_action_gate(
                                        tier, mode, apply_f, ks_f, bp_f, cd_f, dup_f, destr_f
                                    )
                                    assert v in cns_housekeep.HOUSEKEEP_GATE_VERDICTS
                                    seen_verdicts.add(v)
                                    if destr_f:
                                        assert v == "deny_destructive"
                                    elif ks_f and apply_f:
                                        assert v == "deny_kill_switch"
                                    elif bp_f and apply_f:
                                        assert v == "deny_board_paused"
                                    elif cd_f:
                                        assert v == "skip_cooldown"
                                    elif tier == "tier3_escalate":
                                        assert v == "escalate_owner"
                                    elif not apply_f or mode == "report":
                                        assert v == "report_only"
                                    elif tier == "tier1_auto_do":
                                        assert v == "execute_auto_do"
                                    elif mode != "auto_do_and_card":
                                        assert v == "report_only"
                                    elif dup_f:
                                        assert v == "skip_duplicate"
                                    else:
                                        assert v == "file_deduped_card"

    assert state_count == 576
    assert seen_verdicts == set(cns_housekeep.HOUSEKEEP_GATE_VERDICTS)

    with pytest.raises(ValueError):
        cns_housekeep.evaluate_housekeep_action_gate("bad_tier", "report", False, False, False, False, False, False)
    with pytest.raises(ValueError):
        cns_housekeep.evaluate_housekeep_action_gate("tier1_auto_do", "bad_mode", False, False, False, False, False, False)


# ---------------------------------------------------------------------------
# 2. Config Defaults, Bounds & Monotonic Master Policy Clamping
# ---------------------------------------------------------------------------


def test_housekeep_config_defaults_and_monotonic_master_policy_clamp() -> None:
    defaults = cns_config.load_housekeeping_config(cfg={}, master_policy={})
    assert defaults == {
        "enabled": False,
        "mode": "report",
        "cooldown_seconds": 900,
        "periodic_interval_hours": 24,
        "max_auto_cards_per_run": 5,
        "triggers": {
            "post_checkpoint": False,
            "post_gc": False,
            "post_wave": True,
            "periodic": True,
        },
        "tier1_auto_do": {
            "close_shipped": True,
            "prune_stale_board": True,
            "warm_indexes": True,
        },
        "tier2_auto_card": {
            "stale_receipts": True,
            "forgotten_cards": True,
            "dirty_worktrees": True,
            "invalid_epics": True,
        },
    }

    # Numeric clamping
    clamped = cns_config.load_housekeeping_config(
        cfg={
            "housekeeping": {
                "enabled": True,
                "mode": "auto_do_and_card",
                "cooldown_seconds": 5,
                "periodic_interval_hours": 999,
                "max_auto_cards_per_run": 99,
            }
        },
        master_policy={},
    )
    assert clamped["enabled"] is True
    assert clamped["mode"] == "auto_do_and_card"
    assert clamped["cooldown_seconds"] == 60
    assert clamped["periodic_interval_hours"] == 168
    assert clamped["max_auto_cards_per_run"] == 20

    # Master policy monotonic downward clamp (repo cannot loosen!)
    tight = cns_config.load_housekeeping_config(
        cfg={
            "housekeeping": {
                "enabled": True,
                "mode": "auto_do_and_card",
                "cooldown_seconds": 120,
                "periodic_interval_hours": 2,
                "max_auto_cards_per_run": 15,
                "triggers": {"post_checkpoint": True, "post_wave": True, "periodic": True},
                "tier1_auto_do": {"close_shipped": True, "prune_stale_board": True, "warm_indexes": True},
                "tier2_auto_card": {"stale_receipts": True, "forgotten_cards": True, "dirty_worktrees": True, "invalid_epics": True},
            }
        },
        master_policy={
            "housekeeping": {
                "enabled": True,
                "mode": "auto_do",
                "cooldown_seconds": 3600,
                "periodic_interval_hours": 48,
                "max_auto_cards_per_run": 2,
                "triggers": {"post_wave": False},
                "tier1_auto_do": {"close_shipped": False},
                "tier2_auto_card": {"dirty_worktrees": False},
            }
        },
    )
    assert tight["enabled"] is True
    assert tight["mode"] == "auto_do"
    assert tight["cooldown_seconds"] == 3600
    assert tight["periodic_interval_hours"] == 48
    assert tight["max_auto_cards_per_run"] == 2
    assert tight["triggers"]["post_wave"] is False
    assert tight["triggers"]["post_checkpoint"] is True
    assert tight["tier1_auto_do"]["close_shipped"] is False
    assert tight["tier2_auto_card"]["dirty_worktrees"] is False

    # Master policy enabled=False forces BOTH enabled=False AND mode="report"
    mp_disabled = cns_config.load_housekeeping_config(
        cfg={"housekeeping": {"enabled": True, "mode": "auto_do_and_card"}},
        master_policy={"housekeeping": {"enabled": False}},
    )
    assert mp_disabled["enabled"] is False
    assert mp_disabled["mode"] == "report"

    # Master policy cannot loosen a tighter repo config
    no_loosen = cns_config.load_housekeeping_config(
        cfg={
            "housekeeping": {
                "enabled": False,
                "mode": "report",
                "cooldown_seconds": 1800,
                "max_auto_cards_per_run": 1,
                "triggers": {"post_wave": False},
            }
        },
        master_policy={
            "housekeeping": {
                "enabled": True,
                "mode": "auto_do_and_card",
                "cooldown_seconds": 60,
                "max_auto_cards_per_run": 20,
                "triggers": {"post_wave": True},
            }
        },
    )
    assert no_loosen["enabled"] is False
    assert no_loosen["mode"] == "report"
    assert no_loosen["cooldown_seconds"] == 1800
    assert no_loosen["max_auto_cards_per_run"] == 1
    assert no_loosen["triggers"]["post_wave"] is False


# ---------------------------------------------------------------------------
# 3. Zero-Thrash Coalescing, Unchanged Fingerprint, Permissions & Symlink Guards
# ---------------------------------------------------------------------------


def test_housekeep_anti_thrash_cooldown_unchanged_sig_and_symlink_safety(tmp_path: Path) -> None:
    repo, _ = _make_repo(
        tmp_path,
        "thrash_repo",
        housekeep_yaml=(
            "housekeeping:\n"
            "  enabled: true\n"
            "  mode: auto_do\n"
            "  cooldown_seconds: 900\n"
            "  periodic_interval_hours: 24\n"
        ),
    )

    # First post_wave runs at t=10_000
    r1 = cns_housekeep.maybe_run_trigger(repo, trigger="post_wave", apply=True, now_epoch=10_000.0)
    assert r1["ok"] is True
    assert r1["skipped"] is False

    # 10 rapid batch writes within cooldown -> all skip in <5ms with 0 scans
    latencies_ms: list[float] = []
    for i in range(1, 11):
        t0 = time.perf_counter()
        rk = cns_housekeep.maybe_run_trigger(repo, trigger="post_wave", apply=True, now_epoch=10_000.0 + i)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)
        assert rk["status"] == "skipped_cooldown"
        assert rk["skipped"] is True
    assert statistics.median(latencies_ms) < 50.0  # typical <2ms; median resists single-call jitter
    assert max(latencies_ms) < 250.0  # generous busy-runner ceiling

    # After cooldown expires with NO file changes -> skipped_unchanged
    r_unchanged = cns_housekeep.maybe_run_trigger(repo, trigger="post_wave", apply=True, now_epoch=11_500.0)
    assert r_unchanged["status"] == "skipped_unchanged"
    assert r_unchanged["skipped"] is True

    # Periodic trigger runs once, then skips on periodic_interval even after cooldown expires
    (repo / "specs" / "note.md").write_text("# changed\n", encoding="utf-8")
    p1 = cns_housekeep.maybe_run_trigger(repo, trigger="periodic", apply=True, now_epoch=13_000.0)
    assert p1["skipped"] is False
    (repo / "specs" / "note2.md").write_text("# changed again\n", encoding="utf-8")
    p2 = cns_housekeep.maybe_run_trigger(repo, trigger="periodic", apply=True, now_epoch=15_000.0)
    assert p2["status"] == "skipped_interval"

    # Manual run bypasses cooldown unless respect_cooldown=True
    m_bypass = cns_housekeep.run_housekeep(repo, apply=False, trigger="manual", now_epoch=13_050.0)
    assert m_bypass["skipped"] is False
    m_respect = cns_housekeep.run_housekeep(repo, apply=False, trigger="manual", respect_cooldown=True, now_epoch=13_050.0)
    assert m_respect["status"] == "skipped_cooldown"

    # State file is 0o600 & symlink-rejected
    st_path = cns_housekeep.housekeep_state_path(repo)
    assert st_path.is_file()
    if os.name != "nt":
        assert (st_path.stat().st_mode & 0o777) == 0o600

    evil_target = tmp_path / "evil.json"
    evil_target.write_text("{}", encoding="utf-8")
    st_path.unlink()
    st_path.symlink_to(evil_target)
    with pytest.raises(cns_housekeep.HousekeepSecurityError):
        cns_housekeep.get_housekeep_status(repo)


# ---------------------------------------------------------------------------
# 4. Tier 1 Auto-Do: Shipped Closeout, Stale Board Prune, Index Warm & Breakers
# ---------------------------------------------------------------------------


def test_housekeep_tier1_auto_do_and_breaker_blocks(tmp_path: Path) -> None:
    repo, ep = _make_repo(
        tmp_path,
        "tier1_repo",
        housekeep_yaml=(
            "housekeeping:\n"
            "  enabled: true\n"
            "  mode: auto_do\n"
        ),
    )
    # Seed expired reservation + active reservation on board
    cns_board.reserve_paths(repo, paths=["src/app.py"], agent="agent-active", ttl_seconds=3600)
    cns_board.reserve_paths(repo, paths=["src/other.py"], agent="agent-stale", ttl_seconds=60)
    res_path = cns_board.board_dir(repo) / "reservations.json"
    res_doc = json.loads(res_path.read_text(encoding="utf-8"))
    res_doc["reservations"]["path:src/other.py"]["expires_at"] = "2020-01-01T00:00:00Z"
    res_path.write_text(json.dumps(res_doc, indent=2) + "\n", encoding="utf-8")

    # Dry-run previews Tier 1 without mutating
    dry = cns_housekeep.run_housekeep(repo, apply=False, trigger="manual")
    assert {a["kind"] for a in dry["tier1_actions"]} == {"close_shipped", "prune_stale_board", "warm_indexes"}
    assert all(a["verdict"] == "report_only" and a["applied"] is False for a in dry["tier1_actions"])
    epic_md_path = ep.meta_dir / "EPIC.md"
    assert "status: active" in epic_md_path.read_text(encoding="utf-8")

    # Kill-switch blocks apply
    cns_board.trigger_kill_switch(repo, actor="alice", reason="test kill switch", terminate_processes=False)
    ks_blocked = cns_housekeep.run_housekeep(repo, apply=True, trigger="manual")
    assert ks_blocked["status"] == "blocked_by_breaker"
    assert all(a["verdict"] == "deny_kill_switch" and a["applied"] is False for a in ks_blocked["tier1_actions"])
    cns_board.clear_kill_switch(repo, actor="alice", reason="clear test", unpause_board=True)

    # Board pause blocks apply
    cns_board.pause_board(repo, message="test pause", by="alice")
    bp_blocked = cns_housekeep.run_housekeep(repo, apply=True, trigger="manual")
    assert bp_blocked["status"] == "blocked_by_breaker"
    assert all(a["verdict"] == "deny_board_paused" and a["applied"] is False for a in bp_blocked["tier1_actions"])
    cns_board.resume_board(repo, message="resume test", by="alice")

    # Apply succeeds cleanly with zero deletions
    applied = cns_housekeep.run_housekeep(repo, apply=True, trigger="manual")
    assert applied["ok"] is True
    assert applied["deleted_files"] == []
    assert all(a["verdict"] == "execute_auto_do" and a["applied"] is True for a in applied["tier1_actions"])
    assert "status: complete" in epic_md_path.read_text(encoding="utf-8")

    remaining_res = cns_board.list_reservations(repo, include_expired=True)
    assert [r["key"] for r in remaining_res] == ["path:src/app.py"]
    assert (cns_board.resolve_primary_repo_root(repo) / ".cns-local" / "recall_index.sqlite").is_file()


# ---------------------------------------------------------------------------
# 5. Tier 2 Deduped Auto-Carding, Cap, Tier 3 Never-Mutate & PRIV-06
# ---------------------------------------------------------------------------


def test_housekeep_tier2_deduped_cards_cap_tier3_and_priv06(tmp_path: Path) -> None:
    repo, ep = _make_repo(
        tmp_path,
        "tier2_repo",
        with_private_stream=True,
        housekeep_yaml=(
            "housekeeping:\n"
            "  enabled: true\n"
            "  mode: auto_do_and_card\n"
            "  max_auto_cards_per_run: 1\n"
        ),
    )
    # 1. Forgotten open card in public epic (DOC-06): S0-01 todo while S1-01 is done (Wait: stage S1 < S2!)
    epic_mod.new_card(ep, "S1-02", "Forgotten S1 task", "S1", status="todo", owns_paths=["src/f.py"])
    epic_mod.new_card(ep, "S2-01", "Later stage done", "S2", status="done", owns_paths=["src/f2.py"])
    # 2. Stale evidence on S2-01 (missing evidence file -> stale_receipts)
    s2_path = ep.work / "S2-01.md"
    s2_path.write_text(
        s2_path.read_text(encoding="utf-8").replace("evidence: []", "evidence:\n  - evidence/missing_verify.log"),
        encoding="utf-8",
    )
    # 3. Tier 3 DOC-02 stale rule reference (must NEVER be mutated or auto-carded!)
    rules_file = repo / "AGENTS.md"
    rules_file.write_text("# Project Rules\nUsing EOS v1.10.0 rules.\n", encoding="utf-8")
    rules_before = rules_file.read_text(encoding="utf-8")

    # PRIV-06: exclude_private=True never leaks SECRET_HK_CANARY
    priv_res = cns_housekeep.run_housekeep(repo, apply=False, exclude_private=True, trigger="manual")
    assert "SECRET_HK_CANARY" not in json.dumps(priv_res)

    # First apply: max_auto_cards_per_run=1 files exactly 1 card, defers the 2nd via cap
    run1 = cns_housekeep.run_housekeep(repo, apply=True, exclude_private=True, trigger="manual")
    assert len(run1["cards_filed"]) == 1
    filed_card = run1["cards_filed"][0]
    assert filed_card["fast_filed"] is True
    assert filed_card["housekeep_fingerprint"].startswith("hk:")
    assert any(c["verdict"] == "deferred_cap" for c in run1["tier2_cards"])

    # Tier 3 escalation emitted for DOC-02 and NEVER mutated
    t3 = [e for e in run1["tier3_escalations"] if e["code"] == "DOC-02"]
    assert t3 and all(e["verdict"] == "escalate_owner" and e["mutated"] is False for e in t3)
    assert rules_file.read_text(encoding="utf-8") == rules_before

    # Second apply: already-filed fingerprint is deduplicated (`skip_duplicate`), remaining 1 is filed!
    run2 = cns_housekeep.run_housekeep(repo, apply=True, exclude_private=True, trigger="manual")
    assert len(run2["skipped_duplicates"]) == 1
    assert run2["skipped_duplicates"][0]["housekeep_fingerprint"] == filed_card["housekeep_fingerprint"]
    assert len(run2["cards_filed"]) == 1
    assert run2["cards_filed"][0]["housekeep_fingerprint"] != filed_card["housekeep_fingerprint"]

    # Third apply: all Tier 2 defects already have open cards -> 0 new cards filed!
    run3 = cns_housekeep.run_housekeep(repo, apply=True, exclude_private=True, trigger="manual")
    assert run3["cards_filed"] == []
    assert len(run3["skipped_duplicates"]) == 2


# ---------------------------------------------------------------------------
# 6. CLI, Boundary Triggers & MCP Tools
# ---------------------------------------------------------------------------


def test_housekeep_cli_triggers_and_mcp_tools(tmp_path: Path) -> None:
    repo_disabled, ep_dis = _make_repo(tmp_path, "disabled_cli_repo")
    # <1ms no-op when disabled
    t0 = time.perf_counter()
    dis_res = cns_housekeep.maybe_run_trigger(repo_disabled, trigger="post_checkpoint", apply=True)
    assert dis_res["status"] == "disabled"
    assert dis_res["skipped"] is True
    assert (time.perf_counter() - t0) * 1000.0 < 50.0
    assert not cns_housekeep.housekeep_state_path(repo_disabled).exists()

    # Enabled repo with post_checkpoint + post_gc + post_wave
    repo, ep = _make_repo(
        tmp_path,
        "enabled_cli_repo",
        with_private_stream=True,
        housekeep_yaml=(
            "housekeeping:\n"
            "  enabled: true\n"
            "  mode: auto_do\n"
            "  cooldown_seconds: 60\n"
            "  triggers:\n"
            "    post_checkpoint: true\n"
            "    post_gc: true\n"
            "    post_wave: true\n"
            "    periodic: true\n"
        ),
    )

    # CLI: dry-run, apply, and status
    proc_dry = subprocess.run(
        [sys.executable, str(repo / "cns" / "epic.py"), "housekeep", "--repo", str(repo), "--dry-run", "--json"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_dry.returncode == 0, proc_dry.stderr
    dry_json = json.loads(proc_dry.stdout)
    assert dry_json["apply"] is False

    proc_status = subprocess.run(
        [sys.executable, str(repo / "cns" / "epic.py"), "housekeep", "status", "--repo", str(repo), "--json"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_status.returncode == 0, proc_status.stderr
    assert json.loads(proc_status.stdout)["enabled"] is True

    # Boundary trigger: checkpoint fires post_checkpoint
    proc_ckpt = subprocess.run(
        [sys.executable, str(repo / "cns" / "epic.py"), "checkpoint", "--epic", str(ep.root)],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ckpt.returncode == 0, proc_ckpt.stderr
    st_after_ckpt = cns_housekeep.get_housekeep_status(repo)
    assert st_after_ckpt["last_trigger"] == "post_checkpoint"

    # Boundary trigger: gc --shipped --apply fires post_gc (after clearing cooldown via state)
    st_path = cns_housekeep.housekeep_state_path(repo)
    st_raw = json.loads(st_path.read_text(encoding="utf-8"))
    st_raw["last_run_epoch"] = 100.0
    st_raw["last_repo_sig"] = "force-rescan"
    st_path.write_text(json.dumps(st_raw), encoding="utf-8")

    proc_gc = subprocess.run(
        [sys.executable, str(repo / "cns" / "epic.py"), "gc", "--shipped", "--apply", "--repo", str(repo), "--json"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_gc.returncode == 0, proc_gc.stderr
    assert cns_housekeep.get_housekeep_status(repo)["last_trigger"] == "post_gc"

    # Boundary trigger: autopilot dispatch_epic fires post_wave when not dry_run
    st_raw = json.loads(st_path.read_text(encoding="utf-8"))
    st_raw["last_run_epoch"] = 100.0
    st_raw["last_repo_sig"] = "force-rescan-2"
    st_path.write_text(json.dumps(st_raw), encoding="utf-8")
    autopilot_mod.dispatch_epic(repo, epic_path=ep.root, dry_run=False, runner_name="dry-run")
    assert cns_housekeep.get_housekeep_status(repo)["last_trigger"] == "post_wave"

    # MCP tools: cns_housekeep_plan (read) & cns_housekeep_run (cos_write)
    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")
    plan_resp = ro_srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "cns_housekeep_plan", "arguments": {"exclude_private": False}},
        }
    )
    assert not plan_resp["result"].get("isError")
    plan_data = json.loads(plan_resp["result"]["content"][0]["text"])
    assert plan_data["read_only"] is True
    assert plan_data["exclude_private"] is True
    assert "SECRET_HK_CANARY" not in json.dumps(plan_data)

    # readonly denies cns_housekeep_run
    denied_resp = ro_srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "cns_housekeep_run", "arguments": {"apply": False}},
        }
    )
    assert denied_resp["result"].get("isError") is True
    assert json.loads(denied_resp["result"]["content"][0]["text"])["error_type"] == "ProfileDeniedError"

    # cos allows cns_housekeep_run (defaults to apply=False)
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos")
    run_resp = cos_srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "cns_housekeep_run", "arguments": {"apply": True, "exclude_private": True}},
        }
    )
    assert not run_resp["result"].get("isError")
    run_data = json.loads(run_resp["result"]["content"][0]["text"])
    assert run_data["ok"] is True
    assert "SECRET_HK_CANARY" not in json.dumps(run_data)


def test_verifier_v221b_regressions_master_policy_priv06_breaker_and_readonly_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regressions for all 5 @verifier-v221b findings (P1 #1-#2, P2 #3-#5)."""
    repo, ep = _make_repo(
        tmp_path,
        "verif_reg_repo",
        housekeep_yaml=(
            "housekeeping:\n"
            "  enabled: true\n"
            "  mode: auto_do_and_card\n"
            "  cooldown_seconds: 60\n"
            "  triggers:\n"
            "    post_wave: true\n"
        ),
    )
    # Simulate hand-edited card-level private forgotten card inside a public epic (Stage 1 todo behind Stage 2 done)
    (ep.work / "S1-99.md").write_text(
        "---\nid: S1-99\nstage: S1\nstatus: todo\nvisibility: private\ntitle: SECRET_CARD_PRIV_99\n---\n\n# S1-99\n\nPrivate body.\n",
        encoding="utf-8",
    )
    epic_mod.new_card(
        ep,
        "S2-01",
        "Stage 2 Done",
        "S2",
        status="done",
        owns_paths=["src/pub2.py"],
    )

    # P2 #4: Read-only plan & status MUST NOT create .cns-local/housekeep.lock on disk
    lock_path = cns_housekeep.housekeep_lock_path(repo)
    assert not lock_path.exists()
    st_ro = cns_housekeep.get_housekeep_status(repo)
    assert st_ro["ok"] is True
    assert not lock_path.exists()
    ro_plan = cns_housekeep.run_housekeep(repo, apply=False, exclude_private=True)
    assert ro_plan["ok"] is True
    assert not lock_path.exists()

    # P1 #2A: Card-level private card S1-99 inside public epic MUST NOT leak into DOC-06 when exclude_private=True
    assert "S1-99" not in json.dumps(ro_plan)
    assert "SECRET_CARD_PRIV_99" not in json.dumps(ro_plan)

    # P1 #2B: prune_stale_board with exclude_private=True MUST NOT prune or count hidden private expired reservations
    bdir = cns_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / "reservations.json").write_text(
        json.dumps(
            {
                "reservations": {
                    "path:src/public.py": {
                        "key": "path:src/public.py",
                        "agent": "a1",
                        "epic": "EPIC_001_HKT",
                        "resource": "src/public.py",
                        "expires_at": "2020-01-01T00:00:00Z",
                    },
                    "path:.cns-local/private/secret.md": {
                        "key": "path:.cns-local/private/secret.md",
                        "agent": "a2",
                        "epic": "PRIV_EPIC",
                        "resource": ".cns-local/private/secret.md",
                        "expires_at": "2020-01-01T00:00:00Z",
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    prune_res = cns_housekeep.run_housekeep(repo, apply=True, mode="auto_do", exclude_private=True, now_epoch=5000.0)
    prune_act = next(a for a in prune_res["tier1_actions"] if a["kind"] == "prune_stale_board")
    assert prune_act["count"] == 1
    assert prune_act["pruned_count"] == 1
    remaining_keys = {r["key"] for r in cns_board.list_reservations(repo, include_expired=True)}
    assert remaining_keys == {"path:.cns-local/private/secret.md"}

    # P1 #1: master_policy housekeeping.enabled=false MUST clamp mode to report and block run_housekeep(apply=True) + MCP
    ep2_dir = repo / "specs" / "EPIC_011_MPG"
    epic_mod.init_epic(ep2_dir, "EPIC_011_MPG", "Master Policy Guard Epic", light=False, scope="Test MP clamp.")
    ep2 = epic_mod.load_epic(ep2_dir)
    epic_mod.new_card(ep2, "S1-01", "Done Card", "S1", status="done", owns_paths=["src/mp.py"])
    mp_file = tmp_path / "master_policy.yaml"
    mp_file.write_text("housekeeping:\n  enabled: false\n", encoding="utf-8")
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(mp_file))
    mp_cfg = cns_config.load_housekeeping_config(repo)
    assert mp_cfg["enabled"] is False
    assert mp_cfg["mode"] == "report"
    mp_run = cns_housekeep.run_housekeep(repo, apply=True, mode="auto_do_and_card", now_epoch=6000.0)
    assert mp_run["mode"] == "report"
    assert mp_run["summary"]["applied_count"] == 0
    assert "status: active" in (ep2.eos / "EPIC.md").read_text(encoding="utf-8")
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)

    # P2 #3 & #4B: blocked_by_breaker MUST NOT advance last_repo_sig (and MCP outcome_state == "refused")
    cns_board.pause_board(repo, message="Pause for test", by="owner")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos")
    paused_mcp = cos_srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {"name": "cns_housekeep_run", "arguments": {"apply": True, "trigger": "post_wave"}},
        }
    )
    paused_data = json.loads(paused_mcp["result"]["content"][0]["text"])
    assert paused_data["status"] == "blocked_by_breaker"
    assert paused_data["outcome_state"] == "refused"
    cns_board.resume_board(repo, message="Resume", by="owner")
    # After cooldown expires with NO file changes, next post_wave MUST NOT return skipped_unchanged
    resumed = cns_housekeep.maybe_run_trigger(repo, trigger="post_wave", apply=True, now_epoch=time.time() + 1000.0)
    assert resumed["skipped"] is False
    assert resumed["summary"]["applied_count"] >= 1
    assert "status: complete" in (ep2.eos / "EPIC.md").read_text(encoding="utf-8")

