"""Unit and integration tests for EOS FinOps ledger v2, durable rollup, pricing, attribution gate, and share card."""

from __future__ import annotations

import itertools
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_finops  # noqa: E402
import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path, name: str = "finops_proj") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    ep_dir = repo / "specs" / "EPIC_000_EOS"
    return repo, ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "todo",
    stage: str = "S1",
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    visibility: str | None = None,
    writer_tool: str | None = None,
    writer_model: str | None = None,
    writer_model_family: str | None = None,
    started_at: str | None = None,
    completed_at: str | None = None,
    history_lines: list[str] | None = None,
) -> Path:
    work_dir = ep_dir / "_eos" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": card_id,
        "title": f"Test card {card_id}",
        "stage": stage,
        "status": status,
        "depends_on": [],
        "evidence": evidence or [],
    }
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes
    if visibility is not None:
        meta["visibility"] = visibility
    if writer_tool is not None:
        meta["writer_tool"] = writer_tool
    if writer_model is not None:
        meta["writer_model"] = writer_model
    if writer_model_family is not None:
        meta["writer_model_family"] = writer_model_family
    if started_at is not None:
        meta["started_at"] = started_at
    if completed_at is not None:
        meta["completed_at"] = completed_at

    hist = "\n".join(history_lines or ["- 2026-12-08 10:00 ET — created."])
    body = f"# {card_id}\n\n## History\n\n{hist}\n"
    card_path = work_dir / f"{card_id}.md"
    card_path.write_text(f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n{body}", encoding="utf-8")
    return card_path


def test_v1_v2_record_usage_event_compat_and_fingerprint_dedup(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path)
    now_ep = 1_800_000_000.0

    # Seed a legacy v1 ledger entry directly on disk
    ledger_path = eos_device.usage_ledger_path(repo)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(
        json.dumps({
            "version": 1,
            "events": [
                {
                    "kind": "claim",
                    "card_uid": "EPIC_000_EOS/S1-01",
                    "tokens": 1200,
                    "cost_usd": 0.12,
                    "actor": "legacy-agent",
                    "ts": "2026-01-01T00:00:00Z",
                    "ts_epoch": now_ep - 3600.0,
                }
            ],
        }),
        encoding="utf-8",
    )

    # Existing v1 call style remains 100% compatible
    ev1 = eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=800,
        cost_usd=0.08,
        actor="worker-1",
        now_epoch=now_ep - 120.0,
    )
    assert ev1["cost_source"] == "explicit"
    assert ev1["attempt_outcome"] == "active"

    # Full v2 call with runner, wall_seconds, rework_rewind, and source_fingerprint
    ev2 = eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=5000,
        input_tokens=3500,
        output_tokens=1000,
        cache_read_tokens=500,
        cost_usd=0.25,
        cost_source="USER_PRICING_TABLE",
        actor="claude-w1",
        tool="claude",
        model="claude-sonnet-4-5",
        model_family="anthropic_claude",
        runner="local-cli",
        wall_seconds=42.5,
        stage="S1",
        session_id="sess-001",
        claim_epoch=2,
        attempt_outcome="rework_rewind",
        source_fingerprint="sha256:fp-unique-1",
        now_epoch=now_ep,
    )
    assert ev2["cost_source"] == "user_pricing_table"
    assert ev2["attempt_outcome"] == "rework_rewind"
    assert ev2["runner"] == "local-cli"
    assert ev2["wall_seconds"] == 42.5
    assert ev2["source_fingerprint"] == "sha256:fp-unique-1"

    # Duplicate source_fingerprint must NOT double-count
    ev2_dup = eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=5000,
        cost_usd=0.25,
        source_fingerprint="sha256:fp-unique-1",
        now_epoch=now_ep + 5.0,
    )
    assert ev2_dup["tokens"] == 5000

    ledger = eos_device.load_usage_ledger(repo)
    assert len(ledger["events"]) == 3

    roll24 = eos_device.summarize_rolling_24h_usage(repo, now_epoch=now_ep)
    assert roll24["claims_24h"] == 1
    assert roll24["tokens_24h"] == 7000
    assert roll24["cost_usd_24h"] == pytest.approx(0.45)

    budget_eval = eos_device.evaluate_card_budget(
        repo,
        "EPIC_000_EOS/S1-01",
        card_budget={"max_tokens": 10000, "max_cost_usd": 1.0, "on_exceed": "warn"},
        now_epoch=now_ep,
    )
    assert budget_eval["status"] == "ok"
    assert budget_eval["usage"]["tokens"] == 7000

    # Validation rejects invalid enums and negative numbers
    with pytest.raises(ValueError, match="cost_source"):
        eos_device.record_usage_event(repo, cost_source="magic")
    with pytest.raises(ValueError, match="attempt_outcome"):
        eos_device.record_usage_event(repo, attempt_outcome="unknown_outcome")
    with pytest.raises(ValueError, match="wall_seconds"):
        eos_device.record_usage_event(repo, wall_seconds=-1.0)


def test_pruning_archives_to_finops_rollup_0600_idempotently(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(
        ep_dir,
        "S1-01",
        status="done",
        evidence=["evidence/verify-S1-01.log"],
        evidence_hashes={"evidence/verify-S1-01.log": "sha256:" + "a" * 64},
    )

    base_epoch = 1_800_000_000.0
    old_epoch = base_epoch - (8 * 86400.0)

    # Record two old events (>7 days old)
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=10000,
        cost_usd=0.40,
        tool="claude",
        model="claude-sonnet-4-5",
        wall_seconds=55.0,
        attempt_outcome="verified_done",
        source_fingerprint="fp-old-1",
        now_epoch=old_epoch,
    )
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=4000,
        cost_usd=0.15,
        tool="codex",
        model="gpt-5-codex",
        wall_seconds=25.0,
        attempt_outcome="rework_reclaim",
        now_epoch=old_epoch + 10.0,
    )

    # Recording a current event triggers >7-day prune and durable rollup archive
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=2000,
        cost_usd=0.10,
        tool="claude",
        model="claude-sonnet-4-5",
        wall_seconds=15.0,
        attempt_outcome="verified_done",
        source_fingerprint="fp-new-1",
        now_epoch=base_epoch,
    )

    # Rolling ledger contains only the new event
    ledger = eos_device.load_usage_ledger(repo)
    assert len(ledger["events"]) == 1
    assert ledger["events"][0]["source_fingerprint"] == "fp-new-1"

    # Durable rollup exists with 0o600 permissions and holds both old events
    rollup_path = eos_finops.finops_rollup_path(repo)
    assert rollup_path.is_file()
    mode = stat.S_IMODE(rollup_path.stat().st_mode)
    assert mode == 0o600

    rollup = eos_finops.load_finops_rollup(repo)
    assert rollup["archived_events_count"] == 2
    assert rollup["summary"]["total_tokens"] == 14000
    assert rollup["summary"]["total_cost_usd"] == pytest.approx(0.55)

    # Re-recording an already-archived source_fingerprint must not duplicate
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=10000,
        cost_usd=0.40,
        source_fingerprint="fp-old-1",
        now_epoch=base_epoch + 1.0,
    )
    assert len(eos_device.load_usage_ledger(repo)["events"]) == 1

    # Direct idempotency check on archive_pruned_events with repeated identical batch
    eos_finops.archive_pruned_events(
        repo,
        [
            {
                "kind": "usage",
                "card_uid": "EPIC_000_EOS/S1-01",
                "tokens": 4000,
                "cost_usd": 0.15,
                "tool": "codex",
                "model": "gpt-5-codex",
                "wall_seconds": 25.0,
                "attempt_outcome": "rework_reclaim",
                "ts_epoch": old_epoch + 10.0,
            }
        ],
    )
    assert eos_finops.load_finops_rollup(repo)["summary"]["total_tokens"] == 14000

    # Leaderboard combines archived rollup (10k + 4k) + live ledger (2k)
    lb = eos_finops.compute_finops_leaderboard(repo)
    assert lb["summary"]["total_tokens"] == 16000
    assert lb["summary"]["verified_cost_usd"] == pytest.approx(0.50)
    assert lb["summary"]["rework_cost_usd"] == pytest.approx(0.15)


def test_evaluate_finops_attribution_gate_exhaustive_64_states() -> None:
    observed: set[str] = set()
    count = 0
    for (
        has_card_uid,
        card_verified_done,
        is_rework_attempt,
        cost_source_known,
        is_private_card,
        is_public_share,
    ) in itertools.product((False, True), repeat=6):
        count += 1
        decision = eos_finops.evaluate_finops_attribution_gate(
            has_card_uid,
            card_verified_done,
            is_rework_attempt,
            cost_source_known,
            is_private_card,
            is_public_share,
        )
        assert decision in eos_finops.FINOPS_ATTRIBUTION_GATE_DECISIONS
        observed.add(decision)

        if is_private_card and is_public_share:
            assert decision == "redact_private_from_share"
        elif not has_card_uid:
            assert decision == "bucket_unattributed"
        elif is_rework_attempt:
            assert decision == "attribute_rework"
        elif not card_verified_done:
            assert decision == "bucket_unattributed"
        elif cost_source_known:
            assert decision == "attribute_verified_explicit"
        else:
            assert decision == "attribute_verified_estimated"

    assert count == 64
    assert observed == set(eos_finops.FINOPS_ATTRIBUTION_GATE_DECISIONS)


def test_pricing_precedence_billing_modes_and_staleness(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path)

    # 1. Default fallback when neither global nor local pricing.json exists
    t_fallback = eos_finops.load_pricing_table(repo)
    assert t_fallback["source"] == "default_fallback"
    assert t_fallback["cost_source"] == "estimated_fallback"

    fresh_epoch = eos_finops._parse_iso_epoch(eos_finops.DEFAULT_PRICING_EFFECTIVE_DATE)
    assert fresh_epoch is not None
    est_fb = eos_finops.estimate_event_cost(
        repo,
        model="claude-sonnet-4-5",
        input_tokens=1_000_000,
        output_tokens=100_000,
        now_epoch=fresh_epoch + 5 * 86400.0,
    )
    assert est_fb["cost_source"] == "estimated_fallback"
    assert est_fb["cost_usd"] == pytest.approx(4.5)
    assert est_fb["pricing_warnings"]

    # 2. >90-day staleness triggers warning even with user table
    global_path = eos_finops.global_pricing_path()
    global_path.parent.mkdir(parents=True, exist_ok=True)
    global_path.write_text(
        json.dumps({
            "effective_date": "2026-01-01",
            "stale_after_days": 90,
            "devin_acu_usd": 3.0,
            "models": {
                "claude-sonnet-4-5": {
                    "input_per_1m": 2.0,
                    "output_per_1m": 10.0,
                    "billing_mode": "api",
                }
            },
        }),
        encoding="utf-8",
    )
    t_global = eos_finops.load_pricing_table(repo)
    assert t_global["source"] == "user_global"
    assert t_global["cost_source"] == "user_pricing_table"

    jan_epoch = eos_finops._parse_iso_epoch("2026-01-01")
    assert jan_epoch is not None
    stale_check = eos_finops.check_pricing_staleness(t_global, now_epoch=jan_epoch + 95 * 86400.0)
    assert stale_check["is_stale"] is True
    assert any("95 days old" in w for w in stale_check["warnings"])

    est_stale = eos_finops.estimate_event_cost(
        repo,
        model="claude-sonnet-4-5",
        input_tokens=1_000_000,
        output_tokens=0,
        now_epoch=jan_epoch + 95 * 86400.0,
    )
    assert est_stale["cost_source"] == "estimated_fallback"
    assert est_stale["cost_usd"] == pytest.approx(2.0)

    # 3. Repo-local .eos-local/pricing.json overrides ~/.eos/pricing.json and supports subscription/local $0.00
    local_path = eos_finops.local_pricing_path(repo)
    local_path.parent.mkdir(parents=True, exist_ok=True)
    local_path.write_text(
        json.dumps({
            "effective_date": "2026-12-08",
            "stale_after_days": 90,
            "devin_acu_usd": 1.75,
            "models": {
                "claude-sonnet-4-5": {"billing_mode": "subscription"},
                "qwen2.5-coder": {"billing_mode": "local"},
                "gpt-5": {"input_per_1m": 1.0, "output_per_1m": 4.0, "billing_mode": "api"},
            },
        }),
        encoding="utf-8",
    )
    t_local = eos_finops.load_pricing_table(repo)
    assert t_local["source"] == "repo_local"

    est_sub = eos_finops.estimate_event_cost(
        repo,
        model="claude-sonnet-4-5",
        input_tokens=500_000,
        output_tokens=100_000,
        now_epoch=fresh_epoch + 86400.0,
    )
    assert est_sub["billing_mode"] == "subscription"
    assert est_sub["cost_usd"] == 0.0
    assert est_sub["cost_source"] == "user_pricing_table"

    est_loc = eos_finops.estimate_event_cost(
        repo,
        model="qwen2.5-coder",
        input_tokens=200_000,
        output_tokens=50_000,
        now_epoch=fresh_epoch + 86400.0,
    )
    assert est_loc["billing_mode"] == "local"
    assert est_loc["cost_usd"] == 0.0
    assert est_loc["cost_source"] == "user_pricing_table"

    est_devin = eos_finops.estimate_event_cost(
        repo,
        tool="devin",
        acus=2.0,
        now_epoch=fresh_epoch + 86400.0,
    )
    assert est_devin["cost_usd"] == pytest.approx(3.5)
    assert est_devin["cost_source"] == "user_pricing_table"


def test_leaderboard_multi_agent_rework_verify_rate_and_median_cycle(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    now_ep = 1_800_000_000.0

    _write_card(
        ep_dir,
        "S1-01",
        status="done",
        stage="S1",
        evidence=["evidence/verify-S1-01.log"],
        evidence_hashes={"evidence/verify-S1-01.log": "sha256:" + "1" * 64},
        writer_tool="codex",
        writer_model="gpt-5-codex",
    )
    _write_card(
        ep_dir,
        "S1-02",
        status="done",
        stage="S1",
        evidence=["evidence/verify-S1-02.log"],
        evidence_hashes={"evidence/verify-S1-02.log": "sha256:" + "2" * 64},
        writer_tool="codex",
        writer_model="gpt-5-codex",
    )
    _write_card(
        ep_dir,
        "S1-03",
        status="done",
        stage="S1",
        evidence=["evidence/verify-S1-03.log"],
        evidence_hashes={"evidence/verify-S1-03.log": "sha256:" + "3" * 64},
        writer_tool="codex",
        writer_model="gpt-5-codex",
    )
    _write_card(ep_dir, "S2-01", status="in_progress", stage="S2")
    _write_card(ep_dir, "S2-02", status="in_progress", stage="S2")

    # S1-01: Claude attempt 1 fails & reclaimed -> Codex attempt 2 finishes
    eos_device.record_usage_event(
        repo,
        kind="claim",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=12000,
        cost_usd=0.40,
        tool="claude",
        model="claude-sonnet-4-5",
        claim_epoch=1,
        attempt_outcome="rework_reclaim",
        now_epoch=now_ep - 500,
    )
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=8000,
        cost_usd=0.25,
        tool="codex",
        model="gpt-5-codex",
        wall_seconds=90.0,
        claim_epoch=2,
        attempt_outcome="verified_done",
        now_epoch=now_ep - 400,
    )
    # S1-02 & S1-03: Codex first-pass passes
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-02",
        tokens=5000,
        cost_usd=0.15,
        tool="codex",
        model="gpt-5-codex",
        wall_seconds=30.0,
        attempt_outcome="verified_done",
        now_epoch=now_ep - 300,
    )
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-03",
        tokens=6000,
        cost_usd=0.20,
        tool="codex",
        model="gpt-5-codex",
        wall_seconds=60.0,
        attempt_outcome="verified_done",
        now_epoch=now_ep - 200,
    )
    # S2-01: in_progress Claude work + retry-loop stall (unattributed because not done)
    eos_device.record_usage_event(
        repo,
        kind="claim",
        card_uid="EPIC_000_EOS/S2-01",
        tokens=9000,
        cost_usd=0.60,
        tool="claude",
        model="claude-sonnet-4-5",
        attempt_outcome="active",
        now_epoch=now_ep - 150,
    )
    eos_device.record_usage_event(
        repo,
        kind="retry_loop_stall",
        card_uid="EPIC_000_EOS/S2-01",
        tokens=1000,
        cost_usd=0.05,
        tool="claude",
        model="claude-sonnet-4-5",
        attempt_outcome="rework_verify_fail",
        now_epoch=now_ep - 120,
    )
    # S2-02: rewind rework
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S2-02",
        tokens=7000,
        cost_usd=0.30,
        tool="claude",
        model="claude-sonnet-4-5",
        attempt_outcome="rework_rewind",
        now_epoch=now_ep - 100,
    )
    # Unattributed empty card_uid
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="",
        tokens=1500,
        cost_usd=0.10,
        tool="claude",
        model="claude-sonnet-4-5",
        cost_source="estimated_fallback",
        now_epoch=now_ep - 50,
    )

    lb = eos_finops.compute_finops_leaderboard(repo)
    codex_row = next(r for r in lb["rows"] if r["tool"] == "codex")
    assert codex_row["verified_cards"] == 3
    assert codex_row["verified_cost_usd"] == pytest.approx(0.60)
    assert codex_row["cost_per_verified_card_usd"] == pytest.approx(0.20)
    assert codex_row["rework_cost_usd"] == 0.0
    assert codex_row["median_cycle_seconds"] == pytest.approx(60.0)
    assert codex_row["first_pass_verify_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert codex_row["sample_size_warning"]

    claude_row = next(r for r in lb["rows"] if r["tool"] == "claude")
    assert claude_row["verified_cards"] == 0
    assert claude_row["rework_cost_usd"] == pytest.approx(0.75)  # 0.40 + 0.05 + 0.30
    assert claude_row["unattributed_cost_usd"] == pytest.approx(0.70)  # 0.60 + 0.10
    assert claude_row["retry_loop_rate"] == pytest.approx(0.5)  # 1 stall / 2 claims

    s1_stage = next(s for s in lb["by_stage"] if s["stage"] == "S1")
    assert s1_stage["verified_cards"] == 3
    assert s1_stage["verified_cost_usd"] == pytest.approx(0.60)
    assert s1_stage["rework_cost_usd"] == pytest.approx(0.40)

    filtered = eos_finops.compute_finops_leaderboard(repo, card_filter="S1-02")
    assert filtered["summary"]["total_verified_cards"] == 1
    assert filtered["summary"]["verified_cost_usd"] == pytest.approx(0.15)


def test_share_card_privacy_sanitization(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, name="secret-client-repo")
    now_ep = 1_800_000_000.0

    # Public verified card
    _write_card(
        ep_dir,
        "S1-01",
        status="done",
        evidence=["evidence/verify-S1-01.log"],
        evidence_hashes={"evidence/verify-S1-01.log": "sha256:" + "a" * 64},
    )

    # Private stream & private epic inside .eos-local/streams/
    priv_ep_dir = repo / ".eos-local" / "streams" / "stealth-advisory"
    (priv_ep_dir / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (priv_ep_dir / "_eos" / "EPIC.md").write_text("# Private Advisory\n", encoding="utf-8")
    (repo / ".eos-local" / "eos_local_streams.yaml").write_text(
        yaml.safe_dump({
            "streams": [
                {
                    "id": "stealth-advisory-stream",
                    "title": "Stealth Client Advisory",
                    "kind": "epic_stream",
                    "path": ".eos-local/streams/stealth-advisory",
                    "private": True,
                }
            ]
        }),
        encoding="utf-8",
    )
    _write_card(
        priv_ep_dir,
        "S1-99",
        status="done",
        visibility="private",
        evidence=["evidence/verify-S1-99.log"],
        evidence_hashes={"evidence/verify-S1-99.log": "sha256:" + "b" * 64},
    )

    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=4000,
        cost_usd=0.20,
        tool="codex",
        model="gpt-5-codex",
        attempt_outcome="verified_done",
        now_epoch=now_ep,
    )
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="stealth-advisory/S1-99",
        tokens=99000,
        cost_usd=9.99,
        tool="claude",
        model="claude-opus-4-5",
        attempt_outcome="verified_done",
        now_epoch=now_ep,
    )
    # Also inject a hostile local home path & .eos-local path in an unattributed tool string
    host_prefix = "/Users/" + "alice/"
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="",
        tokens=100,
        cost_usd=0.01,
        tool=f"{host_prefix}workspace/.eos-local/usage_ledger.json",
        model="custom-model",
        now_epoch=now_ep,
    )

    lb_public = eos_finops.compute_finops_leaderboard(repo, include_private=False)
    assert lb_public["summary"]["total_verified_cards"] == 1
    assert lb_public["summary"]["verified_cost_usd"] == pytest.approx(0.20)
    assert lb_public["summary"]["redacted_private_cards"] == 1
    assert lb_public["summary"]["redacted_private_events"] == 1

    # Passing even an include_private=True leaderboard with repo_root still auto-redacts private data!
    lb_full = eos_finops.compute_finops_leaderboard(repo, include_private=True)
    share_md = eos_finops.format_share_card(lb_full, repo_root=repo, anonymize=True, include_repo_name=False)

    assert "secret-client-repo" not in share_md
    assert "stealth-advisory" not in share_md
    assert "Stealth Client Advisory" not in share_md
    assert "S1-99" not in share_md
    assert "9.99" not in share_md
    assert host_prefix not in share_md
    assert ".eos-local" not in share_md
    assert "n=1 verified cards" in share_md
    assert "Pricing:" in share_md

    # Regression (Finding #2): Markdown table pipe delimiters must be preserved in format_share_card(),
    # while pipes inside cell values are escaped to "/".
    table_lines = [ln for ln in share_md.splitlines() if ln.startswith("|")]
    assert len(table_lines) >= 3
    assert table_lines[0].startswith("| Tool / Model | Verified Cards |")
    assert table_lines[1].startswith("| :--- | :---: |")
    assert any(ln.startswith("| codex / gpt-5-codex | 1 |") for ln in table_lines[2:])

    lb_pipe = {
        "repo_name": "pipe|repo",
        "summary": {"total_verified_cards": 1, "unattributed_cost_usd": 0.0, "estimated_cost_usd": 0.0},
        "pricing_status": {"cost_source": "explicit", "is_stale": False},
        "rows": [
            {
                "tool": "my|tool",
                "model": "my|model",
                "verified_cards": 1,
                "cost_per_verified_card_usd": 0.1,
                "verified_cost_usd": 0.1,
                "rework_cost_usd": 0.0,
                "first_pass_verify_rate": 1.0,
                "retry_loop_rate": 0.0,
                "median_cycle_seconds": 5.0,
                "cost_source_summary": {"primary": "explicit"},
            }
        ],
    }
    pipe_md = eos_finops.format_share_card(lb_pipe, anonymize=False, include_repo_name=True)
    assert "**Repository:** pipe/repo" in pipe_md
    pipe_rows = [ln for ln in pipe_md.splitlines() if ln.startswith("|")]
    assert len(pipe_rows) == 3
    assert pipe_rows[2].startswith("| my/tool / my/model | 1 |")
