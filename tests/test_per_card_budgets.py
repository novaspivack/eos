"""Comprehensive unit, CLI, MCP, orchestrator, and Dashboard tests for Per-Card Budgets."""

from __future__ import annotations

import json
import os
import site
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

_REAL_USER_SITE = site.getusersitepackages()

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_mcp  # noqa: E402
import eos_orchestrator  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams as streams_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    if _REAL_USER_SITE and Path(_REAL_USER_SITE).is_dir():
        cur_pp = os.environ.get("PYTHONPATH", "")
        parts = [p for p in cur_pp.split(os.pathsep) if p]
        if _REAL_USER_SITE not in parts:
            monkeypatch.setenv("PYTHONPATH", os.pathsep.join([_REAL_USER_SITE, *parts]))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path, *, repo_quotas: dict[str, Any] | None = None) -> tuple[Path, Path]:
    repo = tmp_path / "proj"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    if repo_quotas is not None:
        cfg_path = repo / "eos" / "eos_repo_config.yaml"
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        cfg["quotas"] = dict(repo_quotas)
        cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    ep_dir = repo / "specs" / "EPIC_000_EOS"
    return repo, ep_dir


def _set_card_budget(ep_dir: Path, card_id: str, budget: dict[str, Any]) -> Path:
    card_path = ep_dir / "_eos" / "work" / f"{card_id}.md"
    raw = card_path.read_text(encoding="utf-8")
    fm, body, _ = epic_mod.split_front_matter(raw)
    assert fm is not None
    meta = yaml.safe_load(fm)
    meta["budget"] = budget
    dumped = yaml.safe_dump(meta, sort_keys=False)
    card_path.write_text(f"---\n{dumped}---\n{body}", encoding="utf-8")
    return card_path


def _run_epic(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(repo / "eos" / "epic.py"), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
    )


def test_validate_card_budget_schema() -> None:
    assert eos_device.validate_card_budget(None) == []
    assert eos_device.validate_card_budget({}) == []
    assert eos_device.validate_card_budget(
        {"max_tokens": 100000, "max_cost_usd": 2.5, "max_wall_minutes": 45, "on_exceed": "pause_and_escalate"}
    ) == []
    assert eos_device.validate_card_budget({"on_exceed": "warn"}) == []
    assert eos_device.validate_card_budget({"on_exceed": "block"}) == []

    errs_type = eos_device.validate_card_budget("bad")
    assert any("mapping" in e for e in errs_type)

    errs_unknown = eos_device.validate_card_budget({"max_tokens": 100, "bogus": 1})
    assert any("unknown key" in e for e in errs_unknown)

    errs_bad_vals = eos_device.validate_card_budget(
        {"max_tokens": True, "max_cost_usd": -1.0, "max_wall_minutes": 0, "on_exceed": "ignore"}
    )
    assert len(errs_bad_vals) == 4


def test_card_schema_validates_budget_front_matter(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    ep = epic_mod.load_epic(ep_dir)

    _set_card_budget(ep_dir, "S1-01", {"max_tokens": 50000, "max_cost_usd": 1.5, "on_exceed": "pause_and_escalate"})
    card = epic_mod.parse_card(ep_dir / "_eos" / "work" / "S1-01.md")
    assert epic_mod.validate_card_schema(card, repo_root=repo) == []

    _set_card_budget(ep_dir, "S1-01", {"max_tokens": -5, "on_exceed": "nope"})
    bad_card = epic_mod.parse_card(ep_dir / "_eos" / "work" / "S1-01.md")
    errs = epic_mod.validate_card_schema(bad_card, repo_root=repo)
    assert any("budget.max_tokens" in e for e in errs)
    assert any("budget.on_exceed" in e for e in errs)
    assert ep.name == "EPIC_000_EOS"


def test_monotonic_zero_trust_per_card_ceiling(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path)
    # Local joiner cap is stricter than the peer card's budget AND card tries on_exceed: warn
    eos_device.save_local_device_overrides(
        repo,
        {
            "max_tokens_per_card": 10000,
            "max_cost_usd_per_card": 1.0,
            "max_wall_minutes_per_card": 30,
        },
    )
    profile = eos_device.load_effective_device_profile(repo, allow_detect=False)
    peer_budget = {
        "max_tokens": 500000,
        "max_cost_usd": 50.0,
        "max_wall_minutes": 180,
        "on_exceed": "warn",
    }
    resolved = eos_device.resolve_effective_card_budget(peer_budget, profile)
    assert resolved["max_tokens"] == 10000
    assert resolved["max_cost_usd"] == 1.0
    assert resolved["max_wall_minutes"] == 30.0

    # Peer card CAN tighten below local cap
    tighter = eos_device.resolve_effective_card_budget({"max_tokens": 5000}, profile)
    assert tighter["max_tokens"] == 5000
    assert tighter["max_cost_usd"] == 1.0

    # When local cap is breached, peer card's on_exceed: warn CANNOT weaken it!
    eos_device.record_usage_event(repo, kind="usage", card_uid="EPIC_000_EOS/S1-01", tokens=10500, cost_usd=0.2)
    ev = eos_device.evaluate_card_budget(repo, "EPIC_000_EOS/S1-01", card_budget=peer_budget, profile=profile)
    assert ev["status"] == "exceeded"
    assert ev["effective_on_exceed"] == "block"
    assert ev["should_block"] is True


def test_evaluate_card_budget_thresholds_and_wall_time(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path)
    card_budget = {
        "max_tokens": 10000,
        "max_cost_usd": 2.0,
        "max_wall_minutes": 60,
        "on_exceed": "pause_and_escalate",
    }
    # Under 80% -> ok
    eos_device.record_usage_event(repo, kind="usage", card_uid="EPIC_000_EOS/S1-01", tokens=5000, cost_usd=0.5)
    ev1 = eos_device.evaluate_card_budget(repo, "EPIC_000_EOS/S1-01", card_budget=card_budget)
    assert ev1["status"] == "ok"
    assert ev1["should_block"] is False

    # 80-99% -> warning
    eos_device.record_usage_event(repo, kind="usage", card_uid="EPIC_000_EOS/S1-01", tokens=3500, cost_usd=0.1)
    ev2 = eos_device.evaluate_card_budget(repo, "EPIC_000_EOS/S1-01", card_budget=card_budget)
    assert ev2["status"] == "warning"
    assert ev2["warnings"]
    assert ev2["should_block"] is False

    # Wall clock exceeded (>= 60m) -> exceeded + escalate
    now_ep = time.time()
    claimed_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_ep - 65 * 60))
    ev3 = eos_device.evaluate_card_budget(
        repo,
        "EPIC_000_EOS/S1-01",
        card_budget=card_budget,
        claimed_at=claimed_iso,
        now_epoch=now_ep,
    )
    assert ev3["status"] == "exceeded"
    assert ev3["should_block"] is True
    assert ev3["should_escalate"] is True
    assert any("wall time" in r for r in ev3["exceeded_reasons"])


def test_claim_and_usage_cli_enforce_card_budget_and_escalate(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _set_card_budget(
        ep_dir,
        "S1-01",
        {"max_tokens": 10000, "max_cost_usd": 2.0, "on_exceed": "pause_and_escalate"},
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add S1-01 budget")

    # Record 8,500 tokens (85% -> warning, succeeds)
    r1 = _run_epic(repo, "usage", "record", "--card", "S1-01", "--tokens", "8500", "--cost-usd", "0.50", "--json")
    assert r1.returncode == 0, r1.stderr
    assert "WARN:" in r1.stderr
    d1 = json.loads(r1.stdout)
    assert d1["card_budget"]["status"] == "warning"

    # Inspect via usage show --card S1-01
    r_show = _run_epic(repo, "usage", "show", "--card", "S1-01", "--json")
    assert r_show.returncode == 0, r_show.stderr
    d_show = json.loads(r_show.stdout)
    assert d_show["card_budget"]["usage"]["tokens"] == 8500
    assert d_show["card_budget"]["status"] == "warning"

    # Record 2,000 more tokens (10,500 >= 10,000 -> fails closed + escalates to Owner Inbox!)
    r2 = _run_epic(repo, "usage", "record", "--card", "S1-01", "--tokens", "2000", "--cost-usd", "0.25")
    assert r2.returncode == 1
    assert "Per-card budget exceeded" in r2.stderr

    # Verify automatic Owner Inbox escalation was written (and deduplicated!)
    ep = epic_mod.load_epic(ep_dir)
    inbox = epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
    budget_escs = [i for i in inbox if "[Budget Escalation]" in str(i.get("message") or "")]
    assert len(budget_escs) == 1
    assert budget_escs[0]["card"] == "S1-01"

    # Claiming S1-01 now fails closed with CardBudgetExceededError
    r_claim_fail = _run_epic(repo, "claim", "S1-01", "--agent", "worker-1", "--epic", str(ep_dir))
    assert r_claim_fail.returncode == 1
    assert "Per-card budget exceeded" in r_claim_fail.stderr

    # Human CLI --override-quota allows claim (after acking the pending Owner Inbox escalation)
    epic_mod.ack_owner_inbox(ep, budget_escs[0]["id"], by="owner")
    r_claim_ok = _run_epic(
        repo,
        "claim",
        "S1-01",
        "--agent",
        "worker-1",
        "--epic",
        str(ep_dir),
        "--override-quota",
    )
    assert r_claim_ok.returncode == 0, r_claim_ok.stderr


def test_claim_budget_breach_escalates_owner_inbox_and_preserves_worktree(tmp_path: Path) -> None:
    """Direct claim breach under pause_and_escalate writes deduplicated Owner Inbox item and never touches worktree files."""
    repo, ep_dir = _init_repo(tmp_path)
    _set_card_budget(
        ep_dir,
        "S1-01",
        {"max_tokens": 5000, "on_exceed": "pause_and_escalate"},
    )
    # Seed YAML tokens already at 100%+ so claim fails directly without a prior usage record call
    card_path = ep_dir / "_eos" / "work" / "S1-01.md"
    raw = card_path.read_text(encoding="utf-8")
    card_path.write_text(raw.replace("status: todo\n", "status: todo\ntokens: 6000\n", 1), encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "seed S1-01 over-budget card")

    # Simulate an in-progress dirty file in the repo/worktree
    dirty_file = repo / "wip_feature.py"
    dirty_file.write_text("# nearly done\nVALUE = 42\n", encoding="utf-8")

    r1 = _run_epic(repo, "claim", "S1-01", "--agent", "worker-1", "--epic", str(ep_dir))
    assert r1.returncode == 1
    assert "Per-card budget exceeded" in r1.stderr

    # Second breach attempt deduplicates rather than spamming Owner Inbox
    r2 = _run_epic(repo, "claim", "S1-01", "--agent", "worker-1", "--epic", str(ep_dir))
    assert r2.returncode == 1

    ep = epic_mod.load_epic(ep_dir)
    inbox = epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
    budget_escs = [i for i in inbox if "[Budget Escalation]" in str(i.get("message") or "")]
    assert len(budget_escs) == 1
    assert budget_escs[0]["card"] == "S1-01"

    # Dirty worktree edits remain completely untouched on disk
    assert dirty_file.read_text(encoding="utf-8") == "# nearly done\nVALUE = 42\n"


def test_mcp_cannot_bypass_per_card_budget(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _set_card_budget(ep_dir, "S1-01", {"max_tokens": 5000, "on_exceed": "block"})
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "set S1-01 block budget")

    srv = eos_mcp.EosMcpServer(repo, profile="full", agent="mcp-worker")

    # Recording usage under budget succeeds and returns card_budget
    resp_ok = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "eos_usage_record", "arguments": {"card_id": "S1-01", "tokens": 4200, "cost_usd": 0.1}},
        }
    )
    assert resp_ok is not None
    payload_ok = json.loads(resp_ok["result"]["content"][0]["text"])
    assert payload_ok["card_budget"]["status"] == "warning"

    # Inspecting card budget via eos_usage_show works
    resp_show = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "eos_usage_show", "arguments": {"card_id": "S1-01"}},
        }
    )
    assert resp_show is not None
    payload_show = json.loads(resp_show["result"]["content"][0]["text"])
    assert payload_show["card_budget"]["usage"]["tokens"] == 4200

    # Pushing over budget via eos_usage_record fails closed with CardBudgetExceededError
    resp_over = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "eos_usage_record", "arguments": {"card_id": "S1-01", "tokens": 1000}},
        }
    )
    assert resp_over is not None
    assert resp_over["result"]["isError"] is True
    err_body = json.loads(resp_over["result"]["content"][0]["text"])
    assert "Per-card budget exceeded" in str(err_body.get("message") or err_body.get("error") or err_body)

    # Claiming over MCP is strictly blocked (no override_quota escape exists on MCP)
    resp_claim = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "eos_claim", "arguments": {"card_id": "S1-01", "epic": "EPIC_000_EOS"}},
        }
    )
    assert resp_claim is not None
    assert resp_claim["result"]["isError"] is True
    claim_err = json.loads(resp_claim["result"]["content"][0]["text"])
    assert "Per-card budget exceeded" in str(claim_err.get("message") or claim_err.get("error") or claim_err)


def test_orchestrator_tick_and_dashboard_snapshot_surface_card_budget(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, repo_quotas={"max_tokens_per_card": 100000})
    _set_card_budget(ep_dir, "S1-01", {"max_tokens": 10000, "max_cost_usd": 1.0, "on_exceed": "pause_and_escalate"})
    # Enable orchestrator in solo mode for testing
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg["orchestrator"] = {"enabled": True}
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "enable orchestrator and S1-01 budget")

    eos_device.record_usage_event(repo, kind="usage", card_uid="EPIC_000_EOS/S1-01", tokens=12000, cost_usd=1.25)

    # Orchestrator tick detects breach and emits Tier-3 spend_quota_breach escalation
    tick = eos_orchestrator.orchestrator_tick(repo, apply=True)
    assert tick["signals"]["budget_exceeded_count"] >= 1
    breach_actions = [a for a in tick["actions"] if a["action"] == "spend_quota_breach" and a["card_id"] == "S1-01"]
    assert len(breach_actions) == 1
    assert breach_actions[0]["authority"] == "escalate_and_wait"

    # Dashboard snapshot exposes budget_status cleanly on S1-01
    snap = streams_mod.collect_repo_snapshot(repo, lite=True)
    s1 = next(it for it in snap["items"] if it["id"] == "S1-01")
    assert s1["budget_status"] is not None
    assert s1["budget_status"]["has_budget"] is True
    assert s1["budget_status"]["status"] == "exceeded"
    assert s1["budget_status"]["usage"]["tokens"] == 12000
    assert s1["budget_status"]["limits"]["max_tokens"] == 10000
